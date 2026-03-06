"""Cue-ball trajectory prediction with rail reflections."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .types import BallTrack, CueEstimate, TrajectorySegment


@dataclass(slots=True)
class PredictionResult:
    segments: list[TrajectorySegment]
    first_collision: dict[str, float] | None


def _normalize(vec: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(vec))
    if n < 1e-6:
        return np.array([0.0, 0.0], dtype=np.float32)
    return (vec / n).astype(np.float32)


def predict_cue_ball_path(
    cue_ball: BallTrack | None,
    cue: CueEstimate,
    table_size: tuple[int, int],
    tracks: list[BallTrack],
    cfg: dict[str, Any],
) -> PredictionResult:
    if cue_ball is None or not cue.detected:
        return PredictionResult([], None)

    start = np.array([cue_ball.x, cue_ball.y], dtype=np.float32)
    tip = np.array([cue.tip[0], cue.tip[1]], dtype=np.float32)

    direction = _normalize(start - tip)
    if float(np.linalg.norm(direction)) < 1e-6:
        return PredictionResult([], None)

    width, height = table_size
    padding = float(cfg.get("rail_padding_px", 18))
    max_len = float(cfg.get("max_length_px", 4000))
    max_bounces = int(cfg.get("max_bounces", 3))

    min_x, max_x = padding, width - padding
    min_y, max_y = padding, height - padding

    pos = start.copy()
    remaining = max_len
    segments: list[TrajectorySegment] = []

    for _ in range(max_bounces + 1):
        tx = np.inf
        ty = np.inf
        if abs(direction[0]) > 1e-6:
            tx = (max_x - pos[0]) / direction[0] if direction[0] > 0 else (min_x - pos[0]) / direction[0]
        if abs(direction[1]) > 1e-6:
            ty = (max_y - pos[1]) / direction[1] if direction[1] > 0 else (min_y - pos[1]) / direction[1]

        candidates = [t for t in (tx, ty) if t > 1e-4]
        if not candidates:
            break

        step = min(candidates)
        step = min(step, remaining)
        end = pos + direction * step
        segments.append(TrajectorySegment(float(pos[0]), float(pos[1]), float(end[0]), float(end[1])))
        remaining -= step
        if remaining <= 1e-3:
            break

        bounced_x = abs(step - tx) < 1e-3
        bounced_y = abs(step - ty) < 1e-3

        if bounced_x:
            direction[0] *= -1.0
        if bounced_y:
            direction[1] *= -1.0

        pos = end + direction * 1e-2

    first_collision = _predict_first_collision(segments, cue_ball, tracks)
    return PredictionResult(segments=segments, first_collision=first_collision)


def _predict_first_collision(
    segments: list[TrajectorySegment], cue_ball: BallTrack, tracks: list[BallTrack]
) -> dict[str, float] | None:
    if not segments:
        return None

    seg = segments[0]
    a = np.array([seg.x1, seg.y1], dtype=np.float32)
    b = np.array([seg.x2, seg.y2], dtype=np.float32)
    ab = b - a
    den = float(np.dot(ab, ab))
    if den < 1e-6:
        return None

    best_t = 1e9
    best: dict[str, float] | None = None
    for tr in tracks:
        if tr.id == cue_ball.id:
            continue
        c = np.array([tr.x, tr.y], dtype=np.float32)
        t = float(np.dot(c - a, ab) / den)
        if t < 0.0 or t > 1.0:
            continue
        p = a + t * ab
        d = float(np.linalg.norm(c - p))
        if d <= (tr.r + cue_ball.r) * 1.1 and t < best_t:
            best_t = t
            best = {"ball_id": float(tr.id), "x": float(p[0]), "y": float(p[1])}

    return best
