"""Back and weapon extras (rigid meshes on chest / spine / pelvis bones): quiver_back, quiver_hip, bow_back, sheath, sheath_pair, back_flag,
war_drum_back, pelt, banner_frame, oil_cask_back, flying_knives_back, chain_coil, chain_bandolier.

Conventions: Blender axes (+X wearer's left, -Y front, +Z up).  Back items sit at least 5 cm behind the body surface (armor clearance).
All sizes in metres of the reference male (heights through c.Z).  Items skinned to `chest` (high back) or blended chest..pelvis (straps);
hip items to `pelvis`.  Budget: below 4000 triangles each.
"""
import math
import os
import numpy as np
from mathutils import Vector as _V
from . import style
from . import extras_lib as X
from ..core import hexc, IDX, BONES
from ..geo import ss

def V(*a):
    return _V(a if len(a) != 1 else a[0])


ARM_CLEAR = .05          # distance between the body mesh and a strap (armor sits about 3 cm on the body)


# ---------------------------------------------------------------------------------------------------------------- helpers
def col(c, o, key, default, *alts):
    for k in (key,) + alts:
        if o.get(k) is not None and not isinstance(o.get(k), (dict, list, bool)): return c.color(o[k], default)
    return default


def mat(c, name, preset, tint=None, **kw):
    return c.use("eb_" + name, preset, tint=(hexc(tint) if isinstance(tint, str) else tint), **kw)


def yback(c, x, z):
    """y of the body surface behind (x, z)."""
    h = c.T_all.ray_cast(V(x, .8, z), V(0, -1, 0), 1.2); return h[0].y if h[0] else .14


def yfront(c, x, z):
    h = c.T_all.ray_cast(V(x, -.8, z), V(0, 1, 0), 1.2); return h[0].y if h[0] else -.1


def wchain(c):
    """Strap weights: pelvis at the hip, chest at the shoulder."""
    return X.Wh(c, [(c.Z(.95), "pelvis"), (c.Z(1.1), "spine1"), (c.Z(1.25), "spine2"), (c.Z(1.4), "chest")])


def baldric_pts(c, side="l", z_hip=.97, off=ARM_CLEAR, x_sh=.10, hip_t=1.25):
    """Closed loop of a strap over the `side` shoulder, down the front to the opposite hip and back up the back.  Returns (points, ups)."""
    sg = 1 if side == "l" else -1; xs = sg * x_sh; zc = c.Z(1.40)
    yb, yf = yback(c, xs, zc), yfront(c, xs, zc); o = V(xs, (yb + yf) / 2, zc)
    A, Aup = [], []
    for phi in np.linspace(math.radians(-18), math.radians(198), 16):
        d = V(0, math.cos(phi), math.sin(phi)); h = c.T_all.ray_cast(o, d, .5); r = (h[0] - o).length if h[0] else .12
        A.append(o + d * (r + off)); Aup.append(d)
    a0, a1 = A[0], A[-1]
    cyz = lambda z: c.cy(z)
    t_end = math.atan2(a1.x, cyz(a1.z) - a1.y); t_start = math.atan2(a0.x, cyz(a0.z) - a0.y)
    B, C = [], []
    for s in np.linspace(0, 1, 10)[1:]:
        z = a1.z + (c.Z(z_hip) - a1.z) * s if False else a1.z + (z_hip - a1.z) * s
        t = t_end + (-sg * hip_t - t_end) * ss(0, 1, s) * .6 + (-sg * hip_t - t_end) * s * .4
        B.append(c.torso_point(z, t, off))
    t_back = t_start - sg * 2 * math.pi
    for s in np.linspace(0, 1, 12)[:-1]:
        z = z_hip + (a0.z - z_hip) * s; t = -sg * hip_t + (t_back + sg * hip_t) * s
        C.append(c.torso_point(z, t, off))
    pts = C + A + B
    ups = [V(p.x, p.y - c.cy(p.z), 0).normalized() for p in C] + Aup + [V(p.x, p.y - c.cy(p.z), 0).normalized() for p in B]
    return pts, ups


def strap(c, pts, ups, width, thick, m, w):
    X.band(c, pts, width, thick, m, w, up=ups, ref=lambda p: V(0, .0, 1.25))


def waist_belt(c, z=.97, width=.045, m=None, w=None, off=.04):
    pts = [c.torso_point(c.Z(z), t, off) for t in np.linspace(-math.pi, math.pi, 28)]
    X.band(c, pts, width, .008, m, w, ref=lambda p: V(0, c.cy(p.z), p.z))


def blade_sweep(c, a, b, hw0, hw1, thick, m, w, nrm, n=6, tip=.35):
    """Flat leaf blade from a to b: width hw0..hw1 along `nrm`-perpendicular; closed lens section."""
    a = V(a); b = V(b); ax = (b - a).normalized(); sp = [a + (b - a) * (i / n) for i in range(n + 1)]; secs = []
    for i in range(n + 1):
        k = i / n; hw = (hw0 + (hw1 - hw0) * k) * (1 - ss(1 - tip, 1, k) ** 1.5 * .98) + .0006; t = thick * (1 - .6 * k) * (1 - ss(1 - tip, 1, k) * .9) + .0003
        secs.append([(0, -hw), (t, -hw * .35), (t * .6, 0), (t, hw * .35), (0, hw), (-t, hw * .35), (-t * .6, 0), (-t, -hw * .35), (0, -hw)])
    c.b.sweep(sp, secs, m, w, up=[nrm] * (n + 1), ref=(lambda p, mid=(a + b) / 2: mid))


