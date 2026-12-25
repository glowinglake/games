"""Extras worn at the belt, neck, wrists and shoulders (rigid meshes, skinned to one bone each; nothing here is cloth-simulated).

Styles: prayer_beads, belt_pouch, money_bag, wine_gourd, scroll, bamboo_book, flute, belt_fan, belt_kegs, rope_belt, belt_buckle, bone_necklace,
medallion, skull_trophy, feather_bundle, fur_trim.   Author words are aliases (slots/extras_alias.py).
Common options: `color` (main hex or palette key), `at` / `side` (left | right | back | front | back_left | front_right ... or an angle in radians, 0 = front, + = wearer's left).
Hanging items hang from the belt line (height 0.985 of the reference male) and sit outside the skirt; they are weighted to the pelvis.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from . import extras_lib as X
from ..core import hexc, IDX, BONES
from .. import materials as M

ZZ = V((0, 0, 1))


# ------------------------------------------------------------------------------------------------ small helpers
def _t(o, default, key=None):
    """Angle around the torso (0 front, + wearer's left) from option `at` / `side` words."""
    v = o.get(key or "at", o.get("side", None))
    if isinstance(v, (int, float)) and not isinstance(v, bool): return float(v)
    if v is None: return default
    s = str(v).lower(); L = "left" in s; R = "right" in s
    if "back" in s: return 2.5 if L else (-2.5 if R else math.pi)
    if "front" in s: return .6 if L else (-.6 if R else 0.0)
    if L: return math.pi / 2
    if R: return -math.pi / 2
    return default


def _bz(c):
    return c.Z(.985)


def _fr(c, t, z, off):
    """Point on the torso at angle t, height z, pushed out by off; outward normal n, tangent s (toward + t)."""
    return c.torso_point(z, t, off), V((math.sin(t), -math.cos(t), 0)), V((math.cos(t), math.sin(t), 0))


def _sph(c, ctr, r, mat, w, seg=10, sy=1.0, rows=8):
    prof = [(max(r * math.sin(a), .0004), -r * sy * math.cos(a)) for a in np.linspace(0, math.pi, rows)]
    c.b.lathe(prof, V(ctr), ZZ, V((1, 0, 0)), mat, w, seg=seg)


def _cord(c, pts, r, mat, w, seg=5):
    c.b.tube([V(p) for p in pts], r, mat, w, seg)


def _strap(c, pts, width, thick, mat, w, up=None, closed=False):
    """Flat strap along pts: elliptic section width x thick, thick side along `up` (default away from the torso axis)."""
    pts = [V(p) for p in pts]
    if up is None: up = [V((p.x, p.y - c.cy(p.z), 0)).normalized() for p in pts]
    c.b.tube(pts, width / 2, mat, w, 8, flat=(thick / width, 1.0), up=up, closed=closed)


def _tassel(c, p, length, col, w, axis=(0, 0, -1), r=.012):
    """Small hanging tassel: knot, neck and a skirt of silk strands, `p` = top."""
    m = c.use("tassel_" + str(col).lstrip("#"), "tassel", tint=col)
    ax = V(axis).normalized(); xd = ax.orthogonal().normalized()
    c.b.lathe([(.0005, 0), (r * .55, .004), (r * .45, .010), (r * .85, .022), (r * 1.1, .05 + length * .1), (r * 1.05, length * .9), (r * .8, length), (.0005, length + .003)], V(p), ax, xd, m, w, seg=8)


def _resample(pts, k, closed=True):
    P = np.array([list(p) for p in pts]); Q = np.vstack([P, P[:1]]) if closed else P
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); L = d[-1]
    s = np.linspace(0, L, k, endpoint=not closed) if not closed else np.arange(k) * L / k
    return [V(tuple(np.interp(s_, d, Q[:, i]) for i in range(3))) for s_ in s], L


def _smooth(pts, k=2, closed=True):
    P = np.array([list(p) for p in pts])
    for _ in range(k):
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    return [V(tuple(q)) for q in P]


def _mat(c, name, preset, tint=None, **kw):
    return c.use(name, preset, tint=tint, **kw)


# ------------------------------------------------------------------------------------------------ prayer beads
def _bead_ring(c, ctr, axis, R, n, r, mat, w, wraps=2, pitch=None):
    axis = V(axis).normalized(); xd = axis.orthogonal().normalized(); yd = axis.cross(xd); pitch = pitch or r * 1.9
    for k in range(wraps):
        for i in range(n):
            q = i / n * 2 * math.pi
            c.b.lathe([(.0004, -r), (r * .92, -r * .5), (r * .92, r * .5), (.0004, r)], ctr - axis * (pitch * k) + (xd * math.cos(q) + yd * math.sin(q)) * R, axis, xd, mat, w, seg=4)


@style("extras", "prayer_beads", doc="Prayer beads: a long mala of 108 beads draped round the neck down to the belly with a large guru bead and a tassel, and/or a double wrap of beads on the wrists.",
       options={"at": "neck | wrist | both | waist", "count": "beads on the neck or waist string (default 108)", "color": "bead hex (default dark wood)", "tassel": "tassel hex (default red)",
                "drop": "m the string hangs below the neck at the chest (default .42)", "wrist_beads": "beads per wrist turn (default 10)", "wraps": "wrist turns (default 2)"})
