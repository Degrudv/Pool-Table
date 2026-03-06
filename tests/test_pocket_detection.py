from cv.pocket_detection import PocketDetector
from cv.types import BallTrack


def test_pocket_event_on_lost_ball():
    pockets = [{"id": "TR", "x": 1000.0, "y": 0.0, "r": 35.0}]
    detector = PocketDetector(pockets)

    track = BallTrack(id=3, x=970.0, y=10.0, vx=10.0, vy=-2.0, r=10.0, confidence=1.0)
    detector.update_tracks([track])

    lost = [BallTrack(id=3, x=995.0, y=4.0, vx=0.0, vy=0.0, r=10.0, confidence=0.5)]
    events = detector.detect_events(lost, 1234.0)

    assert len(events) == 1
    assert events[0].type == "BALL_POTTED"
    assert events[0].pocket_id == "TR"