# ---------------------------------------------------------------------------------------------------------------- quivers
def _quiver(c, o, base, top, r, narrows, leather, w, fletch, shaft, trim_c=None):
    b = c.b; base = V(base); top = V(top); ax = (top - base).normalized(); side = ax.orthogonal().normalized(); fwd = ax.cross(side)
    lm = mat(c, "quiver_leather", "leather_dark", leather); bm = mat(c, "quiver_bronze", "bronze"); wm = mat(c, "arrow_shaft", "wood_light")
    fm = mat(c, "fletch", "feather_crane", fletch)
    # body (tapered tube, closed at the bottom) + bronze mouth ring + bottom cap + two leather bands with studs
    rows = 4; path = [base + (top - base) * (i / rows) for i in range(rows + 1)]; rad = [r * (.78 + .22 * i / rows) * (1 + .05 * math.sin(math.pi * i / rows)) for i in range(rows + 1)]
    b.tube(path, rad, lm, w, 12, up=[side] * len(path))
    b.cap_fan([base + (side * math.cos(q) + fwd * math.sin(q)) * rad[0] for q in np.linspace(0, 2 * math.pi, 12, endpoint=False)], base, w, bm, ref=top)
    X.ring(c, top, ax, r * 1.0, .007, bm, w, 16, 5); X.ring(c, base + ax * .03, ax, r * .8, .006, bm, w, 14, 5)
    for k in (.35, .65):
        p = base + (top - base) * k; X.ring(c, p, ax, r * (.78 + .22 * k) + .004, .005, mat(c, "quiver_band", "leather_black"), w, 14, 4)
    # decorative studs on the front
    for k in (.2, .5, .8):
        p = base + (top - base) * k + fwd * (r * (.78 + .22 * k) + .004); X.ball(c, p, .006, bm, w, 6)
    # arrows
    rng = np.random.default_rng(5)
    for i in range(narrows):
        ang = i * 2.4 + .5; rr = r * .45 * math.sqrt((i + .5) / max(narrows, 1)); off = side * math.cos(ang) * rr + fwd * math.sin(ang) * rr
        tilt = (side * math.cos(ang) + fwd * math.sin(ang)) * .09 * (rr / r + .3); d = (ax + tilt).normalized()
        L = .16 + .07 * rng.random(); p0 = top + off - ax * .06; p1 = top + off + d * L
        b.tube([p0, p1], .0042, wm, w, 5)
        X.ball(c, p1, .0055, wm, w, 5)
        for k in range(3):
            q = ang + k * 2.094; rd = (side * math.cos(q) + fwd * math.sin(q))
            X.card(c, p1 - d * .095, d * .082, rd * .024, fm, w)
    return ax


@style("extras", "quiver_back", doc="Leather quiver on the back with bronze mouth ring and bands, arrows with feather fletching sticking out over the right shoulder, strap over the left shoulder across the chest.",
       options={"color": "leather hex", "count": "number of arrows (7)", "fletching": "feather hex", "side": "right|left shoulder the arrows rise over (right)", "length": "m (0.55)", "strap": "bool (true)"})
def quiver_back(c, o):
    sg = -1 if o.get("side", "right") == "right" else 1; L = float(o.get("length", .55)); r = .056
    leather = col(c, o, "color", "#5a3a22", "leather"); fl = col(c, o, "fletching", "#f1ede2")
    z0 = c.Z(1.0); z1 = z0 + L * .93; x0 = -sg * .06; x1 = sg * .085
    yb = max(yback(c, x1, z1), yback(c, x0, z0)) + ARM_CLEAR + r
    base = V(x0, yback(c, x0, z0) + ARM_CLEAR + r + .0, z0); top = V(x1, yb + .015, z1)
    w = X.Wh(c, [(c.Z(1.0), "spine1"), (c.Z(1.25), "spine2"), (c.Z(1.45), "chest")])
    _quiver(c, o, base, top, r, int(o.get("count", 7)), leather, w, fl, None)
    if o.get("strap", True):
        pts, ups = baldric_pts(c, "l" if sg < 0 else "r"); strap(c, pts, ups, .04, .008, mat(c, "strap", "leather_dark", leather), wchain(c))
    c.socket("quiver_top", top, "chest", (top - base))


@style("extras", "quiver_hip", doc="Small leather quiver hanging at the right hip from the belt, tilted forward, arrows with fletching.",
       options={"color": "leather hex", "count": "number of arrows (5)", "fletching": "feather hex", "side": "right|left (right)"})
def quiver_hip(c, o):
    sg = -1 if o.get("side", "right") == "right" else 1
    leather = col(c, o, "color", "#5a3a22", "leather"); fl = col(c, o, "fletching", "#f1ede2"); r = .05
    zh = c.Z(.98); p = c.torso_point(zh, sg * math.pi / 2 + sg * .35, .075)
    base = p + V(sg * .035, .22, -.44); top = p + V(-sg * .02, -.15, .12)
    w = X.W(c, "pelvis")
    _quiver(c, o, base, top, r, int(o.get("count", 5)), leather, w, fl, None)
    waist_belt(c, .98, .04, mat(c, "strap", "leather_dark", leather), w)
    for k in (.3, .75):
        q = base + (top - base) * k; a = c.torso_point(zh, sg * math.pi / 2, .045)
        c.b.tube([a, q + (V(sg * .04, 0, 0))], .006, mat(c, "strap", "leather_dark", leather), w, 5)


# ---------------------------------------------------------------------------------------------------------------- bow
@style("extras", "bow_back", doc="Recurve bow carried diagonally on the back, upper limb above the left shoulder, string, grip wrap and bone tips; optional small quiver.",
       options={"color": "bow hex (#4a3828)", "string": "string hex", "quiver": "small|true|false: small quiver low on the back", "length": "m (1.3)", "diagonal": "left_shoulder (default) | right_shoulder", "upper_limb_above_shoulder": "bool"})
