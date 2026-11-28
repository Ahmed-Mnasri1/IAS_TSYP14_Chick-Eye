"""Build the pitch's 3D assets and export them as GLB.

Run headless:
  blender -b --factory-startup --python pitch/blender/make_assets.py -- <out_dir> <chicken_stl>

Outputs:
  security_cam.glb  low-poly bullet security camera (body, hood, lens, glass, arm, base)
  chicken.glb       the demo-box chicken from docs/prototype, decimated for the web
"""
import math
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0] if argv else "pitch/deck/src/assets/models")
STL = os.path.abspath(argv[1] if len(argv) > 1 else "docs/prototype/chickeye_chicken_simple.stl")
os.makedirs(OUT, exist_ok=True)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, rgb, metal=0.0, rough=0.5, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    return m


def bevel(obj, width, segments=3):
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def shade_smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True


def export(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True)
    print("wrote", path, os.path.getsize(path), "bytes")


# ---------------------------------------------------------------- security camera
reset()
body_m = mat("Body", (0.025, 0.035, 0.032), metal=0.6, rough=0.35)
trim_m = mat("Trim", (0.12, 0.14, 0.13), metal=0.8, rough=0.3)
lens_m = mat("Lens", (0.01, 0.01, 0.012), metal=0.2, rough=0.1)
glass_m = mat("Glass", (0.1, 0.9, 0.55), emit=(0.22, 0.9, 0.55))

root = bpy.data.objects.new("SecurityCam", None)
bpy.context.scene.collection.objects.link(root)
parts = []


def part(name, op, m, **kw):
    op(**kw)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(m)
    o.parent = root
    parts.append(o)
    return o


# Body: a long rounded box along +X (the lens looks down +X).
body = part("Body", bpy.ops.mesh.primitive_cube_add, body_m, size=1, location=(0, 0, 0))
body.scale = (0.62, 0.26, 0.24)
bpy.ops.object.transform_apply(scale=True)
bevel(body, 0.05, 4)
shade_smooth(body)

# Sun hood: a thin curved plate over the body, overhanging the lens.
hood = part("Hood", bpy.ops.mesh.primitive_cylinder_add, trim_m, vertices=32, radius=0.19, depth=0.78,
            location=(0.05, 0, 0.02), rotation=(0, math.pi / 2, 0))
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="DESELECT")
bpy.ops.object.mode_set(mode="OBJECT")
for v in hood.data.vertices:          # keep only the upper half of the tube: a hood
    v.select = v.co.x < 0.02          # local -x is world +z after the 90° turn about Y
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="INVERT")
bpy.ops.mesh.delete(type="VERT")
bpy.ops.object.mode_set(mode="OBJECT")
sol = hood.modifiers.new("solid", "SOLIDIFY")
sol.thickness = 0.012
bpy.context.view_layer.objects.active = hood
bpy.ops.object.modifier_apply(modifier=sol.name)
shade_smooth(hood)

# Lens barrel, lens and glowing glass.
barrel = part("Barrel", bpy.ops.mesh.primitive_cylinder_add, trim_m, vertices=40, radius=0.105, depth=0.08,
              location=(0.335, 0, -0.005), rotation=(0, math.pi / 2, 0))
shade_smooth(barrel)
lens = part("Lens", bpy.ops.mesh.primitive_cylinder_add, lens_m, vertices=40, radius=0.085, depth=0.03,
            location=(0.37, 0, -0.005), rotation=(0, math.pi / 2, 0))
shade_smooth(lens)
glass = part("Glass", bpy.ops.mesh.primitive_uv_sphere_add, glass_m, segments=24, ring_count=12, radius=0.045,
             location=(0.378, 0, -0.005))
glass.scale = (0.35, 1, 1)
shade_smooth(glass)

# Status LED.
led = part("LED", bpy.ops.mesh.primitive_uv_sphere_add, glass_m, segments=12, ring_count=6, radius=0.012,
           location=(0.36, 0.075, 0.07))

# Arm and wall base.
arm = part("Arm", bpy.ops.mesh.primitive_cylinder_add, trim_m, vertices=20, radius=0.032, depth=0.26,
           location=(-0.12, 0, 0.24))
shade_smooth(arm)
joint = part("Joint", bpy.ops.mesh.primitive_uv_sphere_add, trim_m, segments=20, ring_count=10, radius=0.05,
             location=(-0.12, 0, 0.13))
shade_smooth(joint)
base = part("Base", bpy.ops.mesh.primitive_cylinder_add, body_m, vertices=32, radius=0.12, depth=0.03,
            location=(-0.12, 0, 0.37))
bevel(base, 0.01, 2)
shade_smooth(base)

export(os.path.join(OUT, "security_cam.glb"), [root, *parts])

# ---------------------------------------------------------------- chicken
reset()
try:
    bpy.ops.wm.stl_import(filepath=STL)
except AttributeError:
    bpy.ops.import_mesh.stl(filepath=STL)
ch = bpy.context.selected_objects[0]
ch.name = "Chicken"
bpy.context.view_layer.objects.active = ch
print("chicken faces before", len(ch.data.polygons), "dims", tuple(round(d, 3) for d in ch.dimensions))
dec = ch.modifiers.new("dec", "DECIMATE")
dec.ratio = min(1.0, 2400 / max(len(ch.data.polygons), 1))
bpy.ops.object.modifier_apply(modifier=dec.name)
# Centre on the floor and scale to 1 unit long.
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
ch.location = (0, 0, 0)
s = 1.0 / max(ch.dimensions)
ch.scale = (s, s, s)
bpy.ops.object.transform_apply(location=True, scale=True)
minz = min(v.co.z for v in ch.data.vertices)
for v in ch.data.vertices:
    v.co.z -= minz
shade_smooth(ch)
ch.data.materials.append(mat("Feather", (0.95, 0.78, 0.25), rough=0.8))
print("chicken faces after", len(ch.data.polygons), "dims", tuple(round(d, 3) for d in ch.dimensions))
export(os.path.join(OUT, "chicken.glb"), [ch])
