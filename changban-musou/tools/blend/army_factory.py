"""army_factory: builds the crowd soldiers of the five armies (shu wei wu yellow other) x four kinds (spear sword archer captain).
Writes next/game/assets/armies/<look>_<kind>{,_mid,_far}.bin/.json   (cbm2, skinned, crowd = true; see docs/factory/FORMAT.md, docs/factory/ARMIES.md).

    tools/slot.sh blender --background --factory-startup --python tools/blend/army_factory.py -- <look> <kind> [--variant a|b] [--out DIR] [--lods 012] [--no-ao]

Body: Rocketbox (MIT) from assets-src/rocketbox/av, dressed like tools/blend/build_char.py (the soldier_a / soldier_b the user liked), but every army has its own
helmet, armor, shoulders, skirt, cloak, colours and weapons. Blender axes: front -Y, left +X, up +Z; the output is converted to Godot axes by export.
Hanging cloth (cloak, plume, turban tails, banner) gets a "virtual height" in the vertex colour so that the crowd shader's wind sway moves it."""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from factory import materials as MTL, geo, export as EXP

argv = sys.argv[sys.argv.index("--") + 1:]
LOOK, KIND = argv[0], argv[1]
def opt(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
VARIANT = opt("--variant", "a"); OUT = opt("--out", os.path.join(REPO, "next/game/assets/armies")); LODS = opt("--lods", "012"); NOAO = "--no-ao" in argv
SUFFIX = "" if VARIANT == "a" else "_" + VARIANT
os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(abs(hash((LOOK, KIND, VARIANT))) % 99991 if False else {"shu": 3, "wei": 5, "wu": 7, "yellow": 11, "other": 13}[LOOK] * 10 + ["spear", "sword", "archer", "captain"].index(KIND))
T0 = time.time()
BODY = {"a": ("Business_Male_02", "sa"), "b": ("Male_Adult_10", "sb"), "c": ("Male_Adult_09", "hero")}[VARIANT]
FBX = f"{REPO}/assets-src/rocketbox/av/{BODY[0]}/{BODY[0]}.fbx"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=FBX)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); body = next(o for o in bpy.data.objects if o.type == "MESH")
bpy.context.view_layer.update()

# ======================================================================================= skeleton (same as build_char.py)
B = "Bip01 "; J = {b.name: arm.matrix_world @ b.head_local for b in arm.data.bones}
BONES = [("pelvis", None, "Pelvis"), ("spine1", "pelvis", "Spine"), ("spine2", "spine1", "Spine1"), ("chest", "spine2", "Spine2"), ("neck", "chest", "Neck"), ("head", "neck", "Head")]
for s, S in (("l", "L "), ("r", "R ")): BONES += [("clav_" + s, "chest", S + "Clavicle"), ("ua_" + s, "clav_" + s, S + "UpperArm"), ("la_" + s, "ua_" + s, S + "Forearm"), ("hand_" + s, "la_" + s, S + "Hand")]
for s, S in (("l", "L "), ("r", "R ")): BONES += [("ul_" + s, "pelvis", S + "Thigh"), ("ll_" + s, "ul_" + s, S + "Calf"), ("foot_" + s, "ll_" + s, S + "Foot"), ("toe_" + s, "foot_" + s, S + "Toe0")]
IDX = {b[0]: i for i, b in enumerate(BONES)}; P = {b[0]: J[B + b[2]] for b in BONES}; NB = len(BONES)
CHILD = {"ua": "la", "la": "hand", "ul": "ll", "ll": "foot"}
def g(v): return np.array([v[0], v[2], -v[1]], float)
def limb_basis(d):
    y = -d / np.linalg.norm(d); z = np.array([0, 0, 1.]); z = z - y * (z @ y); z /= np.linalg.norm(z); return np.stack([np.cross(y, z), y, z], 1)
REST = {}
for n, _, _ in BONES:
    k, _, s = n.partition("_"); R = np.eye(3)
    if k in CHILD: R = limb_basis(g(P[CHILD[k] + "_" + s]) - g(P[n]))
    elif k == "hand": R = limb_basis(g(J[B + s.upper() + " Finger2"]) - g(P[n]))
    REST[n] = (R, g(P[n]))
def group_to_bone(name):
    n = name.replace(B, "")
    for s, S in (("l", "L "), ("r", "R ")):
        if n.startswith(S):
            t = n[2:]
            for a, b in (("Clavicle", "clav_"), ("UpperArm", "ua_"), ("Forearm", "la_"), ("Hand", "hand_"), ("Finger", "hand_"), ("Thigh", "ul_"), ("Calf", "ll_"), ("Foot", "foot_"), ("Toe", "toe_")):
                if t.startswith(a): return IDX[b + s]
    return IDX.get({"Pelvis": "pelvis", "Spine": "spine1", "Spine1": "spine2", "Spine2": "chest", "Neck": "neck"}.get(n, "head"))

def curl(side, angles, thumb):
    pb = arm.pose.bones; Winv = arm.matrix_world.inverted(); R = REST["hand_" + side][0]
    ax = V((R[0, 2], -R[2, 2], R[1, 2])).normalized(); sg = -1 if side == "l" else 1
    def rot(name, axis, deg):
        b = pb[name]; m = arm.matrix_world @ b.matrix; h = m.to_translation()
        b.matrix = Winv @ (Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ m); bpy.context.view_layer.update()
    for f in range(1, 5):
        for j, a in enumerate(angles): rot(f"{B}{side.upper()} Finger{f}{'' if j == 0 else j}", ax, a * sg)
    d = V((R[0, 1], -R[2, 1], R[1, 1]))
    rot(f"{B}{side.upper()} Finger0", d, thumb * sg); rot(f"{B}{side.upper()} Finger01", ax, 30 * sg); rot(f"{B}{side.upper()} Finger02", ax, 40 * sg)
curl("r", (68, 82, 48), -38)
curl("l", (30, 40, 25) if KIND == "captain" else (68, 82, 48), -12 if KIND == "captain" else -38)

# ======================================================================================= read the posed body
ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); MW = ev.matrix_world
bv = np.array([MW @ v.co for v in me.vertices]); names = [x.name for x in body.vertex_groups]; g2b = [group_to_bone(n) for n in names]
W = np.zeros((len(bv), NB))
for v in body.data.vertices:
    for q in v.groups: W[v.index, g2b[q.group]] += q.weight
W /= np.maximum(W.sum(1, keepdims=True), 1e-6); dom = W.argmax(1)
uvl = me.uv_layers[0].data; faces = [(list(p.vertices), [tuple(uvl[l].uv) for l in p.loop_indices], p.material_index) for p in me.polygons]
matn = [m.name for m in body.data.materials]
def sets(*ns): return {IDX[n] for n in ns}
TORSO = sets("pelvis", "spine1", "spine2", "chest", "clav_l", "clav_r", "neck"); HEAD = sets("head", "neck")
def bvh(sel, mat=None):
    fs = [f for f, _, m in faces if all(dom[i] in sel for i in f) and (mat is None or matn[m].endswith(mat))]; return BVHTree.FromPolygons([V(p) for p in bv], fs), fs
T_torso, _ = bvh(TORSO); T_head, _ = bvh(HEAD, "head"); T_all = BVHTree.FromPolygons([V(p) for p in bv], [f for f, _, _ in faces])
def near_weights(p, sel=None):
    d = np.linalg.norm(bv - np.asarray(p), axis=1)
    if sel is not None: d = np.where(np.isin(dom, list(sel)), d, 9.)
    k = np.argsort(d)[:14]; w = 1 / (d[k] + .012) ** 2; r = (W[k] * w[:, None]).sum(0); return r / r.sum()
ss = geo.ss; smooth2 = geo.smooth2; ray = geo.ray
def one(n):
    w = np.zeros(NB); w[IDX[n]] = 1; return w
def mixw(**kw):
    w = np.zeros(NB)
    for k, v in kw.items(): w[IDX[k]] += v
    return w / w.sum()

