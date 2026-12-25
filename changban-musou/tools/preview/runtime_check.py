"""runtime_check: engine-free checks of the runtime side of the factory (MeshBin, Rig, PoseMath, ClothSim, FighterBody).
Runs the real GDScript files through tools/check/gdsim.py (GDScript -> Python), never starts Godot.

    python3 -I tools/preview/runtime_check.py            all checks
    python3 -I tools/preview/runtime_check.py pose mesh  only these: pose mesh body legacy fighters cloth

pose   PoseMath.joints + PoseMath.solve + Rig against the numpy port (tools/preview/rigpy.py): moves of 7 heroes at 5 times, partial IK weights,
       run cycle overlay, lift and air (a few hundred poses, tolerance 1e-9)
mesh   MeshBin.load_mesh reads the byte layout of cbm2 files: compares every array with the raw file, crowd layout, missing file -> fallback box
body   FighterBody on the preview test hero (cbm2 mesh from tools/preview/testdata, real weapon cao_cao, header cloth added here): setup, ticks through
       every mode (free run move guard react dodge air launch down getup stun dead win intro) and the engine view dictionary `pose(v, dt)`, level of detail 0-3, tiers
legacy FighterBody without hero and weapon meshes (legacy hero + sword, hero.gd cloth set), served from cbm2 copies of the .res meshes
fighters two real Fighters (engine) with a real FighterBody each, random input for 40 simulated seconds: the real view dictionary reaches pose()
cloth  ClothSim collision against a capsule

What gdsim cannot do (stubbed here, so these are NOT checked): rendering, shaders, NoiseTexture2D, FastNoiseLite.get_seamless_image, loading .res files
(the legacy hero mesh path of FighterBody is therefore not run here), threads, real frame times.
"""
import json
import math
import os
import shutil
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "check"))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import rigpy as rp  # noqa: E402
from gdsim import Sim  # noqa: E402
from gdrt.vec import Vector2, Vector3  # noqa: E402
from gdrt.containers import Array, Dictionary, PackedVector3Array  # noqa: E402

GAME = os.path.join(REPO, "next", "game")
TEST = os.path.join(HERE, "testdata")
FAILS = []


def check(ok, label):
    if not ok:
        FAILS.append(label)
        print("FAIL", label)
    return ok


def gd(o):
    if isinstance(o, dict):
        return Dictionary({k: gd(v) for k, v in o.items()})
    if isinstance(o, list):
        if len(o) == 3 and all(isinstance(x, (int, float)) for x in o):
            return Vector3(*o)
        return Array([gd(x) for x in o])
    return o


