"""Kalman + association tracker with stable IDs and confidence decay."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from .types import BallDetection, BallTrack

try:
    from scipy.optimize import linear_sum_assignment
except Exception:  # pragma: no cover - fallback path
    linear_sum_assignment = None


@dataclass(slots=True)
class _TrackState:
    id: int
    kf: cv2.KalmanFilter
    r: float
    confidence: float
    age: int = 0
    missed: int = 0
    label: str = "ball"


class BallTracker:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.next_id = 1
        self.tracks: dict[int, _TrackState] = {}
        self.recently_lost: list[BallTrack] = []

    def _new_kalman(self, x: float, y: float) -> cv2.KalmanFilter:
        kf = cv2.KalmanFilter(4, 2)
        kf.transitionMatrix = np.array(
            [[1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 1, 0], [0, 0, 0, 1]], dtype=np.float32
        )
        kf.measurementMatrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=np.float32)
        process_noise = float(self.cfg.get("process_noise", 0.6))
        measurement_noise = float(self.cfg.get("measurement_noise", 5.0))
        kf.processNoiseCov = np.eye(4, dtype=np.float32) * process_noise
        kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * measurement_noise
        kf.errorCovPost = np.eye(4, dtype=np.float32)
        kf.statePost = np.array([[x], [y], [0.0], [0.0]], dtype=np.float32)
        return kf

    def _predict_all(self) -> dict[int, tuple[float, float]]:
        predicted: dict[int, tuple[float, float]] = {}
        for tid, tr in self.tracks.items():
            state = tr.kf.predict()
            predicted[tid] = (float(state[0, 0]), float(state[1, 0]))
        return predicted

    def _associate(self, predicted: dict[int, tuple[float, float]], detections: list[BallDetection]) -> tuple[list[tuple[int, int]], set[int], set[int]]:
        track_ids = list(predicted.keys())
        det_ids = list(range(len(detections)))

        if not track_ids or not det_ids:
            return [], set(track_ids), set(det_ids)

        cost = np.zeros((len(track_ids), len(det_ids)), dtype=np.float32)
        for i, tid in enumerate(track_ids):
            px, py = predicted[tid]
            for j, did in enumerate(det_ids):
                dx = detections[did].x - px
                dy = detections[did].y - py
                cost[i, j] = float(np.hypot(dx, dy))

        max_dist = float(self.cfg.get("max_match_distance_px", 62))
        matches: list[tuple[int, int]] = []
        unmatched_tracks = set(track_ids)
        unmatched_dets = set(det_ids)

        if linear_sum_assignment is None:
            # Greedy fallback when scipy is unavailable.
            while True:
                i, j = np.unravel_index(np.argmin(cost), cost.shape)
                if cost[i, j] > max_dist:
                    break
                tid = track_ids[i]
                did = det_ids[j]
                if tid in unmatched_tracks and did in unmatched_dets:
                    matches.append((tid, did))
                    unmatched_tracks.remove(tid)
                    unmatched_dets.remove(did)
                cost[i, :] = max_dist + 1
                cost[:, j] = max_dist + 1
        else:
            rows, cols = linear_sum_assignment(cost)
            for ri, ci in zip(rows.tolist(), cols.tolist()):
                if cost[ri, ci] > max_dist:
                    continue
                tid = track_ids[ri]
                did = det_ids[ci]
                matches.append((tid, did))
                unmatched_tracks.discard(tid)
                unmatched_dets.discard(did)

        return matches, unmatched_tracks, unmatched_dets

    def update(self, detections: list[BallDetection]) -> list[BallTrack]:
        self.recently_lost = []
        predicted = self._predict_all()
        matches, unmatched_tracks, unmatched_dets = self._associate(predicted, detections)

        velocity_alpha = float(self.cfg.get("velocity_alpha", 0.65))
        for tid, did in matches:
            det = detections[did]
            tr = self.tracks[tid]
            measurement = np.array([[det.x], [det.y]], dtype=np.float32)
            prev_state = tr.kf.statePost.copy()
            corrected = tr.kf.correct(measurement)

            vx = float(corrected[2, 0])
            vy = float(corrected[3, 0])
            smooth_vx = velocity_alpha * vx + (1.0 - velocity_alpha) * float(prev_state[2, 0])
            smooth_vy = velocity_alpha * vy + (1.0 - velocity_alpha) * float(prev_state[3, 0])
            tr.kf.statePost[2, 0] = smooth_vx
            tr.kf.statePost[3, 0] = smooth_vy

            tr.r = 0.8 * tr.r + 0.2 * det.r
            tr.confidence = min(1.0, 0.65 * tr.confidence + 0.35 * det.confidence)
            tr.age += 1
            tr.missed = 0

        max_missed = int(self.cfg.get("max_disappeared_frames", 24))
        for tid in list(unmatched_tracks):
            tr = self.tracks[tid]
            tr.missed += 1
            tr.age += 1
            tr.confidence *= 0.94
            if tr.missed > max_missed:
                state = tr.kf.statePost
                self.recently_lost.append(
                    BallTrack(
                        id=tid,
                        x=float(state[0, 0]),
                        y=float(state[1, 0]),
                        vx=float(state[2, 0]),
                        vy=float(state[3, 0]),
                        r=float(tr.r),
                        confidence=float(tr.confidence),
                        age=tr.age,
                        missed=tr.missed,
                        label=tr.label,
                    )
                )
                del self.tracks[tid]

        for did in unmatched_dets:
            det = detections[did]
            tid = self.next_id
            self.next_id += 1
            self.tracks[tid] = _TrackState(
                id=tid,
                kf=self._new_kalman(det.x, det.y),
                r=det.r,
                confidence=det.confidence,
                age=1,
                missed=0,
                label="cue_ball" if det.is_cue_candidate else "ball",
            )

        out: list[BallTrack] = []
        for tid, tr in self.tracks.items():
            state = tr.kf.statePost
            out.append(
                BallTrack(
                    id=tid,
                    x=float(state[0, 0]),
                    y=float(state[1, 0]),
                    vx=float(state[2, 0]),
                    vy=float(state[3, 0]),
                    r=float(tr.r),
                    confidence=float(tr.confidence),
                    age=tr.age,
                    missed=tr.missed,
                    label=tr.label,
                )
            )

        return out

    def consume_recently_lost(self) -> list[BallTrack]:
        lost = self.recently_lost
        self.recently_lost = []
        return lost
