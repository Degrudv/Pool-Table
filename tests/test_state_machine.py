from cv.state_machine import RuntimeStateMachine, StateInputs
from cv.types import SystemState


def test_state_machine_shot_and_settle():
    sm = RuntimeStateMachine({"moving_ratio_threshold": 0.0025, "settle_ratio_threshold": 0.0014})

    for _ in range(4):
        st = sm.update(StateInputs(moving_ratio=0.01, max_ball_speed=4.0, cue_confidence=0.0, menu_requested=False))
    assert st == SystemState.SHOT_IN_PROGRESS

    for _ in range(10):
        st = sm.update(StateInputs(moving_ratio=0.0, max_ball_speed=0.0, cue_confidence=0.8, menu_requested=False))
    assert st in (SystemState.SETTLE, SystemState.AIMING)


def test_state_machine_menu_trigger():
    sm = RuntimeStateMachine({"moving_ratio_threshold": 0.0025, "settle_ratio_threshold": 0.0014})
    for _ in range(7):
        st = sm.update(StateInputs(moving_ratio=0.0, max_ball_speed=0.0, cue_confidence=0.0, menu_requested=True))
    assert st == SystemState.MENU_CALIBRATION
