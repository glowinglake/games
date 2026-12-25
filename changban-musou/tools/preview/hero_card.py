"""hero_card: hero-select art for the menu: tall card, square portraits and a turntable sheet.  Posed with the real pose math (rigpy.py).

USAGE
    tools/slot.sh blender --background --factory-startup --python tools/preview/hero_card.py -- <hero id> [--data ROOT] [--only card,portrait,icon,turn]
                                                                     [--pose card|guard|MOVE:t] [--engine cycles|eevee] [--samples N] [--out-ui DIR] [--turn-out FILE]
    examples
      hero_card.py -- zhao_yun                                   everything for next/game/data/heroes/zhao_yun.json
      hero_card.py -- zhao_yun_legacy --data tools/preview/testdata        the test hero (see make_testdata.py)
      hero_card.py -- zhao_yun --only icon --pose H1:0.3         only the icon, with the hero 0.3 s into move H1
    Outputs (OUT_UI default ROOT/assets/ui/portraits, TURN default shots/heroes/<id>_turn.jpg):
      OUT_UI/<id>_full.png      1024x1536 PNG, transparent background, hero in a 3/4 stance with the weapon, cinematic key + rim light
      OUT_UI/<id>.png           512x512 PNG, face and shoulders (docs/UI_CONTRACT.md: "Portraits: assets/ui/portraits/<hero id>.png square 512")
      OUT_UI/<id>_icon.png      256x256 PNG, head and shoulders, tight
      TURN                      JPEG contact sheet, 8 views (0, 45 ... 315 degrees) of the guard pose, labelled
    --card-name NAME renames the tall card (default `<id>_full`; pass `<id>` to make the tall card the main portrait, as the factory brief says).
    The card pose is `hero["card_pose"]` (joint dict like guard_pose, optional IK keys) when the hero json has it, else a generic heroic stance built
    on guard_pose (see CARD_POSE below).  `--pose guard` uses guard_pose, `--pose H1:0.3` a moment of a move.
    Palette: hero["palette"] (main, accent, trim, fx) tints the backdrop of the square portraits and the rim light of the card.

Engine: card, portraits use Cycles on the Metal GPU with OpenImageDenoise by default (about 6-10 s each); the turntable uses EEVEE (2-3 s).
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
import pose_sheet as ps       # noqa: E402
import card_poses as cpz      # noqa: E402
import card_cloth as ccl      # noqa: E402
import bpy                    # noqa: E402
from mathutils import Vector  # noqa: E402

REPO = bv.REPO

# Generic heroic stance (degrees).  Weight on the back leg, chest open, weapon arm raised, free hand back.  Replaced by hero["card_pose"] when present.
CARD_POSE = {"spine": [4, -10, 0], "head": [-3, 14, 0],
             "ua_r": [-44, 22, -24], "la_r": [-62, 0, 0], "sword": [68, 0, 0],
             "ua_l": [-16, 0, 38], "la_l": [-40, 0, 0],
             "ul_r": [16, 0, -8], "ll_r": [30, 0, 0], "ul_l": [-30, 0, 7], "ll_l": [30, 0, 0]}


def parse(argv):
    a = {"id": None, "data": os.path.join(REPO, "next", "game"), "only": ["card", "portrait", "icon", "turn"], "pose": "card", "engine": None, "samples": 96,
         "out_ui": None, "turn_out": None, "card_name": None, "yaw": 30.0, "preset": None, "cloth": True, "exp": 0.0, "look": "AgX - Base Contrast"}
    it = iter(argv)
    for x in it:
        if x == "--data":
            a["data"] = ps.resolve(next(it))
        elif x == "--only":
            a["only"] = next(it).split(",")
        elif x == "--pose":
            a["pose"] = next(it)
        elif x == "--engine":
            a["engine"] = next(it)
        elif x == "--samples":
            a["samples"] = int(next(it))
        elif x == "--out-ui":
            a["out_ui"] = ps.resolve(next(it))
        elif x == "--turn-out":
            a["turn_out"] = ps.resolve(next(it))
        elif x == "--card-name":
            a["card_name"] = next(it)
        elif x == "--yaw":
            a["yaw"] = float(next(it))
        elif x == "--preset":
            a["preset"] = next(it)
        elif x == "--no-cloth":
            a["cloth"] = False
        elif x == "--exp":
            a["exp"] = float(next(it))
        elif x == "--look":
            a["look"] = next(it)
        else:
            a["id"] = x
    return a


# ----------------------------------------------------------------------------------------------- pose
def posed(rig, mesh, wmesh, hero, spec, tip_local, preset=None, cloth=True):
    """Returns the finished pose dict of pose_sheet.finish_pose for 'card', 'guard' or 'MOVE:t' (plus P["cloth"]: static hanging cloth sheets)."""
    guard = hero.get("guard_pose", {})
    if spec == "guard":
        P = rp.pose_joints(rig, {k: v for k, v in guard.items()})
    elif ":" in spec:
        mid, t = spec.split(":")
        P = rp.pose_move(rig, hero, mid, float(t))
    else:
        j, _name = cpz.card_joints(hero, preset)
        P = rp.pose_joints(rig, j)
    P["skin"] = rig.skin_mats()
    P["S"] = rp.spin_matrix(P["spin"])[:3, :3]
    out = ps.finish_pose(P, mesh, wmesh, tip_local, 0.0)
    out["cloth"] = []
    if cloth:
        P["pos"] = out["pos"]
        try:
            out["cloth"] = ccl.cloth_sheets(P, mesh, rig.id)
        except Exception as e:                     # never lose a card because of the cloth
            import traceback
            traceback.print_exc()
            print("hero_card: cloth failed:", e)
    return out


def scene_points(P, rot, centre=(0.0, 0.0)):
    """Hero and weapon vertex arrays in Blender axes, turned by rot degrees about Z (0 = facing the camera at -Y)."""
    h = ps.to_scene(P["pos"], rot)
    hn = ps._rot_dirs(P["nrm"], rot)
    w = wn = None
    if P["wpos"] is not None:
        w = ps.to_scene(P["wpos"], rot)
        wn = ps._rot_dirs(P["wnrm"], rot)
    return h, hn, w, wn


def add_hero(prefix, P, mesh, wmesh, roots, rot, shift=(0.0, 0.0, 0.0)):
    h, hn, w, wn = scene_points(P, rot)
    sh = np.asarray(shift, dtype=np.float64)
    bv.build_object(prefix + "_hero", mesh, positions=h + sh, normals=hn, root=roots, blender_space=True)
    if w is not None:
        bv.build_object(prefix + "_weapon", wmesh, positions=w + sh, normals=wn, root=roots, blender_space=True)
    pts = h + sh
    if w is not None:                                    # a long polearm must not shrink the hero on the card: fit the frame to the body, the weapon may leave it
        lo, hi = pts.min(0), pts.max(0)
        ext = hi - lo
        wp = w + sh
        wp = np.clip(wp, lo - ext * np.array([0.55, 0.55, 0.10]), hi + ext * np.array([0.55, 0.55, 0.16]))
        pts = np.concatenate([pts, wp])
    if P.get("cloth"):
        cp = ccl.add_cloth(prefix, P["cloth"], roots, rot, sh, ps.to_scene, bv.material_from)
        if len(cp):
            lo, hi = pts.min(0), pts.max(0)
            pad = (hi - lo) * 0.40                       # a far flying cape must not shrink the hero on the card
            pts = np.concatenate([pts, np.clip(cp, lo - pad, hi + pad)])
    return pts


# ----------------------------------------------------------------------------------------------- camera fit
def fit_camera(pts, direction, lens, aspect, margin=0.06, centre_bias=(0.0, 0.0), sensor=36.0, up=(0, 0, 1)):
    """Perspective camera looking along `direction` (unit, from the camera towards the subject) that frames all points with `margin` of the
    frame free.  The view is centred on the points' bounding box through the lens shift.  Returns (location, rotation_euler, shift_x, shift_y)."""
    f = Vector(direction).normalized()
    r = f.cross(Vector(up)).normalized()
    u = r.cross(f).normalized()
    P = np.asarray(pts, dtype=np.float64)
    c = (P.min(0) + P.max(0)) / 2.0
    R, U, F = np.array(r), np.array(u), np.array(f)
    q = P - c
    px, py, pz = q @ R, q @ U, q @ F
    k = lens / sensor                                         # image half-width (ndc 1) = sensor/2 at focal plane; use x/(z*sensor/lens) with sensor_fit HORIZONTAL
    lo, hi = 0.3, 80.0
    for _ in range(60):
        D = (lo + hi) / 2
        z = D + pz
        if (z <= 0.05).any():
            lo = D
            continue
        nx = px / z * k * 2.0                                 # ndc width -1..1 (sensor_width = 36 -> full width = 1)
        ny = py / z * k * 2.0 * aspect
        xr = (nx.max() - nx.min()) / 2
        yr = (ny.max() - ny.min()) / 2
        need = max(xr, yr) / (1.0 - margin)
        if need > 1.0:
            lo = D
        else:
            hi = D
    D = hi
    z = D + pz
    nx = px / z * k * 2.0
    ny = py / z * k * 2.0 * aspect
    cx = (nx.max() + nx.min()) / 2
    cy = (ny.max() + ny.min()) / 2
    loc = Vector(c) - f * D
    rot = f.to_track_quat("-Z", "Y").to_euler()
    # lens shift is in units of the larger sensor dimension (horizontal here): ndc 2 = 1 unit
    return loc, rot, cx / 2.0 + centre_bias[0], cy / 2.0 / aspect + centre_bias[1]


