"""Cue line detection near the cue ball using ROI subtraction and Hough filtering."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from .types import BallTrack, CueEstimate


@dataclass(slots=True)
class CueDebug:
    mask: np.ndarray
    lines: list[tuple[int, int, int, int]]


class CueDetector:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.reference_gray: np.ndarray | None = None

    def set_reference(self, frame: np.ndarray) -> None:
        self.reference_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    def detect(self, frame: np.ndarray, cue_ball: BallTrack | None) -> tuple[CueEstimate, CueDebug]:
        empty = np.zeros(frame.shape[:2], dtype=np.uint8)
        if cue_ball is None or self.reference_gray is None:
            return CueEstimate(), CueDebug(mask=empty, lines=[])

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        roi_size = int(self.cfg.get("roi_size_px", 190))
        cx = int(round(cue_ball.x))
        cy = int(round(cue_ball.y))

        x0 = max(0, cx - roi_size)
        y0 = max(0, cy - roi_size)
        x1 = min(gray.shape[1], cx + roi_size)
        y1 = min(gray.shape[0], cy + roi_size)

        if x1 - x0 < 20 or y1 - y0 < 20:
            return CueEstimate(), CueDebug(mask=empty, lines=[])

        roi_cur = gray[y0:y1, x0:x1]
        roi_ref = self.reference_gray[y0:y1, x0:x1]
        diff = cv2.absdiff(roi_cur, roi_ref)

        threshold = int(self.cfg.get("threshold", 35))
        _, mask = cv2.threshold(diff, threshold, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=1)

        lines_p = cv2.HoughLinesP(
            mask,
            1,
            np.pi / 180.0,
            threshold=25,
            minLineLength=int(self.cfg.get("min_line_length", 60)),
            maxLineGap=int(self.cfg.get("max_line_gap", 12)),
        )

        if lines_p is None:
            full_mask = np.zeros_like(gray, dtype=np.uint8)
            full_mask[y0:y1, x0:x1] = mask
            return CueEstimate(), CueDebug(mask=full_mask, lines=[])

        max_proximity = float(self.cfg.get("cue_ball_proximity_px", 220.0))
        best_line = None
        best_score = -1.0
        candidates: list[tuple[int, int, int, int]] = []

        for l in lines_p[:, 0, :]:
            x1l, y1l, x2l, y2l = map(int, l.tolist())
            x1g, y1g = x1l + x0, y1l + y0
            x2g, y2g = x2l + x0, y2l + y0
            candidates.append((x1g, y1g, x2g, y2g))

            d1 = float(np.hypot(x1g - cue_ball.x, y1g - cue_ball.y))
            d2 = float(np.hypot(x2g - cue_ball.x, y2g - cue_ball.y))
            if min(d1, d2) > max_proximity:
                continue

            length = float(np.hypot(x2g - x1g, y2g - y1g))
            score = length - 0.25 * min(d1, d2)
            if score > best_score:
                best_score = score
                best_line = (x1g, y1g, x2g, y2g)

        full_mask = np.zeros_like(gray, dtype=np.uint8)
        full_mask[y0:y1, x0:x1] = mask
        if best_line is None:
            return CueEstimate(), CueDebug(mask=full_mask, lines=candidates)

        x1g, y1g, x2g, y2g = best_line
        d1 = float(np.hypot(x1g - cue_ball.x, y1g - cue_ball.y))
        d2 = float(np.hypot(x2g - cue_ball.x, y2g - cue_ball.y))
        tip = (x1g, y1g) if d1 < d2 else (x2g, y2g)

        line_len = float(np.hypot(x2g - x1g, y2g - y1g))
        motion_density = float(np.count_nonzero(mask)) / float(mask.size)
        confidence = max(0.0, min(1.0, 0.7 * (line_len / max(50.0, roi_size)) + 0.3 * min(1.0, motion_density * 6.0)))

        return (
            CueEstimate(
                detected=True,
                line=(float(x1g), float(y1g), float(x2g), float(y2g)),
                tip=(float(tip[0]), float(tip[1])),
                confidence=confidence,
            ),
            CueDebug(mask=full_mask, lines=candidates),
        )
