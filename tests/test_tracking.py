from cv.tracking import BallTracker
from cv.types import BallDetection


def test_tracker_stable_ids():
    tracker = BallTracker(
        {
            "max_disappeared_frames": 5,
            "max_match_distance_px": 50,
            "process_noise": 0.6,
            "measurement_noise": 5.0,
            "velocity_alpha": 0.65,
        }
    )

    d1 = [BallDetection(x=100.0, y=120.0, r=10.0, confidence=0.9)]
    t1 = tracker.update(d1)
    assert len(t1) == 1
    tid = t1[0].id

    d2 = [BallDetection(x=105.0, y=120.0, r=10.0, confidence=0.92)]
    t2 = tracker.update(d2)
    assert len(t2) == 1
    assert t2[0].id == tid
