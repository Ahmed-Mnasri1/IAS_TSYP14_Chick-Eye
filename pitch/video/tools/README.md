# Video asset prep

Run from `pitch/video`. Inputs are in `cv-feasibility/` (MVBroTrack sample 1 and our fusion replay).

| Script / step | Makes |
|---|---|
| `prep_twin.py` | `assets/twin_data.js`: 5 Hz ground-truth tracks, picks the stillest central bird |
| `chicken_geo.py` (Blender, headless) | `assets/chicken_geo.js` from `pitch/deck/src/assets/models/chicken.glb` |
| `build_three.sh` | `assets/lib/three.iife.js`, deterministic (seeded random, no frame loop) |
| `build_twin3d.sh` | `assets/twin3d.mp4`: the 3D twin rendered alone (WebGL is lost when it shares the page with videos) |
| ffmpeg (see below) | `views_grid.mp4`, `fusion_minis.mp4`: camera tiles pre-composited so the render stays light on RAM |

The ffmpeg commands for the camera tiles, the grid and the strip are in the session log; in short:
raw → detection tiles cross-faded at 2.65 s, 760×428 each, placed on a 1538×874 grid with 18 px gaps;
the fusion strip is the four detection tiles from 6.4 s, 300×169 each, 16 px apart.

The per-camera clips `raw_cam*.mp4` / `det_cam*.mp4` are intermediates (not committed): re-cut them from
`cv-feasibility/heldout/mvbrotrack/.../videos` and `cv-feasibility/results/multicam_fusion_sample1_4cams/fusion_replay.mp4`
before rebuilding `views_grid.mp4` or `fusion_minis.mp4`.
