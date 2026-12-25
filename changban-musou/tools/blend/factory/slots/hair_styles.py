"""Hair styles that build their own geometry (solid, alpha free) from the strand textures hair_straight, hair_wavy, hair_coarse_white, hair_braided.

Every style is a composition of parts: `cap` (a scalp shell fitted to any head by rays from the skull centre, hairline per style), `knot` / `bun`
(surfaces of revolution), `strand` locks (flattened tubes that are integrated under gravity and pushed out of the body: ponytails, loose hair,
braids, side locks), and ornaments (pins, flowers, ribbons).  Hair that hangs is skinned head -> neck -> chest -> spine so it follows the body.

Common options (every style):
  color     hex / palette key / word               hair colour            grey   0..1  mix toward grey (temples go grey first in `grey_temples`)
  sheen     hex  tints the colour a little         volume 0.5..2  thickness of the scalp shell        hairline  normal | low | high | top | back
  length    metres-free: word (nape shoulder chest mid_back waist hip) or 0..1 (0 nape, 1 hip)   side  left | right | both   (where a style has sides)
  pin / pins / ties / ribbon / wrap / flowers   ornament colours (hex or word gold silver bronze jade red ...)
  texture   straight | wavy | white | curly   strand map (default by colour: white hair uses the coarse white map)
Shared with the headgear: c.shared['hair_top'] (height of the hair volume above the scalp, m), ['hair_knot'] (z of the top of the knot or bun, or None),
['hair_tail'] (lowest hair point z), ['hair_back'] (max y of hair behind the head), ['hair_covered'] (cap not built because a helmet covers the head).
`under_headgear: true` keeps only what sticks out below a helmet (tails, braids, locks).  Headgear styles are looked up in hair.COVERS.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, headlib as H
from .. import core
from ..core import hexc
from ..geo import ss
from . import hair as HR

HL = {      # hairline: |azimuth| degrees -> height above the eyes (m).  0 = front, 90 = above the ear, 180 = back of the head
    "normal": [(0, .09), (22, .086), (42, .074), (62, .054), (82, .036), (100, .034), (122, -.012), (150, -.06), (180, -.074)],
    "low": [(0, .052), (25, .054), (50, .048), (75, .036), (100, .032), (122, -.012), (150, -.058), (180, -.07)],
    "high": [(0, .1), (22, .098), (42, .09), (62, .076), (82, .064), (100, .06), (122, .03), (150, .0), (180, -.02)],
    "top": [(0, .098), (30, .1), (55, .095), (80, .088), (100, .084), (122, .075), (150, .06), (180, .055)],
    "back": [(0, .088), (22, .084), (42, .072), (62, .052), (82, .034), (100, .03), (122, -.04), (150, -.095), (180, -.11)],
    "tight": [(0, .084), (22, .08), (42, .07), (62, .054), (82, .042), (100, .042), (122, .02), (150, .0), (180, -.01)],
}


def edge_z(c, th, hairline="normal"):
    t = abs(math.degrees(th)); tab = HL.get(hairline, HL["normal"])
    return c.eye_z + float(np.interp(t, [a for a, _ in tab], [b for _, b in tab]))


def covers(c, o):
    """'none' | 'cap' | 'full' for the headgear of this hero (table hair.COVERS), and whether the headgear builds its own knot."""
    st = None
    for k in ("headgear", "helmet", "head", "hat", "headwear"):
        if k in c.app:
            n = core.norm_slot(c.app[k]); st = n.get("style") if n else "none"; break
    cv = HR.COVERS.get(st, "none") if st else "none"
    if o.get("headgear_covers") in ("full", "cap", "none"): cv = o["headgear_covers"]
    if o.get("under_headgear"): cv = "full"
    return cv, (st in HR.OWNS_KNOT)


def hmat(c, o, kind=None, name="hair_main"):
    kind = o.get("texture") or kind or "straight"
    kind = {"grey": "white", "gray": "white", "dense": "straight"}.get(kind, kind)
    return H.hair_mat(c, o, kind, name)


def crown_pt(c, back=0.0, left=0.0):
    x = c.head_c[0] + left
    h = c.T_head.ray_cast(V((x, c.head_c[1] + back, c.head_top + .3)), V((0, 0, -1)), .6)
    return h[0] if h[0] else V((x, c.head_c[1] + back, c.head_top))


def cap(c, o, mat, hairline=None, vol=.008, off0=.0028, ncol=48, nrow=9, drop=None):
    """Scalp shell.  hairline: table key.  vol: extra thickness over the skull (scaled by o.volume).  drop: optional f(th) metres added to the edge height."""
    hairline = o.get("hairline", hairline or "normal"); vol *= float(o.get("volume", 1.0))
    sc = H.sk(c); tt = np.linspace(-math.pi, math.pi, ncol + 1); rows = []; ph0 = []
    for th in tt:
        z = edge_z(c, th, hairline) + (drop(th) if drop else 0)
        r = c.R_head(z, th); ph0.append(math.atan2(z - sc.z, max(r, .05)))
    for k in range(nrow + 1):
        s = k / nrow; row = []
        for th, p0 in zip(tt, ph0):
            ph = p0 + (math.pi / 2 - p0) * s ** .85
            r = H.ray_out(c, th, ph) + off0 + vol * ss(0, .4, s)
            row.append(H.sph(c, th, ph, r))
        rows.append(row)
    uv = [[((th + math.pi) * .085, (k / nrow) * .14) for th in tt] for k in range(nrow + 1)]
    c.b.grid(rows, uv, H.head_w(c), mat, ref=sc)
    c.shared["hair_top"] = off0 + vol
    return rows


def knot(c, mat, base, axis, r, h, kind="knot", seg=22, xdir=(1, 0, 0), sx=1.0):
    """Topknot (kind 'knot': waist-bound bulb with a tapered tip), 'bun' (ball), 'tall' (slender), 'coil' (flat spiral disc)."""
    if kind == "bun":
        prof = [(.0005, -.5 * r * .3), (r * .55, -r * .2), (r * .93, r * .35), (r, r * .9), (r * .88, r * 1.5), (r * .5, r * 1.9), (.0005, r * 2.0)]
        prof = [(a, b * h / (r * 2.0)) for a, b in prof]
    elif kind == "tall":
        prof = [(r * .6, -.004), (r * .9, 0), (r * .75, h * .3), (r * .98, h * .52), (r * .7, h * .74), (r * .32, h * .92), (.0005, h)]
    elif kind == "coil":
        prof = [(r * .8, -.004), (r, 0), (r * .95, h * .3), (r * .8, h * .62), (r * .5, h * .85), (r * .2, h * .97), (.0005, h)]
    else:
        prof = [(r * .75, -.004), (r * .95, 0), (r * .78, h * .24), (r, h * .5), (r * .78, h * .74), (r * .42, h * .93), (.0005, h)]
    H.blob(c, mat, base, axis, prof, None, seg, xdir, sx)


def band_at(c, base, axis, r, mat, h=.014, up=.0):
    ax = V(axis).normalized()
    H.blob(c, mat, V(base) + ax * up, ax, [(r * 1.0, 0), (r * 1.09, .002), (r * 1.09, h - .002), (r * 1.0, h)], None, 20, (1, 0, 0))


def guan(c, base, axis, r, mat):
    """Small gold hair crown cup around a knot with a pin through it."""
    ax = V(axis).normalized()
    H.blob(c, mat, V(base) + ax * .004, ax, [(r * 1.04, 0), (r * 1.3, .006), (r * 1.18, .017), (r * .86, .021), (r * .84, .019)], None, 22, (1, 0, 0))
    u = ax.cross(V((1, 0, 0))).normalized() if abs(ax.x) < .9 else V((0, 1, 0))
    H.pin(c, V(base) + ax * .012 - V((1, 0, 0)) * r * 1.9, V(base) + ax * .012 + V((1, 0, 0)) * r * 1.9, .0026, mat)


def strand(c, p0, z_end, a0=-70, bend=.14, drift=0.0, off=.02, n=10, front=False, max_len=1.5, sway=0.0, tail_in=0.0):
    """Integrates a hair strand from p0.  a0: start pitch in degrees (0 = horizontally backward, 90 = up, -90 = straight down) bending to hanging
    over `bend` metres of length.  drift: sideways x per metre.  Pushed out of the body by `off` (grows below the neck).  Returns n points."""
    p = V(p0); pts = [V(p)]; total = 0.0; ds = .015; sgn = -1 if front else 1; zn = c.P["neck"].z
    while p.z > z_end and total < max_len:
        k = min(total / bend, 1.0); a = math.radians(a0 + (-90 - a0) * k ** 1.5)
        d = V((drift * (1 - .4 * k) + sway * math.sin(total * 9), sgn * math.cos(a), math.sin(a))).normalized()
        p = p + d * ds; total += ds
        of = .004 + (off - .004) * ss(zn + .05, zn - .08, p.z)
        h = (H.hit_front if front else H.hit_back)(c, p.x, p.z)
        if h is not None and p.z < c.head_top - .04:
            p.y = min(p.y, h - of) if front else max(p.y, h + of)
        pts.append(V(p))
    A = np.array([tuple(q) for q in pts]); seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))])
    if seg[-1] < 1e-5: return pts
    ss_ = np.linspace(0, seg[-1], n)
    return [V(tuple(float(np.interp(s_, seg, A[:, i])) for i in range(3))) for s_ in ss_]


def tapered(n, r0, r1=.0012, mid=1.0, pow_=1.0):
    return [max(r1, (r0 * mid if 0 < i < n - 1 else r0) * (1 - (i / (n - 1)) ** pow_) + r1) for i in range(n)]


def lock_from(c, mat, p0, z_end, r0, a0=-70, bend=.14, drift=0.0, off=.02, n=10, front=False, flat=.45, sway=0.0, side=(1, 0, 0), rtip=.002, seg=6, weight=None, pow_=1.4):
    path = strand(c, p0, z_end, a0, bend, drift, off, n, front, sway=sway)
    rad = [max(rtip, r0 * (1 - (i / (len(path) - 1)) ** pow_ * (1 - rtip / r0))) for i in range(len(path))]
    H.lock(c, mat, path, rad, flat, weight or H.hang_w(c), seg, side)
    c.shared["hair_tail"] = min(c.shared.get("hair_tail", 9), min(p.z for p in path))
    c.shared["hair_back"] = max(c.shared.get("hair_back", 0), max(p.y for p in path))
    return path


def ornaments(c, o, at, axis, r=.03, kinds=("pin",)):
    """Pins, ribbons, flowers around a knot / bun at `at` (axis = knot axis)."""
    ax = V(axis).normalized(); side = V((1, 0, 0))
    pc = H.color(c, o.get("pin") or o.get("pins"), "#c8923a") if (o.get("pin") or o.get("pins")) else None
    if pc and "pin" in kinds:
        pm = c.use("hair_pin", "trim", tint=pc if pc.startswith("#") else None) if True else None
        cnt = int(o.get("pin_count", 1)); cnt = max(1, cnt)
        for i in range(cnt):
            k = (i - (cnt - 1) / 2) * .45
            d = (side * math.cos(k) + V((0, math.sin(k), 0)))
            H.pin(c, at - d * r * 1.8 + ax * r * .6, at + d * r * 2.2 + ax * r * .6 + V((0, 0, k * .01)), .0026, pm)
    rb = o.get("ribbon") or o.get("ties") or o.get("cord")
    if rb and "ribbon" in kinds:
        col = H.color(c, rb, "#1c3f7a"); rm = c.use("hair_ribbon", "silk", tint=col, tex="linen", sway=0)
        for i, sgn in enumerate((1, -1)):
            p0 = at + V((sgn * .012, .01, -.004)); p1 = p0 + V((sgn * .01, .02, -.02))
            c.cloth("ribbon", "head", [p0, p1], float(o.get("ribbon_len", .55)) - i * .08, [.028, .04], rm)
    fl = o.get("flowers") or o.get("flower")
    if fl and "flower" in kinds:
        col = H.color(c, fl, "#e87a9c")
        for i in range(int(o.get("flower_count", 2))):
            a = (i - .5) * 1.1; pos = at + side * math.sin(a) * r * 1.15 + V((0, math.cos(a) * r * .55, r * .35))
            H.flower(c, pos, V((math.sin(a), .5, .8)), .013, col)


def build_cap(c, o, hairline="normal", vol=.008, drop=None, kind=None, name="hair_main"):
    cv, owns = covers(c, o)
    mat = hmat(c, o, kind, name)
    c.shared["hair_covered"] = cv
    if cv == "full": return mat, cv, owns, None
    rows = cap(c, o, mat, hairline, vol * (.5 if cv == "cap" else 1.0), drop=drop)
    return mat, cv, owns, rows


def _crown_axis(tilt):
    return V((0, tilt, 1)).normalized()


def _knot_top(c, o, mat, cv, owns, back=.034, r=.03, h=.07, kind="knot", tilt=.4, wrap=True, crown=None):
    if cv == "full" or owns: return None
    base = crown_pt(c, back) + V((0, 0, float(o.get("volume", 1)) * .006)); ax = _crown_axis(tilt)
    h = float(o.get("knot_h", h)); r = float(o.get("knot_r", r))
    knot(c, mat, base, ax, r, h, kind)
    wc = o.get("wrap")
    if wc and wc is not True:
        band_at(c, base, ax, r * .95, c.use("hair_wrap", "linen", tint=H.color(c, wc, "#4a2c24")), .016, .004)
    cr = o.get("crown")
    if crown or (cr and cr not in ("none", False)):
        guan(c, base + ax * .004, ax, r, c.use("hair_crown", "trim", tint=H.color(c, cr if isinstance(cr, str) else "gold", "#c8923a")))
    ornaments(c, o, base + ax * h * .55, ax, r, ("pin", "ribbon"))
    c.shared["hair_knot"] = float((base + ax * h).z)
    return base


def _loose_strands(c, o, mat, base, ax, n, r=.03, length=.12):
    """Loose stiff strands that stick out of a knot (messy / wild)."""
    rng = c.rng
    for i in range(int(n)):
        a = rng.uniform(0, 2 * math.pi); d = V((math.cos(a), math.sin(a) * .8, 0)); up = rng.uniform(.3, 1.1)
        p0 = base + d * r * .6 + ax * rng.uniform(.01, .05)
        path = [p0, p0 + d * length * .3 + ax * length * up * .5, p0 + d * length * .62 + ax * length * up * .55, p0 + d * length * .9 + ax * length * up * .25, p0 + d * length * 1.0 + V((0, 0, -length * .3))]
        H.lock(c, mat, path, [.0105, .0095, .0075, .005, .0015], .6, H.head_w(c), 5, d.orthogonal())


def _long_back(c, o, mat, z_end, width=.074, nlock=11, a0=-80, off=.03, rad=.027, spread=.4, z_top_off=-.05, jag=.045, rise=.0):
    """Curtain of overlapping locks over the back of the head, down the back to z_end."""
    rng = np.random.default_rng(int(o.get("seed", 5))); out = []
    for j in range(nlock):
        a = j / (nlock - 1) * 2 - 1
        th = math.pi - a * 1.25                                   # around the back of the head
        zt = c.eye_z + z_top_off + .045 * (1 - abs(a)) * .3
        r = c.R_head(zt, th) + .006
        p0 = V((c.head_c[0] + math.sin(th) * r, c.head_c[1] - math.cos(th) * r, zt))
        ze = z_end + jag * (rng.random() - .5) - .05 * abs(a) ** 2
        lock_from(c, mat, p0, ze, rad * (1 + .25 * (1 - abs(a))), a0=a0, bend=.16, drift=a * spread * .28, off=off + .012 * (1 - abs(a)), n=12, flat=.5, rtip=.014, seg=6, pow_=3.0)


def _side_locks(c, o, mat, z_end, front=True, drop_ear=.03, count=1, r=.012):
    for sgn in (1, -1):
        for i in range(count):
            th = sgn * math.radians(88 + i * 8); z0 = c.eye_z + .03 - i * .015
            rr = c.R_head(z0, th) + .004
            p0 = V((c.head_c[0] + math.sin(th) * rr, c.head_c[1] - math.cos(th) * rr + .006, z0))
            lock_from(c, mat, p0, z_end, r, a0=-80, bend=.08, drift=sgn * .22, off=.028, n=10, front=front, flat=.5, rtip=.005, seg=5, pow_=2.0)


# ------------------------------------------------------------------------------------------------------------------------------ styles
@style("hair", "crop", doc="Short cropped hair: a tight scalp shell, hairline normal (soldier, scholar under a cap, helmet-friendly).",
       options={"color": "hex", "grey": "0..1", "volume": "0.5..2", "hairline": "normal|low|high|top|back|tight"})
def crop(c, o):
    build_cap(c, o, "tight", .006)


@style("hair", "bristle", doc="Very short stiff bristle crop for veterans (cap only, thin, strand map coarse).",
       options={"color": "hex", "grey": "0..1"})
def bristle(c, o):
    build_cap(c, dict(o, texture=o.get("texture", "white") if (o.get("grey") or 0) > .6 else None), "tight", .003)


@style("hair", "topknot", doc="Scalp shell with a topknot on the crown: options knot_h, knot_r, tilt, wrap (band colour), crown (gold guan cup), pin, tail (length of a loose tail down the back), loose (stiff loose strands).",
       options={"color": "hex", "knot_h": "m", "knot_r": "m", "wrap": "hex", "crown": "bool|hex", "pin": "hex|gold|silver", "tail": "0..1 or word", "loose": "count of stiff strands", "ribbon": "hex", "grey": "0..1"})
def topknot(c, o):
    mat, cv, owns, _ = build_cap(c, o, "normal", .007)
    b = _knot_top(c, o, mat, cv, owns, back=.03, r=.026, h=.06, kind="knot", tilt=.45)
    if b is not None:
        ax = _crown_axis(.45)
        if o.get("loose"): _loose_strands(c, o, mat, b + ax * .01, ax, o["loose"], .026, .06)
    if o.get("tail") or o.get("tail_len"):
        _tail(c, o, mat, cv, owns, float(o.get("tail_back", .036)))


def _tail(c, o, mat, cv, owns, back=.036, r=.024, a0=20):
    ze = H.parse_len(c, o.get("tail", o.get("tail_len", o.get("length"))), c.Z(1.3)); base = crown_pt(c, back)
    p0 = base + V((0, .012, -.003)); cnt = int(o.get("tail_locks", 3))
    for i in range(cnt):
        sgn = (i - (cnt - 1) / 2)
        lock_from(c, mat, p0 + V((sgn * .008, 0, 0)), ze + sgn * .02 * (i % 2), r * (1 - .12 * abs(sgn)), a0=a0 - 6 * abs(sgn), bend=.2, drift=sgn * .05, off=.026, n=14, flat=.7, rtip=.009, seg=6, sway=0, pow_=3.0)


@style("hair", "ponytail", doc="Ponytail tied at the back (pos: high | mid | low), falls to `length`; options cord, flame_tips (jagged tips), side_locks count.",
       options={"color": "hex", "pos": "high|mid|low", "length": "0..1 or word", "cord": "hex", "flame_tips": "bool", "side_locks": "0..3", "wrap": "hex", "locks": "strand count"})
def ponytail(c, o):
    pos = o.get("pos", "mid"); mat, cv, owns, _ = build_cap(c, o, "normal", .007)
    ze = H.parse_len(c, o.get("length"), c.Z(1.22))
    el = {"high": .075, "mid": .035, "low": -.005}.get(pos, .035)
    th = math.pi; zt = c.eye_z + el; rr = c.R_head(zt, th)
    tie = V((c.head_c[0], c.head_c[1] + rr + .012, zt))
    a0 = {"high": 55, "mid": 30, "low": 5}.get(pos, 30)
    cnt = int(o.get("locks", 7)); flame = o.get("flame_tips")
    for i in range(cnt):
        s = (i - (cnt - 1) / 2) / max((cnt - 1) / 2, 1)
        zi = ze + (.06 * (i % 2) - .03) + (-.05 * (1 - abs(s)) if flame else 0)
        lock_from(c, mat, tie + V((s * .006, 0, 0)), zi, .024 * (1 - .12 * abs(s)), a0=a0 - 5 * abs(s), bend=.22, drift=s * .06, off=.03, n=14, flat=.7, rtip=.003 if flame else .012, seg=6, pow_=1.3 if flame else 3.2)
    cord = o.get("cord") or o.get("wrap") or o.get("ribbon")
    ax = V((0, .9, -.3)).normalized()
    cm = c.use("hair_cord", "silk", tint=H.color(c, cord, "#7a2a20"), tex="linen", sway=0)
    H.blob(c, cm, tie - ax * .006, ax, [(.0165, 0), (.0185, .003), (.0185, .016), (.0165, .02)], None, 14, (1, 0, 0))
    c.shared["hair_knot"] = None
    _side_strands(c, o, mat)


def _side_strands(c, o, mat):
    n = o.get("side_locks")
    if isinstance(n, dict): n = n.get("count", 2)
    if n in (None, False, 0): return
    n = int(n) if not isinstance(n, bool) else 1
    _side_locks(c, o, mat, c.Z(float(o.get("side_len", 1.36))), True, count=max(1, n // 2 if n > 1 else 1), r=.0095)


@style("hair", "long_loose", doc="Long loose hair to the back (length), centre or side parting, two side locks in front of the ears; grey/white colours switch the strand map.",
       options={"color": "hex", "grey": "0..1", "length": "0..1 or word (default mid_back)", "side_locks": "count", "volume": "0.5..2", "hairline": "normal|low|high", "topknot": "bool (small knot on the crown)", "crown": "bool|hex", "pin": "hex", "spread": "0..1 sideways flare"})
def long_loose(c, o):
    mat, cv, owns, _ = build_cap(c, o, "back", .008, kind=o.get("texture"))
    ze = H.parse_len(c, o.get("length"), c.Z(1.18))
    _long_back(c, o, mat, ze, spread=float(o.get("spread", .4)), nlock=int(o.get("locks", 11)))
    if o.get("topknot"): _knot_top(c, o, mat, cv, owns, back=.02, r=.024, h=.05, kind="knot", tilt=.3)
    _side_locks(c, o, mat, c.Z(float(o.get("side_len", 1.33))), True, count=1, r=.015) if o.get("side_locks", True) else None


@style("hair", "braids", doc="Scalp shell and braids: `count` 1 (down the back), 2 (twin braids over the chest, steppe style) or 3; options ties (colour of the cord), length, beads.",
       options={"color": "hex", "count": "1|2|3", "length": "0..1 or word", "ties": "hex", "pin": "hex", "front": "bool braids hang in front (default for count 2)"})
def braids(c, o):
    mat, cv, owns, _ = build_cap(c, o, "back", .007)
    bm = hmat(c, o, "braid", "hair_braid")
    n = int(o.get("count", 2)); ze = H.parse_len(c, o.get("length"), c.Z(1.3)); front = o.get("front", n == 2)
    tm = c.use("hair_ties", "leather_dark", tint=H.color(c, o.get("ties"), "#7a5a3a"))
    spots = {1: [0.0], 2: [-1, 1], 3: [-1, 0, 1]}.get(n, [-1, 1])
    for s in spots:
        if front:
            th = s * math.radians(100); zt = c.eye_z - .02
            rr = c.R_head(zt, th) + .004; p0 = V((c.head_c[0] + math.sin(th) * rr, c.head_c[1] - math.cos(th) * rr + .01, zt))
            pts = strand(c, p0, ze, -80, .09, drift=s * .5, off=.04, n=18, front=True)
        else:
            th = math.pi + s * math.radians(32); zt = c.eye_z - .03
            rr = c.R_head(zt, th) + .004; p0 = V((c.head_c[0] + math.sin(th) * rr, c.head_c[1] - math.cos(th) * rr, zt))
            pts = strand(c, p0, ze, -50, .1, drift=s * .08, off=.04, n=18)
        k = len(pts); tw = [1 + .13 * math.sin(i * 2.6) for i in range(k)]
        H.lock(c, bm, pts, [.017 * (1 - .35 * i / k) for i in range(k)], .85, H.hang_w(c), 8, (1, 0, 0), 1.0, tw)
        end = pts[-1]; H.blob(c, tm, end + V((0, 0, .012)), V((0, 0, -1)), [(.012, 0), (.0135, .003), (.0135, .016), (.01, .019)], H.hang_w(c), 10)
        c.shared["hair_tail"] = min(c.shared.get("hair_tail", 9), end.z)
    if o.get("pin"):
        pm = c.use("hair_pin", "trim", tint=H.color(c, o.get("pin"), "#c8923a"))
        a = crown_pt(c, -.0) + V((-.03, .06, -.06)); H.pin(c, a, a + V((.06, .02, .0)), .0026, pm)


def _ball_bun(c, o, mat, th_deg, z_off, r, out=.02, up=.0):
    th = math.radians(th_deg); zt = c.eye_z + z_off; rr = c.R_head(zt, th)
    d = V((math.sin(th), -math.cos(th), 0)); p = V((c.head_c[0], c.head_c[1], zt)) + d * (rr + out)
    p.z += up
    H.blob(c, mat, p - d * .01, (d * .5 + V((0, 0, .5 + up * 6))).normalized(), [(.0005, -.01), (r * .75, -.006), (r, r * .5), (r * .95, r * 1.2), (r * .6, r * 1.8), (.0005, r * 2.0)], None, 20)
    return p, d


@style("hair", "twin_buns", doc="Two high round buns on the sides of the crown (height `high`/`mid`/`low`), pins and ribbons, side locks and an optional loose fall to the back.",
       options={"color": "hex", "bun_r": "m", "pos": "high|mid|low", "pin": "hex", "ribbon": "hex", "side_locks": "bool", "fall": "0..1 or word loose hair behind (default none)", "flowers": "hex"})
def twin_buns(c, o):
    mat, cv, owns, _ = build_cap(c, o, "normal", .007)
    if cv == "full": return
    pos = o.get("pos", "high"); z_off, th, up = {"high": (.085, 50, .02), "mid": (.06, 70, .0), "low": (.02, 85, -.01)}[pos]
    r = float(o.get("bun_r", .036))
    for s in (1, -1):
        p, d = _ball_bun(c, o, mat, s * th, z_off, r, out=.004, up=up)
        # band under the bun
        ornaments(c, dict(o, ribbon=o.get("ribbon") or o.get("ties")), p + d * 0 + V((0, 0, r * .6)), d, r, ("ribbon", "flower"))
        pc = o.get("pin") or o.get("pins")
        if pc:
            pm = c.use("hair_pin", "trim", tint=H.color(c, pc, "#c4d2e0"))
            H.pin(c, p + V((0, .02, r * 1.5)) + d * r, p + V((0, -.02, r * .4)) - d * r * .1, .0024, pm)
    c.shared["hair_knot"] = float(c.eye_z + z_off + r * 2.3)
    if o.get("fall"): _long_back(c, o, mat, H.parse_len(c, o.get("fall"), c.Z(1.2)), nlock=7)
    if o.get("side_locks", True): _side_locks(c, o, mat, c.Z(float(o.get("side_len", 1.3))), True, count=1, r=.0085)


@style("hair", "court_bun", doc="Elaborate court hair: a tall chignon on the crown (swept to the `side` if set), hair sticks, flowers, a comb, ribbons, drooping side strands and an optional fall of loose hair.",
       options={"color": "hex", "side": "none|left|right", "pin": "hex (hair sticks)", "pin_count": "1..4", "flowers": "hex", "comb": "hex", "ribbon": "hex", "fall": "0..1 or word", "bun_r": "m", "droop": "bool (default true)", "beads": "hex"})
def court_bun(c, o):
    mat, cv, owns, _ = build_cap(c, o, "normal", .008)
    sd = {"left": 1, "right": -1}.get(o.get("side"), 0)
    base = crown_pt(c, .012 + .0 * sd) + V((sd * .02, 0, .004)); r = float(o.get("bun_r", .044))
    if cv != "full":
        ax = V((sd * .35, .22, 1)).normalized()
        H.blob(c, mat, base - ax * .01, ax, [(.0005, -.004), (r * .66, 0), (r, r * .55), (r * 1.02, r * 1.2), (r * .86, r * 1.85), (r * .5, r * 2.35), (.0005, r * 2.5)], None, 24, (1, 0, 0), 1.18)
        for i in range(3):           # coil lines of the chignon
            a = i * 2.1; pts = [base + ax * r * (.55 + .6 * j / 7) + (V((1, 0, 0)) * math.cos(a + j * .7) + V((0, 1, 0)) * math.sin(a + j * .7)) * r * (1.02 - .06 * j / 7) for j in range(9)]
            H.lock(c, mat, pts, [.0055] * 9, .7, H.head_w(c), 5, ax)
        ornaments(c, o, base + ax * r * 1.2, ax, r, ("pin", "ribbon", "flower"))
        if o.get("comb"):
            cm = c.use("hair_comb", "trim", tint=H.color(c, o.get("comb"), "#c8923a"))
            b0 = base + V((0, -r * 1.05, r * .9))
            for k in range(-2, 3): H.pin(c, b0 + V((k * .009, 0, 0)), b0 + V((k * .01, -.012, .03)), .0016, cm, False)
            c.b.tube([b0 + V((-.022, 0, .002)), b0 + V((.022, 0, .002))], .0035, cm, H.head_w(c), 6)
        if o.get("beads"):
            bm = c.use("hair_beads", "pearls")
            for k in range(7):
                p = base + V((-r * 1.15, -.004, r * .4 - k * .012)); H.blob(c, bm, p, V((0, 0, 1)), [(.0005, -.004), (.005, 0), (.0005, .006)], None, 8)
        c.shared["hair_knot"] = float((base + ax * r * 2.5).z)
    if o.get("droop", True): _side_locks(c, o, mat, c.Z(float(o.get("side_len", 1.34))), True, count=1, r=.0085)
    if o.get("fall"): _long_back(c, o, mat, H.parse_len(c, o.get("fall"), c.Z(1.1)), nlock=7)


@style("hair", "low_bun", doc="Low fallen-horse bun at the nape or to one `side`, the rest of the hair falls down the back to `fall`; hair sticks and ribbon optional.",
       options={"color": "hex", "side": "left|right|none", "fall": "0..1 or word", "pin": "hex", "ribbon": "hex", "flowers": "hex", "bun_r": "m"})
def low_bun(c, o):
    mat, cv, owns, _ = build_cap(c, o, "back", .008)
    sd = {"left": 1, "right": -1}.get(o.get("side", "right"), 0); r = float(o.get("bun_r", .042))
    th = math.pi - sd * math.radians(50) if sd else math.pi; zt = c.eye_z - .035; rr = c.R_head(zt, th)
    p = V((c.head_c[0] + math.sin(th) * (rr + .012), c.head_c[1] - math.cos(th) * (rr + .012), zt)); d = V((math.sin(th), -math.cos(th), 0))
    if cv != "full":
        H.blob(c, mat, p - d * .012, (d + V((0, 0, .45))).normalized(), [(.0005, -.004), (r * .7, 0), (r, r * .6), (r * .98, r * 1.3), (r * .6, r * 1.9), (.0005, r * 2.1)], None, 22, (1, 0, 0), 1.15)
        ornaments(c, o, p + d * r * .6 + V((0, 0, r * .8)), d, r, ("pin", "ribbon", "flower"))
    ze = H.parse_len(c, o.get("fall", o.get("length")), c.Z(1.2))
    _long_back(c, o, mat, ze, nlock=9, spread=.3)
    _side_locks(c, o, mat, c.Z(1.36), True, count=1, r=.0085)


@style("hair", "snake_bun", doc="Spirit-snake bun: a high spiral coil on the crown (three turns) and the rest loose to `fall` (waist); optional pins, flowers.",
       options={"color": "hex", "fall": "0..1 or word", "pin": "hex", "flowers": "hex", "turns": "2..4"})
def snake_bun(c, o):
    mat, cv, owns, _ = build_cap(c, o, "normal", .007)
    base = crown_pt(c, .03) + V((0, 0, .005)); ax = V((0, .55, 1)).normalized()
    if cv != "full":
        side = ax.cross(V((1, 0, 0))).normalized(); fw = V((1, 0, 0))
        turns = float(o.get("turns", 3)); N = 30; pts = []; rad = []
        for i in range(N + 1):
            t = i / N; a = t * turns * 2 * math.pi; rr = .036 * (1 - .78 * t) + .006
            p = base + ax * (.012 + .066 * t ** .8) + (fw * math.cos(a) + side * math.sin(a)) * rr
            pts.append(p); rad.append(.0145 * (1 - .55 * t) + .004)
        H.lock(c, mat, pts, rad, .95, H.head_w(c), 8, ax)
        H.blob(c, mat, base - ax * .006, ax, [(.0005, 0), (.03, .004), (.034, .02), (.03, .036), (.0005, .042)], None, 18)
        ornaments(c, o, base + ax * .045, ax, .03, ("pin", "flower", "ribbon"))
        c.shared["hair_knot"] = float((base + ax * .085).z)
    ze = H.parse_len(c, o.get("fall", o.get("length")), c.Z(1.0)); _long_back(c, o, mat, ze, nlock=11)
    _side_locks(c, o, mat, c.Z(1.34), True, count=1, r=.0085)


@style("hair", "mane", doc="Wild mane (barbarians): thick scalp shell, a big knot on top and heavy curly locks falling to the shoulders in all directions; `curl` 0..1, `knot` bool.",
       options={"color": "hex", "length": "0..1 or word (default shoulder)", "curl": "0..1", "knot": "bool (default true)", "crown": "bool|hex", "wild": "0..1 stray locks", "grey": "0..1"})
def mane(c, o):
    o = dict(o); o.setdefault("texture", "wavy" if float(o.get("curl", .7)) < .8 else "curly")
    mat, cv, owns, _ = build_cap(c, o, "low", .012)
    ze = H.parse_len(c, o.get("length"), c.Z(1.4)); rng = np.random.default_rng(int(o.get("seed", 11)))
    n = int(10 + 12 * float(o.get("wild", .6)))
    for i in range(n):
        th = math.radians(rng.uniform(98, 262)) * (1 if i % 2 else -1); zt = c.eye_z + rng.uniform(-.03, .06)
        rr = c.R_head(zt, th) + .004; p0 = V((c.head_c[0] + math.sin(th) * rr, c.head_c[1] - math.cos(th) * rr, zt))
        d = V((math.sin(th), -math.cos(th), 0)); L = rng.uniform(.11, .2) + max(c.eye_z - ze, 0) * .18; path = []
        for k in range(9):
            t = k / 8; out = .05 * math.sin(min(t * 1.6, 1) * 1.4) + .02 * t
            path.append(p0 + d * out + V((.012 * math.sin(t * 5 + i), .012 * math.cos(t * 4 + i), -L * t ** 1.15)))
        H.lock(c, mat, path, [.024 * (1 - .55 * k / 8) + .004 for k in range(9)], .6, H.head_w(c), 6, d.orthogonal())
        c.shared["hair_tail"] = min(c.shared.get("hair_tail", 9), min(p.z for p in path))
    if o.get("knot", True): _knot_top(c, o, mat, cv, owns, back=.01, r=.046, h=.085, kind="bun", tilt=.2)
    ornaments(c, o, crown_pt(c, .01) + V((0, 0, .05)), V((0, 0, 1)), .04, ("pin", "flower"))


@style("hair", "shaved_braids", doc="Steppe / Qiang style: shaved sides, a hair patch on the top, two or three braids behind the ears and a short forelock; options count, length, ties, beads.",
       options={"color": "hex", "count": "2|3", "length": "0..1 or word", "ties": "hex", "forelock": "bool", "knot": "bool small knot"})
def shaved_braids(c, o):
    mat, cv, owns, _ = build_cap(c, o, "top", .008)
    bm = hmat(c, o, "braid", "hair_braid"); tm = c.use("hair_ties", "leather_dark", tint=H.color(c, o.get("ties"), "#7a2a20"))
    n = int(o.get("count", 2)); ze = H.parse_len(c, o.get("length"), c.Z(1.28))
    for s in ([-1, 1] if n == 2 else [-1, 0, 1]):
        th = math.radians(100 if s else 180) * (s if s else 1) * (1 if s else 1); zt = c.eye_z + .06
        rr = c.R_head(zt, th) + .004; p0 = V((c.head_c[0] + math.sin(th) * rr, c.head_c[1] - math.cos(th) * rr, zt))
        pts = strand(c, p0, ze, -70 if s else -50, .1, drift=s * .45 if s else 0, off=.04, n=17, front=False if s == 0 else False)
        k = len(pts); tw = [1 + .13 * math.sin(i * 2.6) for i in range(k)]
        H.lock(c, bm, pts, [.014 * (1 - .3 * i / k) for i in range(k)], .85, H.hang_w(c), 8, (1, 0, 0), 1.0, tw)
        e = pts[-1]; H.blob(c, tm, e + V((0, 0, .012)), V((0, 0, -1)), [(.011, 0), (.0125, .003), (.0125, .016), (.009, .019)], H.hang_w(c), 10)
        c.shared["hair_tail"] = min(c.shared.get("hair_tail", 9), e.z)
    if o.get("forelock", False) and cv != "full":
        p0 = V((c.head_c[0], c.head_c[1] - c.R_head(c.eye_z + .08, 0) - .002, c.eye_z + .085))
        H.lock(c, mat, [p0, p0 + V((0, -.012, -.025)), p0 + V((0, -.014, -.055)), p0 + V((0, -.012, -.075))], [.016, .015, .011, .002], .5, H.head_w(c), 6, (1, 0, 0))
    if o.get("knot"): _knot_top(c, o, mat, cv, owns, back=.02, r=.024, h=.05)


@style("hair", "messy_knot", doc="High messy knot with several loose strands and a wrap band (pirates, brawlers); options locks (count of loose strands), band, wrap.",
       options={"color": "hex", "locks": "count", "band": "hex (cloth band under the knot)", "wrap": "hex", "grey": "0..1"})
def messy_knot(c, o):
    mat, cv, owns, _ = build_cap(c, o, "low", .009)
    b = _knot_top(c, dict(o, wrap=o.get("band") or o.get("wrap")), mat, cv, owns, back=.022, r=.034, h=.075, kind="bun", tilt=.25)
    if b is not None:
        ax = _crown_axis(.25); _loose_strands(c, o, mat, b + ax * .015, ax, int(o.get("locks", 3)) + 2, .034, .07)
    if o.get("tail", True): _tail(c, dict(o, tail=o.get("tail_len") or .2, tail_locks=2), mat, cv, owns, .03, r=.016, a0=10)


@style("hair", "side_swept", doc="Side-swept hair: the hairline slopes down over one side of the forehead (`side` left|right) and hair falls to the nape or to `length`.",
       options={"color": "hex", "side": "left|right", "length": "0..1 or word", "grey": "0..1"})
def side_swept(c, o):
    sd = 1 if o.get("side", "left") == "left" else -1
    mat, cv, owns, rows = build_cap(c, o, "low", .009, drop=lambda th: -.03 * ss(-.2, 1.0, th * sd) * ss(math.radians(70), math.radians(10), abs(th)) + .012 * ss(0, 1, -th * sd) * ss(math.radians(70), math.radians(10), abs(th)))
    if cv == "full": return
    ze = H.parse_len(c, o.get("length"), c.Z(1.5))
    if ze < c.Z(1.56): _long_back(c, o, mat, ze, nlock=9, rad=.02)


@style("hair", "bangs", doc="Straight fringe over the forehead and loose hair to `length` (bob: chin length, long: to the back) with two side locks; `bob` bool.",
       options={"color": "hex", "length": "0..1 or word", "fringe": "m height of the fringe (0.03..0.06)"})
def bangs(c, o):
    mat, cv, owns, _ = build_cap(c, o, "low", .009, drop=lambda th: -float(o.get("fringe", .03)) * ss(math.radians(40), 0, abs(th)))
    ze = H.parse_len(c, o.get("length"), c.Z(1.42))
    _long_back(c, o, mat, ze, nlock=9, rad=.017, spread=.3)
    _side_locks(c, o, mat, max(ze + .05, c.Z(1.45)), True, count=2, r=.012)


@style("hair", "hair_sticks", doc="Bare scalp shell with two or three crossed hair sticks (scholar / Daoist style): options pin (colour), count.",
       options={"color": "hex", "pin": "hex", "count": "2|3"})
def hair_sticks(c, o):
    mat, cv, owns, _ = build_cap(c, o, "normal", .007)
    base = _knot_top(c, o, mat, cv, owns, back=.03, r=.027, h=.07, kind="tall", tilt=.3)
    if base is not None and not o.get("pin"):
        pm = c.use("hair_pin", "trim"); ax = _crown_axis(.3)
        for k in range(int(o.get("count", 2))):
            a = (k - .5) * .5; d = V((math.cos(a), .0, math.sin(a) * .35)); at = base + ax * .035
            H.pin(c, at - d * .075, at + d * .085, .0027, pm)
