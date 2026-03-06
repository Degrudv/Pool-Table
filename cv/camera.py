"""Video source wrapper with optional undistortion support."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import cv2
import numpy as np


@dataclass(slots=True)
class FramePacket:
    frame: np.ndarray
    timestamp_ms: float


class CameraStream:
    def __init__(self, cfg: dict[str, Any]) -> None:
        source = cfg.get("source", 0)
        source = int(source) if isinstance(source, str) and source.isdigit() else source

        # Robust camera backend fallback for Windows USB cameras.
        backends = [cv2.CAP_ANY]
        source_candidates: list[Any] = [source]
        if isinstance(source, int):
            backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
            if bool(cfg.get("auto_scan_on_fail", True)):
                max_scan_index = int(cfg.get("max_camera_scan_index", 5))
                source_candidates.extend([i for i in range(0, max_scan_index + 1) if i != source])

        self.cap = None
        self.active_source = source
        for candidate in source_candidates:
            for api in backends:
                cap = cv2.VideoCapture(candidate, api)
                if cap.isOpened():
                    self.cap = cap
                    self.active_source = candidate
                    break
                cap.release()
            if self.cap is not None:
                break

        if self.cap is None:
            raise RuntimeError(f"failed to open camera/video source: {source}")

        if self.active_source != source:
            print(f"[camera] source {source} unavailable; using detected camera index {self.active_source}")

        width = int(cfg.get("width", 1920))
        height = int(cfg.get("height", 1080))
        fps = int(cfg.get("fps", 60))

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)

        actual_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if abs(actual_w - width) > 2 or abs(actual_h - height) > 2:
            print(f"[camera] requested {width}x{height} but camera delivered {actual_w}x{actual_h}")

        self.undistort_enabled = bool(cfg.get("undistort", False))
        self.camera_matrix = np.array(cfg.get("camera_matrix", []), dtype=np.float32)
        self.dist_coeffs = np.array(cfg.get("dist_coeffs", []), dtype=np.float32)

    def read(self) -> FramePacket | None:
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None

        if (
            self.undistort_enabled
            and self.camera_matrix.size == 9
            and self.dist_coeffs.size >= 4
        ):
            frame = cv2.undistort(frame, self.camera_matrix, self.dist_coeffs)

        return FramePacket(frame=frame, timestamp_ms=time.time() * 1000.0)

    def release(self) -> None:
        self.cap.release()

