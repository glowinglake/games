"""Hero factory core: loads a Rocketbox body, measures it, and gives slot modules everything they need to dress it.
Runs inside Blender.  Blender axes: +X = wearer's left, -Y = front, +Z = up (see geo.py).

Slot modules (factory/slots/*.py) receive a `Ctx` named `c`:

  c.b                      geo.Builder with the bone count (b.grid / tube / lathe / sweep ...)
  c.use(name, preset, ...) registers a material for this hero; returns the surface name to pass to the builder
  c.P[bone]                rest joint positions (Blender axes, Vector); c.BONES, c.IDX
  c.Z(z)                   maps a height of the reference male (Male_Adult_09, metres) to this body's height
  c.near_weights(p, sel)   skin weights copied from the closest body vertices;  c.one("head") = 100 % one bone;  c.sets(*bone names)
  c.T_torso / c.T_head / c.T_all   BVH trees of the posed body;  c.ray_cast helpers: c.Rt(z, t), c.cy(z)
  c.torso_point(z, t, off) point on the body surface at height z and angle t (0 = front, +t toward the wearer's left), pushed out by off
  c.head_c, c.head_top, c.eye_z, c.R_head(z, t)   head landmarks
  c.palette / c.app / c.hero   the hero's data
  c.cloth(...)             adds a cloth sim entry to the header;  c.socket(name, pos)

All colors use hex strings.  Options of a slot come as a dict `o` (appearance.<slot>), already normalised by `norm_slot`.
"""
import json
import math
import os
import sys
import numpy as np
import bpy
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

from . import materials as M
from .geo import Builder, ss, smooth2, ray

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
AV = os.path.join(ROOT, "assets-src", "rocketbox", "av")
B = "Bip01 "
REF_HEIGHT = 1.82                      # Male_Adult_09 head top; hero `height` 1.0 means this tall

BONES = [("pelvis", None, "Pelvis"), ("spine1", "pelvis", "Spine"), ("spine2", "spine1", "Spine1"), ("chest", "spine2", "Spine2"), ("neck", "chest", "Neck"), ("head", "neck", "Head")]
for _s, _S in (("l", "L "), ("r", "R ")):
    BONES += [("clav_" + _s, "chest", _S + "Clavicle"), ("ua_" + _s, "clav_" + _s, _S + "UpperArm"), ("la_" + _s, "ua_" + _s, _S + "Forearm"), ("hand_" + _s, "la_" + _s, _S + "Hand")]
for _s, _S in (("l", "L "), ("r", "R ")):
    BONES += [("ul_" + _s, "pelvis", _S + "Thigh"), ("ll_" + _s, "ul_" + _s, _S + "Calf"), ("foot_" + _s, "ll_" + _s, _S + "Foot"), ("toe_" + _s, "foot_" + _s, _S + "Toe0")]
IDX = {b[0]: i for i, b in enumerate(BONES)}
CHILD = {"ua": "la", "la": "hand", "ul": "ll", "ll": "foot"}

# Reference landmark heights (Male_Adult_09): floor, ankle, knee, pelvis, spine, spine1, spine2, neck, head joint, head top
REF_PTS = [0.0, 0.102, 0.497, 0.895, 1.015, 1.168, 1.321, 1.521, 1.587, 1.821]

# finger curls: (three finger joint angles, thumb angle)
HAND_STYLES = {
    "grip": ((68, 82, 48), -38),
    "relaxed": ((28, 38, 26), -12),
    "fist": ((88, 100, 72), -52),
    "open": ((6, 8, 5), 4),
    "pinch": ((52, 60, 40), -20),
    "claw": ((50, 28, 20), 10),
}


def g(v):
    """Blender -> Godot axes"""
    return np.array([v[0], v[2], -v[1]], float)


def limb_basis(d):
    y = -d / np.linalg.norm(d); z = np.array([0, 0, 1.]); z = z - y * (z @ y); z /= np.linalg.norm(z)
    return np.stack([np.cross(y, z), y, z], 1)


