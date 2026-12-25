"""Leg styles: boots of many kinds (soft court shoes, tall official boots, riding boots, fur-cuffed felt boots, upturned/hawk-beak toes, heavy iron boots with ankle bells),
sandals (straw, leather, bare feet with wrapped ankles), leg wraps / puttees / rope wraps, knee caps (beast, round, plain), cuisses (thigh plates), wide / baggy / tucked /
rolled trousers, thigh-high stockings, bare legs (shorts / loincloth wearers), and an armored composite.  The avatar's own boots stay underneath; these cover them.

Common options: boots (kind word or dict {type, color, toe_cap, ankle_bells, height, thick, fur, sole}), greaves (metal word or hex), knee / knee_caps (beast|round|plain|false), cuisses (bool),
wraps (kind), trousers (hex colour), fit (fitted|wide|baggy|tucked|rolled), color, trim, boot (hex), side.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias, REG, ALIAS, INFER
from . import _util as U
from . import _beast
from .limbs_arms import limb_r
from ..core import hexc, IDX, BONES
from ..geo import ss

# kind -> (shaft height fraction of the shin, cuff, toe, sole, colour)
BOOT_KINDS = {
    "soft": (.16, None, "round", "plain", "#4a3a30"), "cloth_shoes": (.08, None, "round", "plain", "#1a1a20"), "platform": (.1, None, "pointed", "platform", "#8b3a52"),
    "riding": (.62, "turn", "round", "plain", "#2a1e1a"), "tall": (.97, None, "round", "plain", "#15110f"), "knee": (.88, "turn", "cap", "plain", "#2a1e1a"),
    "fur": (.52, "fur", "round", "plain", "#8a7a66"), "upturned": (.66, None, "upturned", "plain", "#15110f"), "hawk": (.46, None, "hawk", "plain", "#2f6b3a"),
    "iron": (.5, None, "cap", "thick", "#2a2420"), "rope": (.42, "rope", "round", "thick", "#3a2a22"), "steel_edged": (.5, "fur", "round", "steel", "#f5f9fc"),
}


def kind_of(word, default="soft"):
    w = str(word or "").lower()
    for key, kd in (("hawk", "hawk"), ("upturn", "upturned"), ("iron", "iron"), ("heavy", "iron"), ("rope", "rope"), ("fur", "fur"), ("felt", "fur"), ("platform", "platform"), ("court", "platform"),
                    ("steel_edged", "steel_edged"), ("tall", "tall"), ("official", "tall"), ("knee", "knee"), ("riding", "riding"), ("cloth", "cloth_shoes"), ("soft", "soft")):
        if key in w: return kd
    return default if w in ("", "none", "boot", "leather") or w.startswith("#") else default


def boot_spec(o, default_kind=None):
    b = o.get("boots", o.get("boot_style", default_kind))
    spec = {}
    if isinstance(b, dict): spec = dict(b); b = spec.get("type") or spec.get("style") or spec.get("kind") or default_kind
    elif isinstance(b, str) and b.startswith("#"): spec = {"color": b}; b = o.get("boot_style", default_kind)
    if b is None or b in (False, "none", "false"): return None
    kd = kind_of(b, default_kind or "soft")
    if "height" in spec and spec["height"] == "knee": kd = "knee" if kd == "soft" else kd
    if "thick" in spec and spec["thick"]: kd = "iron" if kd == "soft" else kd
    if isinstance(b, str) and "black" in b and "upturn" in b: spec.setdefault("color", "#15110f")
    spec["kind"] = kd; spec.setdefault("fur", o.get("fur") or o.get("fur_cuff") or o.get("cuff"))
    spec.setdefault("color", o.get("boot") if isinstance(o.get("boot"), str) and o.get("boot", "").startswith("#") else None)
    spec.setdefault("sole", o.get("sole")); spec.setdefault("toe_cap", spec.get("toe_caps") or o.get("toe_cap")); spec.setdefault("ankle_bells", o.get("ankle_bells"))
    if o.get("fit"): spec.setdefault("fit", o["fit"])
    return spec


def _hexok(v): return isinstance(v, str) and len(v) == 7 and v.startswith("#")


def boots_build(c, s, spec, o):
    kd = spec["kind"]; h, cuff, toe, sole, dcol = BOOT_KINDS[kd]
    if _hexok(spec.get("height")): pass
    if spec.get("height") == "knee": h = max(h, .88)
    if spec.get("height") == "long": h = max(h, .95)
    K = c.P["ll_" + s]; F = c.P["foot_" + s]; T = c.P["toe_" + s]; ll = (F - K); L = ll.length; ax = ll.normalized(); fd = (T - F); fh = V((fd.x, fd.y, 0)); fh = fh.normalized() if fh.length > 1e-4 else V((0, -1, 0))
    pal = c.palette; col = spec.get("color") if _hexok(spec.get("color")) else dcol
    leather = "leather_black" if kd in ("tall", "upturned", "riding", "knee") and sum(int(col[i:i + 2], 16) for i in (1, 3, 5)) < 160 else "leather_dark"
    bm = c.use("leg_boot_" + s, leather, tint=hexc(col), dirt=.5) if kd not in ("cloth_shoes", "platform", "steel_edged") else c.use("leg_boot_" + s, "satin" if kd == "platform" else "cotton_dark" if kd == "cloth_shoes" else "leather_dark", tint=hexc(col), dirt=.2)
    tc = spec.get("toe_cap"); tcm = U.mat(c, "leg_toecap", "iron" if tc is True or tc in ("iron", "steel") else "gold", None if tc in (True, "iron", "steel") else U.col(c, {"x": tc}, ("x",), pal.get("trim", "#c8923a"))) if tc else None
    llw = U.wfrom(c, s, "ll_" + s, "foot_" + s, K, ax, L * .84, L * 1.06); fax = fd.normalized(); fl = fd.length
    fw = U.wfrom(c, s, "foot_" + s, "toe_" + s, F, fax, fl * .85, fl * 1.12)
    # shaft
    t0 = max(1.0 - h, .08); off = .021 if kd != "soft" else .018
    if h > .09:
        U.limb(c, K, F, t0, 1.02, off, bm, llw, trim=False, nv=9, nu=22, ridge=.004)
    # cuff
    if cuff == "turn":
        U.limb(c, K, F, t0 - .05, t0 + .03, off + .014, c.use("leg_cuff_" + s, leather, tint=hexc(col, 1.25)), llw, trim=False, nv=2, nu=22)
    elif cuff == "fur":
        fm = U.mat(c, "leg_fur", "fur", U.col(c, {"x": spec.get("fur")}, ("x",), "#f3f6f8"))
        for dz, rr in ((0, .03), (.018, .026)): U.band(c, K + ax * L * (t0 - .02 - dz / L * 0) + V((0, 0, dz)), ax, limb_r(c, K, F, t0 + .02) + off + .012, rr, fm, llw, xd=V((0, -1, 0)), n=24, seg=8)
    elif cuff == "rope":
        rm = U.mat(c, "leg_rope", "rope", None)
        U.helix(c, K + ll * t0, K + ll * 1.0, limb_r(c, K, F, t0) + off + .004, limb_r(c, K, F, .95) + off + .004, 9, .05, rm, llw, up=V((0, -1, 0)), n=110)
    # foot shell
    U.limb(c, F, T, -.55, 1.38, .006, bm, fw, nv=8, nu=18, trim=False, ridge=.002)
    tip = T + fax * .075
    if toe == "cap" and not tcm: tcm = U.mat(c, "leg_toecap", "iron", None)
    if tcm: U.limb(c, F, T, .62, 1.5, .0105, tcm, fw, arc=2.0, nv=4, nu=16, trim=False)
    if toe in ("upturned", "hawk"):
        up = V((0, 0, 1)); kk = 1.0 if toe == "upturned" else 1.5
        c.b.tube([tip - fax * .06 + up * .012, tip + fax * .005 + up * .006, tip + fh * .045 + up * (.03 * kk), tip + fh * .062 + up * (.075 * kk)], [.034, .029, .02, .005], tcm or bm, fw, 10, flat=(.8, 1.1), up=[V((1, 0, 0))] * 4)
    if toe == "pointed":
        c.b.tube([tip - fax * .05 + V((0, 0, .008)), tip + fh * .07 + V((0, 0, .012))], [.03, .004], bm, fw, 8, flat=(.8, 1.1), up=[V((1, 0, 0))] * 2)
    # sole
    so = spec.get("sole") or sole; ctr = F + fax * fl * .5 + fh * .01
    if so in ("steel", "steel_edged"):
        sm = U.mat(c, "leg_sole", "steel", None); U.band(c, V((ctr.x, ctr.y, .014)), V((0, 0, 1)), .048, .0042, sm, fw, xd=fh, n=30, seg=5, rx=.13)
    elif so in ("platform", "thick"):
        sm = c.use("leg_sole", "leather_black", tint=hexc("#1a1410") if so == "thick" else hexc("#f5f0e8")); U.band(c, V((ctr.x, ctr.y, .02)), V((0, 0, 1)), .05, .013 if so == "platform" else .009, sm, fw, xd=fh, n=30, seg=6, rx=.135)
    # ankle bells
    if spec.get("ankle_bells"):
        bm2 = U.mat(c, "leg_bell", "bronze", None); r = limb_r(c, K, F, .96) + .03
        U.band(c, F + ax * (-.01) * 0 + V((0, 0, .04)), ax, r, .004, bm2, llw, xd=V((0, -1, 0)), n=22, seg=5)
        for q in (-1, 0, 1):
            ang = 1.57 + q * .55; p = F + V((0, 0, .04)) + V((math.cos(ang) * r * (U.sg(s) if False else 1), -math.sin(ang) * r, -.01))
            c.b.tube([p + V((0, 0, .004)), p + V((0, 0, -.015))], .0018, bm2, llw, 4)
            U.lathe_at(c, [(.001, 0), (.008, -.002), (.0115, -.01), (.012, -.016), (.009, -.02), (.001, -.0205)], p + V((0, 0, -.014)), V((0, 0, 1)), bm2, llw, 8)


def knee_build(c, s, kind, o):
    K = c.P["ll_" + s]; llw = U.wfix(c, {"ll_" + s: 1}); pal = c.palette
    pm = U.mat(c, "leg_kneecap", "steel", U.col(c, o, ("knee_color", "color"), pal.get("metal", "#c9d2de"))); tm = U.mat(c, "leg_trim", "gold", U.col(c, o, ("knee_caps", "trim"), pal.get("trim", "#c8923a")))
    kc = K + V((0, -.068, .012)); fw = V((0, -1, .12))
    if kind == "beast":
        hm = {"skin": U.mat(c, "leg_beast", "gold", None), "fang": U.mat(c, "leg_fang", "bone"), "eye": c.use("leg_eye", "trim", tint=hexc("#ffcf5a", 1.6), emission=[1, .7, .2, 2.]), "inner": c.use("leg_inner", "leather_red", tint=hexc("#5a0f0c"))}
        U.lathe_at(c, [(.058, -.012), (.056, .004), (.04, .02), (.001, .028)], kc, fw, pm, llw, 20)
        _beast.beast_head(c, kc + fw.normalized() * .014, fw, V((0, 0, 1)), .1, "tiger", hm, llw, open_jaw=.2)
    else:
        sz = .06 if kind == "round" else .052
        U.lathe_at(c, [(sz, -.012), (sz - .002, .004), (sz * .72, .02), (sz * .3, .029), (.001, .031)] if kind == "round" else [(sz, -.012), (sz - .004, .002), (sz * .6, .012), (.001, .016)], kc, fw, pm, llw, 24)
        U.lathe_at(c, [(sz + .003, -.012), (sz + .005, -.004), (sz, .004)], kc, fw, tm, llw, 24)
        if kind == "round": U.lathe_at(c, [(.016, .028), (.012, .036), (.001, .04)], kc, fw, tm, llw, 12)


def shin_build(c, s, o, kind="steel", length=(.08, .86), off=.025, ridge=.006):
    K = c.P["ll_" + s]; F = c.P["foot_" + s]; llw = U.wfix(c, {"ll_" + s: 1}); pal = c.palette
    k = o.get("greaves") if o.get("greaves") in U.KINDS else (o.get("metal") if o.get("metal") in U.KINDS else kind)
    gcol = U.col(c, o, ("greave_color", "greaves", "shin_plates", "color", "plate"), pal.get("metal", "#c9d2de") if k in ("steel", "iron") else None)
    pm = U.mat(c, "leg_plate", k, gcol); tm = U.mat(c, "leg_trim", "gold", U.col(c, o, ("trim",), pal.get("trim", "#c8923a")))
    U.limb(c, K, F, length[0], length[1], off, pm, llw, arc=1.45, ridge=ridge, nu=18, trim=tm)


def cuisse_build(c, s, o):
    UL = c.P["ul_" + s]; K = c.P["ll_" + s]; ulw = U.wfix(c, {"ul_" + s: 1}); pal = c.palette
    pm = U.mat(c, "leg_cuisse", "plate", U.col(c, o, ("cuisse_color", "color"), pal.get("metal", "#c9d2de"))); tm = U.mat(c, "leg_trim", "gold", U.col(c, o, ("trim",), pal.get("trim", "#c8923a")))
    U.limb(c, UL, K, .1, .88, .028, pm, ulw, arc=1.5, ridge=.006, nu=18, trim=tm)
    for t in (.3, .55, .8): U.limb(c, UL, K, t - .018, t + .018, .034, tm, ulw, arc=1.5, trim=False, nv=1, nu=14)


def wrap_build(c, s, kind, o):
    K = c.P["ll_" + s]; F = c.P["foot_" + s]; llw = U.wfix(c, {"ll_" + s: 1}); ll = F - K
    cols = {"rope": "#b59a68", "puttee": "#d9ccb0", "leather": "#5a3a22", "cloth": "#d9ccb0", "white": "#ece7d8"}
    wcol = U.col(c, o, ("wrap_color", "wraps_color", "wrap", "color"), cols.get(kind, "#d9ccb0"))
    wm = U.mat(c, "leg_wrap", "rope" if kind == "rope" else "leather" if kind in ("leather", "leather_calf") else "cloth", wcol, dirt=.5)
    n = int(o.get("turns", 12)); t0, t1 = float(o.get("wrap_from", .12)), float(o.get("wrap_to", .98))
    U.helix(c, K + ll * t0, K + ll * t1, limb_r(c, K, F, t0 + .05) + .02, limb_r(c, K, F, t1 - .05) + .02, n, .055 if kind != "rope" else .04, wm, llw, up=V((0, -1, 0)), n=n * 12)
    U.band(c, K + ll * t0, ll, limb_r(c, K, F, t0 + .05) + .022, .006, wm, llw, xd=V((0, -1, 0)), n=24)


def trousers_build(c, s, fit, o):
    UL = c.P["ul_" + s]; K = c.P["ll_" + s]; F = c.P["foot_" + s]; pal = c.palette
    tcol = U.col(c, o, ("trousers", "trousers_color", "pants"), pal.get("main", "#e8e8e4")); tm = c.use("leg_trousers", "linen", tint=hexc(tcol, .9), dirt=.35, sway=.3, gray=1.0, cloth=1.0, metal_mul=0.0)
    ul_len = (K - UL).length; ax1 = (K - UL).normalized(); ax2 = (F - K).normalized()
    rk = limb_r(c, UL, K, .5); rc = limb_r(c, K, F, .4)
    if fit == "rolled": z_end = K.z + .03
    else: z_end = F.z + .07
    pts = [UL + ax1 * ul_len * .12, UL + ax1 * ul_len * .5, K + ax1 * -.0, K + (F - K) * .35, K + (F - K) * .72]
    wide = {"baggy": 1.7, "wide": 2.0, "tucked": 1.5, "rolled": 1.6, "fitted": 1.0}.get(fit, 1.6)
    rad = [rk * .98 + .026 * wide, rk * 1.0 + .036 * wide, rk * .98 + .04 * wide, rc + .034 * wide, rc + (.05 if fit in ("wide",) else .026) * wide]
    if fit == "tucked": rad[-1] = rc + .016
    if fit == "rolled":
        pts = pts[:3]; rad = rad[:3]
    llw1 = lambda p, *_: U.wfix(c, {"ul_" + s: 1})() if False else None
    def w(p, *_):
        z = V(p).z; k = ss(K.z + .06, K.z - .06, z); r = np.zeros(len(BONES)); r[IDX["ul_" + s]] = 1 - k; r[IDX["ll_" + s]] = k; return r
    c.b.tube(pts, rad, tm, w, 18, up=[V((0, -1, 0))] * len(pts))
    if fit == "rolled":
        cm = c.use("leg_trousers_roll", "linen", tint=hexc(tcol, 1.05), dirt=.35, gray=1.0, cloth=1.0, metal_mul=0.0)
        U.band(c, pts[-1] + V((0, 0, -.015)), ax1, rad[-1] * 1.0, .02, cm, w, xd=V((0, -1, 0)), n=24, seg=8)
    elif fit == "tucked":
        U.band(c, pts[-1], ax2, rad[-1] + .004, .009, U.mat(c, "leg_garter", "leather", "#3a2c22"), w, xd=V((0, -1, 0)), n=22)


def _each(c, o, fn):
    for s in U.sides(o): fn(s)


def _knee_kind(o):
    v = o.get("knee", o.get("knee_caps", o.get("knee_guards", None)))
    if v in (None, False, "false", "none"): return None
    if v is True or (isinstance(v, str) and v.startswith("#")): return "round"
    return str(v) if str(v) in ("beast", "round", "plain") else "round"


def compose(c, o, boots_default=None, greaves=False, knee=None, cuisses=False, wraps=None, trousers=None):
    spec = boot_spec(o, boots_default)
    fit = trousers or (str(o.get("fit")) if o.get("fit") else None)
    if o.get("baggy") or o.get("rolled_at_knee"): fit = "rolled" if o.get("rolled_at_knee") else "baggy"
    kk = _knee_kind(o) or knee
    wk = o.get("wraps") if isinstance(o.get("wraps"), str) else wraps
    for s in U.sides(o):
        if fit and fit != "fitted": trousers_build(c, s, fit, o)
        if o.get("stockings"): pass
        if wk: wrap_build(c, s, str(wk).replace("leather_calf", "leather"), o)
        if greaves or o.get("greaves") or o.get("shin_plates"): shin_build(c, s, o)
        if cuisses or o.get("cuisses"): cuisse_build(c, s, o)
        if spec: boots_build(c, s, spec, o)
        if kk: knee_build(c, s, kk, o)


# ------------------------------------------------------------------------------------------------------------------ styles
@style("legs", "boots", doc="Boots only (the avatar's trousers stay): kind soft|riding|tall|knee|fur|upturned|hawk|iron|rope|platform|steel_edged, optional toe cap, ankle bells, fur cuff, sole.",
       options={"boots": "kind word or dict {type,color,toe_cap,ankle_bells,fur,height,thick,sole}", "boot": "colour hex", "toe_cap": "hex or iron", "ankle_bells": "bool", "fur": "hex cuff", "sole": "plain|steel|platform|thick", "side": "both|left|right"})
def boots(c, o): compose(c, o, boots_default=o.get("kind", "soft"))


def _bootstyle(name, kind, doc, **extra):
    @style("legs", name, doc=doc, options={"color/boot": "hex", "toe_cap": "hex or iron", "greaves": "metal word or hex (adds shin plates)", "knee": "beast|round|plain", "side": "both|left|right"})
    def fn(c, o, kind=kind): compose(c, dict(extra, **o), boots_default=o.get("boots") if isinstance(o.get("boots"), (str, dict)) and False else kind, greaves=bool(o.get("greaves")))
    return fn


_bootstyle("boots_tall", "tall", "Tall black official boots to the knee (add greaves or knee caps by option).")
_bootstyle("boots_riding", "riding", "Riding boots with a turned leather top.")
_bootstyle("boots_soft", "soft", "Soft shoes: cloth or leather, embroidered toe cap; kind platform = court shoes with a thick sole, cloth_shoes = flat cloth shoes.")
_bootstyle("boots_fur", "fur", "Felt boots with a thick fur cuff (and optional steel-edged sole: sole: steel).")
_bootstyle("boots_upturned", "upturned", "Boots with an upturned toe (black official) or hawk-beak toe (boots: hawk).")
_bootstyle("boots_heavy", "iron", "Heavy iron-toed boots with a thick sole and optional bronze ankle bells (ankle_bells: true).")


@style("legs", "armored_legs", doc="Armored legs: shin greaves, optional knee caps (beast|round|plain), cuisses (thigh plates), boots and trousers fit in one block.",
       options={"greaves": "metal word or hex", "knee": "beast|round|plain", "cuisses": "bool", "boots": "kind word or dict", "fit": "fitted|baggy|wide|tucked|rolled", "color": "plate hex", "trim": "hex", "side": "both|left|right"})
def armored_legs(c, o): compose(c, o, boots_default="riding" if not o.get("boots") else None, greaves=True, knee=None)


@style("legs", "wraps", doc="Leg wraps: puttees (cloth), rope, leather calf wraps spiralling from knee to ankle over any boots; optional shin plates.",
       options={"wraps": "puttee|rope|leather|white", "wrap_color": "hex", "turns": "count (12)", "boots": "kind word", "shin_plates": "hex or metal", "side": "both|left|right"})
def wraps(c, o): compose(c, o, boots_default=o.get("boots") and None, wraps=o.get("wraps") if isinstance(o.get("wraps"), str) else "puttee")


@style("legs", "wide_trousers", doc="Trouser shapes over the avatar's legs: baggy, wide (bell), tucked into boots (blousing) or rolled at the knee, with boots.",
       options={"fit": "baggy|wide|tucked|rolled", "trousers": "colour hex", "boots": "kind word or dict", "side": "both|left|right"})
def wide_trousers(c, o): compose(c, dict(o, fit=o.get("fit", "baggy")), boots_default="soft")


@style("legs", "sandals", doc="Sandals: straw or leather soles with cross straps over bare feet, optional wrapped ankles (wrapped: true).", options={"material": "straw|leather", "color": "hex", "wrapped": "bool", "side": "both|left|right"})
def sandals(c, o):
    pal = c.palette
    for s in U.sides(o):
        K = c.P["ll_" + s]; F = c.P["foot_" + s]; T = c.P["toe_" + s]; fd = T - F; fl = fd.length; fax = fd.normalized(); fh = V((fd.x, fd.y, 0)).normalized(); fw = U.wfrom(c, s, "foot_" + s, "toe_" + s, F, fax, fl * .85, fl * 1.12)
        straw = str(o.get("material", "straw")) == "straw"; sm = U.mat(c, "leg_sole", "straw" if straw else "leather", None if straw else U.col(c, o, ("color",), "#5a3a22")); cm = U.mat(c, "leg_strap", "rope" if straw else "leather", None if straw else U.col(c, o, ("color",), "#4a2e1c"))
        ctr = F + fax * fl * .55
        U.lathe_at(c, [(.05, 0), (.05, .014), (.001, .014)], V((ctr.x, ctr.y, .0)), V((0, 0, 1)), sm, fw, 28, xd=fh, sx=2.9)
        U.lathe_at(c, [(.05, .0), (.05, .001), (.001, .001)], V((ctr.x, ctr.y, .0)), V((0, 0, -1)), sm, fw, 28, xd=fh, sx=2.9)
        side = fh.cross(V((0, 0, 1)))
        for q in (.35, .65):
            a = F + fax * fl * q; z = a.z
            c.b.tube([V((a.x, a.y, .012)) + side * .042, V((a.x, a.y, z + .03)) + side * .02, V((a.x, a.y, z + .035)) - side * .02, V((a.x, a.y, .012)) - side * .042], .0045, cm, fw, 5)
        c.b.tube([V((F.x, F.y, .012)) + side * .04 + fh * .03, V((F.x, F.y, F.z + .035)) + fh * .02, V((F.x, F.y, .012)) - side * .04 + fh * .03], .0045, cm, fw, 5)
        if o.get("wrapped", True):
            wrap_build(c, s, "rope" if straw else "leather", dict(o, wrap_from=.82, wrap_to=1.0, turns=5))
        if o.get("greaves"): shin_build(c, s, o)


@style("legs", "thigh_high", doc="Thigh-high stockings (fitted silk/cotton tubes over thigh and shin) with a lace/band top and optional boots or shoes.",
       options={"color": "stocking hex", "band": "top band hex", "boots": "kind word or dict", "side": "both|left|right"})
def thigh_high(c, o):
    for s in U.sides(o):
        UL = c.P["ul_" + s]; K = c.P["ll_" + s]; F = c.P["foot_" + s]; ulw = U.wfix(c, {"ul_" + s: 1}); llw = U.wfix(c, {"ll_" + s: 1})
        sm = U.mat(c, "leg_stocking", "silk", U.col(c, o, ("color", "stockings"), "#e9d3d8"), dirt=.1); bm = U.mat(c, "leg_stocking_band", "silk", U.col(c, o, ("band", "trim"), "#8b3a52"))
        U.limb(c, UL, K, .12, 1.0, .0075, sm, ulw, nu=18, trim=bm, nv=8); U.limb(c, K, F, .0, .98, .0075, sm, llw, nu=18, trim=False, nv=8)
    compose(c, o, boots_default=o.get("boots") if o.get("boots") else "soft")


@style("legs", "bare_legs", doc="Bare legs (the body slot drops the trousers): for barbarians with loincloths or shorts; add wraps, greaves, knee caps or boots by option.",
       options={"boots": "kind word or dict (default: bare feet)", "wraps": "kind", "greaves": "hex or metal", "knee": "beast|round|plain", "side": "both|left|right"})
def bare_legs(c, o): compose(c, o, boots_default=None, wraps=None)


@style("legs", "cuisses", doc="Thigh armor: cuisse plates over the thigh with gold bands, shin greaves and boots.", options={"color": "plate hex", "trim": "hex", "greaves": "metal", "boots": "kind", "knee": "beast|round|plain", "side": "both|left|right"})
def cuisses(c, o): compose(c, dict(o, cuisses=True), boots_default="riding", greaves=True)


@style("legs", "knee_guards", doc="Knee caps only: beast head (tiger), round dome or plain cap over the avatar's legs and boots.", options={"knee": "beast|round|plain (round)", "knee_color": "hex", "trim": "hex", "side": "both|left|right"})
def knee_guards(c, o):
    kk = _knee_kind(o) or "round"
    for s in U.sides(o): knee_build(c, s, kk, o)


# ------------------------------------------------------------------------------------------------------------------ author words
def infer(o):
    txt = " ".join(str(o.get(k, "")) for k in ("boots", "boot_style", "wraps", "type", "greaves")).lower()
    if o.get("fit") or o.get("baggy") or o.get("rolled_at_knee"): return "wide_trousers"
    if o.get("greaves") or o.get("shin_plates") or "greave" in txt: return "armored_legs"
    if o.get("wraps") or "wrap" in txt: return "wraps"
    if "sandal" in txt: return "sandals"
    if "fur" in txt or "felt" in txt: return "boots_fur"
    if "upturn" in txt or "hawk" in txt: return "boots_upturned"
    if "iron" in txt or "heavy" in txt: return "boots_heavy"
    if "tall" in txt or "knee" in txt: return "boots_tall"
    if "riding" in txt: return "boots_riding"
    return "boots"


INFER["legs"] = infer
for _n, _st, _kw in (("felt_boots", "boots_fur", {}), ("fur_cuffed", "boots_fur", {}), ("soft_shoes", "boots_soft", {}), ("soft_boots", "boots_soft", dict(boots="soft")), ("cloth_shoes", "boots_soft", dict(boots="cloth_shoes")),
                     ("court_shoes", "boots_soft", dict(boots="platform")), ("platform_shoes", "boots_soft", dict(boots="platform")), ("official_boots", "boots_tall", {}), ("tall_boots", "boots_tall", {}),
                     ("riding_boots", "boots_riding", {}), ("riding_trousers", "boots_tall", {}), ("hawk_beak", "boots_upturned", dict(boots="hawk")), ("upturned_toes", "boots_upturned", {}), ("iron_boots", "boots_heavy", {}),
                     ("straw_sandals", "sandals", {}), ("leather_sandals", "sandals", dict(material="leather")), ("barefoot", "bare_legs", {}), ("puttees", "wraps", {}), ("leg_wraps", "wraps", {}),
                     ("rope_wrapped", "wraps", dict(wraps="rope")), ("baggy", "wide_trousers", {}), ("stockings", "thigh_high", {}), ("thigh_armor", "cuisses", {}), ("knee_caps", "knee_guards", {}),
                     ("beast_knees", "knee_guards", dict(knee="beast"))):
    alias("legs", _n, _st, **_kw)
