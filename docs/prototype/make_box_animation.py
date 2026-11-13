"""Builds and animates the Chick-Eye demo box in Blender (see prototype-list.md), then renders it.

Run from the repo root (Blender 4.2+ / 5.x, no add-on needed):

    blender -b --factory-startup --python docs/prototype/make_box_animation.py -- <frames_dir> [--preview] [--still]

  <frames_dir>  where the PNG frames go (encode them to MP4 afterwards, for example with ffmpeg)
  --preview     half resolution, fewer samples (quick check)
  --still       render only six check frames as <frames_dir>/still_<frame>.png

It also saves the scene as docs/prototype/chickeye_box.blend, to open, edit and re-render in the Blender UI.

Story (24 fps, 26 s): intro, cold (huddling, heater on), hot (spreading, fan at 100 %), one odd chick
(red box, app alert), camera 2 lost (camera 1 still covers), pull-back on the whole system.
Toy chicks stand in for the birds, as in the real demo box. Dimensions follow prototype-list.md.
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
HERE = Path(__file__).resolve().parent

FPS = 24
T = {  # phase boundaries, seconds
    "intro": 0.0, "cold": 3.0, "hot": 9.0, "odd": 15.0, "camfail": 19.0, "outro": 23.0, "end": 26.0,
}
END = int(T["end"] * FPS)
random.seed(7)

# Box inner dimensions (m): 60 x 40 x 40 cm
BX, BY, BZ, WALL = 0.60, 0.40, 0.40, 0.012


def f(sec):
    return int(round(sec * FPS)) + 1


# ── scene reset ───────────────────────────────────────────────────────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, END
scene.render.fps = FPS
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x, scene.render.resolution_y = (960, 540) if PREVIEW else (1280, 720)
scene.render.resolution_percentage = 100
try:
    scene.eevee.taa_render_samples = 16 if PREVIEW else 32
    scene.eevee.use_shadows = True
except AttributeError:
    pass
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
scene.view_settings.exposure = -0.25
scene.render.film_transparent = False

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.86, 0.89, 0.93, 1)
bg.inputs["Strength"].default_value = 0.35


# ── helpers ───────────────────────────────────────────────────────────────────────────────
def mat(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = transmission
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            m.blend_method = "BLEND"
    return m


def bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def obj_of(mesh_op, name, loc, scale=(1, 1, 1), rot=(0, 0, 0), material=None, bevel=0.0, parent=None, **kw):
    mesh_op(location=loc, rotation=rot, **kw)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    if tuple(scale) != (1, 1, 1):
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 3
        mod.limit_method = "ANGLE"
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def cube(name, loc, size, material=None, bevel=0.0, parent=None, rot=(0, 0, 0)):
    return obj_of(bpy.ops.mesh.primitive_cube_add, name, loc, tuple(size), rot, material, bevel, parent, size=1)


def cyl(name, loc, r, depth, material=None, rot=(0, 0, 0), parent=None, verts=32):
    return obj_of(bpy.ops.mesh.primitive_cylinder_add, name, loc, (1, 1, 1), rot, material, 0.0, parent,
                  radius=r, depth=depth, vertices=verts)


def sphere(name, loc, r, material=None, scale=(1, 1, 1), parent=None):
    o = obj_of(bpy.ops.mesh.primitive_uv_sphere_add, name, loc, scale, (0, 0, 0), material, 0.0, parent,
               radius=r, segments=24, ring_count=12)
    bpy.ops.object.shade_smooth()
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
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


# ── materials ─────────────────────────────────────────────────────────────────────────────
M = {
    "table": mat("table", (0.42, 0.44, 0.47), 0.8),
    "ply": mat("plywood", (0.78, 0.60, 0.38), 0.7),
    "ply_edge": mat("plywood_edge", (0.70, 0.52, 0.32), 0.75),
    "floor": mat("vinyl", (0.93, 0.93, 0.90), 0.6),
    "acrylic": mat("acrylic", (0.9, 0.95, 1.0), 0.02, alpha=0.05),
    "black": mat("black_plastic", (0.03, 0.03, 0.035), 0.4),
    "darkgrey": mat("dark_grey", (0.12, 0.12, 0.13), 0.45),
    "alu": mat("aluminium", (0.80, 0.81, 0.83), 0.3, metal=1.0),
    "steel": mat("steel", (0.65, 0.66, 0.68), 0.25, metal=1.0),
    "lens": mat("lens", (0.02, 0.03, 0.06), 0.05, metal=0.5),
    "pcb_green": mat("pcb_green", (0.04, 0.32, 0.12), 0.45),
    "pcb_black": mat("pcb_black", (0.02, 0.02, 0.02), 0.5),
    "pcb_blue": mat("pcb_blue", (0.04, 0.16, 0.55), 0.45),
    "pcb_purple": mat("pcb_purple", (0.30, 0.08, 0.45), 0.45),
    "relay_blue": mat("relay_blue", (0.06, 0.30, 0.85), 0.35),
    "chip": mat("chip", (0.05, 0.05, 0.05), 0.3),
    "chick": mat("chick_yellow", (1.0, 0.70, 0.02), 0.85),
    "beak": mat("beak_orange", (1.0, 0.42, 0.05), 0.5),
    "eye": mat("eye_black", (0.01, 0.01, 0.01), 0.2),
    "led_strip": mat("led_strip", (1, 1, 1), 0.3, emit=(1.0, 0.97, 0.9), emit_strength=2.0),
    "cam_led": mat("camera_led", (0.1, 1, 0.2), 0.3, emit=(0.1, 1.0, 0.2), emit_strength=8.0),
    "cam_led2": mat("camera2_led", (0.1, 1, 0.2), 0.3, emit=(0.1, 1.0, 0.2), emit_strength=8.0),
    "cone1": mat("view_cone_1", (0.2, 0.6, 1.0), 0.5, emit=(0.2, 0.6, 1.0), emit_strength=0.4, alpha=0.035),
    "cone2": mat("view_cone_2", (0.2, 0.6, 1.0), 0.5, emit=(0.2, 0.6, 1.0), emit_strength=0.4, alpha=0.035),
    "heater": mat("ptc_heater", (0.55, 0.56, 0.58), 0.35, metal=0.8, emit=(1.0, 0.25, 0.02), emit_strength=0.0),
    "red_box": mat("alert_red", (1, 0.05, 0.05), 0.3, emit=(1.0, 0.05, 0.05), emit_strength=6.0),
    "wire_red": mat("wire_red", (0.75, 0.05, 0.05), 0.5),
    "wire_black": mat("wire_black", (0.03, 0.03, 0.03), 0.5),
    "wire_blue": mat("wire_blue", (0.05, 0.25, 0.85), 0.5),
    "wire_yellow": mat("wire_yellow", (0.95, 0.75, 0.05), 0.5),
    "usb": mat("usb_cable", (0.08, 0.08, 0.09), 0.5),
    "brick": mat("adapter", (0.06, 0.06, 0.07), 0.6),
    "text": mat("caption_text", (1, 1, 1), 0.5, emit=(1, 1, 1), emit_strength=1.5),
    "text_hot": mat("caption_hot", (1, 0.4, 0.1), 0.5, emit=(1.0, 0.45, 0.1), emit_strength=2.0),
    "text_cold": mat("caption_cold", (0.3, 0.7, 1), 0.5, emit=(0.35, 0.7, 1.0), emit_strength=2.0),
    "text_alert": mat("caption_alert", (1, 0.2, 0.2), 0.5, emit=(1.0, 0.2, 0.2), emit_strength=2.0),
    "panel": mat("caption_panel", (0.01, 0.015, 0.03), 0.5, alpha=0.9),
    "air": mat("airflow", (0.6, 0.85, 1.0), 0.5, emit=(0.6, 0.85, 1.0), emit_strength=1.2, alpha=0.5),
}

# ── table, box ────────────────────────────────────────────────────────────────────────────
cube("table", (0.25, 0, -0.02), (2.6, 1.6, 0.04), M["table"])
box = empty("box")
x0, y0 = BX / 2, BY / 2
cube("box_floor", (0, 0, -WALL / 2), (BX + 2 * WALL, BY + 2 * WALL, WALL), M["ply"], 0.002, box)
cube("box_floor_vinyl", (0, 0, 0.0008), (BX, BY, 0.0016), M["floor"], 0, box)
cube("wall_back", (0, y0 + WALL / 2, BZ / 2), (BX + 2 * WALL, WALL, BZ), M["ply"], 0.002, box)
wl = cube("wall_left", (-x0 - WALL / 2, 0, BZ / 2), (WALL, BY, BZ), M["ply"], 0.002, box)
wr = cube("wall_right", (x0 + WALL / 2, 0, BZ / 2), (WALL, BY, BZ), M["ply"], 0.002, box)
cube("front_acrylic", (0, -y0 - 0.003, BZ / 2), (BX + 2 * WALL, 0.006, BZ), M["acrylic"], 0, box)
lid = cube("lid_acrylic", (0, 0, BZ + 0.003), (BX + 2 * WALL, BY + 2 * WALL, 0.006), M["acrylic"], 0, box)
front = bpy.data.objects["front_acrylic"]
for o in (front, lid):          # in the .blend for the layout, left out of the render: they only add haze
    o.hide_render = True
for i, (xx, yy) in enumerate([(-1, -1), (1, -1)]):   # front corner posts holding the acrylic
    cube(f"post_{i}", (xx * (x0 + WALL / 2), -y0 - WALL / 2, BZ / 2), (WALL, WALL, BZ), M["ply_edge"], 0.001, box)

# fan on the left wall (exhaust): frame, hub, blades
fan = empty("fan", (-x0 - WALL - 0.013, 0.0, 0.20), box)
cube("fan_frame", (0, 0, 0), (0.025, 0.092, 0.092), M["black"], 0.004, fan)
cyl("fan_hub", (0.0, 0, 0), 0.018, 0.028, M["darkgrey"], (0, math.pi / 2, 0), fan)
rotor = empty("fan_rotor", (0, 0, 0), fan)
for k in range(7):
    a = 2 * math.pi * k / 7
    b = cube(f"blade_{k}", (0, 0.026 * math.cos(a), 0.026 * math.sin(a)), (0.003, 0.016, 0.034), M["darkgrey"],
             0, rotor, rot=(a + math.pi / 2, 0.35, 0))
# grille rings
for r in (0.022, 0.038):
    obj_of(bpy.ops.mesh.primitive_torus_add, f"grille_{r}", (-0.014, 0, 0), (1, 1, 1), (0, math.pi / 2, 0),
           M["black"], 0, fan, major_radius=r, minor_radius=0.0015)

# air inlet holes on the right wall
for iz in range(2):
    for iy in range(5):
        cyl(f"inlet_{iz}_{iy}", (x0 + WALL + 0.0005, -0.12 + iy * 0.06, 0.12 + iz * 0.10), 0.011, 0.002,
            M["black"], (0, math.pi / 2, 0), box, 20)

# PTC heater on a small aluminium plate, at the back wall
heater = empty("heater", (0.0, y0 - 0.035, 0.06), box)
cube("heater_plate", (0, 0.02, 0), (0.16, 0.004, 0.10), M["alu"], 0.002, heater)
cube("ptc_body", (0, 0.0, 0), (0.08, 0.02, 0.05), M["heater"], 0.002, heater)
for k in range(7):
    cube(f"ptc_fin_{k}", (-0.03 + k * 0.01, -0.012, 0), (0.002, 0.014, 0.05), M["heater"], 0, heater)

# LED strip along the top inside edges
cube("led_strip_back", (0, y0 - 0.006, BZ - 0.012), (BX - 0.04, 0.004, 0.008), M["led_strip"], 0, box)
cube("led_strip_front", (0, -y0 + 0.008, BZ - 0.012), (BX - 0.04, 0.004, 0.008), M["led_strip"], 0, box)
for loc in [(0, 0.05, BZ - 0.03), (0, -0.08, BZ - 0.03)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    lt = bpy.context.active_object
    lt.data.energy, lt.data.size, lt.data.color = 2.5, 0.5, (1.0, 0.97, 0.92)

# sensors: two SHT31 boards (purple) at chick height, one DS18B20 probe
for i, xx in enumerate((-x0 + 0.004, x0 - 0.004)):
    s = cube(f"sht31_{i + 1}", (xx, 0.10, 0.07), (0.002, 0.016, 0.014), M["pcb_purple"], 0, box)
    cube(f"sht31_{i + 1}_chip", (xx + (0.0015 if i == 0 else -0.0015), 0.10, 0.07), (0.0015, 0.004, 0.004),
         M["chip"], 0, box)
cyl("ds18b20", (0.18, y0 - 0.02, 0.05), 0.003, 0.04, M["steel"], (0, 0, 0), box, 16)

# ── webcams in two opposite top corners ───────────────────────────────────────────────────
def webcam(name, loc, aim, led_mat, cone_mat):
    root = empty(name, loc, box)
    direction = (Vector(aim) - Vector(loc)).normalized()
    root.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cube(f"{name}_body", (0, 0, 0.012), (0.075, 0.025, 0.03), M["black"], 0.008, root)
    cyl(f"{name}_lens_ring", (0, 0, -0.004), 0.011, 0.006, M["darkgrey"], (0, 0, 0), root)
    cyl(f"{name}_lens", (0, 0, -0.0072), 0.008, 0.001, M["lens"], (0, 0, 0), root)
    sphere(f"{name}_led", (0.022, 0.006, -0.003), 0.0025, led_mat, parent=root)
    # field of view cone (about 90° wide-angle), reaching the floor
    length = (Vector(aim) - Vector(loc)).length * 1.15
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=length * 0.95, radius2=0.0, depth=length,
                                    location=(0, 0, -length / 2 - 0.01), rotation=(0, 0, math.pi / 4))
    cone = bpy.context.active_object
    cone.name = f"{name}_view"
    cone.parent = root
    cone.data.materials.append(cone_mat)
    cone.scale = (1.0, 0.62, 1.0)
    # bracket to the wall
    return root, cone


cam1, cone1 = webcam("webcam_1", (-x0 + 0.04, y0 - 0.04, BZ - 0.035), (0.08, -0.05, 0.0), M["cam_led"], M["cone1"])
cam2, cone2 = webcam("webcam_2", (x0 - 0.04, y0 - 0.04, BZ - 0.035), (-0.08, -0.05, 0.0), M["cam_led2"], M["cone2"])
cube("bracket_1", (-x0 + 0.02, y0 - 0.02, BZ - 0.02), (0.04, 0.04, 0.006), M["alu"], 0.001, box)
cube("bracket_2", (x0 - 0.02, y0 - 0.02, BZ - 0.02), (0.04, 0.04, 0.006), M["alu"], 0.001, box)

# ── electronics on the table, right of the box ────────────────────────────────────────────
ex = x0 + 0.20
# Raspberry Pi 4 in a black case with a small fan
pi = empty("raspberry_pi", (ex + 0.05, 0.12, 0.0))
cube("pi_case", (0, 0, 0.016), (0.095, 0.066, 0.032), M["black"], 0.004, pi)
cyl("pi_case_fan", (0.0, 0.0, 0.0325), 0.014, 0.002, M["darkgrey"], (0, 0, 0), pi)
for k in range(3):
    cube(f"pi_usb_{k}", (0.049, -0.02 + k * 0.018, 0.012), (0.004, 0.014, 0.014), M["steel"], 0, pi)
# ESP32 DevKit
esp = empty("esp32", (ex - 0.03, -0.10, 0.0))
cube("esp_pcb", (0, 0, 0.004), (0.055, 0.028, 0.0016), M["pcb_black"], 0, esp)
cube("esp_module", (0.012, 0, 0.0065), (0.018, 0.016, 0.003), M["steel"], 0, esp)
for side in (-1, 1):
    cube(f"esp_header_{side}", (0, side * 0.0125, 0.002), (0.05, 0.0025, 0.004), M["black"], 0, esp)
# relay module (2 channels)
rel = empty("relay_module", (ex + 0.07, -0.10, 0.0))
cube("relay_pcb", (0, 0, 0.002), (0.05, 0.04, 0.0016), M["pcb_blue"], 0, rel)
for k in (-1, 1):
    cube(f"relay_{k}", (k * 0.011, 0.002, 0.011), (0.016, 0.019, 0.016), M["relay_blue"], 0.001, rel)
# buck converter and 12 V adapter
buck = empty("buck", (ex - 0.03, -0.20, 0.0))
cube("buck_pcb", (0, 0, 0.002), (0.043, 0.021, 0.0016), M["pcb_blue"], 0, buck)
cyl("buck_coil", (-0.008, 0, 0.007), 0.006, 0.008, M["darkgrey"], (0, 0, 0), buck)
brick = cube("adapter_12v", (ex + 0.17, -0.18, 0.02), (0.11, 0.05, 0.035), M["brick"], 0.005)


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


esp_p = Vector(esp.location)
wire("usb_esp_pi", [esp_p + Vector((0.03, 0.0, 0.004)), esp_p + Vector((0.06, 0.08, 0.004)),
                    Vector(pi.location) + Vector((-0.05, -0.02, 0.012))], M["usb"], 0.0028)
wire("usb_cam1_pi", [Vector((-x0 + 0.02, y0 + 0.02, BZ)), Vector((0, y0 + 0.07, BZ + 0.03)),
                     Vector((x0 + 0.05, y0 + 0.06, 0.15)), Vector(pi.location) + Vector((-0.04, 0.03, 0.012))],
     M["usb"], 0.0028)
wire("usb_cam2_pi", [Vector((x0 - 0.02, y0 + 0.02, BZ)), Vector((x0 + 0.06, y0 + 0.04, 0.2)),
                     Vector(pi.location) + Vector((-0.045, 0.01, 0.012))], M["usb"], 0.0028)
rel_p = Vector(rel.location)
wire("wire_fan_12v", [rel_p + Vector((-0.02, 0.02, 0.004)), Vector((x0 + 0.03, 0.15, 0.03)),
                      Vector((0, y0 + 0.05, 0.03)), Vector((-x0 - 0.03, y0 - 0.02, 0.05)),
                      Vector((-x0 - WALL - 0.02, 0.03, 0.19))], M["wire_red"])
wire("wire_heater_12v", [rel_p + Vector((0.0, 0.02, 0.004)), Vector((x0 + 0.04, 0.17, 0.02)),
                         Vector((0.02, y0 + 0.02, 0.02)), Vector((0.0, y0 - 0.02, 0.06))], M["wire_red"])
wire("wire_esp_relay", [esp_p + Vector((0.028, -0.01, 0.004)), rel_p + Vector((-0.026, -0.01, 0.004))],
     M["wire_yellow"], 0.0012)
wire("wire_sensors", [esp_p + Vector((-0.02, 0.014, 0.004)), Vector((x0 + 0.02, -0.02, 0.01)),
                      Vector((x0 + WALL, 0.10, 0.07))], M["wire_blue"], 0.0015)
wire("wire_12v_in", [Vector(brick.location) + Vector((-0.055, 0, 0)), rel_p + Vector((0.02, -0.03, 0.004)),
                     Vector(buck.location) + Vector((0.02, 0, 0.003))], M["wire_black"], 0.0025)

# ── toy chicks ────────────────────────────────────────────────────────────────────────────
N = 24


def make_chick(i):
    root = empty(f"chick_{i:02d}", (0, 0, 0))
    sphere(f"chick_{i:02d}_body", (0, 0, 0.017), 0.017, M["chick"], (1.15, 1.0, 0.95), root)
    sphere(f"chick_{i:02d}_head", (0.016, 0, 0.034), 0.011, M["chick"], parent=root)
    obj_of(bpy.ops.mesh.primitive_cone_add, f"chick_{i:02d}_beak", (0.029, 0, 0.034), (1, 1, 1),
           (0, math.pi / 2, 0), M["beak"], 0, root, radius1=0.0035, radius2=0, depth=0.008, vertices=10)
    for s in (-1, 1):
        sphere(f"chick_{i:02d}_eye{s}", (0.024, s * 0.006, 0.037), 0.0018, M["eye"], parent=root)
    root.scale = (1.0 + random.uniform(-0.08, 0.08),) * 3
    return root


chicks = [make_chick(i) for i in range(N)]
mx, my = x0 - 0.04, y0 - 0.05            # usable floor half-size (keep clear of the walls)


def layout_even():
    pts = []
    for r in range(4):
        for c in range(6):
            pts.append(Vector((-mx + 0.03 + c * (2 * mx - 0.06) / 5 + random.uniform(-0.02, 0.02),
                               -my + 0.03 + r * (2 * my - 0.06) / 3 + random.uniform(-0.02, 0.02), 0)))
    return pts


def layout_huddle(center=(0.04, 0.02)):
    pts = []
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(N):
        r = 0.019 * math.sqrt(i + 0.5)
        a = i * golden
        pts.append(Vector((center[0] + r * math.cos(a), center[1] + r * math.sin(a), 0)))
    return pts


def layout_walls():
    pts = []
    for i in range(N):
        t = i / N
        per = 2 * (2 * mx + 2 * my) * t / 2  # walk the perimeter
        p = (t * 2 * (2 * mx + 2 * my)) % (2 * (2 * mx + 2 * my))
        if p < 2 * mx:
            v = (-mx + p, -my)
        elif p < 2 * mx + 2 * my:
            v = (mx, -my + (p - 2 * mx))
        elif p < 4 * mx + 2 * my:
            v = (mx - (p - 2 * mx - 2 * my), my)
        else:
            v = (-mx, my - (p - 4 * mx - 2 * my))
        pts.append(Vector((v[0] * 0.92 + random.uniform(-0.01, 0.01), v[1] * 0.85 + random.uniform(-0.01, 0.01), 0)))
    return pts


even, huddle, walls = layout_even(), layout_huddle(), layout_walls()
ODD = 5
odd_spot = Vector((-mx + 0.05, my - 0.05, 0))     # back-left corner, in view of both cameras
odd_layout = [p.copy() for p in even]
odd_layout[ODD] = odd_spot
# the others mill around a bit in the odd-chick phase
odd_layout2 = [p + Vector((random.uniform(-0.04, 0.04), random.uniform(-0.03, 0.03), 0)) if i != ODD else odd_spot
               for i, p in enumerate(even)]
for p in odd_layout2:
    p.x, p.y = max(-mx, min(mx, p.x)), max(-my, min(my, p.y))

# (start sec, end sec, from layout, to layout)
moves = [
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
for i, ch in enumerate(chicks):
    heading = random.uniform(0, 2 * math.pi)
    for fr in range(1, END + 1, STEP):
        sec = (fr - 1) / FPS
        pos, k, d = chick_pos(i, sec)
        hop = 0.0
        if k is not None and 0 < k < 1 and d.length > 0.01:
            hop = abs(math.sin(sec * 14 + phase_off[i])) * 0.008
            heading = math.atan2(d.y, d.x)
        elif i == ODD and sec > T["odd"] + 2.0:
            pass                                   # the odd one stays perfectly still
        else:
            heading += 0.02 * math.sin(sec * 1.7 + phase_off[i])    # idle head turns
        ch.location = (pos.x, pos.y, 0.0016 + hop)
        ch.rotation_euler = (0, 0, heading)
        ch.keyframe_insert("location", frame=fr)
        ch.keyframe_insert("rotation_euler", frame=fr)

# red detection box around the odd chick
red = empty("odd_alert", (odd_spot.x, odd_spot.y, 0.0))
frame_size, frame_h, th = 0.075, 0.07, 0.0025
for sx in (-1, 1):
    for sy in (-1, 1):
        cube(f"alert_post_{sx}_{sy}", (sx * frame_size / 2, sy * frame_size / 2, frame_h / 2), (th, th, frame_h),
             M["red_box"], 0, red)
for z in (0.0, frame_h):
    for s in (-1, 1):
        cube(f"alert_x_{z}_{s}", (0, s * frame_size / 2, z), (frame_size, th, th), M["red_box"], 0, red)
        cube(f"alert_y_{z}_{s}", (s * frame_size / 2, 0, z), (th, frame_size, th), M["red_box"], 0, red)
for c in red.children:
    key_hide(c, 1, True)
    key_hide(c, f(T["odd"] + 2.2), False)
    key_hide(c, f(T["outro"]), True)
for fr in range(f(T["odd"] + 2.2), f(T["outro"]), 3):
    s = 1.0 + 0.06 * math.sin((fr - f(T["odd"])) / FPS * 2 * math.pi * 1.5)
    red.scale = (s, s, 1.0)
    red.keyframe_insert("scale", frame=fr)

# ── actuators: heater glow, fan speed, airflow streaks ────────────────────────────────────
hs = bsdf(M["heater"]).inputs["Emission Strength"]
for sec, val in [(0, 0), (T["cold"] + 1.0, 0), (T["cold"] + 2.2, 9), (T["hot"] - 0.2, 9), (T["hot"] + 0.8, 0)]:
    hs.default_value = val
    hs.keyframe_insert("default_value", frame=f(sec))
bpy.ops.object.light_add(type="POINT", location=(0, y0 - 0.06, 0.07))
heat_light = bpy.context.active_object
heat_light.data.color, heat_light.data.shadow_soft_size = (1.0, 0.35, 0.08), 0.05
for sec, val in [(0, 0), (T["cold"] + 1.0, 0), (T["cold"] + 2.2, 4), (T["hot"] - 0.2, 4), (T["hot"] + 0.8, 0)]:
    heat_light.data.energy = val
    heat_light.data.keyframe_insert("energy", frame=f(sec))


def fan_speed(sec):  # revolutions per second
    if sec < T["hot"] + 0.6:
        return 1.2                                        # minimum ventilation (20 %)
    if sec < T["odd"]:
        return 1.2 + smooth((sec - T["hot"] - 0.6) / 1.2) * 7.0   # 100 %
    return 8.2 - smooth((sec - T["odd"]) / 1.5) * 7.0


angle = 0.0
for fr in range(1, END + 1):
    angle += 2 * math.pi * fan_speed((fr - 1) / FPS) / FPS * 0.35  # slowed so the eye can follow
    if (fr - 1) % 2 == 0:
        rotor.rotation_euler = (angle, 0, 0)
        rotor.keyframe_insert("rotation_euler", frame=fr)

# airflow streaks from the inlets to the fan in the hot phase
streaks = []
for k in range(9):
    yy, zz = -0.14 + (k % 5) * 0.07, 0.10 + (k // 5) * 0.12
    s = cube(f"air_{k}", (0, yy, zz), (0.07, 0.003, 0.003), M["air"], 0.0012)
    streaks.append((s, random.uniform(0, 1)))
for s, ph in streaks:
    key_hide(s, 1, True)
    key_hide(s, f(T["hot"] + 1.0), False)
    key_hide(s, f(T["odd"] + 0.5), True)
    for fr in range(f(T["hot"] + 1.0), f(T["odd"] + 0.5), 2):
        u = ((fr / FPS) * 0.9 + ph) % 1.0
        s.location.x = x0 - 0.03 - u * (BX - 0.08)
        s.keyframe_insert("location", frame=fr)

# camera 2 failure: LED goes red, its view cone disappears
led2 = bsdf(M["cam_led2"])
for sec, col in [(0, (0.1, 1.0, 0.2)), (T["camfail"] + 0.6, (0.1, 1.0, 0.2)), (T["camfail"] + 0.7, (1.0, 0.05, 0.02))]:
    led2.inputs["Emission Color"].default_value = (*col, 1)
    led2.inputs["Emission Color"].keyframe_insert("default_value", frame=f(sec))
    led2.inputs["Base Color"].default_value = (*col, 1)
    led2.inputs["Base Color"].keyframe_insert("default_value", frame=f(sec))
key_hide(cone2, 1, False)
key_hide(cone2, f(T["camfail"] + 0.7), True)
key_hide(cone2, f(T["outro"] + 0.5), False)
for sec, col in [(T["outro"] + 0.4, (1.0, 0.05, 0.02)), (T["outro"] + 0.5, (0.1, 1.0, 0.2))]:
    led2.inputs["Emission Color"].default_value = (*col, 1)
    led2.inputs["Emission Color"].keyframe_insert("default_value", frame=f(sec))
# camera 1 cone brightens while it covers alone
c1 = bsdf(M["cone1"]).inputs["Emission Strength"]
for sec, val in [(0, 0.4), (T["camfail"] + 0.7, 0.4), (T["camfail"] + 1.2, 1.4), (T["outro"], 1.4), (T["outro"] + 0.5, 0.4)]:
    c1.default_value = val
    c1.keyframe_insert("default_value", frame=f(sec))

# ── lights and camera move ────────────────────────────────────────────────────────────────
bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
sun = bpy.context.active_object
sun.data.energy, sun.data.angle = 1.6, math.radians(8)
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(35))
bpy.ops.object.light_add(type="AREA", location=(-1.0, -1.2, 1.4))
fill = bpy.context.active_object
fill.data.energy, fill.data.size = 50, 1.5
fill.rotation_euler = (math.radians(55), 0, math.radians(-40))

target = empty("look_at", (0, 0, 0.12))
bpy.ops.object.camera_add(location=(0, -1.6, 0.9))
cam = bpy.context.active_object
cam.data.lens = 35
cam.data.clip_start = 0.01
HUD = 0.05            # captions sit 5 cm in front of the lens
cam.data.dof.use_dof = False
scene.camera = cam
tr = cam.constraints.new("TRACK_TO")
tr.target, tr.track_axis, tr.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

shots = [  # (sec, camera location, look-at)
    (0.0, (1.15, -1.25, 0.75), (0.15, 0, 0.12)),
    (2.8, (0.55, -0.95, 0.62), (0.0, 0, 0.12)),
    (5.5, (0.05, -0.80, 0.70), (0.0, 0.0, 0.08)),
    (8.6, (-0.15, -0.78, 0.72), (0.0, 0.0, 0.08)),
    (9.2, (-0.55, -0.75, 0.55), (-0.15, 0.0, 0.14)),
    (14.6, (-0.62, -0.62, 0.5), (-0.12, 0.0, 0.12)),
    (15.4, (-0.05, -0.62, 0.62), (-0.14, 0.06, 0.03)),
    (18.6, (-0.02, -0.58, 0.60), (-0.16, 0.08, 0.03)),
    (19.4, (0.45, -0.70, 0.75), (0.15, 0.08, 0.22)),
    (22.6, (0.40, -0.72, 0.78), (0.10, 0.05, 0.18)),
    (26.0, (1.25, -1.45, 1.05), (0.28, 0.0, 0.08)),
]
for sec, loc, look in shots:
    cam.location = loc
    cam.keyframe_insert("location", frame=f(sec))
    target.location = look
    target.keyframe_insert("location", frame=f(sec))

# ── captions (a HUD parented to the camera) ───────────────────────────────────────────────
def hud_text(name, body, material, y, size, x=0.0, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    o = bpy.data.objects.new(name, cu)
    o.data.materials.append(material)
    scene.collection.objects.link(o)
    o.parent = cam
    o.location = (x * HUD, y * HUD, -HUD)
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

# small live readout, top left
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

# ── save and render ───────────────────────────────────────────────────────────────────────
bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "chickeye_box.blend"))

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
