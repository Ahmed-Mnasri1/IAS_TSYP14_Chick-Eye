"""Export the deck's chicken.glb (from pitch/blender/make_assets.py) as a small JS geometry.

blender -b --factory-startup --python tools/chicken_geo.py -- <chicken.glb> <out.js>
Coordinates are converted to Y-up; the bird faces +X and stands on y = 0, 1 unit long.
"""
import bpy, bmesh, json, sys
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a[0])
ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
bpy.context.view_layer.objects.active = ob
d = ob.modifiers.new("d", "DECIMATE"); d.ratio = 0.4
bpy.ops.object.modifier_apply(modifier=d.name)
me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
me.calc_loop_triangles() if hasattr(me, "calc_loop_triangles") else None
mw = ob.matrix_world
pos, idx = [], []
for v in me.vertices:
    w = mw @ v.co
    pos += [round(w.x, 4), round(w.z, 4), round(-w.y, 4)]
for p in me.polygons:
    idx += list(p.vertices)
open(a[1], "w").write("window.CHICKEN_GEO = " + json.dumps({"p": pos, "i": idx}, separators=(",", ":")) + ";\n")
print("verts", len(pos) // 3, "tris", len(idx) // 3)
