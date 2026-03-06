"""RGB ball detection with circle proposals and confidence fusion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from .types import BallDetection


@dataclass(slots=True)
class BallDetectionDebug:
    preprocessed: np.ndarray
    circles: list[tuple[float, float, float]]


class BallDetector:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.clahe = cv2.createCLAHE(
            clipLimit=float(cfg.get("illumination", {}).get("clahe_clip", 2.5)),
            tileGridSize=(
                int(cfg.get("illumination", {}).get("clahe_grid", 8)),
                int(cfg.get("illumination", {}).get("clahe_grid", 8)),
            ),
        )

    def _preprocess(self, frame: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        v_eq = self.clahe.apply(v)
        hsv_eq = cv2.merge([h, s, v_eq])
        bgr_eq = cv2.cvtColor(hsv_eq, cv2.COLOR_HSV2BGR)
        gray = cv2.cvtColor(bgr_eq, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (7, 7), 0)
        return bgr_eq, gray

    def detect(self, frame: np.ndarray) -> tuple[list[BallDetection], BallDetectionDebug]:
        bgr_eq, gray = self._preprocess(frame)
        circles = cv2.HoughCircles(
            gray,
            cv2.HOUGH_GRADIENT,
            dp=float(self.cfg.get("hough_dp", 1.2)),
            minDist=float(self.cfg.get("hough_min_dist", 24)),
            param1=float(self.cfg.get("hough_param1", 100)),
            param2=float(self.cfg.get("hough_param2", 18)),
            minRadius=int(self.cfg.get("min_radius", 8)),
            maxRadius=int(self.cfg.get("max_radius", 24)),
        )

        detections: list[BallDetection] = []
        circles_debug: list[tuple[float, float, float]] = []
        if circles is None:
            return detections, BallDetectionDebug(preprocessed=gray, circles=circles_debug)

        circles_arr = np.round(circles[0, :]).astype(int)
        min_conf = float(self.cfg.get("min_confidence", 0.25))
        min_circularity = float(self.cfg.get("min_circularity", 0.65))

        for cx, cy, r in circles_arr:
            if r <= 0:
                continue
            x0 = max(0, cx - r)
            y0 = max(0, cy - r)
            x1 = min(gray.shape[1], cx + r)
            y1 = min(gray.shape[0], cy + r)
            roi = gray[y0:y1, x0:x1]
            if roi.size == 0:
                continue

            edges = cv2.Canny(roi, 40, 120)
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            circularity = 0.0
            if contours:
                c = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(c)
                per = cv2.arcLength(c, True)
                if per > 1e-6:
                    circularity = float(4.0 * np.pi * area / (per * per))

            mask = np.zeros_like(gray, dtype=np.uint8)
            cv2.circle(mask, (cx, cy), r, 255, -1)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            hch, sch, vch = cv2.split(hsv)
            mean_s = float(cv2.mean(sch, mask=mask)[0])
            mean_v = float(cv2.mean(vch, mask=mask)[0])
            cue_score = max(0.0, min(1.0, (mean_v / 255.0) * (1.0 - mean_s / 255.0)))

            geometry_score = max(0.0, min(1.0, circularity / max(0.01, min_circularity)))
            confidence = 0.55 * geometry_score + 0.45 * cue_score
            if circularity < min_circularity * 0.65:
                confidence *= 0.5

            if confidence >= min_conf:
                detections.append(
                    BallDetection(
                        x=float(cx),
                        y=float(cy),
                        r=float(r),
                        confidence=float(confidence),
                        is_cue_candidate=cue_score > 0.58,
                    )
                )
                circles_debug.append((float(cx), float(cy), float(r)))

        return detections, BallDetectionDebug(preprocessed=gray, circles=circles_debug)
