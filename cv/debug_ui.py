"""Runtime tuning interface with live OpenCV trackbars and overlay toggles."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2

from .config import load_config, save_config


class DebugTuner:
    def __init__(self, config: dict[str, Any], config_path: str | Path) -> None:
        self.config = config
        self.config_path = Path(config_path)
        self.window = "ARPool Debug"
        self.visible = False
        self._created = False

    def toggle(self) -> None:
        self.visible = not self.visible
        if self.visible:
            self._ensure_window()
        else:
            if self._created:
                cv2.destroyWindow(self.window)
                self._created = False

    def _ensure_window(self) -> None:
        if self._created:
            return

        cv2.namedWindow(self.window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window, 520, 640)

        cv2.createTrackbar("canny_low", self.window, int(self.config["detection"]["table"]["canny_low"]), 255, lambda v: None)
        cv2.createTrackbar("canny_high", self.window, int(self.config["detection"]["table"]["canny_high"]), 255, lambda v: None)
        cv2.createTrackbar("table_hough", self.window, int(self.config["detection"]["table"]["hough_threshold"]), 200, lambda v: None)
        cv2.createTrackbar("ball_hough2", self.window, int(self.config["detection"]["balls"]["hough_param2"]), 80, lambda v: None)
        cv2.createTrackbar("cue_thresh", self.window, int(self.config["detection"]["cue"]["threshold"]), 255, lambda v: None)
        cv2.createTrackbar("motion_thresh", self.window, int(self.config["detection"]["motion"]["binary_threshold"]), 255, lambda v: None)

        overlays = self.config["debug"]["overlays"]
        cv2.createTrackbar("ov_balls", self.window, 1 if overlays["balls"] else 0, 1, lambda v: None)
        cv2.createTrackbar("ov_table", self.window, 1 if overlays["table_boundary"] else 0, 1, lambda v: None)
        cv2.createTrackbar("ov_cue", self.window, 1 if overlays["cue_line"] else 0, 1, lambda v: None)
        cv2.createTrackbar("ov_traj", self.window, 1 if overlays["trajectory"] else 0, 1, lambda v: None)
        cv2.createTrackbar("ov_pocket", self.window, 1 if overlays["pocket_zones"] else 0, 1, lambda v: None)
        cv2.createTrackbar("ov_homo", self.window, 1 if overlays["homography_metrics"] else 0, 1, lambda v: None)

        self._created = True

    def apply_live_values(self) -> None:
        if not self.visible or not self._created:
            return

        table_cfg = self.config["detection"]["table"]
        balls_cfg = self.config["detection"]["balls"]
        cue_cfg = self.config["detection"]["cue"]
        motion_cfg = self.config["detection"]["motion"]

        table_cfg["canny_low"] = cv2.getTrackbarPos("canny_low", self.window)
        table_cfg["canny_high"] = cv2.getTrackbarPos("canny_high", self.window)
        table_cfg["hough_threshold"] = cv2.getTrackbarPos("table_hough", self.window)
        balls_cfg["hough_param2"] = max(1, cv2.getTrackbarPos("ball_hough2", self.window))
        cue_cfg["threshold"] = cv2.getTrackbarPos("cue_thresh", self.window)
        motion_cfg["binary_threshold"] = cv2.getTrackbarPos("motion_thresh", self.window)

        overlays = self.config["debug"]["overlays"]
        overlays["balls"] = bool(cv2.getTrackbarPos("ov_balls", self.window))
        overlays["table_boundary"] = bool(cv2.getTrackbarPos("ov_table", self.window))
        overlays["cue_line"] = bool(cv2.getTrackbarPos("ov_cue", self.window))
        overlays["trajectory"] = bool(cv2.getTrackbarPos("ov_traj", self.window))
        overlays["pocket_zones"] = bool(cv2.getTrackbarPos("ov_pocket", self.window))
        overlays["homography_metrics"] = bool(cv2.getTrackbarPos("ov_homo", self.window))

    def handle_key(self, key: int) -> None:
        if key in (ord("s"), ord("S")):
            save_config(self.config_path, self.config)
        elif key in (ord("l"), ord("L")):
            loaded = load_config(self.config_path)
            self.config.clear()
            self.config.update(loaded)
            if self.visible:
                # Rebuild window to match loaded values.
                cv2.destroyWindow(self.window)
                self._created = False
                self._ensure_window()
