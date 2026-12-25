"""rigpy: numpy port of next/game/scripts/rig.gd and of PoseMath (docs/factory/POSE.md).  Plain numpy, no Blender, no Godot.
tools/check/gdsim.py compares these numbers with the GDScript side; pose_sheet.py and hero_card.py use them to pose the real mesh.

USAGE
    import sys; sys.path.insert(0, "tools/preview"); import rigpy as rp, binview as bv   (binview only needs bpy for rendering)
    hero = json.load(open("next/game/data/heroes/zhao_yun.json"))
    mesh = bv.load_cbm2("next/game/assets/heroes/zhao_yun")
    rig  = rp.Rig(mesh["bones"], mesh["body"]["ankle"], mesh["body"]["scale"])
    P    = rp.pose_move(rig, hero, "H3", 0.30)                     # joints() + solve(); P["g"] (22,4,4) bone transforms in root space
    pos  = rp.skin_positions(mesh, P["g"])                         # (N,3) skinned vertices, Godot axes, root space (before the spin)
    W    = P["weapon"]                                             # 4x4 weapon transform (mesh origin = palm grip, shaft +Z), root space
    pos  = rp.spin_points(pos, P["spin"])                          # the whole body turns by P["spin"] degrees around +Y (hero.gd _body.rotation.y)
    python3 tools/preview/rigpy.py                                 # self test (symmetry, grounding, euler round trip), prints a few numbers

API (all angles in degrees at the interface, as in the hero json)
    Rig(bones=None, ankle=0.102, scale=1.0)   bones = the "bones" list of a cbm2 header (None: next/game/assets/char/bones.json, the old hero)
        .solve(p: dict)  -> fills .g (n,4,4); p holds joint vectors exactly as rig.gd solve(): pelvis pelvis_rot spine head ua_* la_* hand_* ul_* ll_*
                           toe_* and optional grip_* aim pole_* foot_* foot_rot_* foot_follow
        .low(side) .ground()   lowest point of a foot / move the body so the lower foot stands on y = 0
        .bone(name) -> 4x4     .skin_mats() -> (n,4,4) = g * rest.affine_inverse()
    joints(keys, t, base) -> {"j": {joint: ndarray(3) | float}, "spin": deg, "lift": m, "ik": {name: weight}}
    solve(rig, j, opts=None) -> None   opts: gait 0..1, phase rad, lift m, grounded bool, ik {name: weight}, scale
    pose_move(rig, hero, move_id, t, opts=None) -> {"g","j","spin","lift","ik","weapon","weapon_l","tip"...}
    pose_joints(rig, joints_dict, opts) -> same, for a plain joint dict (A-pose, guard pose)
    skin_positions(data, g, normals=False) -> positions (or positions, normals)    linear blend skinning
    weapon_transform(rig, j, side="r", ik=False) -> 4x4
Interpolation (POSE.md): i = last key with key.t <= t (clamped to size-2); f = clamp((t - t_i)/(t_i+1 - t_i), 0, 1); spin linear in f,
everything else smoothstep(f); a joint missing in a key takes the guard_pose value; IK weight: 1 when both keys have the joint,
smoothstep(f) when only the next key has it, 1 - smoothstep(f) when only this key has it.
"""
import json
import math
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ZERO = np.zeros(3)
RIGHT = np.array([1.0, 0.0, 0.0])
UP = np.array([0.0, 1.0, 0.0])
NAMES = ["pelvis", "spine1", "spine2", "chest", "neck", "head", "clav_l", "ua_l", "la_l", "hand_l", "clav_r", "ua_r", "la_r", "hand_r",
         "ul_l", "ll_l", "foot_l", "toe_l", "ul_r", "ll_r", "foot_r", "toe_r"]


# ---------------------------------------------------------------------------------------------- Godot math
def vec(v):
    return np.asarray(v, dtype=np.float64).reshape(3)


def normalized(v):
    n = np.linalg.norm(v)
    return v / n if n > 0.0 else v * 0.0


def basis_euler_rad(e):
    """Godot Basis.from_euler(e) with the default order YXZ: R = Ry * Rx * Rz."""
    x, y, z = float(e[0]), float(e[1]), float(e[2])
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return ry @ rx @ rz