def prayer_beads(c, o):
    at = str(o.get("at", "neck")).lower(); n = int(o.get("count", 108)); col = o.get("color")
    mat = _mat(c, "beads_wood", "wood_dark" if col is None else "wood_mid", col, rough=.55)
    guru = _mat(c, "beads_guru", "jade") if o.get("guru", "jade") == "jade" else mat
    tcol = c.color(o.get("tassel"), "#b32030")
    if at in ("neck", "both", "chest"):
        front = float(o.get("drop", .42)); z0 = c.P["neck"].z - .03; pts = []
        for k in range(260):
            t = -math.pi + 2 * math.pi * k / 260; d = .03 + (front - .03) * max(math.cos(t / 2), 0) ** 2.2
            pts.append(c.torso_point(z0 - d, t, .052 + .02 * math.cos(t / 2) ** 2))
        pts = _smooth(pts, 4); pts, L = _resample(pts, n); r = min(L / n / 1.95, .0085); w = X.W(c, "chest")
        for p in pts: _sph(c, p, r, mat, w, seg=4, rows=4)
        low = min(pts, key=lambda p: p.z); front_i = max(range(n), key=lambda i: -pts[i].y)      # lowest point = front centre
        _sph(c, low + V((0, -.002, -.004)), r * 1.9, guru, w, seg=8, rows=6)
        _cord(c, [low + V((0, -.002, -r * 2.5)), low + V((0, -.003, -r * 2.5 - .02))], .0025, mat, w)
        _tassel(c, low + V((0, -.003, -r * 2.5 - .02)), .13, tcol, w, r=.011)
    if at in ("wrist", "both"):
        for s in "lr":
            ctr = c.P["la_" + s].lerp(c.P["hand_" + s], .88); ax = c.P["hand_" + s] - c.P["la_" + s]; nb = int(o.get("wrist_beads", 10))
            _bead_ring(c, ctr, ax, .043, nb, .0074, mat, X.W(c, "la_" + s), wraps=int(o.get("wraps", 2)))
    if at in ("waist", "belt"):
        z0 = _bz(c) - .035; pts = []; w = X.W(c, "pelvis")
        for k in range(200):
            t = -math.pi + 2 * math.pi * k / 200; pts.append(c.torso_point(z0 - .14 * max(math.cos(t - .9), 0) ** 2, t, .105))
        pts, L = _resample(_smooth(pts, 3), n); r = min(L / n / 1.95, .0085)
        for p in pts: _sph(c, p, r, mat, w, seg=4, rows=4)
        low = min(pts, key=lambda p: p.z); _sph(c, low + V((0, 0, -.004)), r * 1.8, guru, w, seg=8, rows=6)
        _tassel(c, low + V((0, 0, -.02)), .16, tcol, w, r=.011)


# ------------------------------------------------------------------------------------------------ pouches and bags
def _belt_loop(c, p, n, s, depth, w, mat, h0=.02, h1=-.03):
    """Leather strap loop from the belt (above) down the back of an item."""
    _strap(c, [p + n * (.004) + ZZ * h0, p + n * (.004 + depth * .5) + ZZ * (h0 + h1) / 2, p + n * (.002 + depth) + ZZ * h1], .02, .004, mat, w, up=[n, n, n])


@style("extras", "belt_pouch", doc="Leather belt pouch with a flap, toggle and cord (kind pouch), a round herb pouch with a hanging root keepsake (herb) or a lacquered inkstone box with a lid (inkstone).",
       options={"kind": "pouch | herb | inkstone (default pouch)", "color": "hex", "at": "left | right | back | front (default left)", "keepsake": "danggui (herb pouch: a bunch of dried roots)", "trim": "hex studs and corner brass"})
def belt_pouch(c, o):
    kind = o.get("kind", "pouch"); col = c.color(o.get("color"), "#8a6440"); t = _t(o, math.pi / 2); w = X.W(c, "pelvis")
    p, n, s = _fr(c, t, _bz(c) - .005, .07)
    lea = _mat(c, "pouch_leather", "leather_dark", col, tint_mul=1.3); cordm = _mat(c, "pouch_cord", "rope_dark")
    if kind == "inkstone":
        lac = _mat(c, "ink_lacquer", "lacquer_black"); brass = _mat(c, "ink_brass", "trim")
        ctr = p + n * .03 + ZZ * -.062
        X.box(c, ctr, s, n, ZZ, .06, .032, .056, _mat(c, "ink_body", "lacquer_black"), w)
        X.box(c, ctr + ZZ * .06, s, n, ZZ, .064, .036, .013, lac, w)
        for sx in (-.064, .064): X.box(c, ctr + s * sx + ZZ * .06, s, n, ZZ, .0035, .037, .014, brass, w)
        _sph(c, ctr + n * .033 + ZZ * .02, .0095, brass, w, seg=8)
        _belt_loop(c, p, n, s, .03, w, lea, .025, -.016)
        return
    R = .04; sx = 1.55
    if kind == "herb": R = .048; sx = 1.0
    ctr = p + n * (R + .012)
    prof = [(.0005, -.072), (.45 * R, -.07), (.85 * R, -.055), (R, -.03), (.95 * R, -.005), (.72 * R, .018), (.55 * R, .03), (.0005, .032)]
    c.b.lathe(prof, ctr, ZZ, s, lea, w, seg=14, sx=sx)
    if kind == "pouch":
        X.box(c, ctr + n * (R + .001) + ZZ * -.003, s, n, -ZZ, .043, .0035, .026, lea, w, taper=.82)
        _sph(c, ctr + n * (R + .008) + ZZ * -.033, .0075, _mat(c, "pouch_stud", "bronze"), w, seg=8)
    else:
        _cord(c, [ctr + ZZ * .028 + s * (.017 * math.cos(q)) + n * (.017 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 14)], .0034, cordm, w)
        if o.get("keepsake", "danggui") and kind == "herb":
            root = _mat(c, "herb_root", "leather", "#9a7a4a")
            base = ctr + s * (R + .004) + ZZ * -.01
            _cord(c, [ctr + s * (R * .9) + ZZ * .026, base + s * .006, base + s * .01 + ZZ * -.02], .0022, cordm, w)
            for q, ln in ((-.35, .055), (0, .07), (.35, .05), (.15, .04)):
                tip = base + s * (.012 + math.sin(q) * ln * .5) + ZZ * (-.022 - math.cos(q) * ln) + n * .006 * q
                c.b.tube([base + s * .01 + ZZ * -.02, (base + tip) / 2 + s * .006, tip], [.006, .0045, .0012], root, w, 6)
    for dx in (-1, 1):
        _cord(c, [ctr + s * (dx * .026 * sx) + ZZ * .024, ctr + s * (dx * .02 * sx) + n * -.008 + ZZ * .045, p + s * dx * .01 + ZZ * .018], .0028, cordm, w)
    _belt_loop(c, p, n, s, R * .9, w, lea, .026, -.02)


