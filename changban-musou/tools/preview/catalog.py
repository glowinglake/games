"""catalog: labelled grid of cbm2 meshes for documentation (docs/HERO_FACTORY.md) and quick looks at parts.

USAGE
    tools/slot.sh blender --background --factory-startup --python tools/preview/catalog.py -- OUT.jpg label=path_no_ext [label=path_no_ext ...]
                                                                                       [--view front|side|back|head|torso|three_quarter] [--cols N] [--size PX]
    examples
      catalog.py -- /tmp/c.jpg hero=tools/preview/testdata/legacy_hero soldier=tools/preview/testdata/legacy_soldier_a sword=tools/preview/testdata/legacy_sword
      catalog.py -- /tmp/heads.jpg --view head --cols 5 zhao_yun=next/game/assets/heroes/zhao_yun guan_yu=next/game/assets/heroes/guan_yu
    path_no_ext is the mesh path without .bin / .json (relative paths are tried from the current folder, then from the project root).
    Options: --view V (default front), --cols N (default min(count, 4)), --size PX (cell edge, default 512), --engine eevee|cycles (default eevee), --samples N.
    Views: front, side (the mesh faces screen right), back, three_quarter, head (top 16% of the mesh height), torso (52%..86% of its height).
    Framing is automatic: every cell is cropped to its mesh (or to the head / torso region), square, with a label band under it.
    Meshes without bones (weapons) are shown upright: their shaft (+Z in the file) points up, camera on the thin side of the blade.
    Skinned meshes are drawn in their bind pose (the A-pose of the file), not posed.
    Writes a JPEG.  Speed: about 0.5 s per cell with EEVEE.
"""
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import binview as bv  # noqa: E402
import bpy            # noqa: E402
from mathutils import Vector  # noqa: E402

VIEW_ROT = {"front": 0.0, "side": 90.0, "back": 180.0, "three_quarter": 35.0, "head": 0.0, "torso": 0.0}


def parse(argv):
    a = {"out": None, "items": [], "view": "front", "cols": None, "size": 512, "engine": "eevee", "samples": 32}
    it = iter(argv)
    for x in it:
        if x == "--view":
            a["view"] = next(it)
        elif x == "--cols":
            a["cols"] = int(next(it))
        elif x == "--size":
            a["size"] = int(next(it))
        elif x == "--engine":
            a["engine"] = next(it)
        elif x == "--samples":
            a["samples"] = int(next(it))
        elif "=" in x:
            k, v = x.split("=", 1)
            a["items"].append((k, v))
        elif a["out"] is None:
            a["out"] = x
    return a


def find(path):
    for p in (path, os.path.join(bv.REPO, path)):
        if os.path.exists(p + ".json"):
            return p
    raise FileNotFoundError(path + ".json")


def rotate_z(b, deg):
    th = math.radians(deg)
    c, s = math.cos(th), math.sin(th)
    return np.stack([b[:, 0] * c - b[:, 1] * s, b[:, 0] * s + b[:, 1] * c, b[:, 2]], axis=1)


def rotate_dirs(n, deg):
    return rotate_z(n, deg)


