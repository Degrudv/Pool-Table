# AR Pool Table

Real-time RGB-only AR pool table system with:
- Python CV tracking pipeline (`cv/`)
- Unreal Engine primary renderer bridge (`renderer_unreal/`)
- OpenGL fallback renderer (`renderer_opengl/`)
- UDP JSON IPC contract (`ipc/schema/`)

## Architecture Overview (1 page)

### Runtime topology
1. `cv/main.py` captures camera frames, rectifies perspective, detects table/balls/cue, tracks state, and publishes `PoolState` UDP JSON at real-time frame rate.
2. Primary renderer: Unreal Engine (`renderer_unreal`) receives `PoolState` packets and drives procedural themes + Niagara reactive effects.
3. Fallback renderer: `renderer_opengl/main.py` renders the same state via ModernGL shader pipeline.
4. Optional control commands (`SET_THEME`, `SET_PROFILE`, `RUN_QUICK_RECAL`, etc.) are sent on a second UDP channel back to CV.

### Source reconciliation
- Source 2 architecture is retained for robustness: setup module, motion categorization, state-machine-driven runtime, and calibration persistence/drift checks.
- Source 1 RGB methods are retained for sensing/math: Canny+Hough boundary extraction, cue ROI + Hough line, and trajectory reflection math.
- Depth-based segmentation from Source 2 is adapted to RGB frame differencing + illumination-normalized circle/contour detection.

### Core behavior
- Continuous live tracking during play (not stop-only), with hysteresis-driven states:
  `IDLE -> AIMING -> SHOT_IN_PROGRESS -> SETTLE -> IDLE` and `MENU_CALIBRATION`.
- Two calibration modes: manual corner calibration and quick 3-ball fiducial recalibration.
- Drift watchdog triggers recalibration prompt when reprojection error remains above threshold.
- Non-intrusive UI triggers for menu/calibration: no-motion + fiducial primary; hover fallback.

## Quick Start
1. Install Python 3.11+.
2. Install dependencies:
   `python -m pip install -e .`
3. Run CV pipeline:
   `python -m cv.main --config configs/default.yaml --preview`
4. Run OpenGL fallback renderer in another terminal:
   `python -m renderer_opengl.main --config configs/default.yaml`
5. Bootstrap Unreal content and build once:
   `.\scripts\bootstrap_unreal.ps1`
6. Run Unreal primary renderer:
   `.\scripts\run_unreal.ps1`

Detailed setup/calibration/troubleshooting:
- [docs/setup.md](docs/setup.md)
- [docs/calibration_guide.md](docs/calibration_guide.md)
- [docs/troubleshooting.md](docs/troubleshooting.md)
- [docs/unreal_visuals.md](docs/unreal_visuals.md)