@style("extras", "money_bag", doc="Drawstring money bag of cloth hanging from the belt by a cord, with tie ends.",
       options={"color": "hex (default dull red)", "at": "left | right | back | front (default right_back)", "size": "scale (1 = .15 m tall)"})
def money_bag(c, o):
    col = c.color(o.get("color"), "#7a2a1e"); t = _t(o, -2.2); k = float(o.get("size", 1.25)); w = X.W(c, "pelvis")
    p, n, s = _fr(c, t, _bz(c) - .005, .07)
    cl = _mat(c, "bag_cloth", "linen", col, tint_mul=.9); cordm = _mat(c, "bag_cord", "rope_cord")
    R = .05 * k; ctr = p + n * (R + .02) + ZZ * -.015 * k
    prof = [(.0005, -.085 * k), (.5 * R, -.082 * k), (.95 * R, -.058 * k), (R, -.028 * k), (.82 * R, .004 * k), (.45 * R, .02 * k), (.26 * R, .026 * k), (.38 * R, .038 * k), (.62 * R, .058 * k), (.5 * R, .066 * k), (.0005, .067 * k)]
    c.b.lathe(prof, ctr, ZZ, s, cl, w, seg=14, sx=1.0)
    ring = [ctr + (s * math.cos(q) + n * math.sin(q)) * (.27 * R) + ZZ * (.024 * k) for q in np.linspace(0, 2 * math.pi, 12)]
    _cord(c, ring, .0032, cordm, w, 5)
    _cord(c, [ctr + s * .02 * k + ZZ * .026 * k, ctr + s * .035 * k + n * .01 + ZZ * (.0), ctr + s * .04 * k + ZZ * -.03 * k], .0024, cordm, w)
    _cord(c, [ctr + s * .01 * k + ZZ * .026 * k, ctr - s * .01 * k + n * .012 + ZZ * (.0), ctr - s * .02 * k + ZZ * -.025 * k], .0024, cordm, w)
    _cord(c, [ctr + ZZ * .045 * k + s * .004, p + n * .012 + ZZ * .005, p + ZZ * .026], .0035, cordm, w)


@style("extras", "wine_gourd", doc="Calabash wine gourd (two bulbs, waist cord, wooden stopper, tassel) hanging at the hip on a cord.",
       options={"color": "gourd hex (default amber)", "at": "left | right | back | front_left ... (default left, slightly back)", "size": "scale (1 = .22 m tall)", "tassel": "tassel hex"})
def wine_gourd(c, o):
    col = c.color(o.get("color"), "#9a7430"); t = _t(o, 1.9); k = float(o.get("size", 1.25)); w = X.W(c, "pelvis")
    p, n, s = _fr(c, t, _bz(c) - .01, .075)
    g = _mat(c, "gourd_skin", "wood_light", col, tint_mul=1.35, rough=.55); stop = _mat(c, "gourd_stop", "wood_dark"); cordm = _mat(c, "gourd_cord", "rope_cord")
    top = p + n * .045 + ZZ * -.045; ax = (ZZ + s * .22 + n * .20).normalized(); xd = s.cross(ax).normalized()
    prof = [(.0005, 0), (.03, .004), (.055, .022), (.064, .055), (.054, .09), (.032, .115), (.027, .127), (.036, .145), (.042, .165), (.034, .19), (.017, .208), (.0145, .222), (.0005, .224)]
    prof = [(r * k, h * k) for r, h in prof]; base = top - ax * (.224 * k)
    c.b.lathe(prof, base, ax, xd, g, w, seg=14)
    X.cyl(c, top + ax * .0, top + ax * (.026 * k), .0175 * k, .0125 * k, stop, w, seg=8)
    _sph(c, top + ax * (.028 * k), .011 * k, stop, w, seg=6, rows=5)
    waist = base + ax * (.121 * k); X.ring(c, waist, ax, .0285 * k, .004, cordm, w, seg=12, tseg=5)
    _cord(c, [waist + xd * .028 * k, p + n * .02 + ZZ * -.02, p + ZZ * .02], .0032, cordm, w)
    _cord(c, [waist - xd * .028 * k, p + n * .012 + s * .015 + ZZ * -.01, p + s * .01 + ZZ * .02], .0032, cordm, w)
    _tassel(c, waist + xd * .026 * k + ax * -.004, .09, c.color(o.get("tassel"), "#a8261f"), w, r=.009)


# ------------------------------------------------------------------------------------------------ scrolls and books
def _diag_strap(c, t0=-math.pi / 2, zc=None, A=.27, off=.075, width=.036, mat=None):
    """Strap from one shoulder to the opposite hip that loops round the torso (a tilted ring on the torso surface)."""
    zc = zc if zc is not None else c.Z(1.2); pts = []
    for k in range(70):
        t = -math.pi + 2 * math.pi * k / 70; pts.append(c.torso_point(zc + A * math.cos(t - t0), t, off))
    pts = _smooth(pts, 3); _strap(c, pts, width, .007, mat, X.Wh(c, [(c.Z(.95), "spine1"), (c.Z(1.2), "spine2"), (c.Z(1.4), "chest")]), closed=True)


def _carry(c, o, L, r, default="back"):
    """Mount of a long round item: returns (centre, axis, strap rings positions...).  at=back: diagonal on the back with a body strap; at=belt: tucked at the hip."""
    at = str(o.get("at", default)).lower()
    if "belt" in at or "hip" in at:
        t = _t(o, math.pi / 2 + .0, key="side") if "side" in o else (-.7 if "right" in at else .7)
        p, n, s = _fr(c, t, _bz(c) - .02, .08); ax = (-ZZ * .9 + s * (.55 if t > 0 else -.55) + n * -.2).normalized()
        return p + n * r + ax * (-L * .25), ax, X.W(c, "pelvis"), False
    z = c.Z(1.18); p = X.back_point(c, z, 0, .042 + r); ax = (ZZ * -.87 + V((.5, 0, 0)) * (1 if o.get("diagonal", True) else 0)).normalized()
    return p, ax, X.Wh(c, [(c.Z(1.0), "spine1"), (c.Z(1.25), "spine2"), (c.Z(1.4), "chest")]), True


