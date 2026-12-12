"""Builds and animates the Chick-Eye demo box in Blender (see docs/prototype/parts-list.md), then renders it.

Two ways to run it, from the repo root:

  Headless render (no window):
    blender -b --factory-startup --gpu-backend opengl --python docs/prototype/make_box_animation.py -- <frames_dir> [--preview] [--still]

      <frames_dir>  where the PNG frames go (encode them to MP4 afterwards, for example with ffmpeg)
      --preview     half resolution, fewer samples (quick check)
      --still       render only six check frames as <frames_dir>/still_<frame>.png

  Inside an open Blender (Scripting tab, or Blender MCP): it clears the current scene, builds the box
  and saves it, without rendering.

Either way the scene is saved as docs/prototype/chickeye_box.blend.

Story (24 fps, 26 s): intro with part labels, cold (huddling, heater on), hot (spreading, fan at 100 %),
one odd chick (red box, app alert), camera 2 lost (camera 1 still covers), pull-back on the whole system.
Toy chicks stand in for the birds, as in the real demo box. Dimensions follow docs/prototype/parts-list.md.
"""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FRAMES_DIR = Path(ARGS[0]) if ARGS and not ARGS[0].startswith("--") else Path("frames")
PREVIEW = "--preview" in ARGS
STILL = "--still" in ARGS
LIVE = not bpy.app.background
HERE = Path(globals().get("__file__", "docs/prototype/make_box_animation.py")).resolve().parent

FPS = 24
T = {"intro": 0.0, "cold": 3.0, "hot": 9.0, "odd": 15.0, "camfail": 19.0, "outro": 23.0, "end": 26.0}
END = int(T["end"] * FPS)
random.seed(7)

BX, BY, BZ, WALL = 0.60, 0.40, 0.40, 0.012      # box inside: 60 x 40 x 40 cm, 12 mm plywood


def f(sec):
    return int(round(sec * FPS)) + 1


# ── scene reset ───────────────────────────────────────────────────────────────────────────
if LIVE:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                 bpy.data.actions, bpy.data.worlds, bpy.data.node_groups):
        for d in list(coll):
            coll.remove(d)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, END
scene.frame_set(1)
scene.render.fps = FPS
try:
    scene.render.engine = "BLENDER_EEVEE"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x, scene.render.resolution_y = (960, 540) if PREVIEW else (1280, 720)
scene.render.resolution_percentage = 100
for attr, val in (("taa_render_samples", 16 if PREVIEW else 48), ("use_shadows", True),
                  ("use_raytracing", True), ("use_gtao", True)):
    try:
        setattr(scene.eevee, attr, val)
    except (AttributeError, TypeError):
        pass
for vt in ("Khronos PBR Neutral", "AgX"):        # PBR Neutral keeps the chicks' yellow saturated
    try:
        scene.view_settings.view_transform = vt
        break
    except TypeError:
        pass
scene.view_settings.exposure = 0.0
scene.render.film_transparent = False

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.36, 0.39, 0.43, 1)
bg.inputs["Strength"].default_value = 0.55


# ── helpers ───────────────────────────────────────────────────────────────────────────────
def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mat(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0, alpha=1.0, sheen=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = bsdf(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Tint"].default_value = (*color, 1)
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            m.blend_method = "BLEND"
    m.diffuse_color = (*color, alpha)
    return m


def wood(name, light, dark, scale=18.0):
    """Plywood grain: a wave texture through a colour ramp. Base Color keeps the average colour for glTF."""
    m = mat(name, tuple((a + b) / 2 for a, b in zip(light, dark)), 0.62)
    nt = m.node_tree
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = scale
    wave.inputs["Distortion"].default_value = 1.2
    wave.inputs["Detail"].default_value = 2.0
    wave.bands_direction = "X"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].color = (*light, 1)
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf(m).inputs["Base Color"])
    return m


