"""Motion analysis with frame differencing and running average model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np


@dataclass(slots=True)
class MotionMetrics:
    moving_ratio: float
    settled_ratio: float
    moving_mask: np.ndarray


class MotionAnalyzer:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.running_avg: np.ndarray | None = None
        self.prev_gray: np.ndarray | None = None

    def reset(self) -> None:
        self.running_avg = None
        self.prev_gray = None

    def update(self, frame: np.ndarray) -> MotionMetrics:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)

        # Camera backends/profile switches can change processing resolution at runtime.
        # Reinitialize safely instead of crashing on accumulateWeighted size mismatch.
        if (
            self.running_avg is None
            or self.prev_gray is None
            or self.running_avg.shape != blur.shape
            or self.prev_gray.shape != blur.shape
        ):
            self.running_avg = blur.astype(np.float32)
            self.prev_gray = blur
            mask = np.zeros_like(blur, dtype=np.uint8)
            return MotionMetrics(0.0, 0.0, mask)

        cv2.accumulateWeighted(blur, self.running_avg, 0.04)
        avg8 = cv2.convertScaleAbs(self.running_avg)

        diff_avg = cv2.absdiff(blur, avg8)
        diff_prev = cv2.absdiff(blur, self.prev_gray)
        self.prev_gray = blur

        combined = cv2.max(diff_avg, diff_prev)
        threshold = int(self.cfg.get("binary_threshold", 20))
        _, mask = cv2.threshold(combined, threshold, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=1)

        moving_ratio = float(np.count_nonzero(mask)) / float(mask.size)

        settled_threshold = int(max(3, threshold * 0.4))
        _, settled_mask = cv2.threshold(combined, settled_threshold, 255, cv2.THRESH_BINARY)
        settled_ratio = float(np.count_nonzero(settled_mask)) / float(settled_mask.size)

        return MotionMetrics(moving_ratio, settled_ratio, mask)
