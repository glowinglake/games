"""Torso armor styles (owner: torso).  All fitted to the body by ray casts (c.torso_point), so male, female, bulky and stocky bodies work.

Common options of every style here:
  color, trim, cord, belt (sash colour), under (under-robe colour), collar (neck cloth colour), strap (leather colour), tex (texture set override)
  belt_type  sash | leather | jade | rope | plate | none      buckle  round | plain | beast | tiger | lion | dragon | ox | none
  hang       list of  pouch gourd jade tassel bell            neck_cloth  bool      cross  left | right (which collar panel lies on top)
  robe_tex   preset name for the under-robe cloth (e.g. brocade_dragon) with colour `under`
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias
from .. import core
from ..core import hexc
from ..geo import ss
from . import torso_kit as K
from .torso_kit import tstyle, norm, PI, gs, zr, wfn, mats, shell, edge, band, curve, boss, round_mirror, belt, hang, under_robe, neck_cloth, top_armhole, flat, dome, frame

BASE = {"color": "plate hex", "trim": "edge hex", "cord": "lacing / accent hex", "belt": "sash hex", "under": "under-robe hex", "collar": "neck cloth hex",
        "belt_type": "sash|leather|jade|rope|plate|none", "buckle": "round|plain|beast|tiger|lion|dragon|ox|none", "hang": "list: pouch gourd jade tassel bell",
        "robe_tex": "preset for the under robe", "cross": "left|right", "neck_cloth": "bool"}


def opts(**kw):
    return dict(BASE, **kw)


def steps(c, pitch, amp, z0=1.0):
    """Sawtooth offset: stacked plates whose lower edge stands proud (visible in the silhouette)."""
    Z = c.Z
    return lambda z, t: amp * (((z - Z(z0)) / pitch) % 1.0) ** 1.5


def straps_over_shoulder(c, M, ztop, off, wd=.032):
    b = c.b; Z = c.Z; sw = wfn(c, "chest", "clav_l", "clav_r"); on = lambda z, t, o: c.torso_point(z, t, o)
    for s in (1, -1):
        path = []
        for k in np.linspace(0, 1, 15):
            x = s * (.118 + .012 * math.sin(k * PI)); y = c.cy(Z(1.4)) - .14 + .27 * k
            h = c.T_all.ray_cast(V((x, y, Z(1.75))), V((0, 0, -1)), .6); z = h[0].z if h[0] else Z(1.42); path.append(V((x, y, max(z, Z(1.36)) + .022)))
        path[0] = on(ztop(s * .72) - .02, s * .72, off + .012); path[-1] = on(ztop(s * 2.42) - .02, s * 2.42, off + .012)
        q = np.array(path)
        for _ in range(3): q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        rr = [[V(p) + V((d, 0, 0)) + V((0, 0, -abs(d) * .12)) for d in np.linspace(-wd, wd, 5)] for p in q]
        b.grid(rr, b.metric(rr), sw, M["strap"], ref=(0, c.cy(Z(1.25)), Z(1.25)))
        for d in (-wd, wd): b.tube([V(p) + V((d, 0, .001)) for p in q], .0045, M["trim"], sw, 6)


def robe_cloth(c, o, M):
    """Robe colour or brocade under the armor."""
    rt = o.get("robe_tex")
    if rt: M["robe"] = c.use("torso_robe_b", rt, tint=hexc(c.color(o.get("under"), "#ffffff"), 1.0) if o.get("under") else None, sway=0.0)


def finish(c, o, M, on_up, belt_def="leather", buckle_def="round", hang_def=None, z=1.0, off=.030, neck=True):
    belt(c, o, M, o.get("belt_type", belt_def), z, buckle=o.get("buckle", buckle_def), off=off)
    hang(c, o, M, o.get("hang", hang_def), z, off + .01)
    if neck and o.get("neck_cloth", True) and on_up: neck_cloth(c, M, on_up)


def armor(c, o, plate, *, k=1.4, off0=.020, bump=None, top=None, bot=None, seg=60, nv=20, t0=-PI, t1=PI, edge_r=.0085, under=True, straps=True, pk=None,
          belt_def="leather", buckle_def="round", hang_def=None, ridge=None, under_z=1.24, cross=None, trim_top=True, trim_bot=True, uv_scale=1.0, neck=True, skin=False):
    pk = pk or {}
    M = mats(c, o, plate, k=k, **pk); robe_cloth(c, o, M); Z = c.Z
    on_up = under_robe(c, M, o, under_z, cross=o.get("cross", cross or "left")) if under else None
    if skin and not on_up: K.skin_torso(c)
    top = top or top_armhole(c); bot = bot or flat(Z(.985))
    off = lambda z, t: off0 + (bump(z, t) if bump else 0)
    rows = shell(c, M["plate"], top, bot, off, t0, t1, seg, nv, uv_scale=uv_scale)
    if trim_top: edge(c, [p + (p - V((0, c.cy(p.z), p.z))).normalized() * .002 for p in (rows[-1][:-1] if t1 - t0 > 6.2 else rows[-1])], edge_r, M["trim"], closed=t1 - t0 > 6.2)
    if trim_bot: edge(c, [p for p in (rows[0][:-1] if t1 - t0 > 6.2 else rows[0])], edge_r * .8, M["trim"], closed=t1 - t0 > 6.2)
    if straps: straps_over_shoulder(c, M, top, off0)
    finish(c, o, M, on_up, belt_def, buckle_def, hang_def, off=off0 + .012, neck=neck)
    if o.get("mantle"): mantle(c, o, M, o["mantle"], o.get("mantle_side", "left"), o.get("mantle_head", True), extra_off=off0 * .9)
    return M, on_up, rows


# ----------------------------------------------------------------------------------------------------------------------------------- lamellar heavy
@tstyle("lamellar_heavy", doc="Heavy lamellar cuirass of large laced plates in stepped rows, shoulder straps, belt (officers).", options=opts())
def lamellar_heavy(c, o):
    M, on_up, _ = armor(c, o, "lamellar_large", k=1.4, off0=.022, bump=steps(c, .052, .010), pk={"gray": .85})
    cord = M["cord"]
    st = o.get("studs")
    if st:                                                      # seven gold studs in the shape of the Big Dipper on the chest
        Z = c.Z; pts = []; nrm = []
        for dx, dz in ((-.50, .06), (-.30, .075), (-.10, .045), (.08, .02), (.17, -.04), (.30, -.06), (.44, -.02)):
            p = c.torso_point(Z(1.28 + dz), dx, .030); pts.append(p); nrm.append(p - V((0, c.cy(p.z), p.z)))
        K.studs(c, pts, nrm, .011, M, wfn(c))
    for t in (-.9, -.45, 0, .45, .9):
        edge(c, [c.torso_point(z, t, .028) for z in np.linspace(c.Z(1.38), c.Z(1.04), 16)], .0035, cord, closed=False)


@tstyle("mirror_plate", doc="Mirror armor (hujing jia): polished round or square plates laced with straps over breast and belly.", options=opts(shape="round|square"))
def mirror_plate(c, o):
    sq = o.get("shape", "round") == "square"
    M, on_up, _ = armor(c, o, "mirror_square" if sq else "mirror_round", k=1.3, off0=.022, bump=steps(c, .06, .004), pk={"gray": .95}, belt_def="leather")
    for s in (1, -1):
        band(c, curve(s * .78, c.Z(1.40), s * .2, c.Z(1.14), 14, bow=s * .05), .028, .034, M["strap"], trim=M["trim"], trim_rad=.0035)


@tstyle("brigandine", doc="Brigandine: cloth-covered riveted plate panels with seams, stud rows and a flared peplum.", options=opts(peplum="bool"))
def brigandine(c, o):
    Z = c.Z
    pep = o.get("peplum", True)
    bump = lambda z, t: .026 * ss(Z(1.0), Z(.90), z) if pep else 0.0
    M, on_up, _ = armor(c, o, "brigandine_blue", k=1.0, off0=.022, bump=bump, bot=flat(Z(.915) if pep else Z(.985)), pk={"tint": hexc(c.color(o.get("color"), "#6f1d1b"), 1.0), "cord_tint": hexc(c.color(o.get("studs"), "#c9a24a"))},
                        trim_bot=True, belt_def="leather", under_z=1.24)
    for t in np.linspace(-2.6, 2.6, 8):
        if abs(t) < .15: continue
        edge(c, [c.torso_point(z, t, .027 + (bump(z, t))) for z in np.linspace(Z(1.36 if abs(t) < 1.2 else 1.3), Z(.92 if pep else .99), 14)], .0032, M["trim"])
    for z in (1.34, 1.2, 1.08, 1.03):
        pts = []; nrm = []
        for t in np.linspace(-1.2, 1.2, 14):
            p = c.torso_point(Z(z), t, .024 + bump(Z(z), t)); pts.append(p); nrm.append(p - V((0, c.cy(p.z), p.z)))
        K.studs(c, pts, nrm, .0065, M, wfn(c))


# ----------------------------------------------------------------------------------------------------------------------------------- beast belly plate
def belly_plate(c, M, kind, R, zc, relief=False, plate_off=.032):
    Z = c.Z; w = wfn(c); tw = .72; hh = Z(zc + .14) - Z(zc); zc_ = Z(zc)
    top = lambda t: zc_ + hh * math.sqrt(max(1 - (t / tw) ** 2, 0)) * 1.0
    bot = lambda t: zc_ - hh * math.sqrt(max(1 - (t / tw) ** 2, 0)) * 1.0
    pm = c.use("torso_belly", "bronze_hammered", tint=hexc(c.color(None, "#c8923a")), rough_mul=.7)
    rows = shell(c, pm, top, bot, lambda z, t: plate_off + .008 * math.cos(t / tw * PI / 2), -tw, tw, 26, 12, w)
    edge(c, [rows[-1][i] for i in range(len(rows[-1]))] + [rows[0][i] for i in range(len(rows[0]) - 1, -1, -1)], .0075, M["trim"], w, True)
    C = c.torso_point(zc_, 0, plate_off + .02); N = V((0, -1, .05))
    boss(c, C, N, kind, R, M, w, relief=relief)


@tstyle("beast_belly", doc="Lacquer cuirass with a gilt belly plate carrying a real beast-head boss (tiger, lion, dragon or ox) and optional chest heads.",
       options=opts(beast="tiger|lion|dragon|ox", chest_beast="bool", relief="bool: flat relief atlas under the boss", finish="preset"))
def beast_belly(c, o):
    Z = c.Z; kind = o.get("beast", "tiger")
    pre = o.get("finish", "lacquer_lines")
    M, on_up, _ = armor(c, o, pre, k=1.0, off0=.022, bump=steps(c, .06, .005), pk={"tint": hexc(c.color(o.get("color"), "#1b1722"), 1.0)}, belt_def="leather", buckle_def="none", neck=True)
    belly_plate(c, M, kind, .088, 1.08, bool(o.get("relief", False)))
    if o.get("chest_beast", True):
        for s in (1, -1):
            p, n = K.surf_normal(c, s * .56, Z(1.30)); boss(c, p + n * .038, n, kind, .052, M, wfn(c))


@tstyle("mirror_chest", doc="Cuirass with one big polished mirror on the chest, cross harness straps and a short belt (huxinjing).", options=opts(size="mirror radius m"))
def mirror_chest(c, o):
    Z = c.Z; R = float(o.get("size", .088)); pre = o.get("finish", "lamellar_small")
    M, on_up, _ = armor(c, o, pre, k=1.3, off0=.020, bump=steps(c, .05, .004), pk={"gray": .85}, belt_def="leather")
    cz = Z(1.30); p, n = K.surf_normal(c, 0, cz)
    for s in (1, -1):
        band(c, curve(s * .85, Z(1.40), 0.0, Z(1.30), 12, bow=s * .0), .03, .036, M["strap"], trim=M["trim"], trim_rad=.0035)
        band(c, curve(s * .1, Z(1.30), s * 1.35, Z(1.07), 12), .03, .036, M["strap"], trim=M["trim"], trim_rad=.0035)
    round_mirror(c, p + n * .034, n, R, M, wfn(c))


# ----------------------------------------------------------------------------------------------------------------------------------- muscle cuirass
def muscle_bump(c, pec=.034, abs_=.014):
    def f(z, t):
        h = zr(c, z); a = abs(t); r = 0.0
        r += pec * math.exp(-(((h - 1.335) / .06) ** 2 + ((a - .50) / .30) ** 2))
        r += -.010 * gs(t, .07) * ss(1.17, 1.28, h) * (1 - ss(1.40, 1.45, h))
        r += .012 * gs(h - 1.268, .012) * ss(1.1, .8, a) if a < 1.2 else 0
        for row, hh in enumerate((1.20, 1.115, 1.045)):
            for col in (-1, 1):
                r += abs_ * math.exp(-(((h - hh) / .026) ** 2 + ((t - col * .16) / .13) ** 2))
        r += .006 * (ss(1.0, 1.1, h) * 0) + .012 * ss(.995, 1.03, h) * ss(1.06, 1.03, h)
        return r
    return f


@tstyle("muscle_cuirass", doc="Sculpted muscle cuirass: pectoral plates, sternum groove, six abdominal plates, wide armholes, bare shoulders (Lu Bu).",
       options=opts(finish="bronze_hammered|steel_cloud|lacquer_plain|lacquer_lines"))
def muscle_cuirass(c, o):
    Z = c.Z; pre = o.get("finish", "lacquer_lines"); tint = hexc(c.color(o.get("color"), "#a8101c"), 1.0) if pre.startswith("lacquer") else hexc(c.color(o.get("color"), "#e0b050"), 1.2)
    M, on_up, rows = armor(c, o, pre, k=1.0, off0=.022, bump=muscle_bump(c), top=top_armhole(c, 1.43, .13, v=.03, vw=.55), nv=40, seg=96, pk={"tint": tint},
                           straps=False, belt_def="leather", buckle_def="beast", under=False, skin=True, neck=False, edge_r=.0075)
    for s in (1, -1):
        band(c, curve(s * 1.05, Z(1.36), s * .78, Z(1.46), 8), .028, .03, M["strap"], trim=M["trim"], trim_rad=.003)


# ----------------------------------------------------------------------------------------------------------------------------------- chainmail, banded ribs
@tstyle("chainmail", doc="Knee-high-hip chainmail shirt with short mail sleeves, leather belt (mail hauberk).", options=opts(sleeves="short|none"))
def chainmail(c, o):
    Z = c.Z
    bump = lambda z, t: .018 * ss(Z(1.04), Z(.90), z) + .004 * math.sin(11 * t + z * 40)
    M, on_up, rows = armor(c, o, "chainmail", k=1.3, off0=.020, bump=bump, bot=lambda t: Z(.905) - .018 * math.sin(t * 14) ** 2, top=top_armhole(c, 1.43, .02, v=.02), pk={"gray": .85},
                           straps=False, belt_def="leather", under_z=1.3, trim_bot=False)
    if o.get("sleeves", "short") == "short":
        from . import _util as U
        for s in ("l", "r"):
            S_, E_, H_, d, f, oo = U.arm_frame(c, s)
            U.limb(c, S_, E_, -.06, .36, .022, M["plate"], U.arm_weight_fn(c, s), arc=PI, nv=9, nu=22, trim=M["trim"])


@tstyle("banded_ribs", doc="Laminar rib armor: overlapping curved steel bands joined by two leather straps, rivet rows, steel collar.", options=opts())
def banded_ribs(c, o):
    Z = c.Z
    M, on_up, _ = armor(c, o, "banded_ribs", k=1.5, off0=.020, bump=steps(c, .042, .012, 1.0), nv=26, pk={"gray": .85}, belt_def="leather", edge_r=.009)
    for t in (-.28, .28, -2.9, 2.9):
        band(c, curve(t, Z(1.40), t, Z(1.0), 12), .03, .038, M["strap"], trim=M["trim"], trim_rad=.003)


# ----------------------------------------------------------------------------------------------------------------------------------- leather
@tstyle("leather_jerkin", doc="Studded leather jerkin, laced at the front; `open` = half width (rad) of the open chest (bare-chest vest).", options=opts(open="half gap angle rad (0.2 laced, 0.7 bare chest)", studs="stud colour"))
def leather_jerkin(c, o):
    Z = c.Z; gap = float(o.get("open", .22)); black = o.get("black", False)
    pre = "studded_leather_black" if black else "studded_leather"
    bump = lambda z, t: .014 * ss(Z(1.04), Z(.93), z)
    M = mats(c, o, pre, k=1.0, tint=hexc(c.color(o.get("color"), "#4a3426" if not black else "#262220"), 1.4), gray=.9); robe_cloth(c, o, M)
    on_up = under_robe(c, M, o, 1.24, cross=o.get("cross", "left")) if gap < .5 else None
    if gap >= .5: K.skin_torso(c)
    top = top_armhole(c, 1.41, .1, v=.04 if gap < .5 else .06 + 0 * gap, vw=.6); bot = flat(Z(.94))
    off = lambda z, t: .022 + bump(z, t)
    for (a0, a1) in ((gap, PI), (-PI, -gap)):
        rows = shell(c, M["plate"], top, bot, off, a0, a1, 40, 18)
        edge(c, rows[-1], .007, M["trim"]); edge(c, rows[0], .006, M["trim"]); edge(c, [r[0 if a0 == gap else -1] for r in rows], .006, M["trim"])
    if gap < .5:
        for i in range(7):                                   # cross lacing
            z0 = Z(1.37) - i * (Z(1.37) - Z(1.02)) / 7; z1 = z0 - (Z(1.37) - Z(1.02)) / 7
            edge(c, [c.torso_point(z0, -gap * .9, .03), c.torso_point((z0 + z1) / 2 + .012, 0, .03), c.torso_point(z1, gap * .9, .03)], .0032, M["cord"])
            edge(c, [c.torso_point(z0, gap * .9, .03), c.torso_point((z0 + z1) / 2 + .012, 0, .03), c.torso_point(z1, -gap * .9, .03)], .0032, M["cord"])
    straps_over_shoulder(c, M, top, .022, .028)
    finish(c, o, M, on_up, "leather", "plain", off=.034, neck=gap < .5)


# ----------------------------------------------------------------------------------------------------------------------------------- fur
def mantle(c, o, M, fur, side, head, length=.26, extra_off=0.0):
    """Fur mantle over the shoulders (both) or over one shoulder with the animal head on the chest."""
    Z = c.Z; preset = {"bear": "fur_bear", "tiger": "fur_tiger", "wolf": "fur_wolf", "leopard": "fur_leopard", "white": "fur_white", "grey": "fur_grey"}.get(fur, "fur_bear")
    fm = c.use("torso_fur", preset); L = length; w = wfn(c, *K.WS); rs = K.rs_fn(c)
    if side == "both": t0, t1 = -PI, PI
    elif side == "left": t0, t1 = -.9, PI * .95 + .2
    else: t0, t1 = -PI * .95 - .2, .9
    ragged = lambda t: .03 * math.sin(t * 9) + .018 * math.sin(t * 17 + 1) + .02 * math.sin(t * 5)
    if side == "both": bot = lambda t: Z(1.36) - L * (.35 + .65 * gs(t, .8)) + ragged(t) - .06 * gs(abs(t) - PI, .5)
    else: bot = lambda t: Z(1.40) - L * (.5 + .5 * gs(t - (-.2 if side == "left" else .2), .9)) + ragged(t)
    top = lambda t: Z(1.50) + .012 * math.sin(t * 7)
    clump = lambda z, t: .030 + extra_off + .012 * math.sin(t * 13 + z * 60) + .008 * math.sin(t * 7 - z * 40) + .02 * ss(Z(1.40), Z(1.52), z)
    shell(c, fm, top, bot, clump, t0, t1, 96, 18, w, uv_scale=1.4, rad=rs)
    if head:
        tc = .15 if side == "left" else (-.15 if side == "right" else 0); zc = Z(1.30)
        p = V((math.sin(tc) * (rs(zc, tc) + .07), c.cy(zc) - math.cos(tc) * (rs(zc, tc) + .07), zc)); n = (p - V((0, c.cy(zc), zc))).normalized()
        boss(c, p, n, "tiger" if fur != "bear" else "lion", .07, dict(M, trim=fm), w)


@tstyle("fur_pelt", doc="Fur pelt over the shoulders and chest (bear, tiger, wolf, leopard); side=left puts it on one shoulder with the head on the chest.",
        options=opts(fur="bear|tiger|wolf|leopard|white", side="both|left|right", head="bool: animal head on the chest", length="m the pelt hangs below the neck (0.26)"))
def fur_pelt(c, o):
    fur = o.get("fur", "bear"); side = o.get("side", "both")
    M = mats(c, o, "lamellar_small", tint=None, k=1.0); robe_cloth(c, o, M)
    on_up = under_robe(c, M, o, 1.26, cross=o.get("cross", "left")) if o.get("under_robe", False) else None
    if not on_up: K.skin_torso(c)
    mantle(c, o, M, fur, side, o.get("head", side != "both"), float(o.get("length", .26)))
    belt(c, o, M, o.get("belt_type", "rope"), 1.0, buckle=o.get("buckle", "none"), off=.034)
    hang(c, o, M, o.get("hang"), 1.0, .05)


# ----------------------------------------------------------------------------------------------------------------------------------- iron, lacquer, dragon, double, half
@tstyle("black_iron", doc="Black iron plate armor: big riveted plates with orange-gold trim lines (villain / officer).", options=opts(finish="iron_orange|iron_gold|steel_cloud"))
def black_iron(c, o):
    Z = c.Z; pre = o.get("finish", "iron_orange")
    M, on_up, _ = armor(c, o, pre, k=1.0, off0=.026, bump=steps(c, .075, .014), nv=20, pk={"tint": None, "gray": 0.0} if pre != "steel_cloud" else {}, belt_def="plate", buckle_def="beast", edge_r=.010)
    for z in (1.33, 1.20, 1.07):
        pts = []; nrm = []
        for t in np.linspace(-2.6, 2.6, 30):
            p = c.torso_point(Z(z), t, .030); pts.append(p); nrm.append(p - V((0, c.cy(p.z), p.z)))
        K.studs(c, pts, nrm, .0055, M, wfn(c))


@tstyle("red_lacquer", doc="Red lacquer plate-and-lamellar armor with gold lace lines (also any lacquer colour).", options=opts(finish="lacquer_plain|lacquer_lines"))
def red_lacquer(c, o):
    Z = c.Z; pre = o.get("finish", "lacquer_plain")
    M, on_up, _ = armor(c, o, pre, k=1.0, off0=.022, bump=steps(c, .052, .008), pk={"tint": hexc(c.color(o.get("color"), "#c01818"), 1.0)}, belt_def="leather", buckle_def="beast")
    for t in np.linspace(-2.7, 2.7, 13):
        if abs(t) < .12: continue
        edge(c, [c.torso_point(z, t, .028) for z in np.linspace(Z(1.40 if abs(t) < 1.3 else 1.3), Z(1.0), 14)], .0028, M["cord"])


@tstyle("dragon_plate", doc="Ornate gold dragon-scale breastplate with a dragon-head boss, scale trim bands and jewel studs.", options=opts(beast="dragon|lion|tiger|ox"))
def dragon_plate(c, o):
    Z = c.Z; kind = o.get("beast", "dragon")
    M, on_up, _ = armor(c, o, "scale_dragon_gold", k=1.0, off0=.026, bump=steps(c, .09, .010), pk={"tint": hexc(c.color(o.get("color"), "#c8a24a"), 1.0), "gray": .85}, belt_def="plate", buckle_def="none", edge_r=.011)
    p, n = K.surf_normal(c, 0, Z(1.27)); boss(c, p + n * .044, n, kind, .078, M, wfn(c))
    belt(c, o, M, "plate", 1.0, buckle=o.get("buckle", "lion"), off=.036)
    for z in (1.38,):
        pts = []; nrm = []
        for t in np.linspace(-1.2, 1.2, 12):
            p = c.torso_point(Z(z), t, .03); pts.append(p); nrm.append(p - V((0, c.cy(p.z), p.z)))
        K.studs(c, pts, nrm, .0075, M, wfn(c), mat=M["jade"])


@tstyle("double_cuirass", doc="Double armor: brigandine coat under a lamellar vest with a tasseled cross harness (Dian Wei, officers).", options=opts(inner="brigandine colour"))
def double_cuirass(c, o):
    Z = c.Z; b = c.b; w = wfn(c)
    M = mats(c, o, "lamellar_large", k=1.4, gray=.85); robe_cloth(c, o, M)
    inner = c.use("torso_inner", "brigandine_leather", tint=hexc(c.color(o.get("inner"), "#6a4a34"), 1.0))
    on_up = under_robe(c, M, o, 1.26, cross=o.get("cross", "left"))
    rows = shell(c, inner, top_armhole(c, 1.42, .06), flat(Z(.90)), lambda z, t: .016 + .030 * ss(Z(1.0), Z(.90), z), seg=72, nv=20)
    edge(c, rows[0][:-1], .006, M["trim"], closed=True)
    top = top_armhole(c, 1.39, .11, v=.03)
    rows = shell(c, M["plate"], top, flat(Z(1.04)), lambda z, t: .040 + steps(c, .05, .008, 1.04)(z, t), seg=72, nv=14)
    edge(c, rows[-1][:-1], .008, M["trim"], closed=True); edge(c, rows[0][:-1], .008, M["trim"], closed=True)
    straps_over_shoulder(c, M, top, .040)
    for s in (1, -1):
        band(c, curve(s * .72, Z(1.36), -s * .5, Z(1.06), 14, bow=0), .024, .050, M["cord"], trim=M["trim"], trim_rad=.003)
    for s in (1, -1):
        p, n = K.surf_normal(c, -s * .5, Z(1.06))
        dome(c, [(.03, 0), (.028, .006), (.02, .012), (.0005, .014)], p + n * .052, n, V((0, 0, 1)), M["trim"], w, 14)
        pins = [p + n * .05 + V((x, 0, 0)) for x in (-.012, 0, .012)]
        c.cloth("ribbon", "pelvis", pins, .36, [.03, .055], c.use("torso_tassel", "tassel", tint=hexc(c.color(o.get("cord"), "#9e1b2a"), 1.2)))
    finish(c, o, M, on_up, "leather", "beast", off=.052)


@tstyle("half_armor", doc="Asymmetric half armor: a lamellar plate half on one side (side=left|right), cloth tunic on the other, open at the flank.", options=opts(side="left|right", finish="preset"))
def half_armor(c, o):
    Z = c.Z; side = o.get("side", "left"); sg = 1 if side == "left" else -1
    pre = o.get("finish", "lamellar_small")
    M = mats(c, o, pre, k=1.3, gray=.85); robe_cloth(c, o, M)
    tun = c.use("torso_tunic", "linen", tint=hexc(c.color(o.get("under"), "#dcd0bb"), 1.0), tex="linen")
    on_up = under_robe(c, M, o, 1.24, cross=o.get("cross", "left"))
    top = top_armhole(c, 1.405, .10); w = wfn(c)
    shell(c, tun, top_armhole(c, 1.46, .02), flat(Z(.93)), lambda z, t: .014 + .012 * ss(Z(1.0), Z(.93), z), seg=60, nv=18)
    a0, a1 = (-.2, PI) if sg > 0 else (-PI, .2)
    rows = shell(c, M["plate"], top, flat(Z(.985)), lambda z, t: .022 + steps(c, .05, .007)(z, t), a0, a1, 48, 20)
    for e in (rows[-1], rows[0]): edge(c, e, .0085, M["trim"])
    edge(c, [r[0 if sg > 0 else -1] for r in rows], .0085, M["trim"])
    straps_over_shoulder(c, M, top, .022)
    o2 = dict(o); finish(c, o2, M, on_up, "leather", "round", off=.034)


@tstyle("harness_bare", doc="Bare muscular torso with a leather cross harness, iron ring, belt and straps (strongman, wrestler).", options=opts(rings="bool", plates="bool: studded chest straps"))
def harness_bare(c, o):
    Z = c.Z; M = mats(c, o, "lamellar_small", k=1.3); w = wfn(c); K.skin_torso(c)
    M["strap"] = c.use("torso_strap", "leather_dark", tint=hexc(c.color(o.get("strap"), "#5a4030"), 1.0))
    for s in (1, -1):
        band(c, curve(s * .9, Z(1.44), -s * .7, Z(1.07), 16, bow=s * .0), .05, .016, M["strap"], trim=M["trim"], trim_rad=.0035, cols=4)
    p, n = K.surf_normal(c, 0, Z(1.27))
    ring = [p + n * .03 + V((math.cos(q) * .04, 0, math.sin(q) * .04)) for q in np.linspace(0, 2 * PI, 19)[:-1]]
    if o.get("rings", True): edge(c, ring, .008, M["trim"], w, True, (1, 1))
    belt(c, o, M, o.get("belt_type", "leather"), .99, h=.08, buckle=o.get("buckle", "plain"), off=.026)
    hang(c, o, M, o.get("hang"), 1.0, .05)


@tstyle("bandolier", doc="Crossed bandolier straps with pouches / chain links over a tunic or bare chest (pirate, archer, engineer).", options=opts(items="pouch|chain|studs", tunic="cloth hex or false"))
def bandolier(c, o):
    Z = c.Z; M = mats(c, o, "lamellar_small", k=1.3); w = wfn(c); robe_cloth(c, o, M)
    on_up = under_robe(c, M, o, 1.24, cross=o.get("cross", "left")) if o.get("tunic", True) else None
    if not on_up: K.skin_torso(c)
    items = o.get("items", "pouch")
    for s in (1, -1):
        cv = curve(s * 1.0, Z(1.43), -s * .62, Z(1.02), 18)
        rows = band(c, cv, .042, .034, M["strap"], trim=M["trim"], trim_rad=.003, cols=4)
        for i in range(4, 15, 3):
            p = rows[i][2]; n = (p - V((0, c.cy(p.z), p.z))).normalized(); N, Vv, U = frame(n)
            if items == "chain":
                edge(c, [p + U * math.cos(q) * .018 + Vv * math.sin(q) * .018 + n * .004 for q in np.linspace(0, 2 * PI, 11)[:-1]], .0035, M["trim"], w, True, (1, 1))
            else:
                q = p + n * .01
                rr = [[q + U * x + Vv * y + N * (.01 + .016 * (1 - (x / .03) ** 2) * (1 - (y / .036) ** 2)) for x in np.linspace(-.03, .03, 5)] for y in np.linspace(-.036, .036, 5)]
                c.b.grid(rr[::-1], c.b.metric(rr), w, M["strap"], ref=q - N * .03); edge(c, [q + U * x + Vv * y + N * .011 for x, y in ((-.031, -.037), (.031, -.037), (.031, .037), (-.031, .037))], .0028, M["trim"], w, True)
    p, n = K.surf_normal(c, 0, Z(1.24)); dome(c, [(.03, 0), (.026, .008), (.018, .013), (.0005, .015)], p + n * .046, n, V((0, 0, 1)), M["trim"], w, 16)
    finish(c, o, M, on_up, "leather", "plain", off=.03, neck=bool(on_up))


# ----------------------------------------------------------------------------------------------------------------------------------- aliases (words of the hero authors)
alias("torso", "lamellar", "lamellar_heavy"); alias("torso", "lamellar_plate_cuirass", "beast_belly", beast="tiger", relief=True, chest_beast=False)
alias("torso", "lamellar_vest", "leather_jerkin", open=.28, black=True); alias("torso", "lamellar_breastplate", "red_lacquer", buckle="lion")
alias("torso", "lacquer_breastplate_slim", "red_lacquer", color="#1d1d24", finish="lacquer_lines"); alias("torso", "rattan_breastplate", "banded_ribs", color="#8a5a2b", tex="bamboo_weave", baked=True, mantle="tiger", mantle_side="left")
alias("torso", "studded_vest", "leather_jerkin", open=.7, black=True); alias("torso", "half_cuirass", "red_lacquer"); alias("torso", "double_armor", "double_cuirass"); alias("torso", "double_armour", "double_cuirass")
alias("torso", "cuirass", "red_lacquer"); alias("torso", "scale", "scale_cuirass"); alias("torso", "mail", "chainmail"); alias("torso", "brigandine_coat", "brigandine")
alias("torso", "mirror", "mirror_plate"); alias("torso", "mirror_armor", "mirror_plate"); alias("torso", "lacquer", "red_lacquer"); alias("torso", "iron", "black_iron")
alias("torso", "plate", "black_iron"); alias("torso", "muscle", "muscle_cuirass"); alias("torso", "jerkin", "leather_jerkin"); alias("torso", "studded_leather", "leather_jerkin")
alias("torso", "pelt", "fur_pelt"); alias("torso", "tiger_skin", "fur_pelt", fur="tiger", side="left", head=True); alias("torso", "bear_skin", "fur_pelt", fur="bear")
alias("torso", "dragon_cuirass", "dragon_plate"); alias("torso", "beast_cuirass", "beast_belly"); alias("torso", "belly_plate", "beast_belly"); alias("torso", "harness", "harness_bare")
alias("torso", "strongman", "harness_bare"); alias("torso", "bare", "harness_bare")