def overlay():
    """A scratch project: copies of scripts/shaders/data of next/game, linked assets, and the preview test hero as a cbm2 hero mesh."""
    root = tempfile.mkdtemp(prefix="runtime_check_")
    for d in ("scripts", "shaders", "data"):
        shutil.copytree(os.path.join(GAME, d), os.path.join(root, d))
    for f in ("project.godot", "main.tscn"):
        shutil.copy(os.path.join(GAME, f), os.path.join(root, f))
    os.makedirs(os.path.join(root, "assets", "heroes"))
    os.makedirs(os.path.join(root, "assets", "weapons"))
    for d in ("char", "world", "fx", "audio"):
        os.symlink(os.path.join(GAME, "assets", d), os.path.join(root, "assets", d))
    for n in ("zhao_yun_legacy",):
        for ext in (".bin", ".json"):
            shutil.copyfile(os.path.join(TEST, "assets", "heroes", n + ext), os.path.join(root, "assets", "heroes", n + ext))
    for ext in (".bin", ".json"):
        shutil.copyfile(os.path.join(TEST, "legacy_soldier_a" + ext), os.path.join(root, "assets", "heroes", "legacy_soldier_a" + ext))
        shutil.copyfile(os.path.join(TEST, "legacy_hero" + ext), os.path.join(root, "assets", "heroes", "legacy_hero" + ext))
        shutil.copyfile(os.path.join(TEST, "legacy_sword" + ext), os.path.join(root, "assets", "heroes", "legacy_sword" + ext))
        for wn in ("cao_cao", "xiao_qiao", "xiao_qiao_l", "lu_bu", "zhou_yu"):
            src = os.path.join(GAME, "assets", "weapons", wn + ext)
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(root, "assets", "weapons", wn + ext))
    # header cloth for the test hero: cape, neck ribbon, hip panel
    p = os.path.join(root, "assets", "heroes", "zhao_yun_legacy.json")
    h = json.load(open(p))
    cape = [[-math.sin((i / 5 - 1) * 1.25) * 0.225, 1.42 - abs(i / 5 - 1) * 0.022, -math.cos((i / 5 - 1) * 1.25) * 0.178] for i in range(11)]
    h["cloth"] = [
        {"kind": "cape", "bone": "chest", "pins": cape, "len": 1.2, "width": [0.66, 1.62], "material": "brocade", "drag": 0.988, "air": 4.2, "gpu": True},
        {"kind": "ribbon", "bone": "head", "pins": [[0.0, 1.72, -0.11], [0.024, 1.72, -0.11]], "len": 0.58, "width": [0.03, 0.045], "material": "sash", "gpu": False},
        {"kind": "skirt_panel", "bone": "pelvis", "pins": [[0.15, 1.0, 0.15], [0.17, 1.0, 0.14], [0.19, 1.0, 0.13]], "len": 0.5, "width": [0.05, 0.085], "material": "robe", "gpu": False}]
    h["sockets"] = {"back_mount": {"pos": [0.0, 1.3, -0.25], "bone": "chest", "dir": [0.3, 1.0, 0.0]}}
    json.dump(h, open(p, "w"), separators=(",", ":"))
    for st in ("closed", "open"):
        for ext in (".bin", ".json"):
            shutil.copyfile(os.path.join(root, "assets", "weapons", "cao_cao" + ext), os.path.join(root, "assets", "weapons", "cao_cao_" + st + ext))
    return root


def stub(sim):
    """gdsim has no noise textures: give the two static caches a plain texture."""
    sim.load("CharKit")._cache["noise"] = None
    sim.load("Fx")._nfbm = sim.engine.cls("ImageTexture")()


