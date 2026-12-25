"""Headgear: crowns, caps, hats, headbands, wraps (cloth and court wear).  Kit: hgkit.py.
Canonical options: color (cloth / lacquer), metal (gold or bronze trim), trim, size, height (m), plaque, pin, tails (count) / tail_len (m) / tail_color, band, glyph.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .hgkit import K, covers, tails
from .headgear_helmets import arc_path
from ..core import hexc


def cl(k, extra=.0):
    return .008 + k.hair + extra


def jade_pin(k, o, y_off=0.0, h=.07, half=.07, metal=None, jade="jade"):
    """Horizontal hairpin through the top (guan, scholar cap)."""
    top = k.top_point(); gm = k.m("metal", "trim", metal or o.get("metal"), 1.0); jm = k.m("jade", jade)
    p0 = V((-half, top.y + y_off, k.hz(h))); p1 = V((half, top.y + y_off, k.hz(h)))
    k.tube([p0, p1], .0028, gm if o.get("pin", "gold") != "jade" else jm, 8)
    for p, sd in ((p0, -1), (p1, 1)): k.lathe(p, V((sd, 0, 0)), [(.0005, -.004), (.0065, 0), (.0035, .012), (.0005, .016)], jm if o.get("pin") == "jade" else gm, seg=10)


# ---------------------------------------------------------------------------------------------- crowns on the topknot
@style("headgear", "guan_crown", doc="Small gold guan crown on the topknot with a hairpin; optional tall front plate (flame, lotus), chin cord.",
       options={"metal": "hex", "plate": "none|flame|lotus|tall", "plate_height": "m", "size": "0.8..1.4", "cord": "hex or none", "band": "hex or none", "gem": "hex"})
def guan_crown(c, o):
    k = K(c, o); gold = k.m("metal", "trim", o.get("metal")); hair = k.hair_mat(o.get("hair", "#2a2420"))
    sz = float(o.get("size", 1.0)); top, ax = k.topknot(hair, .42, 1.0)
    k.band(.0, .018, .012 + k.hair, .004, k.m("band", "silk", o.get("band", "#3a2a22"), 1.0)) if o.get("band") else None
    k.lathe(top + ax * .003, ax, [(.034 * sz, 0), (.0385 * sz, .008), (.036 * sz, .022), (.033 * sz, .03), (.037 * sz, .034)], gold, seg=28)
    k.lathe(top + ax * .003, ax, [(.0005, .036), (.034 * sz, .034), (.03 * sz, .033)], gold, seg=28)
    pl = o.get("plate", "none"); ph = float(o.get("plate_height", .06)) * k.sc
    fx = V((1, 0, 0)).cross(ax).normalized()
    front = -V((0, 1, 0))
    if pl != "none":
        bb = top + ax * .03 + V((0, -.032 * sz, 0))
        if pl == "flame" or pl == "tall":
            for i, (dx, hm) in enumerate(((0, 1.0), (-.016, .62), (.016, .62))):
                path = [bb + V((dx * q / 6 * 1.4, -.004 * math.sin(q / 6 * math.pi) - .002, ph * hm * q / 6)) + V((.008 * math.sin(q * 1.4) * (q / 6) * (1 if dx >= 0 else -1), 0, 0)) for q in range(7)]
                k.lock(path, .02 if i == 0 else .015, .0015, .005, gold, normal=V((1, 0, 0)))
        else:                                                           # lotus: five petals fanned
            for q in range(5):
                a = (q - 2) * .42
                path = [bb + V((math.sin(a) * .024 * s_, -.006 * math.sin(math.pi * s_), math.cos(a) * ph * s_)) for s_ in np.linspace(0, 1, 6)]
                k.lock(path, .013, .002, .004, gold, normal=V((math.cos(a), 0, -math.sin(a))))
    gem = o.get("gem")
    if gem: k.sphere(top + ax * .02 + V((0, -.036 * sz, 0)), .007, k.m("gem", "gems"), 8)
    jade_pin(k, o, y_off=.0, h=.062 + (.0 if True else 0), half=.075, metal=o.get("metal"))
    if o.get("cord", "none") not in ("none", None, False):
        cm = k.m("cord", "rope_red", o["cord"], 1.0)
        for sd in (1, -1): k.tube([k.pt(k.hz(.012), sd * 1.75, k.r_at(1.75) * k.size + .016 + k.hair), k.pt(k.hz(-.08), sd * 1.3, k.r_at(1.3) * k.size + .013), k.pt(k.hz(-.14), sd * .6, k.r_at(.6) * k.size + .012), k.pt(k.hz(-.15), 0, k.r_at(0) * k.size + .03)], .0022, cm, 4)


@style("headgear", "gold_crown", doc="Gem-inlaid crown on the topknot: a cup with pointed prongs and gems, a purple cap band (Meng Huo, kings).",
       options={"metal": "hex", "base": "hex", "gems": "count", "gem_color": "hex", "height": "m", "size": ""})
def gold_crown(c, o):
    k = K(c, o); gold = k.m("metal", "gold_filigree", o.get("metal")); base = k.m("base", "satin", o.get("base", "#5a2a7a"), 1.0); hair = k.hair_mat(o.get("hair", "#14100e"))
    sz = float(o.get("size", 1.0)); H_ = float(o.get("height", .07)) * k.sc; top, ax = k.topknot(hair, .35, 1.3 * sz)
    k.lathe(top + ax * .004, ax, [(.040 * sz, 0), (.050 * sz, H_ * .3), (.058 * sz, H_ * .8), (.052 * sz, H_)], base, seg=28)
    k.lathe(top + ax * .004, ax, [(.041 * sz, 0), (.043 * sz, .006), (.0415 * sz, .012)], gold, seg=28)
    k.lathe(top + ax * (.004 + H_ * .8), ax, [(.058 * sz, 0), (.0595 * sz, .008), (.054 * sz, .016)], gold, seg=28)
    n = int(o.get("gems", 5)); gm = k.m("gem", "gems", o.get("gem_color")) if o.get("gem_color") else k.m("gem", "gems")
    for q in range(10):
        a = q / 10 * 6.283; u = V((math.cos(a), math.sin(a), 0)); u = (u - ax * u.dot(ax)).normalized()
        bb = top + ax * (.004 + H_ * .8) + u * .056 * sz
        k.tube([bb, bb + ax * .02 + u * .004, bb + ax * (.034 + (.012 if q % 2 == 0 else 0)) + u * .003], [.007, .0055, .0007], gold, 6, flat=(1, .6))
    for q in range(n):
        a = (q - (n - 1) / 2) / max(n - 1, 1) * 2.2 - math.pi / 2; u = V((math.cos(a), math.sin(a), 0)); u = (u - ax * u.dot(ax)).normalized()
        k.sphere(top + ax * (.004 + H_ * .45) + u * .051 * sz, .0085, gm, 8)


@style("headgear", "official_crown", doc="Court official crown: lacquered cap with a tall rising gold front crest, pendant jade beads at the ears, chin ties (Han official crown, Yuan Shao, Dong Zhuo).",
       options={"color": "lacquer hex", "metal": "gold hex", "height": "m crest", "front": "plain|chased|flame", "pendants": "count of jade beads", "plume": "bool", "size": ""})
def official_crown(c, o):
    k = K(c, o); lac = k.m("cap", "lacquer_plain", o.get("color", o.get("cap", "#241a2c")))
    gold = k.m("metal", "gold_filigree", o.get("metal")); jade = k.m("jade", "jade"); hair = k.hair_mat(o.get("hair", "#2a2420"))
    sz = float(o.get("size", 1.0)); H_ = float(o.get("height", .12)) * k.sc; cc = cl(k, .004)
    ap = k.apex + .014 * k.sc + k.hair
    k.dome(k.ellipse_prof(-.01, ap, 9, 2.0, cc), lac)
    k.band(-.004, .02, cc + .003, .005, gold)
    # tall crest: a stepped plate rising from the front, leaning back a little
    rows = []; r0 = k.r_at(0) * k.size + cc + .004
    for q in range(8):
        s_ = q / 7; w = (.036 + .012 * math.sin(math.pi * s_ * .9)) * (1 - .28 * s_ ** 2) * sz; z = k.hz(ap * .35 + H_ * s_); y = k.hc[1] - r0 * (1 - .65 * s_) + .004
        rows.append([V((x, y, z)) for x in np.linspace(-w, w, 7)])
    k.b.grid(rows, k.b.metric(rows), k.hw, gold, ref=lambda p: V((p.x, p.y + 1, p.z)))
    k.b.grid([r_[::-1] for r_ in rows], k.b.metric(rows), k.hw, gold, ref=lambda p: V((p.x, p.y - 1, p.z)))
    for e in (-1, 1):
        k.tube([V((e * .0365 * sz * (1 - .28 * s_ ** 2), k.hc[1] - r0 * (1 - .65 * s_) + .002, k.hz(ap * .35 + H_ * s_))) for s_ in np.linspace(0, 1, 6)], .0035, gold, 5)
    # side ridge and top lacquer plate
    n = int(o.get("pendants", 2))
    for sd in (1, -1):
        b0 = k.pt(k.hz(.0), sd * 1.5, k.r_at(1.5) * k.size + .026); cord = [b0 + V((sd * .004 * q, 0, -.028 * q)) for q in range(0, 5)]
        k.tube(cord, .0018, gold, 4)
        for q in range(n): k.sphere(cord[-1] + V((0, 0, -.016 * q - .01)), .0085, jade, 8)
    cm = k.m("cord", "rope_red", o.get("cord", "#7a1a1a"))
    for sd in (1, -1): k.tube([k.pt(k.hz(.0), sd * 1.7, k.r_at(1.7) * k.size + cc), k.pt(k.hz(-.09), sd * 1.2, k.r_at(1.2) * k.size + .014), k.pt(k.hz(-.15), sd * .55, k.r_at(.55) * k.size + .01)], .0022, cm, 4)


@style("headgear", "mian_crown", doc="Imperial mian crown: a flat rectangular board on a drum crown, tilted forward, with hanging bead strings front and back (cloth sim), side ties.",
       options={"color": "board hex", "metal": "hex", "strings": "count per side (7)", "string_len": "m", "bead": "hex", "board": "m length"})
def mian_crown(c, o):
    k = K(c, o); board = k.m("board", "lacquer_lines", o.get("color", "#14100e")); gold = k.m("metal", "gold_filigree", o.get("metal"))
    pearl = k.m("beads", "pearls"); cc = cl(k, .004); L_ = float(o.get("board", .30)) * k.sc; W_ = L_ * .52
    ap = k.apex + k.hair + .006 * k.sc
    k.dome(k.ellipse_prof(-.012, ap * .9, 6, 6.0, cc), board, sq=4.0)
    k.band(-.004, .02, cc + .003, .005, gold)
    zt = k.hz(ap * .96); tilt = .05
    # board as a closed box: top and bottom slabs
    def box(w, l, z0, z1, tilt_f, m):
        pts = lambda z: [V((k.hc[0] + sx_ * w / 2, k.hc[1] + sy_ * l / 2, z + tilt_f * sy_ * l / 2)) for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        lo, hi = pts(z0), pts(z1)
        b = k.b; ctr = V((k.hc[0], k.hc[1], (z0 + z1) / 2))
        for i in range(4):
            j = (i + 1) % 4; q = [lo[i], lo[j], hi[j], hi[i]]
            b.grid([[q[0], q[1]], [q[3], q[2]]], [[(0, 0), (w, 0)], [(0, .01), (w, .01)]], k.hw, m, ref=lambda p: ctr)
        b.grid([[hi[0], hi[1]], [hi[3], hi[2]]], [[(0, 0), (w, 0)], [(0, l), (w, l)]], k.hw, m, ref=lambda p: V((p.x, p.y, p.z - 1)))
        b.grid([[lo[0], lo[1]], [lo[3], lo[2]]], [[(0, 0), (w, 0)], [(0, l), (w, l)]], k.hw, m, ref=lambda p: V((p.x, p.y, p.z + 1)))
        return lo, hi
    lo, hi = box(W_, L_, zt - .002, zt + .014, .12, board)
    box(W_ + .006, L_ + .006, zt - .004, zt - .0015, .12, gold)
    zf = lambda y: zt + .12 * y
    n = int(o.get("strings", 7)); sl = float(o.get("string_len", .17)) * k.sc
    for side, ysg in (("front", -1), ("back", 1)):
        ye = ysg * L_ / 2
        pins = [V((k.hc[0] + x, k.hc[1] + ye, zf(ye) - .004)) for x in np.linspace(-W_ / 2 + .012, W_ / 2 - .012, n)]
        for p in pins[::1]: k.sphere(p, .0055, pearl, 6)
        c.cloth("ribbon", "head", pins, sl, [W_ * .85, W_ * .85], k.m("curtain", "pearls"))
        for x in np.linspace(-W_ / 2 + .012, W_ / 2 - .012, n):              # rigid first beads so the front reads in a still image
            for q in range(1, 5): k.sphere(V((k.hc[0] + x, k.hc[1] + ye, zf(ye) - .004 - q * .0105)), .0055, pearl, 6)
    cm = k.m("cord", "silk", o.get("cord", "#7a1a1a"), 1.0)
    for sd in (1, -1): k.tube([k.pt(zt - .01, sd * 1.5, k.r_at(1.5) * k.size + cc), k.pt(k.hz(-.07), sd * 1.3, k.r_at(1.3) * k.size + .016), k.pt(k.hz(-.15), sd * .55, k.r_at(.55) * k.size + .011)], .0025, cm, 4)


# ---------------------------------------------------------------------------------------------- cloth caps
@style("headgear", "gauze_cap", doc="Gauze cap (wusha) of officials and scholars: soft square cap, flat or slanted forward, optional front plaque, jade pin and ribbon tails (cloth).",
       options={"color": "hex (black)", "height": "m", "slant": "0..0.8 forward lean", "top": "flat|round|stepped", "plaque": "hex or none", "pin": "jade|gold|none", "ribbons": "count", "ribbon_len": "m", "rim": "hex", "size": ""})
def gauze_cap(c, o):
    k = K(c, o); cap = k.m("cap", "silk", o.get("color", "#14141a"), 1.0, tex="jacquard", dirt=.1)
    rim = k.m("rim", "trim", o.get("rim", o.get("metal"))); cc = cl(k, .004)
    H_ = float(o.get("height", .11)) * k.sc; lean = float(o.get("slant", .0)); top = o.get("top", "flat")
    tp = [(-.006, 1.0, cc), (.02, 1.02, cc + .004), (H_ * .6, 1.0, cc + .008), (H_ * .92, .94, cc + .006)]
    tp += [(H_, .86, cc + .004), (H_ + .002, .5, cc), (H_ + .004, .02, cc)] if top == "flat" else [(H_ * 1.0, .8, cc), (H_ * 1.05, .5, cc), (H_ * 1.08, .02, cc)]
    if top == "stepped": tp = tp[:3] + [(H_ * .62, .72, cc), (H_ * .9, .7, cc), (H_ * .93, .55, cc), (H_ * .95, .02, cc)]
    k.dome(tp, cap, lean=lean * .5, sq=3.0, ztilt=-lean * .9)
    k.band(.0, .016, cc + .006, .004, rim)
    if o.get("plaque", "none") not in ("none", None, False):
        r0 = k.r_at(0) * k.size + cc + .012; z = k.hz(.03); y = k.hc[1] - r0 + lean * -.03
        k.lathe(V((0, y, z)), V((0, -1, 0)), [(.0005, 0), (.017, .0), (.019, .003), (.015, .006), (.0005, .008)], k.m("plaque", "trim", o["plaque"] if str(o["plaque"]).startswith("#") else None), seg=14, xd=(1, 0, 0), sx=1.5)
    if o.get("pin", "none") != "none": jade_pin(k, o, y_off=0.0, h=H_ * .62, half=k.r_at(1.5708) * k.size + cc + .03, jade="jade")
    nr = int(o.get("ribbons", 2))
    if nr: tails(k, o, nr, float(o.get("ribbon_len", .55)), o.get("ribbon_color", o.get("color", "#14141a")), h=.0, w=(.026, .036))


@style("headgear", "lunjin", doc="Lunjin scarf (Zhuge Liang): soft square-topped high scarf with a gold-thread edge and two long tails behind the neck (cloth).",
       options={"color": "hex (off white)", "edge": "hex (gold)", "height": "m", "tails": "count", "tail_len": "m", "size": ""})
def lunjin(c, o):
    k = K(c, o); cap = k.m("cap", "cotton_fine", o.get("color", "#e6e2d4"), 1.0); edge = k.m("edge", "trim", o.get("edge"), 1.0); cc = cl(k, .006)
    H_ = float(o.get("height", .12)) * k.sc
    tp = [(-.008, 1.0, cc), (.02, 1.0, cc + .004), (H_ * .5, 1.0, cc + .014), (H_ * .8, 1.02, cc + .026), (H_, 1.02, cc + .03), (H_ + .006, .8, cc + .022), (H_ + .012, .45, cc + .012), (H_ + .015, .02, cc)]
    k.dome(tp, cap, sq=2.7, lean=-.12, ztilt=-.5)
    k.band(-.002, .012, cc + .004, .003, edge)
    tails(k, o, int(o.get("tails", 2)), float(o.get("tail_len", .5)), o.get("color", "#e6e2d4"), h=-.01, w=(.04, .05), preset="cotton_fine", tex="linen")


@style("headgear", "skull_cap", doc="Tight skull cap (felt, leather or cloth) with a seam, rim and optional button or tuft.",
       options={"color": "hex", "rim": "hex or none", "button": "hex or none", "material": "cloth|leather|iron"})
def skull_cap(c, o):
    k = K(c, o); mk = o.get("material", "cloth"); cc = cl(k, .002)
    cap = k.m("cap", {"cloth": "cotton_dark", "leather": "leather_dark", "iron": "steel"}[mk], o.get("color"), 1.5 if mk == "iron" else 1.0)
    ap = k.apex + k.hair + .004
    k.dome(k.ellipse_prof(-.01, ap, 8, 2.1, cc), cap)
    if o.get("rim", "none") not in ("none", None, False): k.band(-.003, .014, cc + .002, .003, k.m("rim", "trim", o["rim"]))
    if o.get("button", "none") not in ("none", None, False): k.sphere(k.top_point(.008 + k.hair), .01, k.m("button", "plume", o["button"]), 8)
    seam = [k.pt(k.hz((-.004 + (ap + .004) * math.sin(math.pi * q / 12) ** 1.0)), 0 if q < 6 else math.pi, 0) for q in range(1)]


@style("headgear", "turban", doc="Head wrap: layered cloth wound round the head with a knot (back, side or front) and a flying tail (cloth); optional iron brow band and clasp.",
       options={"color": "hex", "knot": "back|side|front|none", "tail": "none|short|flying|long", "brow_band": "none|iron|bronze", "clasp": "hex or none", "layers": "3..6", "size": ""})
def turban(c, o):
    k = K(c, o); cm = k.m("wrap", "cotton_fine", o.get("color", "#4a6f8c"), 1.0, tex="linen"); cc = cl(k, .003); rng = np.random.default_rng(3)
    nl = int(o.get("layers", 4)); H_ = k.apex + k.hair + .014 * k.sc
    prof = [(-.014, 1.0, cc + .004), (.0, 1.0, cc + .012), (.03, 1.0, cc + .016), (H_ * .62, .95, cc + .016), (H_ * .86, .72, cc + .012), (H_, .3, cc + .006), (H_ + .004, .02, cc)]
    k.dome(prof, cm)
    for w in range(nl):                                                 # cloth strips wound up and round the head
        ph = w * 6.283 / nl; path = []
        for q in range(26):
            s_ = q / 25; hh = -.012 + (H_ * .78) * s_; sc_ = 1.0 if hh < H_ * .5 else 1 - ((hh - H_ * .5) / (H_ * .5)) ** 2 * .6
            t = ph + 6.283 * 1.15 * s_; path.append(k.pt(k.hz(hh), t, k.r_at(t) * k.size * sc_ + cc + .019))
        k.tube(path, .0095, cm, 6, flat=(1, .45))
    if o.get("brow_band", "none") != "none": k.band(-.004, .02, cc + .012, .005, k.m("brow", "bronze_hammered" if o["brow_band"] == "bronze" else "steel", None, 1.4))
    if o.get("clasp"): k.lathe(k.pt(k.hz(.02), 0, k.r_at(0) * k.size + cc + .02), V((0, -1, 0)), [(.0005, 0), (.014, 0), (.0145, .003), (.01, .006), (.0005, .007)], k.m("clasp", "bronze_hammered", o["clasp"] if str(o["clasp"]).startswith("#") else None), seg=14)
    kn = o.get("knot", "back"); tt = {"back": math.pi, "side": 1.7, "front": 0.0}.get(kn)
    if tt is not None:
        b0 = k.pt(k.hz(.0), tt, k.r_at(tt) * k.size + cc + .012)
        k.sphere(b0, .02, cm, 10, sx=1.1)
    tail = o.get("tail", "flying")
    if tail != "none" and tt is not None:
        ln = {"short": .22, "flying": .45, "long": .65}[tail]
        c.cloth("ribbon", "head", [k.pt(k.hz(.0), tt, k.r_at(tt) * k.size + cc + .02)], ln * k.sc, [.035, .055], k.m("tail", "cotton_fine", o.get("color", "#4a6f8c"), 1.2, tex="linen", sway=0))


@style("headgear", "headband", doc="Cloth headband: plain, brocade or white mourning band; optional plaque, studs, bells, a fan of plumes at the back, and flying tails (cloth).",
       options={"color": "hex", "width": "m", "thread": "hex", "plaque": "none|disc|gem|glyph", "plaque_color": "hex", "tails": "count", "tail_len": "m", "swallow": "bool", "studs": "count", "bells": "count",
                "plumes": "count of feathers", "plume_color": "hex", "plume_len": "m", "kind": "cloth|leather|iron|brocade", "glyph": "hex"})
def headband(c, o):
    k = K(c, o); kind = o.get("kind", "cloth"); wd = float(o.get("width", .05)) * k.sc; cc = cl(k, .002)
    col = o.get("color", c.palette.get("accent", "#b8321f"))
    bm = k.m("band", {"cloth": "cotton_fine", "leather": "studded_leather", "iron": "steel", "brocade": "brocade_diamond"}[kind], col, 1.5 if kind == "iron" else 1.0)
    h = .0; k.band(h, wd, cc + .004, .005, bm)
    ph = o.get("plaque", "none"); r0 = k.r_at(0) * k.size + cc + .014
    if ph not in ("none", None, False):
        pm = k.m("plaque", "trim", o.get("plaque_color"))
        if ph == "glyph":
            gm = k.m("glyph", "leather_black", o.get("glyph", "#1a1610"))
            for q, hh in enumerate((.014, .0, -.014)): k.tube([V((-.012 + .004 * (q == 1), k.hc[1] - r0 - .002, k.hz(hh))), V((.012, k.hc[1] - r0 - .002, k.hz(hh)))], .0027, gm, 5)
            k.tube([V((0, k.hc[1] - r0 - .002, k.hz(.02))), V((0, k.hc[1] - r0 - .002, k.hz(-.02)))], .0027, gm, 5)
        else:
            k.lathe(V((0, k.hc[1] - r0 + .004, k.hz(h))), V((0, -1, 0)), [(.0005, 0), (.024, 0), (.026, .003), (.019, .008), (.0005, .011)], pm, seg=18)
            if ph == "gem": k.sphere(V((0, k.hc[1] - r0 - .008, k.hz(h))), .009, k.m("gem", "gems"), 8)
    ns = int(o.get("studs", 0))
    if ns:
        sm = k.m("stud", "trim", o.get("stud_color"))
        for q in range(ns): t = -1.45 + 2.9 * q / max(ns - 1, 1); k.sphere(k.pt(k.hz(h), t, k.r_at(t) * k.size + cc + .0115), .0075, sm, 6)
    nb = int(o.get("bells", 0))
    for q in range(nb):
        t = math.pi + (q - (nb - 1) / 2) * .24; p = k.pt(k.hz(h - .012), t, k.r_at(t) * k.size + cc + .012)
        k.tube([p, p + V((0, .004, -.016))], .0012, k.m("metal", "bronze"), 4); k.sphere(p + V((0, .004, -.026)), .0095, k.m("bell", "bronze_hammered"), 8)
    npl = int(o.get("plumes", 0))
    if npl:
        fm = k.m("feather", "feather_crane", o.get("plume_color"))
        for q in range(npl):
            t = math.pi + (q - (npl - 1) / 2) * .26; b0 = k.pt(k.hz(h + .01), t, k.r_at(t) * k.size + cc + .01); L = float(o.get("plume_len", .2)) * k.sc
            dirv = V((math.sin(t) * .5, -math.cos(t) * .55, 1.0)); path = arc_path(b0, dirv, V((math.sin(t) * .3, -math.cos(t) * .9, 0)), .7, L, 8)
            k.feather(path, L * .5, fm, "crane", plane=(math.cos(t), math.sin(t), 0))
    nt = int(o.get("tails", 2))
    if nt: tails(k, o, nt, float(o.get("tail_len", .6)), o.get("tail_color", col), h=h, w=(.03, .052 if o.get("swallow") else .045), spread=.012 + .006 * (nt > 2), tex="linen", preset="silk" if kind != "cloth" else "cotton_fine")


@style("headgear", "yellow_turban", doc="Yellow Turban headband with a black glyph and two long tails; optional small Taoist crown on the topknot (Zhang Jiao).",
       options={"color": "hex", "glyph": "hex", "tails": "count", "tail_len": "m", "crown": "bool", "crown_metal": "hex", "crown_trim": "hex"})
def yellow_turban(c, o):
    o2 = dict(o, plaque="glyph", color=o.get("color", "#d4a017"), tails=o.get("tails", 2), tail_len=o.get("tail_len", .8), width=o.get("width", .055))
    headband(c, o2)
    if o.get("crown", False):
        k = K(c, o); gold = k.m("metal", "trim", o.get("crown_metal", "#8f7a3a")); tr = k.m("ctrim", "trim", o.get("crown_trim", "#f1d56a")); hair = k.hair_mat(o.get("hair", "#4a4742"))
        top, ax = k.topknot(hair, .3, .9)
        k.lathe(top + ax * .004, ax, [(.030, 0), (.034, .008), (.032, .02), (.034, .026), (.028, .03)], gold, seg=20)
        k.lathe(top + ax * .02, ax, [(.0005, .012), (.016, .012), (.012, .028), (.0005, .034)], tr, seg=14)
        jade_pin(k, {"pin": "gold", "metal": o.get("crown_trim", "#f1d56a")}, h=.052, half=.058)


@style("headgear", "hood", doc="Hood or cowl: cloth hood over the head falling to the collar, open face; optional point at the back.",
       options={"color": "hex", "lining": "hex", "point": "bool", "drop": "m below the chin"})
def hood(c, o):
    k = K(c, o); cm = k.m("hood", "hemp_coarse", o.get("color", "#5a4a3a"), 1.0); cc = cl(k, .012); rows = []
    nz = c.P["neck"].z; ap = k.apex + k.hair + .006 * k.sc
    cw = lambda p, *_: (lambda f: c.one("head") * (1 - f) + c.one("neck") * f)(float(np.clip((k.zb - .02 - V(p).z) / .12, 0, 1)) * .85)
    k.dome(k.ellipse_prof(.0, ap, 7, 2.0, cc), cm, weight=cw)
    # collar: from the brow-line rim of the face opening (angles +-0.95 rad open) down round the neck to the shoulders
    zs = np.linspace(k.hz(.0), nz + .01, 7)
    rows = []
    for z in zs:
        f = (k.hz(.0) - z) / (k.hz(.0) - nz); row = []
        for t in np.linspace(.95, 2 * math.pi - .95, 31):
            tt = t if t <= math.pi else t - 2 * math.pi
            open_ = np.clip(1 - f * 1.4, 0, 1)
            r = max(k.r_at(tt) * k.size, .075) + cc + .06 * f ** 1.2 + (.018 if abs(tt) < 1.4 else .0) * f
            row.append(k.pt(z, t, r))
        rows.append(row)
    k.b.grid(rows, k.b.metric(rows), cw, cm, ref=k.axis_ref())
    for sd in (1, -1):
        edge = [k.pt(k.hz(.0) - (k.hz(.0) - nz) * q / 6 * 1.0, sd * .95, max(k.r_at(.95), .075) + cc + .06 * (q / 6) ** 1.2 + .01) for q in range(7)]
        k.tube(edge, .006, cm, 6, cw)


@style("headgear", "fur_hat", doc="Fur hat or felt cap with a fur band and ear flaps (folded up or down), worn level or pushed back (Cai Wenji, northern look).",
       options={"color": "felt hex", "fur": "white|grey|wolf|bear|hex", "flaps": "up|down", "worn": "level|back", "size": ""})
def fur_hat(c, o):
    k = K(c, o); felt = k.m("felt", "cotton_fine", o.get("color", "#8c8e94"), 1.0); fv = o.get("fur", "white")
    fur = k.m("fur", {"white": "fur_white", "grey": "fur_grey", "wolf": "fur_wolf", "bear": "fur_bear"}.get(fv, "fur_cream"))
    cc = cl(k, .004); back = o.get("worn", "level") == "back"; sh = .02 if back else 0.0
    ap = k.apex + k.hair + .02 * k.sc
    k.dome(k.ellipse_prof(.004 + sh, ap + sh * .5, 8, 2.0, cc), felt, lean=-.5 if back else 0.0)
    rows = []
    for e, (dz, off) in enumerate(((-.018, .012), (-.01, .026), (.014, .03), (.028, .02), (.036, .006))):
        rows.append([k.pt(k.hz(.006 + sh) + dz * k.sc + (-.012 * sh * 0), t, k.r_at(t) * k.size + cc + off) + V((0, .02 * sh / .02 * (1 if back else 0) * .5, 0)) for t in np.linspace(-math.pi, math.pi, 37)])
    k.b.grid(rows, k.b.metric(rows), k.hw, fur, ref=k.axis_ref())
    fl = o.get("flaps", "up")
    for sd in (1, -1):
        if fl == "up":
            k.flap(sd, k.hz(.0), k.hz(.075), 1.15, 1.95, cc + .018, .014, fur, 4, 6)
        else:
            k.flap(sd, k.hz(.0), k.hz(-.085), 1.05, 2.0, cc + .02, .02, fur, 5, 6)


@style("headgear", "bamboo_hat", doc="Conical bamboo hat (douli) with a chin strap.", options={"color": "tint hex", "brim": "m radius", "height": "m"})
def bamboo_hat(c, o):
    k = K(c, o); m = k.m("hat", "bamboo_weave", o.get("color")); R_ = float(o.get("brim", .2)) * k.sc; H_ = float(o.get("height", .11)) * k.sc
    prof = [(.026, 1.0, R_ - .1), (.032, .96, R_ * .7 - .06), (.044, .85, R_ * .45 - .03), (.026 + H_ * .65, .5, R_ * .22 - .01), (.026 + H_ * .9, .2, .01), (.026 + H_, .02, .0)]
    k.dome(prof, m, double=True)
    k.tube(k.ring(.026, R_ - .1 + .002, 1.0, n=40), .004, k.m("rope", "rope_dark"), 5)
    rp = k.m("rope", "rope_dark")
    for sd in (1, -1): k.tube([k.pt(k.hz(.02), sd * 1.5, k.r_at(1.5) + .03), k.pt(k.hz(-.08), sd * 1.2, k.r_at(1.2) + .02), k.pt(k.hz(-.15), sd * .5, k.r_at(.5) + .012)], .0022, rp, 4)


@style("headgear", "straw_hat", doc="Wide straw hat: round low crown with a broad flat brim and a cloth band.", options={"color": "tint hex", "brim": "m radius", "band": "hex"})
def straw_hat(c, o):
    k = K(c, o); m = k.m("hat", "straw_weave", o.get("color")); R_ = float(o.get("brim", .22)) * k.sc; cc = cl(k, .006)
    ap = k.apex + k.hair + .018 * k.sc
    k.dome(k.ellipse_prof(.004, ap, 7, 2.4, cc), m)
    prof = [(.0, 1.0, cc + .01), (-.006, 1.0, R_ * .55), (-.014, 1.0, R_ * .9), (-.022, 1.0, R_)]
    k.dome(prof, m, double=True)
    k.band(.016, .024, cc + .004, .004, k.m("band", "cotton_fine", o.get("band", "#3a2a22")))
    rp = k.m("rope", "rope_dark")
    for sd in (1, -1): k.tube([k.pt(k.hz(.0), sd * 1.5, k.r_at(1.5) + .06), k.pt(k.hz(-.08), sd * 1.2, k.r_at(1.2) + .022), k.pt(k.hz(-.15), sd * .5, k.r_at(.5) + .012)], .0022, rp, 4)


@style("headgear", "rag_wrap", doc="Bandit's rags: an untidy cloth wrap with torn strips hanging at the back and one over the brow.", options={"color": "hex", "strips": "count"})
def rag_wrap(c, o):
    k = K(c, o); m = k.m("rag", "tattered", o.get("color")); cc = cl(k, .004); ap = k.apex + k.hair + .01 * k.sc
    rng = np.random.default_rng(5); prof = [(-.012, 1.0, cc + .006), (.012, 1.0, cc + .012), (.03, 1.0, cc + .008), (.05, .96, cc + .013), (ap * .8, .8, cc + .008), (ap, .4, cc + .004), (ap + .004, .02, cc)]
    k.dome(prof, m, lean=.2)
    k.band(.004, .022, cc + .014, .006, m)
    n = int(o.get("strips", 4))
    for q in range(n):
        t = math.pi + (q - (n - 1) / 2) * .28
        c.cloth("ribbon", "head", [k.pt(k.hz(.004), t, k.r_at(t) * k.size + cc + .016)], (.14 + .08 * rng.random()) * k.sc, [.03, .04], m)
    c.cloth("ribbon", "head", [k.pt(k.hz(.01), -.6, k.r_at(.6) * k.size + cc + .018)], .09 * k.sc, [.02, .03], m)


covers({"guan_crown": "cap", "gold_crown": "cap", "official_crown": "cap", "mian_crown": "cap", "gauze_cap": "cap", "lunjin": "cap", "skull_cap": "cap", "turban": "cap", "headband": "none",
        "yellow_turban": "none", "hood": "full", "fur_hat": "cap", "bamboo_hat": "cap", "straw_hat": "cap", "rag_wrap": "cap"},
       owns=("guan_crown", "gold_crown"))
