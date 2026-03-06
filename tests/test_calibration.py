from pathlib import Path
import cv2
import numpy as np

from cv.calibration import CalibrationManager


def test_calibration_bootstrap_and_rectify(tmp_path: Path):
    calib_file = tmp_path / "calib.yaml"
    mgr = CalibrationManager(calib_file, table_size_px=(1000, 500), projector_size_px=(1920, 1080))

    corners = np.array([[10, 20], [1010, 30], [1000, 530], [0, 520]], dtype=np.float32)
    mgr.bootstrap_from_detected_table(corners)

    assert mgr.has_cam_to_table()
    assert mgr.data.valid


def test_drift_watchdog(tmp_path: Path):
    calib_file = tmp_path / "calib.yaml"
    mgr = CalibrationManager(calib_file, table_size_px=(1000, 500), projector_size_px=(1920, 1080))

    corners = np.array([[0, 0], [999, 0], [999, 499], [0, 499]], dtype=np.float32)
    mgr.bootstrap_from_detected_table(corners)

    # Large offset should trigger after debounce frames.
    bad = corners + np.array([50.0, 50.0], dtype=np.float32)
    for _ in range(4):
        needs, _ = mgr.drift_watchdog(bad, max_rmse=5.0, debounce_frames=3)
    assert needs


def test_resolution_change_rescales_cam_homography(tmp_path: Path):
    calib_file = tmp_path / "calib.yaml"
    mgr = CalibrationManager(calib_file, table_size_px=(1000, 500), projector_size_px=(1920, 1080))

    corners = np.array([[100, 80], [900, 100], [920, 520], [80, 500]], dtype=np.float32)
    assert mgr.bootstrap_from_detected_table(corners, frame_shape=(600, 1000))

    h_old = mgr.data.h_cam_to_table.copy()

    changed = mgr.ensure_camera_frame_compatibility((1200, 2000))
    assert changed
    assert mgr.data.camera_frame_width == 2000
    assert mgr.data.camera_frame_height == 1200

    old_pt = np.array([[[500.0, 300.0]]], dtype=np.float32)
    new_pt = np.array([[[1000.0, 600.0]]], dtype=np.float32)

    expected = np.squeeze(cv2.perspectiveTransform(old_pt, h_old), axis=0)
    actual = np.squeeze(cv2.perspectiveTransform(new_pt, mgr.data.h_cam_to_table), axis=0)
    assert np.allclose(actual, expected, atol=1.5)