# ------------------------------------------------------------------------------------------------------------------ pose
def check_pose():
    sim = Sim(GAME)
    PM = sim.load("PoseMath")
    root = os.path.join(GAME, "data", "heroes")
    guard0 = {"spine": [8, -12, 0], "head": [-4, 10, 0], "ua_r": [-28, 0, -14], "la_r": [-62, 0, 0], "sword": [62, 0, 0], "ua_l": [-22, 0, 16], "la_l": [-68, 0, 0],
              "ul_r": [12, 0, -5], "ll_r": [18, 0, 0], "ul_l": [-24, 0, 5], "ll_l": [26, 0, 0]}

    def eul_err(r_rig, g_rig):
        e = 0.0
        for i in range(22):
            o = g_rig.g[i].origin
            e = max(e, float(np.abs(r_rig.g[i][:3, 3] - np.array([o.x, o.y, o.z])).max()))
            b = g_rig.g[i].basis
            m = np.array([[b.x.x, b.y.x, b.z.x], [b.x.y, b.y.y, b.z.y], [b.x.z, b.y.z, b.z.z]])
            e = max(e, float(np.abs(r_rig.g[i][:3, :3] - m).max()))
        return e

    def npv(v):
        return np.array([v.x, v.y, v.z]) if hasattr(v, "x") else float(v)

    worst = 0.0
    n = 0
    for hid, mids in (("zhao_yun", ["L1", "H3", "MU"]), ("zhang_fei", ["L1", "H1", "MU"]), ("huang_zhong", ["L1", "JH"]), ("liu_bei", ["L2", "H2"]), ("xiao_qiao", ["L3", "MF"])):
        h = json.load(open(os.path.join(root, hid + ".json")))
        for mid in mids:
            mv = h["moves"].get(mid)
            if mv is None:
                continue
            for f in (0.0, 0.2, 0.5, 0.8, 1.0):
                t = f * mv.get("dur", 1.0)
                r_rig = rp.Rig()
                rp.pose_move(r_rig, h, mid, t)
                g_rig = sim.new("Rig")
                res = PM.joints(gd(mv["keys"]), t, PM.vec_dict(gd(h.get("guard_pose", {}))))
                PM.solve(g_rig, res["j"], Dictionary({"ik": res["ik"], "lift": res["lift"], "grounded": True}))
                e = eul_err(r_rig, g_rig)
                worst = max(worst, e)
                n += 1
    check(worst < 1e-9, "pose: moves vs rigpy, worst %.2e" % worst)
    print("pose: %d move poses, worst difference to rigpy %.2e" % (n, worst))
    # blends of idle and run with partial IK weights, gait, lift and air
    worst2 = 0.0
    n2 = 0
    for hid in ("zhang_fei", "huang_zhong", "zhao_yun", "lu_bu", "xiao_qiao", "liu_bei"):
        h = json.load(open(os.path.join(root, hid + ".json")))
        guard = PM.vec_dict(gd({**guard0, **h.get("guard_pose", {})}))
        idle = guard.duplicate()
        idle.merge(PM.vec_dict(gd(h.get("idle_pose", {}))), True)
        run = PM.vec_dict(gd({"spine": [20, 5, 0], "head": [-14, -3, 0], "ua_r": [30, 0, -24], "la_r": [-40, 0, 0], "sword": [112, 0, 0], "ua_l": [-20, 0, 12],
                              "la_l": [-90, 0, 0], "ul_l": [-40, 0, 2], "ll_l": [30, 0, 0], "ul_r": [0, 0, -2], "ll_r": [60, 0, 0]}))
        run.merge(PM.vec_dict(gd(h.get("run_pose", {}))), True)
        for r in (0.0, 0.25, 0.6, 1.0):
            m = PM.mix(idle, run, r)
            for gait, phase, lift, grounded in ((0.0, 0.0, 0.0, True), (r, 1.3 + r, 0.0, True), (0.0, 0.0, 0.2, True), (0.0, 0.0, 0.5, False)):
                g_rig = sim.new("Rig")
                PM.solve(g_rig, m["j"], Dictionary({"ik": m["ik"], "lift": lift, "grounded": grounded, "gait": gait, "phase": phase}))
                r_rig = rp.Rig()
                rp.solve(r_rig, {k: npv(v) for k, v in m["j"].items()}, {"ik": {k: float(v) for k, v in m["ik"].items()}, "lift": lift, "grounded": grounded,
                                                                       "gait": gait, "phase": phase})
                worst2 = max(worst2, eul_err(r_rig, g_rig))
                n2 += 1
    check(worst2 < 1e-9, "pose: blends vs rigpy, worst %.2e" % worst2)
    print("pose: %d blended poses (partial IK, gait, lift, air), worst difference %.2e" % (n2, worst2))