@style("extras", "scroll", doc="Rolled scroll with wooden rollers and two cord ties: tied diagonally across the back with a body strap (lu_xun) or tucked at the belt; a command scroll has a red cord.",
       options={"at": "back | belt (default back)", "color": "cord / ribbon hex (default red)", "length": "m (default .46)", "diagonal": "bool: slanted on the back (default true)", "paper": "hex tint of the paper", "strap": "hex strap, back only (default dark leather)"})
def scroll(c, o):
    L = float(o.get("length", .46)); r = .027; col = c.color(o.get("color"), "#b4332b")
    ctr, ax, w, back = _carry(c, o, L, r)
    pap = _mat(c, "scroll_paper", "paper_scroll", c.color(o.get("paper"), None) if o.get("paper") else None); wood = _mat(c, "scroll_wood", "wood_dark"); tie = _mat(c, "scroll_cord", "satin_red", col)
    a0 = ctr - ax * L / 2; a1 = ctr + ax * L / 2
    X.cyl(c, a0, a1, r, r, pap, w, seg=14, rows=2)
    for e, sg in ((a0, -1), (a1, 1)):
        X.cyl(c, e - ax * (.004 if sg < 0 else -.004) * -1, e + ax * sg * .022, .013, .013, wood, w, seg=10)
        X.cyl(c, e + ax * sg * .022, e + ax * sg * .034, .019, .019, wood, w, seg=10)
    for f in (.22, .78):
        X.ring(c, a0 + ax * L * f, ax, r + .003, .0042, tie, w, seg=14, tseg=5)
    ring_p = a0 + ax * L * .78; side = ax.cross(ZZ).normalized()
    _cord(c, [ring_p + side * .028, ring_p + side * .035 + ax * .03 + V((0, .01, 0)), ring_p + side * .03 + ax * .06 + V((0, .012, 0))], .0028, tie, w)
    _tassel(c, ring_p + side * .03 + ax * .06 + V((0, .012, 0)), .06, col, w, axis=ax, r=.008)
    if back: _diag_strap(c, mat=_mat(c, "scroll_strap", "leather_dark", c.color(o.get("strap"), "#4a3424")))
    c.socket("scroll", ctr, "chest" if back else "pelvis")


@style("extras", "bamboo_book", doc="Bamboo-slip book (jiance): twenty-odd bamboo slats rolled into a bundle, bound with two hemp cords and a hanging tie; at the belt or diagonally on the back.",
       options={"at": "belt | back (default belt)", "length": "slat length m (default .30)", "slats": "count (default 24)", "color": "cord hex"})
def bamboo_book(c, o):
    L = float(o.get("length", .30)); n = int(o.get("slats", 24)); r = .036
    ctr, ax, w, back = _carry(c, o, L, r, default="belt")
    bam = _mat(c, "slip_bamboo", "bamboo_weave"); cordm = _mat(c, "slip_cord", "rope_cord", c.color(o.get("color"), None) if o.get("color") else None)
    xd = ax.orthogonal().normalized(); yd = ax.cross(xd)
    for i in range(n):
        q = i / n * 2 * math.pi; d = xd * math.cos(q) + yd * math.sin(q); tg = ax.cross(d).normalized()
        X.box(c, ctr + d * r, tg, d, ax, .0075, .0022, L / 2, bam, w)
    for f in (-.32, .32): X.ring(c, ctr + ax * L * f, ax, r + .005, .0045, cordm, w, seg=16, tseg=5)
    _cord(c, [ctr + ax * L * .32 + xd * (r + .005), ctr + ax * L * .32 + xd * (r + .03) + ax * .05, ctr + ax * L * .32 + xd * (r + .03) + ax * .09], .003, cordm, w)
    X.cyl(c, ctr + ax * L * .32 + xd * (r + .03) + ax * .08, ctr + ax * L * .32 + xd * (r + .03) + ax * .12, .006, .002, cordm, w, seg=6)
    if back: _diag_strap(c, mat=_mat(c, "slip_strap", "leather_dark", "#4a3424"))


@style("extras", "flute", doc="Bamboo xiao flute tucked diagonally behind the belt: node rings, finger holes, red lacquered ends and a hanging tassel.",
       options={"length": "m (default .35)", "tassel": "tassel hex", "at": "belt side: left | right | front (default right front)", "color": "hex tint of the bamboo (optional)"})
def flute(c, o):
    L = float(o.get("length", .35)); t = _t(o, -.62); w = X.W(c, "pelvis"); r = .0125
    p, n, s = _fr(c, t, _bz(c) + .005, .07); d = (s * (-1 if t < 0 else 1) * .9 + ZZ * -.38).normalized() * (1 if t < 0 else -1) * -1
    d = (s * .92 + ZZ * (.38 if t < 0 else -.38)).normalized() if t < 0 else (s * -.92 + ZZ * .38).normalized()
    ctr = p + n * .012
    bam = _mat(c, "flute_bamboo", "bamboo_weave", c.color(o.get("color"), None) if o.get("color") else None); lac = _mat(c, "flute_lacquer", "lacquer_red"); hole = _mat(c, "flute_hole", "leather_black")
    a0 = ctr - d * L * .5; a1 = ctr + d * L * .5
    X.cyl(c, a0, a1, r * 1.04, r * .96, bam, w, seg=10, rows=2)
    for f in (.04, .2, .5, .93): X.cyl(c, a0 + d * L * f, a0 + d * L * f + d * .006, r * 1.2, r * 1.2, lac if f in (.04, .93) else _mat(c, "flute_node", "leather_dark", "#4a3018"), w, seg=10)
    up = d.cross(n).cross(d).normalized(); up = n
    for i, f in enumerate((.58, .66, .72, .78, .84, .9)):
        X.cyl(c, a0 + d * L * f + up * (r * .85), a0 + d * L * f + up * (r * 1.05), .0034, .0034, hole, w, seg=6)
    X.cyl(c, a0 + d * L * .15 + up * (r * .85), a0 + d * L * .15 + up * (r * 1.05), .0042, .0042, hole, w, seg=6)
    end = a0
    _cord(c, [end + d * .004, end + d * .02 + V((0, 0, -.02)), end + d * .02 + V((0, 0, -.045))], .0026, lac, w)
    _tassel(c, end + d * .02 + V((0, 0, -.045)), .12, c.color(o.get("tassel"), "#8c1c2b"), w, r=.0085)
    c.socket("flute", ctr, "pelvis", d)