def eul(deg):
    """Rig.eul: degrees -> Basis (3x3)."""
    return basis_euler_rad(np.asarray(deg, dtype=np.float64) * math.pi / 180.0)


def get_euler(b):
    """Godot Basis.get_euler() (order YXZ), radians."""
    m12 = b[1, 2]
    eps = 0.00001
    if m12 < 1.0 - eps:
        if m12 > -(1.0 - eps):
            if b[1, 0] == 0 and b[0, 1] == 0 and b[0, 2] == 0 and b[2, 0] == 0 and b[0, 0] == 1:
                return np.array([math.atan2(-m12, b[1, 1]), 0.0, 0.0])
            return np.array([math.asin(-m12), math.atan2(b[0, 2], b[2, 2]), math.atan2(b[1, 0], b[1, 1])])
        return np.array([math.pi * 0.5, math.atan2(b[0, 1], b[0, 0]), 0.0])
    return np.array([-math.pi * 0.5, -math.atan2(b[0, 1], b[0, 0]), 0.0])


def T(basis=None, origin=None):
    m = np.eye(4)
    if basis is not None:
        m[:3, :3] = basis
    if origin is not None:
        m[:3, 3] = origin
    return m


def xform_point(m, p):
    return m[:3, :3] @ vec(p) + m[:3, 3]


def affine_inverse(m):
    r = m[:3, :3].T            # bases are orthonormal in rigs, but keep it general
    r = np.linalg.inv(m[:3, :3])
    out = np.eye(4)
    out[:3, :3] = r
    out[:3, 3] = -r @ m[:3, 3]
    return out


def basis_cols(x, y, z):
    return np.stack([vec(x), vec(y), vec(z)], axis=1)


def limb(d, ref):
    """Basis with -Y along d and Z as near as possible to ref (rig.gd limb)."""
    yy = -normalized(vec(d))
    z = ref - yy * float(ref @ yy)
    z = normalized(z) if np.linalg.norm(z) > 0.0001 else normalized(np.cross(yy, RIGHT))
    return basis_cols(np.cross(yy, z), yy, z)


def smoothstep01(f):
    return f * f * (3.0 - 2.0 * f)


def lerp(a, b, f):
    return a + (b - a) * f


# ---------------------------------------------------------------------------------------------- Rig (rig.gd)
def default_bones():
    return json.load(open(os.path.join(REPO, "next", "game", "assets", "char", "bones.json")))