# ------------------------------------------------------------------------------------------------------------------ mesh
def check_mesh(root):
    sim = Sim(root)
    stub(sim)
    MB = sim.load("MeshBin")
    src = os.path.join(root, "assets", "heroes", "legacy_hero")
    hd = json.load(open(src + ".json"))
    raw = open(src + ".bin", "rb").read()
    m = MB.load_mesh("res://assets/heroes/legacy_hero")
    worst = 0.0
    for i, s in enumerate(hd["surfaces"]):
        n, off = s["verts"], s["off"]
        a = m.surface_get_arrays(i)
        pos = np.frombuffer(raw, "<f4", n * 3, off).reshape(n, 3)
        got = np.array([[v.x, v.y, v.z] for v in a[0]])
        tan = np.frombuffer(raw, "<f4", n * 4, off + n * 24).reshape(n, 4)
        col = np.frombuffer(raw, "<f4", n * 4, off + n * 56).reshape(n, 4)
        bi = np.frombuffer(raw, "<i4", n * 4, off + n * 72).reshape(n, 4)
        idx = np.frombuffer(raw, "<i4", s["tris"] * 3, off + n * 104)
        worst = max(worst, float(np.abs(pos - got).max()), float(np.abs(tan - np.array(list(a[2])).reshape(n, 4)).max()),
                    float(np.abs(col - np.array([[c.r, c.g, c.b, c.a] for c in a[3]])).max()), float(np.abs(bi - np.array(list(a[10])).reshape(n, 4)).max()),
                    float(np.abs(idx - np.array(list(a[12]))).max()))
        check(m.surface_get_name(i) == s["name"], "mesh: surface name %s" % s["name"])
    check(worst == 0.0, "mesh: arrays differ from the file by %.2e" % worst)
    print("mesh: %d surfaces of the legacy hero equal the file bytes (worst %.1e)" % (len(hd["surfaces"]), worst))
    c = MB.load_mesh("res://assets/heroes/legacy_soldier_a", True)
    a = c.surface_get_arrays(0)
    check(a[6] is not None and a[7] is not None and a[10] is None, "mesh: crowd layout (CUSTOM0/1, no BONES)")
    box = MB.load_mesh("res://assets/heroes/does_not_exist")
    check(not MB.is_real(box) and box.get_surface_count() == 1, "mesh: fallback box")
    check(MB.load_mesh("res://assets/heroes/does_not_exist") == box, "mesh: fallback is cached (one warning)")
    check(len(MB.materials("res://assets/heroes/legacy_hero")) == 20, "mesh: one material per surface")
    sk = MB.socket(MB.header("res://assets/weapons/cao_cao"), "grip_l") if MB.exists("res://assets/weapons/cao_cao") else {"pos": Vector3(0, 0, 0.1)}
    check(abs(sk["pos"].z - 0.1) < 1e-6, "mesh: socket helper")


# ------------------------------------------------------------------------------------------------------------------ body
def view(**kw):
    d = {"mode": "free", "t": 0.0, "dur": 0.0, "speed": 0.0, "run_speed": 6.6, "phase": 0.0, "vy": 0.0, "grounded": True, "move_id": "", "move_t": 0.0,
         "react": Vector2(0, 1), "react_side": 1.0, "kind": "", "block_t": 0.0, "dodge_dir": Vector3(0, 0, 1), "flash": 0.0, "statuses": Dictionary(),
         "armor_glow": 0.0, "tele": 0.0, "fade": 1.0, "win": False, "rage": 0, "musou": False}
    d["trail"] = Dictionary({"on": False, "style": "blade", "color": "", "entry": Dictionary()})
    d.update(kw)
    return Dictionary(d)


