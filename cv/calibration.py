"""Calibration management for camera-to-table and table-to-projector mapping."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml


@dataclass(slots=True)
class CalibrationData:
    h_cam_to_table: np.ndarray | None = None
    h_table_to_proj: np.ndarray | None = None
    camera_corners: np.ndarray | None = None
    table_corners: np.ndarray | None = None
    projector_corners: np.ndarray | None = None
    rmse_px: float = 9999.0
    valid: bool = False
    needs_recalibration: bool = True
    camera_frame_width: int = 0
    camera_frame_height: int = 0


class CalibrationManager:
    def __init__(
        self,
        calibration_file: str | Path,
        table_size_px: tuple[int, int],
        projector_size_px: tuple[int, int],
    ) -> None:
        self.file = Path(calibration_file)
        self.table_size_px = table_size_px
        self.projector_size_px = projector_size_px
        self.data = CalibrationData()
        self.drift_counter = 0
        self.load()

    @staticmethod
    def model_table_corners(table_size_px: tuple[int, int]) -> np.ndarray:
        w, h = table_size_px
        return np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)

    def load(self) -> None:
        if not self.file.exists():
            return
        raw = yaml.safe_load(self.file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return

        def _arr(name: str) -> np.ndarray | None:
            val = raw.get(name)
            if val is None:
                return None
            arr = np.array(val, dtype=np.float32)
            return arr if arr.size else None

        self.data.h_cam_to_table = _arr("h_cam_to_table")
        self.data.h_table_to_proj = _arr("h_table_to_proj")
        self.data.camera_corners = _arr("camera_corners")
        self.data.table_corners = _arr("table_corners")
        self.data.projector_corners = _arr("projector_corners")
        self.data.rmse_px = float(raw.get("rmse_px", 9999.0))
        self.data.valid = bool(raw.get("valid", False))
        self.data.needs_recalibration = bool(raw.get("needs_recalibration", not self.data.valid))
        self.data.camera_frame_width = int(raw.get("camera_frame_width", 0) or 0)
        self.data.camera_frame_height = int(raw.get("camera_frame_height", 0) or 0)
        self._sanitize_loaded_calibration()

    def save(self) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        serial = {
            "h_cam_to_table": self.data.h_cam_to_table.tolist() if self.data.h_cam_to_table is not None else None,
            "h_table_to_proj": self.data.h_table_to_proj.tolist() if self.data.h_table_to_proj is not None else None,
            "camera_corners": self.data.camera_corners.tolist() if self.data.camera_corners is not None else None,
            "table_corners": self.data.table_corners.tolist() if self.data.table_corners is not None else None,
            "projector_corners": self.data.projector_corners.tolist() if self.data.projector_corners is not None else None,
            "rmse_px": float(self.data.rmse_px),
            "valid": bool(self.data.valid),
            "needs_recalibration": bool(self.data.needs_recalibration),
            "camera_frame_width": int(self.data.camera_frame_width),
            "camera_frame_height": int(self.data.camera_frame_height),
        }
        self.file.write_text(yaml.safe_dump(serial, sort_keys=False), encoding="utf-8")

    def has_cam_to_table(self) -> bool:
        return self.data.h_cam_to_table is not None

    def camera_frame_size(self) -> tuple[int, int] | None:
        if self.data.camera_frame_width > 0 and self.data.camera_frame_height > 0:
            return (self.data.camera_frame_width, self.data.camera_frame_height)
        return None

    def rectify_to_table(self, frame: np.ndarray) -> np.ndarray:
        if self.data.h_cam_to_table is None:
            return frame
        w, h = self.table_size_px
        return cv2.warpPerspective(frame, self.data.h_cam_to_table, (w, h), flags=cv2.INTER_LINEAR)

    def table_to_projector(self, image: np.ndarray) -> np.ndarray:
        if self.data.h_table_to_proj is None:
            return image
        w, h = self.projector_size_px
        return cv2.warpPerspective(image, self.data.h_table_to_proj, (w, h), flags=cv2.INTER_LINEAR)

    def ensure_camera_frame_compatibility(self, frame_shape: tuple[int, int]) -> bool:
        """Adapt homography when camera resolution changes between runs.

        Homography was fit in camera pixel coordinates. If the camera feed is the same
        optics/FOV but a different pixel resolution, scale camera coordinates before
        applying the old homography: H_new = H_old @ S_inv.
        """
        if self.data.h_cam_to_table is None:
            return False

        fh, fw = int(frame_shape[0]), int(frame_shape[1])
        if fw <= 0 or fh <= 0:
            return False

        old_size = self.camera_frame_size()
        if old_size is None:
            self.data.camera_frame_width = fw
            self.data.camera_frame_height = fh
            self.save()
            return False

        old_w, old_h = old_size
        if old_w == fw and old_h == fh:
            return False
        if old_w <= 0 or old_h <= 0:
            self.data.camera_frame_width = fw
            self.data.camera_frame_height = fh
            self.data.needs_recalibration = True
            self.save()
            return False

        sx = float(fw) / float(old_w)
        sy = float(fh) / float(old_h)
        if sx <= 0.0 or sy <= 0.0:
            return False

        s_inv = np.array(
            [
                [1.0 / sx, 0.0, 0.0],
                [0.0, 1.0 / sy, 0.0],
                [0.0, 0.0, 1.0],
            ],
            dtype=np.float32,
        )

        self.data.h_cam_to_table = (self.data.h_cam_to_table @ s_inv).astype(np.float32)
        if self.data.camera_corners is not None and self.data.camera_corners.shape == (4, 2):
            scaled = self.data.camera_corners.copy().astype(np.float32)
            scaled[:, 0] *= sx
            scaled[:, 1] *= sy
            self.data.camera_corners = scaled

        self.data.camera_frame_width = fw
        self.data.camera_frame_height = fh

        # Non-uniform scaling implies the camera mode/aspect changed; require recal soon.
        if abs(sx - sy) > 0.05:
            self.data.needs_recalibration = True

        self.save()
        return True

    def _sanitize_loaded_calibration(self) -> None:
        h = self.data.h_cam_to_table
        if h is not None and h.shape != (3, 3):
            self.data.h_cam_to_table = None
            self.data.valid = False
            self.data.needs_recalibration = True
            return

        if self.data.camera_corners is not None and not self._reasonable_camera_corners(self.data.camera_corners):
            self.data.h_cam_to_table = None
            self.data.valid = False
            self.data.needs_recalibration = True
            return

        if self.data.camera_frame_width < 0 or self.data.camera_frame_height < 0:
            self.data.camera_frame_width = 0
            self.data.camera_frame_height = 0

        if self.data.h_cam_to_table is None:
            self.data.valid = False
            self.data.needs_recalibration = True

    @staticmethod
    def _quad_metrics(corners: np.ndarray) -> tuple[float, float, float]:
        c = corners.astype(np.float32)
        top = float(np.linalg.norm(c[1] - c[0]))
        right = float(np.linalg.norm(c[2] - c[1]))
        bottom = float(np.linalg.norm(c[2] - c[3]))
        left = float(np.linalg.norm(c[3] - c[0]))
        long_avg = 0.5 * (top + bottom)
        short_avg = 0.5 * (left + right)
        aspect = long_avg / max(1e-6, short_avg)
        area = float(abs(cv2.contourArea(c.reshape(-1, 1, 2))))
        min_side = min(top, right, bottom, left)
        return area, aspect, min_side

    @classmethod
    def _reasonable_camera_corners(
        cls,
        corners: np.ndarray | None,
        frame_shape: tuple[int, int] | None = None,
    ) -> bool:
        if corners is None:
            return False
        c = np.array(corners, dtype=np.float32)
        if c.shape != (4, 2):
            return False

        area, aspect, min_side = cls._quad_metrics(c)
        if min_side < 60.0:
            return False
        if aspect < 1.1 or aspect > 8.0:
            return False
        if frame_shape is not None:
            fh, fw = frame_shape
            if area < 0.05 * float(fw * fh):
                return False
        return True

    def bootstrap_from_detected_table(
        self,
        camera_corners: np.ndarray,
        frame_shape: tuple[int, int] | None = None,
    ) -> bool:
        if not self._reasonable_camera_corners(camera_corners, frame_shape):
            return False

        table_corners = self.model_table_corners(self.table_size_px)
        h, _ = cv2.findHomography(camera_corners.astype(np.float32), table_corners, method=cv2.RANSAC)
        if h is None:
            return False
        self.data.camera_corners = camera_corners.astype(np.float32)
        self.data.table_corners = table_corners
        self.data.h_cam_to_table = h.astype(np.float32)
        if frame_shape is not None:
            fh, fw = int(frame_shape[0]), int(frame_shape[1])
            self.data.camera_frame_width = fw
            self.data.camera_frame_height = fh
        if self.data.h_table_to_proj is None:
            self.data.h_table_to_proj = np.eye(3, dtype=np.float32)
        self.data.valid = True
        self.data.needs_recalibration = True
        return True

    def run_manual_corner_calibration(self, camera_frame: np.ndarray) -> bool:
        table_corners = self.model_table_corners(self.table_size_px)
        camera_points = self._collect_points(camera_frame.copy(), "Manual Calibration: Click 4 table corners", 4)
        if camera_points is None:
            return False

        projector_canvas = np.zeros((self.projector_size_px[1], self.projector_size_px[0], 3), dtype=np.uint8)
        marker = np.array(
            [
                [80, 80],
                [self.projector_size_px[0] - 80, 80],
                [self.projector_size_px[0] - 80, self.projector_size_px[1] - 80],
                [80, self.projector_size_px[1] - 80],
            ],
            dtype=np.int32,
        )
        for i, (x, y) in enumerate(marker.tolist()):
            cv2.circle(projector_canvas, (x, y), 18, (0, 255, 255), -1)
            cv2.putText(projector_canvas, str(i + 1), (x + 14, y + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        projector_points = self._collect_points(
            projector_canvas,
            "Manual Calibration: Click 4 projector target points",
            4,
        )
        if projector_points is None:
            return False

        h_cam, _ = cv2.findHomography(camera_points.astype(np.float32), table_corners, method=cv2.RANSAC)
        h_proj, _ = cv2.findHomography(table_corners, projector_points.astype(np.float32), method=cv2.RANSAC)
        if h_cam is None or h_proj is None:
            return False

        projected = cv2.perspectiveTransform(camera_points.reshape(-1, 1, 2).astype(np.float32), h_cam).reshape(-1, 2)
        rmse = float(np.sqrt(np.mean(np.sum((projected - table_corners) ** 2, axis=1))))

        self.data.camera_corners = camera_points.astype(np.float32)
        self.data.table_corners = table_corners.astype(np.float32)
        self.data.projector_corners = projector_points.astype(np.float32)
        self.data.h_cam_to_table = h_cam.astype(np.float32)
        self.data.h_table_to_proj = h_proj.astype(np.float32)
        self.data.rmse_px = rmse
        self.data.valid = True
        self.data.needs_recalibration = False
        self.data.camera_frame_width = int(camera_frame.shape[1])
        self.data.camera_frame_height = int(camera_frame.shape[0])
        self.save()
        return True

    def quick_fiducial_recalibration(
        self,
        table_frame: np.ndarray,
        cfg: dict[str, Any],
        table_mm: tuple[float, float],
    ) -> tuple[bool, float]:
        if self.data.h_cam_to_table is None:
            return False, 0.0

        detected = self._detect_three_ball_fiducials(table_frame)
        if detected is None:
            return False, 0.0

        expected = self._expected_fiducial_points(cfg, table_mm)
        best_rmse = 1e9
        best_h = None

        for perm in [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]:
            obs = detected[list(perm), :]
            h_corr, _ = cv2.findHomography(obs.astype(np.float32), expected.astype(np.float32), method=0)
            if h_corr is None:
                continue
            reproj = cv2.perspectiveTransform(obs.reshape(-1, 1, 2).astype(np.float32), h_corr).reshape(-1, 2)
            rmse = float(np.sqrt(np.mean(np.sum((reproj - expected) ** 2, axis=1))))
            if rmse < best_rmse:
                best_rmse = rmse
                best_h = h_corr

        if best_h is None:
            return False, 0.0

        max_match = float(cfg.get("max_match_distance_px", 42.0))
        if best_rmse > max_match:
            return False, best_rmse

        self.data.h_cam_to_table = (best_h @ self.data.h_cam_to_table).astype(np.float32)
        self.data.rmse_px = best_rmse
        self.data.valid = True
        self.data.needs_recalibration = False
        self.save()
        return True, best_rmse

    def _detect_three_ball_fiducials(self, table_frame: np.ndarray) -> np.ndarray | None:
        gray = cv2.cvtColor(table_frame, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape
        x0, x1 = int(w * 0.25), int(w * 0.75)
        y0, y1 = int(h * 0.25), int(h * 0.75)
        roi = cv2.GaussianBlur(gray[y0:y1, x0:x1], (7, 7), 0)

        circles = cv2.HoughCircles(
            roi,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=20,
            param1=100,
            param2=18,
            minRadius=8,
            maxRadius=24,
        )
        if circles is None or circles.shape[1] < 3:
            return None

        points = np.round(circles[0, :, :2]).astype(np.float32)
        points[:, 0] += x0
        points[:, 1] += y0

        # Choose 3 points closest to center to reduce outlier risk.
        center = np.array([w * 0.5, h * 0.5], dtype=np.float32)
        d = np.linalg.norm(points - center, axis=1)
        idx = np.argsort(d)[:3]
        return points[idx]

    def _expected_fiducial_points(self, cfg: dict[str, Any], table_mm: tuple[float, float]) -> np.ndarray:
        w_px, h_px = self.table_size_px
        table_w_mm, table_h_mm = table_mm
        pattern = str(cfg.get("pattern", "row3"))
        spacing_mm = float(cfg.get("spacing_mm", 57.15))
        tri_side_mm = float(cfg.get("triangle_side_mm", 57.15))

        mm_to_px_x = w_px / max(1e-6, table_w_mm)
        mm_to_px_y = h_px / max(1e-6, table_h_mm)
        center = np.array([w_px * 0.5, h_px * 0.5], dtype=np.float32)

        if pattern == "triangle3":
            s = float((mm_to_px_x + mm_to_px_y) * 0.5 * tri_side_mm)
            htri = s * np.sqrt(3.0) * 0.5
            pts = np.array(
                [
                    [center[0] - s * 0.5, center[1] + htri / 3.0],
                    [center[0] + s * 0.5, center[1] + htri / 3.0],
                    [center[0], center[1] - 2.0 * htri / 3.0],
                ],
                dtype=np.float32,
            )
        else:
            s = float(mm_to_px_x * spacing_mm)
            pts = np.array(
                [
                    [center[0] - s, center[1]],
                    [center[0], center[1]],
                    [center[0] + s, center[1]],
                ],
                dtype=np.float32,
            )
        return pts

    def fiducial_visible(self, table_frame: np.ndarray) -> bool:
        pts = self._detect_three_ball_fiducials(table_frame)
        return pts is not None

    def drift_watchdog(self, observed_camera_corners: np.ndarray | None, max_rmse: float, debounce_frames: int) -> tuple[bool, float]:
        if observed_camera_corners is None or self.data.h_cam_to_table is None:
            return self.data.needs_recalibration, self.data.rmse_px

        target = self.model_table_corners(self.table_size_px)
        projected = cv2.perspectiveTransform(observed_camera_corners.reshape(-1, 1, 2).astype(np.float32), self.data.h_cam_to_table).reshape(-1, 2)
        rmse = float(np.sqrt(np.mean(np.sum((projected - target) ** 2, axis=1))))
        self.data.rmse_px = rmse

        if rmse > max_rmse:
            self.drift_counter += 1
        else:
            self.drift_counter = max(0, self.drift_counter - 1)

        self.data.needs_recalibration = self.drift_counter >= debounce_frames
        self.data.valid = self.data.h_cam_to_table is not None
        return self.data.needs_recalibration, rmse

    @staticmethod
    def _collect_points(image: np.ndarray, title: str, n: int) -> np.ndarray | None:
        points: list[tuple[int, int]] = []
        view = image.copy()

        def on_mouse(event: int, x: int, y: int, flags: int, userdata: Any) -> None:
            del flags, userdata
            if event == cv2.EVENT_LBUTTONDOWN and len(points) < n:
                points.append((x, y))

        cv2.namedWindow(title, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(title, on_mouse)

        while True:
            show = view.copy()
            for i, (x, y) in enumerate(points):
                cv2.circle(show, (x, y), 6, (0, 255, 255), -1)
                cv2.putText(show, str(i + 1), (x + 8, y + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
            cv2.putText(show, f"Click {n} points. Enter=confirm Esc=cancel", (20, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (50, 220, 50), 2)
            cv2.imshow(title, show)
            k = cv2.waitKey(20) & 0xFF
            if k == 27:
                cv2.destroyWindow(title)
                return None
            if k in (13, 10) and len(points) == n:
                cv2.destroyWindow(title)
                return np.array(points, dtype=np.float32)
