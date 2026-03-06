# Troubleshooting

## CV process starts but detects no balls
- Increase `detection.balls.hough_param2` sensitivity downward (debug slider).
- Verify frame illumination and disable strong projector glare during setup.
- Ensure table is fully within frame and calibration has been bootstrapped.

## Cue line flickers or false positives
- Raise `detection.cue.threshold`.
- Ensure cue reference frame updates only in settled states (already implemented).
- Reduce hand overlap near cue-ball ROI if possible.

## Table boundaries are unstable
- Tune `detection.table.canny_low/high` and `hough_threshold`.
- Use manual full calibration and lock corners.
- Confirm camera is not vibrating.

## Frequent drift warnings
- Check camera mount rigidity.
- Re-run full calibration.
- Increase `calibration.drift.debounce_frames` slightly for noisy environments.

## Pocket celebration not triggering
- Enable pocket overlay to verify pocket ROI alignment.
- Increase pocket radius (`table.pocket_radius_px`) if necessary.
- Confirm track-loss behavior is occurring (ball exits and disappears near pocket).
- In Unreal, assign `PocketCelebrationSystem` on `AARPoolVisualizerActor`.

## OpenGL renderer fails to start
- Install GPU drivers and required packages:
  - `moderngl`, `glfw`
- Test with windowed mode by setting `projector.fullscreen: false`.

## Unreal receiver has no updates
- Confirm UE listener port matches CV stream (`5005`).
- Check local firewall rules for UDP localhost.
- Verify `AARPoolVisualizerActor` exists and receiver component is active.
- Ensure `ThemeParameterCollection` is set to `/Game/ARPool/MPC_ARPoolTheme`.

## Unreal bootstrap script fails with path error
- Use forward slashes for `-ExecutePythonScript` path.
- Example:
  - `"-ExecutePythonScript=C:/.../renderer_unreal/Scripts/setup_project.py"`
- Backslashes can inject `\r` (carriage return) and break script loading.

## Visual effects stop after a few frames
- Check that CV process is still publishing state packets.
- `AARPoolVisualizerActor` deactivates live FX when packet age exceeds timeout (`PacketTimeoutSeconds`).
- Increase timeout slightly (for example `0.7`) only if your system has intermittent frame spikes.

## Runtime tuning not saving
- Toggle debug UI on.
- Press `S` in CV preview window.
- Verify write permission to `configs/default.yaml`.