def make_cam(loc, rot, shift, lens, name="cam"):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = "HORIZONTAL"
    cd.shift_x, cd.shift_y = shift
    cd.clip_start, cd.clip_end = 0.05, 100.0
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.scene.camera = ob
    return ob


def hexcol(s, default):
    try:
        s = s.lstrip("#")
        return tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return default


# ----------------------------------------------------------------------------------------------- renders
def lights_card(target, size, palette, intensity=1.0):
    """Key (warm, front-left, high), blue/palette rim from behind both sides, soft low fill.  Area lights; target in Blender axes."""
    for o in list(bpy.data.objects):
        if o.type == "LIGHT":
            bpy.data.objects.remove(o, do_unlink=True)
    t = Vector(target)
    d = size * 2.6
    k = (size / 1.8) ** 2 * intensity
    fx = hexcol(palette.get("fx", "#9fc4ff"), (0.62, 0.77, 1.0))
    rim_col = tuple(0.35 + 0.65 * c for c in fx)

    def at(yaw, pitch, dist):
        yw, pt = math.radians(yaw), math.radians(pitch)
        return Vector((t.x + math.sin(yw) * math.cos(pt) * dist, t.y - math.cos(yw) * math.cos(pt) * dist, t.z + math.sin(pt) * dist))

    L = {}
    # art 03:20: softer, larger key and weaker rims (skin was blown out by the small hard key and the 4x stronger rims), stronger fill
    L["key"] = bv._area("key", at(-48, 32, d), t, size * 0.95, 125 * k, (1.0, 0.86, 0.70), 1.0)
    L["rim_r"] = bv._area("rim_r", at(142, 22, d * 1.05), t + Vector((0, 0, size * 0.05)), size * 0.55, 300 * k, rim_col, 0.6, sy=size * 1.7)
    L["rim_l"] = bv._area("rim_l", at(-148, 18, d), t + Vector((0, 0, size * 0.05)), size * 0.45, 150 * k, (1.0, 0.76, 0.56), 0.6, sy=size * 1.7)
    L["fill"] = bv._area("fill", at(62, 6, d * 1.15), t, size * 1.5, 24 * k, (0.78, 0.84, 1.0), 1.0)
    L["bounce"] = bv._area("bounce", Vector((t.x, t.y - d * 0.55, 0.02)), t + Vector((0, 0, size * 0.4)), size * 1.4, 6 * k, (1.0, 0.9, 0.78), 1.0)
    return L


