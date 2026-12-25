"""Headgear: helmets (general's helmet, flat helmet, horned helmets, beast helmets, pheasant crown, mask helmet, soldier helmets).
Canonical options (all optional): color (metal), trim, lining, plume (hex or 'none'), plume_kind (horsehair|brush|spike|flow|fall|goose|none),
plume_len (m), wings (none|up|back), flaps (none|down|up), curtain (bool), crest (none|plate|flame|ridge), visor (bool), size (0.9..1.2).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .hgkit import K, covers, ss, tails
from ..core import hexc


# ------------------------------------------------------------------------------------------------ shared pieces
def arc_path(p0, d0, to, angle, length, n=9, taper_curv=1.0):
    """Constant-curvature path from p0 along d0 turning toward `to` by `angle` radians over `length` metres."""
    d0 = V(d0).normalized(); to = V(to); to = (to - d0 * to.dot(d0)).normalized(); R = length / max(angle, 1e-4); out = []
    for i in range(n + 1):
        th = angle * (i / n) ** taper_curv if taper_curv != 1 else angle * i / n
        out.append(V(p0) + R * (math.sin(th) * d0 + (1 - math.cos(th)) * to))
    return out


def helm_mats(k, o, steel_default=None, trim_default=None):
    c = k.c
    steel = k.m("steel", "steel", o.get("color") or steel_default, 1.5)
    trim = k.m("trim", "trim", o.get("trim") or trim_default, 1.25)
    return steel, trim


def plume(k, o, base, kind=None, color=None, length=None, n=None, side_spread=1.0):
    """Horsehair plumes.  kind: horsehair/fall (rises, falls back), flow (streams back), brush (square vertical brush), spike (short stiff tuft), none."""
    kind = kind or o.get("plume_kind") or "fall"
    col = color if color is not None else o.get("plume", k.c.palette.get("accent", "#8a1a14"))
    if col in (None, False, "none") or kind == "none": return
    L = float(length if length is not None else o.get("plume_len", .22)) * k.sc
    mat = k.m("plume", "plume", col, 1.0)
    n = n or int(o.get("plume_count", {"fall": 9, "horsehair": 9, "flow": 8, "brush": 0, "spike": 5}.get(kind, 7)))
    b = V(base)
    if kind == "brush":
        w = .028; h = L
        for i in range(-2, 3):
            for j in range(-1, 2):
                p = b + V((i * w / 2, j * w * .6, 0)); k.tube([p, p + V((0, 0, h * .5)), p + V((0, 0, h))], [.0075, .0072, .0068], mat, 5)
        return
    rng = np.random.default_rng(11)
    for i in range(n):
        a = (i / max(n - 1, 1) - .5) * 2; ja = a + rng.uniform(-.12, .12)
        pts = []
        for q in range(8):
            s = q / 7
            if kind in ("fall", "horsehair"):
                up = L * .5 * math.sin(math.pi * .5 * min(s * 1.4, 1)); y = L * .75 * s ** 1.3 * (1 + .2 * abs(a)); z = up - L * .85 * s ** 2.4
            elif kind == "flow":
                y = L * s ** 1.15; z = L * (.32 * math.sin(math.pi * .6 * min(s * 1.2, 1)) - .08 * s ** 2.2)
            else:                                                       # spike
                y = L * .18 * s ** 1.5; z = L * s
            x = ja * .02 * (1 - .3 * s) + ja * L * .16 * side_spread * s ** 2
            pts.append(b + V((x, y, z)))
        k.lock(pts, .0105 if kind != "spike" else .008, .0035, .0045, mat, normal=V((1, 0, 0)))
    k.sphere(b + V((0, 0, .004)), .012, k.m("trim", "trim"), 8)


def helm_bowl(k, o, steel, trim, h0=-.012, extra=.0, p=2.3, off=.013, ridge=True, rim=True, lean=0.0, apex_add=.0, sy=1.0, tall=1.0):
    """The skull: shell with a brass-banded rim.  Returns the apex point."""
    ap = k.apex + .008 * k.sc + k.hair + extra + apex_add
    k.dome(k.ellipse_prof(h0, ap, 10, p, off), steel, lean=lean, sy=sy)
    if rim: k.band(h0 + .004, .026, off + .003, .006, trim)
    top = k.top_point(.014 * k.sc + k.hair + extra + apex_add)
    if ridge:                                                          # front-back ridge on the sagittal plane
        path = []
        for q in range(15):
            ang = math.pi * q / 14; ca = math.cos(ang); ry = (k.r_at(0) if ca > 0 else k.r_at(math.pi)) * k.size + off
            kk = max(math.sin(ang), 0) ** (2.0 / p)
            path.append(V((k.hc[0], k.hc[1] - ca * ry, k.hz(h0 + (ap - h0) * kk) + .003)))
        k.tube(path[1:-1], [.0055] * 13, trim, 6)
    return top


def wing_pair(k, o, trim, steel, kind="up"):
    """Wings at the sides of the bowl: kind up = swept up and out like horns of a bird, back = swept back."""
    for sd in (1, -1):
        z0 = k.hz(.018); r0 = k.r_at(sd * 1.5708) * k.size + .02
        base = k.pt(z0, sd * 1.5708, r0)
        if kind == "back":
            path = arc_path(base, V((sd * .8, .5, .35)), V((0, 1, .2)), 1.0, .17 * k.sc, 8)
        else:
            path = arc_path(base, V((sd * .9, -.05, .45)), V((-sd * .3, -.1, 1)), 1.0, .17 * k.sc, 8)
        k.lock(path, .02 * k.sc, .004, .005, trim)
        k.tube(path, [.004] * len(path), trim, 5)


def flaps_pair(k, o, steel, trim, mode="down", length=.075):
    z_top = k.hz(-.012)
    for sd in (1, -1):
        if mode == "up":
            k.flap(sd, k.hz(-.012), k.hz(.052), .95, 1.95, .016, .02, steel, 4, 6, rim=trim)
        else:
            k.flap(sd, z_top, z_top - length * k.sc - .02, .95, 2.0, .018, .028, steel, 6, 6, rim=trim)


def neck_plates(k, o, trim, drop=.19, flare=.05, color=None):
    pl = k.m("plate", "lamellar", color or o.get("color") or "#9a9a9e", 1.1, gray=.25, uv_mul=1.1)
    lea = k.m("leather", "leather", "#7a6a5c")
    return k.curtain(pl, drop * k.sc, flare * k.sc, rim=lea)


def brow_visor(k, steel, trim, h=-.01, out=.032):
    tt = np.linspace(-.9, .9, 15); rows = []
    for e in (0, .012, .024):
        rows.append([k.pt(k.hz(h) - e * .45, t, k.r_at(t) * k.size + .017 + e * 1.3 + (out * (1 - (t / .95) ** 2) if e == .024 else 0)) for t in tt])
    k.b.grid(rows[::-1], k.b.metric(rows[::-1]), k.hw, steel, ref=k.axis_ref())


def crest_front(k, o, trim, kind="plate", h=.08, base_h=.03):
    """Front crest plate / flame crest standing on the brow of the bowl."""
    r = k.r_at(0) * k.size + .015; z0 = k.hz(base_h); hh = h * k.sc
    if kind == "flame":
        for i, (dx, hm) in enumerate(((0, 1.0), (-.017, .72), (.017, .72), (-.032, .45), (.032, .45))):
            p0 = V((dx, k.hc[1] - r + .002 + abs(dx) * .3, z0 + abs(dx) * .6))
            path = [p0 + V((dx * .6 * q / 6, -.004 - .004 * math.sin(q / 6 * math.pi), hh * hm * q / 6)) for q in range(7)]
            path = [V((p.x + (.012 * math.sin(q * 1.3) * (q / 6) * (1 if dx >= 0 else -1)), p.y, p.z)) for q, p in enumerate(path)]
            k.lock(path, .016, .0015, .005, trim)
    elif kind == "plate":
        rows = []
        for q in range(7):
            s_ = q / 6; w = .028 * (1 - s_ ** 2.2) + .003
            rows.append([V((x, k.hc[1] - r - .004 * math.sin(math.pi * s_) - .006 * (1 - s_), z0 + hh * s_)) for x in np.linspace(-w, w, 5)])
        k.b.grid(rows, k.b.metric(rows), k.hw, trim, ref=lambda p: V((k.hc[0], k.hc[1] + .1, p.z)), flip=True)
        k.b.grid([r_[::-1] for r_ in rows], k.b.metric(rows), k.hw, trim, ref=lambda p: V((k.hc[0], k.hc[1] - .3, p.z)), flip=True)


def plaque_ribbons(k, o, trim, h=.03):
    """Brow plaque (disc) and cloth ribbons at the back, for helmets and caps whose author asked for them."""
    if o.get("plaque") in ("disc", "gem", "gold"):
        r0 = k.r_at(0) * k.size + .03; pm = k.m("plaque", "trim", o.get("plaque_color") or o.get("trim"), 1.25)
        k.lathe(V((0, k.hc[1] - r0 + .004, k.hz(h))), V((0, -1, 0)), [(.0005, 0), (.02, 0), (.022, .003), (.016, .007), (.0005, .01)], pm, seg=18)
    nr = int(o.get("ribbons", 0) or 0)
    if nr: tails(k, o, nr, float(o.get("ribbon_len", .3)), o.get("ribbon_color", "#2f5a3a"), h=-.01, w=(.026, .036))


# ------------------------------------------------------------------------------------------------ styles
@style("headgear", "general_helm", doc="General's helmet: iron bowl with a brass rim, ridge, front crest (plate or flame), optional wings, ear or cheek flaps, neck curtain and plume.",
       options={"color": "metal hex", "trim": "hex", "plume": "hex or none", "plume_kind": "fall|flow|brush|spike|none", "plume_len": "m", "wings": "none|up|back", "flaps": "none|down|up",
                "curtain": "bool", "crest": "none|plate|flame", "visor": "bool", "size": "0.9..1.2"})
def general_helm(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o)
    top = helm_bowl(k, o, steel, trim)
    if o.get("visor", True): brow_visor(k, steel, trim)
    crest = o.get("crest", "plate"); wings = o.get("wings", "up"); flaps = o.get("flaps", "down")
    if crest and crest != "none": crest_front(k, o, trim, crest, h=.085 if crest == "plate" else .11)
    if wings and wings != "none": wing_pair(k, o, trim, steel, wings)
    if flaps and flaps != "none": flaps_pair(k, o, steel, trim, flaps)
    if o.get("curtain", True): neck_plates(k, o, trim)
    plaque_ribbons(k, o, trim, .045)
    k.lathe(top + V((0, 0, -.004)), V((0, 0, 1)), [(.017, -.004), (.015, .006), (.008, .012), (.0065, .028), (.009, .033), (.0005, .036)], trim, seg=14)
    plume(k, o, top + V((0, 0, .028)), o.get("plume_kind", "fall"), o.get("plume"), o.get("plume_len", .24))


@style("headgear", "flat_helm", doc="Flat-topped square iron cap with ear guards and straight neck flaps; short plume or brush (Xu Huang, Xiahou Dun).",
       options={"color": "hex", "trim": "hex (rim)", "plume": "hex", "plume_kind": "brush|spike|fall", "plume_len": "m", "flaps": "down|none", "size": ""})
def flat_helm(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#7c828c", "#b0753a")
    ap = k.apex + k.hair + .004 * k.sc
    prof = [(-.012, 1.0, .014), (.02, 1.0, .016), (ap * .5, .99, .017), (ap * .74, .97, .017), (ap * .8, .86, .015), (ap * .82, .5, .011), (ap * .835, .02, .006)]
    k.dome(prof, steel, sx=1.04, sy=1.06)
    k.band(-.004, .028, .017, .007, trim)
    k.band(ap * .72, .012, .0185, .004, trim)
    if o.get("flaps", "down") != "none": flaps_pair(k, o, steel, trim, "down", .055)
    # square neck flaps
    lea = k.m("leather", "leather", "#6a5848")
    rows = []
    for a in range(5):
        kk = a / 4; z = k.hz(-.05) - .12 * kk * k.sc
        rows.append([k.pt(z, t, k.r_at(t) * k.size + .02 + .02 * kk) + V((0, .01 * kk, 0)) for t in np.linspace(2.35, 2 * math.pi - 2.35, 15)])
    rows = rows[::-1]; k.b.grid(rows, k.b.metric(rows), k.hw, steel, ref=k.axis_ref())
    k.tube(rows[0], .004, trim, 5)
    plaque_ribbons(k, o, trim, .03)
    top = k.top_point(0)
    plume(k, o, V((top.x, top.y, k.hz(ap * .835))), o.get("plume_kind", "brush"), o.get("plume", "#a02820"), o.get("plume_len", .14))


@style("headgear", "peaked_cap", doc="Peaked iron cap: pointed bowl with a spike, brow peak and rolled cheek flaps; plain soldier-officer look.",
       options={"color": "hex", "trim": "hex", "plume": "hex or none", "plume_kind": "", "flaps": "down|up|none", "visor": "bool"})
def peaked_cap(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#8a8e96", "#b88a4a")
    ap = k.apex + k.hair + .035 * k.sc
    k.dome(k.ellipse_prof(-.012, ap, 11, 1.55, .013), steel)
    k.band(-.004, .024, .016, .006, trim)
    brow_visor(k, steel, trim, out=.04)
    for sd in (1, -1):                                                   # two ridges front-back at the sides of the peak
        pass
    flaps_pair(k, o, steel, trim, o.get("flaps", "down"), .07)
    top = k.top_point(.032 * k.sc + k.hair)
    k.lathe(top + V((0, 0, -.012)), V((0, 0, 1)), [(.012, 0), (.01, .01), (.006, .028), (.0005, .06 * k.sc)], trim, seg=10)
    if o.get("neck", True):
        pl = k.m("plate", "lamellar", o.get("color") or "#8a8e96", 1.0, gray=.25, uv_mul=1.1)
        k.curtain(pl, .1 * k.sc, .035 * k.sc, rim=k.m("leather", "leather", "#6a5848"))
    plume(k, o, top + V((0, 0, .02)), o.get("plume_kind", "spike"), o.get("plume"), o.get("plume_len", .1))


def _horns(k, o, kind, horn_mat, trim):
    for sd in (1, -1):
        z0 = k.hz(.03); base = k.pt(z0, sd * 1.5708, k.r_at(sd * 1.5708) * k.size + .012)
        if kind == "ram":
            path = arc_path(base, V((sd * .55, .45, .55)), V((-sd * .25, -.4, -.9)), 4.2, .5 * k.sc, 16)
            k.horn(path, .02 * k.sc, .004, horn_mat, 8)
        elif kind == "dragon":
            path = arc_path(base, V((sd * .35, .2, .9)), V((-sd * .15, 1, -.1)), 1.0, .26 * k.sc, 10)
            k.horn(path, .014 * k.sc, .0025, horn_mat, 7)
            for fr, lenb in ((.45, .09), (.7, .07)):
                q = path[int(fr * 10)]; k.horn(arc_path(q, V((sd * .3, -.3, 1)), V((0, 1, 0)), .8, lenb * k.sc, 5), .006, .0015, horn_mat, 5)
        elif kind == "deer":
            path = arc_path(base, V((sd * .3, .0, 1)), V((sd * .4, .5, .0)), 1.1, .26 * k.sc, 9)
            k.horn(path, .011 * k.sc, .0035, horn_mat, 6)
            for fr in (.3, .55, .8):
                q = path[int(fr * 9)]; k.horn(arc_path(q, V((sd * .3, -.5, .8)), V((0, 0, 1)), .5, .1 * k.sc, 4), .006, .0015, horn_mat, 5)
        else:                                                           # ox: out, then up, tips forward
            path = arc_path(base, V((sd * 1, -.05, .25)), V((0, -.25, 1)), 1.75, .36 * k.sc, 12)
            k.horn(path, .024 * k.sc, .004, horn_mat, 8)
            k.lathe(base + V((sd * -.004, 0, 0)), V((sd, 0, .25)), [(.026 * k.sc, 0), (.028 * k.sc, .01), (.024 * k.sc, .02)], trim, seg=10)


@style("headgear", "horned_helm", doc="Horned helmet: iron bowl with a pair of horns (ox, ram, dragon or deer), brow plate, cheek flaps and optional plume.",
       options={"horn": "ox|ram|dragon|deer", "color": "hex", "trim": "hex", "horn_color": "bone|dark|hex", "plume": "hex or none", "flaps": "down|up|none", "curtain": "bool"})
def horned_helm(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#4a4c52", "#b88a4a")
    hc_ = o.get("horn_color", "bone")
    horn = k.m("horn", "horn_dark" if hc_ == "dark" else "bone_horn", None if hc_ in ("bone", "dark") else hc_)
    top = helm_bowl(k, o, steel, trim, ridge=False)
    brow_visor(k, steel, trim)
    _horns(k, o, o.get("horn", "ox"), horn, trim)
    if o.get("flaps", "down") != "none": flaps_pair(k, o, steel, trim, o.get("flaps", "down"), .06)
    if o.get("curtain", True): neck_plates(k, o, trim, .14, .035)
    crest_front(k, o, trim, o.get("crest", "plate"), h=.05)
    if o.get("plume", "none") not in ("none", None, False): plume(k, o, top + V((0, 0, .004)), o.get("plume_kind", "flow"), o["plume"], o.get("plume_len", .22))


@style("headgear", "tiger_helm", doc="Beast helmet: tiger (default), lion or wolf head; brow plate with the wang mark, ears, open-jaw cheek guards with fangs.",
       options={"beast": "tiger|lion|wolf", "color": "base hex", "trim": "gold hex", "ears": "2", "jaws": "bool", "plume": "hex or none"})
def tiger_helm(c, o):
    k = K(c, o); beast = o.get("beast", "tiger")
    steel = k.m("steel", "steel", o.get("color") or o.get("base") or "#2a2623", 1.0)
    trim = k.m("trim", "trim", o.get("trim") or o.get("metal") or ("#b89b4e" if beast != "wolf" else "#9aa0a8"))
    fur = k.m("fur", {"tiger": "fur_tiger", "lion": "fur_leopard", "wolf": "fur_wolf"}[beast])
    ap = k.apex + k.hair + .02 * k.sc
    k.dome(k.ellipse_prof(-.014, ap, 10, 2.2, .016), steel)
    # brow plate (gold) on the forehead: follows the dome, front sector only
    rows = []; h0 = -.014
    for e in range(7):
        hh = h0 + (ap - h0) * .86 * e / 6; kk = (hh - h0) / (ap - h0); sc_ = math.sqrt(max(1 - kk ** 2.2, 0))
        rows.append([k.pt(k.hz(hh), t, k.r_at(t) * k.size * sc_ + .016 + .009 + .004 * math.sin(math.pi * e / 6)) for t in np.linspace(-1.0 + .12 * e / 6, 1.0 - .12 * e / 6, 13)])
    k.b.grid(rows, k.b.metric(rows), k.hw, trim, ref=k.axis_ref())
    k.band(-.004, .028, .02, .006, trim)
    # wang mark (three bars and the stem), brow ridges
    def ry(hh):
        kk = (hh - h0) / (ap - h0); return k.hc[1] - (k.r_at(0) * k.size * math.sqrt(max(1 - kk ** 2.2, 0)) + .016 + .009 + .004 * math.sin(math.pi * (hh - h0) / ((ap - h0) * .86) * 1.0)) - .003
    if beast == "tiger":
        for q, hh in enumerate((.052, .038, .024)):
            w = .018 - .004 * (q == 1) + .004 * (q == 2)
            k.tube([V((-w, ry(hh), k.hz(hh))), V((0, ry(hh) - .002, k.hz(hh))), V((w, ry(hh), k.hz(hh)))], .0032, steel, 5)
        k.tube([V((0, ry(.056) - .002, k.hz(.056))), V((0, ry(.04) - .002, k.hz(.04))), V((0, ry(.022) - .002, k.hz(.022)))], .0032, steel, 5)
    for sd in (1, -1):                                                  # brow ridges over the eyes
        k.tube([k.pt(k.hz(.004), sd * t, k.r_at(sd * t) * k.size + .03 - .004 * t) for t in (.18, .38, .6, .82)], [.0075, .0085, .0075, .005], trim, 6)
    # ears
    for sd in (1, -1):
        if beast == "wolf":
            b0 = k.pt(k.hz(.05), sd * .95, k.r_at(sd * .95) * k.size + .02); path = [b0, b0 + V((sd * .01, .004, .045 * k.sc)), b0 + V((sd * .018, .012, .09 * k.sc))]
            k.horn(path, .026 * k.sc, .002, steel, 6, flat=(1, .5))
        else:
            b0 = k.pt(k.hz(.06), sd * .78, k.r_at(sd * .78) * k.size + .018)
            k.lathe(b0, V((sd * .45, -.1, 1)), [(.0005, -.004), (.03 * k.sc, 0), (.026 * k.sc, .016), (.014 * k.sc, .032), (.0005, .038)], trim if beast == "tiger" else fur, seg=14, sx=1.0)
            k.lathe(b0 + V((sd * .004, -.006, .008)), V((sd * .45, -.1, 1)), [(.0005, 0), (.017 * k.sc, .004), (.012 * k.sc, .02), (.0005, .028)], steel, seg=10)
    if beast == "lion":                                                 # mane: locks around the bowl
        for q in range(15):
            t = -2.5 + 5.0 * q / 14 + (math.pi if False else 0); b0 = k.pt(k.hz(.03), t, k.r_at(t) * k.size + .03)
            path = arc_path(b0, V((math.sin(t) * .5, -math.cos(t) * .5, .85)), V((math.sin(t), -math.cos(t), -.2)), 1.1, .15 * k.sc, 6)
            k.lock(path, .024, .004, .007, fur if q % 2 else trim, normal=V((math.cos(t), math.sin(t), 0)))
    # open-jaw cheek guards with fangs
    if o.get("jaws", True):
        for sd in (1, -1):
            rows = k.flap(sd, k.hz(-.012), k.hz(-.012) - .11 * k.sc, .55, 1.95, .02, .03, trim, 6, 7, rim=steel)
            for q, t in enumerate((.8, 1.1, 1.4)):                      # teeth along the lower edge
                pb = rows[-1][int(q * 2 + 1)]
                k.lathe(pb, V((0, -.2, -1)), [(.007, 0), (.006, .008), (.0005, .028 * k.sc)], k.m("tooth", "bone_horn"), seg=6)
    pl = k.m("plate", "lamellar", "#3a3a40", 1.0, gray=.25, uv_mul=1.1)
    k.curtain(pl, .13 * k.sc, .04 * k.sc, rim=k.m("leather", "leather", "#6a5848"))
    if o.get("plume", "none") not in ("none", None, False): plume(k, o, k.top_point(.012) + V((0, 0, .004)), "flow", o["plume"], .22)


@style("headgear", "pheasant_crown", doc="Three-prong purple-gold hair crown (topknot through it) with two long banded pheasant-tail feathers arching up and curling forward (Lu Bu).",
       options={"metal": "hex", "base": "hex (cap)", "cords": "hex", "feather": "hex", "count": "feathers (2)", "length": "m (1.2)", "curl": "forward|back|out", "kind": "pheasant|crane"})
def pheasant_crown(c, o):
    k = K(c, o)
    gold = k.m("metal", "trim", o.get("metal") or o.get("color"))
    base = k.m("base", "satin", o.get("base", "#4a2468"))
    cord = k.m("cord", "rope_red", o.get("cords"), 1.0) if o.get("cords") else k.m("cord", "rope_red")
    hair = k.hair_mat(o.get("hair", "#14100f"))
    top, ax = k.topknot(hair, .5, 1.0)
    # small cap band over the brow
    k.band(.0, .032, .015, .006, base)
    k.band(.0, .008, .019, .004, gold)
    # crown: central cup on the knot with three prongs
    k.lathe(top + ax * .016, ax, [(.040, 0), (.044, .014), (.040, .03), (.034, .042), (.038, .05)], gold, seg=24)
    k.lathe(top + ax * .012, ax, [(.036, 0), (.038, .02), (.034, .042)], base, seg=24)
    for q, a in enumerate((-.9, 0, .9)):
        u = V((math.sin(a) * 1, -math.cos(a) * .4, 0)); u = (u - ax * u.dot(ax)).normalized(); bb = top + ax * .05 + u * .03
        path = [bb, bb + ax * .035 + u * .012, bb + ax * .07 + u * .018 * (1 if q != 1 else 0)]
        k.lock(path, .016 if q == 1 else .012, .002, .004, gold, normal=V((1, 0, 0)))
    for sd in (1, -1):
        k.tube([top + ax * .04 + V((sd * .035, 0, 0)), top + V((sd * .06, .03, -.03)), k.pt(k.hz(.01), sd * 1.75, k.r_at(1.75) * k.size + .018)], .004, cord, 5)
    # feathers
    n = int(o.get("count", 2)); L = float(o.get("length", 1.0)) * k.sc
    fm = k.m("feather", "feather_pheasant", o.get("feather") if o.get("feather") else None) if o.get("kind", "pheasant") == "pheasant" else k.m("feather", "feather_crane", o.get("feather"))
    curl = o.get("curl", "forward"); fy = -1 if curl == "forward" else (1 if curl == "back" else 0)
    for i in range(n):
        sd = (1 if i % 2 == 0 else -1) * (1 + .2 * (i // 2)); sdn = 1 if sd > 0 else -1
        bb = top + ax * .06 + V((sdn * .012, 0, 0)); th = 1.55; R = L / th; path = []
        for q in range(14):
            a = th * q / 13
            path.append(bb + V((sd * .16 * (q / 13) ** 1.4, fy * R * (1 - math.cos(a)) * (1 if curl != "out" else .2), R * math.sin(a))))
        k.feather(path, .36 * L * .5, fm, "pheasant", plane=(0, 1, 0) if curl == "out" else (1, 0, 0))
        k.tube(path[:3], .005, gold, 5)


@style("headgear", "mask_helm", doc="Helmet with a face guard (menpo): iron bowl, cheek guards and a full face mask with eye slits and moustache lines, neck curtain.",
       options={"color": "hex", "trim": "hex", "mask": "iron|gold|bronze", "plume": "hex or none", "curtain": "bool", "crest": "none|plate|flame"})
def mask_helm(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#5d6068", "#b0803a")
    top = helm_bowl(k, o, steel, trim, ridge=True)
    mm = o.get("mask", "iron"); mask = k.m("mask", "bronze_hammered" if mm == "bronze" else ("trim" if mm == "gold" else "steel"), None)
    # face mask: brow -> chin, with an eye slit
    eye = k.eye; zs_up = np.linspace(eye + .03 * k.sc, eye + .013 * k.sc, 3); zs_lo = np.linspace(eye - .013 * k.sc, eye - .105 * k.sc, 8)
    tt = np.linspace(-1.12, 1.12, 21)
    for zs, ref_ in ((zs_up, 1), (zs_lo, 0)):
        rows = []
        for z in zs:
            row = []
            for t in tt:
                r = max(c.R_head(z, t), k.r_at(t) * .8) + .011 + .006 * (abs(t) > 1.0)
                if z < eye - .06 * k.sc: r = max(r - .012, c.R_head(z, t) + .008)
                row.append(k.pt(z, t, r))
            rows.append(row)
        k.b.grid(rows, k.b.metric(rows), k.hw, mask, ref=k.axis_ref())
    rows = []
    # nose gap and moustache: tubes
    for sd in (1, -1):
        pts = [k.pt(eye - .052 * k.sc + .006 * q, sd * (.22 + .17 * q), max(c.R_head(eye - .052 * k.sc, sd * (.22 + .17 * q)), .08) + .017) for q in range(5)]
        k.tube(pts, .004, trim, 5)
    flaps_pair(k, o, steel, trim, "down", .02)
    if o.get("curtain", True): neck_plates(k, o, trim, .14, .04)
    if o.get("crest", "flame") != "none": crest_front(k, o, trim, o.get("crest", "flame"), h=.07)
    plume(k, o, top + V((0, 0, .004)), o.get("plume_kind", "fall"), o.get("plume", "#8a1a14"), o.get("plume_len", .2))


# soldier helmets ---------------------------------------------------------------------------------------
def _tassel(k, o, p, color):
    mat = k.m("tassel", "tassel", color)
    k.sphere(p, .013, k.m("trim", "trim"), 8)
    for i in range(7):
        a = i / 7 * 6.28; q = V((math.cos(a) * .006, math.sin(a) * .006, 0))
        k.tube([p + q, p + q * 2 + V((0, .01, .03)), p + q * 3 + V((0, .022, .0)), p + q * 3 + V((0, .026, -.05))], [.004, .005, .005, .0015], mat, 4)


@style("headgear", "soldier_cone", doc="Soldier helmet: conical iron cap with a rim, short spike and a red tassel on top.",
       options={"color": "hex", "tassel": "hex or none", "flaps": "bool"})
def soldier_cone(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#8c9096", "#8a6a3a")
    ap = k.apex + k.hair + .06 * k.sc
    k.dome(k.ellipse_prof(-.012, ap, 9, 1.35, .012), steel)
    k.band(-.004, .024, .014, .005, trim)
    top = k.top_point(.06 * k.sc + k.hair)
    k.lathe(top + V((0, 0, -.006)), V((0, 0, 1)), [(.011, 0), (.008, .006), (.0045, .02), (.0005, .034 * k.sc)], trim, seg=10)
    if o.get("flaps", False): flaps_pair(k, o, steel, trim, "down", .05)
    if o.get("tassel", "#a8221a") not in ("none", None, False): _tassel(k, o, top + V((0, 0, .012)), o.get("tassel", "#a8221a"))


@style("headgear", "soldier_round", doc="Soldier helmet: round iron kettle cap with a brim ring, brow peak and a nape guard of leather.",
       options={"color": "hex", "tassel": "hex or none"})
def soldier_round(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#8a8e96", "#8a6a3a")
    top = helm_bowl(k, o, steel, trim, p=2.0, ridge=False, off=.012)
    brow_visor(k, steel, trim, out=.02)
    lea = k.m("leather", "leather", "#6a5848")
    k.curtain(lea, .06 * k.sc, .02 * k.sc, t_open=1.2, rows=3)
    k.lathe(top + V((0, 0, -.006)), V((0, 0, 1)), [(.011, 0), (.01, .005), (.0005, .014)], trim, seg=10)
    if o.get("tassel", "none") not in ("none", None, False): _tassel(k, o, top + V((0, 0, .012)), o["tassel"])


@style("headgear", "soldier_brim", doc="Soldier helmet: broad-brimmed iron hat (kettle hat) with a low crown, chin strap.",
       options={"color": "hex", "brim": "m extra width"})
def soldier_brim(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#7e828a", "#8a6a3a")
    ap = k.apex + k.hair + .016 * k.sc
    k.dome(k.ellipse_prof(.0, ap, 9, 2.0, .014), steel)
    bw = float(o.get("brim", .06)) * k.sc
    rows = []
    for e, dz in ((0, -.012), (.3, -.018), (.7, -.03), (1.0, -.042)):
        rows.append([k.pt(k.hz(.0) + dz * k.sc, t, k.r_at(t) * k.size + .014 + e * bw * (1.15 if abs(t) > 1.5 else 1.0)) for t in np.linspace(-math.pi, math.pi, 41)])
    k.b.grid(rows, k.b.metric(rows), k.hw, steel, ref=lambda p: V((k.hc[0], k.hc[1], p.z + .3)))
    k.b.grid(rows[::-1], k.b.metric(rows), k.hw, steel, ref=lambda p: V((k.hc[0], k.hc[1], p.z - .3)))
    k.tube(rows[-1], .0035, trim, 6)
    k.lathe(k.top_point(.0), V((0, 0, 1)), [(.012, 0), (.009, .008), (.0005, .014)], trim, seg=10)
    lea = k.m("leather", "leather", "#5a4838")
    for sd in (1, -1): k.tube([k.pt(k.hz(-.01), sd * 1.5, k.r_at(1.5) * k.size + .03), k.pt(k.hz(-.07), sd * 1.5, k.r_at(1.5) * k.size + .025), k.pt(k.hz(-.14), sd * .5, k.r_at(.5) * k.size + .016)], .0025, lea, 4)


@style("headgear", "soldier_tassel", doc="Soldier helmet: rounded iron cap with a nape guard, cheek flaps and a big red tassel hanging from a spike.",
       options={"color": "hex", "tassel": "hex"})
def soldier_tassel(c, o):
    k = K(c, o); steel, trim = helm_mats(k, o, "#7a7e86", "#a07838")
    top = helm_bowl(k, o, steel, trim, p=2.1, ridge=True)
    flaps_pair(k, o, steel, trim, "down", .06)
    lea = k.m("leather", "leather", "#6a5848"); k.curtain(lea, .09 * k.sc, .025 * k.sc, rows=4)
    k.lathe(top + V((0, 0, -.004)), V((0, 0, 1)), [(.012, 0), (.01, .006), (.005, .02), (.0005, .036)], trim, seg=10)
    _tassel(k, o, top + V((0, 0, .03)), o.get("tassel", "#a8221a"))


covers({"general_helm": "full", "flat_helm": "full", "peaked_cap": "full", "horned_helm": "full", "tiger_helm": "full", "pheasant_crown": "cap", "mask_helm": "full",
        "soldier_cone": "full", "soldier_round": "full", "soldier_brim": "full", "soldier_tassel": "full"}, owns=("pheasant_crown",))