class Rig:
    def __init__(self, bones=None, ankle=0.102, scale=1.0):
        bones = default_bones() if bones is None else bones
        self.ankle = float(ankle)
        self.scale = float(scale)
        n = len(bones)
        self.n = n
        self.par = [int(b["parent"]) for b in bones]
        self.id = {b["name"]: i for i, b in enumerate(bones)}
        self.rest = np.zeros((n, 4, 4))
        for i, b in enumerate(bones):
            m = b["basis"]
            self.rest[i] = T(basis_cols(m[0:3], m[3:6], m[6:9]), b["pos"])
        self.rest_inv = np.array([affine_inverse(r) for r in self.rest])
        self.offs = np.zeros((n, 3))
        for i in range(n):
            p = self.par[i]
            self.offs[i] = self.rest[i][:3, 3] if p < 0 else np.linalg.inv(self.rest[p][:3, :3]) @ (self.rest[i][:3, 3] - self.rest[p][:3, 3])
        self.g = np.array([np.eye(4)] * n)

    # --- helpers
    def bone(self, name):
        return self.g[self.id[name]]

    def skin_mats(self):
        return np.einsum("nij,njk->nik", self.g, self.rest_inv)

    def _child(self, name, b):
        i = self.id[name]
        self.g[i] = self.g[self.par[i]] @ T(b, self.offs[i])

    def _two_bone(self, up, low, end, target, pole, sgn):
        iu, il, ie = self.id[up], self.id[low], self.id[end]
        a = xform_point(self.g[self.par[iu]], self.offs[iu])
        l1 = np.linalg.norm(self.offs[il])
        l2 = np.linalg.norm(self.offs[ie])
        d = vec(target) - a
        l = min(max(np.linalg.norm(d), abs(l1 - l2) + 0.02), (l1 + l2) * 0.998)
        d = normalized(d)
        ca = min(max((l1 * l1 + l * l - l2 * l2) / (2.0 * l1 * l), -1.0), 1.0)
        pole = vec(pole)
        pp = pole - d * float(pole @ d)
        pp = normalized(pp) if np.linalg.norm(pp) > 0.0001 else UP.copy()
        k = a + (d * ca + pp * math.sqrt(1.0 - ca * ca)) * l1
        e = a + d * l
        self.g[iu] = T(limb(k - a, pp * sgn), a)
        self.g[il] = T(limb(e - k, pp * sgn), k)
        self.g[ie][:3, 3] = e

    def solve(self, p):
        g = self.g
        v = lambda k: vec(p[k]) if k in p else ZERO
        g[0] = T(eul(v("pelvis_rot")), self.offs[0] + v("pelvis"))
        sp = v("spine")
        self._child("spine1", eul(sp * 0.28))
        self._child("spine2", eul(sp * 0.36))
        self._child("chest", eul(sp * 0.36))
        hd = v("head")
        self._child("neck", eul(hd * 0.4))
        self._child("head", eul(hd * 0.6))
        for s in ("l", "r"):
            sg = 1.0 if s == "l" else -1.0
            if ("grip_" + s) in p:
                aim = normalized(vec(p["aim"])) if "aim" in p else np.array([0.0, 0.0, 1.0])
                tgt = vec(p["grip_" + s])
                self._child("clav_" + s, eul([0.0, -sg * min(max(tgt[2] * 26.0, -8), 18), sg * min(max(tgt[1] * 40.0, -4), 14)]))
                fwd = np.array([0.0, -0.6, 0.6])
                for _ in range(3):
                    yy = -normalized(fwd - aim * float(fwd @ aim))
                    hb = basis_cols(np.cross(yy, aim), yy, aim)
                    wrist = tgt - hb @ np.array([-sg * 0.022, -0.088, 0.0])
                    pole = vec(p["pole_" + s]) if ("pole_" + s) in p else np.array([sg * 0.7, -0.8, -0.5])
                    self._two_bone("ua_" + s, "la_" + s, "hand_" + s, wrist, pole, -1.0)
                    fwd = -g[self.id["la_" + s]][:3, 1]
                    g[self.id["hand_" + s]] = T(hb, g[self.id["hand_" + s]][:3, 3])
            else:
                ua = v("ua_" + s)
                rise = min(max((-ua[0] - 70.0) / 110.0, 0.0), 1.0)      # the shoulder rises when the arm goes above horizontal
                self._child("clav_" + s, eul([0.0, -sg * rise * 6.0, sg * rise * 24.0]))
                self._child("ua_" + s, eul(ua))
                self._child("la_" + s, eul(v("la_" + s)))
                self._child("hand_" + s, eul(v("hand_" + s)))
            if ("foot_" + s) in p:
                self._two_bone("ul_" + s, "ll_" + s, "foot_" + s, p["foot_" + s], g[0][:3, :3] @ np.array([sg * 0.16, 0.0, 1.0]), 1.0)
                fr = v("foot_rot_" + s)
                g[self.id["foot_" + s]][:3, :3] = eul(fr + np.array([0.0, sg * 9.0, 0.0]))
            else:
                self._child("ul_" + s, eul(v("ul_" + s)))
                self._child("ll_" + s, eul(v("ll_" + s)))
                self._child("foot_" + s, np.eye(3))
                i = self.id["foot_" + s]
                e = get_euler(g[i][:3, :3])
                g[i][:3, :3] = basis_euler_rad([e[0] * float(p.get("foot_follow", 0.25)), e[1], e[2] * 0.2])
            self._child("toe_" + s, eul(v("toe_" + s)))

    def low(self, s):
        f = self.g[self.id["foot_" + s]]
        return min(f[1, 3] - self.ankle, xform_point(f, [0.0, -self.ankle, 0.15])[1])

    def ground(self):
        lo = min(self.low("l"), self.low("r"))
        self.g[:, 1, 3] -= lo
        return lo