def set_world_bg(top, mid, low, env_strength=0.35):
    """Backdrop gradient (camera rays only, window space) of the active world."""
    w = bpy.context.scene.world
    nt = w.node_tree
    for nd in nt.nodes:
        if nd.bl_idname == "ShaderNodeValToRGB" and nd.color_ramp.elements[0].position == 0.0:
            cr = nd.color_ramp
            cr.elements[0].color = list(low) + [1]
            cr.elements[-1].color = list(top) + [1]
            for e in cr.elements:
                if 0.0 < e.position < 1.0:
                    e.color = list(mid) + [1]
    w["cbm_ambient"] = env_strength
    nt.nodes["env"].inputs[1].default_value = env_strength


def render_card(args, hero, mesh, wmesh, rig, tip, roots, outdir):
    P = posed(rig, mesh, wmesh, hero, args["pose"], tip, args["preset"], args["cloth"])
    bv.reset_scene()
    pts = add_hero("card", P, mesh, wmesh, roots, args["yaw"])
    pal = hero.get("palette", {})
    ctr = (pts.min(0) + pts.max(0)) / 2
    height = float(pts[:, 2].max())
    bv.setup_studio(target=tuple(ctr), size=height, ground=True, mood="card", transparent=True, ground_radius=6.0, ambient=0.05, shadow_catcher=True)
    lights_card(tuple(ctr), height, pal)
    lens = 80.0
    d = Vector((0.0, 1.0, 0.0))
    d = Vector((0.0, math.cos(math.radians(4)), math.sin(math.radians(4)))).normalized()      # camera below eye level, looking slightly up
    loc, rot, sx, sy = fit_camera(pts, d, lens, 2.0 / 3.0, margin=0.07, centre_bias=(0.0, 0.0))
    make_cam(loc, rot, (sx, sy), lens)
    name = args["card_name"] or (args["id"] + "_full")
    path = os.path.join(outdir, name + ".png")
    dt = bv.render(path, 1024, 1536, args["samples"], engine=args["engine"] or "cycles", transparent=True, device="GPU", exposure=args["exp"], look=args["look"])
    return path, dt


