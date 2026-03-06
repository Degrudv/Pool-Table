from cv.prediction import predict_cue_ball_path
from cv.types import BallTrack, CueEstimate


def test_prediction_generates_segments():
    cue_ball = BallTrack(id=1, x=300.0, y=300.0, vx=0.0, vy=0.0, r=10.0, confidence=1.0)
    cue = CueEstimate(detected=True, line=(200.0, 300.0, 290.0, 300.0), tip=(200.0, 300.0), confidence=1.0)

    result = predict_cue_ball_path(
        cue_ball=cue_ball,
        cue=cue,
        table_size=(1000, 500),
        tracks=[cue_ball],
        cfg={"max_bounces": 3, "max_length_px": 2500, "rail_padding_px": 10},
    )

    assert len(result.segments) >= 1
    first = result.segments[0]
    assert first.x2 > first.x1


def test_prediction_first_collision():
    cue_ball = BallTrack(id=1, x=100.0, y=100.0, vx=0.0, vy=0.0, r=10.0, confidence=1.0)
    target = BallTrack(id=2, x=300.0, y=100.0, vx=0.0, vy=0.0, r=10.0, confidence=1.0)
    cue = CueEstimate(detected=True, line=(40.0, 100.0, 90.0, 100.0), tip=(40.0, 100.0), confidence=1.0)

    result = predict_cue_ball_path(
        cue_ball=cue_ball,
        cue=cue,
        table_size=(1000, 500),
        tracks=[cue_ball, target],
        cfg={"max_bounces": 1, "max_length_px": 600, "rail_padding_px": 10},
    )

    assert result.first_collision is not None
    assert int(result.first_collision["ball_id"]) == 2