def hexc(s, k=1.0):
    return M.hexc(s, k)


def norm_slot(v):
    """Normalises one slot value of the appearance block: str -> {"style": str}; False/None -> None; type -> style."""
    if v is None or v is False: return None
    if isinstance(v, str): return {"style": v}
    if isinstance(v, dict):
        v = dict(v)
        if "style" not in v and "type" in v: v["style"] = v.pop("type")
        else: v.pop("type", None)
        return v
    return None


class Ctx:
    def __init__(self, hero_id, hero, out, seed=3, crowd=False, soldier=False):
        self.id = hero_id; self.hero = hero; self.app = hero.get("appearance", {}) or {}; self.palette = hero.get("palette", {}) or {}
        self.out = out; self.crowd = crowd; self.soldier = soldier
        self.rng = np.random.default_rng(seed)
        self.mats = {}; self.slot_of = {}; self.cur_slot = "body"
        self.cloth_list = []; self.sockets = {}; self.notes = []
        self.b = Builder(len(BONES))
        self.hands = {"r": "grip", "l": "relaxed"}
        self.scale = 1.0
        self.shared = {}

    # ---------------------------------------------------------------- materials
    def use(self, name, preset=None, tint=None, **kw):
        """Registers (or returns) a material surface named `name`.  `preset` is a materials.PRESETS key (default: name)."""
        if name not in self.mats:
            d = M.make(preset or name, tint=tint, **kw)
            self.mats[name] = d; self.slot_of[name] = self.cur_slot
        return name

    def color(self, key, default):
        """Palette color by name, or a hex string."""
        if key is None: return default
        return self.palette.get(key, key) if isinstance(key, str) and not key.startswith("#") else key

    # ---------------------------------------------------------------- body
    def load_body(self):
        app = self.app; name = app.get("body") or ("Female_Adult_05" if self.hero.get("gender") == "f" else "Male_Adult_09")
        self.avatar = name
        d = os.path.join(AV, name); fb = os.path.join(d, name + "_facial.fbx"); fp = fb if os.path.exists(fb) else os.path.join(d, name + ".fbx")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=fp)
        self.arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); self.body = next(o for o in bpy.data.objects if o.type == "MESH")
        bpy.context.view_layer.update()
        a = self.arm
        self.J = {b.name: a.matrix_world @ b.head_local for b in a.data.bones}
        self.P = {b[0]: self.J[B + b[2]] for b in BONES}
        self.REST = {}
        for n, _, _ in BONES:
            k, _, s = n.partition("_"); R = np.eye(3)
            if k in CHILD: R = limb_basis(g(self.P[CHILD[k] + "_" + s]) - g(self.P[n]))
            elif k == "hand": R = limb_basis(g(self.J[B + s.upper() + " Finger2"]) - g(self.P[n]))
            self.REST[n] = (R, g(self.P[n]))
        self.female = name.startswith("Female")

    def set_shape_keys(self, values):
        sk = self.body.data.shape_keys
        if not sk: return
        for k, v in values.items():
            if k in sk.key_blocks: sk.key_blocks[k].value = v

    def curl(self, side, style):
        angles, thumb = HAND_STYLES[style]
        pb = self.arm.pose.bones; Winv = self.arm.matrix_world.inverted(); R = self.REST["hand_" + side][0]
        ax = V((R[0, 2], -R[2, 2], R[1, 2])).normalized(); sg = -1 if side == "l" else 1
        def rot(name, axis, deg):
            bn = pb[name]; m = self.arm.matrix_world @ bn.matrix; h = m.to_translation()
            bn.matrix = Winv @ (Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ m); bpy.context.view_layer.update()
        for f in range(1, 5):
            for j, a in enumerate(angles): rot(f"{B}{side.upper()} Finger{f}{'' if j == 0 else j}", ax, a * sg)
        d = V((R[0, 1], -R[2, 1], R[1, 1]))
        rot(f"{B}{side.upper()} Finger0", d, thumb * sg); rot(f"{B}{side.upper()} Finger01", ax, 30 * sg); rot(f"{B}{side.upper()} Finger02", ax, 40 * sg)

    def read_body(self):
        """Evaluates the posed body and builds all arrays and BVH trees."""
        body = self.body
        def group_to_bone(name):
            n = name.replace(B, "")
            for s, S in (("l", "L "), ("r", "R ")):
                if n.startswith(S):
                    t = n[2:]
                    for a, b in (("Clavicle", "clav_"), ("UpperArm", "ua_"), ("Forearm", "la_"), ("Hand", "hand_"), ("Finger", "hand_"), ("Thigh", "ul_"), ("Calf", "ll_"), ("Foot", "foot_"), ("Toe", "toe_")):
                        if t.startswith(a): return IDX[b + s]
            return IDX.get({"Pelvis": "pelvis", "Spine": "spine1", "Spine1": "spine2", "Spine2": "chest", "Neck": "neck"}.get(n, "head"))
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); MW = ev.matrix_world
        self.bv = np.array([MW @ v.co for v in me.vertices])
        names = [x.name for x in body.vertex_groups]; g2b = [group_to_bone(n) for n in names]
        W = np.zeros((len(self.bv), len(BONES)))
        for v in body.data.vertices:
            for q in v.groups: W[v.index, g2b[q.group]] += q.weight
        W /= np.maximum(W.sum(1, keepdims=True), 1e-6); self.W = W; self.dom = W.argmax(1)
        uvl = me.uv_layers[0].data
        self.faces = [(list(p.vertices), [tuple(uvl[l].uv) for l in p.loop_indices], p.material_index) for p in me.polygons]
        self.matn = [m.name for m in body.data.materials]
        ev.to_mesh_clear()

    def sets(self, *ns): return {IDX[n] for n in ns}
    def one(self, n):
        w = np.zeros(len(BONES)); w[IDX[n]] = 1; return w

    def near_weights(self, p, sel=None):
        d = np.linalg.norm(self.bv - np.asarray(p), axis=1)
        if sel is not None: d = np.where(np.isin(self.dom, list(sel)), d, 9.)
        k = np.argsort(d)[:14]; w = 1 / (d[k] + .012) ** 2; r = (self.W[k] * w[:, None]).sum(0); return r / r.sum()

    def make_trees(self):
        S = self.sets
        self.TORSO = S("pelvis", "spine1", "spine2", "chest", "clav_l", "clav_r", "neck"); self.HEAD = S("head", "neck")
        def bvh(sel, mat=None):
            fs = [f for f, _, m in self.faces if all(self.dom[i] in sel for i in f) and (mat is None or self.matn[m].endswith(mat))]
            return BVHTree.FromPolygons([V(p) for p in self.bv], fs), fs
        self.T_torso, _ = bvh(self.TORSO); self.T_head, _ = bvh(self.HEAD, "head")
        self.T_all = BVHTree.FromPolygons([V(p) for p in self.bv], [f for f, _, _ in self.faces])

    # ---------------------------------------------------------------- landmarks and height map
    def measure(self):
        P = self.P
        self.zpts = [0.0, P["foot_l"].z, P["ll_l"].z, P["pelvis"].z, self.J[B + "Spine"].z, P["spine2"].z, P["chest"].z, P["neck"].z, P["head"].z, 0.0]
        hv = self.bv[np.isin(self.dom, list(self.HEAD)) & (self.bv[:, 2] > P["neck"].z + .03)]
        self.head_top = float(hv[:, 2].max()); self.zpts[-1] = self.head_top
        self.height = float(self.bv[:, 2].max())
        if B + "REye" in self.J and B + "LEye" in self.J: e = (self.J[B + "REye"] + self.J[B + "LEye"]) / 2
        else: e = V((0, self.P["head"].y + .09, self.head_top - .135))          # avatars without facial bones
        self.eye = e; self.eye_z = float(e.z)
        m = (hv[:, 2] > self.eye_z - .02) & (hv[:, 2] < self.eye_z + .06)
        # skull center: middle of the head cross-section at eye level
        self.head_c = (0.0, float((hv[m][:, 1].min() + hv[m][:, 1].max()) / 2))

    def Z(self, z):
        """Height of the reference male -> this body's height (piecewise linear between landmarks)."""
        return float(np.interp(z, REF_PTS, self.zpts))

    def build_fields(self):
        """Radius field of the torso around a vertical axis: R[z,t]; center cy(z)."""
        zs = np.linspace(self.Z(.90), self.Z(1.545), 34); ths = np.linspace(-math.pi, math.pi, 73)
        ys = []
        for z in zs:
            m = np.isin(self.dom, list(self.sets("pelvis", "spine1", "spine2", "chest"))) & (np.abs(self.bv[:, 2] - z) < .02) & (np.abs(self.bv[:, 0]) < .15)
            ys.append((self.bv[m][:, 1].min() + self.bv[m][:, 1].max()) / 2 if m.any() else .012)
        self.cy_zs = zs; self.cy_v = np.array(ys)
        self.R_z = zs; self.R_t = ths
        R = np.array([[ray(self.T_torso, (0, self.cy(z)), t, z, np.nan) for t in ths[:-1]] for z in zs])
        for i in range(len(zs)):
            bad = np.isnan(R[i]) | (R[i] > .26); R[i][bad] = np.nan
            if i and np.isnan(R[i]).any(): R[i] = np.where(np.isnan(R[i]), R[i - 1], R[i])
        R = np.where(np.isnan(R), .15, R); self.R_f = smooth2(R, 3)

    def cy(self, z):
        return float(np.interp(z, self.cy_zs, self.cy_v))

    def Rt(self, z, t):
        zs = self.R_z; n = self.R_f.shape[1]
        a = np.clip((z - zs[0]) / (zs[-1] - zs[0]) * (len(zs) - 1), 0, len(zs) - 1.001); i = int(a); fa = a - i
        b = ((t + math.pi) / (2 * math.pi) * n) % n; j = int(b) % n; fb = b - int(b); k = (j + 1) % n; R = self.R_f
        return (R[i, j] * (1 - fb) + R[i, k] * fb) * (1 - fa) + (R[i + 1, j] * (1 - fb) + R[i + 1, k] * fb) * fa

    def torso_point(self, z, t, off):
        r = self.Rt(z, t) + off; return V((math.sin(t) * r, self.cy(z) - math.cos(t) * r, z))

    def R_head(self, z, t):
        return ray(self.T_head, self.head_c, t, z, .08)

    def head_point(self, z, t, off):
        r = self.R_head(z, t) + off; return V((self.head_c[0] + math.sin(t) * r, self.head_c[1] - math.cos(t) * r, z))

    def snapshot(self):
        b = self.b
        return (len(b.VS), len(b.FS), len(b.WS), len(b.UV1), len(b.UV2), len(b.MT), len(b.AUX), len(self.cloth_list), dict(self.sockets), set(self.mats))

    def restore(self, s):
        b = self.b
        for lst, n in zip((b.VS, b.FS, b.WS, b.UV1, b.UV2, b.MT, b.AUX, self.cloth_list), s[:8]): del lst[n:]
        self.sockets = dict(s[8])
        for k in list(self.mats):
            if k not in s[9]: del self.mats[k]

    # ---------------------------------------------------------------- cloth entries and sockets
    def cloth(self, kind, bone, pins, length, width, material, **kw):
        """Cloth sim entry for the game. pins: rest-pose points (Blender axes); length and width in metres (actual size)."""
        e = {"kind": kind, "bone": bone, "pins": [g(p).tolist() for p in pins], "len": length, "width": list(width) if hasattr(width, "__len__") else [width, width], "material": material}
        e.update(kw); self.cloth_list.append(e)

    def socket(self, name, pos, bone=None, dir=None):
        d = {"pos": g(pos).tolist()}
        if bone: d["bone"] = bone
        if dir is not None: d["dir"] = g(dir).tolist()
        self.sockets[name] = d