def check_body(root):
    sim = Sim(root)
    stub(sim)
    hero = gd(json.load(open(os.path.join(TEST, "data", "heroes", "zhao_yun_legacy.json"))))
    weapon = gd(json.load(open(os.path.join(TEST, "data", "weapons", "zhao_yun_legacy.json"))))
    weapon["id"] = "cao_cao"
    fb = sim.new("FighterBody")
    fb.setup(hero, weapon, 3)
    check(not fb.legacy, "body: cbm2 hero mesh used")
    tree = sim.tree
    holder = sim.engine.cls("Node3D")()
    tree.root.add_child(sim.engine.cls("Camera3D")())
    tree.root.add_child(holder)
    holder.add_child(fb)
    check(fb.is_inside_tree() and len(fb._cl) >= 3 and len(fb._trails) == 1, "body: cloth and trail built in _ready (%d cloth entries)" % len(fb._cl))
    plan = [("free", {}), ("run", {"mode": "free", "speed": 6.6}), ("move L1", {"mode": "move", "move_id": "L1"}), ("move H3", {"mode": "move", "move_id": "H3"}),
            ("guard", {"mode": "guard", "block_t": 0.8}), ("react", {"mode": "react", "react": Vector2(0.3, 0.9), "dur": 0.4}), ("dodge", {"mode": "dodge", "dur": 0.42}),
            ("air", {"mode": "air", "vy": 3.0, "grounded": False}), ("launch", {"mode": "launch", "grounded": False}), ("stun", {"mode": "stun", "kind": "break"}),
            ("down", {"mode": "down"}), ("getup", {"mode": "getup", "dur": 0.5}), ("dead", {"mode": "dead", "fade": 0.5}), ("win", {"mode": "win"}), ("intro", {"mode": "intro"})]
    for name, kw in plan:
        for k in range(40):
            kw2 = dict(kw)
            kw2["t"] = k / 60.0
            if name.startswith("move"):
                kw2["move_t"] = k / 60.0 * 1.4
            if name == "run":
                kw2["phase"] = (k * 0.2) % 6.283
            kw2["trail"] = Dictionary({"on": name.startswith("move"), "style": "blade", "color": "", "entry": Dictionary()})
            fb.tick(1.0 / 60.0, view(**kw2))
            tree.step(1.0 / 60.0)
        ys = [b.origin.y for b in fb._rig.g]
        check(min(ys) > -0.05 or name == "dead", "body: %s: a bone is below the ground (%.3f)" % (name, min(ys)))
        check(all(math.isfinite(v) for b in fb._rig.g for v in (b.origin.x, b.origin.y, b.origin.z)), "body: %s: NaN in the pose" % name)
    print("body: %d modes ticked (40 frames each), no script error" % len(plan))
    # the engine view dictionary (Fighter._update_view)
    for mode, extra in (("free", {}), ("move", {"move": "L1", "t": 0.1}), ("react", {"react": 0.1, "react_dir": Vector2(0.5, 0.8)}), ("dead", {"dead_t": 0.5}), ("win", {})):
        v = Dictionary({"mode": mode, "speed": 0.0, "phase": 0.0, "vy": 0.0, "grounded": True, "block": 0.0, "dodge_dir": Vector3(0, 0, 1), "trail_info": Dictionary({"on": False, "style": "blade", "color": "", "entry": Dictionary()}),
                        "flash": 0.0, "statuses": Dictionary(), "armor_glow": 0.0, "tele": 0.0, "fade": 1.0, "win": False, "rage": 1, "musou": False})
        v.merge(gd(extra), True)
        fb.pose(v, 1.0 / 60.0)
    check(fb.weapon_tip(0) is not None and fb.hand_pos("l") is not None and fb.bone_pos("head") is not None, "body: anchors")
    print("body: engine view dictionary pose(v, dt) and anchors ok")
    # player rim (team colour) and the timing split
    FB0 = sim.load("FighterBody")
    FB0.timing.clear()
    for pl, tm in ((True, 0), (True, 1), (False, 0)):
        fb.pose(Dictionary({"mode": "free", "player": pl, "team": tm}), 1.0 / 60.0)
        rim = fb._mats[0].get_shader_parameter("rim_col")
        if pl:
            check(rim.w > 0.0 and (rim.z > rim.x if tm == 0 else rim.x > rim.z), "body: player rim is the team colour (team %d: %s)" % (tm, rim))
        else:
            check(rim.w == 0.0, "body: no rim on other fighters")
    tm_keys = sorted(str(k) for k in FB0.timing.keys())
    check(all(k in tm_keys for k in ("view", "fx", "pose", "ik", "skin", "trail", "cloth", "calls", "solved")), "body: timing keys %s" % tm_keys)
    print("body: rim and timing ok", tm_keys)
    fb._lod_t = 1e9
    sizes = []
    for nl in (1, 2, 3, 0, 2, 0):
        fb._set_lod(nl)
        sizes.append([(e["sim"].nx, e["sim"].ny) for e in fb._cl][0])
        for k in range(20):
            fb.tick(1.0 / 60.0, view(mode="free", speed=3.0, phase=k * 0.3))
            tree.step(1.0 / 60.0)
    check(sizes[0] == (5, 7) and sizes[1] == (4, 5) and sizes[3] == (7, 9), "body: cape grid per level of detail %s" % sizes)
    fb.set_tier(0)
    fb.set_tier(2)
    print("body: levels of detail 0-3 and tiers ok, cape grids", sizes)
    # two weapons (dual pair with a left twin file) and a weapon in the left hand (bow stance)
    for label, wid, dual, stance in (("dual", "xiao_qiao", True, "dual"), ("bow stance", "cao_cao", False, "bow"), ("tier_min + pennant", "lu_bu", False, "two"), ("banner", "zhou_yu", False, "two")):
        h2 = gd(json.load(open(os.path.join(TEST, "data", "heroes", "zhao_yun_legacy.json"))))
        h2["stance"] = stance
        w2 = Dictionary({"id": wid, "dual": dual, "type": "bow" if stance == "bow" else "dao", "grip": stance, "tiers": weapon["tiers"]})
        b2 = sim.new("FighterBody")
        b2.setup(h2, w2, 1)
        holder.add_child(b2)
        n_weapons = len(b2._wp)
        for k in range(30):
            b2.tick(1.0 / 60.0, view(mode="move" if k > 10 else "free", move_id="L1", move_t=k / 60.0 * 1.4, trail=Dictionary({"on": True, "style": "blade", "color": "", "entry": Dictionary()})))
            tree.step(1.0 / 60.0)
        sides = [w["side"] for w in b2._wp]
        check((label == "dual" and sides == ["r", "l"] and len(b2._trails) == 2) or (label == "bow stance" and sides == ["l"]) or (label not in ("dual", "bow stance") and sides == ["r"]), "body: %s weapons %s" % (label, sides))
        if label in ("tier_min + pennant", "banner"):
            for tt in (0, 1, 2, 3):
                b2.set_tier(tt)
            check(len(b2._sway_w) >= 1, "body: %s: weapon cloth surface sways (lag)" % label)
            check(all(e["kind"] == "tassel" for e in b2._cl if e["space"] == "w0"), "body: %s: only tassels are simulated" % label)
        if label == "dual":
            check((b2.weapon_tip(0) - b2.weapon_tip(1)).length() > 0.05, "body: dual tips differ")
            check(b2._cur.has("sword_l"), "body: sword_l used with a left weapon")
        check(fb._cur.has("sword_l") is False, "body: sword_l absent without a left weapon")
        print("body: %s: weapons on sides %s, trails %d" % (label, sides, len(b2._trails)))
    # preload API: prewarm (worker threads) and warm (one throw-away body)
    FB = sim.load("FighterBody")
    FB.prewarm(Array([hero]), Array([weapon, "lu_bu"]))
    wb = FB.warm(holder, hero, weapon, 2)
    check(wb.is_inside_tree() and wb._built and len(wb._wp) == 1, "body: FighterBody.warm builds a body in the tree")
    for k in range(5):
        wb.tick(1.0 / 60.0, view(mode="free"))
        tree.step(1.0 / 60.0)
    wb.queue_free()
    tree.step(1.0 / 60.0)
    check(wb not in FB._bodies, "body: warm body leaves the rank registry when freed")
    print("body: prewarm and warm ok")