# ---------------------------------------------------------------------------------------------- PoseMath
FK_JOINTS = ("spine", "head", "ua_r", "la_r", "ua_l", "la_l", "ul_r", "ll_r", "ul_l", "ll_l", "sword", "sword_l", "hand_r", "hand_l",
             "pelvis_rot", "toe_l", "toe_r", "pull")
IK_JOINTS = ("grip_r", "grip_l", "aim", "reach", "pole_r", "pole_l", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r")
SCALAR_JOINTS = ("reach", "pull")


def _val(x):
    if isinstance(x, (int, float)):
        return float(x)
    return np.asarray(x, dtype=np.float64).reshape(3)


def joints(keys, t, base=None):
    """PoseMath.joints: see the module docstring.  keys: the move 'keys' list, base: guard_pose."""
    base = base or {}
    n = len(keys)
    if n == 0:
        return {"j": {k: _val(v) for k, v in base.items()}, "spin": 0.0, "lift": 0.0, "ik": {}}
    i = 0
    for k in range(n):
        if keys[k]["t"] <= t:
            i = k
    i = min(i, max(n - 2, 0))
    a = keys[i]
    b = keys[min(i + 1, n - 1)]
    if b is a:
        f = 0.0
    else:
        f = min(max((t - a["t"]) / max(b["t"] - a["t"], 1e-9), 0.0), 1.0)
    fs = smoothstep01(f)
    pa, pb = a.get("pose", {}), b.get("pose", {})
    out = {}
    ik = {}
    for name in FK_JOINTS + IK_JOINTS:
        ha = name in pa or name in base
        hb = name in pb or name in base
        if not (ha or hb):
            continue
        zero = 0.0 if name in SCALAR_JOINTS else ZERO
        va = _val(pa[name]) if name in pa else (_val(base[name]) if name in base else zero)
        vb = _val(pb[name]) if name in pb else (_val(base[name]) if name in base else zero)
        if name in IK_JOINTS:
            if ha and hb:
                w, val = 1.0, lerp(va, vb, fs)
            elif hb:
                w, val = fs, vb
            else:
                w, val = 1.0 - fs, va
            out[name] = val
            ik[name] = w
        else:
            out[name] = lerp(va, vb, fs)
    return {"j": out, "spin": lerp(float(a.get("spin", 0.0)), float(b.get("spin", 0.0)), f), "lift": lerp(float(a.get("lift", 0.0)), float(b.get("lift", 0.0)), fs), "ik": ik}


def _wrist(sword):
    return min(max(float(sword[0]) * 0.45, -20.0), 40.0)


def steps(k, stride, lift, width, direction=(0.0, 0.0, 1.0), duty=0.6):
    """CrowdAnim.steps: foot targets of a run cycle, k = cycle phase 0..1."""
    d = vec(direction)
    out = {}
    for s in ("l", "r"):
        q = (k + (0.0 if s == "l" else 0.5)) % 1.0
        sg = 1.0 if s == "l" else -1.0
        if q < duty:
            z = lerp(0.5, -0.5, q / duty)
            pitch = lerp(-14.0, 0.0, min(max(q / 0.12, 0.0), 1.0)) + 34.0 * _sstep(0.72, 1.0, q / duty)
            y = 0.07 * _sstep(0.75, 1.0, q / duty)
        else:
            u = (q - duty) / (1.0 - duty)
            z = lerp(-0.5, 0.5, u * u * (3.0 - 2.0 * u))
            y = math.sin(u * math.pi) * lift + 0.07 * (1.0 - u)
            pitch = lerp(48.0, -14.0, _sstep(0.0, 0.85, u))
        out["foot_" + s] = np.array([sg * width, 0.102 + y, 0.0]) + d * z * stride
        out["foot_rot_" + s] = np.array([pitch * abs(d[2]), 0.0, 0.0])
    return out


def _sstep(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _fk_params(j):
    """Joint dict (hero json joints) -> rig.solve parameters, hero.gd _pose()."""
    g = lambda k, d=ZERO: vec(j[k]) if k in j else d
    sp = g("spine")
    sw = g("sword")
    wr = _wrist(sw)
    d = {"pelvis_rot": np.array([sp[0] * 0.16, sp[1] * 0.30, 0.0]) + g("pelvis_rot"),
         "spine": np.array([sp[0] * 0.84, sp[1] * 0.70, sp[2]]), "head": g("head"),
         "ua_r": g("ua_r"), "la_r": g("la_r"), "hand_r": np.array([wr, 0.0, 0.0]) + g("hand_r"),
         "ua_l": g("ua_l"), "la_l": g("la_l"),
         "ul_r": g("ul_r"), "ll_r": g("ll_r"), "ul_l": g("ul_l"), "ll_l": g("ll_l"),
         "toe_l": g("toe_l"), "toe_r": g("toe_r")}
    if "sword_l" in j:
        d["hand_l"] = np.array([_wrist(j["sword_l"]), 0.0, 0.0]) + g("hand_l")
    else:
        d["hand_l"] = np.array([8.0, 0.0, 0.0]) + g("hand_l")
    return d, wr


def weapon_transform(rig, j, side="r", ik=False):
    """Weapon mesh transform in root space (mesh origin = palm grip, shaft +Z).  FK: hand * (eul(sword.x - wrist, 0, sword.z), (+-0.022, -0.088, 0.004));
    IK (grip set): the weapon basis follows the hand basis."""
    sg = -1.0 if side == "r" else 1.0
    hand = rig.bone("hand_" + side)
    sw = vec(j["sword" if side == "r" else "sword_l"]) if ("sword" if side == "r" else "sword_l") in j else ZERO
    if ik:
        return hand @ T(None, [-sg * 0.022, -0.088, 0.004])
    return hand @ T(eul([sw[0] - _wrist(sw), 0.0, sw[2]]), [-sg * 0.022, -0.088, 0.004])


def solve(rig, j, opts=None):
    """PoseMath.solve: FK, ground the lower foot (lift as pelvis height), then the IK pass.  Fills rig.g."""
    opts = opts or {}
    j = {k: _val(v) for k, v in j.items()}
    scale = float(opts.get("scale", rig.scale))
    ikw = opts.get("ik", None)
    lift = float(opts.get("lift", 0.0))
    air = not bool(opts.get("grounded", True))
    d, wrist = _fk_params(j)
    rig.solve(d)
    hold = 0.0 if air else 1.0 - min(max(lift / 0.35, 0.0), 1.0)
    low = min(rig.low("l"), rig.low("r"))
    d["pelvis"] = np.array([0.0, -low * hold + max(lift, 0.0), 0.0])
    # --- run cycle overlay (hero.gd _pose)
    gait = float(opts.get("gait", 0.0))
    if gait > 0.01:
        w = float(opts.get("phase", 0.0))
        st = steps(w / (2 * math.pi), 1.45, 0.34, 0.07, (0, 0, 1), 0.36)
        bob = -0.07 + math.cos(w * 2.0 + 0.7) * 0.045
        d["pelvis"] = lerp(d["pelvis"], np.array([math.sin(w) * 0.012, bob, 0.02]), gait)
        d["pelvis_rot"] = lerp(d["pelvis_rot"], np.array([13.0, math.cos(w) * 15.0, math.sin(w) * 4.0]), gait)
        d["spine"] = lerp(d["spine"], np.array([14.0, -math.cos(w) * 22.0, 0.0]), gait)
        d["head"] = lerp(d["head"], np.array([-20.0, math.cos(w) * 7.0, 0.0]), gait)
        for s in ("l", "r"):
            f = rig.g[rig.id["foot_" + s]]
            d["foot_" + s] = lerp(f[:3, 3] - np.array([0.0, low * hold, 0.0]), st["foot_" + s], gait)
            d["foot_rot_" + s] = np.array([math.degrees(get_euler(f[:3, :3])[0]) * (1.0 - gait) + st["foot_rot_" + s][0] * gait, 0.0, 0.0])
    # --- IK targets: lerp(FK result, target, weight) per limb
    has_ik = any(k in j for k in IK_JOINTS)
    if has_ik:
        rig.solve(d)                                   # FK with the grounded pelvis: the reference the IK weights blend from
        W = lambda name: 1.0 if ikw is None else float(ikw.get(name, 1.0))
        fk_palm = {s: xform_point(rig.bone("hand_" + s), [-(1.0 if s == "l" else -1.0) * 0.022, -0.088, 0.0]) for s in ("l", "r")}
        fk_aim = normalized(weapon_transform(rig, j, "r")[:3, 2])
        aim = None
        if "aim" in j:
            aim = normalized(lerp(fk_aim, normalized(j["aim"]), W("aim")))
        elif "grip_r" in j or "grip_l" in j:
            aim = np.array([0.0, 0.0, 1.0])
        g_r = j["grip_r"] * scale if "grip_r" in j else None
        g_l = j["grip_l"] * scale if "grip_l" in j else None
        if g_r is not None:
            d["grip_r"] = lerp(fk_palm["r"], g_r, W("grip_r"))
        if g_l is not None:
            d["grip_l"] = lerp(fk_palm["l"], g_l, W("grip_l"))
        elif "reach" in j and g_r is not None:
            tgt = g_r + (aim if aim is not None else fk_aim) * float(j["reach"]) * scale
            d["grip_l"] = lerp(fk_palm["l"], tgt, min(W("reach"), W("grip_r")))
        if aim is not None and ("grip_r" in d or "grip_l" in d):
            d["aim"] = aim
        for s in ("l", "r"):
            if ("pole_" + s) in j:
                d["pole_" + s] = j["pole_" + s]
            if ("foot_" + s) in j:
                f = rig.g[rig.id["foot_" + s]]
                d["foot_" + s] = lerp(f[:3, 3], j["foot_" + s] * scale, W("foot_" + s))
                fk_rot = np.array([math.degrees(get_euler(f[:3, :3])[0]), 0.0, 0.0])
                tgt_rot = j.get("foot_rot_" + s, ZERO)
                d["foot_rot_" + s] = lerp(fk_rot, tgt_rot, W("foot_rot_" + s) if ("foot_rot_" + s) in j else W("foot_" + s))
    rig.solve(d)
    return None


# ---------------------------------------------------------------------------------------------- whole poses
def pose_joints(rig, jdict, opts=None, spin=0.0, lift=0.0, ik=None):
    opts = dict(opts or {})
    opts.setdefault("lift", lift)
    if ik is not None:
        opts["ik"] = ik
    solve(rig, jdict, opts)
    j = {k: _val(v) for k, v in jdict.items()}
    has_ikr = "grip_r" in j or ("aim" in j and "grip_r" in j)
    out = {"g": rig.g.copy(), "j": j, "spin": float(spin), "lift": float(opts["lift"]), "ik": opts.get("ik", {})}
    out["weapon"] = weapon_transform(rig, j, "r", ik=has_ikr)
    out["weapon_l"] = weapon_transform(rig, j, "l", ik=("grip_l" in j or "reach" in j)) if "sword_l" in j else None
    return out


def pose_move(rig, hero, move_id, t, opts=None):
    """Pose of `hero` (hero json dict) at time t of move `move_id`."""
    mv = hero["moves"][move_id]
    r = joints(mv["keys"], t, hero.get("guard_pose", {}))
    return pose_joints(rig, r["j"], opts, r["spin"], r["lift"], r["ik"])


def spin_points(points, spin_deg):
    """The body turns around +Y by spin degrees (hero.gd: _body.rotation.y)."""
    a = math.radians(spin_deg)
    c, s = math.cos(a), math.sin(a)
    r = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.asarray(points) @ r.T


def spin_matrix(spin_deg):
    a = math.radians(spin_deg)
    c, s = math.cos(a), math.sin(a)
    return T(np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]))


