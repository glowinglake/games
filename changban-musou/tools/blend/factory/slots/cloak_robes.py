"""Cloaks B: open_robe, sail_cape, tattered_cloak, feather_cloak, pelt_cloak, brocade_wrap.

All in Blender axes (+X wearer's left, -Y front).  Heights go through c.Z so every body fits.  Sim cloth (c.cloth via cloak_lib.sheet) hangs from pins the
game moves; rigid parts are skinned to chest / spine1 / pelvis so they follow the torso and never cut the arms (they stay behind or beside the arm swing).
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

TAU = 2 * math.pi
HEM_WORDS = {"floor": .05, "ankle": .14, "calf": .30, "shin": .36, "knee": .50, "thigh": .66, "hip": .80}


def _num(v, d):
    try: return float(v)
    except (TypeError, ValueError): return d


def _hem(o, d):
    v = o.get("length", d)
    if isinstance(v, str) and v in HEM_WORDS: return HEM_WORDS[v]
    v = _num(v, d)
    return v if v < 1.6 else d


def _col(c, o, key, dflt):
    return c.color(o.get(key), dflt)


def _cloth_mat(c, name, o, color, dflt_preset="silk", sway=0.0, k=1.5, **kw):
    """Fabric material: `pattern` option names a preset (brocade_*, satin ...) else dflt_preset with the jacquard weave."""
    pat = o.get("pattern")
    pre = pat if isinstance(pat, str) and pat in M.PRESETS else dflt_preset
    extra = dict(kw)
    if pre == "silk": extra.setdefault("tex", "jacquard")
    return c.use(name, pre, tint=hexc(color, k), sway=sway, **extra)


def _strip(c, rows_uv, mat, w, ref):
    """Grid with explicit metric UVs (u along the strip, v across): rows_uv = (points[rows][cols], uv[rows][cols])."""
    P, uv = rows_uv
    c.b.grid(P, uv, w, mat, ref=ref)


def _border_band(c, A, B, down, width, mat, w, ref, off=V((0, 0, 0))):
    """Embroidered border strip (u along A->B, v across `down` direction, width metres) for the border_* presets (uv 2.5 x 8 per m)."""
    A = V(A) + off; B = V(B) + off; down = V(down).normalized(); n = max(int((B - A).length / .05), 2); P = []; uv = []; L = (B - A).length
    for s in (0, 1):
        P.append([A + (B - A) * (j / n) + down * width * s for j in range(n + 1)]); uv.append([(L * j / n, width * s) for j in range(n + 1)])
    c.b.grid(P, uv, w, mat, ref=ref)


def _ring_path(c, z, off, n=32, t0=0.0, t1=TAU):
    return [c.torso_point(z, t, off) for t in np.linspace(t0, t1, n)]


# ===================================================================================================== sail_cape
@style("cloak", "sail_cape", doc="Gan Ning's stiff rectangular sail cape: a brocade panel standing off the back, two (or three) bamboo battens, rope ties at the neck, embroidered border (rigid, skinned to chest / spine1 / pelvis).",
       options={"color": "brocade tint hex", "lining": "inner face hex", "trim": "border + cord hex", "width": "m (0.9)", "height": "m (1.1)", "battens": "count 2..3", "stiff": "bool (true = flat panel, false = billowing)",
                "pattern": "preset of the brocade (brocade_wave default, any brocade_* / satin)", "border": "border preset (border_wave default) or false", "rope": "cord hex"})
def sail_cape(c, o):
    Z = c.Z; b = c.b
    W = _num(o.get("width"), .9); H = _num(o.get("height"), 1.1); nb = int(_num(o.get("battens"), 2)); stiff = o.get("stiff", True) not in (False, "false", 0)
    col = _col(c, o, "color", c.palette.get("main", "#1f7a8c")); trim = _col(c, o, "trim", c.palette.get("trim", "#c9a24a")); lin = _col(c, o, "lining", c.palette.get("accent", "#c9a24a"))
    o2 = dict(o); o2.setdefault("pattern", "brocade_wave")
    mat = _cloth_mat(c, "sail_cloth", o2, col, dirt=.4, cord_tint=hexc(trim, .8))
    inner = c.use("sail_lining", "silk", tint=hexc(c.color(o.get("lining"), col), 1.4), tex="jacquard", dirt=.5)
    gold = c.use("sail_trim", "trim", tint=hexc(trim)); bam = c.use("sail_bamboo", "bamboo_weave")
    rope = c.use("sail_rope", "rope_cord", tint=hexc(o.get("rope", "#9a8458")))
    border = o.get("border", "border_wave"); bmat = c.use("sail_border", border, tint=hexc(trim, .9)) if border else None
    z0 = Z(1.47); NR, NC = 14, 16; bow = 0.02 if stiff else .07
    def y_at(z, x):
        k = (z0 - z) / H; cy = c.cy(Z(1.2))
        body = cy + c.Rt(min(max(z, Z(1.0)), Z(1.4)), math.pi) + .085
        y = body + (.075 + .21 * k ** 1.1) + (.02 + .04 * k) * (1 - (2 * x / W) ** 2) * (1 if stiff else 1.8)
        if z < Z(1.0): y = max(y, c.cy(Z(1.0)) + .30 + .05 * k)
        return y
    rows = []
    for a in range(NR + 1):
        z = z0 - H * a / NR
        rows.append([V((-(j / NC - .5) * W, y_at(z, (j / NC - .5) * W), z)) for j in range(NC + 1)])
    w = CL.chest_w(c, Z(1.32), Z(1.02), spine=.35)
    out = lambda p: V((0, c.cy(Z(1.2)), p[2])); behind = lambda p: V((0, 3.0, p[2]))
    b.grid(rows, b.metric(rows), w, mat, ref=out)
    ins = [[p + V((0, -.012, 0)) for p in r] for r in rows]
    b.grid(ins, b.metric(ins), w, inner, ref=behind)
    for e in (rows[0], rows[-1], [r[0] for r in rows], [r[-1] for r in rows]): b.tube([p + V((0, .004, 0)) for p in e], .007, gold, w, 6)
    if bmat:
        bw = .125; zh = z0 - H + .02; xs = [(j / NC - .5) * W for j in range(NC + 1)]
        P = [[V((-x, y_at(z, x) + .006, z)) for x in xs] for z in (zh + bw, zh)]
        uv = [[(j * W / NC, bw * i) for j in range(NC + 1)] for i in range(2)]
        b.grid(P, uv, w, bmat, ref=out)
    # battens: top, bottom (+ middle)
    zs = [z0 + .005, z0 - H] + ([z0 - H * .5] if nb >= 3 else [])
    for zz in zs[:max(nb, 2)]:
        path = [V((-(j / 10 - .5) * (W + .09), y_at(zz, (j / 10 - .5) * W) + .03, zz)) for j in range(11)]
        b.tube(path, .0185, bam, w, 8)
        for e in (path[0], path[-1]): X.ball(c, e, .021, bam, w, 8)
        for q in (.0, 1.0):                                  # rope lashings at both ends
            for dx in (-.03, .0, .03): X.ring(c, path[0 if q == 0 else -1] + V((dx * (1 if q == 0 else -1) * -1, 0, 0)), V((1, 0, 0)), .021, .004, rope, w, 14, 5)
    # side lashings of the panel to the battens are the rings above; neck cord with bow and two drop cords to the top batten
    wc = X.W(c, "chest")
    neck = _ring_path(c, Z(1.50), .034, 30); b.tube(neck + [neck[0]], .0075, rope, wc, 6)
    for sx in (-1, 1):
        x = sx * .13; top = V((x, y_at(z0, x) + .03, z0 + .005)); t = math.atan2(x, c.cy(Z(1.5)) - top.y)
        nk = c.torso_point(Z(1.50), math.pi - sx * .42 * 0 + sx * .35, .034)
        b.tube([nk, (nk + top) / 2 + V((0, .02, .0)), top], .0075, rope, wc, 6)
    kn = c.torso_point(Z(1.495), 0.0, .04)
    X.ball(c, kn, .017, rope, wc, 8)
    for sx in (-1, 1): b.tube([kn, kn + V((sx * .03, -.012, -.05)), kn + V((sx * .04, -.02, -.12))], .006, rope, wc, 5)


# ===================================================================================================== open_robe
@style("cloak", "open_robe", doc="Long outer robe open at the front and split at the sides (Zhou Yu, Zhuge Liang): rigid back yoke, collar, lapels and hip yoke, three swinging skirt_panel sheets (front left, front right, back) and optional wide hanging sleeves (cloth sim).",
       options={"color": "robe hex", "lining": "lapel / hem accent hex", "trim": "edge hex", "length": "hem height: calf|ankle|knee|floor or 0.1..0.7 (fraction of the male height, 0.30 = calf)", "split_sides": "bool (true)", "sleeves": "bool, wide hanging sleeves (true)",
                "pattern": "brocade preset for the cloth (default silk jacquard)", "open": "half width of the front opening in radians (.62)", "ease": "extra hip width in m (.0)"})
def open_robe(c, o):
    Z = c.Z; b = c.b
    col = _col(c, o, "color", c.palette.get("main", "#e9e2d0")); lin = _col(c, o, "lining", c.palette.get("accent", "#8c1c2b")); trim = _col(c, o, "trim", c.palette.get("trim", "#c3a15a"))
    hem = _hem(o, .30); opn = _num(o.get("open"), .62); ease = _num(o.get("ease"), 0.0); split = o.get("split_sides", True) not in (False, "false", 0)
    cloth = _cloth_mat(c, "robe_cloth", o, col, sway=0.0, dirt=.35)
    solid = _cloth_mat(c, "robe_body", o, col, sway=0.0, dirt=.35)
    edge = c.use("robe_edge", "silk", tint=hexc(lin, 1.5), tex="jacquard", dirt=.3); gold = c.use("robe_trim", "trim", tint=hexc(trim))
    wch = CL.chest_w(c, Z(1.38), Z(1.0), spine=.5); wp = X.W(c, "pelvis")
    out = lambda p: V((0, c.cy(Z(1.2)), p[2]))
    # ---- rigid back / side yoke from the shoulder blades down to the waist (open at the front)
    NRr, NCc = 8, 40; t0, t1 = opn - .02, TAU - opn + .02; rows = []
    for a in range(NRr + 1):
        k = a / NRr; row = []
        for j in range(NCc + 1):
            t = t0 + (t1 - t0) * j / NCc; d = abs(t - math.pi)
            ztop = Z(1.455) - (Z(1.455) - Z(1.14)) * ss(.9, 1.9, d); z = ztop + (Z(1.0) - ztop) * k
            off = .038 + .012 * k + ease * k
            row.append(c.torso_point(z, t, off))
        rows.append(row)
    b.grid(rows, b.metric(rows), wch, solid, ref=out)
    b.tube(rows[0], .007, gold, wch, 6); b.tube(rows[-1], .007, gold, wch, 6)
    # ---- collar (standing, open at the front)
    cr = []
    for a in range(4):
        k = a / 3; cr.append([c.torso_point(Z(1.49) + .06 * k, t, .024 + .016 * k) for t in np.linspace(.30, TAU - .30, 28)])
    b.grid(cr, b.metric(cr), wch, edge, ref=lambda p: V((0, c.cy(Z(1.5)), Z(1.5))))
    b.tube(cr[-1], .005, gold, wch, 5)
    # ---- lapels: bands down the front edges from the collar to the waist
    for sg in (1, -1):
        pts = []
        for i in range(11):
            k = i / 10; t = sg * (.30 + (opn - .06) * k ** .9); z = Z(1.50) + (Z(1.0) - Z(1.50)) * k
            pts.append(c.torso_point(z, t, .044 + .012 * k))
        wid = [.04 + .035 * math.sin(math.pi * min(i / 10 * 1.2, 1)) * .6 for i in range(11)]
        # varying width band: two edge lines per point
        rr = []
        for i, p in enumerate(pts):
            tg = (pts[min(i + 1, 10)] - pts[max(i - 1, 0)]).normalized(); nn = V((p.x, p.y - c.cy(p.z), 0)).normalized(); sd = tg.cross(nn).normalized()
            rr.append([p - sd * wid[i], p + sd * wid[i]])
        b.grid(rr, b.metric(rr), wch, edge, ref=out)
        b.tube([r[0] for r in rr], .005, gold, wch, 5); b.tube([r[1] for r in rr], .005, gold, wch, 5)
    # ---- hip yoke: flares from the waist to the pin ring of the skirt panels
    zr = Z(.94)
    def rpin(t):
        return max(c.Rt(Z(1.0), t) + .085, .245 + ease) + (.03 if abs(math.sin(t)) > .6 else 0) + ease * .5
    yo = []
    for a in range(3):
        k = a / 2; z = Z(1.0) + (zr - Z(1.0)) * k
        yo.append([V((math.sin(t) * (c.Rt(Z(1.0), t) + .05 + (rpin(t) - c.Rt(Z(1.0), t) - .05) * k ** .8), c.cy(Z(1.0)) - math.cos(t) * (c.Rt(Z(1.0), t) + .05 + (rpin(t) - c.Rt(Z(1.0), t) - .05) * k ** .8), z)) for t in np.linspace(opn - .02, TAU - opn + .02, 44)])
    # the yoke closes the whole ring, including the sides and the front gap edges, so the sheet tops are hidden
    b.grid(yo, b.metric(yo), wp, solid, ref=out)
    b.tube(yo[-1], .008, gold, wp, 6)
    # ---- skirt panels (cloth sim) + static proxy for the sheets
    Lp = Z(.94) - Z(hem)
    def pins_of(ta, tb, n=8):
        return [V((math.sin(t) * rpin(t), c.cy(Z(1.0)) - math.cos(t) * rpin(t), zr)) for t in np.linspace(ta, tb, n)]
    sl = 1.38; bs = sl + (.38 if split else .0)          # front panels end at sl, the back panel starts at bs (the gap = the side slit)
    for ta, tb in ((opn + .02, sl), (-sl, -(opn + .02)), (bs, TAU - bs)):
        pins = pins_of(ta, tb); ch = (pins[0] - pins[-1]).length
        c.cloth("skirt_panel", "pelvis", pins, Lp, [ch, ch * (1.45 if tb > math.pi else 1.35)], cloth)
        _robe_proxy(c, ta, tb, rpin, zr, Lp, cloth)
    # ---- wide hanging sleeves (cloth sim, pinned along the forearms)
    if o.get("sleeves", True) not in (False, "false", 0):
        for s, sg in (("l", 1), ("r", -1)):
            E = c.P["la_" + s]; H = c.P["hand_" + s]; d = (H - E).normalized()
            pins = [E + d * (.02 + .09 * i) + V((0, 0, -.045)) for i in range(4)]
            c.cloth("skirt_panel", "la_" + s, pins, .34, [.27, .30], cloth)
            if CL.proxy_on():
                pr = CL.drape(c, pins, .34, .27, .30, rows=8, flare=0.0, pleat=.006); pr = [[p + V((0, 0, 0)) for p in r] for r in pr]
                _proxy_mesh(c, pr, cloth, "la_" + s)


def _proxy_mesh(c, rows, mat, bone):
    pm = mat + "_proxy"
    if pm not in c.mats: c.mats[pm] = dict(c.mats[mat]); c.slot_of[pm] = c.cur_slot
    c.b.grid(rows, c.b.metric(rows), lambda p, *_: c.one(bone), pm, ref=lambda p: V((0, c.cy(p[2]), p[2])))


def _robe_proxy(c, ta, tb, rpin, zr, L, mat, rows=12):
    """Static preview of a skirt panel: hangs down from the pin ring and stays outside the tassets (radius of the Zhao Yun skirt + plates)."""
    if not CL.proxy_on(): return
    Z = c.Z; hz = Z(.94) - L; P = []
    for a in range(rows + 1):
        k = a / rows; z = zr - L * k; row = []
        for t in np.linspace(ta, tb, 14):
            kk = min(max((Z(1.02) - z) / (Z(1.02) - Z(.42)), 0), 1)
            tgt = 1 / math.sqrt((math.sin(t) / .300) ** 2 + (math.cos(t) / .272) ** 2)
            sk = (c.Rt(Z(1.0), t) + .012) * (1 - kk ** .8) + tgt * kk ** .8 + .05
            r = max(rpin(t), sk) + .02 * k * math.sin(t * 7)
            row.append(V((math.sin(t) * r, c.cy(Z(1.0)) - math.cos(t) * r, z)))
        P.append(row)
    _proxy_mesh(c, P, mat, "pelvis")


# ===================================================================================================== tattered_cloak
@style("cloak", "tattered_cloak", doc="Ragged travelling cloak: cloth-sim sheets with the alpha-cut `tattered` texture (holes and frayed edge) over a short shoulder drape, rope tie at the throat.",
       options={"color": "tint hex (default the texture's dust brown)", "dark": "bool, darker weave", "length": "m (1.15)", "layers": "1..2 (2 = long cloak over a short shoulder drape)", "clasp": "round clasp kind bronze|gold|jade|none (rope tie default)", "width": "bottom width m (1.5)"})
def tattered_cloak(c, o):
    Z = c.Z; b = c.b
    L = _num(o.get("length"), 1.15); wb = _num(o.get("width"), 1.5); lay = int(_num(o.get("layers"), 2))
    pre = "tattered_dark" if o.get("dark") else "tattered"
    kw = {"tint": hexc(c.color(o.get("color"), "#8c7c64"), 1.0)} if o.get("color") else {}
    mat = c.use("tatter_long", pre, **kw); mat2 = c.use("tatter_short", "tattered_dark" if not o.get("dark") else "tattered", **({"tint": hexc(c.color(o.get("color"), "#8c7c64"), .75)} if o.get("color") else {}))
    pins = CL.back_pins(c, 8, 1.28, depth=.18, half=.235)
    ch = (pins[0] - pins[-1]).length
    CL.sheet(c, "cape", "chest", pins, L, [ch * 1.1, wb], mat, gpu=False, flare=.12, drag=.986, weight=9.0)
    if lay >= 2:
        p2 = [p + V((0, .035, .012)) for p in CL.back_pins(c, 8, 1.35, depth=.18, half=.255, rise=.14)]
        CL.sheet(c, "cape", "chest", p2, L * .42, [ch * 1.25, wb * .72], mat2, gpu=False, flare=.14, drag=.986, weight=9.0)
    # rope tie at the throat + knot (rigid, chest)
    rope = c.use("tatter_rope", "rope_dark"); wc = X.W(c, "chest")
    neck = _ring_path(c, Z(1.49), .036, 30, .9, TAU - .9); b.tube(neck, .008, rope, wc, 6)
    kn = c.torso_point(Z(1.485), 0.0, .045); X.ball(c, kn, .018, rope, wc, 8)
    for sx in (-1, 1): b.tube([kn, kn + V((sx * .025, -.01, -.06)), kn + V((sx * .035, -.015, -.14))], .0055, rope, wc, 5)
    if o.get("clasp") in ("bronze", "gold", "jade"): CL.clasp(c, o["clasp"], "front")


# ===================================================================================================== feather_cloak
@style("cloak", "feather_cloak", doc="Cloak of overlapping feather cards (pheasant barred tan, or crane white with black tips), rows from the shoulders to the hem, wider and flared toward the hem; rigid, skinned to chest / spine1 / pelvis.",
       options={"kind": "pheasant | crane (default crane)", "color": "tint hex (default natural)", "length": "hem height fraction (.55)", "feather": "feather length m (.24)", "width": "feather width m (.075)", "collar": "bool, short collar of small feathers (true)"})
def feather_cloak(c, o):
    Z = c.Z; b = c.b; rng = np.random.default_rng(11)
    kind = o.get("kind") or ("pheasant" if "pheasant" in str(o.get("style", "")) else "crane"); kind = "pheasant" if kind == "pheasant" else "crane"
    kw = {"tint": hexc(c.color(o.get("color"), "#ffffff"), 1.0)} if o.get("color") else {}
    mat = c.use("feather_" + kind, "feather_" + kind, **kw)
    base = c.use("feather_under", "silk", tint=hexc(o.get("under", "#d9d4c6" if kind == "crane" else "#7a5a30"), .8), tex="jacquard")
    hem = _num(o.get("length"), .55); fl0 = _num(o.get("feather"), .24); fw = _num(o.get("width"), .075)
    z0 = Z(1.46); zN = Z(hem) + fl0 * .7; NR = 12
    w = CL.chest_w(c, Z(1.34), Z(1.0), spine=.4)
    def radius(z, t):
        zz = min(max(z, Z(.9)), Z(1.42)); r = c.Rt(zz, t) + .06
        if z < Z(1.0):
            kk = min(1, (Z(1.0) - z) / (Z(1.0) - Z(.45))); tgt = 1 / math.sqrt((math.sin(t) / .300) ** 2 + (math.cos(t) / .272) ** 2) + .07
            r = max(r, c.Rt(Z(.95), t) * (1 - kk) + tgt * kk)
        return r
    n_cards = 0
    for ri in range(NR):
        k = ri / (NR - 1); z = z0 + (zN - z0) * k; span = 1.22 + .5 * k; fl = fl0 * (.8 + .5 * k)
        arc = 2 * span * (.2 + .09 * math.sqrt(max(radius(z, math.pi), .01) / .2) * 4) * 0 + 2 * span * radius(z, math.pi)
        n = max(int(arc / (fw * .55)), 8)
        for j in range(n):
            u = (j + .5 + .3 * (ri % 2)) / (n + .3) * 2 - 1; t = math.pi + u * span
            r = radius(z, t) - .006 * ri
            cy = c.cy(min(max(z, Z(.9)), Z(1.42)))
            A = V((math.sin(t) * r, cy - math.cos(t) * r, z))
            rad = V((math.sin(t), -math.cos(t), 0)); tan = V((math.cos(t), math.sin(t), 0))
            al = .30 + .30 * k + rng.normal(0, .05); roll = rng.normal(0, .12); L = fl * (1 + rng.normal(0, .06))
            dvec = (rad * math.sin(al) + V((0, 0, -1)) * math.cos(al)).normalized(); sv = (tan * math.cos(roll) + dvec.cross(rad) * math.sin(roll) * .0 + rad * math.sin(roll) * .25).normalized()
            if kind == "pheasant":
                X.card(c, A - sv * fw * 1.3, sv * fw * 2.6, dvec * L * 1.15, mat, w, uv=((0, 0), (1, 0), (1, 1), (0, 1)))
            else:
                hl = L * 1.25; X.card(c, A, (dvec + sv * 1.0) * hl * .5, (dvec - sv * 1.0) * hl * .5, mat, w, uv=((0, 0), (1, 0), (1, 1), (0, 1)))
            n_cards += 1
    # soft under-layer so no light shows between the cards (a plain dome of silk below the first rows)
    rows = []
    for a in range(5):
        k = a / 4; z = z0 - (z0 - Z(1.0)) * k
        rows.append([V((math.sin(t) * (radius(z, t) - .03), c.cy(min(max(z, Z(.9)), Z(1.42))) - math.cos(t) * (radius(z, t) - .03), z)) for t in np.linspace(math.pi - 1.25, math.pi + 1.25, 26)])
    b.grid(rows, b.metric(rows), w, base, ref=lambda p: V((0, c.cy(Z(1.2)), p[2])))
    if o.get("collar", True) not in (False, "false", 0):
        for ri in range(2):
            z = Z(1.50) - ri * .05
            for j in range(18):
                t = math.pi + (j / 17 * 2 - 1) * (1.9 - .1 * ri) ; r = c.Rt(Z(1.47), t) + .045
                A = V((math.sin(t) * r, c.cy(Z(1.47)) - math.cos(t) * r, z)); rad = V((math.sin(t), -math.cos(t), 0)); tan = V((math.cos(t), math.sin(t), 0))
                dvec = (rad * .45 + V((0, 0, -1)) * .9).normalized()
                X.card(c, A - tan * .03, tan * .06, dvec * .1, mat, X.W(c, "chest"))
    CL.clasp(c, o.get("clasp", "bronze"), "front") if o.get("clasp") else None


# ===================================================================================================== brocade_wrap
@style("cloak", "brocade_wrap", doc="Meng Huo: a brocade robe worn with the sleeves knotted at the waist so the body of the robe hangs behind like a torn cape (rolled waist band and knot, torn-edge cloth sheets, tassels).",
       options={"color": "robe hex", "pattern": "gold_scroll (default) or any brocade_* preset", "torn_edge": "bool (true)", "tassels": "bool (true)", "trim": "knot / tassel gold hex", "length": "m (.85)"})
def brocade_wrap(c, o):
    Z = c.Z; b = c.b
    col = _col(c, o, "color", c.palette.get("accent", "#a8261f")); trim = _col(c, o, "trim", c.palette.get("trim", "#c9a13a"))
    pat = o.get("pattern"); o2 = dict(o); o2["pattern"] = {"gold_scroll": "brocade_cloud", None: "brocade_cloud"}.get(pat, pat)
    mat = _cloth_mat(c, "wrap_brocade", o2, col, dirt=.5)
    torn = c.use("wrap_torn", "tattered_dark", tint=hexc(col, .8)); gold = c.use("wrap_gold", "trim", tint=hexc(trim)); tas = c.use("wrap_tassel", "tassel", tint=hexc(trim, .8))
    L = _num(o.get("length"), .85); wc = X.W(c, "pelvis"); zw = Z(.99)
    # rolled band round the waist (the robe gathered up) and the knot of the sleeves at the left front hip
    rr = lambda t: c.Rt(Z(1.0), t) + .05
    path = [V((math.sin(t) * rr(t), c.cy(Z(1.0)) - math.cos(t) * rr(t), zw)) for t in np.linspace(0, TAU, 40)]
    b.tube(path + [path[0]], .034, mat, wc, 8, flat=(1.0, 1.0))
    kn = V((math.sin(.8) * (rr(.8) + .03), c.cy(Z(1.0)) - math.cos(.8) * (rr(.8) + .03), zw + .01))
    X.ball(c, kn, .05, mat, wc, 10, sy=.85)
    for sg in (1, -1):
        end = kn + V((sg * .035, -.03, -.19)); b.tube([kn + V((sg * .01, -.02, -.01)), kn + V((sg * .03, -.035, -.08)), end], [.024, .022, .016], mat, wc, 8)
        X.ball(c, end, .02, gold, wc, 8)
    # the body of the robe: back sheets pinned along the back of the waist band
    pins = [V((math.sin(t) * (rr(t) + .035), c.cy(Z(1.0)) - math.cos(t) * (rr(t) + .035), zw)) for t in np.linspace(math.pi - 1.0, math.pi + 1.0, 8)]
    ch = (pins[0] - pins[-1]).length
    CL.sheet(c, "cape", "pelvis", pins, L, [ch, ch * 1.45], mat, gpu=False, flare=.1, drag=.985, weight=9.0)
    if o.get("torn_edge", True) not in (False, "false", 0):
        p2 = [p + V((0, .03, -.02)) for p in pins[1:-1]]
        CL.sheet(c, "cape", "pelvis", p2, L * 1.08, [ch * .7, ch * 1.05], torn, gpu=False, flare=.12, drag=.985, weight=9.0)
    if o.get("tassels", True) not in (False, "false", 0):
        for i, t in enumerate(np.linspace(math.pi - .75, math.pi + .75, 5)):
            p = V((math.sin(t) * (rr(t) + .04), c.cy(Z(1.0)) - math.cos(t) * (rr(t) + .04), zw - .02)); X.ball(c, p, .014, gold, wc, 6)
            c.cloth("tassel", "pelvis", [p], .26, [.03, .03], tas)


# ===================================================================================================== pelt_cloak
FUR = {"tiger": "fur_tiger", "leopard": "fur_leopard", "bear": "fur_bear", "wolf": "fur_wolf", "white": "fur_white", "lion": "fur_leopard"}


def _catmull(pts, n):
    P = [V(p) for p in pts]; out = []; m = len(P) - 1
    for i in range(n):
        s = i / (n - 1) * m; k = min(int(s), m - 1); u = s - k
        p0, p1, p2, p3 = P[max(k - 1, 0)], P[k], P[k + 1], P[min(k + 2, m)]
        out.append(.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return out


def _paw(c, p, d, mat, claw, w, sc=1.0):
    d = V(d).normalized(); rt = d.cross(V((0, 0, 1))).normalized()
    X.ball(c, p, .042 * sc, mat, w, 10, sy=.7, axis=d)
    for i in (-1, 0, 1):
        tp = p + d * .045 * sc + rt * .022 * sc * i
        X.ball(c, tp, .018 * sc, mat, w, 8, axis=d)
        X.cyl(c, tp + d * .012 * sc, tp + d * .036 * sc + V((0, 0, -.012)) * sc, .004 * sc, .0008, claw, w, 5, True)


def _tiger_head(c, Hc, fwd, mat, tooth, dark, w, sc=1.0):
    fwd = V(fwd).normalized(); up0 = V((0, 0, 1)); rt = fwd.cross(up0).normalized(); up = rt.cross(fwd).normalized()
    X.ball(c, Hc, .078 * sc, mat, w, 12, sy=.86, axis=up)
    X.ball(c, Hc + fwd * .09 * sc - up * .022 * sc, .046 * sc, mat, w, 10, sy=1.45, axis=fwd)                  # snout
    X.ball(c, Hc + fwd * .165 * sc - up * .012 * sc, .014 * sc, dark, w, 6)                                       # nose
    X.ball(c, Hc + fwd * .07 * sc - up * .052 * sc, .036 * sc, dark, w, 8, sy=1.5, axis=fwd)                      # open mouth
    X.ball(c, Hc + fwd * .062 * sc - up * .092 * sc, .036 * sc, mat, w, 10, sy=1.5, axis=fwd)                     # lower jaw
    for sx in (-1, 1):
        X.ball(c, Hc + up * .066 * sc + rt * .056 * sx * sc - fwd * .014 * sc, .028 * sc, mat, w, 8, sy=.55, axis=fwd)       # ears
        X.ball(c, Hc + fwd * .06 * sc + up * .032 * sc + rt * .04 * sx * sc, .0095 * sc, dark, w, 6)                        # eyes
        X.ball(c, Hc + fwd * .052 * sc + up * .05 * sc + rt * .044 * sx * sc, .017 * sc, mat, w, 6, sy=.6, axis=up)         # brows
        p0 = Hc + fwd * .125 * sc - up * .05 * sc + rt * .022 * sx * sc
        X.cyl(c, p0, p0 - up * .04 * sc + fwd * .004, .0075 * sc, .0008, tooth, w, 6)                             # upper fangs
        q0 = Hc + fwd * .115 * sc - up * .085 * sc + rt * .02 * sx * sc
        X.cyl(c, q0, q0 + up * .03 * sc, .006 * sc, .0008, tooth, w, 6)                                           # lower fangs
        for i in (1, 2): X.ball(c, Hc + fwd * (.07 + .018 * i) * sc - up * .052 * sc + rt * .028 * sx * sc, .0045 * sc, tooth, w, 4)


@style("cloak", "pelt_cloak", doc="Animal pelt mantle over the shoulder(s): a draped hide from the back over the shoulder to the chest, snarling head with fangs on the chest, paws on the shoulder front and back, tail (Meng Huo: tiger over the LEFT shoulder). Rigid, skinned to chest.",
       options={"kind": "tiger | leopard | bear | wolf | white (default tiger)", "side": "left | right | both (default left)", "scale": "size factor (1.0)", "head": "bool (true)", "claw": "claw / fang material hex (bone)"})
def pelt_cloak(c, o):
    Z = c.Z; b = c.b
    kind = o.get("kind") or "tiger"; side = o.get("side", "left"); sc = _num(o.get("scale"), 1.0)
    mat = c.use("pelt_fur", FUR.get(kind, "fur_tiger")); tooth = c.use("pelt_tooth", "bone_horn"); dark = c.use("pelt_dark", "leather_black"); claw = c.use("pelt_claw", "bone_horn", tint=hexc(o.get("claw", "#e8dcc0"), .9))
    w = CL.chest_w(c, Z(1.34), Z(1.0), spine=.6)
    sides = {"left": [1], "right": [-1], "both": [1, -1]}.get(side, [1])
    for si, sg in enumerate(sides):
        S = c.P["ua_" + ("l" if sg > 0 else "r")]; tp = lambda z, t, off: c.torso_point(z, sg * t, off)
        ctrl = [tp(Z(1.00), math.pi - .50, .090), tp(Z(1.22), math.pi - .48, .080), tp(Z(1.40), math.pi - .60, .072),
                S + V((0, 0, .135)) + V((-sg * .02, .0, 0)), S + V((-sg * .02, -.115, .075)), tp(Z(1.30), .62, .090), tp(Z(1.17), .46, .105)]
        path = _catmull(ctrl, 30); N = len(path); widths = np.interp(np.linspace(0, 1, N), [0, .2, .4, .55, .7, .85, 1.0], [.10, .22, .30, .36, .32, .24, .17]) * sc
        secs = []
        for i in range(N):
            s = i / (N - 1); W = widths[i]; sh = ss(.42, .55, s) * (1 - ss(.66, .78, s)); row = []
            for a in np.linspace(-W / 2, W / 2, 9):
                crown = .03 * (1 - (2 * a / W) ** 2); drop = .95 * max(0.0, a * sg - .015) * sh
                row.append((a, crown - drop + .006))
            secs.append(row)
        b.sweep(path, secs, mat, w, up=[V((1, 0, 0))] * N, ref=lambda p: V((0, c.cy(p[2]), p[2] - .5)))
        # tail along the back, hind paws, front paws
        P0 = ctrl[0]
        b.tube([P0 + V((0, .0, .02)), P0 + V((sg * .01, .035, -.10)), P0 + V((sg * .04, .05, -.22))], [.030 * sc, .026 * sc, .018 * sc], mat, w, 8)
        X.ball(c, P0 + V((sg * .04, .05, -.235)), .02 * sc, dark, w, 6)
        for k, (dx, dz) in enumerate(((.08, -.015), (-.08, -.015))): _paw(c, ctrl[1] + V((sg * dx * 1.0, .02, dz - .07)), (0, .35, -1), mat, claw, w, sc * .9)
        _paw(c, ctrl[4] + V((sg * .11, -.02, -.035)), (sg * .2, -.5, -.85), mat, claw, w, sc)
        _paw(c, ctrl[4] + V((-sg * .05, -.07, -.09)), (-sg * .1, -.35, -.9), mat, claw, w, sc)
        if o.get("head", True) not in (False, "false", 0) and (si == 0):
            _tiger_head(c, tp(Z(1.20), .36, .15), V((sg * .15, -1, -.25)), mat, tooth, dark, w, sc)
