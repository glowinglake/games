"""Renders a piece dumped by dump_piece.gd (the REAL KitSiege.build geometry) with the trim textures, 3 angles + a 1.8 m figure.
tools/slot.sh blender --background --factory-startup --python tools/world/kits/siege/render_dump.py -- /tmp/dump.txt <name> [ground] [wide]"""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Matrix
import common, preview
from common import G, reset


class Shim:
    pass


def load(path):
    txt = open(path).read()
    i = txt.index("DUMP:")
    return json.loads(txt[i + 5:].split("\n")[0])


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    data = load(argv[0])
    name = argv[1]
    ground = argv[2] if len(argv) > 2 else "water"
    reset()
    objs = []
    for pi, part in enumerate(data["parts"]):
        xf = part["xf"]
        M = Matrix(((xf[0], xf[3], xf[6], xf[9]), (xf[1], xf[4], xf[7], xf[10]), (xf[2], xf[5], xf[8], xf[11]), (0, 0, 0, 1)))
        v = part["v"]
        verts = []
        for k in range(0, len(v), 3):
            gp = M @ Vector((v[k], v[k + 1], v[k + 2]))
            verts.append(G(gp))
        idx = part["i"]
        faces = [(idx[t], idx[t + 2], idx[t + 1]) for t in range(0, len(idx), 3)]  # clockwise (Godot) -> counter-clockwise (Blender)
        me = bpy.data.meshes.new("m%d" % pi)
        me.from_pydata(verts, [], faces)
        me.update()
        uv = part["uv"]
        if uv:
            layer = me.uv_layers.new(name="UV")
            for li, lp in enumerate(me.loops):
                k = lp.vertex_index
                layer.data[li].uv = (uv[k * 2], uv[k * 2 + 1])
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        c = part["c"]
        vals = []
        for lp in me.loops:
            k = lp.vertex_index
            if c:
                vals += [c[k * 3], c[k * 3 + 1], c[k * 3 + 2], 1.0]
            else:
                vals += [1.0, 1.0, 1.0, 1.0]
        col.data.foreach_set("color", vals)
        for poly in me.polygons:
            poly.use_smooth = False
        ob = bpy.data.objects.new("%s__%s" % (part["name"].replace("__", "_"), part["trim"]), me)
        bpy.context.scene.collection.objects.link(ob)
        s = Shim()
        s.obj = ob
        objs.append(s)
    k = Shim()
    k.name = name
    k.mbs = objs
    k.ground = ground
    k.ref = (float(os.environ.get("REF_X", "0")), float(os.environ.get("REF_Y", "0.4")), float(os.environ.get("REF_Z", "0")))
    k.views = [("a", 38, 24), ("b", 90, 8), ("c", 150, 40)]
    if "wide" in argv:
        k.views = [("a", 25, 30), ("b", 0, 70), ("c", 130, 22)]
    bpy.context.view_layer.update()
    preview.render_kit(k)


main()
