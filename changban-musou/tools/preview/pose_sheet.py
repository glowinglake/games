"""pose_sheet: contact sheets of the real skinned hero with its weapon, posed with the real pose math (rigpy.py = rig.gd + PoseMath).

USAGE
    tools/slot.sh blender --background --factory-startup --python tools/preview/pose_sheet.py -- <hero id> [move ids...] [--out DIR] [--frames N]
                                                                                              [--views side,front] [--data ROOT] [--cols C] [--width PX]
    examples
      pose_sheet.py -- zhao_yun L1 H3 MU                         moves of next/game/data/heroes/zhao_yun.json -> shots/poses/zhao_yun/
      pose_sheet.py -- zhao_yun_legacy L1 H3 MU --data tools/preview/testdata --out /tmp/sheets     the test hero (layout below)
      pose_sheet.py -- zhao_yun                                  no move ids: every move of the hero json (guard pose first)
    Writes <OUT>/<hero>_<move>_<view>.jpg for every move and view (views: side front back quarter; default side,front).  Default OUT = shots/poses/<hero>.
    Options: --frames N (poses per move, default 8; the frame nearest to each hit time is moved onto that time while hits <= N-2),
             --cols C (poses per line, default 4; more lines are stacked), --width PX (image width, default 2300), --engine eevee|cycles (default eevee),
             --samples N.  The pseudo move id `guard` renders the guard pose alone from side, front, back and quarter.

WHAT IS ON A SHEET
    N poses of the skinned hero (rigpy.skin_positions, linear blend skinning) with the weapon in the right palm, side by side along a line, over a
    ground grid (squares of 0.5 m).  Body spin (the `spin` of the keys) and lift are applied.  The weapon tip path of the WHOLE move is drawn in every
    panel: bright yellow = already travelled at the time of that pose, dim = still to come, white ball = tip now.  Red balls = hit times (move.hits[].t),
    numbered 1..n, bright when that hit has already happened.  Under each pose: time in seconds, spin, lift, and HIT n when the pose is on a hit time.
    Header: hero, move, duration, hit times.  Panels of the 'front' view show the hero from the front (his left is on the screen right).

DATA LAYOUT (ROOT, default next/game)
    ROOT/data/heroes/<id>.json                 hero json: guard_pose, moves, weapon (id)
    ROOT/data/weapons/<weapon id>.json         optional (name only)
    ROOT/assets/heroes/<id>.bin/.json          hero cbm2 mesh (bones, body.scale, body.ankle, materials)
    ROOT/assets/weapons/<weapon id>.bin/.json  weapon cbm2 mesh, origin = right palm, shaft +Z; header "tips": {"base","tip"} (default tip = max z)
    Textures are searched in ROOT/assets, then next/game/assets.
    Test hero: `python3 -I tools/preview/make_testdata.py` builds tools/preview/testdata/{data,assets}/ (id zhao_yun_legacy) from the old hero.gd
    POSES/GUARD, combo.gd ATTACKS and the legacy meshes.  Use `--data tools/preview/testdata`.
"""
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import binview as bv          # noqa: E402
import rigpy as rp            # noqa: E402
import bpy                    # noqa: E402
from mathutils import Vector  # noqa: E402

