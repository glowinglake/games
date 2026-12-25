"""Arm styles: vambraces and bracers of many kinds, banded / chain / ringed bracers, gauntlets with fists, wide flared scholar sleeves (rigid or cloth sim),
armored scale sleeves, gloves, arm wraps, jewelry rings, forearm shields, spiked bracers, per-side mixes.

Common options: side (both|left|right) or left/right dicts (style `mixed`), color/metal (hex or kind word), trim, length (fraction of the forearm, up to 1.08),
add-ons for every style: gloves (kind or hex), rings (arm rings per arm), bangles, finger_ring (middle|index|ring|pinky), thumb_ring (true|left|right), wrist_bells, cuff_fur (hex).
Sleeve and bare-arm colours come from the body slot (arms.sleeve, arms.sleeve_color, arms.bare, arms.left/right.bare).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias, REG, ALIAS, INFER
from . import _util as U
from ..core import hexc, IDX, BONES, B
from ..geo import ss


def posed(c, name):
    pb = c.arm.pose.bones.get(name)
    return c.arm.matrix_world @ pb.head if pb else None


def limb_r(c, A_, B_, t, nr=10):
    """Median radius of the body around the axis A_->B_ at fraction t."""
    ax = (B_ - A_).normalized(); cc = A_ + (B_ - A_) * t; ff = V((0, -1, 0)); ff = (ff - ax * ff.dot(ax)).normalized(); oo = ax.cross(ff); rs = []
    for i in range(nr):
        x = i / nr * 2 * math.pi; dd = ff * math.cos(x) + oo * math.sin(x); h = c.T_all.ray_cast(cc + dd * .14, -dd, .14)
        if h[0]: rs.append((h[0] - cc).length)
    return float(np.median(rs)) if rs else .04


def _kind(o, keys, default):
    for k in keys:
        v = o.get(k)
        if isinstance(v, str) and v in U.KINDS: return v
    return default


def _mats(c, o, kind, col_default=None, trim_default=None):
    pal = c.palette; k = _kind(o, ("metal", "bracers", "vambraces", "bracer", "vambrace", "kind"), kind)
    col = U.col(c, o, ("color", "metal", "bracer_metal", "bracer_color", "vambrace_color", "plate"), col_default or (pal.get("metal", "#c9d2de") if k in ("steel", "iron") else None))
    trim = U.col(c, o, ("trim", "bracer_trim", "edge"), trim_default or pal.get("trim", "#c8923a"))
    return U.mat(c, "arm_plate", k, col), U.mat(c, "arm_trim", "gold", trim), col, trim


def _fa(c, s):
    S, E_, H, d, f, oo = U.arm_frame(c, s); return S, E_, H, d, f, oo, U.wfix(c, {"la_" + s: 1})


# ---------------------------------------------------------------------------------------------------------------- add-ons for every style
def _addons(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); g = U.sg(s); hw = U.wfix(c, {"hand_" + s: 1}); ax = (H - E_).normalized(); L = (H - E_).length
    gl = o.get("gloves") or o.get("glove")
    if gl:
        gk = gl if isinstance(gl, str) and gl in U.KINDS else "leather"; gcol = gl if isinstance(gl, str) and gl.startswith("#") else U.col(c, o, ("glove_color",), None)
        gm = U.mat(c, "arm_glove", gk, gcol); F2 = posed(c, B + s.upper() + " Finger2") or (H + ax * .08)
        U.limb(c, H, F2, -.1, 1.02, .005, gm, hw, nu=14, nv=5, trim=False)
        r1 = limb_r(c, E_, H, .92) + .022
        cuff = [(r1 - .018, -.075), (r1, -.06), (r1 + .018, -.012), (r1 + .018, .03), (r1 - .004, .035)]       # flared cuff of the glove
        U.lathe_at(c, [(a, b + .02) for a, b in cuff], H - ax * .075, ax, gm, law, 20, xd=oo)
    nr = int(o.get("rings", o.get("rattan_rings", 0)) or 0)
    if nr:
        rm = U.mat(c, "arm_ring", _kind(o, ("ring_metal_kind",), "bronze"), U.col(c, o, ("ring_metal", "ring_color"), None))
        S_E = (E_ - S); aw = U.arm_weight_fn(c, s)
        for i in range(nr):
            t = .42 + .17 * i; cen = S + S_E * t; U.band(c, cen, S_E, limb_r(c, S, E_, t) + .014, .0085, rm, aw, xd=oo, n=20, seg=7)
    nb = int(o.get("bangles", 0) or 0)
    if nb:
        bm = U.mat(c, "arm_bangle", _kind(o, ("bangle_kind",), "gold"), U.col(c, o, ("bangle_color",), None))
        for i in range(nb): U.band(c, H - ax * (.015 + .017 * i), ax, limb_r(c, E_, H, .97) + .012, .005, bm, law, xd=oo, n=18)
    fr = o.get("finger_ring")
    if fr and (fr in (True, "both", "all") or fr in ("middle", "index", "ring", "pinky") or fr in (s, U.SIDE_NAME[s])):
        nm = {"index": 1, "middle": 2, "ring": 3, "pinky": 4, "True": 2}.get(str(fr), 2)
        a = posed(c, f"{B}{s.upper()} Finger{nm}"); b_ = posed(c, f"{B}{s.upper()} Finger{nm}1")
        if a and b_:
            rm = U.mat(c, "arm_fingerring", _kind(o, ("ring_kind",), "silver"), U.col(c, o, ("ring_metal", "ring_color"), "#c4d2e0"))
            U.band(c, a + (b_ - a) * .42, b_ - a, .0105, .0032, rm, hw, xd=oo, n=12, seg=5)
            U.stud(c, a + (b_ - a) * .42 + (V((0, 0, 1)) * .0105), V((0, 0, 1)), .0045, rm, hw)
    tr = o.get("thumb_ring")
    if tr and (tr is True or tr in ("both", s, U.SIDE_NAME[s])):
        a = posed(c, f"{B}{s.upper()} Finger0"); b_ = posed(c, f"{B}{s.upper()} Finger01")
        if a and b_:
            rm = U.mat(c, "arm_thumbring", "jade", None)
            U.band(c, a + (b_ - a) * .6, b_ - a, .0135, .0045, rm, hw, xd=oo, n=12, seg=6, rx=.011)
    if o.get("wrist_bells"):
        bm = U.mat(c, "arm_bell", "bronze", None); r = limb_r(c, E_, H, .95) + .02
        for q in (-1, 0, 1):
            p = H + (ax * -.01) + (f * math.cos(1.57 + q * .9) + oo * math.sin(1.57 + q * .9)) * r * 0 + V((0, 0, -r)) + f * (q * .02)
            c.b.tube([p + V((0, 0, r - .004)) * 0 + V((0, 0, .004)), p + V((0, 0, -.012))], .002, bm, law, 5)
            U.lathe_at(c, [(.001, 0), (.009, -.003), (.0125, -.012), (.013, -.018), (.01, -.022), (.002, -.0225)], p + V((0, 0, -.012)), V((0, 0, 1)), bm, law, 10)
    if o.get("cuff_fur"):
        fm = U.mat(c, "arm_cuff_fur", "fur", U.col(c, o, ("cuff_fur",), "#f3f6f8")); r = limb_r(c, E_, H, .93) + .03
        for k_, rr in ((.0, .028), (.02, .026)): U.band(c, H - ax * (.03 + k_), ax, r + .004, rr, fm, law, xd=oo, n=22, seg=8)


# ---------------------------------------------------------------------------------------------------------------- vambraces
def _vambrace(c, s, o, kind, length=.78, flare=0., rivets=False, bands=0, spikes=0, ridge=.005, off=.021, t_end=.93, cap=False):
    S, E_, H, d, f, oo, law = _fa(c, s); pm, tm, col, trim = _mats(c, o, kind); ax = (H - E_).normalized(); L = (H - E_).length
    length = float(o.get("length", length)); length = min(length, 1.08); t1 = min(t_end + max(length - .93, 0), 1.03) if length > .93 else t_end; t0 = max(t1 - length, -.02)
    U.limb(c, E_, H, t0, t1, off, pm, law, ridge=ridge, trim=tm, nu=26)
    if flare:
        r0 = limb_r(c, E_, H, t0 + .05) + off
        U.shell(c, E_ + ax * L * t0, ax, oo, f, 0, .09, lambda k, x: r0 + flare * (1 - k) ** 1.6, math.pi, pm, law, 4, 24)
    for i in range(bands):
        t = t0 + .08 + (length - .16) * (i / max(bands - 1, 1)); U.band(c, E_ + ax * L * t, ax, limb_r(c, E_, H, t) + off + .003, .0055, tm, law, xd=oo, n=26)
    if rivets:
        for t in (t0 + .05, t1 - .05):
            for i in range(10):
                a = i / 10 * 6.283; dd = f * math.cos(a) + oo * math.sin(a); p = E_ + ax * L * t + dd * (limb_r(c, E_, H, t) + off + .004); U.stud(c, p, dd, .0058, tm, law, 8)
    for i in range(spikes):
        t = t0 + .15 + (length - .3) * i / max(spikes - 1, 1) if spikes > 1 else t0 + length * .5
        dd = oo * .9 + f * .0 + V((0, 0, .0)); p = E_ + ax * L * t + oo * (limb_r(c, E_, H, t) + off); U.cone(c, p, p + (oo + V((U.sg(s) * .15, 0, 0))).normalized() * .05, .012, pm, law, 8)
    if cap:
        U.lathe_at(c, [(.001, .0), (.05, .004), (.058, .02), (.045, .04), (.001, .05)], E_ + (E_ - S).normalized() * -.02 + oo * .02, oo, pm, law, 20)


def _each(c, o, fn):
    for s in U.sides(o):
        fn(s); _addons(c, s, o)


@style("arms", "vambraces", doc="Plain forearm vambraces in any metal (steel, iron, silver, gold, bronze), gold rims and optional rivets or bands; length up to 1.08 of the forearm.",
       options={"metal": "steel|iron|bronze|gold|brass or hex", "color": "hex", "trim": "hex", "length": "0.3..1.08 (0.78)", "rivets": "bool", "bands": "count", "flare": "m elbow flare (0)", "side": "both|left|right"})
def vambraces(c, o): _each(c, o, lambda s: _vambrace(c, s, o, "iron" if o.get("metal") == "iron" else "steel", rivets=bool(o.get("rivets", False)), bands=int(o.get("bands", 0)), flare=float(o.get("flare", 0))))


@style("arms", "heavy_vambraces", doc="Thick oversized iron/bronze vambraces with a flared elbow guard, bands and rivets (brutes, generals).",
       options={"metal": "iron|bronze|gold|steel", "color": "hex", "trim": "hex", "length": "(0.9)", "side": "both|left|right"})
def heavy_vambraces(c, o): _each(c, o, lambda s: _vambrace(c, s, o, "iron", length=.92, flare=.022, rivets=True, bands=2, ridge=.012, off=.03, cap=False))


@style("arms", "lacquer_vambraces", doc="Lacquered vambraces with a flared elbow cup, gold rivets and rim (generals in black or red lacquer).",
       options={"color": "lacquer hex", "rivets": "gold rivet hex", "trim": "hex", "length": "(0.85)", "side": "both|left|right"})
def lacquer_vambraces(c, o):
    o = dict(o, metal="lacquer"); o.setdefault("trim", o.get("rivets", "#c8a24a")); _each(c, o, lambda s: _vambrace(c, s, o, "lacquer", length=.86, flare=.016, rivets=True, ridge=.008, off=.024))


@style("arms", "spiked_bracers", doc="Vambraces with a row of cone spikes along the outer edge.", options={"metal": "iron|steel", "color": "hex", "spikes": "count (4)", "length": "(0.8)", "side": "both|left|right"})
def spiked_bracers(c, o): _each(c, o, lambda s: _vambrace(c, s, o, "iron", length=.82, spikes=int(o.get("spikes", 4)), bands=2, off=.024))


def _banded(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length
    lk = U.mat(c, "arm_leather", "leather", U.col(c, o, ("color", "leather"), "#5a4332")); im = U.mat(c, "arm_iron", "iron", U.col(c, o, ("band_color", "iron"), None)); tm = U.mat(c, "arm_trim", "gold", U.col(c, o, ("trim",), "#c8923a"))
    n = int(o.get("bands", 3)); length = min(float(o.get("length", .82)), 1.08); t1 = .95; t0 = t1 - length
    U.limb(c, E_, H, t0, t1, .021, lk, law, ridge=.003, trim=False, nu=22)
    for i in range(n):
        t = t0 + .07 + (length - .14) * i / max(n - 1, 1); r = limb_r(c, E_, H, t) + .026
        U.limb(c, E_, H, t - .035, t + .035, .026, im, law, trim=im, nu=22, nv=2)
        for q in range(6): a = q / 6 * 6.283; dd = f * math.cos(a) + oo * math.sin(a); U.stud(c, E_ + ax * L * t + dd * (r + .002), dd, .0045, tm, law, 6)


@style("arms", "banded_bracers", doc="Leather bracers with iron bands and rivets (leather_iron_bands, iron-banded wrist guard).",
       options={"color": "leather hex", "band_color": "iron hex", "bands": "count (3)", "length": "(0.82; 0.35 = wrist guard)", "side": "both|left|right"})
def banded_bracers(c, o): _each(c, o, lambda s: _banded(c, s, o))


def _chain(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length
    mm = U.mat(c, "arm_mail", "mail", U.col(c, o, ("bracer_metal", "color", "metal"), None)); im = U.mat(c, "arm_iron", "iron", U.col(c, o, ("link_color",), "#c9ced4"))
    U.limb(c, E_, H, .06, .98, .021, mm, law, ridge=.004, trim=im, nu=24)
    for i in range(7):
        t = .1 + i * .12; r = limb_r(c, E_, H, t) + .026; a0 = ax * L * t + E_
        U.band(c, a0, ax, r, .004, im, law, xd=oo, n=22, seg=5)
        for q in range(8):                                  # chain links between rings
            a = q / 8 * 6.283 + i * .4; dd = f * math.cos(a) + oo * math.sin(a); U.band(c, a0 + dd * (r + .001) + ax * L * .06, dd.cross(ax), .007, .0018, im, law, xd=ax, n=8, seg=4, rx=.011)


@style("arms", "chain_bracers", doc="Chain-linked iron bracers: ring-mail tube with linked iron rings and optional wrist bells (wrist_bells).",
       options={"color": "mail tint hex", "link_color": "hex", "wrist_bells": "bool", "side": "both|left|right"})
def chain_bracers(c, o): _each(c, o, lambda s: _chain(c, s, o))


def _ringed(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length; length = min(float(o.get("length", 1.0)), 1.08)
    lk = U.mat(c, "arm_leather", "leather", U.col(c, o, ("sleeve_color", "leather"), "#3a3028")); im = U.mat(c, "arm_ring", "steel", U.col(c, o, ("bracer_metal", "color", "metal"), "#aab4bf"))
    t1 = min(.97 + (length - 1.0) * .5, 1.04); t0 = t1 - length * .98
    U.limb(c, E_, H, t0, t1, .02, lk, law, ridge=.002, trim=False, nu=22)
    n = int(o.get("rings", 6)) if o.get("rings") else 6
    for i in range(n):
        t = t0 + .05 + (t1 - t0 - .1) * i / (n - 1); U.band(c, E_ + ax * L * t, ax, limb_r(c, E_, H, min(t, .98)) + .0235, .0052, im, law, xd=oo, n=26, seg=6)
    U.limb(c, E_, H, t1 - .05, t1 + .005, .026, im, law, trim=False, nu=22, nv=2)


@style("arms", "ringed_bracers", doc="Long leather bracers ringed with iron hoops that make the arms look longer (length up to 1.08); thumb_ring adds an archer's jade ring.",
       options={"color": "leather hex", "bracer_metal": "ring hex", "rings": "count (6)", "length": "(1.0..1.08)", "thumb_ring": "true|left|right", "side": "both|left|right"})
def ringed_bracers(c, o):
    n = o.get("rings"); _each(c, o, lambda s: _ringed(c, s, dict(o, rings=n if n else 6)))


def _gauntlet(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length; hw = U.wfix(c, {"hand_" + s: 1}); size = float(o.get("fist_size", o.get("size", 1)))
    lk = U.mat(c, "arm_hide", "leather", U.col(c, o, ("color", "hide"), "#6b4a34")); im = U.mat(c, "arm_iron", "iron", U.col(c, o, ("band_color", "metal"), None))
    U.limb(c, E_, H, -.05, .96, .03, lk, law, ridge=.005, trim=im, nu=24, nv=9)
    n = int(o.get("hoops", 4))
    for i in range(n):
        t = .08 + (.8) * i / max(n - 1, 1); U.band(c, E_ + ax * L * t, ax, limb_r(c, E_, H, t) + .034, .0075, im, law, xd=oo, n=24, seg=7)
    F2 = posed(c, B + s.upper() + " Finger2") or (H + ax * .1); hd = (F2 - H).normalized(); cen = H + hd * (.055 * size)
    U.blob(c, cen, hd, .062 * size, .14 * size, lk, hw, 16, prof=[(.001, 0), (.6, .1), (.95, .35), (1., .6), (.8, .88), (.001, 1.)])
    U.band(c, H + hd * .0, hd, .052 * size, .012, im, hw, xd=oo, n=20, seg=7)
    for q in range(4):
        a = (q - 1.5) * .34 + 1.57; dd = (oo * math.cos(a) + f * math.sin(a)); p = cen + hd * .06 * size + dd * .058 * size; U.stud(c, p, dd, .0095 * size, im, hw, 8)


@style("arms", "gauntlets", doc="Elbow-length ox-hide gauntlets bound with iron hoops and a fist block with studs (fist_size makes oversized fists).",
       options={"color": "hide hex", "metal": "iron hex", "hoops": "count (4)", "fist_size": "1.0..1.8", "side": "both|left|right"})
def gauntlets(c, o): _each(c, o, lambda s: _gauntlet(c, s, o))


# ---------------------------------------------------------------------------------------------------------------- wide sleeves
def _wide(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length; g = U.sg(s)
    wd = float(o.get("sleeve_width", o.get("width", 1.3))); hang = float(o.get("hang", .55 if wd > 1.1 else .3)) * (1.0 if not isinstance(o.get("hang"), str) else 1)
    outer = U.mat(c, "arm_sleeve", "silk" if o.get("silk", True) else "cloth", U.col(c, o, ("sleeve", "sleeve_color", "color"), c.palette.get("main", "#e8e8e4")), sway=0.0, dirt=.25)
    lin = U.mat(c, "arm_lining", "silk", U.col(c, o, ("lining",), c.palette.get("accent", "#1c3f7a")), sway=0.0, dirt=.25)
    tm = U.mat(c, "arm_trim", "gold", U.col(c, o, ("trim", "edge"), c.palette.get("trim", "#c8923a")))
    r_e = limb_r(c, E_, H, .08) + .014; r_w = limb_r(c, E_, H, .97) + .014; nv, nu = 8, 28; rows = []
    wfun = U.wfrom(c, s, "ua_" + s, "la_" + s, E_, ax, -.03, .06)
    Wmax = (r_w + .055 * wd) if wd > 1 else r_w + .02
    for a in range(nv + 1):
        k = a / nv; r = r_e + (r_w - r_e) * k + (Wmax - r_w) * ss(.3, 1.0, k) ** 1.4 * (1 if wd > 1 else 0) + .004
        cc = E_ + ax * L * (.0 + 1.02 * k) + V((0, 0, -.045 * wd * k * k * (1 if wd > 1 else 0)))
        rows.append([cc + (oo * math.cos(x) + f * math.sin(x)) * r * (1 + .05 * math.sin(x * 3) * k) for x in np.linspace(-math.pi, math.pi, nu + 1)])
    ref = lambda p: E_ + ax * (V(p) - E_).dot(ax)
    c.b.grid(rows[::-1], c.b.metric(rows[::-1]), wfun, outer, ref=ref)
    c.b.tube(rows[-1], .0055, tm, law, 6, closed=False)
    if wd > 1.05 and hang > .08:
        L2 = hang
        if o.get("sim", False):
            pins = [rows[-1][int(nu * (.5 + .22 * (i - 2) / 2) )] if False else rows[-1][int(nu * (.14 + .2 * i))] for i in range(5)]
            c.cloth("skirt_panel", "la_" + s, pins, L2, [Wmax * 2.2, Wmax * 2.6], outer)
        else:
            drop = []                                       # hanging lobe: the lower half of the hem falls down by `hang` (columns of the lower half only, no collapsed quads)
            xs_ = np.linspace(math.pi / 2, 3 * math.pi / 2, 15)
            for a in range(7):
                k = a / 6; row = []
                for x in xs_:
                    base = rows[-1][min(int(((x + math.pi) % (2 * math.pi)) / (2 * math.pi) * nu), nu)]; wgt = max(0., -math.cos(x)) ** .8 + .006 / max(L2, .05)
                    row.append(base + V((0, 0, -L2 * k * wgt * (1 - .25 * k))))
                drop.append(row)
            c.b.grid(drop, c.b.metric(drop), law, outer, ref=ref)
            c.b.grid([[V(p) + V((0, 0, .004)) for p in r] for r in drop[::-1]], c.b.metric(drop), law, lin, ref=lambda p: ref(p) * 0 + V((0, 0, 1)) * 0 + V(p) * 0 + (E_ + ax * L * 1.02 + V((0, 0, -.1))))
            c.b.tube(drop[-1], .0055, tm, law, 6)


@style("arms", "wide_sleeves", doc="Wide flared scholar/priest sleeves: trumpet cuff at the wrist and a lobe that hangs toward the knee (sleeve_width 1.2..1.8), lined, with gold hem; sim: true uses a cloth sheet.",
       options={"sleeve": "cloth hex", "lining": "hex", "trim": "hex", "sleeve_width": "1.0..1.8", "hang": "m of hanging lobe", "sim": "bool (cloth sim sheet)", "side": "both|left|right"})
def wide_sleeves(c, o): _each(c, o, lambda s: _wide(c, s, o))


# ---------------------------------------------------------------------------------------------------------------- scale sleeve
def _scale_sleeve(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); aw = U.arm_weight_fn(c, s); uw = U.wfix(c, {"ua_" + s: 1})
    sm = U.mat(c, "arm_scales", _kind(o, ("scale",), "scale"), U.col(c, o, ("color",), None)); tm = U.mat(c, "arm_trim", "gold", U.col(c, o, ("trim",), c.palette.get("trim", "#c8923a")))
    U.limb(c, S, E_, .2, .92, .018, sm, uw, ridge=.003, trim=tm, nu=24)
    U.limb(c, E_, H, .08, .92, .018, sm, law, ridge=.003, trim=tm, nu=24)


@style("arms", "scale_sleeves", doc="Armored sleeves: scale or lamellar plates over upper arm and forearm with gold rims.", options={"color": "tint hex", "scale": "scale|dragon|plate|mail", "side": "both|left|right"})
def scale_sleeves(c, o): _each(c, o, lambda s: _scale_sleeve(c, s, o))


# ---------------------------------------------------------------------------------------------------------------- gloves / wraps / jewelry / shield
@style("arms", "gloves", doc="Leather gloves with flared cuffs (kind or hex via `gloves`); bracers can be added with `bracers`.",
       options={"gloves": "leather|hide|hex", "glove_color": "hex", "bracers": "kind word (adds vambraces)", "side": "both|left|right"})
def gloves(c, o):
    o = dict(o); o.setdefault("gloves", "leather")
    def one(s):
        if o.get("bracers") or o.get("metal"): _vambrace(c, s, o, "steel", length=.55)
    _each(c, o, one)


def _wrap(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length; hw = U.wfix(c, {"hand_" + s: 1})
    bm = U.mat(c, "arm_wrap", "cloth", U.col(c, o, ("bandage", "wrap", "color"), "#d9ccb0"), dirt=.6); n = int(o.get("turns", 9))
    r0 = limb_r(c, E_, H, .15) + .024; r1 = limb_r(c, E_, H, .96) + .02
    U.helix(c, E_ + ax * L * .12, E_ + ax * L * .97, r0, r1, n, .05, bm, law, up=f, n=n * 12)
    if o.get("stain"):
        sm = U.mat(c, "arm_stain", "cloth", U.col(c, o, ("stain",), "#6a2a1a"), dirt=.8); U.helix(c, E_ + ax * L * .5, E_ + ax * L * .7, r0 + (r1 - r0) * .5 + .002, r1 + .0, 2.2, .03, sm, law, up=f, n=26, phase=1.0)
    F2 = posed(c, B + s.upper() + " Finger2") or (H + ax * .08); hd = (F2 - H)
    U.helix(c, H, H + hd * .95, .043, .04, 2.5, .03, bm, hw, up=f, n=30)


@style("arms", "wraps", doc="Bandage / cloth wraps spiralling round the forearm and knuckles (optional stains), for rough fighters; add `bracers` for iron over them.",
       options={"bandage": "cloth hex", "stain": "hex", "turns": "count (9)", "bracers": "kind word (adds an iron vambrace over the wrap)", "side": "both|left|right"})
def wraps(c, o):
    def one(s):
        _wrap(c, s, o)
        if o.get("bracers") or o.get("iron"): _vambrace(c, s, dict(o, color=o.get("iron") if isinstance(o.get("iron"), str) else None), "iron", length=.38, t_end=.55, off=.03, ridge=.007, bands=0)
    _each(c, o, one)


@style("arms", "jewelry", doc="Bare arms with metal rings: upper-arm rings (rings), wrist bangles (bangles), finger rings, thumb ring, optional wrist guard (guard: bronze|iron|gold).",
       options={"rings": "arm rings per arm (3)", "bangles": "count", "ring_metal": "hex", "ring_metal_kind": "bronze|gold|silver|brass", "finger_ring": "middle|index|ring|pinky", "thumb_ring": "bool", "guard": "bronze|iron|gold (wrist guard)", "side": "both|left|right"})
def jewelry(c, o):
    o = dict(o); o.setdefault("rings", 3 if not (o.get("bangles") or o.get("finger_ring") or o.get("thumb_ring")) else 0)
    def one(s):
        gd = o.get("guard")
        if gd:
            k = gd.split("_")[0] if gd.split("_")[0] in U.KINDS else "bronze"; _vambrace(c, s, dict(o, metal=k, color=U.col(c, o, ("metal", "guard_color"), None)), k, length=.4, t_end=.97, off=.026, bands=2 if "banded" in gd else 0, ridge=.007)
    _each(c, o, one)


alias("arms", "rattan_rings", "jewelry")
alias("arms", "arm_rings", "jewelry")
alias("arms", "bangles", "jewelry", bangles=3, rings=0)


def _shield(c, s, o):
    S, E_, H, d, f, oo, law = _fa(c, s); ax = (H - E_).normalized(); L = (H - E_).length; g = U.sg(s); size = float(o.get("size", 1))
    pm = U.mat(c, "arm_shield", _kind(o, ("metal",), "steel"), U.col(c, o, ("color",), None)); tm = U.mat(c, "arm_trim", "gold", U.col(c, o, ("trim",), c.palette.get("trim", "#c8923a")))
    lk = U.mat(c, "arm_strap", "leather", "#4a3626")
    out = (V((g, 0, 0)) + f * .6).normalized(); cen = E_ + ax * L * .45 + out * (limb_r(c, E_, H, .45) + .03)
    U.limb(c, E_, H, .1, .85, .017, lk, law, arc=math.pi, trim=False, nu=14)
    U.disc(c, cen, out, .105 * size, .012, pm, law, 32, dome=.025, rim=.007, rim_m=tm, xd=ax)
    U.disc(c, cen + out * .03, out, .03 * size, .004, tm, law, 16, dome=.012)
    for i in range(10): a = i / 10 * 6.283; dd = ax * math.cos(a) + out.cross(ax) * math.sin(a); U.stud(c, cen + dd * .088 * size + out * .014, out, .0055, tm, law, 6)


@style("arms", "forearm_shield", doc="Small round buckler strapped to the outer forearm with a gold boss (add vambraces with `bracers`).", options={"size": "1.0", "metal": "steel|bronze|iron", "color": "hex", "trim": "hex", "side": "left (default)|right|both"})
def forearm_shield(c, o):
    o = dict(o); o.setdefault("side", "left"); _each(c, o, lambda s: _shield(c, s, o))


@style("arms", "bare_arms", doc="Nothing is built; the body slot shows skin (arms.sleeve: none/bare, per side with left/right). Add-ons (rings, gloves, finger_ring...) still apply.", options={"rings": "count", "bangles": "count", "gloves": "kind"})
def bare_arms(c, o): _each(c, o, lambda s: None)


# ---------------------------------------------------------------------------------------------------------------- per-side mix and author words
def _resolve(name):
    if name in ALIAS.get("arms", {}): a = ALIAS["arms"][name]; return a["style"], {k: v for k, v in a.items() if k != "style"}
    return name, {}


@style("arms", "mixed", doc="Different arm gear per side: `left` / `right` are dicts of options (own style or inferred from keys such as bracer/guard/rattan_rings/bare).", options={"left": "dict", "right": "dict"})
def mixed(c, o):
    common = {k: v for k, v in o.items() if k not in ("left", "right", "style")}
    for s in ("l", "r"):
        sub = o.get(U.SIDE_NAME[s])
        if not sub: continue
        if isinstance(sub, str): sub = {"style": sub}
        sub = dict(common, **sub); sub["side"] = s
        name = sub.get("style") or sub.get("type") or infer(sub); name2, dflt = _resolve(name)
        if name2 not in REG["arms"]: name2 = "vambraces"
        REG["arms"][name2][0](c, dict(dflt, **sub))


def infer(o):
    """Style from free-form author keys."""
    if o.get("left") or o.get("right"): return "mixed"
    txt = " ".join(str(o.get(k, "")) for k in ("bracers", "bracer", "vambraces", "vambrace", "guard", "forearms", "sleeve", "type")).lower()
    if o.get("rattan_rings") or o.get("arm_rings"): return "jewelry"
    if o.get("fist") or "gauntlet" in txt or "hide" in txt: return "gauntlets"
    if "chain" in txt: return "chain_bracers"
    if "ring" in txt and "rattan" not in txt: return "ringed_bracers"
    if "band" in txt or "rattan" in txt or ("leather" in txt and "iron" in txt): return "banded_bracers"
    if "wide" in txt or float(o.get("sleeve_width", 0) or 0) > 1.05 or "flare" in txt: return "wide_sleeves"
    if "lacquer" in txt: return "lacquer_vambraces"
    if "spike" in txt: return "spiked_bracers"
    if "thick" in txt or "heavy" in txt: return "heavy_vambraces"
    if "wrap" in txt or "bandage" in txt: return "wraps"
    if o.get("bare") is True and not any(o.get(k) for k in ("bracers", "bracer", "guard")): return "bare_arms"
    if "scale" in txt: return "scale_sleeves"
    if o.get("gloves") and not any(o.get(k) for k in ("bracers", "bracer", "vambraces", "metal")): return "gloves"
    return "vambraces"


INFER["arms"] = infer
for _n, _st, _kw in (("wrapped_cloth", "wraps", {}), ("chain_linked_iron", "chain_bracers", {}), ("iron_ringed", "ringed_bracers", {}), ("leather_iron_bands", "banded_bracers", {}),
                     ("thick_iron", "heavy_vambraces", {}), ("lacquer_vambraces_gold", "lacquer_vambraces", {}), ("sleeve_bracers", "wide_sleeves", dict(sleeve_width=1.9, hang=.5)),
                     ("wide_taoist", "wide_sleeves", dict(sleeve_width=1.3)), ("leather_guards", "banded_bracers", dict(bands=2, length=.7)),
                     ("armored_sleeve", "scale_sleeves", {}), ("arm_wraps", "wraps", {}), ("bandages", "wraps", {}), ("buckler", "forearm_shield", {}), ("gauntlet", "gauntlets", {}),
                     ("iron_banded_wrist", "banded_bracers", dict(length=.38, bands=2)), ("bronze_wrist", "jewelry", dict(guard="bronze", rings=0)), ("bracers_steel", "vambraces", {}), ("leather_bracers_banded", "banded_bracers", {})):
    alias("arms", _n, _st, **_kw)