@style("extras", "belt_fan", doc="Fan tucked in the belt: a closed folding fan (bamboo ribs, silk tassel) or a round silk fan on a short handle (kind round).",
       options={"kind": "folding | round (default folding)", "color": "silk / paper hex", "at": "left | right | back (default right back)", "tassel": "hex"})
def belt_fan(c, o):
    kind = o.get("kind", "folding"); col = c.color(o.get("color"), "#d8cfa8"); t = _t(o, -2.3); w = X.W(c, "pelvis")
    p, n, s = _fr(c, t, _bz(c) - .005, .06); bam = _mat(c, "fan_bamboo", "bamboo_weave"); sk = _mat(c, "fan_silk", "satin", col)
    if kind == "round":
        ax = (n + ZZ * .35).normalized(); ctr = p + n * .045 + ZZ * .12
        c.b.lathe([(.0005, -.003), (.09, -.003), (.094, 0), (.09, .003), (.0005, .003)], ctr, ax, s, sk, w, seg=22)
        X.ring(c, ctr, ax, .094, .0042, _mat(c, "fan_rim", "lacquer_red"), w, seg=22, tseg=5)
        X.cyl(c, ctr - s.cross(ax) * 0, p + n * .02 + ZZ * -.01, .006, .007, _mat(c, "fan_handle", "wood_dark"), w, seg=8)
        return
    d = (ZZ * -1 + s * (.5 if t > 0 else -.5)).normalized(); ctr = p + n * .035 + ZZ * .03
    X.box(c, ctr + d * -.01, s, n, d, .02, .014, .15, bam, w, taper=.45)
    X.box(c, ctr + n * .016 + d * -.01, s, n, d, .0225, .003, .15, sk, w, taper=.5)
    _cord(c, [ctr + d * .14 + n * .0, ctr + d * .16 + n * .012 + s * .01, ctr + d * .19 + s * .012], .0022, _mat(c, "fan_cord", "rope_red"), w)
    _tassel(c, ctr + d * .19 + s * .012, .08, c.color(o.get("tassel"), "#a8261f"), w, axis=d, r=.008)


# ------------------------------------------------------------------------------------------------ belt hardware
def _metal(c, name, word, default="trim"):
    """Material for a metal word: gold | bronze | jade | steel | silver | #hex (gold tinted)."""
    w_ = str(word or default).lower()
    if w_.startswith("#"): return c.use(name + "_hex", "trim", tint=w_)
    pre = {"gold": "trim", "trim": "trim", "bronze": "bronze", "jade": "jade", "steel": "steel", "silver": "mirror", "iron": "steel", "brass": "brass_hammered"}.get(w_, "trim")
    return c.use(name + "_" + pre, pre)


@style("extras", "belt_kegs", doc="Small iron-hooped kegs (powder or oil) hung from the belt on cords, in a row along the hip.",
       options={"count": "kegs (default 3)", "size": "keg height m (default .14)", "wood": "stave hex", "hoops": "hoop hex (default dark iron)", "side": "left | right | both (default left)"})
def belt_kegs(c, o):
    n = int(o.get("count", 3)); H = float(o.get("size", .14)); R = H * .46; w = X.W(c, "pelvis")
    wood = _mat(c, "keg_wood", "wood_mid", o.get("wood"), tint_mul=1.0); hoop = _mat(c, "keg_hoop", "steel", o.get("hoops", "#3c4046")); cordm = _mat(c, "keg_cord", "rope_dark")
    side = str(o.get("side", "left")).lower()
    for k in range(n):
        sg = -1 if (side == "right" or (side == "both" and k % 2)) else 1; j = k // 2 if side == "both" else k; m_ = (n + 1) // 2 if side == "both" else n
        t = sg * (math.pi / 2 + .0 + (j - (m_ - 1) / 2) * (.62 if side != "both" else .85) * (1 if sg > 0 else -1) * -1 * -1)
        p, nn, s = _fr(c, t, _bz(c) - .005, .07); drop = .035 + .018 * (k % 2)
        ax = (ZZ + nn * .12).normalized(); xd = s.cross(ax).normalized(); top = p + nn * (R * .85 + .02) + ZZ * -drop; ctr = top - ax * (H / 2)
        prof = [(.0005, -H / 2), (.80 * R, -H / 2), (.96 * R, -H * .26), (R, 0), (.96 * R, H * .26), (.80 * R, H / 2), (.0005, H / 2)]
        c.b.lathe(prof, ctr, ax, xd, wood, w, seg=12)
        for h, rr in ((-.40, .86), (-.24, .96), (.24, .96), (.40, .86)): X.ring(c, ctr + ax * H * h, ax, R * rr * 1.015, .0036, hoop, w, seg=12, tseg=4)
        _cord(c, [p + ZZ * .015, p + nn * .006 + s * .0 + ZZ * -drop * .5, top + xd * R * .5], .0028, cordm, w)
        _cord(c, [p + ZZ * .015 + s * .012, p + nn * .006 + ZZ * -drop * .5 + s * .012, top - xd * R * .5], .0028, cordm, w)


@style("extras", "rope_belt", doc="Thick twisted rope belt wound twice round the waist, knotted at the front with two hanging ends; optional coil of fuse rope hanging at the hip.",
       options={"color": "rope hex (default hemp)", "fuse_coil": "hex of the coiled fuse rope (any value switches the coil on)", "turns": "2", "coil_at": "left | right (default left)"})