# ======================================================================================= materials of this army
def M(preset, tint=None, **kw): return MTL.make(preset, tint=tint, **kw)
FACE_TEX = BODY[1]
DESC = {}
def mat_set(**kw): DESC.update(kw)
skin_tint = (0.80, 0.64, 0.56)
mat_set(
    face={"shader": "char", "col": f"char/tex/{FACE_TEX}_head_color.png", "nrm": f"char/tex/{FACE_TEX}_head_normal.png", "use_uv1": True, "skin": 1.0, "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.35, "tint": [0.72, 0.60, 0.54]},
    skin={"shader": "char", "col": f"char/tex/{FACE_TEX}_body_color.png", "nrm": f"char/tex/{FACE_TEX}_body_normal.png", "use_uv1": True, "skin": 1.0, "metal_mul": 0.0, "rough_mul": 0.52, "dirt": 0.4, "tint": [0.72, 0.60, 0.54]},
    skin_flat={"shader": "char", "skin": 1.0, "metal_mul": 0.0, "rough_mul": 0.55, "dirt": 0.35, "tint": [0.62, 0.44, 0.34]},
    boot=M("leather_dark", "#4a3626", dirt=0.9), boot2=M("leather_dark", "#5a4330", dirt=0.8),
    leather=M("leather_dark", "#6a4a34", dirt=0.5), trim=M("brass_hammered", dirt=0.3, nrm_depth=0.7), steel=M("steel", dirt=0.3),
    wood=M("wood_dark", dirt=0.2), blade=M("blade"), rope=M("rope_cord", dirt=0.3))

# ======================================================================================= builder with "virtual height"
class AB(geo.Builder):
    """geo.Builder that also keeps a virtual height per vertex (NaN = real height). hang() sets a function point -> virtual height."""
    def __init__(self, n):
        super().__init__(n); self.VH = []; self.vhf = None
    def _vh(self, pts):
        return [(self.vhf(V(p)) if self.vhf else float("nan")) for p in pts]
    def grid(self, Pt, uv, weight, m, flip=False, ref=None, uv1=None, aux=0.0):
        self.VH.extend(self._vh([p for r in Pt for p in r])); super().grid(Pt, uv, weight, m, flip, ref, uv1, aux)
    def push_faces(self, vs, fs, ws, fuv, fuv2, m, aux=0.0):
        self.VH.extend(self._vh(vs)); super().push_faces(vs, fs, ws, fuv, fuv2, m, aux)
    def hang(self, anchor, length, top=1.40, drop=0.88):
        a = V(anchor); self.vhf = lambda p: top - drop * min(max((p - a).length / length, 0.0), 1.0)
    def stiff(self): self.vhf = None
b = AB(NB)
def grid(Pt, uv, weight, m, **kw): b.grid(Pt, uv, weight, m, **kw)
def tube(path, rad, m, weight, seg=8, *a, **kw):
    r0 = rad if not hasattr(rad, "__len__") else max(rad)
    if r0 <= .0075 and seg > 4: seg = 4
    elif r0 <= .016 and seg > 5: seg = 5
    b.tube(path, rad, m, weight, seg, *a, **kw)
def lathe(prof, c, axis, xd, m, weight, seg=24, sx=1, uvs=1.): b.lathe(prof, c, axis, xd, m, weight, seg, sx, uvs)
metric = geo.Builder.metric
UVS = {}
def used(name): return name
BODYCOL = V((0, .012, 0))

# ======================================================================================= decimated body parts
def decimate(fl, ratio):
    used_ = sorted({i for f, _ in fl for i in f}); mp = {i: n for n, i in enumerate(used_)}
    m_ = bpy.data.meshes.new("d"); m_.from_pydata([tuple(bv[i]) for i in used_], [], [[mp[i] for i in f] for f, _ in fl])
    u = m_.uv_layers.new(name="u")
    for p, (f, uv) in zip(m_.polygons, fl):
        for l, x in zip(p.loop_indices, uv): u.data[l].uv = x
    o = bpy.data.objects.new("d", m_); bpy.context.collection.objects.link(o)
    md = o.modifiers.new("d", "DECIMATE"); md.ratio = ratio; md.use_collapse_triangulate = True
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m2 = e.to_mesh()
    pts = np.array([tuple(v.co) for v in m2.vertices]); u2 = m2.uv_layers[0].data
    out = [([*p.vertices], [tuple(u2[l].uv) for l in p.loop_indices]) for p in m2.polygons]
    e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(m_)
    return pts, out

nrm = np.zeros_like(bv)
for f, _, _ in faces:
    a, b_, c = bv[f[0]], bv[f[1]], bv[f[2]]; n = np.cross(b_ - a, c - a)
    for i in f: nrm[i] += n
nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
hand_s = sets("hand_l", "hand_r"); feet = sets("foot_l", "foot_r", "toe_l", "toe_r"); legs = sets("ul_l", "ul_r", "ll_l", "ll_r"); arms = sets("ua_l", "ua_r", "la_l", "la_r", "clav_l", "clav_r")
def region(f):
    c = np.bincount([dom[i] for i in f]).argmax()
    return "hand" if c in hand_s else "boot" if c in feet else "trousers" if c in legs or c == IDX["pelvis"] else "sleeve" if c in arms else "torso"
infl = np.zeros(len(bv))
for i in range(len(bv)):
    armw = W[i][[IDX[x] for x in ("ua_l", "ua_r")]].sum() + .5 * W[i][[IDX[x] for x in ("la_l", "la_r")]].sum(); legw = W[i][[IDX[x] for x in ("ul_l", "ul_r")]].sum()
    infl[i] = .013 * armw + .012 * legw
def body_parts(mats):
    """mats: surface names for 'skin' (hands), 'face', 'boot', 'trousers', 'sleeve'; ratio: decimation per group."""
    ratio = {"face": 0.30, "skin": 0.34, "boot": 0.5, "trousers": 0.6, "sleeve": 0.7}
    groups = {}
    for f, uv, m in faces:
        mn = matn[m].split("_")[-1]
        if mn == "opacity": continue
        if mn == "head": k = "face"
        else:
            r = region(f)
            if r == "torso": continue
            k = {"hand": "skin", "boot": "boot", "trousers": "trousers", "sleeve": "sleeve", "torso": "sleeve"}[r]
        groups.setdefault(k, []).append((f, uv))
    for k, fl in groups.items():
        pts, fl2 = decimate(fl, ratio[k]); off = infl if k in ("sleeve", "trousers") else np.zeros(len(bv)) + (.004 if k == "boot" else 0)
        vs = []; ws = []
        for p in pts:
            d = np.linalg.norm(bv - p, axis=1); j = int(d.argmin()); vs.append(p + nrm[j] * off[j]); ws.append(near_weights(p))
        fuv2 = []
        for f, uv in fl2:
            q = []
            for i in f:
                bn = int(np.argmax(ws[i])); p = vs[i]; o = np.array(P[BONES[bn][0]]); q.append(((math.atan2(p[0] - o[0], -(p[1] - o[1])) * .09), p[2]))
            us = [a[0] for a in q]
            if max(us) - min(us) > .25: q = [(a[0] + (.5655 if a[0] < 0 else 0), a[1]) for a in q]
            fuv2.append(q)
        b.push_faces(vs, [f for f, _ in fl2], ws, [u for _, u in fl2], fuv2, mats.get(k, k))

# ======================================================================================= torso fit (same as build_char)
SEG = 28
cy = .012; ths = np.linspace(-math.pi, math.pi, SEG + 1); zs = np.linspace(.96, 1.44, 25)
Rm = np.array([[ray(T_torso, (0, cy), t, z, np.nan) for t in ths[:-1]] for z in zs])
for i in range(len(zs)):
    bad = np.isnan(Rm[i]) | (Rm[i] > .235); Rm[i][bad] = np.nan
    if i and np.isnan(Rm[i]).any(): Rm[i] = np.where(np.isnan(Rm[i]), Rm[i - 1], Rm[i])
Rm = np.where(np.isnan(Rm), .15, Rm); Rm = smooth2(Rm, 5)
def Rt(z, t):
    a = np.clip((z - zs[0]) / (zs[-1] - zs[0]) * (len(zs) - 1), 0, len(zs) - 1.001); i = int(a); fa = a - i; bb = ((t + math.pi) / (2 * math.pi) * SEG) % SEG; j = int(bb) % SEG; fb = bb - int(bb); k = (j + 1) % SEG
    return (Rm[i, j] * (1 - fb) + Rm[i, k] * fb) * (1 - fa) + (Rm[i + 1, j] * (1 - fb) + Rm[i + 1, k] * fb) * fa
def on_torso(z, t, off): r = Rt(z, t) + off; return V((math.sin(t) * r, cy - math.cos(t) * r, z))
tw = sets("pelvis", "spine1", "spine2", "chest")
def torso_w(p, *_): return near_weights(p, tw)
bw = lambda p, *_: near_weights(p, sets("pelvis", "spine1"))
def leg_w(p, *_):
    p = V(p); back = ss(-.02, .10, p.y); k = ss(1.0, .60, p.z) * (.92 - .42 * back); s = ss(-.085, .085, p.x); w = np.zeros(NB); w[IDX["ul_l"]] = k * s; w[IDX["ul_r"]] = k * (1 - s); w[IDX["pelvis"]] = 1 - k; return w
# neck collar fit
T_up, _ = bvh(TORSO); ut = np.linspace(-math.pi, math.pi, 25); uz = np.linspace(1.24, 1.535, 10)
Ru = np.array([[ray(T_up, (0, .012), t, z, np.nan) for t in ut[:-1]] for z in uz])
for i in range(len(uz)):
    Ru[i][Ru[i] > .24] = np.nan
    if i: Ru[i] = np.where(np.isnan(Ru[i]), Ru[i - 1], Ru[i])
Ru = np.where(np.isnan(Ru), .15, Ru); Ru = smooth2(Ru, 2)
def Rup(z, t): return float(np.interp(z, uz, [np.interp(t, ut, np.append(r, r[0]), period=2 * math.pi) for r in Ru]))
def on_up(z, t, o): r = Rup(z, t) + o; return V((math.sin(t) * r, .012 - math.cos(t) * r, z))
# head fit
hc = (0, -.018)
def Rh(z, t): return ray(T_head, hc, t, z, .08)
tt32 = np.linspace(-math.pi, math.pi, 33)
rb = np.array([[max(Rh(1.715, t), .082) for t in tt32[:-1]]]); rb = smooth2(np.repeat(rb, 3, 0), 4)[1]; rb = np.append(rb, rb[0])
def hpt(z, t, o): return V((hc[0] + math.sin(t) * (np.interp(t, tt32, rb) + o), hc[1] - math.cos(t) * (np.interp(t, tt32, rb) + o), z))

# ======================================================================================= small helpers
def hand_frame(side):
    R_, o_ = REST["hand_" + side]; toB = lambda q: V((q[0], -q[2], q[1]))
    X, Y, Z = toB(R_[:, 0]).normalized(), toB(R_[:, 1]).normalized(), toB(R_[:, 2]).normalized()
    sg = 1 if side == "l" else -1
    pal = toB(o_) - Y * .088 + X * (-sg * .022)
    return pal, X, Y, Z
def ortho(D):
    u = D.orthogonal().normalized(); return u, D.cross(u)
def ribbon(path, widths, m, weight, up=None, thick=0.0, wob=0.0, flipref=None):
    """Flat strip along a path (a cloth ribbon). widths: per point half width. up: direction across the strip."""
    path = [V(p) for p in path]; n = len(path); rows = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized(); u = V(up) if up is not None else V((1, 0, 0)); u = (u - t * u.dot(t)).normalized()
        w = widths[i] if hasattr(widths, "__len__") else widths
        rows.append([p - u * w, p, p + u * w])
    grid(rows, metric(rows), lambda p, *_: weight(p), m, ref=flipref or (lambda p: V((0, cy, p[2]))))

# ======================================================================================= look data
LOOKCFG = {
    # colours: main cloth, second cloth, steel tint, trim
    "shu": dict(main="#2f8a3c", second="#e6e0cc", plume="#2f9a3a"),
    "wei": dict(main="#2a4fc0", second="#cfd6e8", plume="#2a56d8"),
    "wu": dict(main="#c02a1c", second="#3a2a22", plume="#e02818"),
    "yellow": dict(main="#d9ae1c", second="#8a6a3a", plume="#e0b820"),
    "other": dict(main="#26221f", second="#6a1a12", plume="#7a1a10"),
}
CF = LOOKCFG[LOOK]
def cloth(preset, hexc, **kw): return M(preset, hexc, **kw)
if LOOK == "shu":
    mat_set(
        plate=M("lamellar_small", "#d0d8d8", cord_tint=[0.20, 0.55, 0.22], dirt=0.35), plate2=M("lamellar_small", "#aeb8bc", cord_tint=[0.55, 0.45, 0.2], dirt=0.5),
        cloth_a=M("cotton_fine", CF["main"], dirt=0.5, cloth=1.0), cloth_b=M("cotton_fine", CF["second"], dirt=0.4),
        trousers=M("cotton_fine", "#b8b09a", dirt=1.0, gray=1.0, cloth=1.0), sleeve=M("cotton_fine", "#d8d2bc", dirt=0.5), robe=M("cotton_fine", "#2a7a36", sway=0.85, dirt=0.85, cloth=1.0),
        cloak=M("cotton_fine", "#2e8a3c", sway=1.0, dirt=0.8, cloth=1.0), cloak_in=M("satin", "#d8d0b4", sway=1.0, dirt=0.6),
        scarf=M("satin", "#2c8a3a", dirt=0.2), plume=M("plume", CF["plume"], sway=1.0, dirt=0.0), metal=M("steel", "#c8d0d4", dirt=0.3), banner=M("flag_cloth", "#2a8a3a", sway=1.0, dirt=0.3))
elif LOOK == "wei":
    mat_set(
        plate=M("scale_fish", "#a8b4cc", dirt=0.3), plate2=M("lamellar_large", "#98a4c0", cord_tint=[0.05, 0.16, 0.5], dirt=0.4),
        cloth_a=M("quilted", "#2c4cc0", dirt=0.4, cloth=1.0), cloth_b=M("cotton_fine", CF["second"], dirt=0.3),
        trousers=M("cotton_fine", "#222c4e", dirt=1.0, gray=1.0, cloth=1.0), sleeve=M("quilted", "#2a3f9e", dirt=0.5), robe=M("cotton_fine", "#1f3aa0", sway=0.85, dirt=0.8, cloth=1.0),
        cloak=M("cotton_fine", "#2646c4", sway=1.0, dirt=0.8, cloth=1.0), cloak_in=M("cotton_fine", "#8e9cc8", sway=1.0, dirt=0.5),
        scarf=M("satin", "#2a48b8", dirt=0.2), plume=M("plume", CF["plume"], sway=1.0, dirt=0.0), metal=M("steel", "#b8c4d8", dirt=0.25), banner=M("flag_blue", sway=1.0, dirt=0.3))
elif LOOK == "wu":
    mat_set(
        plate=M("brigandine", "#a01a10", dirt=0.4), plate2=M("bronze_hammered", dirt=0.4),
        cloth_a=M("satin_red", "#c02a1c", dirt=0.3, cloth=1.0), cloth_b=M("cotton_fine", "#e8d8c0", dirt=0.3),
        trousers=M("cotton_fine", "#3a2a24", dirt=1.0, gray=1.0, cloth=1.0), sleeve=M("cotton_fine", "#c42a1c", dirt=0.5), robe=M("cotton_fine", "#b52418", sway=0.85, dirt=0.8, cloth=1.0),
        cloak=M("satin_red", "#c82a1a", sway=1.0, dirt=0.7, cloth=1.0), cloak_in=M("satin_red", "#6a1008", sway=1.0, dirt=0.5),
        scarf=M("satin_red", "#d02a1a", sway=1.0, dirt=0.2), plume=M("plume", CF["plume"], sway=1.0, dirt=0.0), metal=M("bronze_hammered", dirt=0.3), banner=M("flag_red", sway=1.0, dirt=0.3))
elif LOOK == "yellow":
    mat_set(
        plate=M("quilted", "#b88a2a", dirt=0.6, cloth=1.0), plate2=M("leather_cracked", "#6a4a30", dirt=0.6),
        cloth_a=M("cotton_fine", "#e2b820", dirt=0.5, cloth=1.0), cloth_b=M("hemp_coarse", "#a08050", dirt=0.5),
        trousers=M("hemp_coarse", "#8a7448", dirt=1.0, gray=1.0, cloth=1.0), sleeve=M("hemp_coarse", "#9a8458", dirt=0.6), robe=M("hemp_coarse", "#8a7040", sway=0.85, dirt=0.9, cloth=1.0),
        cloak=M("hemp_coarse", "#d8aa20", sway=1.0, dirt=0.8, cloth=1.0), cloak_in=M("hemp_dark", sway=1.0, dirt=0.6),
        scarf=M("cotton_fine", "#f0be00", sway=1.0, dirt=0.4), plume=M("plume", CF["plume"], sway=1.0, dirt=0.0), metal=M("steel", "#8a8a88", dirt=0.6), banner=M("flag_yellow", sway=1.0, dirt=0.4))
else:
    mat_set(
        plate=M("iron_orange", dirt=0.3), plate2=M("studded_leather_black", dirt=0.5),
        cloth_a=M("cotton_dark", "#2a2622", dirt=0.5, cloth=1.0), cloth_b=M("cotton_fine", "#7a1c12", dirt=0.4),
        trousers=M("cotton_dark", "#141210", dirt=1.0, gray=1.0, cloth=1.0), sleeve=M("cotton_dark", "#1c1a18", dirt=0.5), robe=M("cotton_dark", "#161412", sway=0.85, dirt=0.9, cloth=1.0),
        cloak=M("hemp_dark", "#2a2420", sway=1.0, dirt=0.9, cloth=1.0), cloak_in=M("cotton_fine", "#6a1810", sway=1.0, dirt=0.6),
        scarf=M("cotton_fine", "#8a1c10", sway=1.0, dirt=0.3), plume=M("plume", CF["plume"], sway=1.0, dirt=0.0), metal=M("steel", "#505256", dirt=0.5), banner=M("flag_cloth", "#2a2420", sway=1.0, dirt=0.5),
        fur=M("fur_bear", dirt=0.2), horn=M("horn_dark", dirt=0.3))
mat_set(trim=M("brass_hammered" if LOOK in ("shu", "wu") else "silver_filigree" if LOOK == "wei" else "bronze", dirt=0.3, nrm_depth=0.7) if LOOK != "yellow" else M("bronze", dirt=0.6),
        leather=M("leather_dark", {"shu": "#6a4a34", "wei": "#3a342e", "wu": "#5a3426", "yellow": "#7a5c3c", "other": "#262220"}[LOOK], dirt=0.5))
if KIND == "captain" and LOOK != "yellow": mat_set(trim=M("trim", dirt=0.2))
SHIELD = {"shu": M("lacquer_plain", "#1c6a2a"), "wei": M("lacquer_plain", "#1a3ab0"), "wu": M("lacquer_plain", "#b01c10"), "yellow": M("bamboo_weave", dirt=0.5), "other": M("studded_leather_black", dirt=0.4)}
mat_set(shield=SHIELD[LOOK], shield_rim=DESC["trim"] if LOOK != "yellow" else M("hemp_dark"))
CAPK = 1.6 if KIND == "captain" else 1.0

# ======================================================================================= the pieces
def body_mats():
    m = {"skin": "skin", "face": "face", "boot": "boot", "trousers": "trousers", "sleeve": "sleeve"}
    if LOOK == "yellow": m["sleeve"] = "skin_flat"      # bare forearms: the mesh keeps the avatar's sleeve region, painted skin colour
    return m

def inner_robe():
    """Crossed collar and neck cloth."""
    cwt = lambda p, *_: near_weights(p, TORSO)
    uz2 = np.linspace(1.30, 1.535, 6); rows = [[on_up(z, t, .013) for t in ut] for z in uz2]
    grid(rows, [[(t * .13, z) for t in ut] for z in uz2], cwt, "cloth_b" if LOOK in ("shu", "wei", "wu") else "robe", ref=lambda p: V((0, .012, p[2])))
    for s, o in ((1, .020), (-1, .026)):
        cl = []
        for k in np.linspace(0, 1, 14):
            t = s * (2.9 * (1 - k) ** 1.15 - .30 * k ** 2); z = 1.522 - .012 * math.cos(t) - .125 * ss(.38, 1, k) * k; cl.append((t, z))
        band = [[on_up(z + dz, t + dt_ * s, o + e) for t, z in cl] for dz, dt_, e in ((-.020, -.05, -.004), (-.012, -.03, .003), (.004, .02, .004), (.014, .05, -.003))]
        grid(band, metric(band), cwt, "scarf", ref=lambda p: V((0, .012, p[2])))

def cuirass(zb=.98, zt=1.405, rows_n=10, mat="plate", off=.017, edge="trim"):
    def ztop(t): s_ = abs(math.sin(t)); return zt - .085 * ss(.55, 1.0, s_)
    rows = []; uv = []
    for a in range(rows_n + 1):
        k = a / rows_n; rows.append([on_torso(zb + (ztop(t) - zb) * k, t, off + .010 * math.sin(k * math.pi) * max(math.cos(t), 0)) for t in ths]); uv.append([((t + math.pi) / (2 * math.pi) * .96, rows[-1][j].z) for j, t in enumerate(ths)])
    grid(rows, uv, torso_w, mat)
    if edge: tube([p + (p - V((0, cy, p.z))).normalized() * .002 for p in rows[-1][:-1]], .007, edge, torso_w, 6, (1, .75), True)
    return rows

def straps():
    for s in (1, -1):
        path = []
        for k in np.linspace(0, 1, 9):
            x = s * (.118 + .012 * math.sin(k * math.pi)); y = -.13 + .27 * k; h = T_all.ray_cast(V((x, y, 1.75)), V((0, 0, -1)), .6)
            z = h[0].z if h[0] else 1.42; path.append(V((x, y, max(z, 1.36) + .022)))
        f = on_torso(1.385 - .02, s * .72, .029); bk = on_torso(1.385 - .02, s * 2.42, .029); path[0] = f; path[-1] = bk
        q = np.array(path)
        for _ in range(3): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        rr = [[V(p) + V((d, 0, 0)) + V((0, 0, -abs(d) * .12)) for d in np.linspace(-.032, .032, 3)] for p in q]
        grid(rr, metric(rr), lambda p, *_: near_weights(p, sets("chest", "clav_l", "clav_r")), "leather", ref=(0, .012, 1.25))

def belt(mat="leather", buckle=True, z0=1.0):
    bz = [(z0, .026), (z0 + .030, .034), (z0 + .060, .026)]
    rows = [[on_torso(z, t, o) for t in ths] for z, o in bz]; grid(rows, [[((t + math.pi) * .15, z) for t in ths] for z, _ in bz], bw, mat)
    if buckle:
        bc = on_torso(z0 + .03, 0, .036); lathe([(.030, -.003), (.031, .005), (.021, .010), (.0005, .012)], bc, V((0, -1, 0)), V((0, 0, 1)), "trim", bw, 16)

hem = .44; tr = np.linspace(-math.pi, math.pi, 41)
ph = rng.random(6) * 6.28
def skirt_r(t, k, extra=0, wide=1.0):
    fold = sum(a * math.sin(n * t + q) for a, n, q in ((.35, 5, ph[0]), (.3, 7, ph[1]), (.2, 11, ph[2]), (.15, 3, ph[3])))
    base = Rt(1.0, t) + .012; tgt = wide / math.sqrt((math.sin(t) / .300) ** 2 + (math.cos(t) / .272) ** 2); e = k ** .8
    return base * (1 - e) + tgt * e + extra + fold * .045 * k ** .7 * (0 if extra else 1)

def under_skirt(hem_z=.44, mat="robe", rows_n=7, wide=1.0, ragged=0.0, border=None):
    rows = []; uv = []
    for a in range(rows_n + 1):
        k = a / rows_n; z = 1.02 + (hem_z - 1.02) * k; zz = z
        row = []
        for j, t in enumerate(tr):
            rg = ragged * (0.5 + 0.5 * math.sin(j * 2.1)) * (1 if a == rows_n else 0) * ((j % 2) * 2 - 1 if False else 1)
            row.append(V((math.sin(t) * skirt_r(t, k, wide=wide), cy - math.cos(t) * skirt_r(t, k, wide=wide), zz + .012 * math.sin(3 * t + 1) * k - rg)))
        rows.append(row); uv.append([(t * .25, z) for t in tr])
    grid(rows[::-1], uv[::-1], leg_w, mat)
    return rows

def panel(t0, t1, z0, z1, ex, m, rowsn, cols, wide=1.0, edge="leather", er=.0035, sides=False):
    rr = []
    for a in range(rowsn + 1):
        k = a / rowsn; z = z0 + (z1 - z0) * k; kk = (1.02 - z) / (1.02 - hem); rr.append([V((math.sin(t) * skirt_r(t, kk, ex, wide), cy - math.cos(t) * skirt_r(t, kk, ex, wide), z)) for t in np.linspace(t0, t1, cols + 1)])
    rr = rr[::-1]; grid(rr, metric(rr), leg_w, m)
    if edge:
        e = [p for p in rr[0]]; L = [r[0] for r in rr]; Rr = [r[-1] for r in rr]
        tube(e, er, edge, leg_w, 4) if not sides else tube(L[::-1] + e[1:] + Rr[1:], er, edge, leg_w, 4)
    return rr

def shoulder_guards(kind="lames", n=3, LEN=.19, r0=.088, A=1.7, mat="plate2", cols=11, edge="leather", spike=False):
    for s, sg in (("l", 1), ("r", -1)):
        S = P["ua_" + s]; E_ = P["la_" + s]; d = (E_ - S).normalized(); f = V((0, -1, 0)); f = (f - d * f.dot(d)).normalized(); o = (d.cross(f)) * (1 if (d.cross(f)).z > 0 else -1)
        def arm_w(p, s=s, S=S, d=d):
            t = (V(p) - S).dot(d); k = ss(-.09, .05, t); w = np.zeros(NB); w[IDX["ua_" + s]] = k; w[IDX["clav_" + s]] = 1 - k; return w
        for q in range(n):
            t0 = -.075 + q * LEN / n; h = LEN / n * 1.42; rr_ = []; rad0 = r0 + .0035 * q - (.022 if q == 0 else 0)
            for a in range(3):
                k = a / 2; rad = rad0 + .012 * k + (.022 * math.sin(k * 1.57) if q == 0 else 0)
                rr_.append([S + d * (t0 + h * k) + (o * math.cos(x) + f * math.sin(x) * 1.04) * rad for x in np.linspace(-A, A, cols)])
            grid(rr_[::-1], metric(rr_[::-1]), lambda p, *_: arm_w(p), mat if q else ("plate" if mat != "plate2" else "plate2"), ref=lambda p, S=S, d=d: S + d * (V(p) - S).dot(d))
            if edge and q == n - 1: tube(rr_[-1], .0045, edge, arm_w, 4)
        if spike:
            for x in (-.6, 0, .6):
                c = S + d * (-.03) + (o * math.cos(x) + f * math.sin(x)) * (r0 + .02); dirv = (o * math.cos(x) + f * math.sin(x) + d * -.1).normalized()
                lathe([(.016, 0), (.012, .02), (.0005, .075)], c, dirv, d, "metal", arm_w, 8)

def bracers_greaves(greaves=True, bracer_mat="leather", greave_mat="plate2", bracers=True):
    for s, sg in (("l", 1), ("r", -1)):
        E_ = P["la_" + s]; H = P["hand_" + s]; law = lambda p, s=s: one("la_" + s)
        def limb(A_, B_, t0, t1, off, m, w, arc=math.pi, nv=4, nu=12, trim="leather"):
            ax = (B_ - A_).normalized(); ff = V((0, -1, 0)); ff = (ff - ax * ff.dot(ax)).normalized(); oo = ax.cross(ff); rr = []; L = (B_ - A_).length
            for a in range(nv + 1):
                c = A_ + ax * L * (t0 + (t1 - t0) * a / nv); row = []
                for x in np.linspace(-arc, arc, nu + 1):
                    dd = ff * math.cos(x) + oo * math.sin(x); h = T_all.ray_cast(c + dd * .13, -dd, .13); r = (h[0] - c).length if h[0] else .045; row.append(r)
                rr.append(row)
            rr = smooth2(np.array(rr), 3, arc > 3.1); pts = []
            for a in range(nv + 1):
                c = A_ + ax * L * (t0 + (t1 - t0) * a / nv); pts.append([c + (ff * math.cos(x) + oo * math.sin(x)) * (rr[a][b_] + off) for b_, x in enumerate(np.linspace(-arc, arc, nu + 1))])
            grid(pts[::-1], metric(pts[::-1]), lambda p, *_: w(p), m, ref=lambda p: A_ + ax * (V(p) - A_).dot(ax))
            if trim:
                for e in (pts[0], pts[-1]): tube(e if arc < 3.1 else e[:-1], .0042, trim, w, 5, closed=arc > 3.1)
        if bracers: limb(E_, H, .22, .93, .019, bracer_mat, law, trim=None)
        K = P["ll_" + s]; F = P["foot_" + s]; llw = lambda p, s=s: one("ll_" + s)
        if greaves: limb(K, F, .10, .86, .024, greave_mat, llw, arc=1.45, nv=3, nu=7, trim=None)

def neck_cloth(mat="scarf", z=1.45, tails=False):
    nw = lambda p, *_: near_weights(p, sets("chest", "neck")); rows = []; nt = np.linspace(-math.pi, math.pi, 25)
    for a, (zz, o) in enumerate([(1.452, .016), (1.462, .034), (1.482, .041), (1.500, .036), (1.512, .030)]):
        rows.append([on_up(min(zz, 1.533), t, o * (1 + .22 * math.sin(5 * t + a * .8))) + V((0, 0, zz - min(zz, 1.533) - .030 * max(math.cos(t), 0))) for t in nt])
    grid(rows, [[(t * .1, r_[0].z) for t in nt] for r_ in rows], nw, mat, ref=lambda p: V((0, .012, p[2])))

# ----------------------------------------------------------------------------------- helmets
hw = lambda p, *_: one("head")
def dome(z0, z1, grow=.017, power=2.3, mat="metal", rows_n=7, cols=24, shape=None, tilt=0.0):
    rows = []; zz = np.linspace(z0, z1, rows_n + 1); tt = np.linspace(-math.pi, math.pi, cols + 1)
    for a, z in enumerate(zz):
        k = a / rows_n; sc = shape(k) if shape else math.sqrt(max(1 - k ** power, 0)); rows.append([hpt(z, t, grow * (1 if True else 0) + .0022 * (j % 4 == 0)) for j, t in enumerate(tt)])
        c = V((hc[0], hc[1], z)); rows[-1] = [c + (p - c) * sc for p in rows[-1]]
    grid(rows, [[(t * .11, r[0].z) for t in tt] for r in rows], hw, mat, ref=lambda p: V((hc[0], hc[1], p[2] - .05)))
    return rows
def head_band(z0, z1, mat, off=.022, thick=.0, o2=None):
    tq = tt32[::2]; tq = np.append(tq, tq[0] + 0) if False else tt32[::2]
    r = [[hpt(z0, t, off) for t in tq], [hpt(z0 + (z1 - z0) * .5, t, (o2 if o2 is not None else off + .004)) for t in tq], [hpt(z1, t, off) for t in tq]]
    grid(r, [[(t * .11, q[0].z) for t in tq] for q in r], hw, mat, ref=lambda p: V((hc[0], hc[1], p[2])))
def neck_curtain(drop=.20, z0=1.708, gap=.86, mat="plate2", mid=True, spread=.052, cols=19, rows_n=5):
    cur = []
    for a in range(rows_n + 1):
        k = a / rows_n; z = z0 - drop * k; cur.append([hpt(z, t, .016 + spread * k ** 1.3) + V((0, .010 * k, 0)) for t in np.linspace(gap, 2 * math.pi - gap, cols)])
    cw = lambda p, *_: (lambda k: one("head") * (1 - k) + one("neck") * k)(.35 * ss(1.62, 1.50, V(p).z))
    cur = cur[::-1]; grid(cur, metric(cur), cw, mat, ref=lambda p: V((hc[0], hc[1], p[2])))
    tube(cur[0], .004, "leather", cw, 4)
def finial(z, r=.017, h=.045, mat="trim"):
    lathe([(r, -.004), (r * .9, .006), (r * .45, .012), (r * .36, h * .6), (r * .5, h * .75), (.0005, h)], V((hc[0], hc[1], z)), V((0, 0, 1)), V((1, 0, 0)), mat, hw, 10)
def tuft(base, outv, length, count, mat="plume", spread=.03, droop=.8, width=.011, rows_n=4, seed=0):
    """Horsehair or silk plume: flat ribbons that start at base, leave in direction outv and fall."""
    r = np.random.default_rng(seed); length *= (1.5 if CAPK > 1 else 1.0); count = int(count * CAPK)
    for q in range(count):
        a = r.uniform(-1, 1); sp = V((a * spread, r.uniform(-1, 1) * spread * .5, 0)); L = length * r.uniform(.75, 1.1)
        path = []
        for k in np.linspace(0, 1, rows_n + 1):
            pt = base + sp * k + outv * (L * (0.55 * math.sin(k * 1.2) + .2 * k)) + V((0, 0, -L * droop * k ** 1.7)) + V((a * .02 * k * k, 0, 0))
            path.append(pt)
        b.hang(base, L * 1.4, top=1.40, drop=.9)
        ribbon(path, [width * (1 - .5 * k) for k in np.linspace(0, 1, rows_n + 1)], mat, hw, up=V((1, 0, 0)), flipref=lambda p: base)
    b.stiff()

def helmet():
    zt = 1.862
    if LOOK == "shu":
        dome(1.700, 1.866, shape=lambda k: math.sqrt(max(1 - k ** 2.4, 0))); head_band(1.698, 1.728, "trim", .022)
        pk = [[V((hc[0] + math.sin(t) * (np.interp(t, tt32, rb) + .018 + e), hc[1] - math.cos(t) * (np.interp(t, tt32, rb) + .018 + e * 1.3), 1.704 - e * .45)) for t in np.linspace(-.85, .85, 9)] for e in (0, .012, .024)]
        grid(pk[::-1], metric(pk[::-1]), hw, "metal", ref=lambda p: V((hc[0], hc[1], p[2] + .05)))
        neck_curtain(.16, mat="plate2"); finial(zt)
        tuft(V((hc[0], hc[1] + .01, zt + .035)), V((0, 1, 0)), .20, 7, spread=.022, seed=1)
        # two cheek flaps
        for s in (1, -1):
            cf = [[hpt(1.70 - .09 * k, s * (1.35 + .15 * u), .019 + .02 * k) for u in np.linspace(-1, 1, 5)] for k in np.linspace(0, 1, 4)]
            grid(cf, metric(cf), hw, "plate2", ref=lambda p: V((hc[0], hc[1], p[2])))
    elif LOOK == "wei":
        # tall conical helmet with a ridge, a long aventail, and a long blue plume
        dome(1.700, 1.930, shape=lambda k: (1 - k) ** .78, rows_n=8, cols=22, grow=.018); head_band(1.698, 1.730, "trim", .022)
        tube([hpt(1.70, 0, .02)] + [hpt(1.70 + .23 * k, 0, .02 * (1 - k) + .004) + V((0, 0, 0)) for k in np.linspace(.05, 1, 6)], .0065, "trim", hw, 5)
        pk = [[V((hc[0] + math.sin(t) * (np.interp(t, tt32, rb) + .022 + e), hc[1] - math.cos(t) * (np.interp(t, tt32, rb) + .022 + e * 1.4), 1.706 - e * .5)) for t in np.linspace(-.9, .9, 9)] for e in (0, .012, .026)]
        grid(pk[::-1], metric(pk[::-1]), hw, "metal", ref=lambda p: V((hc[0], hc[1], p[2] + .05)))
        neck_curtain(.30, gap=.78, mat="plate", spread=.075, cols=19, rows_n=5)
        lathe([(.012, -.004), (.019, .006), (.016, .022), (.007, .036), (.0005, .062)], V((hc[0], hc[1], 1.930)), V((0, 0, 1)), V((1, 0, 0)), "trim", hw, 10)
        tuft(V((hc[0], hc[1] + .005, 1.935)), V((0, 1, 0)), .30, 9, spread=.02, width=.014, seed=2)
    elif LOOK == "wu":
        dome(1.700, 1.842, shape=lambda k: math.sqrt(max(1 - k ** 2.0, 0)), rows_n=7, grow=.014, mat="metal"); head_band(1.700, 1.745, "scarf", .027, o2=.033)
        # red cloth wrapped over the skull cap with two tails behind
        for k in (1, 2): head_band(1.74 + .02 * k, 1.76 + .02 * k, "scarf", .024, o2=.028)
        for s in (-1, 1):
            base = hpt(1.735, math.pi + s * .22, .03)
            b.hang(base, .5, top=1.40, drop=.9)
            path = [base + V((s * .02 * k, .03 * math.sin(k * 2) + .09 * k, -.44 * k ** 1.25)) for k in np.linspace(0, 1, 7)]
            ribbon(path, [.022 + .01 * k for k in np.linspace(0, 1, 7)], "scarf", hw, up=V((1, 0, 0)), flipref=lambda p: V((0, cy, p[2]))); b.stiff()
        finial(1.842, r=.013, h=.05)
        tuft(V((hc[0], hc[1] - .02, 1.862)), V((0, 1, 0)), .16, 8, spread=.018, width=.01, seed=3)
        neck_curtain(.10, mat="plate2", cols=15, rows_n=3)
    elif LOOK == "yellow":
        # a low wrapped head scarf: a cap that follows the skull, three wraps above the eyes, a knot at the back and a loose tail
        dome(1.742, 1.852, grow=.014, shape=lambda k: math.sqrt(max(1 - k ** 2.0, 0)), rows_n=4, cols=22, mat="scarf")
        for i, (z, o) in enumerate([(1.718, .020), (1.742, .026), (1.768, .022)]):
            head_band(z - .016, z + .016, "scarf", o, o2=o + .008)
        kn = hpt(1.742, math.pi + .55, .036)
        lathe([(.012, -.012), (.030, -.004), (.032, .012), (.022, .028), (.0005, .034)], kn, (kn - V((hc[0], hc[1], kn.z))).normalized(), V((0, 0, 1)), "scarf", hw, 10)
        for L_, sw in ((.52, 1.0), (.30, -1.0)):
            b.hang(kn, L_ * 1.1, top=1.40, drop=.9)
            path = [kn + V((sw * .04 * k, .05 + .06 * math.sin(k * 2.6), -L_ * k ** 1.15)) for k in np.linspace(0, 1, 7)]
            ribbon(path, [.020 + .008 * k for k in np.linspace(0, 1, 7)], "scarf", hw, up=V((1, 0, 0)), flipref=lambda p: V((0, cy, p[2]))); b.stiff()
    else:
        # dark horned helm with fur band, nose guard and cheek plates
        dome(1.700, 1.870, shape=lambda k: math.sqrt(max(1 - k ** 2.0, 0)), rows_n=8, grow=.018, mat="metal"); head_band(1.696, 1.74, "fur", .026, o2=.036)
        for s in (1, -1):
            path = []
            for k in np.linspace(0, 1, 8):
                x = s * (.098 + .075 * math.sin(k * 1.7)); z = 1.775 + .22 * k ** 1.3; y = -.015 - .02 * k; path.append(V((x, y, z)))
            tube(path, [.019 * (1 - .85 * k) + .0015 for k in np.linspace(0, 1, 8)], "horn", hw, 6)
        tube([hpt(1.74, 0, .02), hpt(1.66, 0, .026)], .006, "metal", hw, 4, flat=(1, 2))
        neck_curtain(.17, mat="plate2", gap=.80, cols=17, rows_n=4)
        for s in (1, -1):
            cf = [[hpt(1.70 - .08 * k, s * (1.35 + .2 * u), .021 + .018 * k) for u in np.linspace(-1, 1, 4)] for k in np.linspace(0, 1, 3)]
            grid(cf, metric(cf), hw, "plate2", ref=lambda p: V((hc[0], hc[1], p[2])))
        tuft(V((hc[0], hc[1], 1.865)), V((0, 1, 0)), .13, 6, spread=.016, width=.012, seed=4)

# ----------------------------------------------------------------------------------- cloak
def cloak(bottom=.50, w0=1.02, w1=.34, amp=.045, flare=.16, rows_n=8, cols=23, ragged=0.0, top=1.452, mat="cloak", fold_n=(7, 13, 4), lining=True, lining_mat="cloak_in"):
    """A pleated drape with volume: an outer layer and a shorter lining layer inside it, rolled edges. Gathered at the shoulders, wide at the hem."""
    def cloak_w(p, *_):
        z = V(p).z; a = ss(1.36, 1.05, z); w = np.zeros(NB); w[IDX["chest"]] = (1 - a); w[IDX["spine1"]] = a * .45; w[IDX["pelvis"]] = a * .55; return w
    ct = np.linspace(-1, 1, cols)
    def layer(inset, bot, phs, ampk, fl):
        rows = []
        for a in range(rows_n + 1):
            k = a / rows_n; z = top - (top - bot) * k; row = []
            for jj, u in enumerate(ct):
                t = math.pi + u * (w0 + w1 * k); base = (.165 + .030 * k if a < 2 else max(Rt(min(max(z, .97), 1.43), t) + .050, .17))
                if z < 1.02: base = max(base, skirt_r(t, min((1.02 - z) / (1.02 - hem), 1.3), .050))
                pl = (math.sin(u * fold_n[0] + phs) + .55 * math.sin(u * fold_n[1] + phs * 1.7) + .3 * math.sin(u * fold_n[2] + phs * .6)); r = base + .018 - inset + fl * k ** 1.5 + pl * (.008 + ampk * k ** .8)
                rg = ragged * (.5 + .5 * math.sin(jj * 2.7 + 1)) * (k ** 4) if ragged else 0
                row.append(V((math.sin(t) * r * (1.02 if a else 1.0), cy - math.cos(t) * r, z + .020 * (1 - abs(u)) * (1 - k) - .012 * math.sin(u * 7) * k - rg)))
            rows.append(row)
        return rows[::-1]
    rows = layer(0.0, bottom, ph[0], amp, flare); grid(rows, metric(rows), cloak_w, mat, ref=lambda p: V((0, cy, p[2])))
    tube(rows[0], .011, lining_mat, cloak_w, 4)
    for edge in (0, -1): tube([r_[edge] for r_ in rows], .0085, lining_mat, cloak_w, 4)
    if lining:
        inn = layer(.034, bottom + .07, ph[2] + 1.3, amp * .8, flare * .8); grid(inn, metric(inn), cloak_w, lining_mat, ref=lambda p: V((0, cy, p[2])))
    return rows

def clasp():
    for s in (1, -1):
        c = on_up(1.47, s * .62, .045); lathe([(.016, -.004), (.017, .004), (.008, .010), (.0005, .012)], c, (c - V((0, .012, 1.47))).normalized(), V((0, 0, 1)), "trim", lambda p: near_weights(p, sets("chest", "neck")), 10)
    tube([on_up(1.47 - .03 * math.sin(k * math.pi) - .01, .62 - 1.24 * k, .047) for k in np.linspace(0, 1, 7)], .0035, "trim", lambda p: near_weights(p, sets("chest", "neck")), 4)

# ----------------------------------------------------------------------------------- weapons
def spear_weapon():
    rw = lambda p, *_: one("hand_r"); pal, X, Y, D = hand_frame("r"); g0 = pal
    path = [g0 + D * t for t in np.linspace(-.95, 1.05, 7)]; tube(path, .0145, "wood", rw, 6)
    tube([g0 + D * (-.95)], .02, "trim", rw, 4) if False else None
    up, sd = ortho(D); h0 = g0 + D * 1.05
    lathe([(.0175, -.05), (.0185, .03), (.014, .07), (.011, .085)], h0, D, up, "trim", rw, 8)
    if LOOK == "wei":                      # halberd: leaf blade with a crescent side blade on the left
        blade = [(.0, .010, .006), (.04, .018, .006), (.10, .024, .0055), (.17, .016, .0045), (.25, .0006, .0006)]
    elif LOOK == "wu":
        blade = [(.0, .010, .006), (.03, .016, .006), (.08, .034, .0055), (.15, .026, .005), (.22, .012, .004), (.30, .0006, .0006)]
    else:
        blade = [(.0, .010, .006), (.03, .013, .006), (.07, .030, .0055), (.12, .026, .005), (.20, .014, .004), (.265, .0006, .0006)]
    rr = []
    for t, w_, th in blade: c = h0 + D * (.085 + t); rr.append([c + up * w_, c + sd * th, c - up * w_, c - sd * th, c + up * w_])
    grid(rr, [[(j * .02, .1 * i) for j in range(5)] for i in range(len(rr))], rw, "blade", ref=lambda p: h0 + D * (V(p) - h0).dot(D))
    if LOOK == "wei":
        arc = []
        for k in np.linspace(0, 1, 7):
            a = -.4 + 2.5 * k; c = h0 + D * (.115) + up * (-.09 - .03) ; arc.append(h0 + D * (.135 + .075 * math.sin(a * 1.0) * 0 ) )
        for sgn in (1,):
            ptsi = []; pto = []
            for k in np.linspace(0, 1, 8):
                a = -.6 + 2.2 * k; ci = h0 + D * .105
                ptsi.append(ci + up * (sgn * (.012 + .075 * math.sin(a * .95 + .1))) + D * (.075 * math.cos(a * 1.4) * .2 + .01 * k))
                pto.append(ci + up * (sgn * (.012 + .075 * math.sin(a * .95 + .1) + .028 * math.sin(k * math.pi))) + D * (.075 * math.cos(a * 1.4) * .2 + .01 * k + .045 * math.sin(k * math.pi) - .01))
            rr2 = [[pto[i], ptsi[i], pto[i]] for i in range(len(ptsi))]
            rr3 = [[ptsi[i] + sd * .004, pto[i], ptsi[i] - sd * .004] for i in range(len(ptsi))]
            grid(rr3, metric(rr3), rw, "blade", ref=lambda p: h0 + D * .105)
    tuft(h0 + D * .01, V((0, 0, 0)), .22, 12, spread=.03, width=.008, seed=5) if False else None
    b.hang(h0 + D * .03, .35)
    for q in range(14):
        a = rng.random() * 6.28; u = up * math.cos(a) + sd * math.sin(a); L = rng.uniform(.10, .17); base = h0 + D * .055; dn = V((0, 0, -1))
        path = [base + u * .015, base + u * .034 - D * .02, base + u * .036 - D * .06 + dn * .02, base + u * .030 - D * L * .7 + dn * .05]
        ribbon(path, [.004, .0055, .0055, .003], "plume", rw, up=u.cross(D), flipref=lambda p, base=base: base)
    # pennant under the head: a flag that streams back in the wind
    base = h0 - D * .06 + sd * .014; pw = [base + sd * (.012 + .2 * k) + V((0, 0, -.02 * math.sin(k * 5) * k)) - D * (.012 * k) for k in np.linspace(0, 1, 6)]
    rows = [[pw[i] + V((0, 0, .05 * (1 - .5 * i / 5)) ), pw[i], pw[i] - V((0, 0, .05 * (1 - .85 * i / 5)))] for i in range(6)]
    b.hang(base, .30, top=1.40, drop=.9); grid(rows, metric(rows), rw, "banner", ref=lambda p: base + V((0, 0, 0))); b.stiff()
    b.stiff()

SWORD = {"shu": dict(wd=.028, curve=0.0, L=.86), "wei": dict(wd=.038, curve=.025, L=.88), "wu": dict(wd=.034, curve=.075, L=.84),
         "yellow": dict(wd=.036, curve=.03, L=.62, cleaver=True), "other": dict(wd=.048, curve=.035, L=.78, cleaver=True)}
def sword_weapon(big=False):
    rw = lambda p, *_: one("hand_r"); pal, X, Y, D = hand_frame("r"); g0 = pal
    up, sd = ortho(D); S_ = SWORD[LOOK]
    edge = Y.normalized(); flat = D.cross(edge).normalized()
    L = S_["L"] * (1.22 if big else 1.0); wd = S_["wd"] * (1.15 if big else 1.0); cv = S_["curve"] * (1.2 if big else 1.0)
    tube([g0 - D * .10, g0 + D * .06], .0135, "leather", rw, 6)
    lathe([(.0005, -.108), (.016, -.104), (.020, -.094), (.015, -.085)], g0, D, up, "trim", rw, 8)
    lathe([(.012, .056), (.016, .062), (.012, .068)], g0, D, up, "trim", rw, 8)
    rows = []; ks = list(np.linspace(0, 1, 8))
    for k in ks:
        c = g0 + D * (.07 + L * k) - edge * (cv * k * k)
        if S_.get("cleaver"): w_ = wd * (1 + .25 * k) * (1 if k < 1 else 1)
        else: w_ = wd * (1 - .45 * k ** 1.5) * (1 if k < .9 else max(.04, 1 - (k - .9) * 9.6))
        th = .0050 * (1 - .4 * k)
        rows.append([c + edge * (-w_ * .35), c + flat * th, c + edge * w_, c - flat * th, c + edge * (-w_ * .35)])
    if S_.get("cleaver"):
        c = g0 + D * (.07 + L * 1.01) - edge * cv; rows.append([c + edge * (-.012), c + flat * .001, c + edge * .012, c - flat * .001, c + edge * (-.012)])
    grid(rows, [[(j * .02, .1 * i) for j in range(5)] for i in range(len(rows))], rw, "blade", ref=lambda p: g0 + D * ((V(p) - g0).dot(D)))
    tube([g0 + D * .066 + flat * -.058, g0 + D * .066 + flat * .058], .009, "trim", rw, 6)
    b.hang(g0 - D * .10, .25)
    path = [g0 - D * .10 + Y * -.01, g0 - D * .12 + V((0, 0, -.06)) + sd * .02, g0 - D * .12 + V((0, 0, -.16)) + sd * .03]
    ribbon(path, [.007, .009, .008], "plume", rw, up=sd, flipref=lambda p: g0); b.stiff()

def shield(side="l", style="round"):
    hw_ = lambda p, *_: mixw(hand_l=.85, la_l=.15)
    pal, X, Y, D = hand_frame("l"); c = pal + D * .12
    up, sd = X, Y
    if style == "round":
        R_ = {"yellow": .20, "wu": .225}.get(LOOK, .245)
        rows = []
        for r_ in np.linspace(0, 1, 5):
            rows.append([c + (X * math.cos(a) + Y * math.sin(a)) * (R_ * r_) + D * (.035 * (1 - r_ ** 2) ) for a in np.linspace(0, 2 * math.pi, 21)])
        grid(rows, [[(math.cos(a) * r * .5, math.sin(a) * r * .5) for a in np.linspace(0, 2 * math.pi, 21)] for r in np.linspace(0, 1, 5)], hw_, "shield", ref=lambda p: c - D * .2)
        tube([c + (X * math.cos(a) + Y * math.sin(a)) * R_ for a in np.linspace(0, 2 * math.pi, 21)[:-1]], .012, "shield_rim", hw_, 6, closed=True)
        lathe([(.045, 0), (.047, .012), (.036, .028), (.0005, .036)] if LOOK != "other" else [(.045, 0), (.047, .012), (.03, .03), (.012, .045), (.0005, .09)], c + D * .028, D, X, "shield_rim", hw_, 12)
        # grip bar and strap on the back
        tube([c - D * .02 - X * .06, c - D * .02 + X * .06], .011, "leather", hw_, 5)
        tube([c - D * .02 + Y * .0 + X * .0 - Y * .14, c - D * .02 + Y * .16], .014, "leather", hw_, 5, flat=(1, 1))
    else:
        w_, h_ = .22, .38   # rectangular tower shield
        rows = []
        for yy in np.linspace(-1, 1, 7):
            rows.append([c + X * (xx * w_) + Y * (yy * h_ * .85) + D * (.05 * (1 - xx ** 2) - .02 * yy * yy) for xx in np.linspace(-1, 1, 7)])
        grid(rows, [[xx * w_, yy * h_] for xx in np.linspace(-1, 1, 7)] if False else [[(xx * w_, yy * h_) for xx in np.linspace(-1, 1, 7)] for yy in np.linspace(-1, 1, 7)], hw_, "shield", ref=lambda p: c - D * .3)
        edge = rows[0] + [r_[-1] for r_ in rows[1:]] + rows[-1][::-1][1:] + [r_[0] for r_ in rows[::-1]][1:]
        tube(edge, .011, "shield_rim", hw_, 6, closed=False)
        lathe([(.05, 0), (.052, .012), (.038, .030), (.0005, .040)], c + D * .05, D, X, "shield_rim", hw_, 12)
        tube([c - D * .02 - X * .06, c - D * .02 + X * .06], .011, "leather", hw_, 5)
        tube([c - D * .02 - Y * .14, c - D * .02 + Y * .16], .014, "leather", hw_, 5)

def bow_weapon():
    hw_ = lambda p, *_: one("hand_l")
    pal, X, Y, D = hand_frame("l")          # bow limbs along D (hand Z), string towards +Y of the hand, arrow flies along -Y
    L = .86; cur = .13
    path = []
    for k in np.linspace(-1, 1, 15):
        z = k * L / 2; y = cur * (1 - abs(k) ** 2.2) * -1 + (.04 * abs(k) ** 3) ; path.append(pal + D * z + Y * (y * -1 if False else (-cur * (1 - abs(k) ** 2.0) + .035 * abs(k) ** 4)))
    # bow belly away from the archer: -Y is the arrow direction (fingers); string on +Y side
    rad = [.016 * (1 - .55 * abs(k)) + .007 for k in np.linspace(-1, 1, 15)]
    tube(path, rad, "wood", hw_, 6)
    s0, s1 = path[0], path[-1]; tube([s0, pal + Y * .03, s1], .0022, "rope", hw_, 3) if False else tube([s0, pal + Y * (-.01) + Y * 0.0 + Y * .06, s1], .0022, "rope", hw_, 3)
    tube([pal - D * .07, pal + D * .07], .0185, "leather", hw_, 6)
    for e in (s0, s1): lathe([(.009, 0), (.006, .012), (.0005, .02)], e, D * (1 if e is s1 else -1), X, "trim", hw_, 6)

def quiver():
    qw = lambda p, *_: near_weights(p, sets("chest", "spine2", "spine1"))
    c0 = V((.10, .13, 1.12)); c1 = V((.15, .17, 1.50)); ax = (c1 - c0).normalized(); u, v = ortho(ax)
    lathe([(.052, 0), (.060, .05), (.062, .20), (.056, .36), (.060, .40)], c0, ax, u, "leather", qw, 12)
    lathe([(.062, .40), (.064, .41), (.0005, .41)], c0, ax, u, "trim", qw, 12) if False else None
    for q in range(7):
        a = q / 7 * 6.28; off = (u * math.cos(a) + v * math.sin(a)) * .028; pt0 = c1 + off; dirv = ax
        tube([pt0 - ax * .02, pt0 + ax * .10 + off * .5], .0035, "wood", qw, 4)
        ribbon([pt0 + ax * .04, pt0 + ax * .09, pt0 + ax * .14 + off * .6], [.014, .016, .002], "plume", qw, up=u * math.cos(a) + v * math.sin(a), flipref=lambda p: c0)
    # strap across the chest
    path = [c1 - ax * .02 + V((-.02, -.02, 0))] + [on_torso(1.40 - .45 * k, 2.4 - 2.55 * k, .028) for k in np.linspace(0, 1, 8)]
    tube(path, .015, "leather", torso_w, 5)

# ======================================================================================= assemble
def _count(fn):
    def w(*a, **k):
        n0 = len(b.FS); r = fn(*a, **k)
        if "--count" in argv: print("  part %-18s quads %d" % (fn.__name__, len(b.FS) - n0))
        return r
    return w
for _n in ("body_parts", "inner_robe", "cuirass", "straps", "belt", "under_skirt", "panel", "shoulder_guards", "bracers_greaves", "neck_cloth", "helmet", "cloak", "clasp", "spear_weapon", "sword_weapon", "shield", "bow_weapon", "quiver"):
    globals()[_n] = _count(globals()[_n])
t_start = time.time()
body_parts(body_mats())
inner_robe()
IS_CAP = KIND == "captain"; ARCH = KIND == "archer"
def fur_mantle():
    nwf = lambda p, *_: near_weights(p, sets("chest", "neck", "clav_l", "clav_r", "spine2"))
    rows = []; nt = np.linspace(-math.pi, math.pi, 21)
    for a, (z, o) in enumerate([(1.505, .028), (1.47, .062), (1.40, .092), (1.33, .080)]):
        rows.append([V((math.sin(t) * (Rt(min(z, 1.43), t) + o + .012 * math.sin(7 * t + a)), cy - math.cos(t) * (Rt(min(z, 1.43), t) + o + .012 * math.sin(7 * t + a)), z - .03 * max(math.cos(t), 0) * (a > 1))) for t in nt])
    grid(rows, [[(t * .12, r_[0].z) for t in nt] for r_ in rows], nwf, "fur", ref=lambda p: V((0, cy, p[2] - .02)))
def sash_tails(mat="scarf", z0=1.0, side=1.0, n=2):
    for q in range(n):
        base = on_torso(z0 + .03, side * (.55 + .3 * q), .036); b.hang(base, .55, top=1.40, drop=.88)
        path = [base + V((side * (.03 + .02 * q) * k, .05 * k + .02 * math.sin(k * 4), -.50 * k - .10 * q * k)) for k in np.linspace(0, 1, 6)]
        ribbon(path, [.032 + .004 * k for k in np.linspace(0, 1, 6)], mat, bw, up=V((1, 0, 0)), flipref=lambda p: V((0, cy, p[2]))); b.stiff()
def back_banner():
    qw = lambda p, *_: near_weights(p, sets("chest", "spine2", "spine1"))
    tube([V((0, .15, 1.02)), V((0, .16, 2.42))], .0135, "wood", qw, 5)
    tube([V((-.24, .16, 2.30)), V((.24, .16, 2.30))], .009, "wood", qw, 5)
    lathe([(.014, 0), (.010, .04), (.0005, .09)], V((0, .16, 2.42)), V((0, 0, 1)), V((1, 0, 0)), "trim", qw, 8)
    b.hang(V((0, .16, 2.30)), .85, top=1.40, drop=.9)
    rows = []
    for zk in np.linspace(0, 1, 6):
        row = []
        for u in np.linspace(-1, 1, 5):
            zb = 2.28 - .78 * zk - (.16 * (1 - abs(u)) * zk ** 3 if zk > .6 else 0); row.append(V((u * .21, .17 + .03 * math.sin(zk * 4 + u), zb)))
        rows.append(row)
    grid(rows, metric(rows), qw, "banner", ref=lambda p: V((0, -.5, p[2])))
    lathe([(.07, 0), (.075, .006), (.06, .012), (.0005, .014)], V((0, .185, 1.95)), V((0, 1, 0)), V((1, 0, 0)), "trim", qw, 14)
    b.stiff()
CLK = not ARCH
if LOOK == "shu":
    cuirass(.98, 1.405, 8, "plate", .017, "trim"); straps(); belt("leather")
    under_skirt(.44, "robe", 6)
    for t0, t1, z in ((.06, 1.05, .70), (-1.05, -.06, .70), (2.2, 4.08, .74)): panel(t0, t1, 1.01, z, .028, "plate2", 5, 8)
    panel(-.38, .38, 1.015, .50, .050, "cloth_a", 8, 8, edge="trim", er=.0045)       # green tabard front
    panel(2.76, 3.52, 1.015, .55, .050, "cloth_a", 8, 8, edge="trim", er=.0045)      # tabard back
    if not ARCH: shoulder_guards("lames", n=2, LEN=.16, r0=.080, A=1.6, mat="plate2", cols=9)
    bracers_greaves(greaves=True, greave_mat="plate2")
    neck_cloth("scarf"); helmet()
    if CLK: cloak(bottom=.52, w0=.98, w1=.34, amp=.05, flare=.17, mat="cloak"); clasp()
elif LOOK == "wei":
    cuirass(.98, 1.415, 8, "plate", .019, "trim"); straps(); belt("plate2")
    under_skirt(.40, "robe", 6, wide=1.08)
    for t0, t1, z in ((.10, .92, .58), (-.92, -.10, .58), (.98, 2.05, .62), (-2.05, -.98, .62), (2.12, 3.10, .62), (-3.10, -2.12, .62)): panel(t0, t1, 1.015, z, .034, "plate2", 6, 9, edge="trim")
    panel(-.30, .30, 1.01, .46, .058, "cloth_a", 8, 7, edge="trim", er=.0045)
    if not ARCH: shoulder_guards("lames", n=3, LEN=.21, r0=.090, A=1.9, mat="plate2", cols=11, edge="trim")
    bracers_greaves(greaves=True, greave_mat="plate2", bracer_mat="plate2")
    neck_cloth("scarf"); helmet()
    if CLK: cloak(bottom=.34, w0=1.12, w1=.40, amp=.055, flare=.20, rows_n=9, cols=25, mat="cloak"); clasp()
elif LOOK == "wu":
    cuirass(.98, 1.40, 8, "plate", .019, "trim"); straps(); belt("scarf", buckle=False); sash_tails("scarf", 1.0, 1.0, 2)
    under_skirt(.56, "robe", 6, wide=1.0)
    for t0, t1, z in ((.10, .92, .66), (-.92, -.10, .66), (.98, 2.05, .70), (-2.05, -.98, .70), (2.2, 4.08, .72)): panel(t0, t1, 1.01, z, .030, "plate", 5, 8, edge="trim")
    if not ARCH: shoulder_guards("lames", n=2, LEN=.15, r0=.082, A=1.5, mat="plate2", cols=9, edge="plate2")
    bracers_greaves(greaves=False, bracer_mat="leather")
    neck_cloth("scarf"); helmet()
    if CLK: cloak(bottom=.88, w0=.90, w1=.28, amp=.05, flare=.12, rows_n=8, cols=23, mat="cloak"); clasp()
elif LOOK == "yellow":
    cuirass(.98, 1.38, 6, "plate", .022, None); straps(); belt("scarf", buckle=False); sash_tails("scarf", 1.0, 1.0, 2); belt("rope", buckle=False, z0=1.07)
    under_skirt(.60, "robe", 5, wide=.95, ragged=.07)
    bracers_greaves(greaves=False, bracers=False)
    neck_cloth("scarf"); helmet()
    # leg wraps: bands around the shins
    for s_ in ("l", "r"):
        K = P["ll_" + s_]; F = P["foot_" + s_]; ax = (F - K).normalized()
        for t in (.30, .45, .60, .75): tube([K + (F - K) * t + (V((math.cos(q), math.sin(q) * -1, 0)) * .055) for q in np.linspace(0, 2 * math.pi, 9)], .008, "cloth_b", lambda p, s_=s_: one("ll_" + s_), 4, closed=False)
    if CLK: cloak(bottom=.92, w0=.85, w1=.22, amp=.04, flare=.07, rows_n=6, cols=19, ragged=.09, mat="cloak", lining=False)
else:
    cuirass(.98, 1.415, 9, "plate", .021, "trim"); straps(); belt("plate2", buckle=True)
    under_skirt(.46, "robe", 6, wide=1.04)
    for t0, t1, z in ((.10, .92, .58), (-.92, -.10, .58), (.98, 2.05, .62), (-2.05, -.98, .62), (2.12, 3.10, .62), (-3.10, -2.12, .62)): panel(t0, t1, 1.015, z, .034, "plate2", 5, 8, edge="trim")
    if not ARCH: shoulder_guards("lames", n=3, LEN=.20, r0=.090, A=1.8, mat="plate", cols=10, edge="trim", spike=True)
    bracers_greaves(greaves=True, greave_mat="plate2", bracer_mat="plate2")
    neck_cloth("scarf"); fur_mantle(); helmet()
    if CLK: cloak(bottom=.42, w0=1.08, w1=.42, amp=.06, flare=.22, rows_n=9, cols=27, ragged=.10, mat="cloak"); clasp()
if IS_CAP:
    back_banner()
if KIND == "spear": spear_weapon()
elif KIND == "sword": sword_weapon(); shield(style="rect" if LOOK in ("wei",) else "round")
elif KIND == "captain": sword_weapon(True)
elif KIND == "archer": bow_weapon(); quiver()

print("BUILT", LOOK, KIND, "faces", len(b.FS), "verts", len(b.VS), "%.1fs" % (time.time() - t_start))

# ======================================================================================= export
def make_object(name):
    ob = b.to_blender(name); ob.hide_render = False
    Wm = np.array(b.WS)
    for i, bn in enumerate(BONES):
        vg = ob.vertex_groups.new(name=bn[0])
        for v in np.nonzero(Wm[:, i] > 1e-4)[0]: vg.add([int(v)], float(Wm[v, i]), "REPLACE")
    return ob
for o in (body, arm): o.hide_render = True
ob = make_object(f"{LOOK}_{KIND}")
if not NOAO: EXP.bake_ao(ob, samples=24)
def write_cbm2(ob_, path, tag, vh=None):
    """Writes path.bin / path.json (cbm2, crowd). Weights come from the vertex groups, so decimated copies work too. vh = virtual height per vertex (NaN = real)."""
    m = ob_.data; m.calc_loop_triangles(); nv_ = len(m.vertices); nl = len(m.loops)
    vi = np.zeros(nl, int); m.loops.foreach_get("vertex_index", vi)
    co = np.zeros(nv_ * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    cn = np.zeros(nl * 3); m.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3)
    a = np.zeros(nl * 2); m.uv_layers[0].data.foreach_get("uv", a); a = a.reshape(-1, 2)
    b2 = np.zeros(nl * 2); m.uv_layers[1].data.foreach_get("uv", b2); b2 = b2.reshape(-1, 2)
    ao = np.zeros(nv_ * 4)
    if "ao" in m.color_attributes: m.color_attributes["ao"].data.foreach_get("color", ao)
    else: ao[:] = 1.0
    ao = ao.reshape(-1, 4)[:, 0]
    w = np.zeros((nv_, NB)); gi = {q.index: IDX[q.name] for q in ob_.vertex_groups}
    for v in m.vertices:
        for q in v.groups: w[v.index, gi[q.group]] = q.weight
    top = np.argsort(-w, 1)[:, :4]; tw_ = np.take_along_axis(w, top, 1); tw_ /= np.maximum(tw_.sum(1, keepdims=True), 1e-9)
    vhv = np.array(vh, float) if vh is not None else np.full(nv_, np.nan)
    tri = np.array([t.loops for t in m.loop_triangles]); tm = np.array([t.material_index for t in m.loop_triangles])
    mats = [x.name.split('.')[0] for x in m.materials]; buf = bytearray(); surf = []; amin = np.full(3, 1e9); amax = np.full(3, -1e9)
    for k, n in enumerate(mats):
        T_ = tri[tm == k]
        if not len(T_): continue
        L_ = T_.ravel(); pos = co[vi[L_]][:, [0, 2, 1]] * [1, 1, -1]; nr = cn[L_][:, [0, 2, 1]] * [1, 1, -1]
        u1 = np.stack([a[L_][:, 0], 1 - a[L_][:, 1]], 1); u2 = np.stack([b2[L_][:, 0], -b2[L_][:, 1]], 1)
        hv = np.where(np.isnan(vhv[vi[L_]]), pos[:, 1], vhv[vi[L_]])
        col = np.stack([ao[vi[L_]], np.clip(hv * .5, 0, 1), np.zeros(len(L_)), np.ones(len(L_))], 1)
        rec = np.concatenate([pos, nr, u1, u2, col, top[vi[L_]], tw_[vi[L_]]], 1).astype(np.float32)
        q, inv = np.unique(np.round(rec, 5), axis=0, return_inverse=True); inv = inv.ravel().reshape(-1, 3)[:, ::-1]
        P_ = q[:, 0:3]; N_ = q[:, 3:6]; N_ = N_ / np.maximum(np.linalg.norm(N_, axis=1, keepdims=True), 1e-9)
        uvk = 1 if DESC[n].get("use_uv1") else 2; UVm = q[:, 6:8] if uvk == 1 else q[:, 8:10]
        tan = EXP.tangents(P_.astype(np.float64), N_.astype(np.float64), UVm.astype(np.float64), inv.astype(np.int64))
        amin = np.minimum(amin, P_.min(0)); amax = np.maximum(amax, P_.max(0))
        blk = np.ascontiguousarray(P_, "<f4").tobytes() + np.ascontiguousarray(N_, "<f4").tobytes() + np.ascontiguousarray(tan, "<f4").tobytes()
        blk += np.ascontiguousarray(q[:, 6:8], "<f4").tobytes() + np.ascontiguousarray(q[:, 8:10], "<f4").tobytes() + np.ascontiguousarray(q[:, 10:14], "<f4").tobytes()
        blk += np.ascontiguousarray(q[:, 14:18], "<f4").tobytes() + np.ascontiguousarray(q[:, 18:22], "<f4").tobytes() + np.ascontiguousarray(inv, "<i4").tobytes()
        surf.append({"name": n, "mat": n, "verts": int(len(q)), "tris": int(len(T_)), "off": len(buf), "uv": uvk}); buf += blk
    open(path + ".bin", "wb").write(buf)
    head = {"format": "cbm2", "name": os.path.basename(path), "skinned": True, "crowd": True, "surfaces": surf, "tris": int(sum(s_["tris"] for s_ in surf)),
            "aabb": [round(float(x), 4) for x in list(amin) + list(amax)],
            "bones": [{"name": n, "parent": IDX[p] if p else -1, "basis": REST[n][0].T.ravel().tolist(), "pos": REST[n][1].tolist()} for n, p, _ in BONES],
            "materials": {n: DESC[n] for n in mats if n in DESC}, "army": {"look": LOOK, "kind": KIND, "variant": VARIANT, "lod": tag}}
    json.dump(head, open(path + ".json", "w"), separators=(",", ":"))
    print("EXPORT", os.path.basename(path), "tris", head["tris"], [(s_["mat"], s_["tris"]) for s_ in surf])
    miss = [n for n in mats if n not in DESC]
    if miss: print("WARN materials without descriptor:", miss)
    return head

def lod_copy(src, ratio, name, vh_src):
    """Decimated copy of src (vertex groups, AO and UVs are kept). Returns the object and its virtual heights (nearest source vertex)."""
    from mathutils import kdtree
    o2 = src.copy(); o2.data = src.data.copy(); o2.name = name; bpy.context.collection.objects.link(o2)
    md = o2.modifiers.new("d", "DECIMATE"); md.ratio = ratio; md.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); m2 = bpy.data.meshes.new_from_object(o2.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o3 = bpy.data.objects.new(name, m2); bpy.context.collection.objects.link(o3)
    for q in src.vertex_groups:
        if q.name not in o3.vertex_groups: o3.vertex_groups.new(name=q.name)
    kd = kdtree.KDTree(len(src.data.vertices))
    for i, v in enumerate(src.data.vertices): kd.insert(v.co, i)
    kd.balance(); vh2 = [vh_src[kd.find(v.co)[1]] for v in m2.vertices]
    return o3, vh2


def far_proxy():
    """A 300-triangle stand-in for far distances: simple tubes and cones skinned with the nearest body weights. Same materials as the near mesh."""
    nw = lambda p, *_: near_weights(p)
    def limb_tube(names, rad, m, seg=5):
        pts = [P[n] for n in names]; tube(pts, rad, m, nw, seg)
    for s_ in ("l", "r"):
        limb_tube(["clav_" + s_, "ua_" + s_, "la_" + s_, "hand_" + s_], [.052, .048, .042, .036], "plate2" if LOOK in ("wei", "other") else "sleeve", 5) if False else None
        tube([P["ua_" + s_] + V((0, 0, .02)), P["la_" + s_], P["hand_" + s_]], [.050, .042, .034], "skin_flat" if LOOK == "yellow" else "sleeve", nw, 5)
        tube([P["ul_" + s_], P["ll_" + s_], P["foot_" + s_] + V((0, 0, .03))], [.085, .062, .048], "trousers", nw, 5)
        tube([P["foot_" + s_] + V((0, 0, .02)), P["toe_" + s_] + V((0, 0, .01))], [.048, .040], "boot", nw, 4)
    # trunk: three rings
    rows = [[on_torso(z, t, off) for t in np.linspace(-math.pi, math.pi, 9)] for z, off in ((.98, .018), (1.20, .022), (1.41, .018))]
    rows.append([on_up(1.50, t, .018) for t in np.linspace(-math.pi, math.pi, 9)])
    grid(rows, metric(rows), torso_w, "plate" if LOOK != "yellow" else "cloth_a", ref=lambda p: V((0, cy, p[2])))
    # skirt
    if LOOK != "yellow" or True:
        sk = [[V((math.sin(t) * skirt_r(t, k, wide=1.0) * 1.0, cy - math.cos(t) * skirt_r(t, k, wide=1.0), z)) for t in np.linspace(-math.pi, math.pi, 9)] for k, z in ((0, 1.02), (.5, .72), (1.0, FAR_HEM))]
        grid(sk, metric(sk), leg_w, "cloth_a", ref=lambda p: V((0, cy, p[2])))
    tube([V((0, .01, 1.47)), V((0, -.01, 1.66))], [.068, .062], "skin_flat", lambda p, *_: mixw(neck=.6, head=.4), 6)
    # head and helmet
    lathe([(.0005, -.115), (.062, -.10), (.098, -.04), (.104, .03), (.085, .10), (.0005, .125)], V((hc[0], hc[1], 1.695)), V((0, 0, 1)), V((1, 0, 0)), "skin_flat", lambda p: one("head"), 7)
    tube([P["ua_l"] + V((.03, .0, .02)), V((0, cy, 1.44)), P["ua_r"] + V((-.03, .0, .02))], .062, "plate" if LOOK != "yellow" else "cloth_a", lambda p, *_: near_weights(p, sets("chest", "clav_l", "clav_r", "spine2")), 5)
    if LOOK != "yellow": dome(1.700, FAR_HELM, rows_n=2, cols=8, grow=.02, shape=FAR_SHAPE)
    else: dome(1.712, 1.855, rows_n=2, cols=8, grow=.022, mat="scarf")
    if FAR_CLOAK:
        ct = np.linspace(-1, 1, 6); cr = []
        for k in (0, .5, 1.0):
            z = 1.452 - (1.452 - FAR_CLOAK[0]) * k; row = []
            for u in ct:
                t = math.pi + u * (FAR_CLOAK[1] + .3 * k); r = max(Rt(min(max(z, .97), 1.43), t) + .05, .17) + .02 + .14 * k ** 1.5
                if z < 1.02: r = max(r, skirt_r(t, min((1.02 - z) / (1.02 - hem), 1.3), .05))
                row.append(V((math.sin(t) * r, cy - math.cos(t) * r, z)))
            cr.append(row)
        cr = cr[::-1]
        grid(cr, metric(cr), lambda p, *_: mixw(chest=.5, spine1=.25, pelvis=.25) if V(p).z > 1.1 else mixw(pelvis=.6, spine1=.4), "cloak", ref=lambda p: V((0, cy, p[2])))
    # weapon
    pal, X, Y, D = hand_frame("r"); rw = lambda p, *_: one("hand_r")
    if KIND == "spear":
        tube([pal - D * .95, pal + D * 1.05, pal + D * 1.40], [.016, .016, .012], "wood", rw, 4)
    elif KIND in ("sword", "captain"):
        tube([pal - D * .05, pal + D * (.95 if KIND == "captain" else .8)], [.02, .012], "blade", rw, 3)
    if KIND == "sword":
        pl, Xl, Yl, Dl = hand_frame("l"); c = pl + Dl * .12
        lathe([(.0005, .03), (.24, 0.0), (.0005, 0.0)], c, Dl, Xl, "shield", lambda p, *_: one("hand_l"), 8)
    if KIND == "archer":
        pl, Xl, Yl, Dl = hand_frame("l")
        tube([pl + Dl * -.42, pl + Yl * -.12, pl + Dl * .42], .014, "wood", lambda p, *_: one("hand_l"), 3)
        tube([V((.10, .13, 1.12)), V((.15, .17, 1.50))], .06, "leather", lambda p, *_: near_weights(p, sets("chest", "spine2", "spine1")), 4)
    if KIND == "captain":
        pole = [V((0, .16, 1.00)), V((0, .17, 2.30))]; tube(pole, .014, "wood", lambda p, *_: near_weights(p, sets("chest", "spine2", "spine1")), 3)
        b.hang(V((0, .17, 2.25)), .6, top=1.40, drop=.9)
        fl = [[V((0, .17, 2.28)), V((0, .17, 2.00))], [V((.20, .17, 2.26)), V((.20, .17, 2.04))], [V((.42, .17, 2.24)), V((.42, .17, 2.12))]]
        grid(fl, metric(fl), lambda p, *_: near_weights(p, sets("chest", "spine2", "spine1")), "banner", ref=lambda p: V((.2, 0, 2.1))); b.stiff()

FAR_HEM = {"shu": .52, "wei": .44, "wu": .56, "yellow": .70, "other": .48}[LOOK]
FAR_HELM = {"shu": 1.866, "wei": 1.93, "wu": 1.842, "yellow": 1.9, "other": 1.87}[LOOK]
FAR_SHAPE = (lambda k: (1 - k) ** .8) if LOOK == "wei" else None
FAR_CLOAK = {"shu": (.52, 1.0), "wei": (.34, 1.1), "wu": (.95, .9), "yellow": None, "other": (.55, 1.0)}[LOOK]
if KIND in ("archer",): FAR_CLOAK = None
VH = np.array(b.VH, float); EXP_PATH = os.path.join(OUT, f"{LOOK}{SUFFIX}_{KIND}")
if "0" in LODS: write_cbm2(ob, EXP_PATH, "near", VH)
if "1" in LODS:
    ob.data.calc_loop_triangles(); tris0 = len(ob.data.loop_triangles)
    o3, vh2 = lod_copy(ob, 1500 / tris0, "mid", VH); write_cbm2(o3, EXP_PATH + "_mid", "mid", vh2)
if "2" in LODS:
    b = AB(NB); far_proxy()
    o4 = make_object(f"{LOOK}_{KIND}_far")
    if not NOAO: EXP.bake_ao(o4, samples=12)
    write_cbm2(o4, EXP_PATH + "_far", "far", np.array(b.VH, float))
print("DONE %.1fs" % (time.time() - T0))
