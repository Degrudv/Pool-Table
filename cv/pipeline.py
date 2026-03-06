"""Main CV runtime pipeline for AR pool table state estimation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from ipc import ControlCommand
from .ball_detection import BallDetector
from .calibration import CalibrationManager
from .cue_detection import CueDetector
from .debug_ui import DebugTuner
from .motion import MotionAnalyzer
from .pocket_detection import PocketDetector
from .prediction import PredictionResult, predict_cue_ball_path
from .state_machine import RuntimeStateMachine, StateInputs
from .table_detection import TableBoundaryDetector
from .tracking import BallTracker
from .types import BallTrack, CueEstimate, SystemState


@dataclass(slots=True)
class PipelineOutput:
    payload: dict[str, Any]
    overlay_frame: np.ndarray


class CVPipeline:
    def __init__(self, config: dict[str, Any], config_path: str = "configs/default.yaml") -> None:
        self.cfg = config
        self.table_mm = (
            float(self.cfg["table"].get("width_mm", 2540.0)),
            float(self.cfg["table"].get("height_mm", 1270.0)),
        )

        # Keep table space in real table aspect ratio (Source 2 architecture + robust geometry handling).
        # Do not force projector aspect here, otherwise cues/balls can appear stretched in rectified space.
        default_table_w = int(self.cfg["projector"].get("width", 1920))
        table_w = int(self.cfg["table"].get("processing_width_px", default_table_w))
        ratio = self.table_mm[0] / max(1e-6, self.table_mm[1])
        table_h = int(round(table_w / ratio))
        self.table_size = (table_w, table_h)

        self.calibration = CalibrationManager(
            calibration_file=self.cfg["calibration"]["file"],
            table_size_px=self.table_size,
            projector_size_px=(
                int(self.cfg["projector"].get("width", 1920)),
                int(self.cfg["projector"].get("height", 1080)),
            ),
        )

        self.table_detector = TableBoundaryDetector(self.cfg["detection"]["table"])
        self.motion = MotionAnalyzer(self.cfg["detection"]["motion"])
        self.ball_detector = BallDetector(self.cfg["detection"]["balls"])
        self.tracker = BallTracker(self.cfg["tracking"])
        self.cue_detector = CueDetector(self.cfg["detection"]["cue"])
        self.state_machine = RuntimeStateMachine(self.cfg["detection"]["motion"])

        self.pockets = self._compute_pockets()
        self.pocket_detector = PocketDetector(self.pockets)
        self.debug_tuner = DebugTuner(self.cfg, config_path)

        self.profile = str(self.cfg["renderer"].get("default_profile", "HIGH"))
        self.theme = str(self.cfg["renderer"].get("default_theme", "water"))
        self.aim_assist = True

        self.frame_idx = 0
        self.last_cue_ref_update = 0.0
        self.last_fiducial_check_ms = 0.0
        self.no_motion_frames = 0
        self.hover_counters: dict[str, int] = {k: 0 for k in self.cfg["menu"]["icon_regions"].keys()}
        self.force_quick_recal = False
        self.force_full_cal = False
        self.last_state = SystemState.IDLE

    def _compute_pockets(self) -> list[dict[str, float]]:
        w, h = self.table_size
        r = float(self.cfg["table"].get("pocket_radius_px", 34))
        return [
            {"id": "TL", "x": 0.0, "y": 0.0, "r": r},
            {"id": "TM", "x": w * 0.5, "y": 0.0, "r": r},
            {"id": "TR", "x": float(w), "y": 0.0, "r": r},
            {"id": "BL", "x": 0.0, "y": float(h), "r": r},
            {"id": "BM", "x": w * 0.5, "y": float(h), "r": r},
            {"id": "BR", "x": float(w), "y": float(h), "r": r},
        ]

    def handle_control_commands(self, commands: list[ControlCommand]) -> None:
        for cmd in commands:
            if cmd.command == "SET_THEME":
                value = cmd.payload.get("theme")
                if isinstance(value, str):
                    self.theme = value
            elif cmd.command == "SET_PROFILE":
                value = cmd.payload.get("profile")
                if isinstance(value, str) and value in self.cfg["performance_profiles"]:
                    if value != self.profile:
                        self.profile = value
                        self.motion.reset()
            elif cmd.command == "TOGGLE_AIM_ASSIST":
                self.aim_assist = not self.aim_assist
            elif cmd.command == "RUN_QUICK_RECAL":
                self.force_quick_recal = True
            elif cmd.command == "RUN_FULL_RECAL":
                self.force_full_cal = True
            elif cmd.command == "TOGGLE_DEBUG":
                self.debug_tuner.toggle()
            elif cmd.command == "SAVE_CONFIG":
                self.debug_tuner.handle_key(ord("s"))
            elif cmd.command == "LOAD_CONFIG":
                self.debug_tuner.handle_key(ord("l"))

    def handle_hotkeys(self, key: int) -> bool:
        if key < 0:
            return False

        # F1 appears differently across OpenCV/Windows builds.
        if key in (7340032, 2555904, 112, ord("d"), ord("D")):
            self.debug_tuner.toggle()

        if self.debug_tuner.visible:
            self.debug_tuner.handle_key(key)

        return key in (ord("q"), ord("Q"), 27)

    def _select_cue_ball(self, tracks: list[BallTrack], frame_bgr: np.ndarray) -> BallTrack | None:
        if not tracks:
            return None

        cue_tracks = [t for t in tracks if t.label == "cue_ball"]
        candidates = cue_tracks if cue_tracks else tracks

        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        s_ch = hsv[:, :, 1]
        v_ch = hsv[:, :, 2]

        best = None
        best_score = -1.0
        for tr in candidates:
            x, y, r = int(round(tr.x)), int(round(tr.y)), int(round(tr.r))
            if r <= 1 or x < 0 or y < 0 or x >= frame_bgr.shape[1] or y >= frame_bgr.shape[0]:
                continue
            mask = np.zeros(frame_bgr.shape[:2], dtype=np.uint8)
            cv2.circle(mask, (x, y), r, 255, -1)
            mean_s = float(cv2.mean(s_ch, mask=mask)[0])
            mean_v = float(cv2.mean(v_ch, mask=mask)[0])
            whiteness = (mean_v / 255.0) * (1.0 - mean_s / 255.0)
            score = whiteness * 0.7 + tr.confidence * 0.3
            if score > best_score:
                best = tr
                best_score = score

        return best if best is not None else max(tracks, key=lambda t: t.confidence)

    def _menu_trigger(self, motion_ratio: float, moving_mask: np.ndarray, table_frame: np.ndarray, timestamp_ms: float) -> bool:
        no_motion_seconds = float(self.cfg["menu"].get("no_motion_seconds", 2.5))
        hover_seconds = float(self.cfg["menu"].get("hover_seconds", 1.2))

        fps_cap = float(self.cfg["performance_profiles"][self.profile].get("cv_fps_cap", 60))
        no_motion_frames_needed = max(1, int(no_motion_seconds * fps_cap))
        hover_frames_needed = max(1, int(hover_seconds * fps_cap))

        settle_thresh = float(self.cfg["detection"]["motion"].get("settle_ratio_threshold", 0.0014))
        if motion_ratio < settle_thresh:
            self.no_motion_frames += 1
        else:
            self.no_motion_frames = 0

        if self.no_motion_frames < no_motion_frames_needed:
            for k in self.hover_counters:
                self.hover_counters[k] = 0
            return False

        # Primary trigger: 3-ball fiducial pattern during no-motion.
        if timestamp_ms - self.last_fiducial_check_ms > 200:
            self.last_fiducial_check_ms = timestamp_ms
            if self.calibration.fiducial_visible(table_frame):
                return True

        # Fallback trigger: deliberate hover over projected icon regions.
        h, w = moving_mask.shape
        hover_triggered = False
        for name, rect in self.cfg["menu"]["icon_regions"].items():
            x0 = int(rect[0] * w)
            y0 = int(rect[1] * h)
            x1 = int(rect[2] * w)
            y1 = int(rect[3] * h)
            roi = moving_mask[y0:y1, x0:x1]
            if roi.size == 0:
                continue
            motion_density = float(np.count_nonzero(roi)) / float(roi.size)
            if motion_density > 0.06:
                self.hover_counters[name] += 1
            else:
                self.hover_counters[name] = max(0, self.hover_counters[name] - 2)
            if self.hover_counters[name] >= hover_frames_needed:
                hover_triggered = True

        return hover_triggered

    def process_frame(self, raw_frame: np.ndarray, timestamp_ms: float, commands: list[ControlCommand]) -> PipelineOutput:
        self.frame_idx += 1
        self.handle_control_commands(commands)
        self.debug_tuner.apply_live_values()

        frame = raw_frame

        # If the camera backend changes active resolution, adapt calibration coefficients.
        if self.calibration.ensure_camera_frame_compatibility(frame.shape[:2]):
            self.motion.reset()

        table_detection = self.table_detector.detect(frame)

        if self.force_full_cal:
            ok = self.calibration.run_manual_corner_calibration(frame)
            if ok:
                self.motion.reset()
            self.force_full_cal = False

        if not self.calibration.has_cam_to_table() and table_detection.corners is not None:
            bootstrapped = self.calibration.bootstrap_from_detected_table(table_detection.corners, frame.shape[:2])
            if bootstrapped:
                self.calibration.save()
                self.motion.reset()

        table_frame = self.calibration.rectify_to_table(frame)

        profile_cfg = self.cfg["performance_profiles"][self.profile]
        cv_scale = float(profile_cfg.get("cv_scale", 1.0))
        proc_frame = table_frame
        if cv_scale < 0.99:
            proc_frame = cv2.resize(table_frame, None, fx=cv_scale, fy=cv_scale, interpolation=cv2.INTER_AREA)
        inv_scale = 1.0 / cv_scale

        motion_metrics = self.motion.update(proc_frame)
        detections, _ = self.ball_detector.detect(proc_frame)

        if cv_scale < 0.99:
            for d in detections:
                d.x *= inv_scale
                d.y *= inv_scale
                d.r *= inv_scale

        tracks = self.tracker.update(detections)
        lost_tracks = self.tracker.consume_recently_lost()
        self.pocket_detector.update_tracks(tracks)

        cue_ball = self._select_cue_ball(tracks, table_frame)
        max_speed = max((float(np.hypot(t.vx, t.vy)) for t in tracks), default=0.0)

        if (
            self.state_machine.state in (SystemState.IDLE, SystemState.SETTLE, SystemState.AIMING)
            and motion_metrics.moving_ratio < float(self.cfg["detection"]["motion"].get("settle_ratio_threshold", 0.0014))
            and (timestamp_ms - self.last_cue_ref_update) > 400
        ):
            self.cue_detector.set_reference(table_frame)
            self.last_cue_ref_update = timestamp_ms

        # Source reconciliation:
        # Keep Source 2 state-machine architecture, but replace depth cue extraction with
        # Source 1-style RGB differencing/Hough inside cue-ball ROI.
        cue, _ = self.cue_detector.detect(table_frame, cue_ball)

        if self.force_quick_recal:
            recal_ok, _ = self.calibration.quick_fiducial_recalibration(
                table_frame,
                self.cfg["calibration"]["fiducial"],
                self.table_mm,
            )
            if recal_ok:
                self.motion.reset()
            self.force_quick_recal = False

        menu_requested = self._menu_trigger(
            motion_ratio=motion_metrics.moving_ratio,
            moving_mask=motion_metrics.moving_mask,
            table_frame=table_frame,
            timestamp_ms=timestamp_ms,
        )

        state = self.state_machine.update(
            StateInputs(
                moving_ratio=motion_metrics.moving_ratio,
                max_ball_speed=max_speed,
                cue_confidence=cue.confidence,
                menu_requested=menu_requested,
            )
        )

        prediction: PredictionResult
        if self.aim_assist:
            prediction = predict_cue_ball_path(
                cue_ball=cue_ball,
                cue=cue,
                table_size=self.table_size,
                tracks=tracks,
                cfg=self.cfg["prediction"],
            )
        else:
            prediction = PredictionResult(segments=[], first_collision=None)

        pocket_events = self.pocket_detector.detect_events(lost_tracks, timestamp_ms)

        max_rmse = float(self.cfg["calibration"]["drift"].get("max_rmse_px", 7.5))
        debounce = int(self.cfg["calibration"]["drift"].get("debounce_frames", 45))
        needs_recal, rmse = self.calibration.drift_watchdog(table_detection.corners, max_rmse, debounce)

        event_payloads: list[dict[str, Any]] = [
            {
                "type": ev.type,
                "timestamp_ms": ev.timestamp_ms,
                "payload": {
                    "pocket_id": ev.pocket_id,
                    "ball_id": ev.ball_id,
                    "confidence": ev.confidence,
                    **ev.payload,
                },
            }
            for ev in pocket_events
        ]
        if needs_recal:
            event_payloads.append(
                {
                    "type": "CALIBRATION_DRIFT",
                    "timestamp_ms": timestamp_ms,
                    "payload": {"rmse_px": rmse},
                }
            )

        overlay = self._build_overlay(table_frame, tracks, cue, prediction.segments, state, rmse)

        payload = {
            "version": "1.0.0",
            "timestamp_ms": timestamp_ms,
            "state": state.value,
            "calibration": {
                "valid": bool(self.calibration.data.valid),
                "rmse_px": float(rmse),
                "needs_recalibration": bool(needs_recal),
            },
            "table": {
                "corners": CalibrationManager.model_table_corners(self.table_size).tolist(),
                "size_px": [self.table_size[0], self.table_size[1]],
                "pockets": self.pockets,
            },
            "balls": [
                {
                    "id": tr.id,
                    "label": tr.label,
                    "x": tr.x,
                    "y": tr.y,
                    "vx": tr.vx,
                    "vy": tr.vy,
                    "r": tr.r,
                    "confidence": tr.confidence,
                }
                for tr in tracks
            ],
            "cue": {
                "detected": cue.detected,
                "line": list(cue.line),
                "tip": list(cue.tip),
                "confidence": cue.confidence,
            },
            "prediction": {
                "segments": [[s.x1, s.y1, s.x2, s.y2] for s in prediction.segments],
                "first_collision": prediction.first_collision,
            },
            "events": event_payloads,
            "profile": self.profile,
            "debug": {
                "theme": self.theme,
                "aim_assist": self.aim_assist,
                "frame_index": self.frame_idx,
                "no_motion_frames": self.no_motion_frames,
            },
        }

        self.last_state = state
        return PipelineOutput(payload=payload, overlay_frame=overlay)

    def _build_overlay(
        self,
        table_frame: np.ndarray,
        tracks: list[BallTrack],
        cue: CueEstimate,
        prediction: list[Any],
        state: SystemState,
        rmse: float,
    ) -> np.ndarray:
        out = table_frame.copy()
        ov_cfg = self.cfg["debug"]["overlays"]

        if ov_cfg.get("table_boundary", True):
            w, h = self.table_size
            cv2.rectangle(out, (1, 1), (w - 2, h - 2), (30, 210, 255), 2)

        if ov_cfg.get("pocket_zones", False):
            for p in self.pockets:
                cv2.circle(out, (int(p["x"]), int(p["y"])), int(p["r"]), (180, 30, 220), 2)

        if ov_cfg.get("balls", True):
            for tr in tracks:
                color = (255, 255, 255) if tr.label == "cue_ball" else (0, 210, 0)
                cv2.circle(out, (int(tr.x), int(tr.y)), int(max(2, tr.r)), color, 2)
                cv2.putText(
                    out,
                    f"#{tr.id}:{tr.confidence:.2f}",
                    (int(tr.x + tr.r + 4), int(tr.y)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    color,
                    1,
                    cv2.LINE_AA,
                )

        if ov_cfg.get("cue_line", True) and cue.detected:
            x1, y1, x2, y2 = map(int, cue.line)
            cv2.line(out, (x1, y1), (x2, y2), (0, 255, 255), 2)
            cv2.circle(out, (int(cue.tip[0]), int(cue.tip[1])), 5, (0, 255, 255), -1)

        if ov_cfg.get("trajectory", True):
            for seg in prediction:
                cv2.line(out, (int(seg.x1), int(seg.y1)), (int(seg.x2), int(seg.y2)), (0, 150, 255), 2)

        cv2.putText(
            out,
            f"STATE: {state.value} PROFILE: {self.profile} THEME: {self.theme}",
            (20, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 180, 40),
            2,
            cv2.LINE_AA,
        )
        if ov_cfg.get("homography_metrics", True):
            cv2.putText(
                out,
                f"Homography RMSE: {rmse:.2f}px",
                (20, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (180, 255, 180),
                2,
                cv2.LINE_AA,
            )

        return out



