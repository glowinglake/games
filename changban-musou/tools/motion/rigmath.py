"""Pure-python math and a port of rig.gd (22-bone skeleton) used by the motion tools.
No numpy. Matrices are 3x3 lists of rows. Vectors are 3-tuples.  Run with python3 -I.
Godot conventions: Basis.from_euler default order YXZ (R = Ry * Rx * Rz), angles in degrees here,
+Y up, character faces +Z, its left side is +X.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
BONES_JSON = os.path.normpath(os.path.join(HERE, "..", "..", "next", "game", "assets", "char", "bones.json"))
ANKLE = 0.102
D2R = math.pi / 180.0
R2D = 180.0 / math.pi

# ---------- vectors ----------
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a, eps=1e-9):
    l = length(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > eps else (0.0, 0.0, 0.0)
def lerp(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))

# ---------- matrices (rows) ----------
I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
def mmul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))
def mvec(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])
def tr(m): return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))
def cols(x, y, z):
    """Matrix whose columns are the axes x, y, z (Godot Basis(x_axis, y_axis, z_axis))."""
    return ((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2]))
def col(m, i): return (m[0][i], m[1][i], m[2][i])

def rx(a):
    c, s = math.cos(a), math.sin(a)
    return ((1, 0, 0), (0, c, -s), (0, s, c))
def ry(a):
    c, s = math.cos(a), math.sin(a)
    return ((c, 0, s), (0, 1, 0), (-s, 0, c))
def rz(a):
    c, s = math.cos(a), math.sin(a)
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))

def eul(v):
    """Rig.eul: degrees (x, y, z) -> Basis, YXZ order."""
    return mmul(mmul(ry(v[1] * D2R), rx(v[0] * D2R)), rz(v[2] * D2R))

def get_euler(m):
    """Basis.get_euler() (YXZ) -> degrees (x, y, z)."""
    m12 = m[1][2]
    if m12 < 1.0:
        if m12 > -1.0:
            x = math.asin(-m12)
            y = math.atan2(m[0][2], m[2][2])
            z = math.atan2(m[1][0], m[1][1])
        else:
            x = math.pi * 0.5
            y = math.atan2(m[0][1], m[0][0])
            z = 0.0
    else:
        x = -math.pi * 0.5
        y = -math.atan2(m[0][1], m[0][0])
        z = 0.0
    return (x * R2D, y * R2D, z * R2D)

def rotvec_of(m):
    """Axis*angle (radians) of a rotation matrix."""
    c = max(-1.0, min(1.0, (m[0][0] + m[1][1] + m[2][2] - 1.0) * 0.5))
    a = math.acos(c)
    if a < 1e-9: return (0.0, 0.0, 0.0)
    if math.pi - a < 1e-4:
        # near 180: use the diagonal
        xx = math.sqrt(max(0.0, (m[0][0] - c) / (1 - c)))
        yy = math.sqrt(max(0.0, (m[1][1] - c) / (1 - c)))
        zz = math.sqrt(max(0.0, (m[2][2] - c) / (1 - c)))
        if xx >= yy and xx >= zz:
            yy = math.copysign(yy, m[0][1] + m[1][0]) if xx > 0 else yy
            zz = math.copysign(zz, m[0][2] + m[2][0]) if xx > 0 else zz
        elif yy >= zz:
            xx = math.copysign(xx, m[0][1] + m[1][0]); zz = math.copysign(zz, m[1][2] + m[2][1])
        else:
            xx = math.copysign(xx, m[0][2] + m[2][0]); yy = math.copysign(yy, m[1][2] + m[2][1])
        return (xx * a, yy * a, zz * a)
    k = a / (2.0 * math.sin(a))
    return ((m[2][1] - m[1][2]) * k, (m[0][2] - m[2][0]) * k, (m[1][0] - m[0][1]) * k)

def axis_angle(axis, a):
    x, y, z = norm(axis)
    c, s = math.cos(a), math.sin(a); t = 1 - c
    return ((t * x * x + c, t * x * y - s * z, t * x * z + s * y),
            (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
            (t * x * z - s * y, t * y * z + s * x, t * z * z + c))

def orthonormalize(m):
    x = norm(col(m, 0)); z = norm(cross(x, col(m, 1)) if False else col(m, 2))
    y = norm(cross(z, x)); z = norm(cross(x, y))
    return cols(x, y, z)

def quat_of(m):
    t = m[0][0] + m[1][1] + m[2][2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        q = ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = (0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = ((m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s)
    l = math.sqrt(sum(x * x for x in q))
    return tuple(x / l for x in q)

def mat_of_quat(q):
    x, y, z, w = q
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
            (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
            (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))

def slerp_mat(a, b, t):
    qa, qb = quat_of(a), quat_of(b)
    d = sum(x * y for x, y in zip(qa, qb))
    if d < 0: qb = tuple(-x for x in qb); d = -d
    if d > 0.9995:
        q = tuple(x + (y - x) * t for x, y in zip(qa, qb))
    else:
        th = math.acos(d); s = math.sin(th)
        q = tuple((math.sin((1 - t) * th) * x + math.sin(t * th) * y) / s for x, y in zip(qa, qb))
    l = math.sqrt(sum(x * x for x in q))
    return mat_of_quat(tuple(x / l for x in q))

# ---------- the rig ----------
class Rig:
    """Port of rig.gd. pose dict values are tuples; angles in degrees."""
    def __init__(self, bones_path=BONES_JSON):
        self.bones = json.load(open(bones_path))
        n = len(self.bones)
        self.names = [b["name"] for b in self.bones]
        self.id = {nm: i for i, nm in enumerate(self.names)}
        self.par = [int(b["parent"]) for b in self.bones]
        self.rest_m = []
        self.rest_o = []
        for b in self.bones:
            m = b["basis"]
            self.rest_m.append(cols((m[0], m[1], m[2]), (m[3], m[4], m[5]), (m[6], m[7], m[8])))
            self.rest_o.append(tuple(b["pos"]))
        self.offs = []
        for i in range(n):
            p = self.par[i]
            if p < 0: self.offs.append(self.rest_o[i])
            else: self.offs.append(mvec(tr(self.rest_m[p]), sub(self.rest_o[i], self.rest_o[p])))
        self.g = [(I3, (0.0, 0.0, 0.0)) for _ in range(n)]

    def _child(self, name, b):
        i = self.id[name]; p = self.g[self.par[i]]
        self.g[i] = (mmul(p[0], b), add(mvec(p[0], self.offs[i]), p[1]))

    def limb(self, d, ref):
        yy = mul(norm(d), -1.0)
        z = sub(ref, mul(yy, dot(ref, yy)))
        z = norm(z) if length(z) > 1e-4 else norm(cross(yy, (1, 0, 0)))
        return cols(cross(yy, z), yy, z)

    def _two_bone(self, up, low, end, target, pole, sgn):
        iu, il, ie = self.id[up], self.id[low], self.id[end]
        pg = self.g[self.par[iu]]
        a = add(mvec(pg[0], self.offs[iu]), pg[1])
        l1 = length(self.offs[il]); l2 = length(self.offs[ie])
        d = sub(target, a)
        l = max(abs(l1 - l2) + 0.02, min(length(d), (l1 + l2) * 0.998))
        d = norm(d)
        ca = max(-1.0, min(1.0, (l1 * l1 + l * l - l2 * l2) / (2.0 * l1 * l)))
        pp = sub(pole, mul(d, dot(pole, d)))
        pp = norm(pp) if length(pp) > 1e-4 else (0, 1, 0)
        k = add(a, mul(add(mul(d, ca), mul(pp, math.sqrt(1.0 - ca * ca))), l1))
        e = add(a, mul(d, l))
        self.g[iu] = (self.limb(sub(k, a), mul(pp, sgn)), a)
        self.g[il] = (self.limb(sub(e, k), mul(pp, sgn)), k)
        self.g[ie] = (self.g[ie][0], e)

    def _arm_grip(self, s, sg, p):
        """Arm to a palm target in root space holding a shaft along `aim` (port of the grip branch of Rig._arm in rig.gd)."""
        tgt = p["grip_" + s]
        self._child("clav_" + s, eul((0, -sg * max(-8.0, min(18.0, tgt[2] * 26.0)), sg * max(-4.0, min(14.0, tgt[1] * 40.0)))))
        aim = norm(p.get("aim", (0.0, 0.0, 1.0)))
        fwd = (0.0, -0.6, 0.6)
        pole = p.get("pole_" + s, (sg * 0.7, -0.8, -0.5))
        il = self.id["la_" + s]; ih = self.id["hand_" + s]
        for _ in range(3):
            yy = mul(norm(sub(fwd, mul(aim, dot(fwd, aim)))), -1.0)
            hb = cols(cross(yy, aim), yy, aim)
            wrist = sub(tgt, mvec(hb, (-sg * 0.022, -0.088, 0.0)))
            self._two_bone("ua_" + s, "la_" + s, "hand_" + s, wrist, pole, -1.0)
            fwd = mul(col(self.g[il][0], 1), -1.0)
            self.g[ih] = (hb, self.g[ih][1])

    def solve(self, p):
        V0 = (0.0, 0.0, 0.0)
        self.g[0] = (eul(p.get("pelvis_rot", V0)), add(self.offs[0], p.get("pelvis", V0)))
        sp = p.get("spine", V0)
        self._child("spine1", eul(mul(sp, 0.28)))
        self._child("spine2", eul(mul(sp, 0.36)))
        self._child("chest", eul(mul(sp, 0.36)))
        hd = p.get("head", V0)
        self._child("neck", eul(mul(hd, 0.4)))
        self._child("head", eul(mul(hd, 0.6)))
        for s in ("l", "r"):
            sg = 1.0 if s == "l" else -1.0
            if ("grip_" + s) in p:
                self._arm_grip(s, sg, p)
            else:
                ua = p.get("ua_" + s, V0)
                rise = max(0.0, min(1.0, (-ua[0] - 70.0) / 110.0))
                self._child("clav_" + s, eul((0, -sg * rise * 6.0, sg * rise * 24.0)))
                self._child("ua_" + s, eul(ua))
                self._child("la_" + s, eul(p.get("la_" + s, V0)))
                self._child("hand_" + s, eul(p.get("hand_" + s, V0)))
            if ("foot_" + s) in p:
                pel = self.g[0][0]
                self._two_bone("ul_" + s, "ll_" + s, "foot_" + s, p["foot_" + s], mvec(pel, (sg * 0.16, 0, 1)), 1.0)
                fr = p.get("foot_rot_" + s, V0)
                self.g[self.id["foot_" + s]] = (eul((fr[0], fr[1] + sg * 9.0, fr[2])), self.g[self.id["foot_" + s]][1])
            else:
                self._child("ul_" + s, eul(p.get("ul_" + s, V0)))
                self._child("ll_" + s, eul(p.get("ll_" + s, V0)))
                self._child("foot_" + s, I3)
                i = self.id["foot_" + s]
                e = get_euler(self.g[i][0])
                ff = p.get("foot_follow", 0.25)
                self.g[i] = (eul((e[0] * ff, e[1], e[2] * 0.2)), self.g[i][1])
            self._child("toe_" + s, eul(p.get("toe_" + s, V0)))
        return self.g

    def pos(self, name): return self.g[self.id[name]][1]
    def basis(self, name): return self.g[self.id[name]][0]

_RIG = None
def rig():
    global _RIG
    if _RIG is None: _RIG = Rig()
    return _RIG

def pose_at(clip, k, grips=True):
    """Pose dict (for Rig.solve) from a motion json at frame k. Polearm clips (key `ik`) put both palms on the shaft: the arms
    are then solved from the grips like the game does (grips=False: use the stored arm joints)."""
    p = {}
    ik = clip.get("ik")
    if grips and ik:
        p["grip_r"] = tuple(ik["grip_r"][k]); p["grip_l"] = tuple(ik["grip_l"][k]); p["aim"] = tuple(ik["aim"][k])
    for name, arr in clip["j"].items(): p[name] = tuple(arr[k])
    p["pelvis"] = tuple(clip["pelvis"][k])
    if clip.get("foot_l") and clip.get("feet_ik", True):
        for s in ("l", "r"):
            p["foot_" + s] = tuple(clip["foot_" + s][k]); p["foot_rot_" + s] = tuple(clip["foot_rot_" + s][k])
    return p