def check_carry_states(root):
    """A weapon that rests on a socket of the hero mesh in some modes, and a weapon with states picked by the pose scalar `open`."""
    sim = Sim(root)
    stub(sim)
    tree = sim.tree
    holder = sim.engine.cls("Node3D")()
    tree.root.add_child(sim.engine.cls("Camera3D")())
    tree.root.add_child(holder)
    h = gd(json.load(open(os.path.join(TEST, "data", "heroes", "zhao_yun_legacy.json"))))
    h["carry"] = Dictionary({"socket": "back_mount", "modes": Array(["free"])})
    w = Dictionary({"id": "cao_cao", "dual": False, "type": "dao", "grip": "one", "tiers": gd([{"tint": "#ffffff", "glow": 0.2}])})
    fb = sim.new("FighterBody")
    fb.setup(h, w, 0)
    holder.add_child(fb)
    for k in range(20):
        fb.tick(1 / 60.0, view(mode="free"))
    stowed = fb.weapon_base(0)
    for k in range(20):
        fb.tick(1 / 60.0, view(mode="guard"))
    held = fb.weapon_base(0)
    check(stowed.z < -0.05 and (stowed - held).length() > 0.2, "carry: stowed on the back %s, in the hand %s" % (stowed, held))
    print("carry: weapon base stowed at %s, held at %s" % (stowed, held))
    # states
    h2 = gd(json.load(open(os.path.join(TEST, "data", "heroes", "zhao_yun_legacy.json"))))
    h2["moves"]["P1"] = gd({"dur": 1.0, "keys": [{"t": 0.0, "spin": 0, "lift": 0, "pose": {"open": 1.0}}, {"t": 1.0, "spin": 0, "lift": 0, "pose": {"open": 1.0}}], "hits": []})
    h2["moves"]["P0"] = gd({"dur": 1.0, "keys": [{"t": 0.0, "spin": 0, "lift": 0, "pose": {"open": 0.0}}, {"t": 1.0, "spin": 0, "lift": 0, "pose": {"open": 0.0}}], "hits": []})
    w2 = Dictionary({"id": "cao_cao", "dual": False, "type": "parasol", "grip": "one", "model": Dictionary({"open": 0.5, "states": Dictionary({"closed": 0.0, "open": 1.0})}), "tiers": gd([{"tint": "#ffffff", "glow": 0.2}])})
    b2 = sim.new("FighterBody")
    b2.setup(h2, w2, 0)
    holder.add_child(b2)
    seen = []
    for mid in ("P1", "P0", "P1"):
        for k in range(30):
            b2.tick(1 / 60.0, view(mode="move", move_id=mid, move_t=k / 60.0))
        seen.append(b2._wp[0]["state"])
    check(seen == ["open", "closed", "open"], "states: parasol meshes picked by open: %s" % seen)
    print("states: pose scalar open picks the mesh:", seen)


