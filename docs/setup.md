# Setup Guide (Windows, USB RGB camera + projector)

## 1) Hardware mounting
- Camera placement: fixed overhead near one end rail at ~30 degrees downward tilt.
- Requirement: full playable area + all 6 pockets visible in one frame.
- Camera must be rigidly mounted (no wobble); any movement requires recalibration.
- Projector should fully cover the playable area at 1080p or higher.

## 2) Python environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

## 3) Configure source and baseline
Edit `configs/default.yaml`:
- `camera.source`: camera index (e.g. `0`) or file path.
- `camera.width/height/fps` for your device.
- `projector.width/height` to target projector mode.
- `renderer.default_profile`: `HIGH`, `MEDIUM`, or `LOW`.

## 4) Run CV process
```powershell
python -m cv.main --config configs/default.yaml --preview
```

## 5) Run renderer
### Unreal (Primary)
One-time bootstrap:
```powershell
.\scripts\bootstrap_unreal.ps1
```
Then launch editor and project:
```powershell
.\scripts\run_unreal.ps1
```
Quick launch CV + Unreal together:
```powershell
.\scripts\run_all_unreal.ps1
```

### OpenGL (Fallback)
```powershell
python -m renderer_opengl.main --config configs/default.yaml
```

## 6) Runtime controls
- Debug hotkey: `F1` (or `D` fallback in CV preview) toggles tuning interface.
- Debug-mode keys:
  - `S`: save current runtime-tuned config to `configs/default.yaml`
  - `L`: reload config from disk
- OpenGL dev keys (send control commands):
  - `1/2/3`: Low/Medium/High profile
  - `A`: toggle aim assist
  - `R`: quick recalibration (fiducial)
  - `C`: full manual calibration

## 7) Performance profiles
- `HIGH`: full effects, max fidelity.
- `MEDIUM`: reduced shader complexity/particles and CV scale.
- `LOW`: aggressive reduction for mini PC or thermally constrained setups.

Tune under `performance_profiles` in `configs/default.yaml`:
- `cv_scale`
- `cv_fps_cap`
- `trail_length`
- `particle_budget`
- `shader_quality`
