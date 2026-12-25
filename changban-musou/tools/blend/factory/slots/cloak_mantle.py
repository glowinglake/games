"""Cloaks, part A (cloth-sim capes and shoulder mantles): short_cape, half_cloak, fur_cloak, banner_cape, split_cape, hood_shawl, scarf_tails.

Sim capes use the GPU cape shader of the game (kind `cape`, gpu): `col` luma = weave / pattern, `tint` = outer colour, `lining` = inside colour and
the colour the gold embroidered border is mixed from.  Rigid parts (fur collar, hood bundle, rod, yoke, clasp, scarf loop) are skinned to chest / neck.
Lengths: a number (m) or a word measured from the shoulder line down to the body: waist hip thigh knee calf ankle.
Author words accepted: color (alias `outer`), lining, trim, clasp, length, flare, width, pattern (alias `embroidery`), side, fur, hood.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from . import cloak_lib as CL
from . import extras_lib as X
from .. import materials as M
from ..core import hexc, IDX, BONES
from ..geo import ss

LEN_WORDS = {"waist": .95, "hip": .85, "thigh": .70, "knee": .50, "calf": .30, "ankle": .12, "floor": .05}
PATTERN_WORDS = [("cloud", "brocade_cloud"), ("dragon", "brocade_dragon"), ("crane", "brocade_crane"), ("phoenix", "brocade_phoenix"), ("lotus", "brocade_lotus"),
                 ("wave", "brocade_wave"), ("diamond", "brocade_diamond"), ("plum", "brocade_plum"), ("bamboo", "brocade_bamboo"), ("tiger", "brocade_tiger"),
                 ("coin", "brocade_coin"), ("pheasant", "brocade_pheasant"), ("fret", "brocade_keyfret"), ("scroll", "brocade_keyfret"), ("key", "brocade_keyfret"),
                 ("quilt", "quilted"), ("wool", "hemp_coarse"), ("hemp", "hemp_coarse"), ("linen", "linen"), ("silk", "satin"), ("satin", "satin")]


def cloak_len(c, v, default, top_z):
    """Length of a cloak: number (m), height word (waist .. ankle) measured down from the shoulders, or the default."""
    if v is None: return default
    if isinstance(v, str):
        if v in LEN_WORDS: return max(.25, top_z - c.Z(LEN_WORDS[v]))
        try: return float(v)
        except ValueError: return default
    return float(v)


def pattern_set(name):
    """Texture set dict (col, nrm, orm) for a texture set / preset name or an author word like gold_clouds; None when unknown."""
    if not name or name is True: return None
    if name in M.TEXSETS: return M.TEXSETS[name]
    if name in M.PRESETS:
        d = M.PRESETS[name]; return {k: d[k] for k in ("col", "nrm", "orm") if k in d}
    for k, v in PATTERN_WORDS:
        if k in str(name) and v in M.PRESETS: return {k2: M.PRESETS[v][k2] for k2 in ("col", "nrm", "orm") if k2 in M.PRESETS[v]}
    return None


def cape_mat(c, o, outer, lining, pattern=None, name="cape"):
    """Registers the GPU cape descriptor `name` and returns it.  pattern: texture set / word whose luma modulates the outer colour."""
    d = {"shader": "cape", "col": "char/tex/quatrefoil_jacquard_fabric_Diffuse.jpg", "nrm": "char/tex/quatrefoil_jacquard_fabric_nor_gl.jpg", "tint": hexc(outer, 1.0), "lining": hexc(lining, .8)}
    ts = pattern_set(pattern if pattern is not None else (o.get("pattern") or o.get("embroidery")))
    if ts: d["col"] = ts["col"]; d["nrm"] = ts["nrm"]
    if o.get("trim"): d["trim"] = hexc(c.color(o.get("trim"), "#c8923a"))
    c.mats[name] = d; c.slot_of[name] = "cloak"
    return d


def proxy_of(d, outer, pattern_ts=None):
    """Preview material of a GPU cape (char shader) with the same weave."""
    p = M.make("silk", tint=hexc(outer, 1.7)); p["sway"] = 0.0
    if pattern_ts: p.update({k: v for k, v in pattern_ts.items() if k in ("col", "nrm", "orm")})
    return p


def gpu_cape(c, o, pins, L, wt, wb, outer, lining, pattern=None, name="cape", proxy_center=None, **kw):
    d = cape_mat(c, o, outer, lining, pattern, name)
    ts = pattern_set(pattern if pattern is not None else (o.get("pattern") or o.get("embroidery")))
    CL.sheet(c, "cape", "chest", pins, L, [wt, wb], name, gpu=True, proxy_desc=proxy_of(d, outer, ts), proxy_center=proxy_center, **dict(dict(drag=.988, weight=9.8, air=4.2), **kw))


def clasp_of(c, o, default=None, at="front"):
    k = o.get("clasp", default)
    if not k: return
    if k is True: k = "bronze"
    k = str(k)
    if k.startswith("#"): CL.clasp(c, "gold", at, color=k, size=.036)
    elif k in ("jade", "bronze", "gold", "beast"): CL.clasp(c, k, at, size=.036)
    elif k in ("silver", "steel", "iron"): CL.clasp(c, "bronze", at, color="#c9d2de", size=.036)
    else: CL.clasp(c, "gold", at, size=.036)


def neck_ring(c, z, rx, ry, n=48):
    """Elliptical ring path around the neck at height z: front is -Y.  Returns n points, closed by the caller."""
    cy = c.cy(z) if False else c.P["neck"].y
    return [V((math.sin(t) * rx, cy - math.cos(t) * ry, z)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]


def fur_collar(c, mat, w, z=None, rx=.215, ry=.165, r=.05, rng_seed=3, lumps=.35, front_open=False):
    """Thick fur ring lying on the shoulders around the neck base (rigid, chest bone).  Fluffy: radius varies along the ring."""
    z = c.P["neck"].z - .06 if z is None else z; n = 44; rng = np.random.default_rng(rng_seed)
    ph = rng.random(4) * 6.28; path = []; rad = []
    for i, t in enumerate(np.linspace(0, 2 * math.pi, n, endpoint=False)):
        ex = 1 + .10 * math.sin(2 * t + ph[0]); path.append(V((math.sin(t) * rx * ex, c.P["neck"].y + .012 - math.cos(t) * ry * ex, z + .012 * math.sin(3 * t + ph[1]) + (.0 if abs(t - math.pi) > 1.4 else .016))))
        rad.append(r * (1 + lumps * (.5 * math.sin(7 * t + ph[2]) + .3 * math.sin(13 * t + ph[3]))) * (1.18 if abs(t - math.pi) < .9 else 1.0))
    c.b.tube(path, rad, mat, w, 10, flat=(.9, 1.15), closed=True, up=[(0, 0, 1)] * n, uvs=1.0)


def hood_bundle(c, mat, w, z=None, arc=1.35, R=.13, r=.052):
    """Hood hanging down behind the neck (rolled): a fat cloth roll at the back of the shoulders, plus a pointed pouch under it."""
    z = c.P["neck"].z - .075 if z is None else z; path = []; rad = []
    for t in np.linspace(math.pi - arc, math.pi + arc, 15):
        k = abs(t - math.pi) / arc
        path.append(V((math.sin(t) * R * 1.25, c.P["neck"].y - math.cos(t) * R * .95 + .012, z - .02 * k - .03 * (1 - k))))
        rad.append(r * (1 - .45 * k ** 2) * (1 + .12 * math.sin(t * 9)))
    c.b.tube(path, rad, mat, w, 10, flat=(.8, 1.1), up=[(0, 0, 1)] * len(path))
    # pouch: the hood itself, a soft rounded sack hanging down the back from the roll
    top = V((0, c.P["neck"].y + R * .95 + .035, z - .03)); tip = top + V((0, .05, -.16))
    path = [top + (tip - top) * (i / 6) for i in range(7)]
    c.b.tube(path, [.04, .062, .074, .07, .054, .03, .006], mat, w, 12, flat=(1.7, .75), up=[(1, 0, 0)] * 7)


def collar_stand(c, mat, w, height=.07, t0=-2.5, t1=2.5):
    """Stand-up collar around the back of the neck (cloth band)."""
    z0 = c.P["neck"].z - .03; rows = []
    for a in range(4):
        k = a / 3; z = z0 + height * k; row = []
        for t in np.linspace(math.pi + t0 * .5 + (t0 - t0 * .5) * 0, math.pi + t1 * .5, 17):
            r = .092 + .018 * k + .03 * abs(math.sin(t - math.pi)) * 0
            row.append(V((math.sin(t) * (r + .05 * abs(math.sin(t))), c.P["neck"].y - math.cos(t) * r * .95, z)))
        rows.append(row)
    c.b.grid(rows, c.b.metric(rows), w, mat, ref=lambda p: V((0, c.P["neck"].y, p[2])))


def chest_neck_w(c):
    return lambda p, *_: c.one("chest")


def _colors(c, o, outer_default, lining_default):
    outer = c.color(o.get("color", o.get("outer")), outer_default); lining = c.color(o.get("lining"), lining_default)
    return outer, lining


def _flare(o):
    return float(o.get("flare", 1.0))


# --------------------------------------------------------------------------------------------------------------------------------------------
@style("cloak", "short_cape", doc="Short cloth-simulated cape (mantle) from the shoulders to the waist, hip or knee; flares with `flare`. Cao Cao's short cloak.",
       options={"color": "outer hex (alias outer)", "lining": "hex", "length": "m or waist|hip|thigh|knee|calf (default .6)", "flare": "hem width factor (1.0)", "width_top": "m", "width_bottom": "m",
                "clasp": "jade|bronze|gold|beast|#hex at the throat", "pattern": "texture set or word (brocade_cloud, cloud ...)", "trim": "hex (border colour hint)", "collar": "stand | fur | false"})
def short_cape(c, o):
    outer, lining = _colors(c, o, c.palette.get("main", "#e8e8e4"), c.palette.get("accent", "#1c3f7a"))
    pins = CL.back_pins(c); L = cloak_len(c, o.get("length"), .6, pins[5].z); fl = _flare(o)
    gpu_cape(c, o, pins, L, float(o.get("width_top", .62)), float(o.get("width_bottom", .95 * fl)), outer, lining, drag=.985, weight=9.4)
    _collar(c, o, outer); clasp_of(c, o)


def _collar(c, o, outer, mat_name="cloak_collar"):
    k = o.get("collar")
    if not k: return
    w = chest_neck_w(c)
    if k == "fur" or k == "fur_collar":
        m = c.use("cloak_fur", _fur_preset(o.get("fur", "white")))
        fur_collar(c, m, w)
    else:
        m = c.use(mat_name, "silk", tint=hexc(outer, 1.7), sway=0.0); collar_stand(c, m, w)


def _fur_preset(f):
    return {"wolf": "fur_wolf", "white": "fur_white", "grey": "fur_grey", "gray": "fur_grey", "bear": "fur_bear", "cream": "fur_cream", "tiger": "fur_tiger", "leopard": "fur_leopard", "sheepskin": "sheepskin"}.get(f if isinstance(f, str) else "white", "fur_white")


@style("cloak", "half_cloak", doc="Half cloak: a cloth-simulated cape hanging from ONE shoulder only (side left|right) with a clasp at that shoulder.",
       options={"side": "left | right (default left)", "color": "outer hex", "lining": "hex", "length": "m or hip|thigh|knee|calf (default .85)", "clasp": "bronze|gold|jade|beast|#hex (default bronze)",
                "width_top": "m", "width_bottom": "m", "pattern": "texture set or word", "flare": "hem width factor"})
def half_cloak(c, o):
    outer, lining = _colors(c, o, c.palette.get("main", "#e8e8e4"), c.palette.get("accent", "#1c3f7a"))
    side = str(o.get("side", "left")).replace("_hip", ""); left = side.startswith("l")
    u0, u1 = (-1.05, .05) if left else (-.05, 1.05)
    pins = CL.back_pins(c, 7, u0=u0, u1=u1, depth=.186); L = cloak_len(c, o.get("length"), .85, pins[3].z); fl = _flare(o)
    gpu_cape(c, o, pins, L, float(o.get("width_top", .30)), float(o.get("width_bottom", .72 * fl)), outer, lining, drag=.986, weight=9.5, proxy_center=(min if left else max)(p.x for p in pins))
    clasp_of(c, o, "bronze", at="left" if left else "right")


@style("cloak", "fur_cloak", doc="Wool cape with a heavy fur collar lying on the shoulders (Cai Wenji's grey wool cloak with white fur). hood 'down_on_shoulders' adds a rolled hood behind the neck.",
       options={"color": "wool hex", "lining": "hex", "trim": "fur hex tint (default natural)", "fur": "white|wolf|grey|bear|cream|sheepskin", "length": "m or word (default 1.0)", "hood": "down | down_on_shoulders | false",
                "clasp": "jade|bronze|gold|beast", "width_top": "m", "width_bottom": "m", "pattern": "texture set or word (default wool)"})
def fur_cloak(c, o):
    outer, lining = _colors(c, o, c.palette.get("main", "#6a6258"), c.palette.get("accent", "#c9b79a"))
    pins = CL.back_pins(c); L = cloak_len(c, o.get("length"), 1.0, pins[5].z)
    gpu_cape(c, o, pins, L, float(o.get("width_top", .70)), float(o.get("width_bottom", 1.18)), outer, lining, pattern=o.get("pattern") or "hemp_coarse", drag=.986, weight=10.5)
    fp = _fur_preset(o.get("fur", "white")); tr = o.get("trim")
    fm = c.use("cloak_fur", fp, tint=(hexc(tr) if isinstance(tr, str) and tr.startswith("#") else None))
    w = chest_neck_w(c)
    fur_collar(c, fm, w)
    if str(o.get("hood", "")).startswith("down"):
        hm = c.use("cloak_hood", "linen", tint=hexc(outer, 1.7), sway=0.0, gray=1.0); hood_bundle(c, hm, w); c.shared["hood_ok"] = True
    clasp_of(c, o)


@style("cloak", "banner_cape", doc="Wide rectangular banner cape: a brocade-patterned sim cape with the embroidered border of the cape shader, hung from a stiff gilt rod with finials.",
       options={"color": "outer hex", "lining": "hex", "pattern": "texture set or word (default brocade_cloud)", "trim": "rod / finial hex", "length": "m or word (default 1.25)", "width": "m top (default .78)",
                "width_bottom": "m (default 1.0)", "rod": "bool (default true)", "clasp": "jade|bronze|gold|beast"})
def banner_cape(c, o):
    outer, lining = _colors(c, o, c.palette.get("main", "#9e1b2a"), c.palette.get("accent", "#1c3f7a"))
    pins = CL.back_pins(c, 11, span=1.1, half=.2); L = cloak_len(c, o.get("length"), 1.25, pins[5].z)
    gpu_cape(c, o, pins, L, float(o.get("width", o.get("width_top", .78))), float(o.get("width_bottom", 1.0)), outer, lining, pattern=o.get("pattern") or "brocade_cloud", drag=.99, weight=11.0, air=3.0)
    if o.get("rod", True):
        trim = c.color(o.get("trim"), c.palette.get("trim", "#c8923a")); gm = c.use("banner_rod", "trim", tint=hexc(trim)); w = chest_neck_w(c)
        P = [p + V((0, .02, .018)) for p in CL.back_pins(c, 15, span=1.1, half=.2)]
        c.b.tube(P, .011, gm, w, 8)
        for p, s in ((P[0], 1), (P[-1], -1)):
            X.ball(c, p + V((.012 * s, 0, 0)), .02, gm, w, 10)
    clasp_of(c, o)


@style("cloak", "split_cape", doc="Armor cape in two panels hanging from the shoulders with a gap down the spine, joined by a leather yoke strap.",
       options={"color": "outer hex", "lining": "hex", "length": "m or word (default .95)", "gap": "m between the panels (default .1)", "width": "m top of one panel", "pattern": "texture set or word",
                "trim": "yoke hex", "clasp": "jade|bronze|gold|beast"})
def split_cape(c, o):
    outer, lining = _colors(c, o, c.palette.get("main", "#9e1b2a"), c.palette.get("accent", "#1c3f7a"))
    g = float(o.get("gap", .10)) / .45
    L = cloak_len(c, o.get("length"), .95, CL.back_pins(c)[5].z); wt = float(o.get("width", .22))
    for k, (u0, u1) in enumerate(((-1.0, -.12 - g * .12), (.12 + g * .12, 1.0))):
        pins = CL.back_pins(c, 6, u0=u0, u1=u1, depth=.184)
        gpu_cape(c, o, pins, L, wt, wt * 2.0, outer, lining, name="cape", drag=.987, weight=10.0, proxy_center=(min if k == 0 else max)(p.x for p in pins))
    lm = c.use("split_yoke", "leather", tint=hexc(c.color(o.get("trim"), "#3a2a20"))); w = chest_neck_w(c)
    P = [p + V((0, .016, .012)) for p in CL.back_pins(c, 15, span=1.25, depth=.186)]
    X.band(c, P, .055, .012, lm, w)
    clasp_of(c, o)


@style("cloak", "hood_shawl", doc="Shoulder shawl / cowl draped over the neck and shoulders to mid back and chest (rigid, follows the chest). The hood itself is left to headgear: sets c.shared['hood_ok']; hood 'down' adds a rolled hood.",
       options={"color": "hex", "trim": "edge hex", "length": "m below the shoulder line (default .26)", "hood": "down | false (rolled hood behind the neck)", "pattern": "texture set (default linen)", "clasp": "jade|bronze|gold|beast"})
def hood_shawl(c, o):
    b = c.b; outer = c.color(o.get("color"), c.palette.get("main", "#6a6258")); w = chest_neck_w(c)
    ts = pattern_set(o.get("pattern")) or pattern_set("linen")
    mat = c.use("shawl_cloth", "linen", tint=hexc(outer, 1.7), sway=0.0, gray=1.0, dirt=.5)
    if o.get("pattern"): c.mats[mat].update({k: v for k, v in ts.items() if k in ("col", "nrm", "orm")})
    S = c.P["ua_l"]; nk = c.P["neck"]; z0 = nk.z + .045; zs = S.z + .125; a = abs(S.x) - .005
    L = float(o.get("length", .26)) if not isinstance(o.get("length"), str) else .26
    bd = c.Rt(c.P["chest"].z, math.pi) + .05; Dside = max(z0 - zs, .02); ph = c.rng.random(4) * 6.28
    rows = []; NR = 9
    for kk in range(NR + 1):
        k = kk / NR; row = []
        for t in np.linspace(0, 2 * math.pi, 57):
            st, ct = math.sin(t), math.cos(t); tt = t if t <= math.pi else t - 2 * math.pi
            D = Dside * st * st + (Dside + L * (1.12 if ct > 0 else 1.0)) * ct * ct
            Re = math.hypot(a * st, (bd + .03) * ct * (1.08 if ct > 0 else 1.0)); r0 = .118
            r = r0 + (Re - r0) * k ** .85; r *= 1 + .022 * k * math.sin(t * 8 + ph[0])
            z = z0 - k ** 1.3 * D - .012 * k * math.sin(t * 5 + ph[1])
            zc = min(max(z, c.Z(1.05)), c.Z(1.5)); rm = c.Rt(zc, tt) + .02
            if k > .3 and abs(st) < .8: r = max(r, rm)
            row.append(V((st * r, nk.y + .006 - ct * r, z)))
        rows.append(row)
    b.grid(rows[::-1], b.metric(rows[::-1]), w, mat, ref=lambda p: V((0, nk.y, p[2] - .4)))
    tm = c.use("shawl_edge", "linen", tint=hexc(c.color(o.get("trim"), outer), 1.3), sway=0.0, gray=1.0)
    b.tube(rows[-1][:-1], .012, tm, w, 6, closed=True)
    if str(o.get("hood", "")).startswith("down"):
        hood_bundle(c, mat, w, z=z0 - .035)
    c.shared["hood_ok"] = True
    clasp_of(c, o)


@style("cloak", "scarf_tails", doc="Long scarf: a rigid neck loop with a knot at the back of the left shoulder and two long cloth-simulated tails (ribbon cloth).",
       options={"color": "hex", "trim": "end stripe hex", "length": "m of the tails (default 1.05)", "width": "m (default .13)", "tails": "1..3 (default 2)", "side": "back | left | right (knot position)",
                "pattern": "texture preset (default ribbon_stripe)"})
def scarf_tails(c, o):
    b = c.b; col = c.color(o.get("color"), c.palette.get("accent", "#9e1b2a")); w = chest_neck_w(c)
    pat = o.get("pattern", None)
    desc = M.make("silk", tint=hexc(col, 1.8), sway=0.0)
    ts = pattern_set(pat) if pat else None
    if ts: desc.update(ts)
    mat = "scarf_cloth"; c.mats[mat] = desc; c.slot_of[mat] = "cloak"
    z = c.P["neck"].z - .02
    # neck loop: two stacked soft rings (the scarf wound twice) with an uneven radius
    for k, (dz, rx, ry) in enumerate(((.0, .15, .125), (-.05, .185, .15))):
        path = [V((math.sin(t) * rx * (1 + .05 * math.sin(3 * t + k)), c.P["neck"].y + .008 - math.cos(t) * ry, z + dz + .012 * math.sin(2 * t + k))) for t in np.linspace(0, 2 * math.pi, 36, endpoint=False)]
        b.tube(path, .034, mat, w, 10, flat=(.8, 1.2), closed=True, up=[(0, 0, 1)] * len(path))
    side = str(o.get("side", "left")); sx = {"left": .11, "right": -.11, "back": 0.0}.get(side, .11)
    knot = V((sx * 1.5, c.P["neck"].y + .15, z - .06)); X.ball(c, knot, .036, mat, w, 10)
    n = max(1, min(3, int(o.get("tails", 2)))); L = float(o.get("length", 1.05)); wd = float(o.get("width", .13))
    for i in range(n):
        off = (i - (n - 1) / 2) * .05
        pins = [knot + V((off - wd / 2 * .5 + wd * .5 * j / 2, .03, -.02 - i * .01)) for j in range(3)]
        CL.sheet(c, "ribbon", "chest", pins, L * (1 - .14 * i), [wd, wd * 1.15], mat, proxy=True, rows=10, flare=.06)
    if o.get("trim"):
        tm = c.use("scarf_trim", "trim", tint=hexc(c.color(o.get("trim"), "#c8923a")))
        # embroidered end bands are part of the cloth texture in the game; here a small gilt bead on the knot
        X.ball(c, knot + V((0, .03, .0)), .012, tm, w, 8)
