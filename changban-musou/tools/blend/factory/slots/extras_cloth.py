"""Extras made of cloth and cord: sashes, ribbons, scarves, tassels, pendants, bells, lanyards, talisman strips.
Cloth that the game moves is written with c.cloth (kinds ribbon / skirt_panel / tassel); the knots, bands, jade and bells are rigid geometry on one bone.
In slot sheets (env FACTORY_CLOTH_PROXY=1) every cloth entry also gets a static proxy that hangs straight down from its pins (never in real builds).

Styles: sash, cross_sash, waist_ribbons, hair_ribbons, pibo_scarf, neck_scarf, tassel, jade_pendant, bell_string, wrist_lanyard, talisman_strips.
(sash_tails lives in extras.py.)  Option words of the hero briefs are accepted: side "left_hip", tails as int or dict, length as number, pendant "jade_seal" ...
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from . import extras_lib as X
from .cloak_lib import proxy_on
from .. import materials as M
from ..core import hexc, IDX, BONES
from ..geo import ss, ray


# ------------------------------------------------------------------------------------------------------------------------------ helpers
def side_of(v, default="left"):
    s = str(v or "").lower()
    if "left" in s: return "left"
    if "right" in s: return "right"
    if "cent" in s or "front" in s or "middle" in s: return "center"
    if "back" in s: return "back"
    return default


def num(v, default):
    """Length as a number, or as a word (knee, thigh, calf ...) relative to default."""
    if isinstance(v, (int, float)): return float(v)
    return default


def mat(c, base, preset, color, k=1.0, **kw):
    """Registers a material per colour: name `<base>_<hex>`."""
    col = c.color(color, "#888888") if isinstance(color, str) else "#888888"
    name = f"{base}_{col.lstrip('#')}"
    return c.use(name, preset, tint=hexc(col, k), **kw)


def tpoint(c, z, t, off):
    return c.torso_point(z, t, off)


def tangent(t):
    """Unit direction along increasing t (toward the wearer's back when t > 0 on the left)."""
    return V((math.cos(t), math.sin(t), 0))


def hang(c, bone, pins, L, wt, wb, mat_name, flare=.02, rows=10, clear=.04, ripple=.006):
    """Preview proxy: sheet hanging straight down from `pins` (width wt at the top, wb at the hem), pushed out of the torso."""
    if not proxy_on(): return
    P = [V(p) for p in pins]; n = len(P); mid = sum(P, V((0, 0, 0))) / n
    if n >= 2:
        u = V(P[-1] - P[0]); u.z = 0; u = u.normalized() if u.length > 1e-4 else V((1, 0, 0))
    else:
        r = V((mid.x, mid.y - c.cy(mid.z), 0)); u = V((-r.y, r.x, 0)).normalized() if r.length > 1e-4 else V((1, 0, 0))
    pm = mat_name + "_proxy"
    if pm not in c.mats:
        d = dict(c.mats[mat_name]); d["sway"] = 0.0; c.mats[pm] = d; c.slot_of[pm] = c.cur_slot
    ph = c.rng.random(3) * 6.28; zl, zh = c.Z(.9), c.Z(1.5); R = []
    for a in range(rows + 1):
        k = a / rows; half = (wt + (wb - wt) * k ** .8) / 2; z = mid.z - L * k; row = []
        for i in range(max(n, 2)):
            f = (i / (max(n, 2) - 1)) * 2 - 1
            p = V((mid.x, mid.y, z)) + u * (f * half)
            zc = min(max(z, zl), zh); cyz = c.cy(zc); dx, dy = p.x, p.y - cyz; r = math.hypot(dx, dy) + 1e-6; t = math.atan2(dx, -dy)
            rm = c.Rt(zc, t) + clear; rt = max(r + flare * k, rm if z <= zh else 0)
            p.x = dx * rt / r; p.y = cyz + dy * rt / r
            p.y += ripple * k * math.sin(i * 2.3 + ph[0] + k * 5) * (1 if n > 2 else 0)
            row.append(p)
        R.append(row)
    c.b.grid(R, c.b.metric(R), lambda p, *_: c.one(bone), pm, ref=lambda p: V((0, c.cy(p[2]), p[2])))


def cloth(c, kind, bone, pins, L, wt, wb, mat_name, **kw):
    """c.cloth + preview proxy."""
    c.cloth(kind, bone, pins, L, [wt, wb], mat_name, **kw)
    hang(c, bone, pins, L, wt, wb, mat_name)


def pins_at(c, z, t, off, n=3, width=.05):
    """n pins across `width` along the tangent at height z and torso angle t."""
    p0 = tpoint(c, z, t, off); d = tangent(t)
    return [p0 + d * ((i / (n - 1) - .5) * width) for i in range(n)] if n > 1 else [p0]


def dome(c, p, n, r, m, w, h=None, seg=10):
    h = h or r * .55
    c.b.lathe([(r, 0), (r * .96, h * .4), (r * .7, h * .85), (.0005, h)], p, n, V((0, 0, 1)) if abs(n.z) < .9 else V((1, 0, 0)), m, w, seg=seg)


def cord_tube(c, pts, r, m, w, seg=6):
    c.b.tube([V(p) for p in pts], r, m, w, seg)


# ---------------------------------------------------------------------------------------------------------------------- pendants, buckles
def pendant_piece(c, p, kind, jade, w, scale=1.0, facing=V((0, -1, 0))):
    """Rigid jade piece hanging with its top at p; returns the bottom point.  kind: bi (disc) | ring | seal | drop | lion."""
    b = c.b; s = scale; f = V(facing).normalized(); side = f.cross(V((0, 0, 1))).normalized()
    if kind in ("seal", "jade_seal"):
        h = .034 * s; ctr = p + V((0, 0, -h * .5 - .012 * s))
        X.box(c, ctr, side, f, (0, 0, 1), .017 * s, .017 * s, h * .5, jade, w, taper=1.0)
        X.box(c, ctr + V((0, 0, h * .5 + .008 * s)), side, f, (0, 0, 1), .008 * s, .008 * s, .008 * s, jade, w, taper=.8)
        return ctr + V((0, 0, -h * .5))
    if kind == "ring":
        ctr = p + V((0, 0, -.024 * s)); X.ring(c, ctr, f, .018 * s, .006 * s, jade, w, seg=16, tseg=6); return ctr + V((0, 0, -.024 * s))
    if kind == "drop":
        ctr = p + V((0, 0, -.02 * s)); b.lathe([(.0005, .026 * s), (.011 * s, .012 * s), (.015 * s, 0), (.011 * s, -.014 * s), (.0005, -.026 * s)], ctr, V((0, 0, 1)), side, jade, w, seg=12, sx=1.0)
        return ctr + V((0, 0, -.026 * s))
    if kind == "lion":
        ctr = p + V((0, 0, -.026 * s)); X.ball(c, ctr, .016 * s, jade, w, seg=10, sy=1.2)
        X.ball(c, ctr + V((0, 0, .02 * s)) + f * (.004 * s), .012 * s, jade, w, seg=8)
        for sg in (-1, 1): X.ball(c, ctr + V((0, 0, .03 * s)) + side * (sg * .01 * s), .006 * s, jade, w, seg=6)
        return ctr + V((0, 0, -.04 * s))
    # bi disc facing f
    ctr = p + V((0, 0, -.026 * s))
    b.lathe([(.009 * s, -.003 * s), (.026 * s, -.003 * s), (.026 * s, .003 * s), (.009 * s, .003 * s), (.009 * s, -.003 * s)], ctr, f, side, jade, w, seg=22)
    return ctr + V((0, 0, -.026 * s))


def buckle(c, p, n, kind, color, w, size=.036):
    """Rigid belt buckle at p, facing n.  kind: tiger_head | lion_face | sun_disc | round."""
    b = c.b; n = V(n).normalized(); gold = mat(c, "buckle", "trim", color or "#c8a24a", 1.0); dark = c.use("buckle_eye", "lacquer_black")
    up = V((0, 0, 1)); side = n.cross(up).normalized()
    b.lathe([(size, 0), (size, .005), (size * .86, .008), (size * .5, .011), (.0005, .013)], p, n, up, gold, w, seg=22)
    if kind == "sun_disc":
        for i in range(12):
            a = i / 12 * 2 * math.pi; d = up * math.cos(a) + side * math.sin(a)
            X.cyl(c, p + d * (size * .98) + n * .003, p + d * (size * 1.5) + n * .003, .007, .0008, gold, w, seg=5, caps=False)
        X.ball(c, p + n * .013, size * .38, gold, w, seg=10, sy=.5, axis=n)
    elif kind in ("tiger_head", "lion_face", "tiger", "lion", "beast"):
        for sg in (-1, 1):
            X.ball(c, p + side * (sg * size * .78) + up * (size * .8) + n * .004, size * .26, gold, w, seg=8)             # ears
            X.ball(c, p + side * (sg * size * .36) + up * (size * .18) + n * .013, size * .12, dark, w, seg=6)             # eyes
        X.ball(c, p + up * (-size * .25) + n * .015, size * .34, gold, w, seg=10, sy=.8, axis=n)                          # muzzle
        X.box(c, p + up * (size * .45) + n * .013, side, n, up, size * .06, .003, size * .22, dark, w)                    # brow stripe
    else:
        X.ball(c, p + n * .013, size * .35, gold, w, seg=10, sy=.5, axis=n)


def tassel_cloth(c, bone, top, L, color, wt=.022, wb=.03, kind="tassel", tag="tassel"):
    m = mat(c, tag, "tassel", color, 1.0)
    cloth(c, kind, bone, [top], L, wt, wb, m)


# ---------------------------------------------------------------------------------------------------------------------------------- sash
def _tail_spec(o, default_count, default_len, default_side):
    t = o.get("tails"); side = o.get("side") or o.get("at"); length = o.get("length"); count = o.get("count")
    if side is None or str(side).lower() == "waist": side = "center" if o.get("at") == "waist" and not o.get("side") else side
    flutter = 1.0
    if isinstance(t, dict):
        count = t.get("count", count); side = t.get("side", side); length = t.get("length", length); flutter = float(t.get("flutter", 1.0))
    elif isinstance(t, (int, float)): count = t
    return int(count if count is not None else default_count), num(length, default_len), side_of(side, default_side), flutter


@style("extras", "sash", doc="Waist sash: a wrapped band with a side knot, cloth-simulated tails, optional jade pendant on a cord and a small buckle (tiger_head, lion_face, sun_disc, round).",
       options={"color": "hex or palette key", "edge": "hex trim line along the band", "side": "left | right | center (position of the knot and tails; also left_hip ...)", "tails": "int, or {count, side, length, trailing, flutter}",
                "count": "number of tails", "length": "m of the longest tail (default .55)", "width": "band height m (.075)", "ragged": "bool: torn tails (tattered cloth)", "scorched": "bool: dark burnt tails",
                "pendant": "jade | jade_seal | seal | ring | drop | none: rigid piece on a cord at the knot", "buckle": "tiger_head | lion_face | sun_disc | round, or {motif, color}", "off": "m clearance over the armor (.05)",
                "at": "waist (default) | hip"})
def sash(c, o):
    b = c.b; n, L, side, flutter = _tail_spec(o, 2, .55, "left")
    col = c.color(o.get("color"), c.palette.get("accent", "#1c3f7a")); hw = float(o.get("width", .075)) / 2; off = float(o.get("off", .05))
    z = c.Z(1.0) + (.0 if o.get("at") != "hip" else -.06)
    ragged = bool(o.get("ragged")); scorch = bool(o.get("scorched"))
    cm = mat(c, "sash", "silk", col, 1.9, tex="linen", sway=0)
    tm = mat(c, "sash_tail", "tattered" if ragged else "silk", col, 1.9, **({} if ragged else {"tex": "linen", "sway": 0}))
    if scorch: tm = mat(c, "sash_burnt", "tattered" if ragged else "silk", "#2a1c14", 1.0, **({} if ragged else {"tex": "linen", "sway": 0}))
    w = X.Wh(c, [(c.P["pelvis"].z, "pelvis"), (c.P["spine1"].z + .05, "spine1")])
    rows = []
    for dz in (-hw, -hw * .5, 0, hw * .5, hw):
        rows.append([tpoint(c, z + dz, t, off + .008 * (1 - (dz / hw) ** 2)) for t in np.linspace(-math.pi, math.pi, 61)])
    b.grid(rows, b.metric(rows), w, cm, ref=lambda p: V((0, c.cy(p.z), p.z)))
    if o.get("edge"):
        em = mat(c, "sash_edge", "silk", c.color(o["edge"], "#8a1f1c"), 1.9, tex="linen", sway=0)
        for r_ in (rows[0], rows[-1]): b.tube([V(p) + (V(p) - V((0, c.cy(p.z), p.z))).normalized() * .002 for p in r_[:-1]], .0042, em, w, 5, closed=True)
    # knot and tails
    if side == "center": tk = 0.0
    else: tk = (1 if side == "left" else -1) * 1.1
    kp = tpoint(c, z, tk, off + .02); tg = tangent(tk)
    X.ball(c, kp, .029, cm, w, seg=10)
    for sg in (-1, 1):
        X.ball(c, kp + tg * (sg * .034) + V((0, 0, -.012)), .021, cm, w, seg=8, sy=.75)
    spread = .05
    for i in range(n):
        f = (i - (n - 1) / 2) * spread if n > 1 else 0
        t_i = tk + f / max(c.Rt(z, tk) + off, .1)
        Li = L * (1 + .17 * (i % 3) - .08 * (i // 3)) if n > 1 else L
        pins = pins_at(c, z - .012, t_i, off + float(o.get("tail_off", .085)), 3, .045)
        cloth(c, "skirt_panel", "pelvis", pins, Li, .05, .088, tm, drag=.985 if flutter <= 1 else .99)
    # pendant on a cord at the knot
    pend = o.get("pendant")
    if pend and str(pend).lower() not in ("none", "false"):
        pk = str(pend).lower(); jade = c.use("pendant_jade", "jade"); cord = mat(c, "pendcord", "silk", "#7a1c1c", 1.0, tex="linen", sway=0)
        kind = "seal" if "seal" in pk else ("ring" if pk == "ring" else ("drop" if pk == "drop" else "bi"))
        base = kp + tangent(tk) * (-.0 if side == "center" else -.045 * (1 if side == "left" else -1)) + V((0, 0, -.02))
        pl = float(o.get("pendant_length", .22))
        bottom = pendant_piece(c, base + V((0, 0, -pl)), kind, jade, w, 1.1, facing=V((base.x, base.y - c.cy(base.z), 0)))
        cord_tube(c, [base, base + V((0, 0, -pl * .5)), base + V((0, 0, -pl))], .0035, cord, w)
        tassel_cloth(c, "pelvis", bottom, .12, o.get("tassel") or "#7a1c1c", .018, .026)
    bk = o.get("buckle")
    if bk:
        motif = bk.get("motif", "round") if isinstance(bk, dict) else str(bk); bc = bk.get("color") if isinstance(bk, dict) else (o.get("buckle_color") or c.palette.get("trim", "#c8a24a"))
        bp = tpoint(c, z, 0.0, off + .014)
        buckle(c, bp, V((0, -1, 0)), motif, bc, w, size=.036)


# --------------------------------------------------------------------------------------------------------------------------- cross sash
@style("extras", "cross_sash", doc="Diagonal strap across the chest (left shoulder to right hip, or mirrored), rigid band that follows the torso; optional studs (zither strap, baldric).",
       options={"color": "hex (strap)", "studs": "hex or true: round studs along the front", "across": "chest_diagonal (default)", "side": "left_shoulder_to_right_hip (default) | right_shoulder_to_left_hip",
                "width": "m (.07)", "off": "m clearance over the armor (.045)", "back": "bool: strap continues over the back (default true)"})
def cross_sash(c, o):
    b = c.b; col = c.color(o.get("color"), c.palette.get("accent", "#e9dfcb")); sg = -1 if "right_shoulder" in str(o.get("side", "")) else 1
    width = float(o.get("width", .07)); off = float(o.get("off", .045)); back = o.get("back", True)
    sm = mat(c, "cross_strap", "silk", col, 1.8, tex="linen", sway=0)
    zm = c.Z(1.17); amp = c.Z(1.37) - zm
    w = X.Wh(c, [(c.P["spine1"].z, "spine1"), (c.P["chest"].z, "chest")])
    ts = np.linspace(-math.pi, math.pi, 90) if back else np.linspace(-2.1, 2.1, 56)
    pts = [tpoint(c, zm + sg * amp * math.sin(t), t, off + (.012 if abs(t) < 2.2 else .0)) for t in ts]
    X.band(c, pts, width, .012, sm, w)
    studs = o.get("studs")
    if studs:
        sc = c.color(studs, "#c9a063") if isinstance(studs, str) else "#c9a063"; stm = mat(c, "strap_stud", "bronze", sc, 1.0)
        for t in np.linspace(-1.9, 1.9, 16):
            p = tpoint(c, zm + sg * amp * math.sin(t), t, off + .018); nrm = V((math.sin(t), -math.cos(t), 0))
            dome(c, p, nrm, .0105, stm, w, seg=8)


# ---------------------------------------------------------------------------------------------------------------------------- ribbons
def _ribbon_mat(c, o, k=1.3):
    col = c.color(o.get("color"), c.palette.get("accent", "#9fcdf0"))
    return mat(c, "ribbon", "satin", col, k * 1.3)


def bow(c, p, d, m, w, r=.018):
    """Small rigid bow (two loops and a knot) at p, loops spread along d."""
    X.ball(c, p, r * .8, m, w, seg=8)
    for sg in (-1, 1): X.ball(c, p + d * (sg * r * 1.5) + V((0, 0, -r * .3)), r, m, w, seg=8, sy=.65)


@style("extras", "waist_ribbons", doc="Long ribbons that fly from the waist (cloth simulation), tied with small bows at the back hips.",
       options={"color": "hex", "count": "number of ribbons (2)", "length": "m (.9)", "width": "m (.05)", "side": "both (default) | left | right"})
def waist_ribbons(c, o):
    n = int(o.get("count", 2)); L = num(o.get("length"), .9); wd = float(o.get("width", .05)); m = _ribbon_mat(c, o); w = X.W(c, "pelvis"); z = c.Z(1.0); off = .05
    sd = side_of(o.get("side"), "both")
    for i in range(n):
        t = (1 if i % 2 == 0 else -1) * (2.15 + .3 * (i // 2)); t = t if sd == "both" else (abs(t) if sd == "left" else -abs(t))
        pins = pins_at(c, z - .01 * (i // 2), t, off + .06, 2, wd * .7)
        bow(c, tpoint(c, z, t, off + .06), tangent(t), m, w, .016)
        cloth(c, "ribbon", "pelvis", pins, L * (1 - .08 * (i % 2)), wd * .7, wd * 1.15, m)


@style("extras", "hair_ribbons", doc="Ribbons that fly from the back of the head (cloth simulation on the head bone), tied with a small bow.",
       options={"color": "hex", "count": "number of ribbons (2)", "length": "m (.95)", "width": "m (.04)", "height": "0..1 where on the back of the head (.6)", "cords": "bool: thin cords instead of ribbons"})
def hair_ribbons(c, o):
    n = int(o.get("count", 2)); L = num(o.get("length"), .95); wd = float(o.get("width", .012 if o.get("cords") else .04)); m = _ribbon_mat(c, o, 1.3); w = X.W(c, "head")
    z = c.eye_z + .02 + float(o.get("height", .6)) * (c.head_top - c.eye_z - .1)
    base = c.head_point(z, math.pi, .03)
    bow(c, base + V((0, .004, 0)), V((1, 0, 0)), m, w, .014)
    for i in range(n):
        dx = (i - (n - 1) / 2) * .03 if n > 1 else 0
        p = base + V((dx, .01, -.012))
        cloth(c, "ribbon", "head", [p + V((-.007, 0, 0)), p + V((.007, 0, 0))], L * (1 - .12 * (i % 2)), wd * .8, wd * 1.2, m)


# --------------------------------------------------------------------------------------------------------------------------- scarves
def _neck(c):
    """(centre z of the scarf, radius of the neck there)."""
    z = c.P["neck"].z + .035; cx, cy = 0.0, float(c.P["neck"].y)
    rs = [ray(c.T_all, (cx, cy), t, z, .06) for t in np.linspace(-math.pi, math.pi, 12, endpoint=False)]
    return z, float(min(max(np.median(rs), .045), .075))


def _scarf_ring(c, m, w, thick=.026, h=.05, R_add=.0):
    z, R = _neck(c); b = c.b; rows = []
    for k in np.linspace(-1, 1, 7):
        rr = R + R_add + thick * (1 - k * k * .6) + .004
        rows.append([V((math.sin(t) * rr, float(c.P["neck"].y) - math.cos(t) * rr * 1.04, z + k * h / 2 + (.012 if abs(t) < 1 else 0) * (1 - k * k) * 0)) for t in np.linspace(-math.pi, math.pi, 33)])
    b.grid(rows, b.metric(rows), w, m, ref=lambda p: V((0, float(c.P["neck"].y), p.z)))
    return z, R


@style("extras", "neck_scarf", doc="Short scarf wrapped round the neck with a side knot and one or two short cloth tails.",
       options={"color": "hex", "length": "m of the tails (.3 to .45)", "tails": "1 or 2 (default 2)", "side": "left | right | center (knot position)", "thick": "m (.026)"})
def neck_scarf(c, o):
    L = num(o.get("length"), .35); n = int(o.get("tails", 2)); col = c.color(o.get("color"), c.palette.get("accent", "#b32030"))
    m = mat(c, "scarf", "silk", col, 1.9, tex="linen", sway=0); w = X.W(c, "neck")
    z, R = _scarf_ring(c, m, w, float(o.get("thick", .026)))
    sd = side_of(o.get("side"), "left"); t = {"left": .55, "right": -.55, "center": 0.0}.get(sd, .55)
    kp = V((math.sin(t) * (R + .035), float(c.P["neck"].y) - math.cos(t) * (R + .035) * 1.04, z - .006))
    X.ball(c, kp, .024, m, w, seg=10)
    for i in range(n):
        dt = (i - (n - 1) / 2) * .05
        p = kp + V((dt, -.01, -.012))
        cloth(c, "ribbon", "neck", [p + V((-.012, 0, 0)), p + V((.012, 0, 0))], L * (1 - .22 * i), .045, .06, m)


@style("extras", "pibo_scarf", doc="Long silk pibo scarf: wrapped neck ring, a stole falling over the chest from both sides of the neck and two long cloth tails behind the arms.",
       options={"color": "hex", "length": "m, total scarf length (1.9)", "width": "m (.12)", "tails": "cloth tail count behind (2)"})
def pibo_scarf(c, o):
    Ltot = num(o.get("length"), 1.9); wd = float(o.get("width", .12)); col = c.color(o.get("color"), "#ffb7c9")
    m = mat(c, "pibo", "satin", col, 1.7); w = X.Wh(c, [(c.P["spine2"].z, "chest"), (c.P["neck"].z, "neck")]); b = c.b
    z, R = _scarf_ring(c, m, w, .03, .06, .006)
    # stole over the chest from both sides of the neck
    zt = c.Z(1.5); zb = c.Z(1.22)
    for sg in (-1, 1):
        pts = [tpoint(c, zt - (zt - zb) * k, sg * (.5 + .16 * k), .05 + .018 * k) for k in np.linspace(0, 1, 9)]
        X.band(c, pts, wd * .85, .01, m, w)
    # long tails behind the arms from the shoulder blades
    n = int(o.get("tails", 2)); Lt = max(.4, (Ltot - .5) / 2 + .1)
    for i in range(n):
        sg = 1 if i % 2 == 0 else -1; t = sg * 2.35
        pins = pins_at(c, c.Z(1.46), t, .075, 3, wd * .6)
        cloth(c, "skirt_panel", "chest", pins, Lt * (1 - .1 * (i // 2)), wd * .6, wd * .95, m, drag=.99)
    # drape over the crook of both arms (rigid loop behind the shoulders)
    pts = [tpoint(c, c.Z(1.45) - .02 * math.sin(math.pi * k), math.pi * (.62 + .76 * k) * 1.0 * (1 if True else -1), .045) for k in np.linspace(0, 1, 15)]
    X.band(c, pts, wd * .4, .008, m, w)


# ---------------------------------------------------------------------------------------------------------------------------- tassels
@style("extras", "tassel", doc="Tassel (cord, knot and cloth-simulated fringe) hanging at the hips, belt, chest or back: sword cords, belt tassels.",
       options={"color": "hex", "count": "number (2: both hips)", "length": "m (.28)", "at": "hips (default) | belt | chest | back", "side": "left | right | both", "tassels": "same as count",
                "cord": "m of plain cord above the tassel (.07)"})
def tassel(c, o):
    n = int(o.get("tassels", o.get("count", 2))); L = num(o.get("length"), .28); col = c.color(o.get("color"), c.palette.get("accent", "#7a1c1c")); at = str(o.get("at", "hips")).lower()
    cm = mat(c, "tassel_cord", "cord", col, 1.0); w = X.W(c, "pelvis"); b = c.b; cord = float(o.get("cord", .07)); gold = c.use("tassel_cap", "trim")
    sd = side_of(o.get("side"), "both"); z = c.Z(1.0) - (.03 if "belt" in at else .05)
    angs = {"hips": [1.2, -1.2, 1.4, -1.4], "belt": [.9, -.9, .35, -.35], "chest": [.28, -.28, 0.0], "back": [2.6, -2.6, 3.14]}.get("hips" if "hip" in at else ("belt" if "belt" in at else ("chest" if "chest" in at else "back")), [1.2, -1.2])
    if sd == "left": angs = [a for a in angs if a > 0] or angs[:1]
    if sd == "right": angs = [a for a in angs if a < 0] or angs[:1]
    if "chest" in at: z = c.Z(1.3); w = X.W(c, "chest")
    for i in range(min(n, len(angs))):
        t = angs[i]; p = tpoint(c, z, t, .1 if "chest" not in at else .06)
        X.ball(c, p, .013, gold, w, seg=8)
        X.cyl(c, p + V((0, 0, -.004)), p + V((0, 0, -cord)), .0035, .0035, cm, w, seg=6, caps=False)
        X.ball(c, p + V((0, 0, -cord - .012)), .016, cm, w, seg=8, sy=1.1)
        X.cyl(c, p + V((0, 0, -cord + .008)), p + V((0, 0, -cord - .002)), .012, .009, gold, w, seg=8)
        cloth(c, "tassel", "pelvis" if "chest" not in at else "chest", [p + V((0, 0, -cord - .024))], L, .022, .036, mat(c, "tassel_fringe", "tassel", col, 1.0))


# ---------------------------------------------------------------------------------------------------------------------------- pendants
@style("extras", "jade_pendant", doc="Jade pendants on cords with tassels, hanging from the belt (default; count 1 to 3) or round the neck over the chest.",
       options={"color": "jade tint hex (default natural green)", "count": "1..3 pieces", "shape": "bi (disc) | ring | seal | drop | lion", "at": "belt (default) | neck | hip", "tassel": "tassel hex",
                "length": "m of the cord (.2)", "side": "left (default) | right | center"})
def jade_pendant(c, o):
    n = max(1, int(o.get("count", 1))); L = num(o.get("length"), .2); sd = side_of(o.get("side"), "left"); at = str(o.get("at", "belt")).lower()
    jt = o.get("color"); jade = c.use("pendant_jade_" + (str(jt).lstrip("#") if jt else "n"), "jade", **({"tint": hexc(c.color(jt, "#ffffff"), 1.25)} if jt else {}))
    tcol = c.color(o.get("tassel"), "#c0303a"); cord = mat(c, "pendcord", "silk", tcol, 1.0, tex="linen", sway=0); b = c.b
    shapes = [o.get("shape", "bi"), "ring", "seal"]
    if "neck" in at:
        w = X.W(c, "chest"); z0 = c.P["neck"].z - .02; zl = c.Z(1.3) - L * .3
        pts = [tpoint(c, z0 - (z0 - zl) * k, t, .05 + .02 * k) for k, t in ((0, 1.3), (.35, .6), (1.0, 0.0), (.35, -.6), (0, -1.3))]
        cord_tube(c, [V(p) for p in pts], .0032, cord, w)
        bot = pendant_piece(c, V(pts[2]) + V((0, -.012, 0)), shapes[0], jade, w, 1.15)
        tassel_cloth(c, "chest", bot, .14, tcol, .018, .028)
        return
    w = X.W(c, "pelvis"); z = c.Z(1.0) - .035; t0 = {"left": .75, "right": -.75, "center": 0.0}[sd]
    for i in range(n):
        t = t0 + (i - (n - 1) / 2) * .2 * (1 if sd != "right" else 1) + (0 if sd != "center" else 0)
        top = tpoint(c, z, t, .1); li = L * (1 + .22 * i)
        facing = V((math.sin(t), -math.cos(t), 0))
        X.ball(c, top, .009, c.use("pendant_cap", "trim"), w, seg=6)
        cord_tube(c, [top, top + V((0, 0, -li * .5)) + facing * .005, top + V((0, 0, -li * .85)) + facing * .008], .0032, cord, w)
        bot = pendant_piece(c, top + V((0, 0, -li * .85)) + facing * .008, shapes[i % 3], jade, w, 1.1, facing=facing)
        tassel_cloth(c, "pelvis", bot, .13, tcol, .016, .026)


# ---------------------------------------------------------------------------------------------------------------------------- bells, lanyard
def _limb_ring(c, A, B, t, pad=.03, default=.05):
    """Ring centre, axis and radius around the limb A->B at fraction t (radius from the body surface plus pad)."""
    d = (B - A).normalized(); C = A + (B - A) * t; xd = d.orthogonal().normalized(); yd = d.cross(xd); rs = []
    for q in np.linspace(0, 2 * math.pi, 8, endpoint=False):
        r_ = xd * math.cos(q) + yd * math.sin(q); h = c_all(c).ray_cast(C + r_ * .15, -r_, .15)
        rs.append((V(h[0]) - C).cross(d).length if h[0] else default)
    return C, d, xd, yd, float(np.median(rs)) + pad


def c_all(c): return c.T_all


def bell(c, apex, axis, r, m, w, clap):
    ax = V(axis).normalized(); xd = ax.orthogonal().normalized()
    prof = [(.0008, 0), (r * .22, r * .1), (r * .45, r * .55), (r * .8, r * 1.25), (r * 1.0, r * 1.7), (r * 1.08, r * 1.85), (r * .92, r * 1.85)]
    c.b.lathe(prof, apex, ax, xd, m, w, seg=9)
    X.ball(c, apex + ax * (r * 1.8), r * .26, clap, w, seg=6)


@style("extras", "bell_string", doc="Bronze bells on a cord round the wrists (default), ankles, waist or one shoulder (with a tassel); rigid bells on the limb bone.",
       options={"at": "wrists (default) | ankles | waist | shoulder (a string or a list like ['wrists','ankles'])", "metal": "bronze (default) | silver | gold | hex", "count": "bells per ring (5)", "size": "bell radius m (.014)",
                "tassel": "hex tassel colour (shoulder bell-tassel)", "side": "right | left | both (shoulder only: right)"})
def bell_string(c, o):
    at = o.get("at", "wrists"); ats = at if isinstance(at, (list, tuple)) else [at]; n = int(o.get("count", 5)); r = float(o.get("size", .014)); metal = str(o.get("metal", "bronze"))
    bm = {"bronze": ("bronze", None), "silver": ("steel", None), "gold": ("trim", None)}.get(metal)
    bmat = c.use("bell_metal_" + metal.lstrip("#"), bm[0]) if bm else c.use("bell_metal_" + metal.lstrip("#"), "bronze", tint=hexc(metal, 1.0))
    clap = c.use("bell_clapper", "steel"); cord = c.use("bell_cord", "leather", tint="#3a2a20"); down = V((0, 0, -1))
    for a in ats:
        a = str(a).lower()
        if "wrist" in a or "arm" in a:
            for s in ("l", "r"):
                w = X.W(c, "la_" + s); C, d, xd, yd, R = _limb_ring(c, c.P["la_" + s], c.P["hand_" + s], .93, .028, .04)
                X.ring(c, C, d, R, .0032, cord, w, seg=20, tseg=5)
                for i in range(n):
                    q = (i + .5) / n * 2 * math.pi; rd = xd * math.cos(q) + yd * math.sin(q)
                    bell(c, C + rd * (R + .002), (rd * .3 + down * .9), r, bmat, w, clap)
        elif "ankle" in a or "leg" in a:
            for s in ("l", "r"):
                w = X.W(c, "ll_" + s); C, d, xd, yd, R = _limb_ring(c, c.P["foot_" + s], c.P["ll_" + s], .12, .03, .06)
                X.ring(c, C, d, R, .0032, cord, w, seg=20, tseg=5)
                for i in range(n):
                    q = (i + .5) / n * 2 * math.pi; rd = xd * math.cos(q) + yd * math.sin(q)
                    bell(c, C + rd * (R + .002), (rd * .25 + down * .9), r, bmat, w, clap)
        elif "waist" in a or "belt" in a:
            w = X.W(c, "pelvis"); z = c.Z(1.0) - .012
            cord_tube(c, [tpoint(c, z, t, .056) for t in np.linspace(-math.pi, math.pi, 41)[:-1]] + [tpoint(c, z, -math.pi, .056)], .0035, cord, w)
            for i in range(max(n, 7) * 2):
                t = (i + .5) / (max(n, 7) * 2) * 2 * math.pi - math.pi
                if abs(t) > 2.9: continue
                bell(c, tpoint(c, z - .002, t, .06), V((0, 0, -1)) + V((math.sin(t), -math.cos(t), 0)) * .15, r * .85, bmat, w, clap)
        else:                                            # shoulder bell-tassel
            sd = side_of(o.get("side"), "right"); sides = ["l", "r"] if sd == "both" else ["l" if sd == "left" else "r"]
            for s in sides:
                S = c.P["ua_" + s]; sg = 1 if s == "l" else -1; w = X.W(c, "clav_" + s)
                p = S + V((sg * .02, -.06, .1)); X.ball(c, p, .008, c.use("bell_cap", "trim"), w, seg=6)
                cord_tube(c, [p, p + V((0, 0, -.05))], .004, cord, w); bell(c, p + V((0, 0, -.045)), V((0, 0, -1)), r * 1.5, bmat, w, clap)
                tc = c.color(o.get("tassel"), c.palette.get("accent", "#1f7a8c")); tm = mat(c, "bell_tassel", "tassel", tc, 1.0)
                cloth(c, "tassel", "clav_" + s, [p + V((0, 0, -.095))], .3, .03, .05, tm)


@style("extras", "wrist_lanyard", doc="Cord loop round one wrist with a knot and a short cloth tail (weapon lanyard).",
       options={"hand": "right (default) | left | both", "color": "hex", "length": "m of the tail (.25)"})
def wrist_lanyard(c, o):
    hd = str(o.get("hand", "right")).lower(); sides = ["l", "r"] if "both" in hd else (["l"] if "left" in hd else ["r"]); L = num(o.get("length"), .25)
    col = c.color(o.get("color"), c.palette.get("accent", "#a8381c")); m = mat(c, "lanyard", "silk", col, 1.1, tex="linen", sway=0)
    for s in sides:
        w = X.W(c, "la_" + s); C, d, xd, yd, R = _limb_ring(c, c.P["la_" + s], c.P["hand_" + s], .86, .02, .04)
        X.ring(c, C, d, R, .0048, m, w, seg=20, tseg=6); X.ring(c, C + d * .012, d, R + .001, .0042, m, w, seg=20, tseg=6)
        rd = V((0, -1, 0)); rd = (rd - d * rd.dot(d)).normalized(); k = C + rd * (R + .006)
        X.ball(c, k, .011, m, w, seg=8)
        cloth(c, "ribbon", "la_" + s, [k + V((-.005, 0, -.004)), k + V((.005, 0, -.004))], L, .012, .022, m)


# ---------------------------------------------------------------------------------------------------------------------------- talismans
@style("extras", "talisman_strips", doc="Paper talisman strips (yellow paper, red seal cap and stroke marks) that hang from the belt and/or the forearms and flutter (cloth simulation).",
       options={"color": "paper hex (#f2d063)", "glyph": "seal hex (#9a1a10)", "count": "strips (6)", "length": "m (.4)", "at": "belt (default) | sleeves | belt_and_sleeves", "width": "m (.05)", "flutter": "bool (always on)"})
def talisman_strips(c, o):
    n = int(o.get("count", 6)); L = num(o.get("length"), .4); wd = float(o.get("width", .05)); at = str(o.get("at", "belt")).lower()
    paper = c.use("talisman_paper", "paper_scroll", tint=hexc(c.color(o.get("color"), "#f2d063"), 1.05)); seal = c.use("talisman_seal", "lacquer_red", tint=hexc(c.color(o.get("glyph"), "#9a1a10"), 1.0))
    belt = "belt" in at or at == "both"; sleeves = "sleeve" in at
    nb = n if not (belt and sleeves) else max(2, n // 2 + n % 2); ns = 0 if not sleeves else (n if not belt else n - nb)
    def strip(bone, top, nrm, tang, w):
        cap = X.box(c, top + V((0, 0, .0)), tang, nrm, (0, 0, 1), wd * .55, .004, .008, seal, w)
        for k in (-1, 0, 1): X.box(c, top + V((0, 0, -.026)) + tang * (k * wd * .22) + nrm * .0015, tang, nrm, (0, 0, 1), .0035, .0015, .006 + .003 * (k == 0), seal, w)
        cloth(c, "ribbon", bone, [top + V((0, 0, -.008)) - tang * (wd * .5), top + V((0, 0, -.008)) + tang * (wd * .5)], L, wd, wd * 1.05, paper_m)
    paper_m = paper
    if belt:
        w = X.W(c, "pelvis"); z = c.Z(1.0) - .03
        for i in range(nb):
            t = -2.3 + 4.6 * (i + .5) / nb if nb > 1 else 0.0
            if nb >= 4 and abs(t) < .2: t += .35
            p = tpoint(c, z, t, .1); nrm = V((math.sin(t), -math.cos(t), 0)); strip("pelvis", p, nrm, tangent(t), w)
    if sleeves:
        for k in range(ns):
            s = "l" if k % 2 == 0 else "r"; w = X.W(c, "la_" + s); A = c.P["la_" + s]; B = c.P["hand_" + s]; t = .55 + .12 * (k // 2)
            C, d, xd, yd, R = _limb_ring(c, A, B, t, .03, .05); top = C + V((0, 0, -R * .2)) + V((0, -1, 0)) * R * .6
            strip("la_" + s, top, V((0, -1, 0)), V((1, 0, 0)), w)
