"""Second batch of pitch assets.

blender -b --factory-startup --python pitch/blender/make_hub_and_hero.py -- <models_dir> <media_dir> <box.blend>

1. edge_hub.glb: the Raspberry Pi edge box as a node of the camera network (finned case, status LEDs).
2. esp32_node.glb: the ESP32 safety controller board, the network's last hop before the fan.
3. hero_box.png: the demo box from docs/prototype/chickeye_box.blend, lit like the deck (black, green rim).
"""
import math
import os
import sys

import bpy

a = sys.argv[sys.argv.index("--") + 1:]
MODELS, MEDIA, BLEND = (os.path.abspath(p) for p in a[:3])
HERO_ONLY = len(a) > 3 and a[3] == "hero"
os.makedirs(MODELS, exist_ok=True)
os.makedirs(MEDIA, exist_ok=True)


def mat(name, rgb, metal=0.0, rough=0.5, emit=None, strength=3.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def add(op, name, m, parent, **kw):
    op(**kw)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(m)
    o.parent = parent
    return o


def bevel(o, w, seg=3):
    md = o.modifiers.new("b", "BEVEL"); md.width = w; md.segments = seg; md.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=md.name)


def export(path, root):
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for c in root.children_recursive:
        c.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_yup=True)
    print("wrote", path, os.path.getsize(path))


if not HERO_ONLY:
    # ------------------------------------------------------------------ edge hub
    bpy.ops.wm.read_factory_settings(use_empty=True)
    case_m = mat("Case", (0.03, 0.045, 0.04), metal=0.7, rough=0.3)
    fin_m = mat("Fin", (0.12, 0.15, 0.14), metal=0.9, rough=0.25)
    led_g = mat("LedGreen", (0.2, 1, 0.55), emit=(0.24, 0.88, 0.56))
    led_b = mat("LedBlue", (0.3, 0.6, 1), emit=(0.35, 0.66, 1.0))
    port_m = mat("Port", (0.6, 0.62, 0.6), metal=1, rough=0.2)
    hub = bpy.data.objects.new("EdgeHub", None)
    bpy.context.scene.collection.objects.link(hub)
    body = add(bpy.ops.mesh.primitive_cube_add, "Body", case_m, hub, size=1)
    body.scale = (1.0, 0.68, 0.26); bpy.ops.object.transform_apply(scale=True); bevel(body, 0.05, 4)
    for i in range(9):  # cooling fins on top
        f = add(bpy.ops.mesh.primitive_cube_add, f"Fin{i}", fin_m, hub, size=1, location=(-0.4 + i * 0.1, 0, 0.17))
        f.scale = (0.035, 0.56, 0.08); bpy.ops.object.transform_apply(scale=True); bevel(f, 0.01, 2)
    for i, m in enumerate([led_g, led_g, led_b]):
        add(bpy.ops.mesh.primitive_uv_sphere_add, f"Led{i}", m, hub, radius=0.022, location=(0.38 - i * 0.07, -0.345, 0.04))
    for i in range(4):  # USB / Ethernet ports on the side
        p = add(bpy.ops.mesh.primitive_cube_add, f"Port{i}", port_m, hub, size=1, location=(0.505, -0.2 + i * 0.13, -0.02))
        p.scale = (0.02, 0.09, 0.07); bpy.ops.object.transform_apply(scale=True)
    export(os.path.join(MODELS, "edge_hub.glb"), hub)

    # ------------------------------------------------------------------ ESP32 node
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pcb_m = mat("Pcb", (0.02, 0.09, 0.06), rough=0.6)
    shield_m = mat("Shield", (0.7, 0.72, 0.7), metal=1, rough=0.25)
    pin_m = mat("Pin", (0.75, 0.6, 0.25), metal=1, rough=0.3)
    led = mat("Led", (1, 0.4, 0.3), emit=(1.0, 0.36, 0.29))
    esp = bpy.data.objects.new("Esp32", None)
    bpy.context.scene.collection.objects.link(esp)
    pcb = add(bpy.ops.mesh.primitive_cube_add, "Pcb", pcb_m, esp, size=1)
    pcb.scale = (1.0, 0.5, 0.04); bpy.ops.object.transform_apply(scale=True); bevel(pcb, 0.01, 2)
    sh = add(bpy.ops.mesh.primitive_cube_add, "Shield", shield_m, esp, size=1, location=(0.18, 0, 0.05))
    sh.scale = (0.42, 0.36, 0.06); bpy.ops.object.transform_apply(scale=True); bevel(sh, 0.01, 2)
    for side in (-1, 1):
        for i in range(15):
            add(bpy.ops.mesh.primitive_cylinder_add, f"Pin{side}_{i}", pin_m, esp, radius=0.012, depth=0.12,
                location=(-0.44 + i * 0.063, side * 0.22, -0.07))
    add(bpy.ops.mesh.primitive_uv_sphere_add, "Led", led, esp, radius=0.02, location=(-0.36, 0.1, 0.035))
    export(os.path.join(MODELS, "esp32_node.glb"), esp)


# ------------------------------------------------------------------ hero render of the demo box
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
for o in list(sc.objects):  # deck look: no table, labels, leader lines, view cones, lights or cameras
    n = o.name.lower()
    if (n == "table" or o.type in {"LIGHT", "CAMERA", "FONT"} or "label" in n or "leader" in n
            or n.endswith("_view") or "callout" in n or (o.type == "CURVE" and not n.startswith(("wire", "usb")))):
        bpy.data.objects.remove(o, do_unlink=True)
sc.frame_set(1)
w = bpy.data.worlds.new("Night"); sc.world = w; w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.004, 0.007, 0.006, 1); bg.inputs[1].default_value = 1.0


def light(name, kind, loc, energy, rgb, size=1.0):
    l = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
    l.data.energy = energy; l.data.color = rgb
    if kind == "AREA":
        l.data.size = size
    l.location = loc
    sc.collection.objects.link(l)
    return l


def aim(o, target=(0.1, 0, 0.18)):
    d = (o.location[0] - target[0], o.location[1] - target[1], o.location[2] - target[2])
    o.rotation_euler = (math.atan2(math.hypot(d[0], d[1]), d[2]), 0, math.atan2(d[1], d[0]) + math.pi / 2)


key = light("Key", "AREA", (1.2, -1.4, 1.6), 55, (1, 0.97, 0.93), 1.2); aim(key)
rim = light("Rim", "AREA", (-1.4, 1.2, 0.9), 140, (0.24, 0.9, 0.56), 1.0); aim(rim)
blue = light("Blue", "AREA", (1.6, 1.3, 0.4), 45, (0.35, 0.66, 1.0), 0.8); aim(blue)
cam = bpy.data.objects.new("HeroCam", bpy.data.cameras.new("HeroCam"))
sc.collection.objects.link(cam)
cam.data.lens = 50
cam.location = (1.25, -1.35, 0.95)
aim(cam, (0.12, 0, 0.16))
sc.camera = cam
r = sc.render
sc.view_settings.exposure = -0.4
r.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
r.resolution_x, r.resolution_y = 1600, 1000
r.film_transparent = False
r.filepath = os.path.join(MEDIA, "hero_box.png")
bpy.ops.render.render(write_still=True)
print("wrote", r.filepath)
