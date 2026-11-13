"""Exports the demo box (chickeye_box.blend) as one STL, which GitHub shows as a 3D model in the browser.

    blender -b docs/prototype/chickeye_box.blend --python docs/prototype/export_stl.py -- docs/prototype/chickeye_box.stl

STL has no colours and no animation: it is the box, the parts and the chicks at the start of the demo.
Leaves out what only makes sense on screen: the render camera and its captions, lights, the table,
the clear acrylic, the camera fields of view, the airflow streaks and the red alert box.
"""
import sys
from pathlib import Path

import bpy

out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path("chickeye_box.stl")
scene = bpy.context.scene
scene.frame_set(1)

cam = scene.camera
skip = {"table", "front_acrylic", "lid_acrylic", "look_at", "odd_alert"}
PREFIXES = ("air_", "alert_", "label_", "acrylic_edge", "lid_edge")


def keep(o):
    if o.type not in {"MESH", "CURVE"} or o.name in skip:
        return False
    if o.name.endswith("_view") or o.name.startswith(PREFIXES):
        return False
    return not (cam and o.parent == cam)


bpy.context.view_layer.update()
for o in [o for o in scene.objects if not keep(o)]:   # delete rather than deselect: safer across Blender versions
    if o.type != "EMPTY":
        bpy.data.objects.remove(o, do_unlink=True)
world = {o.name: o.matrix_world.copy() for o in scene.objects}
for o in scene.objects:                 # bake parent transforms (the parts hang under empties)
    o.parent = None
for o in scene.objects:
    o.matrix_world = world[o.name]
for o in [o for o in scene.objects if not keep(o)]:   # delete rather than deselect: safer across Blender versions
    bpy.data.objects.remove(o, do_unlink=True)
for o in scene.objects:
    o.hide_set(False)
    o.hide_viewport = False
    o.select_set(True)

out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.stl_export(filepath=str(out), export_selected_objects=True, apply_modifiers=True, ascii_format=False)
print("EXPORTED", out, out.stat().st_size // 1024, "KB")
