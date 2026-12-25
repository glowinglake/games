"""Textured contact sheet of weapon meshes: side view (tip to the right, grip at the left), one labelled cell each.  Runs inside Blender.

    tools/slot.sh blender --background --factory-startup --python tools/blend/factory/weapons/sheet.py -- OUT.jpg [--dir DIR] [--cols 2] [--rows 6]
         [--w 2000] [--view side|top] [--samples 24] name1 name2 ...

names are mesh names without extension inside DIR (default next/game/assets/weapons).  Uses tools/preview/binview.py for the materials.
Every cell is scaled to fit, so sizes are NOT comparable between cells: the label shows the real length in metres and the triangle count.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "preview"))
import binview as bv  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, Matrix  # noqa: E402


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    out = a[0]; opt = {"dir": os.path.join(REPO, "next", "game", "assets", "weapons"), "cols": 2, "rows": 6, "w": 2000, "view": "side", "samples": 24, "aspect": 0.3}
    names = []; i = 1
    while i < len(a):
        if a[i].startswith("--"): opt[a[i][2:]] = a[i + 1]; i += 2
        else: names.append(a[i]); i += 1
    cols, rows, W = int(opt["cols"]), int(opt["rows"]), int(opt["w"])
    cw = W / cols; asp = float(opt["aspect"]); ch = cw * asp; H = int(ch * rows)
    unit = 4.0 / cols                    # world metres per cell width (camera space), objects are scaled to fit
    bv.reset_scene()
    cell_w, cell_h = unit, unit * asp
    placed = []
    for k, n in enumerate(names):
        top = n.endswith("@top"); n = n[:-4] if top else n          # name@top: lay the weapon on its side so the horizontal plane faces the camera
        path = os.path.join(opt["dir"], n)
        d = bv.load_cbm2(path); ob = bv.build_object(n, d)
        bb = d["aabb"]
        dx, dy, dz = bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2]
        hor = dz; ver = dx if top else dy
        s = min(cell_w * 0.92 / max(hor, 1e-3), cell_h * 0.66 / max(ver, 1e-3))
        c = Vector(((bb[0] + bb[3]) / 2, -(bb[2] + bb[5]) / 2, (bb[1] + bb[4]) / 2))
        col, row = k % cols, k // cols
        cx = -(col + 0.5) * cell_w; cz = -(row + 0.5) * cell_h + cell_h * 0.08      # screen right = -Y
        if opt["view"] == "top": cz_off = 0
        ob.scale = (s, s, s)
        if top: ob.rotation_euler = (0.0, math.radians(90), 0.0)
        Rm = ob.rotation_euler.to_matrix()
        ob.location = Vector((0.0, cx, cz)) - (Rm @ c) * s
        h = json.load(open(path + ".json"))
        # label
        t = bpy.data.curves.new("t", "FONT"); t.body = f"{n}{' (top view)' if top else ''}   {h['length']:.2f} m   {h['tris']} tris"; t.size = cell_h * 0.075; t.align_x = "CENTER"
        to = bpy.data.objects.new("lbl", t); bpy.context.scene.collection.objects.link(to)
        m = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))     # local x -> -Y, y -> +Z, z -> -X
        to.rotation_euler = m.to_euler(); to.location = Vector((-0.2, cx, -(row + 1) * cell_h + cell_h * 0.07))
        mat = bpy.data.materials.new("lblm"); mat.use_nodes = True; bs = mat.node_tree.nodes["Principled BSDF"]; bs.inputs["Base Color"].default_value = (0.02, 0.02, 0.03, 1); bs.inputs["Roughness"].default_value = 1.0; to.data.materials.append(mat)
        placed.append(ob)
    total_w = cols * cell_w; total_h = rows * cell_h
    ctr = Vector((0, -total_w / 2, -total_h / 2))
    bv.setup_studio(target=tuple(ctr), size=1.0, ground=False, mood="studio")      # world gradient; its small area lights are replaced below
    for o_ in list(bpy.data.objects):
        if o_.type == "LIGHT": bpy.data.objects.remove(o_, do_unlink=True)
    for name, direction, energy, col in (("key", (0.55, -0.45, -0.70), 1.3, (1.0, 0.97, 0.92)), ("fill", (0.85, 0.35, -0.25), 0.45, (0.9, 0.95, 1.0)), ("rim", (-0.6, 0.3, -0.5), 0.6, (0.95, 0.97, 1.0))):
        ld = bpy.data.lights.new(name, "SUN"); ld.energy = energy; ld.color = col; ld.angle = math.radians(20)
        lo = bpy.data.objects.new(name, ld); bpy.context.scene.collection.objects.link(lo)
        lo.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); bpy.context.scene.collection.objects.link(cam)
    cd.type = "ORTHO"; cd.ortho_scale = total_w * 1.0; cd.clip_start = 0.01; cd.clip_end = 100
    right = Vector((0, -1, 0)); up = Vector((0, 0, 1)); back = right.cross(up)
    M = Matrix([right, up, back]).transposed(); M.resize_4x4(); M.translation = ctr + Vector((-10, 0, 0)); cam.matrix_world = M
    bpy.context.scene.camera = cam
    bv.render(out, W, H, samples=int(opt["samples"]))
    sc = bpy.context.scene
    print("SHEET", out, W, H)


main()
