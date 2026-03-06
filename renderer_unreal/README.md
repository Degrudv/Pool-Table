# Unreal Renderer (Primary)

This folder provides the Unreal Engine 5 primary rendering path for AR Pool.

## What is implemented
- UE5 project shell (`ARPoolUnreal.uproject`) with a minimal game module so UnrealBuildTool can generate and compile targets.
- Plugin source (`ARPoolBridge`) with a UDP JSON receiver component and Blueprint-visible state structs.
- Visualizer actor (`AARPoolVisualizerActor`) with:
  - Projection surface mesh and dynamic theme material switching.
  - Material parameter collection updates every frame (theme/profile/cue/trajectory/balls/collision/packet age).
  - Ball trail Niagara pool, speed-gated ripple spawning, and pocket celebration spawns.
  - Packet timeout handling that deactivates live FX on stale state.
- Editor Python bootstrap script that creates:
  - `MPC_ARPoolTheme`
  - `M_ThemeMaster`
  - `MI_Theme_*` (8 theme instances)

## Verified on this machine
- UE 5.3 detected at `C:\Program Files\Epic Games\UE_5.3`.
- Visual Studio 2022 Build Tools + Windows SDK installed.
- .NET Framework 4.8.1 Developer Pack (NetFxSDK) installed.
- Successful build command:
  - `Build.bat ARPoolUnrealEditor Win64 Development -Project=...ARPoolUnreal.uproject`
- Successful Python bootstrap commandlet creating:
  - `renderer_unreal/Content/ARPool/MPC_ARPoolTheme.uasset`
  - `renderer_unreal/Content/ARPool/Materials/M_ThemeMaster.uasset`
  - `renderer_unreal/Content/ARPool/Materials/MI_Theme_*.uasset`

## Runtime architecture
- Python CV process publishes `PoolState` packets to `127.0.0.1:5005`.
- Unreal scene contains `AARPoolVisualizerActor` with `UARPoolUDPReceiverComponent`.
- Unreal materials/Niagara consume live state to render:
  - 8 themes: water, neon grid, galaxy, lava, cyberpunk, blueprint, ice, classic felt.
  - Reactive ripples/trails, cue/prediction channels, and pocket celebrations.

## Build/setup commands
### One-command bootstrap (from repo root)
`.\scripts\bootstrap_unreal.ps1`

### Generate project files
`C:\Program Files\Epic Games\UE_5.3\Engine\Build\BatchFiles\Build.bat -projectfiles -project="<repo>\renderer_unreal\ARPoolUnreal.uproject" -game -rocket -progress`

### Build editor target
`C:\Program Files\Epic Games\UE_5.3\Engine\Build\BatchFiles\Build.bat ARPoolUnrealEditor Win64 Development -Project="<repo>\renderer_unreal\ARPoolUnreal.uproject" -WaitMutex -FromMsBuild`

### Run bootstrap script (headless)
`C:\Program Files\Epic Games\UE_5.3\Engine\Binaries\Win64\UnrealEditor-Cmd.exe "C:/.../renderer_unreal/ARPoolUnreal.uproject" "-ExecutePythonScript=C:/.../renderer_unreal/Scripts/setup_project.py" -unattended -NullRHI -NoSplash -stdout -FullStdOutLogOutput`

Important: use forward slashes in `-ExecutePythonScript` path. Backslashes can turn `\r` into a carriage return and break script loading.

## Editor wiring (one-time)
1. Open `renderer_unreal/ARPoolUnreal.uproject`.
2. Place `AARPoolVisualizerActor` in the persistent level.
3. Set `ThemeParameterCollection` to `/Game/ARPool/MPC_ARPoolTheme`.
4. (Optional but recommended) assign Niagara systems:
   - `BallTrailSystem`
   - `BallRippleSystem`
   - `PocketCelebrationSystem`
5. Position/scale `ProjectionSurface` to match your projector table UV mapping.

## Material parameter names (for theme graph)
- Scalars: `ThemeId`, `ProfileQuality`, `BallCount`, `CueDetected`, `CueConfidence`, `PacketAgeSec`, `FirstCollisionValid`
- Vectors: `TableSize`, `CueLine`, `CueTip`, `PredSeg1`, `PredSeg2`, `PredSeg3`, `FirstCollision`, `Ball01`..`Ball08`

## Notes
- Visual content remains procedural/original only; no marketplace packs are required.
- OpenGL fallback renderer remains available when Unreal is unavailable.