def bow_back(c, o):
    left = "right" not in str(o.get("diagonal", "left_shoulder")); sg = 1 if left else -1
    L = float(o.get("length", 1.3)); bc = col(c, o, "color", "#4a3828"); sc = col(c, o, "string", "#d8cfb4")
    bw = mat(c, "bow", "wood_dark", None); bl = mat(c, "bow_lac", "lacquer_plain", bc); gm = mat(c, "bow_grip", "leather_dark", "#2a1c12"); bone = mat(c, "bow_bone", "bone_horn")
    sm = mat(c, "bow_string", "cord", sc); w = X.Wh(c, [(c.Z(1.0), "spine2"), (c.Z(1.3), "chest")])
    zc = c.Z(1.28); d = V(sg * .46, 0, .89).normalized(); n = 21; yg = yback(c, 0, zc) + ARM_CLEAR + .075
    path = []; rad = []
    for i in range(n):
        s = -1 + 2 * i / (n - 1); k = abs(s)
        y = yg + .07 * k ** 2 - (.20 * (max(0, k - .78) / .22) ** 2 if k > .78 else 0)
        path.append(V(0, y, zc) + d * s * L / 2 + V(0, 0, 0)); rad.append(.019 * (1 - .55 * k ** 1.2) + .006 + (.006 if k < .07 else 0))
    side = V(0, 1, 0); b = c.b
    b.tube(path, rad, bl, w, 8, flat=(1.0, .62), up=[V(0, 1, 0)] * n)
    cyl_ = lambda a_, b_, r_, m_: X.cyl(c, a_, b_, r_, r_, m_, w, 8)
    ctr = path[n // 2]; X.cyl(c, ctr - d * .085, ctr + d * .085, .0185, .0185, gm, w, 10)
    for e in (path[0], path[-1]): X.ball(c, e, .0105, bone, w, 7)
    # string from tip to tip (slightly toward the body)
    ys = V(0, -.012, 0); b.tube([path[0] + ys, (path[0] + path[-1]) / 2 + ys * .5 + V(0, -.012, 0), path[-1] + ys], .0016, sm, w, 4)
    c.socket("bow_back_grip", ctr, "chest", d)
    if o.get("quiver"):
        z0 = c.Z(.86); z1 = c.Z(1.2); r = .044
        base = V(-sg * .10, yback(c, -sg * .10, z0) + ARM_CLEAR + r + .02, z0); top = V(-sg * .02, yback(c, 0, z1) + ARM_CLEAR + r + .06, z1)
        _quiver(c, o, base, top, r, 5, bc if False else "#3a2a1c", w, "#e8e2d0", None)
    pts, ups = baldric_pts(c, "r" if left else "l", hip_t=1.1); strap(c, pts, ups, .028, .006, mat(c, "bow_strap", "leather_dark", "#3a2a1c"), wchain(c))


# ---------------------------------------------------------------------------------------------------------------- swords
def _sword(c, hilt, tip, flat_dir, lac, metal, cord, w, tassel=None, jewels=False, pine=False):
    """Scabbard + hilt from `hilt` (pommel end) to `tip`.  flat_dir: direction of the scabbard's thin side."""
    b = c.b; hilt = V(hilt); tip = V(tip); ax = (tip - hilt).normalized(); L = (tip - hilt).length
    fd = (V(flat_dir) - ax * V(flat_dir).dot(ax)).normalized(); wd = ax.cross(fd)
    lm = mat(c, "scab", "lacquer_plain", lac); mm = mat(c, "scab_metal", "bronze" if False else "trim", metal); cm = mat(c, "sword_cord", "cord", cord)
    grip_len = .19
    # pommel, grip, guard
    X.ball(c, hilt, .021, mm, w, 8, sy=.7, axis=ax)
    X.cyl(c, hilt + ax * .008, hilt + ax * grip_len, .0155, .0145, cm, w, 8, rows=3, bulge=.05)
    b.lathe([(.0, 0), (.034, 0), (.036, .0035), (.034, .007), (.0, .007)], hilt + ax * grip_len, ax, fd, mm, w, seg=16, sx=1.15)
    s0 = hilt + ax * (grip_len + .008); n = 9; path = []; rad = []
    for i in range(n):
        k = i / (n - 1); path.append(s0 + (tip - s0) * k); rad.append(.0255 * (1 - .32 * k) + .002)
    b.tube(path, rad, lm, w, 10, flat=(.62, 1.0), up=[fd] * n)
    # end caps: locket at the mouth, chape at the tip, two bands
    X.cyl(c, s0, s0 + ax * .06, .0275, .0275, mm, w, 10, caps=False)
    for k in (.38, .72): X.cyl(c, path[int(k * (n - 1))] - ax * .008, path[int(k * (n - 1))] + ax * .008, rad[int(k * (n - 1))] + .003, rad[int(k * (n - 1))] + .003, mm, w, 10, caps=False)
    X.cyl(c, tip - ax * .075, tip + ax * .006, .0185, .004, mm, w, 8, caps=False)
    X.ball(c, tip + ax * .006, .0045, mm, w, 5)
    if jewels:
        jm = mat(c, "jewel", "lacquer_red", "#b01018")
        for k in np.linspace(.18, .86, 6):
            p = path[int(k * (n - 1))] + (path[min(int(k * (n - 1)) + 1, n - 1)] - path[int(k * (n - 1))]) * ((k * (n - 1)) % 1)
            X.ball(c, p + fd * (rad[int(k * (n - 1))] * .62 + .002), .0085 if int(k * 10) % 2 else .0065, jm if int(k * 10) % 2 else mm, w, 6)
    if pine:
        pm = mat(c, "pine", "trim", metal)
        for k in np.linspace(.22, .85, 5):
            i_ = int(k * (n - 1)); p = path[i_] + fd * (rad[i_] * .62 + .0015)
            for a_ in (-.6, 0, .6):          # three needles of a pine spray
                q = p + wd * a_ * .012 + ax * .012 * (1 - abs(a_) * .4)
                b.tube([p, q], .0017, pm, w, 4)
    if tassel:
        tm = mat(c, "sword_tassel", "tassel", tassel); a0 = hilt + ax * (grip_len - .02) + fd * .02
        pts = [a0, a0 + fd * .035 + V(0, 0, -.03), a0 + fd * .04 + V(0, 0, -.09)]
        b.tube(pts, .0028, cm, w, 4)
        X.ball(c, pts[-1], .009, tm, w, 6)
        b.lathe([(.0, 0), (.011, -.015), (.014, -.06), (.007, -.085), (.0, -.09)], pts[-1], V(0, 0, 1), V(1, 0, 0), tm, w, seg=10)
    return ax


def _hip_sword(c, o, side, lac, metal, cord, tassel, length, jewels=False, pine=False, w=None):
    sg = 1 if side == "l" else -1; zh = c.Z(.98)
    a = c.torso_point(zh, sg * math.pi / 2 + sg * .30, .085)
    hilt = a + V(sg * .03, -.15, .12 * length)
    tip = a + V(sg * .06, .24, -length + .08)
    w = w or X.W(c, "pelvis")
    ax = _sword(c, hilt, tip, V(sg, 0, 0), lac, metal, cord, w, tassel, jewels, pine)
    # frog: two leather straps from the belt to the scabbard
    lm = mat(c, "strap", "leather_dark", "#3a2a1c")
    for k in (.30, .50):
        p = hilt + ax * (length * k + .18)
        b0 = c.torso_point(zh + .015, sg * math.pi / 2 + sg * (.18 + k * .3), .045)
        c.b.tube([b0, (b0 + p) / 2 + V(sg * .03, 0, -.01), p + V(sg * .004, 0, 0)], .006, lm, w, 5)
    return hilt, tip, ax


@style("extras", "sheath", doc="Sword or saber scabbard (lacquer, bronze mouth, chape and bands) with a wrapped grip, guard and tassel, at the left hip, right hip or across the back (adds sockets hip_sheath / back_mount).",
       options={"at": "hip_l | hip_r | back (hip_l)", "length": "scabbard+hilt m (0.95)", "color": "lacquer hex (#1c1816)", "metal": "fittings hex", "cord": "grip wrap hex", "tassel": "tassel hex (#8c1c2b) or false"})
def sheath(c, o):
    at = str(o.get("at", o.get("side", "hip_l"))); at = {"left": "hip_l", "left_hip": "hip_l", "right": "hip_r", "right_hip": "hip_r", "hip": "hip_l"}.get(at, at)
    L = float(o.get("length", .95)); lac = col(c, o, "color", "#1c1816"); metal = col(c, o, "metal", c.palette.get("trim", "#c8923a")); cord = col(c, o, "cord", "#2a2420")
    tas = o.get("tassel", "#8c1c2b"); tas = None if tas is False else c.color(tas, "#8c1c2b")
    if at == "back":
        zc = c.Z(1.22); yg = yback(c, 0, zc) + ARM_CLEAR + .06; w = X.Wh(c, [(c.Z(1.0), "spine2"), (c.Z(1.3), "chest")])
        hilt = V(-.15, yg + .04, c.Z(1.66)); tip = V(.17, yg - .0, c.Z(1.66) - L * .93); tip.y = yg + .02
        ax = _sword(c, hilt, tip, V(0, 1, 0), lac, metal, cord, w, tas)
        pts, ups = baldric_pts(c, "l", hip_t=1.1); strap(c, pts, ups, .03, .007, mat(c, "strap", "leather_dark", "#3a2a1c"), wchain(c))
        c.socket("back_mount", (hilt + tip) / 2, "chest", ax)
    else:
        hilt, tip, ax = _hip_sword(c, o, "l" if at == "hip_l" else "r", lac, metal, cord, tas, L)
        c.socket("hip_sheath", hilt, "pelvis", ax)


@style("extras", "sheath_pair", doc="Two sheathed swords at the hips, pine-pattern gold fittings and jeweled scabbards (Meng Huo), tassel cords.",
       options={"color": "lacquer hex (#2a1410)", "metal": "fittings hex (#c9a13a)", "tassel": "hex", "length": "m (0.92)", "count": "2"})
def sheath_pair(c, o):
    lac = col(c, o, "color", "#2a1410"); metal = col(c, o, "metal", "#c9a13a"); cord = col(c, o, "cord", "#5a1810"); tas = col(c, o, "tassel", "#a8261f"); L = float(o.get("length", .92))
    for s in ("l", "r"):
        hilt, tip, ax = _hip_sword(c, o, s, lac, metal, cord, tas, L, jewels=True, pine=True)
        c.socket("hip_sheath_" + s, hilt, "pelvis", ax)
    waist_belt(c, .98, .05, mat(c, "strap", "leather_dark", "#3a2a1c"), X.W(c, "pelvis"))


# ---------------------------------------------------------------------------------------------------------------- flags
FONTS = ["/System/Library/Fonts/Hiragino Sans GB.ttc", "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc", "/System/Library/Fonts/Songti.ttc"]


def glyph_tris(ch):
    """Triangulated outline of one character: returns (verts [(x, y)] normalised to height 1 and centred, tris) or None when no font works."""
    try:
        import bpy
        font = None
        for f in FONTS:
            if os.path.exists(f):
                try: font = bpy.data.fonts.load(f); break
                except Exception: font = None
        if font is None: return None
        cu = bpy.data.curves.new("eb_glyph", "FONT"); cu.body = ch; cu.font = font; cu.resolution_u = 3; cu.align_x = "CENTER"; cu.align_y = "CENTER"
        ob = bpy.data.objects.new("eb_glyph", cu); bpy.context.collection.objects.link(ob); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
        me.calc_loop_triangles(); vs = [(v.co.x, v.co.y) for v in me.vertices]; ts = [tuple(t.vertices) for t in me.loop_triangles]
        ev.to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
        if not ts: return None
        xs = [p[0] for p in vs]; ys = [p[1] for p in vs]; cx = (min(xs) + max(xs)) / 2; cy_ = (min(ys) + max(ys)) / 2; s = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
        return [((x - cx) / s, (y - cy_) / s) for x, y in vs], ts
    except Exception as e:
        print("WARN back_flag glyph failed:", e); return None


def _glyph_panel(c, ch, ctr, right, up, size, m, w, lift=.003, nrm=None):
    """Glyph as flat triangles (2D x -> `right`, y -> `up`) on a panel at ctr, raised by `lift` along nrm."""
    g = glyph_tris(ch)
    if g is None: return False
    vs, ts = g
    if len(ts) > 1800: return True
    nrm = nrm or right.cross(up).normalized(); P = [ctr + right * x * size + up * y * size + nrm * lift for x, y in vs]
    fuv = [[(vs[i][0] + .5, vs[i][1] + .5) for i in t] for t in ts]
    c.b.push_faces(P, [list(t) for t in ts], [w(p, 0, i) for i, p in enumerate(P)], fuv, fuv, m)
    return True


def _emblem(c, ctr, nrm, up, size, m, w):
    """Fallback emblem (no font): a disc with a ring."""
    X.cyl(c, ctr, ctr + nrm * .004, size * .3, size * .3, m, w, 20); X.ring(c, ctr + nrm * .002, nrm, size * .4, size * .02, m, w, 24, 4)


def _flag_panel(c, base_top, right, down, wid, hei, notch, m, trimm, w, text=None, glyphm=None, glyph_size=.6, droop=0.0):
    """Flag cloth hanging from `base_top` (its top-left corner, `right` along the top edge, `down` along the hoist) with a swallow-tail notch; trim edge; glyph on the visible (+Y) face."""
    b = c.b; P = []
    ncol = 6; nrow = 8
    # grid with a swallow-tail hem and a gentle wave
    rows = []
    for i in range(nrow + 1):
        r = []
        for j in range(ncol + 1):
            u = j / ncol; v = i / nrow; hem = notch * (1 - abs(2 * u - 1)) if notch else 0
            h = hei - hem * 0 ; vv = v * (hei - notch * (1 - abs(2 * u - 1)) if notch else hei)
            wave = .012 * math.sin(v * 5 + u * 3) * v
            r.append(base_top + right * u * wid + down * vv + V(0, 1, 0) * wave)
        rows.append(r)
    b.grid(rows, b.metric(rows), w, m, ref=lambda p: V(0, -3, p.z))        # outward = toward +Y (the viewer behind)
    b.grid([r[::-1] for r in rows][::-1] if False else rows, b.metric(rows), w, m, ref=lambda p: V(0, 3, p.z))
    # trim: top and side edges
    b.tube([r[0] for r in rows], .0045, trimm, w, 4); b.tube(rows[0], .0045, trimm, w, 4); b.tube([r[-1] for r in rows], .0045, trimm, w, 4)
    if text:
        ctr = base_top + right * wid / 2 + down * hei * .42 + V(0, .003, 0)
        ok = _glyph_panel(c, text, ctr, right, -down, min(wid, hei) * glyph_size, glyphm, w, lift=.004, nrm=V(0, 1, 0))
        if not ok: _emblem(c, ctr, V(0, 1, 0), -down, min(wid, hei) * glyph_size, glyphm, w)


@style("extras", "back_flag", doc="One or two small banners on poles behind the shoulders, flag-colour cloth with gold trim and the hero's character `text` (one CJK glyph, from a macOS system font; falls back to a disc emblem).",
       options={"count": "1 | 2 (2)", "color": "cloth hex or flag preset (#a82a1c)", "text": "single CJK character", "height": "panel height m (0.42)", "width": "m (0.3)", "pole": "pole hex", "trim": "edge hex", "glyph": "glyph hex"})
def back_flag(c, o):
    n = int(o.get("count", 2)); hei = float(o.get("height", .42)); wid = float(o.get("width", .3)); text = o.get("text") or o.get("glyph_text")
    cc = col(c, o, "color", "#a82a1c", "flag"); pc = col(c, o, "pole", "#3a2616"); tc = col(c, o, "trim", c.palette.get("trim", "#c8923a")); gc = col(c, o, "glyph", "#e8c860")
    fm = mat(c, "flag", "flag_cloth", cc); pm = mat(c, "flagpole", "wood_dark", None); tm = mat(c, "flagtrim", "trim", tc); gm = mat(c, "flag_glyph", "satin_gold", gc)
    bm = mat(c, "flag_bronze", "bronze"); lm = mat(c, "flag_strap", "leather_dark", "#3a2a1c")
    w = X.Wh(c, [(c.Z(1.0), "spine2"), (c.Z(1.3), "chest")]); ztop = c.Z(2.22)
    xs = [0.0] if n == 1 else [-.115, .115]
    for i, x0 in enumerate(xs):
        lean = 0 if n == 1 else (.14 if x0 > 0 else -.14)
        z0 = c.Z(.95); yb = yback(c, x0, z0) + ARM_CLEAR + .02
        p0 = V(x0, yb, z0); p1 = V(x0 + lean * (ztop - z0), yb + .02, ztop)
        X.cyl(c, p0, p1, .011, .008, pm, w, 8)
        X.ball(c, p1, .016, bm, w, 8); X.cyl(c, p1, p1 + V(lean * .12, 0, .13), .01, .001, bm, w, 8)
        # flag hanging under the top, panel plane facing the viewer behind
        top_c = p1 - V(0, 0, .035); tl = top_c - V(wid / 2 - lean * .02, 0, 0) + V(0, .02, 0)
        _flag_panel(c, V(tl.x + wid, tl.y, tl.z), V(-1, 0, 0), V(0, 0, -1), wid, hei, .05, fm, tm, w, text=text, glyphm=gm)
        # crossbar at the top of the cloth
        X.cyl(c, V(tl.x + wid + .012, tl.y, tl.z + .004), V(tl.x - .012, tl.y, tl.z + .004), .0065, .0065, pm, w, 6)
        # pole holders at the back
        for zz in (1.0, 1.28):
            zq = c.Z(zz); yq = yback(c, x0, zq) + ARM_CLEAR - .005; pole_at = p0 + (p1 - p0) * ((zq - z0) / (ztop - z0))
            X.ring(c, pole_at, V(0, 0, 1), .017, .004, lm, w, 10, 4); X.cyl(c, pole_at, V(x0, yq, zq), .006, .006, lm, w, 5, caps=False)
    pts, ups = baldric_pts(c, "l", hip_t=1.0); strap(c, pts, ups, .035, .008, lm, wchain(c))


# ---------------------------------------------------------------------------------------------------------------- drum
@style("extras", "war_drum_back", doc="War drum carried on the back: red lacquer barrel with studded rims, hide heads, two shoulder straps and crossed sticks.",
       options={"color": "lacquer hex (#9a2018)", "size": "drum diameter m (0.40)", "stick": "bool (true)", "metal": "rivet hex"})
def war_drum_back(c, o):
    R = float(o.get("size", .40)) / 2; T = .15; lac = col(c, o, "color", "#9a2018"); metal = col(c, o, "metal", c.palette.get("trim", "#c8923a"))
    lm = mat(c, "drum_lac", "lacquer_red", lac); hm = mat(c, "drum_hide", "hemp_coarse", "#e0cfa4"); mm = mat(c, "drum_stud", "trim", metal); sm = mat(c, "drum_strap", "leather_dark", "#3a2a1c")
    zc = c.Z(1.22); yc = yback(c, 0, zc) + ARM_CLEAR + .02 + T / 2 + .03; ctr = V(0, yc, zc); ax = V(0, 1, 0); w = X.W(c, "chest")
    b = c.b
    # barrel (bulging) + two hide heads + rim rings + studs
    prof = [(R * .96, -T / 2), (R * 1.0, -T * .35), (R * 1.07, 0), (R * 1.0, T * .35), (R * .96, T / 2)]
    b.lathe(prof, ctr, ax, V(1, 0, 0), lm, w, seg=28)
    for s in (-1, 1):
        b.lathe([(R * .96, s * T / 2), (R * .9, s * (T / 2 + .006)), (.0005, s * (T / 2 + .012))], ctr, ax, V(1, 0, 0), hm, w, seg=28)
        X.ring(c, ctr + ax * s * T / 2, ax, R * .955, .007, mm, w, 28, 5)
        for k in range(14):
            a = k / 14 * 2 * math.pi; b.lathe([(.0075, 0), (.005, .004), (.0006, .0065)], ctr + ax * s * (T / 2 + .006) + V(math.cos(a) * R * .88, 0, math.sin(a) * R * .88), ax * s, V(1, 0, 0), mm, w, seg=5)
    for sgn in (-1, 1): X.cyl(c, ctr + V(sgn * R * .0, 0, -R * 1.06), ctr + V(sgn * R * 0, 0, R * 1.06), .001, .001, lm, w, 3) if False else None
    # lugs (rope tension) and the carrying rings
    X.ring(c, ctr + V(0, T * .0, R * 1.07), V(1, 0, 0), .02, .004, mm, w, 12, 4)
    # shoulder straps: two bands from the drum rim over each shoulder, down the chest and round to the drum's lower rim
    wc = wchain(c)
    for sg in (1, -1):
        pts, ups = baldric_pts(c, "l" if sg > 0 else "r", z_hip=.99, x_sh=.105, hip_t=.2)
        strap(c, pts, ups, .038, .008, sm, wc)
    if o.get("stick", True):
        for sg in (-1, 1):
            a = ctr + V(sg * R * .15, T / 2 + .03, -R * .55); bq = ctr + V(-sg * R * .55, T / 2 + .03, R * 1.1)
            X.cyl(c, a, bq, .009, .0065, mat(c, "stick", "wood_mid"), w, 6); X.ball(c, bq, .011, mat(c, "stick", "wood_mid"), w, 6)
    c.socket("back_drum", ctr, "chest", ax)


# ---------------------------------------------------------------------------------------------------------------- pelt
@style("extras", "pelt", doc="Animal pelt (tiger, bear, leopard, wolf) hanging from the shoulders down the back with four paws, ragged hem and tail, or as an apron at the hip; fur texture presets.",
       options={"kind": "tiger | bear | leopard | wolf (tiger)", "at": "back | hip (back)", "side": "left | right: hip side (right)", "length": "m (0.85 back, 0.5 hip)", "tint": "hex multiplier for fur"})
def pelt(c, o):
    kind = str(o.get("kind", o.get("animal", "tiger"))); at = str(o.get("at", "back")); fm = mat(c, "pelt_fur", "fur_" + kind if kind in ("tiger", "bear", "leopard", "wolf") else "fur_tiger")
    lm = mat(c, "pelt_leather", "leather_dark", "#3a2a1c"); w = X.Wh(c, [(c.Z(.8), "spine1"), (c.Z(1.3), "spine2"), (c.Z(1.45), "chest")]); b = c.b
    if at == "hip":
        sg = -1 if o.get("side", "right") == "right" else 1; wp = X.W(c, "pelvis"); L = float(o.get("length", .62)); zt = c.Z(1.0)
        a = c.torso_point(zt, sg * math.pi / 2 + sg * .35, .06); rows = []
        for i in range(9):
            k = i / 8; r_ = []
            for j in range(7):
                u = j / 6 * 2 - 1; hw = .21 * (1 - .22 * k) + .02 * math.sin(k * 6 + j); hem = L * (1 - .22 * abs(u) ** 3) * (1 + .08 * math.sin(j * 2.3))
                ang = sg * math.pi / 2 + sg * (.35 + u * .55); q = c.torso_point(zt - k * hem, ang, .06 + .07 * k + .015 * math.sin(j * 1.7 + k * 4))
                r_.append(q)
            rows.append(r_)
        b.grid(rows, b.metric(rows), wp, fm, ref=lambda p: V(0, c.cy(p.z), p.z))
        b.tube(rows[0], .008, lm, wp, 5)
        for j in (0, 3, 6): X.ball(c, rows[-1][j] - V(0, 0, .012), .02, fm, wp, 6)         # paws
        return
    L = float(o.get("length", .85)); zt = c.Z(1.50); rows = []; NR = 14; NC = 11
    for i in range(NR + 1):
        k = i / NR; r_ = []
        for j in range(NC):
            u = j / (NC - 1) * 2 - 1
            hw = (.13 + .17 * ss(0, .22, k) - .05 * ss(.3, .55, k) + .08 * ss(.55, .85, k)) * (1 + .03 * math.sin(k * 14 + 1))
            bump = .06 * (math.exp(-((abs(u) - .85) * 5) ** 2)) * ss(.75, 1, k)          # hind paws
            hem = L * (1 + .10 * math.exp(-((abs(u) - .85) * 4) ** 2) - .12 * math.exp(-(u * 3) ** 2) + .02 * math.sin(j * 3.7))
            x = u * hw; z = zt - k * hem - (0 if k < 1 else 0)
            y = yback(c, max(-.1, min(.1, x)), min(max(z, c.Z(.95)), c.Z(1.5))) + ARM_CLEAR - .005 + .09 * ss(.12, .27, abs(x)) + .045 * k ** 1.4 + .01 * math.sin(j * 2.1 + k * 5)
            r_.append(V(x, y, z))
        rows.append(r_)
    b.grid(rows, b.metric(rows), w, fm, ref=lambda p: V(0, -.5, p.z))
    b.tube(rows[0], .012, fm, w, 5)
    for j in (0, NC - 1): X.ball(c, rows[NR][j] - V(0, 0, .03), .028, fm, w, 7)
    X.ball(c, rows[NR][NC // 2] - V(0, -.01, .03), .02, fm, w, 6)
    # tail
    t0 = rows[NR][NC // 2]; X.cyl(c, t0, t0 + V(0, .05, -.28), .02, .012, fm, w, 8)
    # cords over the shoulders
    pts, ups = baldric_pts(c, "l", hip_t=1.0, x_sh=.12); strap(c, pts, ups, .02, .006, lm, wchain(c))


# ---------------------------------------------------------------------------------------------------------------- banner frame
@style("extras", "banner_frame", doc="Back-banner frame (kabuki style): a lacquered back plate with four poles fanning out behind the shoulders, each with a small swallow-tail flag (flag cloth, gold trim).",
       options={"color": "flag hex (#a82a1c)", "frame": "lacquer hex (#1c1816)", "trim": "hex", "count": "flags 4 (2 | 4 | 6)", "height": "m of the tallest pole above the shoulders (0.7)", "text": "optional glyph on every flag"})
def banner_frame(c, o):
    n = int(o.get("count", 4)); cc = col(c, o, "color", "#a82a1c"); fc = col(c, o, "frame", "#1c1816"); tc = col(c, o, "trim", c.palette.get("trim", "#c8923a")); H = float(o.get("height", .7))
    fm = mat(c, "bf_flag", "flag_cloth", cc); lm = mat(c, "bf_lac", "lacquer_plain", fc); tm = mat(c, "bf_trim", "trim", tc); pm = mat(c, "bf_pole", "wood_dark", None); gm = mat(c, "bf_glyph", "satin_gold", "#e8c860")
    w = X.Wh(c, [(c.Z(1.1), "spine2"), (c.Z(1.4), "chest")]); b = c.b; zc = c.Z(1.28); yp = yback(c, 0, zc) + ARM_CLEAR + .015
    # plate
    rows = []
    for i in range(5):
        k = i / 4; z = c.Z(1.04) + k * (c.Z(1.48) - c.Z(1.04)); hw = .095 + .06 * k
        rows.append([V(x * hw, yback(c, max(-.1, min(.1, x * hw)), z) + ARM_CLEAR + .012 + .01 * (1 - x * x), z) for x in np.linspace(-1, 1, 7)])
    b.grid(rows, b.metric(rows), w, lm, ref=lambda p: V(0, -.5, p.z)); b.grid(rows, b.metric(rows), w, lm, ref=lambda p: V(0, .5, p.z))
    b.tube(rows[-1], .007, tm, w, 5); b.tube(rows[0], .007, tm, w, 5)
    X.ball(c, V(0, yp + .02, zc), .028, tm, w, 8)
    angs = np.linspace(-1, 1, n) * (.12 + .06 * n * .5) if n > 1 else [0]
    for i, a in enumerate(angs):
        a = float(a); lengthp = c.Z(1.48) + H * (1 - .22 * abs(a) / max(angs.max() if n > 1 else 1, .01)) - c.Z(1.3)
        p0 = V(0, yp, c.Z(1.3)); d = V(math.sin(a), 0, math.cos(a)); p1 = p0 + d * lengthp + V(0, .02, 0)
        X.cyl(c, p0, p1, .009, .007, pm, w, 6); X.ball(c, p1, .012, tm, w, 6)
        right = V(math.cos(a), 0, -math.sin(a)); wid = .17; hei = .24
        top = p1 - d * .04 + V(0, .01, 0); tl = top + right * (wid / 2)
        _flag_panel(c, tl, -right, -d, wid, hei, .045, fm, tm, w, text=o.get("text"), glyphm=gm, glyph_size=.55)
    pts, ups = baldric_pts(c, "l", hip_t=1.0); strap(c, pts, ups, .035, .008, mat(c, "bf_strap", "leather_dark", "#3a2a1c"), wchain(c))


# ---------------------------------------------------------------------------------------------------------------- oil cask
@style("extras", "oil_cask_back", doc="Iron-hooped oil cask strapped behind the right shoulder, high on the back (Huang Gai): staved barrel, four hoops, bung, rope and leather straps over the shoulders; big silhouette that leaves the head free.",
       options={"size": "barrel length m (0.36; radius = 0.4 of it plus a 25 % boost)", "wood": "stave hex (#6a4a30)", "hoops": "hoop hex (#3c4046)", "straps": "strap hex (#2a211c)", "at": "behind_right_shoulder_high (default) | behind_left_shoulder_high | center", "silhouette": "true: enlarge by 25 %"})
def oil_cask_back(c, o):
    S = float(o.get("size", .36)) * (1.25 if o.get("silhouette", True) else 1.0); L = S * 1.18; R = S * .40
    at = str(o.get("at", "behind_right_shoulder_high")); sg = -1 if "right" in at else (1 if "left" in at else 0)
    wc = col(c, o, "wood", "#6a4a30"); hc = col(c, o, "hoops", "#3c4046"); sc = col(c, o, "straps", "#2a211c")
    wm = mat(c, "cask_wood", "wood_dark", None); wm2 = mat(c, "cask_wood2", "wood_mid", wc); hm = mat(c, "cask_hoop", "steel", hc, tint_mul=.6); rm = mat(c, "cask_rope", "rope_cord", "#7a6648"); sm = mat(c, "cask_strap", "leather_dark", sc)
    w = X.Wh(c, [(c.Z(1.1), "spine2"), (c.Z(1.4), "chest")]); b = c.b
    zc = c.Z(1.38) + R * .35; xc = sg * (.05 + R * .55) if sg else 0.0
    yb = max(yback(c, max(-.1, min(.1, xc)), c.Z(1.4)), .1) + ARM_CLEAR + R + .02
    ctr = V(xc, yb, zc); tilt = math.radians(24) * (sg if sg else 0)
    ax = V(math.sin(tilt) * 1, 0, math.cos(tilt)); side = V(0, 1, 0).cross(ax).normalized() * -1; fwd = ax.cross(side)
    # staved barrel: lathe with the bulge, slight stave facets via a 16-sided section
    prof = [(R * .78, -L / 2), (R * .9, -L * .36), (R * .99, -L * .17), (R * 1.04, 0), (R * .99, L * .17), (R * .9, L * .36), (R * .78, L / 2)]
    b.lathe(prof, ctr, ax, side, wm2, w, seg=16)
    for s in (-1, 1):                              # heads
        b.lathe([(R * .78, s * L / 2), (R * .72, s * (L / 2 - .012)), (.0005, s * (L / 2 - .014))], ctr, ax, side, wm, w, seg=16)
        X.ring(c, ctr + ax * s * (L / 2 - .004), ax, R * .77, .006, hm, w, 16, 5)
    bulge = lambda t_: 1.04 - 2.1 * (t_ / L) ** 2 * (1 - .0)         # approx radius at axial position t_ (fit of the profile above)
    for t_, rw in ((-L * .40, .016), (-L * .17, .019), (L * .17, .019), (L * .40, .016)):
        rr = R * np.interp(t_, [p[1] for p in prof], [p[0] / R for p in prof]) + .004
        X.ring(c, ctr + ax * t_, ax, rr, rw * .5, hm, w, 20, 5)
        X.cyl(c, ctr + ax * (t_ - rw * .5), ctr + ax * (t_ + rw * .5), rr, rr, hm, w, 20, caps=False)
    # bung on the front face of the belly
    bp = ctr + fwd * (R * 1.04 + .002) * -1
    # strap over the shoulders: carry loops around the barrel
    for t_ in (-L * .3, L * .3):
        rr = R * np.interp(t_, [p[1] for p in prof], [p[0] / R for p in prof]) + .012
        X.ring(c, ctr + ax * t_, ax, rr, .007, sm, w, 18, 4)
    X.ring(c, ctr + ax * L * .5, ax, R * .5, .008, rm, w, 14, 4)
    pts, ups = baldric_pts(c, "l", hip_t=1.0, x_sh=.105); strap(c, pts, ups, .04, .009, sm, wchain(c))
    pts, ups = baldric_pts(c, "r", hip_t=1.0, x_sh=.105); strap(c, pts, ups, .04, .009, sm, wchain(c))
    # straps connecting the barrel's hoops to the baldric at the back
    for t_ in (-L * .3, L * .3):
        a = ctr + ax * t_ + fwd * R * .8 * -1 if False else ctr + ax * t_ - V(0, R * .8, 0)
        z_ = a.z; b.tube([a, V(a.x * .6, yback(c, a.x * .6, z_) + ARM_CLEAR + .01, z_)], .01, sm, w, 5)
    c.socket("cask_bung", ctr + V(0, -R, 0), "chest", V(0, -1, 0))


# ---------------------------------------------------------------------------------------------------------------- knives
@style("extras", "flying_knives_back", doc="Five throwing knives in a fan on a leather rack at the back (Zhurong): leaf blades, wrapped grips with red cord tails, ring pommels; straps over the right shoulder.",
       options={"count": "knives (5)", "color": "grip cord hex (#8a1c18)", "blade": "blade tint hex", "spread": "fan half angle degrees (62)", "length": "knife length m (0.34)"})
def flying_knives_back(c, o):
    n = int(o.get("count", 5)); L = float(o.get("length", .42)); sp = math.radians(float(o.get("spread", 58))); cord = col(c, o, "color", "#8a1c18")
    bm = mat(c, "knife_blade", "blade", o.get("blade")); gm = mat(c, "knife_grip", "leather_black"); cm = mat(c, "knife_cord", "rope_red", cord); lm = mat(c, "knife_rack", "leather_dark", "#4a2e1c"); bz = mat(c, "knife_brass", "trim")
    w = X.Wh(c, [(c.Z(1.0), "spine2"), (c.Z(1.3), "chest")]); b = c.b
    zh = c.Z(1.12); hub = V(0, yback(c, 0, zh) + ARM_CLEAR + .035, zh)
    # rack: leather disc with a brass boss
    b.lathe([(.075, -.012), (.075, .004), (.06, .012), (.0005, .014)], hub, V(0, 1, 0), V(1, 0, 0), lm, w, seg=18)
    X.ball(c, hub + V(0, .016, 0), .02, bz, w, 8)
    for i in range(n):
        a = -sp + 2 * sp * i / max(n - 1, 1); d = V(math.sin(a), 0, math.cos(a)); d = (d * (L * .0 + 1)).normalized(); side = V(0, 1, 0)
        base = hub + V(0, .03 + .004 * abs(i - n // 2), 0) + d * .04
        grip_end = base + d * .105; tip_pt = base + d * L
        X.cyl(c, base, grip_end, .0135, .0125, gm, w, 8, rows=3)
        X.ring(c, base + d * .003, side, .016, .0038, bz, w, 10, 4)                      # ring pommel
        X.cyl(c, grip_end, grip_end + d * .008, .019, .019, bz, w, 8)
        blade_sweep(c, grip_end + d * .006, tip_pt, .026, .031, .0042, bm, w, side)
        b.tube([base + d * .02, base + d * .02 + V(math.sin(a) * .05 + (.012 if i % 2 else -.012), 0, -.07)], .0035, cm, w, 4)   # cord tail
        X.ball(c, base + d * .02 + V(math.sin(a) * .05 + (.012 if i % 2 else -.012), 0, -.075), .009, cm, w, 6)
    pts, ups = baldric_pts(c, "r", hip_t=1.0); strap(c, pts, ups, .035, .008, lm, wchain(c))


# ---------------------------------------------------------------------------------------------------------------- chains
def _chain(c, pts, r, m, w, step=.011, bells=0, bellm=None, ring_m=None):
    """Chain along `pts`: a tube sampled every `step` m whose section flips between two orientations (links seen from the side and edge-on)."""
    P = [V(p) for p in pts]; seg = [0.0]
    for i in range(1, len(P)): seg.append(seg[-1] + (P[i] - P[i - 1]).length)
    tot = seg[-1]; n = max(int(tot / step), 4); path = []; ups = []; rad = []
    for i in range(n + 1):
        s = tot * i / n; j = min(np.searchsorted(seg, s), len(P) - 1); j = max(j, 1); f = (s - seg[j - 1]) / max(seg[j] - seg[j - 1], 1e-6); p = P[j - 1] + (P[j] - P[j - 1]) * f
        t = (P[j] - P[j - 1]).normalized(); radial = V(p.x, p.y - c.cy(p.z), 0).normalized(); nn = (radial - t * radial.dot(t)).normalized(); bb = t.cross(nn)
        path.append(p); ups.append(nn if i % 2 == 0 else bb); rad.append(r * (1.0 if i % 2 == 0 else .88))
    c.b.tube(path, rad, m, w, 5, flat=(1.0, .55), up=ups)
    if bells and bellm:
        for k in range(bells):
            i = int((k + .5) / bells * n); p = path[i]; radial = V(p.x, p.y - c.cy(p.z), 0).normalized()
            q = p + radial * .018 - V(0, 0, .012); X.ball(c, q, .0155, bellm, w, 6); X.ring(c, p + radial * .006, radial.cross(V(0, 0, 1)), .011, .0028, ring_m or m, w, 6, 3)
            c.b.tube([q + V(0, 0, -.004), q + V(.0, 0, -.015)], .0016, ring_m or m, w, 3)


@style("extras", "chain_coil", doc="Iron chain coiled in several loops over one shoulder and across the chest down to the opposite hip (Gan Ning), optional bronze bells, a heavy ring at the shoulder.",
       options={"color": "chain hex (#c9ced4)", "metal": "chain hex (alias of color)", "side": "left | right shoulder (left); `at` left_shoulder / right_shoulder also read", "loops": "turns (3)", "bells": "bronze bells count (5)"})
def chain_coil(c, o):
    at = str(o.get("at", o.get("side", "left_shoulder"))); side = "r" if "right" in at else "l"; loops = int(o.get("loops", 3)); bells = int(o.get("bells", 5))
    cc = col(c, o, "color", "#c9ced4", "metal"); m = mat(c, "chain", "steel", cc, tint_mul=.8); bm = mat(c, "chain_bell", "bronze"); w = wchain(c)
    for i in range(loops):
        pts, ups = baldric_pts(c, side, z_hip=.93 + .045 * i, off=ARM_CLEAR + .006 + .004 * i, x_sh=.082 + .022 * i, hip_t=1.15 + .08 * (i % 2))
        _chain(c, pts, .0105, m, w, step=.02, bells=(bells if i == loops // 2 else 0), bellm=bm, ring_m=m)
    sg = 1 if side == "l" else -1
    z = c.Z(1.36); X.ring(c, V(sg * .11, yfront(c, sg * .11, z) - .075, z), V(sg * .2, -1, .5), .026, .006, bm, w, 12, 4)


@style("extras", "chain_bandolier", doc="Heavy chain bandolier from the left shoulder to the right hip (Xiahou Dun): two parallel chains with a leather backing and a ring buckle.",
       options={"color": "chain hex (#5f656e)", "side": "left | right shoulder (left)"})
def chain_bandolier(c, o):
    at = str(o.get("side", o.get("at", "left_shoulder_to_right_hip"))); side = "r" if at.startswith("right") else "l"; cc = col(c, o, "color", "#5f656e")
    m = mat(c, "bchain", "steel", cc, tint_mul=.55); lm = mat(c, "bchain_leather", "leather_black"); rm = mat(c, "bchain_ring", "steel", cc, tint_mul=.9); w = wchain(c)
    pts, ups = baldric_pts(c, side, hip_t=1.2, off=ARM_CLEAR - .005); strap(c, pts, ups, .042, .005, lm, w)
    for d_ in (-.017, .017):
        pp = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); wd = t.cross(ups[i]).normalized()
            pp.append(p + wd * d_ + ups[i] * .006)
        _chain(c, pp, .0105, m, w, step=.0155)
    sg = 1 if side == "l" else -1; z = c.Z(1.37); X.ring(c, V(sg * .1, yfront(c, sg * .1, z) - .07, z), V(sg * .2, -1, .5), .03, .0075, rm, w, 14, 5)
