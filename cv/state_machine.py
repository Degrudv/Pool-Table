"""Runtime state machine with hysteresis/debouncing for stable overlays."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .types import SystemState


@dataclass(slots=True)
class StateInputs:
    moving_ratio: float
    max_ball_speed: float
    cue_confidence: float
    menu_requested: bool


class RuntimeStateMachine:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.state = SystemState.IDLE
        self.motion_counter = 0
        self.settle_counter = 0
        self.menu_counter = 0

    def update(self, inp: StateInputs) -> SystemState:
        moving_threshold = float(self.cfg.get("moving_ratio_threshold", 0.0025))
        settle_threshold = float(self.cfg.get("settle_ratio_threshold", 0.0014))
        cue_thresh = 0.48
        shot_speed_thresh = 2.8
        settle_speed_thresh = 1.2

        if inp.menu_requested:
            self.menu_counter += 1
        else:
            self.menu_counter = max(0, self.menu_counter - 1)

        if self.menu_counter >= 6:
            self.state = SystemState.MENU_CALIBRATION
            return self.state

        if self.state == SystemState.MENU_CALIBRATION and self.menu_counter == 0:
            self.state = SystemState.IDLE

        is_moving = inp.moving_ratio > moving_threshold or inp.max_ball_speed > shot_speed_thresh
        is_settled = inp.moving_ratio < settle_threshold and inp.max_ball_speed < settle_speed_thresh

        if is_moving:
            self.motion_counter += 1
            self.settle_counter = 0
        elif is_settled:
            self.settle_counter += 1
            self.motion_counter = max(0, self.motion_counter - 1)
        else:
            self.motion_counter = max(0, self.motion_counter - 1)
            self.settle_counter = max(0, self.settle_counter - 1)

        if self.motion_counter >= 3:
            self.state = SystemState.SHOT_IN_PROGRESS
            return self.state

        if self.state == SystemState.SHOT_IN_PROGRESS and self.settle_counter >= 4:
            self.state = SystemState.SETTLE
            return self.state

        if self.state == SystemState.SETTLE and self.settle_counter >= 8:
            if inp.cue_confidence > cue_thresh:
                self.state = SystemState.AIMING
            else:
                self.state = SystemState.IDLE
            return self.state

        if self.state in (SystemState.IDLE, SystemState.AIMING):
            if inp.cue_confidence > cue_thresh and inp.max_ball_speed < settle_speed_thresh:
                self.state = SystemState.AIMING
            elif inp.cue_confidence < cue_thresh * 0.6:
                self.state = SystemState.IDLE

        return self.state
