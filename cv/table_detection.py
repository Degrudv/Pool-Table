"""Table boundary detection using Canny + Hough with manual fallback."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

import cv2
import numpy as np


def _line_angle_deg(x1: int, y1: int, x2: int, y2: int) -> float:
    return math.degrees(math.atan2(y2 - y1, x2 - x1))


def _order_corners(points: np.ndarray) -> np.ndarray:
    pts = points.astype(np.float32)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).flatten()
    ordered = np.zeros((4, 2), dtype=np.float32)
    ordered[0] = pts[np.argmin(s)]  # top-left
    ordered[2] = pts[np.argmax(s)]  # bottom-right
    ordered[1] = pts[np.argmin(d)]  # top-right
    ordered[3] = pts[np.argmax(d)]  # bottom-left
    return ordered


def _intersect(l1: tuple[float, float], l2: tuple[float, float]) -> tuple[float, float] | None:
    # line as y = m*x + b, where m can be inf represented by large sentinel
    m1, b1 = l1
    m2, b2 = l2
    if abs(m1 - m2) < 1e-6:
        return None
    if abs(m1) > 1e5:
        x = b1
        y = m2 * x + b2
        return float(x), float(y)
    if abs(m2) > 1e5:
        x = b2
        y = m1 * x + b1
        return float(x), float(y)
    x = (b2 - b1) / (m1 - m2)
    y = m1 * x + b1
    return float(x), float(y)


def _line_params(x1: int, y1: int, x2: int, y2: int) -> tuple[float, float]:
    if abs(x2 - x1) < 1e-6:
        return 1e6, float(x1)
    m = (y2 - y1) / (x2 - x1)
    b = y1 - m * x1
    return float(m), float(b)


@dataclass(slots=True)
class TableDetectionResult:
    corners: np.ndarray | None
    lines: list[tuple[int, int, int, int]]
    edge_image: np.ndarray


class TableBoundaryDetector:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.manual_corners: np.ndarray | None = None

    def set_manual_corners(self, corners: np.ndarray) -> None:
        self.manual_corners = _order_corners(corners)

    def detect(self, frame: np.ndarray) -> TableDetectionResult:
        if self.manual_corners is not None:
            return TableDetectionResult(self.manual_corners.copy(), [], np.zeros(frame.shape[:2], dtype=np.uint8))

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        canny_low = int(self.cfg.get("canny_low", 50))
        canny_high = int(self.cfg.get("canny_high", 140))
        edges = cv2.Canny(blur, canny_low, canny_high)

        lines_p = cv2.HoughLinesP(
            edges,
            1,
            np.pi / 180.0,
            threshold=int(self.cfg.get("hough_threshold", 90)),
            minLineLength=int(self.cfg.get("min_line_length", 300)),
            maxLineGap=int(self.cfg.get("max_line_gap", 20)),
        )

        if lines_p is None:
            return TableDetectionResult(None, [], edges)

        angle_tol = float(self.cfg.get("angle_tolerance_deg", 20))
        horizontals: list[tuple[int, int, int, int]] = []
        verticals: list[tuple[int, int, int, int]] = []

        lines: list[tuple[int, int, int, int]] = []
        for line in lines_p[:, 0, :]:
            x1, y1, x2, y2 = map(int, line.tolist())
            angle = abs(_line_angle_deg(x1, y1, x2, y2))
            lines.append((x1, y1, x2, y2))
            if angle < angle_tol or angle > (180 - angle_tol):
                horizontals.append((x1, y1, x2, y2))
            elif abs(angle - 90) < angle_tol:
                verticals.append((x1, y1, x2, y2))

        if len(horizontals) < 2 or len(verticals) < 2:
            return TableDetectionResult(None, lines, edges)

        top = min(horizontals, key=lambda l: (l[1] + l[3]) * 0.5)
        bottom = max(horizontals, key=lambda l: (l[1] + l[3]) * 0.5)
        left = min(verticals, key=lambda l: (l[0] + l[2]) * 0.5)
        right = max(verticals, key=lambda l: (l[0] + l[2]) * 0.5)

        lt = _intersect(_line_params(*top), _line_params(*left))
        rt = _intersect(_line_params(*top), _line_params(*right))
        rb = _intersect(_line_params(*bottom), _line_params(*right))
        lb = _intersect(_line_params(*bottom), _line_params(*left))

        if None in (lt, rt, rb, lb):
            return TableDetectionResult(None, lines, edges)

        corners = np.array([lt, rt, rb, lb], dtype=np.float32)
        h, w = frame.shape[:2]
        corners[:, 0] = np.clip(corners[:, 0], 0, w - 1)
        corners[:, 1] = np.clip(corners[:, 1], 0, h - 1)

        return TableDetectionResult(_order_corners(corners), lines, edges)