def rope_belt(c, o):
    col = o.get("color"); mat = _mat(c, "rope_belt", "rope_cord", c.color(col, None) if col else None); w = X.W(c, "pelvis"); N = 80; turns = int(o.get("turns", 2)); z0 = _bz(c) - .02
    pts = []
    for k in range(N * turns + 1):
        t = -math.pi + 2 * math.pi * k / N; pts.append(c.torso_point(z0 + .026 * k / (N * turns) + .012 * math.sin(t * 3), t, .078))
    c.b.tube(_smooth(pts, 2, False), .0145, mat, w, 7)
    p, n, s = _fr(c, 0.0, z0 + .028, .08); _sph(c, p + n * .008, .026, mat, w, seg=10)
    for dx, ln in ((-.012, .15), (.014, .12)):
        _cord(c, [p + s * dx + n * .006, p + s * dx * 1.8 + n * .012 + ZZ * (-ln * .5), p + s * dx * 2.4 + n * .018 + ZZ * -ln], .0105, mat, w, 6)
        _sph(c, p + s * dx * 2.4 + n * .018 + ZZ * (-ln - .004), .0105, mat, w, seg=6, rows=5)
    if o.get("fuse_coil"):
        fc = _mat(c, "fuse_rope", "rope_dark", c.color(o.get("fuse_coil"), None) if str(o.get("fuse_coil")).startswith("#") else None)
        t = -math.pi / 2 if str(o.get("coil_at", "left")) == "right" else math.pi / 2
        q, nn, ss = _fr(c, t, z0 - .01, .06); ctr = q + nn * .075 + ZZ * -.07; ax = nn
        for i in range(4): X.ring(c, ctr + ax * (i * .016 - .024), ax, .062 - .002 * i, .0085, fc, w, seg=16, tseg=5)
        _cord(c, [q + ZZ * .02, q + nn * .03 + ZZ * -.015, ctr + ZZ * .06 + ax * -.02], .004, fc, w)


@style("extras", "belt_buckle", doc="Large belt buckle plate on the front of the belt with a cast beast face (lion, tiger, dragon, ox: beast_relief atlas), or a sun disc with rays; with `metal` plus a jade colour it is a jade lion set in a gold frame.",
       options={"motif": "lion_face | tiger_head | dragon | ox | sun_disc | round (default lion_face)", "color": "plate hex (jade or metal tint)", "metal": "gold | bronze | jade | steel | hex (frame and relief)", "size": "half width m (default .048)", "side": "front | left | right"})
def belt_buckle(c, o):
    motif = str(o.get("motif", "lion_face")).lower(); S = float(o.get("size", .048)); t = _t(o, 0.0); w = X.W(c, "pelvis")
    p, n, s = _fr(c, t, _bz(c) + .008, .062); ctr = p + n * .004; jade = "metal" in o and o.get("color") and "jade" not in str(o.get("metal"))
    met = _metal(c, "buckle_frame", o.get("metal", o.get("color") if not jade else None) if not jade else o.get("metal"))
    rim = [(.0005, 0), (S, 0), (S * 1.06, .004), (S * 1.06, .011), (S * .93, .013)]
    if jade:
        jd = c.use("buckle_jade", "jade")
        c.b.lathe([(.0005, 0), (S * .98, 0), (S * .95, .006), (S * .75, .012), (S * .35, .016), (.0005, .017)], ctr, n, s, jd, w, seg=20)
        X.ring(c, ctr + n * .004, n, S * 1.0, .0065, met, w, seg=22, tseg=5); X.ring(c, ctr + n * .016, n, S * .8, .003, met, w, seg=22, tseg=4)
        face = ctr + n * .0165
    else:
        c.b.lathe(rim + [(S * .93, .006), (.0005, .006)] if False else [(.0005, 0), (S, 0), (S * 1.06, .004), (S * 1.06, .011), (S * .93, .0125), (.0005, .0125)], ctr, n, s, met, w, seg=22)
        face = ctr + n * .0125
    if motif in ("sun_disc", "sun"):
        X.cyl(c, face, face + n * .006, S * .42, S * .36, met, w, seg=16)
        for i in range(14):
            q = i / 14 * 2 * math.pi; d = s * math.cos(q) + ZZ * math.sin(q)
            X.cyl(c, face + d * S * .4, face + d * S * .88 + n * .002, .0075, .0012, met, w, seg=5)
        return
    if motif == "round": X.cyl(c, face, face + n * .007, S * .5, S * .45, met, w, seg=16); return
    quad = {"tiger": (0, .5), "tiger_head": (0, .5), "lion": (.5, .5), "lion_face": (.5, .5), "dragon": (0, 0), "ox": (.5, 0)}.get(motif, (.5, .5)); u0, v0 = quad
    rel = c.use("buckle_relief_" + str(o.get("metal", "g")).lstrip("#"), "beast_relief", tint=(o.get("metal") if str(o.get("metal", "")).startswith("#") else None))
    k = S * (1.28 if not jade else 1.0)
    X.card(c, face - s * k - ZZ * k + n * .001, s * 2 * k, ZZ * 2 * k, rel, w, uv=((u0, v0), (u0 + .5, v0), (u0 + .5, v0 + .5), (u0, v0 + .5)), two_sided=False)


# ------------------------------------------------------------------------------------------------ neck pieces
def _neck_cord(c, drop, off=.04, back=.025, mat=None, w=None, r=.0032, seg=5, dz=0.0):
    z0 = c.P["neck"].z - .03 - dz; pts = []
    for k in range(120):
        t = -math.pi + 2 * math.pi * k / 120; d = back + (drop - back) * max(math.cos(t / 2), 0) ** 2.2
        pts.append(c.torso_point(z0 - d, t, off + .015 * math.cos(t / 2) ** 2))
    pts = _smooth(pts, 3); c.b.tube(pts, r, mat, w, seg, closed=True)
    return pts


@style("extras", "bone_necklace", doc="Cord necklace hung with curved fangs, claws and bone pieces (a big central fang), tied with dark knots.",
       options={"count": "pieces (default 11)", "color": "bone hex tint (default ivory)", "cord": "cord hex (default black leather)", "drop": "m the centre piece hangs below the cord line (default .11)", "kind": "fang | claw | mixed (default mixed)"})
