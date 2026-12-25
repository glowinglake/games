"""Skirt styles: pteruges kilt, long robe (open front, slit), layered scalloped dress (snowflake hem), veil panels (cloth sim), short flared skirt, fur loincloth,
lamellar fauld (tiers, split), beast-face apron, split skirt over trousers, belt fringe with bells / short apron, none (trousers only).
`robe_only` of the base module is extended: layers, slit, fur_hem, inner, hem, veil (the old call without these options builds exactly as before).

Common options: length (hem height as a fraction of the reference male: ankle 0.16, calf 0.30, knee 0.44, mid_thigh 0.62, short 0.70; or the words), color/robe, trim, lining/inner, hem (color).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias, REG, INFER
from . import _util as U
from . import _beast
from .skirt import _legw
from ..core import hexc, IDX, BONES
from ..geo import ss

WORDS = {"ankle": .16, "floor": .12, "calf": .30, "knee": .44, "knee_length": .44, "mid_thigh": .62, "thigh": .66, "short": .70, "mini": .78, "mid_calf": .30}


def hk(o, default):
    v = o.get("length")
    if v is None: return default
    if isinstance(v, (int, float)): return float(v)
    return WORDS.get(str(v), default)


def legw(c, kmax=.85, zlow=.55):
    nb = len(BONES)
    def f(p, *_):
        p = V(p); Z = c.Z; k = ss(Z(1.0), Z(zlow), p.z) * kmax * (1 - .3 * ss(-.02, .10, p.y)); s = ss(-.085, .085, p.x)
        w = np.zeros(nb); w[IDX["ul_l"]] = k * s; w[IDX["ul_r"]] = k * (1 - s); w[IDX["pelvis"]] = 1 - k; return w
    return f


class Skirt:
    """Radial skirt field shared by all styles (same silhouette as the base module's robe)."""
    def __init__(self, c, flare=1.0, fold=.034, top=1.02, seed=0):
        self.c = c; self.Z = c.Z; self.flare = flare; self.fold = fold; self.z0 = c.Z(top); self.cyz = c.cy(c.Z(1.0))
        rng = np.random.default_rng(seed + 7); self.ph = rng.random(6) * 6.28

    def r(self, t, k, extra=0.):
        c = self.c; ph = self.ph
        fold = sum(a * math.sin(n * t + q) for a, n, q in ((.35, 9, ph[0]), (.3, 14, ph[1]), (.2, 23, ph[2]), (.15, 5, ph[3])))
        base = c.Rt(self.Z(1.0), t) + .012; tgt = self.flare / math.sqrt((math.sin(t) / .300) ** 2 + (math.cos(t) / .272) ** 2); e = k ** .8
        return base * (1 - e) + tgt * e + extra + fold * self.fold * k ** .7

    def pt(self, t, k, z, extra=0.):
        r = self.r(t, k, extra); return V((math.sin(t) * r, self.cyz - math.cos(t) * r, z))

    def rows(self, hem_z, nr=14, nt=96, t0=-math.pi, t1=math.pi, hemfn=None, extra=0., k0=0.):
        ts = np.linspace(t0, t1, nt + 1); out = []
        for a in range(nr + 1):
            k = a / nr; row = []
            for t in ts:
                hz = hem_z + (hemfn(t) if hemfn else 0.)
                z = self.z0 + (hz - self.z0) * k
                row.append(self.pt(t, k, z, extra))
            out.append(row)
        return out, ts


def put(c, rows, mat, w, trim=None, trim_r=.006, closed=False, top_trim=False):
    c.b.grid(rows[::-1], c.b.metric(rows[::-1]), w, mat)
    if trim: c.b.tube(rows[-1][:-1] if closed else rows[-1], trim_r, trim, w, 6, closed=closed)
    if top_trim: c.b.tube(rows[0][:-1] if closed else rows[0], trim_r, trim, w, 6, closed=closed)


def cloth_mats(c, o, name="skirt"):
    pal = c.palette
    body = U.col(c, o, ("color", "robe", "cloth"), pal.get("main", "#e8e8e4")); lin = U.col(c, o, ("lining", "inner"), pal.get("accent", "#1c3f7a")); hem = U.col(c, o, ("hem", "edge", "trim"), pal.get("trim", "#c8923a"))
    from . import art_cloth as AC          # art 2026-12-23: tone-on-tone brocade robe (pattern luminance only)
    return (AC.robe_mat(c, o, name + "_robe", body, 1.15, sway=.8, dirt=.5), c.use(name + "_lining", "silk", tint=hexc(lin), sway=.8, dirt=.5, tex="jacquard"), U.mat(c, name + "_trim", "gold", hem), body, lin, hem)


# ------------------------------------------------------------------------------------------------------------------ long robe
@style("skirt", "long_robe", doc="Long robe skirt to the ankle with a front slit or open front (trousers show), lining and gold edge; length ankle..calf.",
       options={"length": "0.12..0.4 or ankle|calf|knee", "robe/color": "hex", "lining": "hex", "trim": "hex", "slit": "front|to_knee|side|none", "open_front": "bool or gap in radians", "pleats": "fold amplitude"})
def long_robe(c, o):
    S = Skirt(c, flare=float(o.get("flare", 1.0)), fold=float(o.get("pleats", .034)), seed=1); Z = c.Z
    mat, lin, trim, bc, lc, hc = cloth_mats(c, o); w = legw(c, .7, .5); hz = Z(hk(o, .16)); slit = str(o.get("slit", "front"))
    gap = o.get("open_front"); gap = (.32 if gap is True else float(gap)) if gap else (.2 if slit in ("front", "to_knee", "open") else 0.)
    hemfn = None
    t0, t1 = (gap, 2 * math.pi - gap) if gap else (-math.pi, math.pi)
    rows, ts = S.rows(hz, nr=16, nt=96, t0=t0, t1=t1, hemfn=hemfn)
    put(c, rows, mat, w, trim, closed=not gap)
    from . import art_cloth as AC
    AC.hem_strip(c, rows, w, o, bc, h=.10)
    if gap:
        for side in (rows[0][0], rows[0][-1]): pass
        c.b.tube([r[0] for r in rows], .0075, trim, w, 6); c.b.tube([r[-1] for r in rows], .0075, trim, w, 6)
        inner = [[V(p) * 1.0 for p in r] for r in rows]                              # lining visible on the open edge: a strip inside the front edges
        for e in (0, -1):
            strip = [[V(r[e]), V(r[e]) + (V(r[e + (1 if e == 0 else -1)]) - V(r[e])) * .9 + V((0, .0, 0)) * 0] for r in rows]
            c.b.grid(strip[::-1], c.b.metric(strip[::-1]), w, lin, ref=lambda p: V((0, S.cyz, V(p).z)) if True else None, flip=(e == 0))
    elif slit in ("front", "to_knee"):
        pass


alias("skirt", "robe_skirt", "long_robe")
alias("skirt", "robe_split", "long_robe", length=.3, slit="front", open_front=.18)
alias("skirt", "long_robe_open", "long_robe", open_front=True)


# ------------------------------------------------------------------------------------------------------------------ layered dress
@style("skirt", "dress_layers", doc="Layered women's skirt: 1..4 layers of shrinking length, scalloped or pointed hems with a snowflake/petal trim pattern, optional side slit and fur hem.",
       options={"length": "outer hem (0.3..0.5)", "layers": "count (3)", "robe/color": "hex", "inner": "under layer hex", "hem": "hem/trim hex", "scallops": "count (14)", "motif": "scallop|snowflake|petal|point|plain", "slit": "to_knee|front|side|none",
                "fur_hem": "hex (fur band)", "flare": "1.0 (0.8 slim .. 1.2 wide)"})
def dress_layers(c, o):
    Z = c.Z; n = max(1, min(int(o.get("layers", 3)) if not isinstance(o.get("layers"), str) else 3, 4)); outer = hk(o, .36); motif = str(o.get("motif", "scallop")); ns = int(o.get("scallops", 14))
    cols = [U.col(c, o, ("robe", "color"), c.palette.get("main", "#dfeff8")), U.col(c, o, ("inner", "lining"), c.palette.get("accent", "#2a5c9a")), U.col(c, o, ("inner2",), None) or U.col(c, o, ("lining",), "#bcd2ea")]
    hem_c = U.col(c, o, ("hem_color", "hem", "trim"), c.palette.get("trim", "#f0c24b")); tm = U.mat(c, "skirt_trim", "gold", hem_c); slit = str(o.get("slit", "none"))
    w = legw(c, .85, .5); S = Skirt(c, flare=float(o.get("flare", 1.0)), fold=.03, seed=3); fur = o.get("fur_hem")
    for i in range(n):
        layer = i                                              # 0 = innermost, n-1 = outermost
        hh = Z(min(outer + .07 * (n - 1 - layer), .75))        # inner layers are shorter
        ex = .012 * layer - .006 * (n - 1 - layer)             # outer layers sit further out
        lc = cols[0] if layer == n - 1 else (cols[1] if layer % 2 == 0 else cols[2])
        mat = c.use(f"skirt_layer{layer}", "silk", tint=hexc(lc), sway=.8, dirt=.3, tex="jacquard")
        def hemfn(t, layer=layer):
            if motif == "point": sc = 1 - abs(math.sin(t * ns / 2))
            elif motif in ("scallop", "snowflake", "petal"): sc = abs(math.cos(t * ns / 2)) ** .6
            else: sc = 0
            v = -.035 * sc * (1 if motif != "plain" else 0)
            if slit in ("to_knee", "front") and layer == n - 1: v += (Z(.62) - Z(outer) if slit == "to_knee" else Z(.5) - Z(outer)) * math.exp(-(t / .28) ** 2 * 1.5) * (1 if slit == "front" else .85)
            if slit == "side" and layer == n - 1: v += (Z(.6) - Z(outer)) * (math.exp(-((abs(t) - 1.57) / .25) ** 2))
            return v
        rows, ts = S.rows(hh, nr=12, nt=108, hemfn=hemfn, extra=ex + .004 * layer)
        put(c, rows, mat, w, tm, .0055, closed=True)
        if motif in ("snowflake", "petal") and layer == n - 1:
            for q in range(ns):                       # a small star or petal over every scallop
                t = (q + .5) / ns * 2 * math.pi - math.pi; a = S.pt(t, .93, S.z0 + (hh + hemfn(t) - S.z0) * .93, ex + .012 + .004 * layer); nrm = V((math.sin(t), -math.cos(t), 0)); dn = V((0, 0, -1))
                if abs(t) < .42 and slit in ("front", "to_knee"): continue
                if motif == "snowflake":
                    for j in range(6):
                        ang = j / 6 * 6.283; dd = nrm.cross(dn) * math.cos(ang) + dn * math.sin(ang); U.cone(c, a + dd * .003, a + dd * .02, .0035, tm, w, 4)
                    U.disc(c, a, nrm, .005, .002, tm, w, 8)
                else:
                    U.blob(c, a, dn, .008, .028, tm, w, 6)
    if fur:
        fm = U.mat(c, "skirt_fur", "fur", U.col(c, o, ("fur_hem",), "#f3f6f8"))
        hz = Z(outer)
        c.b.tube([S.pt(t, 1.0, hz + .01 + (Z(.62) - Z(outer)) * (math.exp(-(t / .28) ** 2 * 1.5) if slit in ("front", "to_knee") else 0), .026) for t in np.linspace(-math.pi, math.pi, 90, endpoint=False)], .024, fm, w, 8, closed=True)


# ------------------------------------------------------------------------------------------------------------------ veil panels (cloth sim)
@style("skirt", "veil_panels", doc="Short inner skirt plus floating veil panels: two cloth-simulated sheets (front and back, 6 pins each) over a rigid layered under-skirt (silk veil, dancer).",
       options={"robe": "veil hex", "inner": "under skirt hex", "hem": "hem hex", "length": "under skirt hem (0.5)", "veil_length": "m (0.7)", "panels": "veil count (5)"})
def veil_panels(c, o):
    o2 = dict(o); o2.setdefault("length", .5); o2["layers"] = 2; o2["motif"] = "plain"; dress_layers(c, o2)
    mat = c.use("skirt_veil", "silk", tint=hexc(U.col(c, o, ("robe", "color"), "#c9d4e4")), sway=1.0, dirt=.1, tex="jacquard")
    S = Skirt(c, seed=5); L = float(o.get("veil_length", .7)); z = S.z0 - .01
    for t0, t1 in ((-1.15, 1.15), (math.pi - 1.15, math.pi + 1.15)):
        pins = [S.pt(t, .0, z, .03) for t in np.linspace(t0, t1, 6)]
        c.cloth("skirt_panel", "pelvis", pins, L, [.08, .22], mat)


# ------------------------------------------------------------------------------------------------------------------ pteruges kilt
@style("skirt", "kilt_straps", doc="Kilt of leather straps (pteruges): 6..16 hanging flaps with hem trim and rivets, over an optional short under-skirt; materials leather|lacquer|studded.",
       options={"count": "straps (10)", "length": "hem height (0.58)", "color": "strap hex", "hem": "hem trim hex", "under": "under-skirt hex or false", "material": "leather|lacquer|studded|brigandine", "layers": "1|2 rows"})
def kilt_straps(c, o):
    Z = c.Z; n = int(o.get("count", 10)); hz = Z(hk(o, .58)); S = Skirt(c, seed=2, fold=.012); w = legw(c, .8, .55)
    kind = str(o.get("material", "leather")); kind = kind if kind in U.KINDS else "leather"
    sm = U.mat(c, "skirt_strap", kind, U.col(c, o, ("color", "robe"), c.palette.get("accent", "#b8321f"))); tm = U.mat(c, "skirt_trim", "gold", U.col(c, o, ("hem", "trim"), c.palette.get("trim", "#e3a72f")))
    if o.get("under", True) is not False:
        um = c.use("skirt_under", "linen", tint=hexc(U.col(c, o, ("under",), "#1d1815"), .9), sway=.5)
        rows, ts = S.rows(Z(hk(o, .58) + .1), nr=8, nt=64, extra=-.006); put(c, rows, um, w, None, closed=True)
    layers = int(o.get("layers", 2))
    for ly in range(layers):
        hh = hz + (Z(.0) * 0 if ly == 0 else Z(.07) - Z(0)) * (1 if ly else 0); off = .014 + .012 * (layers - 1 - ly); nn = n if ly == 0 else n; ph = 0 if ly == 0 else math.pi / n
        for i in range(nn):
            tc = i / nn * 2 * math.pi - math.pi + ph; hw = math.pi / nn * .93; rows = []
            for a in range(6):
                k = a / 5; z = S.z0 + ((hh if ly == 0 else hh + Z(.09) - Z(0)) - S.z0) * k
                rows.append([S.pt(tc + hw * u, k, z, off + .02 * k) for u in (-1, -.34, .34, 1)])
            put(c, rows, sm, w, tm, .0055)
            c.b.tube([rows[0][0], rows[0][-1]], .004, tm, w, 5)
            p = V(rows[1][1]) * .5 + V(rows[1][2]) * .5; U.stud(c, p, V((math.sin(tc), -math.cos(tc), 0)), .0055, tm, w, 6)


alias("skirt", "pteruges", "kilt_straps")
alias("skirt", "kilt", "kilt_straps")
alias("skirt", "rattan_strips_layered", "kilt_straps", material="brigandine", count=12, color="#8a5a2b", hem="#c9a13a", under="#5a3a22")
alias("skirt", "leather_strips", "kilt_straps")


# ------------------------------------------------------------------------------------------------------------------ short skirt
@style("skirt", "short_skirt", doc="Plain short skirt with pleats: flared, mid-thigh to above the knee; hem plain|scallop|zigzag|fringe.", options={"length": "0.55..0.75 (0.66)", "robe/color": "hex", "flare": "1.0..1.4", "pleats": "amplitude", "hem": "hex trim", "hem_style": "plain|scallop|zigzag|fringe"})
def short_skirt(c, o):
    Z = c.Z; S = Skirt(c, flare=float(o.get("flare", 1.15)), fold=float(o.get("pleats", .05)), seed=4); w = legw(c, .85, .6); mat, lin, trim, *_ = cloth_mats(c, o); hs = str(o.get("hem_style", "plain"))
    def hemfn(t):
        if hs == "scallop": return -.03 * abs(math.cos(t * 7))
        if hs == "zigzag": return -.035 * abs(((t * 6 / math.pi) % 2) - 1)
        return 0.
    rows, ts = S.rows(Z(hk(o, .66)), nr=10, nt=100, hemfn=hemfn)
    put(c, rows, mat, w, trim, .005, closed=True)
    if hs == "fringe":
        for i in range(0, 100, 2): p = rows[-1][i]; c.b.tube([p, p + V((0, 0, -.05))], .0025, trim, w, 4)


# ------------------------------------------------------------------------------------------------------------------ loincloth
@style("skirt", "loincloth", doc="Barbarian loincloth: front and back pelt/cloth flaps from a thick belt, optional hanging tail, no cover on the sides.",
       options={"fur": "tiger|leopard|bear|wolf|cloth", "length": "0.55 (hem height)", "belt": "hex", "width": "m (0.22)", "tail": "bool", "trim": "hex"})
def loincloth(c, o):
    Z = c.Z; S = Skirt(c, fold=.01, seed=6); w = legw(c, .6, .5); kind = o.get("fur") if o.get("fur") in U.KINDS else "tiger"
    fm = U.mat(c, "skirt_pelt", kind, U.col(c, o, ("color",), None)); bm = U.mat(c, "skirt_belt", "leather", U.col(c, o, ("belt",), "#4a3626")); tm = U.mat(c, "skirt_trim", "bronze", U.col(c, o, ("trim",), None))
    hz = Z(hk(o, .55)); wd = float(o.get("width", .22)) / 2
    for fb, t0 in ((1, 0.0), (1, math.pi)):
        tw = wd / .28; rows = []
        for a in range(9):
            k = a / 8; z = S.z0 + (hz - S.z0) * k - (.03 * math.sin(k * 3.1) if t0 == 0 else 0)
            row = []
            for u in np.linspace(-1, 1, 9):
                tt = t0 + u * tw * (1 - .25 * k) ; row.append(S.pt(tt, k * .6, z, .02 + .025 * k) + V((0, 0, -.03 * (abs(u) ** 2) * k * 1.4)))
            rows.append(row)
        put(c, rows, fm, w, bm, .01)
    for z, r in ((S.z0 + .02, .026), (S.z0 - .012, .02)):
        c.b.tube([S.pt(t, 0, z, .03) for t in np.linspace(-math.pi, math.pi, 56, endpoint=False)], r, bm, w, 8, closed=True)
    U.disc(c, S.pt(0, 0, S.z0 + .01, .05), V((0, -1, 0)), .035, .012, tm, w, 16, dome=.008)
    if o.get("tail", True):
        p = S.pt(math.pi, 0, S.z0 - .02, .05); c.b.tube([p, p + V((0, .06, -.14)), p + V((.02, .1, -.3))], [.018, .016, .006], fm, w, 6)


alias("skirt", "fur_loincloth", "loincloth")


# ------------------------------------------------------------------------------------------------------------------ fauld
@style("skirt", "fauld", doc="Armored fauld: 2..4 tiers of overlapping lamellar plates around the waist, optional gap at front/back for striding (split), width scales the flare (heavy tassets).",
       options={"tiers": "count (3)", "length": "hem height (0.5)", "color": "plate hex", "trim": "hex", "split": "front|back|both|none", "width": "flare 1.0..1.5", "lining": "cloth hex"})
def fauld(c, o):
    Z = c.Z; nt_ = int(o.get("tiers", 3)); hz = Z(hk(o, .5)); wd = float(o.get("width", 1.0)); S = Skirt(c, flare=.95 * wd, fold=.0, seed=8); w = legw(c, .6, .55); split = str(o.get("split", "none"))
    pm = U.mat(c, "skirt_plate", _k if (_k := o.get("metal")) in U.KINDS else "plate", U.col(c, o, ("color", "plate"), c.palette.get("metal", "#c9d2de"))); tm = U.mat(c, "skirt_trim", "gold", U.col(c, o, ("trim",), c.palette.get("trim", "#c8923a")))
    lin = c.use("skirt_under", "linen", tint=hexc(U.col(c, o, ("lining", "under"), "#1b1722"), .9), sway=.5)
    rows, _ = S.rows(hz + .03, nr=8, nt=64, extra=-.01); put(c, rows, lin, w, None, closed=True)
    gaps = []
    if split in ("front", "both"): gaps.append(0.0)
    if split in ("back", "both"): gaps.append(math.pi)
    zs = [S.z0 + (hz - S.z0) * q / nt_ for q in range(nt_ + 1)]
    for q in range(nt_):
        za, zb = zs[q] + .012, zs[q + 1] - .01 * 0; ka, kb = q / nt_, (q + 1) / nt_
        segs = []; ncut = 14 + 6 * q
        a_edges = np.linspace(-math.pi, math.pi, ncut * 2 + 1)
        arcs = [(-math.pi, math.pi)]
        if gaps: arcs = [(.3, math.pi - .3), (math.pi + .3, 2 * math.pi - .3)] if split == "both" else ([(.3, 2 * math.pi - .3)] if split == "front" else [(-math.pi + .3, math.pi - .3)])
        for (ta, tb) in arcs:
            rr = []
            for a in range(4):
                k = ka + (kb - ka) * a / 3 * 1.18; z = zs[q] + (zs[q + 1] - zs[q]) * a / 3 * 1.18
                rr.append([S.pt(t, min(k, 1), z, .016 + .012 * q + .006 * math.sin(a / 3 * 3.1) + .005 * (math.cos(t * ncut) * 0 )) for t in np.linspace(ta, tb, ncut * 3 + 1)])
            put(c, rr, pm, w, tm, .006)
            c.b.tube([rr[0][i] for i in range(len(rr[0]))], .004, tm, w, 5)
            for i in range(0, ncut * 3 + 1, 3): c.b.tube([rr[0][i], rr[-1][i]], .0028, tm, w, 4)


alias("skirt", "heavy_tassets", "fauld", width=1.3, tiers=3, length=.44, metal="iron", color="#1b1722")
alias("skirt", "lamellar_fauld", "fauld")
alias("skirt", "plates_knee", "fauld", length=.44, tiers=3, split="front")
alias("skirt", "tasset", "tassets")


# ------------------------------------------------------------------------------------------------------------------ beast apron
@style("skirt", "beast_apron", doc="Front apron with a beast face (tiger, lion, dragon) at the belt and on the apron plate, over a short cloth skirt with side tassets.",
       options={"kind": "tiger|lion|dragon|ox", "color": "cloth hex", "plate": "apron plate hex", "metal": "gold|bronze|steel", "length": "apron hem (0.5)"})
def beast_apron(c, o):
    Z = c.Z; S = Skirt(c, seed=9, fold=.02); w = legw(c, .8, .55); mat, lin, trim, *_ = cloth_mats(c, o)
    rows, _ = S.rows(Z(.58), nr=10, nt=90); put(c, rows, mat, w, trim, .006, closed=True)
    ap = U.mat(c, "skirt_apron", "lacquer", U.col(c, o, ("plate", "color2"), c.palette.get("accent", "#a8101c"))); tm = U.mat(c, "skirt_trim", "gold", U.col(c, o, ("trim",), c.palette.get("trim", "#c8923a")))
    hz = Z(hk(o, .5)); rr = []
    for a in range(9):
        k = a / 8; z = S.z0 + (hz - S.z0) * k; rr.append([S.pt(t, .45 * (a / 8) + .02, z, .03 + .012 * k) for t in np.linspace(-.3 + .1 * k, .3 - .1 * k, 7)])
    put(c, rr, ap, w, tm, .007, top_trim=True)
    hm = {"skin": U.mat(c, "skirt_beast", "gold", None), "fang": U.mat(c, "skirt_fang", "bone"), "eye": c.use("skirt_eye", "trim", tint=hexc("#ffcf5a", 1.6), emission=[1, .7, .2, 2.2]), "inner": c.use("skirt_inner", "leather_red", tint=hexc("#5a0f0c"))}
    kind = str(o.get("kind", "tiger"))
    front = S.pt(0, 0, S.z0 + .01, .056); _beast.beast_head(c, front, V((0, -1, -.05)), V((0, 0, 1)), .12, kind, hm, w, open_jaw=.2)
    m2 = S.pt(0, .35, S.z0 + (hz - S.z0) * .55, .05); _beast.beast_head(c, m2, V((0, -1, -.1)), V((0, 0, 1)), .095, kind, hm, w, open_jaw=.15)
    for t in np.linspace(-math.pi, math.pi, 50, endpoint=False): pass
    c.b.tube([S.pt(t, 0, S.z0 + .012, .03) for t in np.linspace(-math.pi, math.pi, 56, endpoint=False)], .02, U.mat(c, "skirt_belt", "leather", "#2a2018"), w, 8, closed=True)


# ------------------------------------------------------------------------------------------------------------------ split skirt
@style("skirt", "split_skirt", doc="Split skirt over trousers: front and back panels (and optional side flaps) from the belt to the knee, open at the sides, lined, gold edge.",
       options={"length": "0.4", "color": "hex", "lining": "hex", "trim": "hex", "side_flaps": "bool", "panel_width": "radians (1.05)"})
def split_skirt(c, o):
    Z = c.Z; S = Skirt(c, flare=1.0, fold=.02, seed=10); w = legw(c, .6, .5); mat, lin, trim, *_ = cloth_mats(c, o); hz = Z(hk(o, .4)); pw = float(o.get("panel_width", 1.05))
    panels = [(0.0, pw)] + [(math.pi, pw)] + ([(1.5708, .45), (-1.5708, .45)] if o.get("side_flaps", False) else [])
    for tc, hw in panels:
        rows = []
        for a in range(12):
            k = a / 11; z = S.z0 + (hz - S.z0) * k; rows.append([S.pt(tc + hw * u, k * .85, z + (.02 * (1 - abs(u) ** 2) if a == 11 else 0), .018 + .03 * k) for u in np.linspace(-1, 1, 21)])
        put(c, rows, mat, w, trim, .007)
        c.b.tube([r[0] for r in rows], .005, trim, w, 5); c.b.tube([r[-1] for r in rows], .005, trim, w, 5)
        rows2 = [[V(p) + V((0, 0, 0)) + (V(p) - V((0, S.cyz, V(p).z))).normalized() * -.004 for p in r] for r in rows]
        c.b.grid(rows2, c.b.metric(rows2), w, lin, ref=lambda p: V((0, S.cyz, V(p).z)) * 2 - V(p))
    c.b.tube([S.pt(t, 0, S.z0 + .01, .022) for t in np.linspace(-math.pi, math.pi, 56, endpoint=False)], .016, c.use("skirt_sash", "silk", tint=hexc(U.col(c, o, ("sash",), "#8a1f1c")), tex="jacquard"), w, 7, closed=True)


# ------------------------------------------------------------------------------------------------------------------ belt fringe / short apron
@style("skirt", "belt_fringe", doc="Fringe of hanging cords with bronze bells around the belt, plus an optional short brocade apron (apron: hex) with hem band.",
       options={"count": "cords (44)", "length": "m (0.14)", "cord": "hex", "bell": "bronze|gold", "apron": "hex or false", "hem": "hex", "bells": "bool"})
def belt_fringe(c, o):
    Z = c.Z; S = Skirt(c, seed=11, fold=.0); w = legw(c, .7, .55); n = int(o.get("count", 44)); L = float(o.get("length", .14)) * (1 if not isinstance(o.get("length"), str) else 1)
    cm = U.mat(c, "skirt_cord", "silk", U.col(c, o, ("cord", "color"), c.palette.get("trim", "#c9a24a"))); bm = U.mat(c, "skirt_bell", "bronze" if o.get("bell", "bronze") == "bronze" else "brass", None)
    ap = o.get("apron", True)
    if ap and ap is not False:
        mat = c.use("skirt_apron", "silk", tint=hexc(U.col(c, o, ("apron", "color"), c.palette.get("main", "#1f7a8c"))), sway=.6, tex="brocade_cloud" if False else "jacquard"); hm = U.mat(c, "skirt_hem", "gold", U.col(c, o, ("hem",), "#c9a24a"))
        rr = []
        for a in range(8):
            k = a / 7; z = S.z0 + (Z(.62) - S.z0) * k; rr.append([S.pt(t, k * .5, z, .024 + .016 * k) for t in np.linspace(-.62 + .08 * k, .62 - .08 * k, 13)])
        put(c, rr, mat, w, hm, .008)
        rows, _ = S.rows(Z(.72), nr=6, nt=70, extra=-.004); put(c, rows, mat, w, hm, .006, closed=True)
    c.b.tube([S.pt(t, 0, S.z0 + .008, .03) for t in np.linspace(-math.pi, math.pi, 56, endpoint=False)], .016, U.mat(c, "skirt_belt", "leather", "#2a2018"), w, 7, closed=True)
    if o.get("bells", True):
        for i in range(n):
            t = i / n * 2 * math.pi - math.pi; p = S.pt(t, 0, S.z0 - .002, .034); ln = L * (1.0 if i % 2 else .75)
            c.b.tube([p, p + V((0, 0, -ln))], .0022, cm, w, 4)
            U.lathe_at(c, [(.001, 0), (.0075, -.002), (.0105, -.009), (.011, -.015), (.008, -.019), (.001, -.0195)], p + V((0, 0, -ln - .002)), V((0, 0, 1)), bm, w, 8)


alias("skirt", "short_apron", "belt_fringe")
alias("skirt", "apron", "belt_fringe", bells=False)


@style("skirt", "none", doc="No skirt: trousers only (the body slot makes the trousers).")
def none_(c, o): pass


alias("skirt", "bare", "none")
alias("skirt", "false", "none")


# ------------------------------------------------------------------------------------------------------------------ extended robe_only
_ROBE_ORIG = REG["skirt"]["robe_only"][0]
NEW_KEYS = ("layers", "fur_hem", "slit", "inner", "hem", "veil", "hem_color", "motif", "open_front")


@style("skirt", "robe_only", doc="Cloth robe only (to the knee by default).  With layers / slit / fur_hem / inner / hem / veil it builds a layered women's skirt or a long robe instead.",
       options={"length": "hem height", "robe": "hex", "layers": "count or 'veil_5_panels'", "slit": "front|to_knee|side", "fur_hem": "hex", "inner": "hex", "hem": "hex"})
def robe_only(c, o):
    if not any(k in o for k in NEW_KEYS): return _ROBE_ORIG(c, o)
    lay = o.get("layers")
    if isinstance(lay, str) and "veil" in lay: return veil_panels(c, dict(o, layers=2))
    return dress_layers(c, dict(o, layers=(lay if isinstance(lay, int) else 1 if o.get("fur_hem") else 2), motif=o.get("motif", "plain")))


def infer(o):
    t = " ".join(str(o.get(k, "")) for k in ("type", "front", "layers", "cloth")).lower()
    if "strip" in t or o.get("count"): return "kilt_straps"
    if o.get("robe") or o.get("inner") or o.get("fur_hem"): return "robe_only"
    return "tassets"


INFER["skirt"] = infer
