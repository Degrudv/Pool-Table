# Unreal Visual Design Spec (Primary Renderer)

This document defines the Unreal visual implementation and the runtime data channels now wired.

## Theme stack (8 procedural themes)
1. Water/Ripples
2. Neon Grid
3. Galaxy
4. Lava
5. Cyberpunk
6. Blueprint
7. Ice
8. Classic Felt Enhancement

Theme assets are generated as material instances:
- `/Game/ARPool/Materials/MI_Theme_water`
- `/Game/ARPool/Materials/MI_Theme_neon_grid`
- `/Game/ARPool/Materials/MI_Theme_galaxy`
- `/Game/ARPool/Materials/MI_Theme_lava`
- `/Game/ARPool/Materials/MI_Theme_cyberpunk`
- `/Game/ARPool/Materials/MI_Theme_blueprint`
- `/Game/ARPool/Materials/MI_Theme_ice`
- `/Game/ARPool/Materials/MI_Theme_classic_felt`

## Reactive effects (runtime wired)
- Ball trails:
  - Actor keeps a pooled set of Niagara components.
  - Trail activation is speed-gated per ball.
- Ball ripples/splashes:
  - Ripple Niagara spawns with per-ball cooldown.
  - Spawn intensity can be driven by `User.Speed` and `User.Confidence`.
- Pocket celebrations:
  - Event-driven Niagara spawn on `BALL_POTTED`.
  - Event dedupe prevents repeated re-firing for the same event packet.

## Material parameter channels (MPC)
`/Game/ARPool/MPC_ARPoolTheme` contains:
- Scalars:
  - `ThemeId`, `ProfileQuality`, `BallCount`, `CueDetected`, `CueConfidence`, `PacketAgeSec`, `FirstCollisionValid`
- Vectors:
  - `TableSize`, `CueLine`, `CueTip`, `PredSeg1`, `PredSeg2`, `PredSeg3`, `FirstCollision`, `Ball01`..`Ball08`

These channels let the theme material graph render:
- Cue aim line and cue tip glow.
- Up to 3 trajectory segments.
- First collision marker.
- Up to 8 ball influence fields (position + speed + confidence).

## Profile quality mapping
- HIGH: `ProfileQuality = 1.0`
- MEDIUM: `ProfileQuality = 0.65`
- LOW: `ProfileQuality = 0.35`

## Stability gates
- Hold-last-state on packet jitter.
- Packet age written to `PacketAgeSec` every tick.
- FX auto-deactivation when packet age exceeds actor timeout.
- Malformed UDP packets are dropped without crashing.