def render_portrait(args, hero, mesh, wmesh, rig, tip, roots, outdir, size, name, tight):
    """Face and shoulders (tight=False: a little more chest and the weapon arm, 512 px) or head and shoulders (tight=True, 256 px icon).
    Framing comes from the head bone and the head height of the posed mesh."""
    P = posed(rig, mesh, wmesh, hero, args["pose"], tip, args["preset"], args["cloth"])
    bv.reset_scene()
    yaw = args["yaw"] * 0.9
    h, hn, w, wn = scene_points(P, rot=yaw)
    head_b = ps.to_scene(rig.g[rig.id["head"]][:3, 3][None], yaw)[0]
    hh = float(h[:, 2].max()) - head_b[2]                    # head bone to the top of the hair / hat
    half_h = hh * (1.5 if tight else 1.95)                    # half of the square frame, metres
    mid = np.array([head_b[0], head_b[1], head_b[2] + hh * 1.12 - half_h])
    bv.build_object("p_hero", mesh, positions=h, normals=hn, root=roots, blender_space=True)
    if w is not None:
        bv.build_object("p_weapon", wmesh, positions=w, normals=wn, root=roots, blender_space=True)
    if P.get("cloth"):
        ccl.add_cloth("p", P["cloth"], roots, yaw, (0, 0, 0), ps.to_scene, bv.material_from)
    acc = hexcol(hero.get("palette", {}).get("accent", "#1c3f7a"), (0.11, 0.25, 0.48))
    lsize = max(hh * 4.0, 0.8)
    bv.setup_studio(target=tuple(mid), size=lsize, ground=False, mood="card", transparent=False)
    set_world_bg(tuple(0.03 + 0.10 * c for c in acc), tuple(0.045 + 0.22 * c for c in acc), tuple(0.07 + 0.30 * c for c in acc), 0.25)
    lights_card(tuple(mid), lsize, hero.get("palette", {}), 1.0)
    lens = 100.0
    dirv = Vector((0.0, math.cos(math.radians(2)), math.sin(math.radians(2))))
    corners = np.array([[x, mid[1], z] for x in (mid[0] - half_h, mid[0] + half_h) for z in (mid[2] - half_h, mid[2] + half_h)])
    loc, rot, sx, sy = fit_camera(corners, dirv, lens, 1.0, margin=0.0)
    make_cam(loc, rot, (sx, sy), lens)
    path = os.path.join(outdir, name + ".png")
    dt = bv.render(path, size, size, args["samples"], engine=args["engine"] or "cycles", transparent=False, device="GPU")
    return path, dt