def bone_necklace(c, o):
    n = int(o.get("count", 11)); drop = float(o.get("drop", .11)); w = X.W(c, "chest"); kind = o.get("kind", "mixed")
    bone = _mat(c, "neck_bone", "bone_horn", c.color(o.get("color"), None) if o.get("color") else None); cm = _mat(c, "neck_cord", "leather_black", c.color(o.get("cord"), None) if o.get("cord") else None)
    dz = .06; pts = _neck_cord(c, drop, .062, .02, cm, w, dz=dz)
    z0 = c.P["neck"].z - .03 - dz
    for i in range(n):
        u = (i - (n - 1) / 2) / ((n - 1) / 2) if n > 1 else 0; t = u * 1.05; mid = 1 - abs(u)
        d = .025 + (drop - .025) * max(math.cos(t / 2), 0) ** 2.2; p = c.torso_point(z0 - d, t, .075 + .015 * math.cos(t / 2) ** 2); nn = V((math.sin(t), -math.cos(t), 0)); ss = V((math.cos(t), math.sin(t), 0))
        L = .04 + .055 * mid ** 1.5; r0 = .0065 + .006 * mid
        piece = "fang" if kind == "fang" else ("claw" if kind == "claw" else ("fang" if i % 3 != 1 else "claw"))
        if i == (n - 1) // 2 and n % 2: piece = "fang"; L *= 1.25; r0 *= 1.3
        curve = (-1 if u > 0 else 1) * .016 * (1 if piece == "claw" else .6)
        path = [p + nn * .004 + ZZ * -.004 + ss * curve * q * q + nn * (.012 * q if piece == "claw" else 0) + ZZ * (-L * q) for q in np.linspace(0, 1, 7)]
        rad = [max(r0 * (1 - q) ** (.8 if piece == "fang" else 1.2), .0006) for q in np.linspace(0, 1, 7)]
        c.b.tube(path, rad, bone, w, 6)
        _sph(c, p + nn * .004 + ZZ * .002, .0062, cm, w, seg=6, rows=5)
        if i % 4 == 2 and piece != "fang":
            _sph(c, p + nn * .004 + ZZ * (-.028), .0075, bone, w, seg=6, rows=5)


@style("extras", "medallion", doc="Round medallion on a cord round the neck (hanging on the chest) or on the belt; rim, domed boss, eyelet and an optional tassel.",
       options={"metal": "gold | bronze | jade | steel | hex (default gold)", "at": "chest | belt (default chest)", "size": "radius m (default .045)", "cord": "cord hex (default red silk)", "tassel": "hex (optional)"})
def medallion(c, o):
    R = float(o.get("size", .045)); at = str(o.get("at", "chest")).lower(); cord = c.color(o.get("cord"), "#a8261f")
    met = _metal(c, "medal", o.get("metal", o.get("color", "gold"))); cm = _mat(c, "medal_cord", "satin_red", cord)
    if "belt" in at:
        w = X.W(c, "pelvis"); p, n, s = _fr(c, _t(o, .55), _bz(c) - .02, .075); ctr = p + n * .012 + ZZ * -(R + .03)
        _cord(c, [p + ZZ * .01, p + n * .006 + ZZ * -.015, ctr + ZZ * (R + .008)], .0034, cm, w)
    else:
        w = X.W(c, "chest"); zc = c.P["chest"].z + .035
        _neck_cord(c, c.P["neck"].z - .03 - zc - R - .006, .045, .025, cm, w, .0034)
        p, n, s = _fr(c, 0.0, zc, .068); ctr = p
    c.b.lathe([(.0005, 0), (R, 0), (R * 1.05, .004), (R * 1.05, .009), (R * .9, .011), (R * .6, .0115), (R * .52, .0155), (R * .22, .019), (.0005, .0205)], ctr, n, s, met, w, seg=22)
    X.ring(c, ctr + n * .011, n, R * .78, .0026, met, w, seg=22, tseg=4)
    for i in range(8):
        q = i / 8 * 2 * math.pi; _sph(c, ctr + n * .0125 + (s * math.cos(q) + ZZ * math.sin(q)) * R * .7, .004, met, w, seg=5, rows=4)
    X.ring(c, ctr + ZZ * (R + .006), n, .008, .0028, met, w, seg=8, tseg=4)
    if o.get("tassel"): _tassel(c, ctr + ZZ * -R + n * .008, .08, c.color(o.get("tassel"), None), w, r=.008)


@style("extras", "skull_trophy", doc="Small skull trophies (cranium, cheek bones, dark eye sockets, jaw with teeth) tied to the belt on short cords.",
       options={"count": "1..3 (default 1)", "color": "bone hex tint", "at": "left | right | back_left ... (default left, slightly front)", "size": "scale (1 = .075 m high, default 1.3)"})
def skull_trophy(c, o):
    n = int(o.get("count", 1)); k = float(o.get("size", 1.3)); w = X.W(c, "pelvis"); t0 = _t(o, 1.35)
    bone = _mat(c, "skull_bone", "bone_horn", c.color(o.get("color"), None) if o.get("color") else None); dark = _mat(c, "skull_dark", "leather_black"); cordm = _mat(c, "skull_cord", "rope_dark")
    for i in range(n):
        t = t0 + (i - (n - 1) / 2) * .55; p, nn, s = _fr(c, t, _bz(c) - .005, .075); drop = .05 + .03 * (i % 2); ctr = p + nn * (.036 * k + .005) + ZZ * -(drop + .035 * k)
        _sph(c, ctr, .033 * k, bone, w, seg=12, sy=.92)
        for sg in (-1, 1):
            _sph(c, ctr + s * sg * .0135 * k + nn * .026 * k + ZZ * .001, .0105 * k, dark, w, seg=8, rows=6)
            _sph(c, ctr + s * sg * .027 * k + nn * .012 * k + ZZ * -.014 * k, .011 * k, bone, w, seg=6, rows=5)
        _sph(c, ctr + nn * .033 * k + ZZ * -.016 * k, .0058 * k, dark, w, seg=6, rows=5, sy=1.4)
        jaw = ctr + nn * .014 * k + ZZ * -.037 * k
        X.box(c, jaw, s, nn, ZZ, .019 * k, .014 * k, .0085 * k, bone, w, taper=.8)
        for q in range(-3, 4): X.box(c, ctr + nn * .0295 * k + s * q * .0056 * k + ZZ * -.0285 * k, s, nn, ZZ, .0024 * k, .0018 * k, .0045 * k, bone, w)
        _cord(c, [p + ZZ * .012, p + nn * .006 + ZZ * -.012, ctr + ZZ * .033 * k], .0028, cordm, w)


