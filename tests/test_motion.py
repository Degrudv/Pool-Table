import numpy as np

from cv.motion import MotionAnalyzer


def test_motion_analyzer_reinitializes_on_shape_change():
    analyzer = MotionAnalyzer({"binary_threshold": 20})

    f1 = np.zeros((120, 200, 3), dtype=np.uint8)
    m1 = analyzer.update(f1)
    assert m1.moving_mask.shape == (120, 200)
    assert m1.moving_ratio == 0.0

    f2 = np.full((120, 200, 3), 20, dtype=np.uint8)
    _ = analyzer.update(f2)

    # Shape change previously crashed at cv2.accumulateWeighted.
    f3 = np.full((96, 160, 3), 10, dtype=np.uint8)
    m3 = analyzer.update(f3)
    assert m3.moving_mask.shape == (96, 160)
    assert m3.moving_ratio == 0.0