def check_legacy(root):
    """The legacy path of FighterBody (no hero mesh, no weapon mesh): gdsim cannot read .res files, so the legacy meshes are served from their cbm2 copies."""
    from gdrt import globals as G
    sim = Sim(root)
    stub(sim)
    MB = sim.load("MeshBin")
    orig = G.resource_loader

    def loader(path):
        if path == "res://assets/char/hero.res":
            return MB.load_mesh("res://assets/heroes/legacy_hero")
        if path == "res://assets/char/sword.res":
            return MB.load_mesh("res://assets/heroes/legacy_sword")
        return orig(path)
    G.resource_loader = loader
    GD = sim.load("GameData")
    for hid in ("zhao_yun", "zhang_fei", "huang_zhong"):
        hero = GD.hero(hid)
        weapon = GD.weapon(str(hero["weapon"]))
        fb = sim.new("FighterBody")
        fb.setup(hero, weapon, 3)
        check(fb.legacy, "legacy: %s uses the legacy mesh" % hid)
        holder = sim.engine.cls("Node3D")()
        sim.tree.root.add_child(sim.engine.cls("Camera3D")())
        sim.tree.root.add_child(holder)
        holder.add_child(fb)
        for mode, kw in (("free", {}), ("move", {"move_id": "L1"}), ("guard", {"block_t": 0.5}), ("dead", {"fade": 0.8})):
            for k in range(30):
                kw2 = dict(kw)
                kw2["t"] = k / 60.0
                if mode == "move":
                    kw2["move_t"] = k / 60.0
                fb.tick(1.0 / 60.0, view(mode=mode, **kw2))
                sim.tree.step(1.0 / 60.0)
        check(len(fb._cl) == 6, "legacy: %s cloth entries %d (cape, 2 neck tails, 2 hip tails, tassel)" % (hid, len(fb._cl)))
        print("legacy: %s ok (stance %s, %d cloth sheets, %d weapons)" % (hid, fb.stance, len(fb._cl), len(fb._wp)))
    G.resource_loader = orig


