"""Pocket event detection using ROI and disappearance logic."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .types import BallTrack, PocketEvent


@dataclass(slots=True)
class _History:
    prev_xy: tuple[float, float]
    last_xy: tuple[float, float]


class PocketDetector:
    def __init__(self, pockets: list[dict[str, float]], disappearance_frames: int = 10) -> None:
        self.pockets = pockets
        self.disappearance_frames = disappearance_frames
        self.history: dict[int, _History] = {}

    def update_tracks(self, tracks: list[BallTrack]) -> None:
        for tr in tracks:
            if tr.id in self.history:
                h = self.history[tr.id]
                self.history[tr.id] = _History(prev_xy=h.last_xy, last_xy=(tr.x, tr.y))
            else:
                self.history[tr.id] = _History(prev_xy=(tr.x, tr.y), last_xy=(tr.x, tr.y))

    def detect_events(self, lost_tracks: list[BallTrack], timestamp_ms: float) -> list[PocketEvent]:
        events: list[PocketEvent] = []
        for tr in lost_tracks:
            hist = self.history.get(tr.id)
            if hist is None:
                continue

            best = self._best_pocket(hist.prev_xy, hist.last_xy, tr.r)
            if best is None:
                continue

            pocket, confidence = best
            events.append(
                PocketEvent(
                    type="BALL_POTTED",
                    timestamp_ms=timestamp_ms,
                    pocket_id=str(pocket["id"]),
                    ball_id=tr.id,
                    confidence=confidence,
                    payload={"x": float(pocket["x"]), "y": float(pocket["y"]), "ball_id": float(tr.id)},
                )
            )
            self.history.pop(tr.id, None)
        return events

    def _best_pocket(self, p0: tuple[float, float], p1: tuple[float, float], radius: float) -> tuple[dict[str, float], float] | None:
        best = None
        best_score = 0.0

        a = np.array(p0, dtype=np.float32)
        b = np.array(p1, dtype=np.float32)
        ab = b - a
        den = float(np.dot(ab, ab))

        for pocket in self.pockets:
            center = np.array([pocket["x"], pocket["y"]], dtype=np.float32)
            pr = float(pocket["r"])

            dist_end = float(np.linalg.norm(center - b))
            inside_end = dist_end <= (pr + radius * 0.45)

            crossing = False
            if den > 1e-6:
                t = float(np.dot(center - a, ab) / den)
                t = max(0.0, min(1.0, t))
                closest = a + t * ab
                d = float(np.linalg.norm(center - closest))
                crossing = d <= (pr + radius * 0.2)

            if not inside_end and not crossing:
                continue

            confidence = 0.45
            if inside_end:
                confidence += 0.35
            if crossing:
                confidence += 0.2
            confidence = min(1.0, confidence)

            if confidence > best_score:
                best_score = confidence
                best = pocket

        if best is None:
            return None
        return best, best_score
