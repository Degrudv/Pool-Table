# Calibration Guide

## Calibration Modes

## A) Full manual corner calibration
Use when first installing hardware or after major movement.

1. Start CV with preview:
   `python -m cv.main --config configs/default.yaml --preview`
2. Trigger `RUN_FULL_RECAL` (OpenGL key `C`) or set command externally.
3. In the calibration window:
   - Click 4 table corners in camera image (clockwise).
   - Click 4 projector target points shown in calibration canvas (clockwise).
4. Press Enter to confirm each step.
5. Calibration is persisted to `configs/calibration.yaml`.

## B) Quick fiducial recalibration (in-game)
Use for fast drift correction.

1. Ensure no ball movement.
2. Place 3 balls at table center in configured pattern:
   - `row3` (default): straight row with known spacing.
   - `triangle3`: equilateral triangle.
3. Trigger quick recalibration (`R`) or use no-motion + fiducial menu trigger.
4. System detects 3 circles, computes corrective homography, and applies update only if fit improves and error is below threshold.

## Drift watchdog
- Runtime compares observed geometry with calibrated mapping.
- If RMSE exceeds `calibration.drift.max_rmse_px` for `debounce_frames`, event `CALIBRATION_DRIFT` is emitted and recalibration is recommended.

## Ghost fiducial marker behavior
- Expected fiducial points are defined from table center + known spacing.
- During no-motion, system checks for 3-ball pattern in central ROI.
- If detected with sufficient geometric fit, quick correction is accepted.

## Notes for 30 degree camera
- Undistortion and homography are mandatory to stabilize geometry.
- Keep camera and mount rigid; even a small shift can degrade pocket-event reliability.
- If one rail appears compressed in rectified view, re-run full calibration.
