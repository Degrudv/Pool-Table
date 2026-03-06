"""Shared runtime types for CV and renderer integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class SystemState(str, Enum):
    IDLE = "IDLE"
    AIMING = "AIMING"
    SHOT_IN_PROGRESS = "SHOT_IN_PROGRESS"
    SETTLE = "SETTLE"
    MENU_CALIBRATION = "MENU_CALIBRATION"


@dataclass(slots=True)
class CalibrationStatus:
    valid: bool = False
    rmse_px: float = 9999.0
    needs_recalibration: bool = True


@dataclass(slots=True)
class BallDetection:
    x: float
    y: float
    r: float
    confidence: float
    is_cue_candidate: bool = False


@dataclass(slots=True)
class BallTrack:
    id: int
    x: float
    y: float
    vx: float
    vy: float
    r: float
    confidence: float
    age: int = 0
    missed: int = 0
    label: str = "ball"


@dataclass(slots=True)
class CueEstimate:
    detected: bool = False
    line: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    tip: tuple[float, float] = (0.0, 0.0)
    confidence: float = 0.0


@dataclass(slots=True)
class TrajectorySegment:
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(slots=True)
class PocketEvent:
    type: str
    timestamp_ms: float
    pocket_id: str
    ball_id: int
    confidence: float
    payload: dict[str, float] = field(default_factory=dict)