def skin_positions(data, g, normals=False):
    """Linear blend skinning.  data: binview.load_cbm2 dict (skinned), g: (n,4,4) bone transforms in root space (Rig.g).
    bind = rest.affine_inverse(): vertex' = sum_k w_k * (g[b_k] * rest_inv[b_k]) * vertex."""
    rig_rest = data.get("_rest_inv")
    if rig_rest is None:
        rig_rest = np.array([affine_inverse(T(basis_cols(b["basis"][0:3], b["basis"][3:6], b["basis"][6:9]), b["pos"])) for b in data["bones"]])
        data["_rest_inv"] = rig_rest
    M = np.einsum("nij,njk->nik", np.asarray(g), rig_rest)             # (n,4,4)
    P = np.asarray(data["pos"], dtype=np.float64)
    bi, w = data["bone_idx"], np.asarray(data["weights"], dtype=np.float64)
    out = np.zeros_like(P)
    nout = np.zeros_like(P) if normals else None
    N = np.asarray(data["normal"], dtype=np.float64) if normals else None
    for k in range(bi.shape[1]):
        m = M[bi[:, k]]                                                # (N,4,4)
        out += w[:, k:k + 1] * (np.einsum("vij,vj->vi", m[:, :3, :3], P) + m[:, :3, 3])
        if normals:
            nout += w[:, k:k + 1] * np.einsum("vij,vj->vi", m[:, :3, :3], N)
    if normals:
        ln = np.linalg.norm(nout, axis=1, keepdims=True)
        return out, nout / np.maximum(ln, 1e-9)
    return out


