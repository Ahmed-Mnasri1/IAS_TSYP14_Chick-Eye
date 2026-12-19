# 🧊 Demo box in 3D

**Interactive model: [`web/index.html`](web/index.html)**. Download the `web/` folder and open `index.html` in a browser (it loads three.js from a CDN, so it needs internet).

The Chick-Eye demo box from [docs/prototype/parts-list.md](../prototype/parts-list.md), modelled in Blender. On the page you can:
- drag to look around, and scroll to zoom;
- tap a part to see what it is and what it does;
- play the demo script, or jump to a scene: intro, cold (huddling, heater on), hot (spreading, fan at 100 %), one odd chick, camera 2 lost, whole system.

This 3D model was the proposal. The box has since been built for the jury demo, with a fan and no heater: see the wiring in [docs/wiring/](../wiring/) and the demo in [docs/DEMO_RUNBOOK.md](../DEMO_RUNBOOK.md). `chickeye_chicken_standing.stl` is a standing chick figure (it used to sit in `cv-feasibility/results/`).

## How to open the files

| You have | Open | How |
|---|---|---|
| Only a browser | `web/index.html` | Nothing to install. Colours, animation, part names |
| GitHub | `chickeye_box.stl` | Click it on GitHub: it shows as a 3D model you can rotate. No colours, no animation |
| A `.glb` file | `web/chickeye_box.glb` | Drag it onto [gltf-viewer.donmccurdy.com](https://gltf-viewer.donmccurdy.com/) or [3dviewer.net](https://3dviewer.net/). Windows 11 no longer ships a 3D viewer, so double-clicking it does nothing |
| Blender | `chickeye_box.blend` | Install [Blender](https://www.blender.org/download/) **5.3 or later** (free), then File › Open. It was saved with 5.3; older versions may refuse it |
| A video player | `chickeye_box.mp4` | Any player, or click it on GitHub |

## Files

| File | What it is |
|---|---|
| `chickeye_box.mp4` | The 26 s rendered video of the demo script |
| `chickeye_box.stl` | The box, parts and chicks as one mesh, for GitHub's 3D preview. Made by `export_stl.py` |
| `chickeye_box.blend` | The Blender scene, to edit or re-render |
| `make_box_animation.py` | Builds the scene from scratch. Headless, it also renders the frames: `blender -b --factory-startup --gpu-backend opengl --python docs/prototype/make_box_animation.py -- <frames_dir>`. Run inside an open Blender (Scripting tab), it rebuilds and saves the scene without rendering |
| `export_stl.py` | Exports `chickeye_box.stl` from the `.blend` |
| `export_glb.py` | Exports the scene to `web/chickeye_box.glb` for the web page |
| `web/` | The page behind the link: `index.html`, plus the model as `chickeye_box.glb` and as `chickeye_box_model.js` (the same GLB in base64, which is how the page loads it) |