# ------------------------------------------------------------------------------------------------ feathers and fur
@style("extras", "feather_bundle", doc="Fan of tail feathers (pheasant) or crane flight feathers bound in a leather wrap and cord, at the back of the shoulders, over a shoulder or at the belt.",
       options={"kind": "pheasant | crane (default pheasant)", "at": "back | shoulder | belt (default back)", "side": "left | right (default right)", "count": "feathers (default 7)", "length": "m (default .42)", "color": "tint hex of the feather cards", "cord": "wrap cord hex"})
def feather_bundle(c, o):
    kind = o.get("kind", "pheasant"); n = int(o.get("count", 7)); Lf = float(o.get("length", .42)); at = str(o.get("at", "back")).lower(); sg = 1 if "left" in str(o.get("side", "right")) else -1
    wr = _mat(c, "fb_wrap", "leather_dark", "#5a3a24"); cordm = _mat(c, "fb_cord", "satin_red", c.color(o.get("cord"), "#a8261f"))
    fm = c.use("fb_" + kind, "feather_crane" if kind == "crane" else "feather_pheasant", tint=(c.color(o.get("color"), None) if o.get("color") else None))
    if "belt" in at:
        w = X.W(c, "pelvis"); p, nn, s = _fr(c, sg * 2.3, _bz(c) - .005, .075); d = (-ZZ * .85 + nn * .35).normalized()
        base = p + nn * .01
    elif "shoulder" in at:
        w = X.W(c, "chest"); base = X.back_point(c, c.Z(1.37), sg * .13, .06); nn = V((0, 1, 0)); d = (ZZ * .8 + V((sg * .38, .32, 0))).normalized()
    else:
        w = X.W(c, "chest"); base = X.back_point(c, c.Z(1.24), sg * .07, .075); nn = V((0, 1, 0)); d = (ZZ * .82 + V((sg * .42, .36, 0))).normalized()
    e = d.cross(V((0, 1, 0)) if abs(d.y) < .9 else V((1, 0, 0))).normalized(); f = d.cross(e).normalized()
    X.cyl(c, base - d * .02, base + d * .05, .014, .016, wr, w, seg=8)
    for q in (.0, .03): X.ring(c, base + d * q, d, .0165, .0036, cordm, w, seg=10, tseg=4)
    for layer, (cnt, lk, push) in enumerate(((n, 1.0, 0.0), (max(n - 2, 1), .82, .012))):
        for i in range(cnt):
            a = (i - (cnt - 1) / 2) * (.27 if cnt > 1 else 0) * (1.0 if layer == 0 else 1.1); L = Lf * lk * (1 - .12 * abs(i - (cnt - 1) / 2) / max(cnt / 2, 1))
            di = d * math.cos(a) + e * math.sin(a); ei = e * math.cos(a) - d * math.sin(a); base_i = base + f * push + di * .03
            if kind == "crane":
                S = L / 1.414; u = (di - ei) * (S / 1.414); v = (di + ei) * (S / 1.414); X.card(c, base_i, u, v, fm, w)
            else:
                Wd = L * .27; X.card(c, base_i - ei * Wd / 2, ei * Wd, di * L, fm, w)


@style("extras", "fur_trim", doc="Fur trim pieces: a thick fur collar round the neck base, cuffs at the wrists, a hem ring round the skirt and/or fur pads over the shoulders.",
       options={"where": "collar | cuffs | hem | shoulders | list of these | all (default collar)", "fur": "white | wolf | bear | grey | cream | tiger | leopard | sheepskin (default white)", "tint": "hex multiplied on the fur (optional)", "thick": "scale (default 1)", "hem": "hem height of the reference male m (default .52)"})
def fur_trim(c, o):
    wh = o.get("where", "collar"); wh = ["collar", "cuffs", "hem", "shoulders"] if wh == "all" else ([wh] if isinstance(wh, str) else list(wh)); k = float(o.get("thick", 1.0))
    name = str(o.get("fur", "white")); name = {"sheepskin": "sheepskin"}.get(name, "fur_" + name if not name.startswith("fur_") and name != "sheepskin" else name)
    fur = c.use("trim_" + name, name if name in M.PRESETS else "fur_white", tint=(o.get("tint") if o.get("tint") else None))
    rng = np.random.default_rng(7)
    def fluff(n, r): return [r * (1 + .1 * math.sin(i * 2.3) + .07 * math.sin(i * 5.1 + 1)) for i in range(n)]
    if "collar" in wh:
        w = X.W(c, "chest"); z0 = c.P["neck"].z - .075; pts = []
        for i in range(70):
            t = -math.pi + 2 * math.pi * i / 70; pts.append(c.torso_point(z0 + .012 * math.cos((t - math.pi) / 2) ** 2, t, .04))
        pts = _smooth(pts, 4); c.b.tube(pts, fluff(len(pts), .034 * k), fur, w, 10, closed=True)
    if "cuffs" in wh:
        for s in "lr":
            ctr = c.P["la_" + s].lerp(c.P["hand_" + s], .9); ax = c.P["hand_" + s] - c.P["la_" + s]
            X.ring(c, ctr, ax, .052, .019 * k, fur, X.W(c, "la_" + s), seg=18, tseg=8)
    if "hem" in wh:
        w = X.W(c, "pelvis"); z = c.Z(float(o.get("hem", .52))); pts = []
        for i in range(70):
            t = -math.pi + 2 * math.pi * i / 70; pts.append(c.torso_point(c.Z(.9), t, .11 + .1 * (c.Z(.9) - z) / .4))
        pts = [V((p.x, p.y, z)) for p in _smooth(pts, 3)]; c.b.tube(pts, fluff(len(pts), .03 * k), fur, w, 10, closed=True)
    if "shoulders" in wh:
        for s, sg in (("l", 1), ("r", -1)):
            a = c.P["clav_" + s]; b_ = c.P["ua_" + s]; w = X.W(c, "clav_" + s)
            path = [a + V((-sg * .05, .0, .075)), a.lerp(b_, .5) + V((0, .0, .1)), b_ + V((sg * .035, 0, .098))]
            c.b.tube(path, [.032 * k, .04 * k, .036 * k], fur, w, 9)
