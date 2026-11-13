"""Exports the demo box scene (chickeye_box.blend, built by make_box_animation.py) to a GLB for the web viewer.

    blender -b docs/prototype/chickeye_box.blend --python docs/prototype/export_glb.py -- <out.glb>

Keeps the box, the electronics, the chicks and their animation (chicks, fan rotor, airflow streaks, red alert box).
Drops what the web page draws itself: the render camera with its captions, and the lights.
Material animations (heater glow, camera LED, view cones) and visibility are driven by the page's own timeline.
"""
import sys
from pathlib import Path

import bpy

out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path("chickeye_box.glb")
scene = bpy.context.scene

cam = scene.camera
drop = [o for o in scene.objects if o.type in {"LIGHT", "CAMERA"} or (cam and o.parent == cam)]
drop += [o for o in scene.objects if o.name == "look_at" or o.name.startswith("label_")]
for o in drop:
    bpy.data.objects.remove(o, do_unlink=True)

# procedural textures (the plywood grain) do not exist in glTF: fall back to the material's plain colour
for m in bpy.data.materials:
    if m.node_tree:
        for link in list(m.node_tree.links):
            if link.to_node.type == "BSDF_PRINCIPLED" and link.from_node.type != "TEX_IMAGE":
                m.node_tree.links.remove(link)

# visibility keyframes are not part of glTF: show everything, the page hides what it needs
for o in scene.objects:
    o.hide_render = o.hide_viewport = False
    o.hide_set(False)
    ad = o.animation_data
    if ad and ad.action:
        try:
            fcs = ad.action.fcurves
        except AttributeError:          # Blender 5: slotted actions
            fcs = [fc for layer in ad.action.layers for strip in layer.strips
                   for bag in strip.channelbags for fc in bag.fcurves]
            bags = [bag for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags]
            for bag in bags:
                for fc in [fc for fc in bag.fcurves if fc.data_path in ("hide_render", "hide_viewport")]:
                    bag.fcurves.remove(fc)
        else:
            for fc in [fc for fc in fcs if fc.data_path in ("hide_render", "hide_viewport")]:
                fcs.remove(fc)

out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=str(out), export_format="GLB", use_selection=False, export_apply=True,
    export_animations=True, export_animation_mode="SCENE", export_frame_range=True,
    export_force_sampling=True, export_frame_step=2, export_cameras=False, export_lights=False,
    export_yup=True,
)
print("EXPORTED", out, out.stat().st_size // 1024, "KB")