def finish(o, scale, material, bevel, parent):
    o.scale = scale
    if tuple(scale) != (1, 1, 1):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 2
        mod.limit_method = "ANGLE"
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def cube(name, loc, size, material=None, bevel=0.0, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return finish(o, tuple(size), material, bevel, parent)


def cyl(name, loc, r, depth, material=None, rot=(0, 0, 0), parent=None, verts=32, smooth=False):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    if smooth:
        bpy.ops.object.shade_smooth()
    return finish(o, (1, 1, 1), material, 0.0, parent)


def sphere(name, loc, r, material=None, scale=(1, 1, 1), parent=None, rot=(0, 0, 0), seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=seg // 2, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    return finish(o, scale, material, 0.0, parent)


def cone(name, loc, r1, r2, depth, material=None, rot=(0, 0, 0), parent=None, verts=16):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=depth, vertices=verts, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    return finish(o, (1, 1, 1), material, 0.0, parent)


def torus(name, loc, R, r, material=None, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot,
                                     major_segments=40, minor_segments=8)
    o = bpy.context.active_object
    o.name = name
    return finish(o, (1, 1, 1), material, 0.0, parent)


def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location, o.rotation_euler = loc, rot
    o.empty_display_size = 0.02
    scene.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


def key_hide(o, frame, hidden):
    o.hide_render = hidden
    o.hide_viewport = hidden
    o.keyframe_insert("hide_render", frame=frame)
    o.keyframe_insert("hide_viewport", frame=frame)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def wire(name, points, material, radius=0.0022):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(points) - 1)
    for bp, p in zip(sp.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(name, cu)
    o.data.materials.append(material)
    scene.collection.objects.link(o)
    return o


def text(name, body, size, material, loc, rot=(0, 0, 0), parent=None, align="CENTER", extrude=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = body, size, align, "CENTER", extrude
    o = bpy.data.objects.new(name, cu)
    o.data.materials.append(material)
    scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if parent:
        o.parent = parent
    return o


# ── materials ─────────────────────────────────────────────────────────────────────────────
M = {
    "table": mat("table_felt", (0.16, 0.17, 0.19), 0.9),
    "ply": wood("plywood", (0.84, 0.67, 0.46), (0.76, 0.58, 0.37), 5.0),
    "ply_base": wood("plywood_base", (0.80, 0.63, 0.42), (0.71, 0.53, 0.33), 4.0),
    "ply_edge": mat("plywood_edge", (0.62, 0.45, 0.27), 0.75),
    "floor": mat("vinyl_floor", (0.86, 0.87, 0.85), 0.55),
    "acrylic": mat("acrylic", (0.9, 0.95, 1.0), 0.02, alpha=0.05),
    "acrylic_edge": mat("acrylic_edge", (0.85, 0.93, 1.0), 0.1, emit=(0.8, 0.9, 1.0), emit_strength=0.25, alpha=0.6),
    "black": mat("black_plastic", (0.025, 0.025, 0.03), 0.4),
    "darkgrey": mat("dark_grey", (0.10, 0.10, 0.11), 0.45),
    "white_plastic": mat("white_plastic", (0.85, 0.86, 0.87), 0.35),
    "alu": mat("aluminium", (0.80, 0.81, 0.83), 0.28, metal=1.0),
    "steel": mat("steel", (0.62, 0.63, 0.65), 0.22, metal=1.0),
    "gold": mat("gold_pin", (0.95, 0.75, 0.35), 0.25, metal=1.0),
    "lens": mat("lens_glass", (0.02, 0.03, 0.06), 0.03, metal=0.3, coat=1.0),
    "pcb_green": mat("pcb_green", (0.03, 0.30, 0.12), 0.4),
    "pcb_black": mat("pcb_black", (0.02, 0.02, 0.025), 0.45),
    "pcb_blue": mat("pcb_blue", (0.03, 0.14, 0.50), 0.4),
    "pcb_purple": mat("pcb_purple", (0.30, 0.07, 0.45), 0.4),
    "relay_blue": mat("relay_blue", (0.05, 0.28, 0.85), 0.3),
    "terminal_green": mat("terminal_green", (0.08, 0.50, 0.25), 0.4),
    "trimmer_blue": mat("trimmer_blue", (0.15, 0.35, 0.9), 0.35),
    "chip": mat("ic_black", (0.04, 0.04, 0.045), 0.3),
    "sensor_white": mat("sensor_white", (0.92, 0.92, 0.9), 0.4),
    "breadboard": mat("breadboard", (0.93, 0.93, 0.91), 0.5),
    "chick": mat("chick_yellow", (1.0, 0.60, 0.0), 0.85, sheen=0.3),
    "chick_wing": mat("chick_wing", (0.95, 0.48, 0.0), 0.85, sheen=0.3),
    "beak": mat("beak_orange", (1.0, 0.38, 0.03), 0.45),
    "eye": mat("eye_black", (0.01, 0.01, 0.01), 0.1, coat=1.0),
    "eye_glint": mat("eye_glint", (1, 1, 1), 0.2, emit=(1, 1, 1), emit_strength=2.0),
    "led_strip_pcb": mat("led_strip_pcb", (0.92, 0.92, 0.9), 0.4),
    "led": mat("led_white", (1, 1, 1), 0.3, emit=(1.0, 0.96, 0.88), emit_strength=8.0),
    "status_led": mat("status_led_red", (1, 0.1, 0.05), 0.3, emit=(1.0, 0.1, 0.05), emit_strength=6.0),
    "status_led_g": mat("status_led_green", (0.1, 1, 0.2), 0.3, emit=(0.1, 1.0, 0.2), emit_strength=6.0),
    "cam_led": mat("camera_led", (0.1, 1, 0.2), 0.3, emit=(0.1, 1.0, 0.2), emit_strength=8.0),
    "cam_led2": mat("camera2_led", (0.1, 1, 0.2), 0.3, emit=(0.1, 1.0, 0.2), emit_strength=8.0),
    "cone1": mat("view_cone_1", (0.2, 0.6, 1.0), 0.5, emit=(0.2, 0.6, 1.0), emit_strength=0.35, alpha=0.03),
    "cone2": mat("view_cone_2", (0.2, 0.6, 1.0), 0.5, emit=(0.2, 0.6, 1.0), emit_strength=0.35, alpha=0.03),
    "heater": mat("ptc_heater", (0.62, 0.63, 0.65), 0.32, metal=0.85, emit=(1.0, 0.25, 0.02), emit_strength=0.0),
    "ceramic": mat("ptc_ceramic", (0.88, 0.86, 0.82), 0.6),
    "red_box": mat("alert_red", (1, 0.05, 0.05), 0.3, emit=(1.0, 0.05, 0.05), emit_strength=6.0),
    "wire_red": mat("wire_red", (0.75, 0.04, 0.04), 0.45),
    "wire_black": mat("wire_black", (0.03, 0.03, 0.03), 0.45),
    "wire_blue": mat("wire_blue", (0.05, 0.25, 0.85), 0.45),
    "wire_yellow": mat("wire_yellow", (0.95, 0.75, 0.05), 0.45),
    "wire_green": mat("wire_green", (0.1, 0.6, 0.2), 0.45),
    "usb": mat("usb_cable", (0.07, 0.07, 0.08), 0.5),
    "brick": mat("adapter_black", (0.05, 0.05, 0.06), 0.55),
    "powerbank": mat("powerbank_grey", (0.30, 0.32, 0.36), 0.35, metal=0.4),
    "label_text": mat("label_text", (1, 1, 1), 0.5, emit=(1, 1, 1), emit_strength=1.2),
    "label_line": mat("label_line", (1, 0.85, 0.3), 0.5, emit=(1.0, 0.8, 0.25), emit_strength=1.5),
    "logo": mat("logo_ink", (0.12, 0.10, 0.08), 0.6),
    "text": mat("caption_text", (1, 1, 1), 0.5, emit=(1, 1, 1), emit_strength=1.5),
    "text_hot": mat("caption_hot", (1, 0.4, 0.1), 0.5, emit=(1.0, 0.45, 0.1), emit_strength=2.0),
    "text_cold": mat("caption_cold", (0.3, 0.7, 1), 0.5, emit=(0.35, 0.7, 1.0), emit_strength=2.0),
    "text_alert": mat("caption_alert", (1, 0.2, 0.2), 0.5, emit=(1.0, 0.2, 0.2), emit_strength=2.0),
    "panel": mat("caption_panel", (0.01, 0.015, 0.03), 0.5, alpha=0.9),
    "air": mat("airflow", (0.6, 0.85, 1.0), 0.5, emit=(0.6, 0.85, 1.0), emit_strength=1.5, alpha=0.55),
}

# ── table and box ─────────────────────────────────────────────────────────────────────────
cube("table", (0.25, 0, -0.02), (2.6, 1.6, 0.04), M["table"])
box = empty("box")
x0, y0 = BX / 2, BY / 2
cube("box_floor", (0, 0, -WALL / 2), (BX + 2 * WALL, BY + 2 * WALL, WALL), M["ply"], 0.002, box)
cube("box_floor_vinyl", (0, 0, 0.0008), (BX, BY, 0.0016), M["floor"], 0, box)
cube("wall_back", (0, y0 + WALL / 2, BZ / 2), (BX + 2 * WALL, WALL, BZ), M["ply"], 0.002, box)
cube("wall_left", (-x0 - WALL / 2, 0, BZ / 2), (WALL, BY, BZ), M["ply"], 0.002, box)
cube("wall_right", (x0 + WALL / 2, 0, BZ / 2), (WALL, BY, BZ), M["ply"], 0.002, box)
for i, xx in enumerate((-1, 1)):
    cube(f"post_{i}", (xx * (x0 + WALL / 2), -y0 - WALL / 2, BZ / 2), (WALL, WALL, BZ), M["ply_edge"], 0.001, box)
front = cube("front_acrylic", (0, -y0 - 0.003, BZ / 2), (BX + 2 * WALL, 0.004, BZ), M["acrylic"], 0, box)
lid = cube("lid_acrylic", (0, 0, BZ + 0.003), (BX + 2 * WALL, BY + 2 * WALL, 0.004), M["acrylic"], 0, box)
for o in (front, lid):          # kept for the layout and the web model, left out of the render (only adds haze)
    o.hide_render = True
# bright edges show where the clear panels are
e = 0.0025
for nm, loc, size in [
    ("acrylic_edge_top", (0, -y0 - 0.003, BZ), (BX + 2 * WALL, e, e)),
    ("acrylic_edge_bottom", (0, -y0 - 0.003, 0.0), (BX + 2 * WALL, e, e)),
    ("lid_edge_front", (0, -y0 - WALL, BZ + 0.005), (BX + 2 * WALL, e, e)),
    ("lid_edge_back", (0, y0 + WALL, BZ + 0.005), (BX + 2 * WALL, e, e)),
    ("lid_edge_left", (-x0 - WALL, 0, BZ + 0.005), (e, BY + 2 * WALL, e)),
    ("lid_edge_right", (x0 + WALL, 0, BZ + 0.005), (e, BY + 2 * WALL, e)),
]:
    cube(nm, loc, size, M["acrylic_edge"], 0, box)
# hinge strip on the lid
cube("lid_hinge", (0, y0 + WALL + 0.004, BZ + 0.002), (0.25, 0.006, 0.012), M["steel"], 0.001, box)
# team logo on the right wall
text("logo_chickeye", "CHICK-EYE", 0.034, M["logo"], (x0 + WALL + 0.0006, 0.0, 0.33),
     (math.pi / 2, 0, math.pi / 2), box)

# ── fan on the left wall (exhaust) ────────────────────────────────────────────────────────
fan = empty("fan", (-x0 - WALL - 0.0135, 0.0, 0.20), box)
frame = cube("fan_frame", (0, 0, 0), (0.025, 0.092, 0.092), M["black"], 0.004, fan)
cyl("fan_shroud", (0.0, 0, 0), 0.044, 0.026, M["darkgrey"], (0, math.pi / 2, 0), fan, 48)
for sy in (-1, 1):
    for sz in (-1, 1):
        cyl(f"fan_screw_{sy}_{sz}", (-0.0128, sy * 0.0375, sz * 0.0375), 0.0028, 0.002, M["steel"],
            (0, math.pi / 2, 0), fan, 12)
rotor = empty("fan_rotor", (0, 0, 0), fan)
cyl("fan_hub", (0.0, 0, 0), 0.016, 0.022, M["black"], (0, math.pi / 2, 0), rotor, 32)
cyl("fan_hub_sticker", (-0.0112, 0, 0), 0.012, 0.0006, M["white_plastic"], (0, math.pi / 2, 0), rotor, 32)
for k in range(7):
    a = 2 * math.pi * k / 7
    cube(f"fan_blade_{k}", (0, 0.027 * math.cos(a), 0.027 * math.sin(a)), (0.0025, 0.018, 0.036), M["black"],
         0.001, rotor, rot=(a + math.pi / 2, 0.45, 0))
for r in (0.022, 0.034, 0.042):
    torus(f"fan_grille_{int(r * 1000)}", (-0.0145, 0, 0), r, 0.0012, M["steel"], (0, math.pi / 2, 0), fan)
for k in range(4):
    a = math.pi / 4 + k * math.pi / 2
    cube(f"fan_grille_spoke_{k}", (-0.0145, 0.021 * math.cos(a), 0.021 * math.sin(a)), (0.002, 0.002, 0.042),
         M["steel"], 0, fan, rot=(a + math.pi / 2, 0, 0))

# air inlets on the right wall, with a mesh guard
for iz in range(2):
    for iy in range(5):
        cyl(f"inlet_{iz}_{iy}", (x0 + WALL + 0.0005, -0.12 + iy * 0.06, 0.12 + iz * 0.10), 0.011, 0.002,
            M["black"], (0, math.pi / 2, 0), box, 20)

# ── PTC heater on an aluminium plate, back wall ───────────────────────────────────────────
heater = empty("heater", (0.0, y0 - 0.006, 0.07), box)
cube("heater_plate", (0, 0, 0), (0.17, 0.004, 0.11), M["alu"], 0.002, heater)
for sx in (-1, 1):
    for sz in (-1, 1):
        cyl(f"heater_screw_{sx}_{sz}", (sx * 0.075, -0.0025, sz * 0.045), 0.003, 0.002, M["steel"],
            (math.pi / 2, 0, 0), heater, 12)
cube("ptc_body", (0, -0.008, 0), (0.08, 0.012, 0.05), M["heater"], 0.001, heater)
cube("ptc_ceramic_core", (0, -0.0145, 0), (0.07, 0.002, 0.012), M["ceramic"], 0, heater)
for k in range(9):
    cube(f"ptc_fin_{k}", (-0.036 + k * 0.009, -0.021, 0), (0.0015, 0.016, 0.05), M["heater"], 0, heater)
cube("ptc_terminal_red", (0.045, -0.008, 0.02), (0.006, 0.006, 0.004), M["wire_red"], 0, heater)
cube("ptc_terminal_black", (0.045, -0.008, -0.02), (0.006, 0.006, 0.004), M["wire_black"], 0, heater)

# ── LED strips along the top inside edges ─────────────────────────────────────────────────
for nm, yy in (("led_strip_back", y0 - 0.004), ("led_strip_front", -y0 + 0.012)):
    strip = cube(nm, (0, yy, BZ - 0.014), (BX - 0.04, 0.003, 0.01), M["led_strip_pcb"], 0, box)
    for k in range(18):
        cube(f"{nm}_led_{k}", (-BX / 2 + 0.04 + k * (BX - 0.08) / 17, yy + (-0.002 if yy > 0 else 0.002),
                               BZ - 0.014), (0.005, 0.0015, 0.005), M["led"], 0, box)
for loc in [(0, 0.05, BZ - 0.03), (0, -0.08, BZ - 0.03)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.active_object
    lt.data.energy, lt.data.size, lt.data.color = 1.5, 0.5, (1.0, 0.97, 0.92)

# ── sensors: two SHT31 boards at chick height, one DS18B20 probe ──────────────────────────
for i, side in enumerate((-1, 1)):
    sx = side * (x0 - 0.006)
    s = empty(f"sht31_{i + 1}", (sx, 0.10, 0.075), box, (0, 0, math.pi / 2 if side < 0 else -math.pi / 2))
    cube(f"sht31_{i + 1}_pcb", (0, 0, 0), (0.016, 0.0016, 0.014), M["pcb_purple"], 0, s)
    cube(f"sht31_{i + 1}_chip", (0.0, -0.0015, 0.002), (0.0035, 0.0012, 0.0035), M["sensor_white"], 0, s)
    for k in range(4):
        cyl(f"sht31_{i + 1}_pin_{k}", (-0.0045 + k * 0.003, 0.0, -0.0055), 0.0006, 0.004, M["gold"], (0, 0, 0), s, 8)
    for k in range(2):
        cyl(f"sht31_{i + 1}_standoff_{k}", ((-1) ** k * 0.006, 0.004, 0.004), 0.0012, 0.008, M["white_plastic"],
            (math.pi / 2, 0, 0), s, 10)
cyl("ds18b20_probe", (0.20, y0 - 0.02, 0.045), 0.003, 0.045, M["steel"], (0, 0, 0), box, 16)
cone("ds18b20_tip", (0.20, y0 - 0.02, 0.021), 0.003, 0.0, 0.004, M["steel"], (math.pi, 0, 0), box)

# ── webcams in the two back top corners ───────────────────────────────────────────────────
def webcam(name, loc, aim, led_mat, cone_mat):
    root = empty(name, loc, box)
    direction = (Vector(aim) - Vector(loc)).normalized()
    root.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cube(f"{name}_body", (0, 0, 0.012), (0.085, 0.028, 0.032), M["black"], 0.009, root)
    cyl(f"{name}_lens_ring", (0, 0, -0.005), 0.012, 0.007, M["darkgrey"], (0, 0, 0), root, 40, True)
    cyl(f"{name}_lens", (0, 0, -0.0088), 0.0085, 0.001, M["lens"], (0, 0, 0), root, 40, True)
    sphere(f"{name}_led", (0.026, 0.007, -0.003), 0.0024, led_mat, parent=root, seg=12)
    cyl(f"{name}_mic", (-0.026, 0.007, -0.0035), 0.002, 0.001, M["darkgrey"], (0, 0, 0), root, 12)
    length = (Vector(aim) - Vector(loc)).length * 1.15
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=length * 0.95, radius2=0.0, depth=length,
                                    location=(0, 0, -length / 2 - 0.012), rotation=(0, 0, math.pi / 4))
    cview = bpy.context.active_object
    cview.name = f"{name}_view"
    cview.parent = root
    cview.data.materials.append(cone_mat)
    cview.scale = (1.0, 0.62, 1.0)
    return root, cview


cam1, cone1 = webcam("webcam_1", (-x0 + 0.045, y0 - 0.045, BZ - 0.04), (0.08, -0.05, 0.0), M["cam_led"], M["cone1"])
cam2, cone2 = webcam("webcam_2", (x0 - 0.045, y0 - 0.045, BZ - 0.04), (-0.08, -0.05, 0.0), M["cam_led2"], M["cone2"])
for i, xx in enumerate((-1, 1)):
    cube(f"bracket_{i + 1}", (xx * (x0 - 0.03), y0 - 0.03, BZ - 0.016), (0.05, 0.05, 0.004), M["alu"], 0.001, box)
    cube(f"bracket_{i + 1}_arm", (xx * (x0 - 0.04), y0 - 0.04, BZ - 0.026), (0.006, 0.006, 0.02), M["alu"], 0.001, box)

# ── electronics on a plywood base board, right of the box ─────────────────────────────────
ex = x0 + 0.06                    # left edge of the base board
cube("base_board", (ex + 0.21, -0.02, 0.006), (0.42, 0.40, 0.012), M["ply_base"], 0.002)
TOP = 0.012

# Raspberry Pi 4 in a black case with a fan
pi = empty("raspberry_pi", (ex + 0.14, 0.10, TOP))
cube("pi_case", (0, 0, 0.0165), (0.094, 0.066, 0.033), M["black"], 0.004, pi)
cyl("pi_case_fan", (0.0, 0.0, 0.0335), 0.015, 0.0016, M["darkgrey"], (0, 0, 0), pi, 32)
for k in range(5):
    a = 2 * math.pi * k / 5
    cube(f"pi_fan_blade_{k}", (0.008 * math.cos(a), 0.008 * math.sin(a), 0.0345), (0.009, 0.003, 0.0006),
         M["black"], 0, pi, rot=(0, 0, a))
for k, yy in enumerate((-0.021, -0.003)):
    cube(f"pi_usb_stack_{k}", (0.049, yy, 0.012), (0.006, 0.014, 0.015), M["steel"], 0, pi)
cube("pi_ethernet", (0.049, 0.019, 0.012), (0.006, 0.016, 0.013), M["steel"], 0, pi)
cube("pi_usbc", (-0.02, -0.0335, 0.006), (0.009, 0.002, 0.0035), M["steel"], 0, pi)
sphere("pi_power_led", (-0.04, -0.0335, 0.012), 0.0012, M["status_led"], parent=pi, seg=8)
text("pi_case_logo", "Pi 4", 0.012, M["white_plastic"], (0, -0.02, 0.0332), (0, 0, 0), pi)

# breadboard with the ESP32
bb = empty("breadboard", (ex + 0.08, -0.08, TOP))
cube("breadboard_body", (0, 0, 0.0045), (0.083, 0.055, 0.009), M["breadboard"], 0.001, bb)
for k in range(2):
    cube(f"breadboard_rail_{k}", (0, (-1) ** k * 0.024, 0.0091), (0.08, 0.002, 0.0002),
         M["wire_red"] if k == 0 else M["wire_blue"], 0, bb)
esp = empty("esp32", (ex + 0.08, -0.08, TOP + 0.009))
cube("esp_pcb", (0, 0, 0.007), (0.052, 0.028, 0.0016), M["pcb_black"], 0, esp)
cube("esp_module", (0.012, 0, 0.0095), (0.018, 0.017, 0.003), M["steel"], 0, esp)
cube("esp_antenna", (0.0235, 0, 0.0084), (0.006, 0.017, 0.0006), M["pcb_black"], 0, esp)
cube("esp_usb", (-0.026, 0, 0.0095), (0.006, 0.008, 0.003), M["steel"], 0, esp)
for side in (-1, 1):
    cube(f"esp_header_{side}", (0, side * 0.0125, 0.0035), (0.048, 0.0025, 0.006), M["black"], 0, esp)
sphere("esp_led", (-0.015, 0.008, 0.0082), 0.0010, M["status_led"], parent=esp, seg=8)
cube("esp_button_boot", (-0.019, -0.009, 0.0085), (0.003, 0.003, 0.0015), M["darkgrey"], 0, esp)

# 2-channel relay module
rel = empty("relay_module", (ex + 0.21, -0.08, TOP))
cube("relay_pcb", (0, 0, 0.004), (0.05, 0.039, 0.0016), M["pcb_blue"], 0, rel)
for k, xx in enumerate((-0.011, 0.011)):
    cube(f"relay_{k + 1}", (xx, 0.003, 0.0125), (0.0155, 0.019, 0.0155), M["relay_blue"], 0.0008, rel)
    text(f"relay_{k + 1}_print", "SRD-05V", 0.0028, M["white_plastic"], (xx, 0.003, 0.0204), (0, 0, math.pi / 2), rel)
    cube(f"relay_{k + 1}_terminal", (xx, 0.0175, 0.009), (0.015, 0.0075, 0.009), M["terminal_green"], 0.0005, rel)
    sphere(f"relay_{k + 1}_led", (xx, -0.0145, 0.0055), 0.0011, M["status_led"], parent=rel, seg=8)
cube("relay_header", (0, -0.0175, 0.006), (0.012, 0.0025, 0.006), M["black"], 0, rel)

# LM2596 buck converter
buck = empty("buck", (ex + 0.08, -0.17, TOP))
cube("buck_pcb", (0, 0, 0.002), (0.043, 0.021, 0.0016), M["pcb_blue"], 0, buck)
cyl("buck_coil", (-0.008, 0, 0.0065), 0.006, 0.008, M["darkgrey"], (0, 0, 0), buck, 24)
for k, xx in enumerate((0.012, -0.018)):
    cyl(f"buck_cap_{k}", (xx, 0.004, 0.0075), 0.0035, 0.011, M["black"], (0, 0, 0), buck, 20, True)
cube("buck_trimmer", (0.006, -0.006, 0.0055), (0.0095, 0.0045, 0.006), M["trimmer_blue"], 0, buck)
cube("buck_chip", (0.004, 0.005, 0.0035), (0.008, 0.007, 0.002), M["chip"], 0, buck)

# inline fuse holder, 12 V adapter and power bank
cube("fuse_holder", (ex + 0.21, -0.17, TOP + 0.006), (0.035, 0.009, 0.009), M["black"], 0.003)
brick = cube("adapter_12v", (ex + 0.34, -0.15, TOP + 0.018), (0.11, 0.05, 0.036), M["brick"], 0.006)
cube("adapter_label", (ex + 0.34, -0.15, TOP + 0.0362), (0.06, 0.03, 0.0005), M["darkgrey"], 0)
text("adapter_print", "12V 5A", 0.009, M["white_plastic"], (ex + 0.34, -0.15, TOP + 0.0368))
pbank = cube("power_bank", (ex + 0.34, 0.12, TOP + 0.0125), (0.07, 0.14, 0.025), M["powerbank"], 0.006)
for k in range(4):
    sphere(f"power_bank_led_{k}", (ex + 0.325 + k * 0.008, 0.055, TOP + 0.0255), 0.0011, M["status_led_g"], seg=8)

# ── cables ────────────────────────────────────────────────────────────────────────────────
pp, ep, rp, bp_ = Vector(pi.location), Vector(esp.location), Vector(rel.location), Vector(buck.location)
wire("usb_esp_pi", [ep + Vector((-0.03, 0, 0.0095)), ep + Vector((-0.05, 0.06, 0.004)),
                    pp + Vector((-0.02, -0.06, 0.004)), pp + Vector((-0.02, -0.034, 0.006))], M["usb"], 0.0026)
wire("usb_cam1_pi", [Vector((-x0 + 0.03, y0 + WALL + 0.004, BZ - 0.03)), Vector((-0.1, y0 + 0.05, BZ + 0.02)),
                     Vector((x0 + 0.04, y0 + 0.06, 0.12)), pp + Vector((0.07, 0.0, 0.014)),
                     pp + Vector((0.052, -0.021, 0.012))], M["usb"], 0.0026)
wire("usb_cam2_pi", [Vector((x0 - 0.03, y0 + WALL + 0.004, BZ - 0.03)), Vector((x0 + 0.06, y0 + 0.03, 0.16)),
                     pp + Vector((0.08, 0.03, 0.02)), pp + Vector((0.052, -0.003, 0.012))], M["usb"], 0.0026)
wire("usb_powerbank_pi", [Vector(pbank.location) + Vector((-0.035, -0.05, -0.006)),
                          pp + Vector((-0.02, -0.06, 0.003)), pp + Vector((-0.02, -0.035, 0.006))], M["usb"], 0.0024)
wire("wire_fan_12v", [rp + Vector((-0.011, 0.022, 0.011)), Vector((x0 + 0.04, 0.17, 0.02)),
                      Vector((0, y0 + WALL + 0.02, 0.025)), Vector((-x0 - WALL - 0.025, y0 - 0.01, 0.04)),
                      Vector((-x0 - WALL - 0.02, 0.035, 0.18))], M["wire_red"])
wire("wire_heater_12v", [rp + Vector((0.011, 0.022, 0.011)), Vector((x0 + 0.05, 0.19, 0.016)),
                         Vector((0.06, y0 + WALL + 0.004, 0.03)), Vector((0.05, y0 - 0.012, 0.09))], M["wire_red"])
wire("wire_esp_relay", [ep + Vector((0.026, -0.012, 0.006)), Vector((ex + 0.15, -0.11, TOP + 0.02)),
                        rp + Vector((0, -0.0175, 0.008))], M["wire_yellow"], 0.0011)
wire("wire_esp_relay_gnd", [ep + Vector((0.024, -0.013, 0.006)), Vector((ex + 0.15, -0.113, TOP + 0.016)),
                            rp + Vector((-0.004, -0.0175, 0.008))], M["wire_black"], 0.0011)
wire("wire_sensors_i2c", [ep + Vector((-0.02, 0.013, 0.006)), Vector((ex + 0.02, 0.0, TOP + 0.02)),
                          Vector((x0 + WALL + 0.004, 0.10, 0.075))], M["wire_blue"], 0.0013)
wire("wire_sht31_left", [Vector((x0 + WALL + 0.004, 0.11, 0.08)), Vector((x0 + 0.02, y0 + WALL + 0.005, 0.08)),
                         Vector((-x0 - 0.02, y0 + WALL + 0.005, 0.08)), Vector((-x0 - WALL - 0.004, 0.11, 0.08))],
     M["wire_green"], 0.0011)                     # runs outside, along the back wall
wire("wire_12v_in", [Vector(brick.location) + Vector((-0.055, 0, -0.006)), Vector((ex + 0.26, -0.17, TOP + 0.01)),
                     Vector((ex + 0.228, -0.17, TOP + 0.006))], M["wire_black"], 0.0024)
wire("wire_fuse_relay", [Vector((ex + 0.193, -0.17, TOP + 0.006)), rp + Vector((0.02, -0.03, 0.004)),
                         rp + Vector((0.0, 0.022, 0.009))], M["wire_red"], 0.0016)
wire("wire_fuse_buck", [Vector((ex + 0.193, -0.168, TOP + 0.006)), bp_ + Vector((0.022, 0, 0.003))],
     M["wire_red"], 0.0013)
wire("wire_buck_esp", [bp_ + Vector((-0.022, 0, 0.003)), ep + Vector((-0.03, -0.03, 0.006)),
                       ep + Vector((-0.024, -0.0125, 0.006))], M["wire_red"], 0.0011)

# ── toy chicks ────────────────────────────────────────────────────────────────────────────
N = 24


def make_chick(i):
    root = empty(f"chick_{i:02d}", (0, 0, 0))
    sphere(f"chick_{i:02d}_body", (0, 0, 0.018), 0.018, M["chick"], (1.18, 0.98, 0.92), root, (0, -0.18, 0))
    for s in (-1, 1):
        sphere(f"chick_{i:02d}_wing{s}", (-0.003, s * 0.0165, 0.019), 0.009, M["chick_wing"], (1.2, 0.35, 0.8),
               root, (s * 0.25, -0.35, 0))
        cyl(f"chick_{i:02d}_leg{s}", (0.002, s * 0.006, 0.0025), 0.0012, 0.005, M["beak"], (0, 0, 0), root, 8)
        cube(f"chick_{i:02d}_foot{s}", (0.005, s * 0.006, 0.0006), (0.008, 0.005, 0.0012), M["beak"], 0, root)
    cone(f"chick_{i:02d}_tail", (-0.021, 0, 0.026), 0.006, 0.0, 0.01, M["chick_wing"], (0, -2.1, 0), root, 10)
    head = empty(f"chick_{i:02d}_head", (0.014, 0, 0.032), root)
    sphere(f"chick_{i:02d}_headball", (0.004, 0, 0.004), 0.0125, M["chick"], parent=head)
    cone(f"chick_{i:02d}_beak", (0.0175, 0, 0.003), 0.0035, 0.0, 0.008, M["beak"], (0, math.pi / 2, 0), head, 10)
    sphere(f"chick_{i:02d}_tuft", (0.002, 0, 0.0165), 0.003, M["chick"], (0.8, 0.6, 1.6), head, seg=10)
    for s in (-1, 1):
        sphere(f"chick_{i:02d}_eye{s}", (0.0138, s * 0.0062, 0.007), 0.002, M["eye"], parent=head, seg=10)
        sphere(f"chick_{i:02d}_glint{s}", (0.0157, s * 0.0058, 0.0078), 0.0006, M["eye_glint"], parent=head, seg=6)
    sc = 1.0 + random.uniform(-0.08, 0.08)
    root.scale = (sc, sc, sc)
    return root, head


chicks = [make_chick(i) for i in range(N)]
mx, my = x0 - 0.045, y0 - 0.055


def layout_even():
    pts = []
    for r in range(4):
        for c in range(6):
            pts.append(Vector((-mx + 0.03 + c * (2 * mx - 0.06) / 5 + random.uniform(-0.02, 0.02),
                               -my + 0.03 + r * (2 * my - 0.06) / 3 + random.uniform(-0.02, 0.02), 0)))
    return pts


def layout_huddle(center=(0.04, 0.03)):
    golden = math.pi * (3 - math.sqrt(5))
    return [Vector((center[0] + 0.0205 * math.sqrt(i + 0.5) * math.cos(i * golden),
                    center[1] + 0.0205 * math.sqrt(i + 0.5) * math.sin(i * golden), 0)) for i in range(N)]


def layout_walls():
    pts, per = [], 2 * (2 * mx + 2 * my)
    for i in range(N):
        p = (i / N) * per
        if p < 2 * mx:
            v = (-mx + p, -my)
        elif p < 2 * mx + 2 * my:
            v = (mx, -my + (p - 2 * mx))
        elif p < 4 * mx + 2 * my:
            v = (mx - (p - 2 * mx - 2 * my), my)
        else:
            v = (-mx, my - (p - 4 * mx - 2 * my))
        pts.append(Vector((v[0] * 0.95 + random.uniform(-0.008, 0.008), v[1] * 0.9 + random.uniform(-0.008, 0.008), 0)))
    return pts


even, huddle, walls = layout_even(), layout_huddle(), layout_walls()
ODD = 5
odd_spot = Vector((-mx + 0.05, my - 0.05, 0))     # back-left corner, in view of both cameras
odd_layout = [p.copy() for p in even]
odd_layout[ODD] = odd_spot
odd_layout2 = [p + Vector((random.uniform(-0.04, 0.04), random.uniform(-0.03, 0.03), 0)) if i != ODD else odd_spot
               for i, p in enumerate(even)]
for i, p in enumerate(odd_layout2):
    p.x, p.y = max(-mx, min(mx, p.x)), max(-my, min(my, p.y))
    if i != ODD and (p - odd_spot).length < 0.09:          # keep the odd one visibly alone
        p += (p - odd_spot).normalized() * (0.09 - (p - odd_spot).length)

moves = [  # (start s, end s, from, to)
    (T["cold"] + 0.4, T["cold"] + 3.0, even, huddle),
    (T["hot"] + 0.3, T["hot"] + 2.8, huddle, walls),
    (T["odd"] + 0.2, T["odd"] + 2.0, walls, odd_layout),
    (T["odd"] + 2.0, T["camfail"] + 3.5, odd_layout, odd_layout2),
]


def chick_pos(i, sec):
    pos = even[i]
    for s0, s1, a, b in moves:
        if sec >= s1:
            pos = b[i]
        elif sec > s0:
            k = smooth((sec - s0) / (s1 - s0))
            return a[i].lerp(b[i], k), k, (b[i] - a[i])
    return pos, None, None


STEP = 2
phase_off = [random.uniform(0, 2 * math.pi) for _ in range(N)]
for i, (ch, head) in enumerate(chicks):
    heading = math.atan2(-even[i].y, -even[i].x) + random.uniform(-1.2, 1.2)
    for fr in range(1, END + 1, STEP):
        sec = (fr - 1) / FPS
        pos, k, d = chick_pos(i, sec)
        hop, peck = 0.0, 0.0
        still = i == ODD and sec > T["odd"] + 2.0
        if k is not None and 0 < k < 1 and d.length > 0.01:
            hop = abs(math.sin(sec * 14 + phase_off[i])) * 0.007
            heading = math.atan2(d.y, d.x)
        elif not still:
            heading += 0.015 * math.sin(sec * 1.7 + phase_off[i])
            ph = (sec * 0.45 + phase_off[i] / (2 * math.pi)) % 1.0     # an occasional peck
            peck = 0.7 * math.sin(math.pi * min(1.0, ph / 0.12)) if ph < 0.12 else 0.0
        ch.location = (pos.x, pos.y, 0.0016 + hop)
        ch.rotation_euler = (0, 0, heading)
        ch.keyframe_insert("location", frame=fr)
        ch.keyframe_insert("rotation_euler", frame=fr)
        head.rotation_euler = (0, peck, 0)
        head.keyframe_insert("rotation_euler", frame=fr)

# red detection box around the odd chick
red = empty("odd_alert", (odd_spot.x, odd_spot.y, 0.0))
fs, fh, th = 0.075, 0.07, 0.0025
for sx in (-1, 1):
    for sy in (-1, 1):
        cube(f"alert_post_{sx}_{sy}", (sx * fs / 2, sy * fs / 2, fh / 2), (th, th, fh), M["red_box"], 0, red)
for z in (0.0, fh):
    for s in (-1, 1):
        cube(f"alert_x_{int(z * 100)}_{s}", (0, s * fs / 2, z), (fs, th, th), M["red_box"], 0, red)
        cube(f"alert_y_{int(z * 100)}_{s}", (s * fs / 2, 0, z), (th, fs, th), M["red_box"], 0, red)
for c in red.children:
    key_hide(c, 1, True)
    key_hide(c, f(T["odd"] + 2.2), False)
    key_hide(c, f(T["outro"]), True)
for fr in range(f(T["odd"] + 2.2), f(T["outro"]), 3):
    s = 1.0 + 0.06 * math.sin((fr - f(T["odd"])) / FPS * 2 * math.pi * 1.5)
    red.scale = (s, s, 1.0)
    red.keyframe_insert("scale", frame=fr)

# ── actuators: heater glow, fan speed, airflow ────────────────────────────────────────────
HEAT_KEYS = [(0, 0), (T["cold"] + 1.0, 0), (T["cold"] + 2.2, 1), (T["hot"] - 0.2, 1), (T["hot"] + 0.8, 0)]
hs = bsdf(M["heater"]).inputs["Emission Strength"]
for sec, val in HEAT_KEYS:
    hs.default_value = val * 9
    hs.keyframe_insert("default_value", frame=f(sec))
bpy.ops.object.light_add(type="POINT", location=(0, y0 - 0.06, 0.07))
heat_light = bpy.context.active_object
heat_light.name = "heater_glow"
heat_light.data.color, heat_light.data.shadow_soft_size = (1.0, 0.35, 0.08), 0.05
for sec, val in HEAT_KEYS:
    heat_light.data.energy = val * 4
    heat_light.data.keyframe_insert("energy", frame=f(sec))


def fan_speed(sec):  # revolutions per second (slowed so the eye can follow)
    if sec < T["hot"] + 0.6:
        return 1.2
    if sec < T["odd"]:
        return 1.2 + smooth((sec - T["hot"] - 0.6) / 1.2) * 7.0
    return 8.2 - smooth((sec - T["odd"]) / 1.5) * 7.0


angle = 0.0
for fr in range(1, END + 1):
    angle += 2 * math.pi * fan_speed((fr - 1) / FPS) / FPS * 0.35
    if (fr - 1) % 2 == 0:
        rotor.rotation_euler = (angle, 0, 0)
        rotor.keyframe_insert("rotation_euler", frame=fr)

streaks = []
for k in range(10):
    yy, zz = -0.12 + (k % 5) * 0.06, 0.12 + (k // 5) * 0.10
    streaks.append((cube(f"air_{k}", (0, yy, zz), (0.07, 0.003, 0.003), M["air"], 0.0012), random.uniform(0, 1)))
for s, ph in streaks:
    key_hide(s, 1, True)
    key_hide(s, f(T["hot"] + 1.0), False)
    key_hide(s, f(T["odd"] + 0.5), True)
    z0 = s.location.z
    for fr in range(f(T["hot"] + 1.0), f(T["odd"] + 0.5), 2):
        u = ((fr / FPS) * 0.9 + ph) % 1.0
        s.location.x = x0 - 0.03 - u * (BX - 0.08)
        s.location.z = z0 + (0.20 - z0) * u                 # air converges on the fan, 20 cm high
        s.keyframe_insert("location", frame=fr)

# camera 2 failure: LED goes red, its view cone disappears; camera 1 covers alone
led2 = bsdf(M["cam_led2"])
for sec, col in [(0, (0.1, 1.0, 0.2)), (T["camfail"] + 0.6, (0.1, 1.0, 0.2)), (T["camfail"] + 0.7, (1.0, 0.05, 0.02)),
                 (T["outro"] + 0.4, (1.0, 0.05, 0.02)), (T["outro"] + 0.5, (0.1, 1.0, 0.2))]:
    for inp in ("Emission Color", "Base Color"):
        led2.inputs[inp].default_value = (*col, 1)
        led2.inputs[inp].keyframe_insert("default_value", frame=f(sec))
key_hide(cone2, 1, False)
key_hide(cone2, f(T["camfail"] + 0.7), True)
key_hide(cone2, f(T["outro"] + 0.5), False)
c1 = bsdf(M["cone1"]).inputs["Emission Strength"]
for sec, val in [(0, 0.35), (T["camfail"] + 0.7, 0.35), (T["camfail"] + 1.2, 1.2), (T["outro"], 1.2),
                 (T["outro"] + 0.5, 0.35)]:
    c1.default_value = val
    c1.keyframe_insert("default_value", frame=f(sec))

# ── lights and camera ─────────────────────────────────────────────────────────────────────
bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
sun = bpy.context.active_object
sun.data.energy, sun.data.angle = 2.4, math.radians(10)
sun.rotation_euler = (math.radians(48), math.radians(8), math.radians(32))
bpy.ops.object.light_add(type="AREA", location=(-1.0, -1.3, 1.4))
fill = bpy.context.active_object
fill.data.energy, fill.data.size = 70, 1.6
fill.rotation_euler = (math.radians(55), 0, math.radians(-38))
bpy.ops.object.light_add(type="AREA", location=(1.6, 0.9, 1.0))
rim = bpy.context.active_object
rim.data.energy, rim.data.size, rim.data.color = 40, 1.0, (0.85, 0.9, 1.0)
rim.rotation_euler = (math.radians(60), 0, math.radians(120))

target = empty("look_at", (0, 0, 0.12))
bpy.ops.object.camera_add(location=(0, -1.6, 0.9))
cam = bpy.context.active_object
cam.name = "Camera"
cam.data.lens = 35
cam.data.clip_start = 0.01
scene.camera = cam
HUD = 0.05                         # captions sit 5 cm in front of the lens
tr = cam.constraints.new("TRACK_TO")
tr.target, tr.track_axis, tr.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

shots = [  # (sec, camera location, look-at)
    (0.0, (1.55, -1.45, 0.95), (0.25, 0, 0.10)),
    (2.8, (0.55, -0.95, 0.62), (0.0, 0, 0.12)),
    (5.5, (0.05, -0.80, 0.70), (0.0, 0.0, 0.08)),
    (8.6, (-0.15, -0.78, 0.72), (0.0, 0.0, 0.08)),
    (9.2, (-0.55, -0.75, 0.55), (-0.15, 0.0, 0.14)),
    (14.6, (-0.62, -0.62, 0.5), (-0.12, 0.0, 0.12)),
    (15.4, (-0.05, -0.62, 0.62), (-0.14, 0.06, 0.03)),
    (18.6, (-0.02, -0.58, 0.60), (-0.16, 0.08, 0.03)),
    (19.4, (0.45, -0.70, 0.75), (0.15, 0.08, 0.22)),
    (22.6, (0.40, -0.72, 0.78), (0.10, 0.05, 0.18)),
    (26.0, (1.55, -1.50, 1.05), (0.30, 0.0, 0.08)),
]
for sec, loc, look in shots:
    cam.location = loc
    cam.keyframe_insert("location", frame=f(sec))
    target.location = look
    target.keyframe_insert("location", frame=f(sec))

# ── part labels (intro and outro only) ────────────────────────────────────────────────────
LABELS = [  # (name, text, anchor point, label offset)
    ("label_webcams", "2 webcams", (x0 - 0.045, y0 - 0.045, BZ - 0.02), (0.0, 0.0, 0.16)),
    ("label_fan", "12 V fan", (-x0 - WALL - 0.03, 0.0, 0.25), (-0.06, 0.0, 0.16)),
    ("label_heater", "PTC heater", (0.0, y0 - 0.03, 0.12), (-0.12, 0.10, 0.36)),
    ("label_sensors", "T/RH sensors", (x0 - 0.006, 0.10, 0.075), (0.0, 0.18, 0.40)),
    ("label_chicks", "24 toy chicks", (-0.12, -0.08, 0.03), (-0.24, -0.20, 0.10)),
    ("label_pi", "Raspberry Pi 4", (ex + 0.14, 0.10, 0.05), (0.06, 0.08, 0.14)),
    ("label_esp", "ESP32 safety layer", (ex + 0.08, -0.08, 0.03), (0.04, -0.26, 0.10)),
    ("label_relay", "relays", (ex + 0.21, -0.08, 0.03), (0.08, -0.12, 0.10)),
]
label_objs = []
for name, body, anchor, off in LABELS:
    a = Vector(anchor)
    tip = a + Vector(off)
    t_obj = text(name, body, 0.034, M["label_text"], tip + Vector((0, 0, 0.022)))
    trc = t_obj.constraints.new("TRACK_TO")
    trc.target, trc.track_axis, trc.up_axis = cam, "TRACK_Z", "UP_Y"
    line = wire(name + "_line", [a, a + (tip - a) * 0.5 + Vector((0, 0, 0.01)), tip], M["label_line"], 0.0012)
    dot = sphere(name + "_dot", tuple(a), 0.004, M["label_line"], seg=10)
    label_objs += [t_obj, line, dot]
for o in label_objs:
    key_hide(o, 1, False)
    key_hide(o, f(T["cold"] - 0.4), True)
    key_hide(o, f(T["outro"] + 0.6), False)

# ── captions and live readout (a HUD parented to the camera) ──────────────────────────────
def hud_text(name, body, material, y, size, x=0.0):
    o = text(name, body, size, material, (x * HUD, y * HUD, -HUD), parent=cam)
    o.scale = (HUD, HUD, HUD)
    return o


def hud_panel(name, y, w, h, x=0.0):
    bpy.ops.mesh.primitive_plane_add(size=1)
    p = bpy.context.active_object
    p.name, p.scale, p.parent = name, (w * HUD, h * HUD, 1), cam
    p.location = (x * HUD, y * HUD, -HUD * 1.002)
    p.data.materials.append(M["panel"])
    return p


captions = [  # (start, end, title, detail, title material)
    (T["intro"] + 0.3, T["cold"], "Chick-Eye demo box", "2 cameras · 2 T/RH sensors · fan · heater · ESP32 safety layer",
     M["text"]),
    (T["cold"] + 0.3, T["hot"], "COLD  ·  huddling detected", "Cameras: birds packed together  +  sensors: 21 °C  →  heater ON",
     M["text_cold"]),
    (T["hot"] + 0.3, T["odd"], "HOT  ·  birds spread to the walls", "Cameras: spreading out  +  sensors: 31 °C  →  fan 100 %",
     M["text_hot"]),
    (T["odd"] + 0.3, T["camfail"], "ONE CHICK ALONE AND STILL", "Red box + clip on the farmer's app: farmer confirms or rejects",
     M["text_alert"]),
    (T["camfail"] + 0.5, T["outro"], "CAMERA 2 LOST", "Camera 1 still covers the floor · the app shows a camera fault",
     M["text_alert"]),
    (T["outro"] + 0.3, T["end"] + 1, "See  →  explain  →  act  →  verify", "Chick-Eye · vision + climate for poultry welfare",
     M["text"]),
]
for i, (s0, s1, title, detail, tm) in enumerate(captions):
    group = [hud_panel(f"cap_{i}_panel", -0.235, 0.86, 0.105),
             hud_text(f"cap_{i}_title", title, tm, -0.215, 0.036),
             hud_text(f"cap_{i}_detail", detail, M["text"], -0.258, 0.022)]
    for o in group:
        key_hide(o, 1, True)
        key_hide(o, f(s0), False)
        if s1 < T["end"]:
            key_hide(o, f(s1), True)

readouts = [
    (0, T["cold"], "T 25.0 °C   RH 55 %   fan 20 %   heater off"),
    (T["cold"], T["cold"] + 2.2, "T 21.0 °C   RH 58 %   fan 20 %   heater off"),
    (T["cold"] + 2.2, T["hot"], "T 21.4 °C   RH 57 %   fan 20 %   heater ON"),
    (T["hot"], T["hot"] + 1.6, "T 31.2 °C   RH 49 %   fan 20 %   heater off"),
    (T["hot"] + 1.6, T["odd"], "T 30.6 °C   RH 50 %   fan 100 %   heater off"),
    (T["odd"], T["end"] + 1, "T 26.0 °C   RH 54 %   fan 20 %   heater off"),
]
for i, (s0, s1, body) in enumerate(readouts):
    group = [hud_panel(f"read_{i}_panel", 0.255, 0.50, 0.04, -0.235),
             hud_text(f"read_{i}_text", body, M["text"], 0.255, 0.016, -0.235)]
    for o in group:
        key_hide(o, 1, True)
        key_hide(o, f(s0), False)
        if s1 < T["end"]:
            key_hide(o, f(s1), True)

# ── save, and render when headless ────────────────────────────────────────────────────────
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "chickeye_box.blend"))
print("BUILT", len(scene.objects), "objects")

if not LIVE:
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    if STILL:
        for fr in (40, 150, 300, 400, 500, 610):
            scene.frame_set(fr)
            scene.render.filepath = str(FRAMES_DIR / f"still_{fr:03d}.png")
            bpy.ops.render.render(write_still=True)
    else:
        scene.render.filepath = str(FRAMES_DIR / "frame_")
        scene.render.use_overwrite = False      # a re-run continues where a crash stopped
        bpy.ops.render.render(animation=True)
    print("DONE")