def check_fighters(root):
    """Two real Fighters (engine) with real FighterBody views, 40 simulated seconds of random input, a launch and a guard break: the real view dictionary reaches pose()."""
    import random
    from gdrt import globals as G
    sim = Sim(root)
    stub(sim)
    MB = sim.load("MeshBin")
    orig = G.resource_loader

    def loader(path):
        if path == "res://assets/char/hero.res":
            return MB.load_mesh("res://assets/heroes/legacy_hero")
        if path == "res://assets/char/sword.res":
            return MB.load_mesh("res://assets/heroes/legacy_sword")
        return orig(path)
    G.resource_loader = loader
    sim.tree.root.add_child(sim.engine.cls("Camera3D")())

    def spawn(hid, team, pos):
        f = sim.new("Fighter")
        f.setup(hid, 0, team, 1.0)
        f.player = team == 0
        f.build_body()
        f.position = Vector3(pos[0], 0, pos[1])
        h = sim.engine.cls("Node3D")()
        sim.tree.root.add_child(h)
        h.add_child(f)
        return f
    a = spawn("zhao_yun", 0, (0, 0))
    b = spawn("zhang_fei", 1, (1.2, 0))
    random.seed(5)
    modes = {}
    for frame in range(60 * 40):
        for f, other in ((a, b), (b, a)):
            d = other.position - f.position
            f.command(Vector3(d.x, 0, d.z).normalized() * (1.0 if d.length() > 1.5 else 0.0), random.random() < 0.06, False)
            r = random.random()
            if r < 0.05:
                f.press("light")
            elif r < 0.07:
                f.press("heavy")
            elif r < 0.075:
                f.press("dodge")
            elif r < 0.078:
                f.press("jump")
        a.tick(1 / 60.0)
        b.tick(1 / 60.0)
        for f in (a, b):
            f.take_events()
            modes[f._mode()] = modes.get(f._mode(), 0) + 1
        if frame == 600:
            b.take_hit({"dmg": 5.0, "stun": 0.4, "launch": 9.0, "knock": 3.0, "break": 0.0, "shape": "circle", "range": 1.0, "team": 0}, Vector2(0, 0), None)
        if frame == 1200:
            a.take_hit({"dmg": 5.0, "stun": 0.4, "launch": 0.0, "knock": 3.0, "break": 120.0, "shape": "circle", "range": 1.0, "team": 1}, Vector2(1.2, 0), None)
        sim.tree.step(1 / 60.0)
    check(all(k in modes for k in ("free", "move", "guard", "dodge", "air", "launch", "down", "react")), "fighters: modes seen %s" % modes)
    print("fighters: 40 s, two real Fighters with a FighterBody each, modes seen", modes)
    G.resource_loader = orig


# ------------------------------------------------------------------------------------------------------------------ cloth
def check_cloth(root):
    sim = Sim(root)
    stub(sim)
    C = sim.load("ClothSim")
    c = C()
    c.setup(11, 15, 0.66, 1.62, 1.2, None)
    c.drag = 0.988
    c.weight = 9.8
    c.iterations = 6
    wind = Vector3(3.4, 0.25, 2.1)
    # a capsule through the middle of the sheet: no point may stay inside it
    cap = Array([Array([Vector3(0, 0.3, -0.05), Vector3(0, 1.3, -0.05), 0.2])])
    for f in range(240):
        pins = PackedVector3Array([Vector3(-0.33 + 0.066 * i, 1.4, -0.0) for i in range(11)])
        c.step(1 / 60.0, pins, cap, wind)
    inside = 0
    for k in range(11, len(c.p)):          # the top row is pinned and may sit inside
        pnt = c.p[k]
        ab = Vector3(0, 1.0, 0)
        h = min(max((pnt - Vector3(0, 0.3, -0.05)).dot(ab) / 1.0, 0.0), 1.0)
        if (pnt - (Vector3(0, 0.3, -0.05) + ab * h)).length() < 0.2 - 0.01 and pnt.y > 0.04:
            inside += 1
    check(inside == 0, "cloth: %d points inside the collision capsule" % inside)
    check(all(math.isfinite(c.p[k].x + c.p[k].y + c.p[k].z) for k in range(len(c.p))), "cloth: NaN")
    print("cloth: 240 steps, %d of %d points inside the capsule, all finite" % (inside, len(c.p)))


def main():
    want = set(sys.argv[1:]) or {"pose", "mesh", "body", "carry", "legacy", "fighters", "cloth"}
    root = overlay()
    try:
        for name, fn, needs_root in (("pose", check_pose, False), ("mesh", check_mesh, True), ("body", check_body, True), ("carry", check_carry_states, True), ("legacy", check_legacy, True), ("fighters", check_fighters, True), ("cloth", check_cloth, True)):
            if name in want:
                try:
                    fn(root) if needs_root else fn()
                except Exception:
                    traceback.print_exc()
                    FAILS.append(name + ": exception")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("RUNTIME_CHECK", "FAIL %d: %s" % (len(FAILS), FAILS) if FAILS else "OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