def tip_world(P, tip_local):
    """World/root position of a weapon-local point (the weapon tip) for a pose dict, spin included."""
    q = xform_point(P["weapon"], tip_local)
    return spin_points(q[None], P["spin"])[0]


# ---------------------------------------------------------------------------------------------- self test
def _selftest():
    rig = Rig()
    guard = {"spine": [8, -12, 0], "head": [-4, 10, 0], "ua_r": [-28, 0, -14], "la_r": [-62, 0, 0], "sword": [62, 0, 0], "ua_l": [-22, 0, 16],
             "la_l": [-68, 0, 0], "ul_r": [12, 0, -5], "ll_r": [18, 0, 0], "ul_l": [-24, 0, 5], "ll_l": [26, 0, 0]}
    P = pose_joints(rig, guard)
    lo = min(rig.low("l"), rig.low("r"))
    print("guard: lowest foot point y = %.5f (0 = grounded)" % lo)
    print("guard: hand_r", np.round(rig.bone("hand_r")[:3, 3], 4), "weapon z axis", np.round(P["weapon"][:3, 2], 4))
    for e in ([10, 20, 30], [-80, 45, 12], [0, 0, 0], [90, 10, 0]):
        b = eul(e)
        e2 = np.degrees(get_euler(b))
        print("euler", e, "->", np.round(e2, 3), "round trip err", float(np.abs(eul(e2) - b).max()))
    m = {"keys": [{"t": 0, "spin": 0, "lift": 0, "pose": {"spine": [0, -40, 0]}}, {"t": 1, "spin": 360, "lift": 0.2, "pose": {"spine": [10, 40, 0], "grip_r": [-0.2, 1.0, 0.1]}}]}
    r = joints(m["keys"], 0.5, guard)
    print("joints(t=.5): spine", r["j"]["spine"], "spin", r["spin"], "lift", r["lift"], "ik", r["ik"])
    # left / right mirror symmetry of a symmetric pose
    sym = {"spine": [10, 0, 0], "ua_r": [-40, 0, -10], "ua_l": [-40, 0, 10], "la_r": [-30, 0, 0], "la_l": [-30, 0, 0], "ul_r": [-20, 0, 0], "ul_l": [-20, 0, 0],
           "ll_r": [30, 0, 0], "ll_l": [30, 0, 0]}
    pose_joints(rig, sym)
    for a, b in (("hand_l", "hand_r"), ("foot_l", "foot_r"), ("la_l", "la_r")):
        pl, pr = rig.bone(a)[:3, 3], rig.bone(b)[:3, 3]
        print("mirror %s/%s err %.2e" % (a, b, float(np.abs(pl * [-1, 1, 1] - pr).max())))
    ikp = {"grip_r": [-0.2, 1.1, 0.3], "aim": [0, 0.1, 1], "reach": 0.5, "foot_l": [0.12, 0.102, 0.25], "foot_r": [-0.12, 0.102, -0.2]}
    pose_joints(rig, ikp)
    print("ik: hand_r", np.round(rig.bone("hand_r")[:3, 3], 3), "foot_l", np.round(rig.bone("foot_l")[:3, 3], 3))


if __name__ == "__main__":
    _selftest()