def render_turn(args, hero, mesh, wmesh, rig, tip, roots, out):
    P = posed(rig, mesh, wmesh, hero, "guard", tip, None, args["cloth"])
    cols, rows = 4, 2
    bv.reset_scene()
    ps._SPHERE.clear()
    sc = bpy.context.scene
    hts = float(P["pos"][:, 1].max())
    ext = float(max(abs(P["pos"][:, 0]).max(), abs(P["pos"][:, 2]).max(), 0.6))
    if P["wpos"] is not None:
        ext = max(ext, float(abs(P["wpos"][:, [0, 2]]).max()))
    W = 2 * ext + 0.3
    Hp = hts + 0.75
    head_h = 0.45
    tot_w, tot_h = cols * W, rows * Hp + head_h
    ppm = min(1100.0 / W, 2048.0 / tot_w)
    res_x, res_y = int(round(tot_w * ppm)), int(round(tot_h * ppm))
    res_y += res_y % 2
    bv._world("flat", False, 0.9)
    m_floor = ps.solid("floor", (0.60, 0.61, 0.64), 0.95)
    m_line = ps.emission("gridline", (0.36, 0.37, 0.40), 1.0)
    m_txt = ps.emission("txt", (0.05, 0.05, 0.08), 1.0)
    m_txt2 = ps.emission("txt2", (0.30, 0.30, 0.36), 1.0)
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
    pitch = math.radians(9.0)
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = tot_w
    cd.sensor_fit = "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.1, 200
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    top, bot = hts + 0.12, -0.62
    cv = (top + head_h) - tot_h / 2
    Dd = 30.0
    cam.location = Vector((0.0, 0.0, cv)) + Vector((-Dd * math.cos(pitch), 0.0, Dd * math.sin(pitch)))
    cam.rotation_euler = Vector((math.cos(pitch), 0.0, -math.sin(pitch))).to_track_quat("-Z", "Y").to_euler()
    rot_cam = cam.rotation_euler.copy()
    for k in range(8):
        c, ln = k % cols, k // cols
        ox = -tot_w / 2 + (c + 0.5) * W
        oz = -(ln * Hp)
        shift = np.array([0.0, -ox, oz])
        rot = -90.0 + k * 45.0            # view 0 = the camera sees the front (hero faces -X toward the camera)
        add_hero(f"t{k}", P, mesh, wmesh, roots, rot, shift)
        ps.floor_grid(-1.0, 1.0, -ox - W / 2, -ox + W / 2, 0.5, m_floor, m_line, z=oz)
        ps.text(f"{k * 45} deg" + ("  front" if k == 0 else "  back" if k == 4 else ""), (0.0, -ox, oz + bot + 0.25), rot_cam, 0.11, m_txt, name="lab")
    ps.text(f"{args['id']}  turntable (guard pose)", (0.0, -(-tot_w / 2 + 0.1), top + head_h * 0.45), rot_cam, 0.15, m_txt, align="LEFT", name="head")
    dt = bv.render(out, res_x, res_y, 40, engine="eevee")
    return out, dt


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = parse(argv)
    if not args["id"]:
        print(__doc__)
        return
    root = args["data"]
    roots = [os.path.join(root, "assets"), bv.DEFAULT_ASSETS]
    hero, mesh, wmesh = ps.load_hero(root, args["id"])
    body = mesh.get("body", {})
    rig = rp.Rig(mesh["bones"], body.get("ankle", 0.102), body.get("scale", 1.0))
    tip = ps.weapon_tip(wmesh)
    outdir = args["out_ui"] or os.path.join(root, "assets", "ui", "portraits")
    os.makedirs(outdir, exist_ok=True)
    turn_out = args["turn_out"] or os.path.join(REPO, "shots", "heroes", args["id"] + "_turn.jpg")
    res = []
    t0 = time.time()
    if "card" in args["only"]:
        res.append(("card", *render_card(args, hero, mesh, wmesh, rig, tip, roots, outdir)))
    if "portrait" in args["only"]:
        res.append(("portrait", *render_portrait(args, hero, mesh, wmesh, rig, tip, roots, outdir, 512, args["id"], False)))
    if "icon" in args["only"]:
        res.append(("icon", *render_portrait(args, hero, mesh, wmesh, rig, tip, roots, outdir, 256, args["id"] + "_icon", True)))
    if "turn" in args["only"]:
        res.append(("turn", *render_turn(args, hero, mesh, wmesh, rig, tip, roots, turn_out)))
    for k, p, dt in res:
        print(f"hero_card: {k:9s} {dt:5.1f}s  {p}")
    print(f"hero_card: total {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