REPO = bv.REPO
VIEW_ROT = {"side": 0.0, "front": -90.0, "back": 90.0, "quarter": -45.0}
ORDER = ["L1", "L2", "L3", "L4", "L5", "L6", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MU", "MF"]


def resolve(p):
    return p if os.path.isabs(p) else (os.path.abspath(p) if os.path.exists(p) else os.path.join(REPO, p))


def parse(argv):
    a = {"ids": [], "out": None, "frames": 8, "views": ["side", "front"], "data": os.path.join(REPO, "next", "game"), "cols": 4, "width": 2300,
         "engine": "eevee", "samples": 32}
    it = iter(argv)
    for x in it:
        if x == "--out":
            a["out"] = next(it)
        elif x == "--frames":
            a["frames"] = int(next(it))
        elif x == "--views":
            a["views"] = next(it).split(",")
        elif x == "--data":
            a["data"] = resolve(next(it))
        elif x == "--cols":
            a["cols"] = int(next(it))
        elif x == "--width":
            a["width"] = int(next(it))
        elif x == "--engine":
            a["engine"] = next(it)
        elif x == "--samples":
            a["samples"] = int(next(it))
        else:
            a["ids"].append(x)
    return a


# ----------------------------------------------------------------------------------------------- scene helpers
def emission(name, color, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = list(color) + [1.0]
    e.inputs[1].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def solid(name, color, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = list(color) + [1.0]
    b.inputs["Roughness"].default_value = rough
    return m


def poly_curve(name, pts, mat, radius=0.012):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts):
        p.co = (q[0], q[1], q[2], 1.0)
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def text(body, loc, rot, size, mat, align="CENTER", name="txt"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.extrude = 0.0
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    return ob


_SPHERE = {}


def ball(loc, r, mat):
    if "m" not in _SPHERE:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=20, ring_count=12)
        o = bpy.context.active_object
        _SPHERE["m"] = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        for p in _SPHERE["m"].polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new("ball", _SPHERE["m"])
    ob.location = loc
    ob.scale = (r, r, r)
    ob.data.materials.clear()
    ob.active_material = mat
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = mat
    bpy.context.scene.collection.objects.link(ob)
    return ob


def floor_grid(x0, x1, y0, y1, step, mat_floor, mat_line, line_w=0.006, z=0.0):
    """Floor rectangle (Blender axes) with a grid of thin quads.  Returns objects."""
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    me.materials.append(mat_floor)
    fl = bpy.data.objects.new("floor", me)
    bpy.context.scene.collection.objects.link(fl)
    v, f = [], []

    def quad(a, b, c, d):
        n = len(v)
        v.extend([a, b, c, d])
        f.append((n, n + 1, n + 2, n + 3))

    zz = z + 0.0015
    k = math.ceil(x0 / step)
    while k * step <= x1:
        x = k * step
        quad((x - line_w, y0, zz), (x + line_w, y0, zz), (x + line_w, y1, zz), (x - line_w, y1, zz))
        k += 1
    k = math.ceil(y0 / step)
    while k * step <= y1:
        y = k * step
        quad((x0, y - line_w, zz), (x1, y - line_w, zz), (x1, y + line_w, zz), (x0, y + line_w, zz))
        k += 1
    gm = bpy.data.meshes.new("grid")
    gm.from_pydata(v, [], f)
    gm.materials.append(mat_line)
    go = bpy.data.objects.new("grid", gm)
    bpy.context.scene.collection.objects.link(go)
    return [fl, go]


# ----------------------------------------------------------------------------------------------- data
def load_hero(root, hid):
    hero = json.load(open(os.path.join(root, "data", "heroes", hid + ".json")))
    mesh = bv.load_cbm2(os.path.join(root, "assets", "heroes", hid))
    wid = hero.get("weapon", hid)
    wpath = os.path.join(root, "assets", "weapons", wid)
    wmesh = bv.load_cbm2(wpath) if os.path.exists(wpath + ".json") else None
    if wmesh is None:
        print(f"pose_sheet: no weapon mesh at {wpath}.* (hero drawn without weapon)")
    return hero, mesh, wmesh


def weapon_tip(wmesh):
    if wmesh is None:
        return np.array([0.0, 0.0, 1.0])
    t = (wmesh.get("tips") or {}).get("tip")
    return np.array(t if t else [0.0, 0.0, float(wmesh["pos"][:, 2].max())], dtype=np.float64)


def finish_pose(P, mesh, wmesh, tip_local, t):
    pos, nrm = rp.skin_positions(mesh, P["g"], normals=True)
    S = rp.spin_matrix(P["spin"])
    pos = pos @ S[:3, :3].T
    nrm = nrm @ S[:3, :3].T
    out = {"t": t, "spin": P["spin"], "lift": P["lift"], "pos": pos, "nrm": nrm, "wpos": None, "wnrm": None}
    W = S @ P["weapon"]
    out["tip"] = rp.xform_point(W, tip_local)
    out["wmat"] = W
    if wmesh is not None:
        out["wpos"] = np.asarray(wmesh["pos"], dtype=np.float64) @ W[:3, :3].T + W[:3, 3]
        out["wnrm"] = np.asarray(wmesh["normal"], dtype=np.float64) @ W[:3, :3].T
    return out


# ----------------------------------------------------------------------------------------------- layout
def to_scene(p, view_deg):
    """Godot points -> Blender axes, then the body is turned about Z so that the chosen side faces the camera (camera on -X, screen right = -Y)."""
    b = bv.g2b(p)
    th = math.radians(view_deg)
    c, s = math.cos(th), math.sin(th)
    return np.stack([b[..., 0] * c - b[..., 1] * s, b[..., 0] * s + b[..., 1] * c, b[..., 2]], axis=-1)


def pick_frames(dur, n, hit_ts):
    ts = [dur * k / (n - 1) for k in range(n)] if n > 1 else [0.0]
    tag = [""] * n
    if hit_ts and len(hit_ts) <= max(n - 2, 0):
        used = set()
        for hi, h in enumerate(hit_ts):
            order = sorted(range(1, n - 1), key=lambda k: abs(ts[k] - h))
            for k in order:
                if k not in used:
                    used.add(k)
                    ts[k] = h
                    tag[k] = f"HIT {hi + 1}"
                    break
        # keep time order
        z = sorted(zip(ts, tag), key=lambda a: a[0])
        ts, tag = [a[0] for a in z], [a[1] for a in z]
    return ts, tag


def render_sheet(args, name, title, poses, tags, path_pts, hit_pts, hits_t, views, outdir, hero_id, mesh, wmesh, dur_txt):
    out_files = []
    n = len(poses)
    cols = min(args["cols"], n)
    lines = int(math.ceil(n / cols))
    for view in views:
        rot = VIEW_ROT.get(view, 0.0)
        bv.reset_scene()
        _SPHERE.clear()
        sc = bpy.context.scene
        # extents in screen space (u = -Y, v = Z)
        allp = [to_scene(np.concatenate([p["pos"]] + ([p["wpos"]] if p["wpos"] is not None else [])), rot) for p in poses]
        allp.append(to_scene(path_pts, rot))
        cat = np.concatenate(allp)
        u = -cat[:, 1]
        hw = max(float(max(abs(u.min()), abs(u.max()))) + 0.12, 0.9)
        zmax = float(cat[:, 2].max())
        zmin = float(min(cat[:, 2].min(), 0.0))
        W = 2 * hw
        top, bot = zmax + 0.12, zmin - 0.68
        Hp = top - bot
        head_h = 0.50 if cols * W >= 3.0 else 0.80
        tot_w, tot_h = cols * W, lines * Hp + head_h
        ppm = min(300.0, args["width"] / tot_w)
        res_x, res_y = int(round(tot_w * ppm)), int(round(tot_h * ppm))
        res_y += res_y % 2
        # image centre in scene (u, v)
        cu, cv = 0.0, (head_h * 0 + (top + head_h) - tot_h / 2)       # v of the image centre: image top = top + head_h
        # materials
        m_floor = solid("floor", (0.60, 0.61, 0.64), 0.95)
        m_line = emission("gridline", (0.36, 0.37, 0.40), 1.0)
        m_txt = emission("txt", (0.05, 0.05, 0.08), 1.0)
        m_txt2 = emission("txt2", (0.30, 0.30, 0.36), 1.0)
        m_hit_on = emission("hit_on", (1.0, 0.12, 0.06), 3.0)
        m_hit_off = emission("hit_off", (0.55, 0.20, 0.17), 1.2)
        m_path_on = emission("path_on", (1.0, 0.82, 0.0), 6.0)
        m_path_off = emission("path_off", (0.62, 0.55, 0.30), 1.2)
        m_tip = emission("tip", (1.0, 1.0, 1.0), 8.0)
        # world and light
        bv._world("flat", False, 0.9)
        sc.render.film_transparent = False
        wd = sc.world
        L = bpy.data.lights.new("sun", "SUN")
        L.energy, L.angle = 3.2, math.radians(18)
        lo = bpy.data.objects.new("sun", L)
        sc.collection.objects.link(lo)
        lo.rotation_euler = (math.radians(52), math.radians(8), math.radians(-62))
        F = bpy.data.lights.new("fill", "SUN")
        F.energy, F.angle = 0.9, math.radians(40)
        fo = bpy.data.objects.new("fill", F)
        sc.collection.objects.link(fo)
        fo.rotation_euler = (math.radians(70), 0, math.radians(100))
        # camera: orthographic, looks along +X, pitched down a little so the floor shows
        pitch = math.radians(9.0)
        cd = bpy.data.cameras.new("cam")
        cd.type = "ORTHO"
        cd.ortho_scale = tot_w
        cd.sensor_fit = "HORIZONTAL"
        cd.clip_start, cd.clip_end = 0.1, 200
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam
        D = 30.0
        centre = Vector((0.0, -cu, cv))
        cam.location = centre + Vector((-D * math.cos(pitch), 0.0, D * math.sin(pitch)))
        cam.rotation_euler = (Vector((math.cos(pitch), 0.0, -math.sin(pitch)))).to_track_quat("-Z", "Y").to_euler()
        rot_cam = cam.rotation_euler.copy()

        for idx, P in enumerate(poses):
            c, ln = idx % cols, idx // cols
            ox = -tot_w / 2 + (c + 0.5) * W                    # panel centre u (screen right)
            oz = -(ln * Hp)                                    # line shift (down)
            shift = np.array([0.0, -ox, oz])
            hp = to_scene(P["pos"], rot) + shift
            bv.build_object(f"h{idx}", mesh, positions=hp, normals=_rot_dirs(P["nrm"], rot), root=args["assets_roots"], blender_space=True)
            if P["wpos"] is not None:
                wp = to_scene(P["wpos"], rot) + shift
                bv.build_object(f"w{idx}", wmesh, positions=wp, normals=_rot_dirs(P["wnrm"], rot), root=args["assets_roots"], blender_space=True)
            if P.get("cloth"):          # optional posed cloth sheets (card_cloth format), e.g. the cape of state_sheet.py --real
                import card_cloth as ccl
                ccl.add_cloth(f"c{idx}", P["cloth"], args["assets_roots"], rot, shift, to_scene, bv.material_from)
            # floor panel
            floor_grid(-1.0, 1.0, -ox - W / 2, -ox + W / 2, 0.5, m_floor, m_line, z=oz)
            # tip path: travelled (bright) and to come (dim)
            pp = to_scene(path_pts, rot) + shift
            k = int(np.searchsorted(path_t, P["t"], side="right"))
            k = max(1, min(k, len(pp)))
            if k >= 2:
                poly_curve(f"pon{idx}", pp[:k], m_path_on, 0.014)
            if k <= len(pp) - 1:
                poly_curve(f"poff{idx}", pp[max(k - 1, 0):], m_path_off, 0.008)
            tp = to_scene(P["tip"], rot) + shift
            ball(tuple(tp), 0.035, m_tip)
            for hi, (hq, ht) in enumerate(zip(hit_pts, hits_t)):
                hq = to_scene(hq, rot) + shift
                ball(tuple(hq), 0.03, m_hit_on if ht <= P["t"] + 1e-6 else m_hit_off)
                text(str(hi + 1), tuple(hq + np.array([0.0, -0.05, 0.06])), rot_cam, 0.07, m_hit_on if ht <= P["t"] + 1e-6 else m_hit_off)
            lab = f"t={P['t']:.2f}s" + (f"   {tags[idx]}" if tags[idx] else "")
            sub = f"spin {P['spin']:.0f}   lift {P['lift']:.2f}"
            base_v = oz + bot
            text(lab, (0.0, -ox, base_v + 0.28), rot_cam, 0.12, m_txt, name="lab")
            text(sub, (0.0, -ox, base_v + 0.13), rot_cam, 0.075, m_txt2, name="sub")
        # header
        hv = top + head_h * 0.45 - 0.0
        text(title, (0.0, -(-tot_w / 2 + 0.1), hv), rot_cam, 0.17, m_txt, align="LEFT", name="head")
        text(dur_txt, (0.0, -(-tot_w / 2 + 0.1), hv - 0.2), rot_cam, 0.095, m_txt2, align="LEFT", name="head2")
        if tot_w >= 3.0:
            text(f"view: {view}   grid 0.5 m", (0.0, -(tot_w / 2 - 0.1), hv), rot_cam, 0.1, m_txt2, align="RIGHT", name="head3")
        else:
            text(f"view: {view}   grid 0.5 m", (0.0, -(-tot_w / 2 + 0.1), hv - 0.36), rot_cam, 0.09, m_txt2, align="LEFT", name="head3")
        os.makedirs(outdir, exist_ok=True)
        path = os.path.join(outdir, f"{hero_id}_{name}_{view}.jpg")
        bv.render(path, res_x, res_y, args["samples"], engine=args["engine"], exposure=0.0)
        out_files.append(path)
    return out_files


def _rot_dirs(d, rot_deg):
    b = bv.g2b(d)
    th = math.radians(rot_deg)
    c, s = math.cos(th), math.sin(th)
    return np.stack([b[..., 0] * c - b[..., 1] * s, b[..., 0] * s + b[..., 1] * c, b[..., 2]], axis=-1)


path_t = np.zeros(1)


def sheet_for_move(args, hero, mesh, wmesh, rig, mid, tip_local, outdir, hero_id):
    global path_t
    mv = hero["moves"][mid]
    dur = float(mv.get("dur", mv["keys"][-1]["t"]))
    hits_t = [float(h["t"]) for h in mv.get("hits", [])]
    ts, tags = pick_frames(dur, args["frames"], hits_t)
    views = args["views"]
    if mid == "guard":
        ts, tags, views = [0.0], [""], ["side", "front", "back", "quarter"]
    # tip path over the whole move
    nsamp = max(2, int(dur * 120), 60 if dur > 0 else 2)
    path_t = np.linspace(0.0, dur, nsamp)
    path = []
    for t in path_t:
        P = rp.pose_move(rig, hero, mid, float(t))
        path.append(rp.tip_world(P, tip_local))
    path = np.array(path)
    hit_pts = []
    for ht in hits_t:
        P = rp.pose_move(rig, hero, mid, ht)
        hit_pts.append(rp.tip_world(P, tip_local))
    poses = [finish_pose(rp.pose_move(rig, hero, mid, t), mesh, wmesh, tip_local, t) for t in ts]
    ht = ", ".join(f"{h:.2f}" for h in hits_t)
    info = f"{mv.get('name', mid)}   dur {dur:.2f}s" + (f"   hits at {ht}s" if ht else "") + (f"   loop {mv['loop']}" if "loop" in mv else "")
    return render_sheet(args, mid, f"{hero_id}  {mid}", poses, tags, path, hit_pts, hits_t, views, outdir, hero_id, mesh, wmesh, info)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse(argv)
    if not args["ids"]:
        print(__doc__)
        return
    hid, mids = args["ids"][0], args["ids"][1:]
    root = args["data"]
    args["assets_roots"] = [os.path.join(root, "assets"), bv.DEFAULT_ASSETS]
    hero, mesh, wmesh = load_hero(root, hid)
    body = mesh.get("body", {})
    rig = rp.Rig(mesh["bones"], body.get("ankle", 0.102), body.get("scale", 1.0))
    tip_local = weapon_tip(wmesh)
    hero["moves"].setdefault("guard", {"name": "guard pose", "dur": 0.0, "keys": [{"t": 0.0, "spin": 0, "lift": 0.0, "pose": {}}], "hits": []})
    if not mids:
        mids = ["guard"] + sorted([m for m in hero["moves"] if m != "guard"], key=lambda m: ORDER.index(m) if m in ORDER else 99)
    outdir = resolve(args["out"]) if args["out"] else os.path.join(REPO, "shots", "poses", hid)
    t0 = time.time()
    files = []
    for mid in mids:
        if mid not in hero["moves"]:
            print(f"pose_sheet: move {mid} not in {hid}.json (has {', '.join(hero['moves'])})")
            continue
        t1 = time.time()
        files += sheet_for_move(args, hero, mesh, wmesh, rig, mid, tip_local, outdir, hid)
        print(f"pose_sheet: {mid} done in {time.time() - t1:.1f}s")
    print(f"pose_sheet: {len(files)} sheets in {time.time() - t0:.1f}s")
    for f in files:
        print("  ", f)


if __name__ == "__main__":
    main()