def cell(a, label, path, out_png):
    d = bv.load_cbm2(find(path))
    ext0 = np.asarray(d["pos"]).max(0) - np.asarray(d["pos"]).min(0)
    # a character: has the 22-bone skeleton and a body height of a person (the legacy test sword still carries bones, but body.height is 0.06 m)
    skinned_char = len(d.get("bones") or []) >= 20 and float((d.get("body") or {}).get("height", ext0[1])) > 1.0
    pos, nrm = np.asarray(d["pos"], dtype=np.float64), np.asarray(d["normal"], dtype=np.float64)
    view = a["view"]
    rot = VIEW_ROT.get(view, 0.0)
    if not skinned_char:
        # weapon: shaft (+Z in the file) upright; the camera looks along the thinnest horizontal axis
        up = lambda p: np.stack([p[:, 0], p[:, 2], -p[:, 1]], axis=1)
        pos, nrm = up(pos), up(nrm)
        ext = pos.max(0) - pos.min(0)
        rot += 90.0 if ext[0] < ext[2] else 0.0        # the camera looks along the thinner horizontal axis (sees the broad face)
    b = bv.g2b(pos)
    bn = bv.g2b(nrm)
    b, bn = rotate_z(b, rot), rotate_dirs(bn, rot)
    lo, hi = b.min(0), b.max(0)
    H = hi[2] - lo[2]
    if view == "head" and skinned_char:
        z0, z1 = lo[2] + 0.84 * H, hi[2]
    elif view == "torso" and skinned_char:
        z0, z1 = lo[2] + 0.52 * H, lo[2] + 0.86 * H
    else:
        z0, z1 = lo[2], hi[2]
    sel = (b[:, 2] >= z0 - 0.05) & (b[:, 2] <= z1 + 0.05)
    if view in ("head", "torso") and skinned_char:
        xs = b[sel][:, 0]
        cx = float(np.median(xs))
        w = max(z1 - z0, 0.05)
        width = w
    else:
        cx = float((lo[0] + hi[0]) / 2)
        w = max(hi[0] - lo[0], hi[1] - lo[1] if not skinned_char else 0.0)
        width = max(w, z1 - z0)
    size_m = max(width, z1 - z0) * 1.10
    cz = (z0 + z1) / 2
    label_band = 0.14 * size_m
    full = size_m + label_band
    bv.reset_scene()
    bv.build_object("m", d, positions=b, normals=bn, blender_space=True)
    cy = float((lo[1] + hi[1]) / 2)
    target = (cx, cy, cz)
    bv.setup_studio(target=target, size=max(full, 0.3), ground=False, mood="studio")
    # orthographic camera at -Y looking +Y, frame = full x full square, centre lowered by half the label band
    cd = bpy.data.cameras.new("cam")
    cd.type, cd.ortho_scale, cd.sensor_fit = "ORTHO", full, "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.05, 100
    cam = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = (cx, cy - 20.0, cz - label_band / 2)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.camera = cam
    # label strip: an opaque plane in front of the mesh, so cropped views do not run into the text
    strip = bpy.data.meshes.new("strip")
    sx0, sx1 = cx - full, cx + full
    sz0, sz1 = cz - size_m / 2 - label_band, cz - size_m / 2
    strip.from_pydata([(sx0, cy - 8, sz0), (sx1, cy - 8, sz0), (sx1, cy - 8, sz1), (sx0, cy - 8, sz1)], [], [(0, 1, 2, 3)])
    sm = bpy.data.materials.new("strip")
    sm.use_nodes = True
    snt = sm.node_tree
    snt.nodes.clear()
    se = snt.nodes.new("ShaderNodeEmission")
    se.inputs[0].default_value = (0.50, 0.51, 0.54, 1)
    so = snt.nodes.new("ShaderNodeOutputMaterial")
    snt.links.new(se.outputs[0], so.inputs[0])
    strip.materials.append(sm)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("strip", strip))
    m = bpy.data.materials.new("lab")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (0.96, 0.96, 0.98, 1)
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    cu = bpy.data.curves.new("lab", "FONT")
    cu.body = label
    cu.align_x = "CENTER"
    cu.size = label_band * 0.55
    cu.materials.append(m)
    t = bpy.data.objects.new("lab", cu)
    t.location = (cx, cy - 10.0, cz - size_m / 2 - label_band * 0.72)
    t.rotation_euler = (math.pi / 2, 0, 0)
    bpy.context.scene.collection.objects.link(t)
    bv.render(out_png, a["size"], a["size"], a["samples"], engine=a["engine"])
    return d


def stitch(pngs, cols, size, out):
    n = len(pngs)
    rows = int(math.ceil(n / cols))
    big = np.ones((rows * size, cols * size, 4), dtype=np.float32)
    for i, p in enumerate(pngs):
        img = bpy.data.images.load(p)
        img.colorspace_settings.name = "Non-Color"
        arr = np.empty(size * size * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        arr = arr.reshape(size, size, 4)                      # bottom-up rows
        r, c = i // cols, i % cols
        y0 = (rows - 1 - r) * size                            # image rows are bottom-up
        big[y0:y0 + size, c * size:(c + 1) * size] = arr
        bpy.data.images.remove(img)
    # thin separators
    for k in range(1, cols):
        big[:, k * size - 1:k * size + 1, :3] = 0.72
    for k in range(1, rows):
        big[k * size - 1:k * size + 1, :, :3] = 0.72
    out_img = bpy.data.images.new("catalog", cols * size, rows * size, alpha=False, float_buffer=False)
    out_img.colorspace_settings.name = "Non-Color"
    out_img.pixels.foreach_set(big.ravel())
    out_img.file_format = "JPEG"
    out_img.filepath_raw = out
    out_img.save()


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = parse(argv)
    if not a["out"] or not a["items"]:
        print(__doc__)
        return
    cols = a["cols"] or min(len(a["items"]), 4)
    os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
    tmp = os.path.join("/tmp", f"catalog_{os.getpid()}")
    os.makedirs(tmp, exist_ok=True)
    t0 = time.time()
    pngs = []
    for i, (label, path) in enumerate(a["items"]):
        p = os.path.join(tmp, f"c{i}.png")
        cell(a, label, path, p)
        pngs.append(p)
    stitch(pngs, cols, a["size"], a["out"])
    for p in pngs:
        os.remove(p)
    os.rmdir(tmp)
    print(f"catalog: {len(pngs)} cells -> {a['out']} in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
