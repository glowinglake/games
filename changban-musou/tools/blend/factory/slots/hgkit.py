"""Headgear kit (owner: headgear).  Shared by headgear_helmets.py, headgear_hats.py, headgear_women.py.  Runs inside Blender.

    k = K(c, o)                         # head fit: brow ring radii by ray cast, apex, hair clearance, head weights
    k.pt(z, t, r)                       point at height z, angle t (0 = front, + toward the wearer's left), radius r from the skull axis
    k.dome(prof, mat, ...)              shell from a profile [(h, scale, off)]  (h above the brow line in metres of a male head)
    k.horn / k.lock / k.feather / k.beads / k.flap / k.curtain / k.pin ...   ornaments
    k.m(name, preset, color, ...)       material `head_<name>` (tint only when a color is given)

Every point is skinned 100 % to `head` unless a weight function is given (curtains and hoods blend into `neck`).
COVERS: what the hair slot builds under a style: 'full' (all hair hidden), 'cap' (hair cap, topknot and back hair stay free), 'none' (bare headgear).
"""
import math
import numpy as np
from mathutils import Vector as V
from ..core import hexc, IDX
from ..geo import smooth2, ss

COVERS = {}
WORDS = {"gold": None, "steel": None, "jade": None, "silver": "#d6dce6", "bronze": "#b0793a", "iron": "#7a7e86", "black": "#1a1a1e", "white": "#f2f0ea", "red": "#a8221a", "blue": "#1c3f7a", "green": "#2f6b4f", "purple": "#5a2a7a", "brown": "#6a4a2e"}   # None = the preset colour


def covers(d, owns=()):
    """Publishes the hair cover class of styles to slots/hair.py (import order does not matter).  `owns`: styles that build their own topknot (hair.OWNS_KNOT)."""
    COVERS.update(d)
    try:
        from . import hair
        cv = getattr(hair, "COVERS", None)
        if cv is None:
            cv = {}; hair.COVERS = cv
        cv.update(d)
        ok = getattr(hair, "OWNS_KNOT", None)
        if ok is None:
            ok = set(); hair.OWNS_KNOT = ok
        ok.update(owns)
    except Exception as e:                                           # the hair module may not exist yet
        print("WARN headgear: hair.COVERS not updated:", e)


def _num(v, d=None):
    try: return float(v)
    except Exception: return d


def norm(o):
    """Normalises the free-form words of the hero authors (appearance.headgear) into the canonical options; idempotent, edits `o` in place and returns it."""
    if o.get("_norm"): return o
    o["_norm"] = True
    def dget(key):
        v = o.get(key); return v if isinstance(v, dict) else None
    # plume / plumes / feathers / tails / ribbons / pendants / gems / bells / crown / silk_tail / plaque given as dicts or words
    p = dget("plume")
    if p:
        o["plume"] = p.get("color", "#a02820")
        if "length" in p: o["plume_len"] = _num(p["length"], .2)
        o["plume_kind"] = {"stiff_up": "spike", "flow": "flow", "back": "flow"}.get(str(p.get("pose", "")), o.get("plume_kind", "fall"))
    for key in ("feathers", "plumes"):
        p = dget(key)
        if p:
            if key == "feathers":
                o["count"] = int(p.get("count", 2)); o["length"] = _num(p.get("length"), 1.0); o["curl"] = p.get("curl", "forward"); o["feather"] = p.get("band") or p.get("color")
                o["kind"] = "crane" if "goose" in str(p.get("style", "")) else "pheasant"
            else:
                o["plumes"] = int(p.get("count", 5)); o["plume_color"] = p.get("color"); o["plume_len"] = _num(p.get("height"), .2)
                if str(p.get("kind", "")).startswith("goose"): o["plume_kind_feather"] = "crane"
    for key, (n_, l_, c_) in {"tails": ("tails", "tail_len", "tail_color"), "ribbons": ("ribbons", "ribbon_len", "ribbon_color"), "pendants": ("pendants", None, "pendant_color")}.items():
        p = dget(key)
        if p:
            o[n_] = int(p.get("count", 2))
            if l_ and "length" in p: o[l_] = _num(p["length"], .5)
            if p.get("color"): o[c_] = p["color"]
            if p.get("swallow"): o["swallow"] = True
    if isinstance(o.get("ribbon_length"), (int, float)): o["ribbon_len"] = float(o["ribbon_length"])
    p = dget("gems")
    if p: o["gems"] = int(p.get("count", 5)); o["gem_color"] = p.get("color")
    p = dget("bells")
    if p: o["bells"] = int(p.get("count", 3))
    p = dget("plaque")
    if p: o["plaque_color"] = p.get("color"); o["plaque"] = "disc" if "disc" in str(p.get("shape", "disc")) else "gem"
    elif isinstance(o.get("plaque"), str) and o["plaque"].startswith("gold"): o["plaque"] = o.get("plaque") if o.get("plaque") in ("gold",) else "gold"
    p = dget("crown")
    if p: o["crown"] = True; o["crown_metal"] = p.get("metal"); o["crown_trim"] = p.get("trim")
    p = dget("silk_tail")
    if p: o["silk"] = p.get("color", "#b32030"); o["silk_len"] = _num(p.get("length"), .45)
    if o.get("feathers") is False: o.pop("feathers")
    # words
    if o.get("ear_flaps") in ("folded_up", "up"): o["flaps"] = "up"
    elif o.get("ear_flaps") in ("down", "folded_down"): o["flaps"] = "down"
    elif o.get("ear_guards") is True: o["flaps"] = o.get("flaps", "down")
    if str(o.get("worn", "")) == "pushed_back": o["worn"] = "back"
    if o.get("rim") and not o.get("trim"): o["trim"] = o["rim"]
    if o.get("front_plate"): o["plate"] = o["front_plate"]
    if o.get("comb") == "peach_blossom": o["comb"] = "peach"
    if o.get("brow_band") in ("none", None): o["brow_band"] = "none"
    if isinstance(o.get("tail"), str):
        o["tail"] = {"one_short_back": "short", "flying_back": "flying", "flying": "flying", "long": "long", "none": "none", "short": "short"}.get(o["tail"], "flying")
        if "knot" not in o: o["knot"] = "back"
    if o.get("shape") and "slanted" in str(o["shape"]): o.setdefault("slant", .45); o.setdefault("height", .15)
    if isinstance(o.get("pin"), str) and o["pin"] not in ("jade", "gold", "none") and str(o["pin"]).startswith("#"): o["pin"] = "gold"
    # sizes written in metres by the authors
    sz = _num(o.get("size"))
    if sz is not None and sz < .5 and o.get("style") in ("guan_crown", "official_crown", "gold_crown", None): o["size"] = max(.85, min(1.5, sz / .09))
    if o.get("style") in ("guan_crown", "zhou_yu_crown"):
        ph = _num(o.get("plate_height"))
        if ph is not None: o["plate_height"] = max(.03, min(.11, ph))
    h = _num(o.get("height"))
    if h is not None and o.get("style") in ("official_crown", "han_official_crown"): o["height"] = max(.06, min(.16, h * .55))
    if o.get("metal") and not o.get("color") and o.get("style") in ("general_helm", "flat_helm", "peaked_cap", "horned_helm", "mask_helm", "flat_cap", "soldier_cone", "soldier_round", "soldier_brim", "soldier_tassel"):
        o["color"] = o["metal"]
    return o


class K:
    def __init__(s, c, o=None):
        o = norm(o if o is not None else {})
        s.c = c; s.b = c.b; s.o = o; s.hc = c.head_c; s.rng = np.random.default_rng(7)
        s.hw = lambda p, *_: c.one("head")
        s.eye = c.eye_z; s.top = c.head_top; s.u = s.top - s.eye
        s.sc = s.u / 0.135                                               # head scale against the reference male
        s.zb = s.eye + .40 * s.u                                         # brow line
        s.n = 40; s.tt = np.linspace(-math.pi, math.pi, s.n + 1)
        rb = np.array([c.R_head(s.zb, t) for t in s.tt[:-1]])
        rb = np.clip(rb, .08 * s.sc, .125 * s.sc)
        rb = smooth2(np.repeat(rb[None], 3, 0), 3)[1]
        s.rb = np.append(rb, rb[0])
        ht = c.shared.get("hair_top", 0) or 0
        if ht > 1: ht = ht - c.head_top                                  # an absolute height was published
        s.hair = float(min(max(ht, 0), .12))                             # hair volume above the skull
        s.size = float(o.get("size", 1.0))
        s.apex = (s.top - s.zb) + .006 * s.sc                           # skull apex above the brow line (h units)
        s.back = c.rng.random() * 0

    # ------------------------------------------------------------------ materials
    def m(s, name, preset=None, color=None, k=1.0, **kw):
        c = s.c
        tint = None
        if color:
            col = c.color(color, color) if isinstance(color, str) else color
            if isinstance(col, str) and not col.startswith("#"): col = WORDS.get(col.lower())      # words of the authors: gold, silver, bronze ...
            if col:
                try: tint = hexc(col, k)
                except Exception: tint = None
        return c.use("head_" + name, preset or name, tint=tint, **kw)

    def metal(s, name, color=None, preset="steel", k=1.0, **kw):
        c = s.c
        return s.m(name, preset, color, k, **kw)

    # ------------------------------------------------------------------ geometry helpers
    def r_at(s, t):
        return float(np.interp(t, s.tt, s.rb))

    def pt(s, z, t, r):
        return V((s.hc[0] + math.sin(t) * r, s.hc[1] - math.cos(t) * r, z))

    def hz(s, h):                                                        # height above the brow line (male metres) -> z
        return s.zb + h * s.sc

    def axis_ref(s):
        return lambda p: V((s.hc[0], s.hc[1], p.z))

    def top_point(s, up=0.0):
        """Skull apex (ray cast) plus `up`."""
        c = s.c
        h = c.T_head.ray_cast(V((s.hc[0], s.hc[1] + .02, s.top + .3)), V((0, 0, -1)), .6)[0]
        z = h.z if h else s.top
        return V((s.hc[0], s.hc[1] + .02, z + up))

    def dome(s, prof, mat, t0=-math.pi, t1=math.pi, n=None, lean=0.0, sx=1.0, sy=1.0, ref=None, weight=None, uvs=1.0, flip=False, sq=2.0, double=False, ztilt=0.0):
        """Shell around the skull. prof = [(h, sc, off)]: z = zb + h*sc_head, radius = rb(t)*sc*size + off (m)."""
        n = n or int(s.n * (t1 - t0) / (2 * math.pi)) + 1
        tt = np.linspace(t0, t1, n + 1); rows = []
        for h, sc, off in prof:
            row = []
            for t in tt:
                f = 1.0 if sq == 2.0 else (abs(math.cos(t)) ** sq + abs(math.sin(t)) ** sq) ** (-1.0 / sq) / (2 ** (.5 - 1.0 / sq))        # superellipse: sq 2 round, 4 squarish
                r = (s.r_at(t) * sc * s.size) * f + off
                p = s.pt(s.hz(h), t, r)
                p.x = s.hc[0] + (p.x - s.hc[0]) * sx; p.y = s.hc[1] + (p.y - s.hc[1]) * sy - lean * h
                if ztilt: p.z += ztilt * (p.y - s.hc[1]) * max(h, 0) / max(prof[-1][0], 1e-3)
                row.append(p)
            rows.append(row)
        s.b.grid(rows, s.b.metric(rows, uvs, uvs), weight or s.hw, mat, ref=ref or s.axis_ref(), flip=flip)
        if double:                                                       # thin shells (hats with brims): also the inside face
            s.b.grid([r[:] for r in rows], s.b.metric(rows, uvs, uvs), weight or s.hw, mat, ref=lambda p: V((s.hc[0] + 2 * (p.x - s.hc[0]), s.hc[1] + 2 * (p.y - s.hc[1]), p.z)))   # normals toward the axis
        return rows

    def ellipse_prof(s, h0, h1, n=9, p=2.2, off=0.0, base=1.0, tall=1.0):
        """Dome profile from h0 (rim) to the apex h1: scale falls as sqrt(1-k^p)."""
        out = []
        for i in range(n + 1):
            k = i / n; sc = base * math.sqrt(max(1 - k ** p, 0)) if i < n else 0.02
            out.append((h0 + (h1 - h0) * k * tall, sc, off))
        return out

    def ring(s, h, off, scale=1.0, t0=-math.pi, t1=math.pi, n=None):
        n = n or int(s.n * (t1 - t0) / (2 * math.pi)) + 1
        return [s.pt(s.hz(h), t, s.r_at(t) * scale * s.size + off) for t in np.linspace(t0, t1, n + 1)]

    def band(s, h, hh, off, thick, mat, t0=-math.pi, t1=math.pi, weight=None, lean=0.0, belly=0.0):
        """Vertical strip (headband, brim ring): centre height h, height hh, standing off the skull by `off`, `thick` deep."""
        rows = []
        for dz, e in ((-hh / 2, 0), (-hh / 2, thick * .6), (-hh / 2 + hh * .08, thick), (hh / 2 - hh * .08, thick), (hh / 2, thick * .6), (hh / 2, 0)):
            r = s.ring(h + dz / s.sc, off + e + belly * (1 - abs(dz) / hh * 2) * 0, 1.0, t0, t1)
            rows.append([V((p.x, p.y - lean * (h + dz / s.sc), p.z)) for p in r])
        s.b.grid(rows, s.b.metric(rows), weight or s.hw, mat, ref=s.axis_ref())
        return rows

    def lathe(s, centre, axis, prof, mat, xd=(1, 0, 0), seg=14, weight=None, sx=1.0):
        s.b.lathe(prof, V(centre), V(axis), V(xd), mat, weight or s.hw, seg, sx=sx)

    def tube(s, path, rad, mat, seg=6, weight=None, flat=(1, 1), up=None):
        s.b.tube([V(p) for p in path], rad, mat, weight or s.hw, seg, flat=flat, up=up)

    def sphere(s, p, r, mat, seg=8, sx=1.0, weight=None, rings=None):
        r_ = r
        prof = [(.01 * r_, -r_)] + [(r_ * math.sin(a), r_ * -math.cos(a)) for a in np.linspace(.3, math.pi - .3, 5)] + [(.01 * r_, r_)]
        s.b.lathe(prof, V(p), V((0, 0, 1)), V((1, 0, 0)), mat, weight or s.hw, seg, sx=sx)

    # ------------------------------------------------------------------ ornaments
    def horn(s, path, r0, r1, mat, seg=8, weight=None, flat=(1, 1)):
        n = len(path); rad = [r0 + (r1 - r0) * (i / (n - 1)) ** 1.1 for i in range(n)]
        rad[-1] = max(rad[-1], .0006)
        s.b.tube([V(p) for p in path], rad, mat, weight or s.hw, seg, flat=flat)

    def lock(s, path, w0, w1, thick, mat, weight=None, normal=None):
        """Flat tapered lock (horsehair tuft, flame, banner strip): lens section along `path`; width w0 at the root, w1 at the tip."""
        path = [V(p) for p in path]; n = len(path); secs = []
        for i in range(n):
            k = i / (n - 1); w = w0 + (w1 - w0) * k; t = thick * (1 - .6 * k)
            secs.append([(-w, 0), (0, t), (w, 0), (0, -t), (-w, 0)])
        if normal is None:                                              # width in the plane of an XZ curve: perpendicular to the tangent, no Y part
            up = [V((0, 1, 0)).cross((path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()) for i in range(n)]
        else: up = [V(normal)] * n
        s.b.sweep(path, secs, mat, weight or s.hw, up=up, ref=lambda p: min(path, key=lambda q: (q - V(p)).length_squared))

    def feather(s, path, wid, mat, kind="pheasant", plane=(1, 0, 0), weight=None, flip=False):
        """Feather card along `path` (a ribbon in the plane whose normal is `plane`), UV1 mapped to the feather texture."""
        path = [V(p) for p in path]; n = len(path); pl = V(plane); rows = []; uv1 = []; uv = []
        for i, p in enumerate(path):
            a = path[max(i - 1, 0)]; b_ = path[min(i + 1, n - 1)]; t = (b_ - a).normalized()
            sd = t.cross(pl).normalized(); k = i / (n - 1)
            rows.append([p - sd * wid / 2, p, p + sd * wid / 2])
            if kind == "crane":                                          # the card runs on the diagonal: (0.10, 0.06) -> (0.93, 0.92)
                cx = .10 + .83 * k; cy = .06 + .86 * k
                uv1.append([(cx + .12, cy - .12), (cx, cy), (cx - .12, cy + .12)])
            else:
                uv1.append([(0.0, k), (.5, k), (1.0, k)])
            uv.append([(0, k * .3), (wid / 2, k * .3), (wid, k * .3)])
        s.b.grid(rows, uv, weight or s.hw, mat, uv1=uv1, flip=flip)
        # back face (the card is seen from both sides: the shader is single sided)
        s.b.grid([r[::-1] for r in rows], uv, weight or s.hw, mat, uv1=[r[::-1] for r in uv1], flip=flip)

    def beads(s, points, r, mat, seg=6):
        for p in points: s.sphere(p, r, mat, seg)

    def flap(s, side, z_top, z_bot, t0, t1, off, flare, mat, nr=6, nc=7, weight=None, rim=None, leather=None):
        """Cheek / ear flap hugging the skull side: angles t0..t1 from the front, heights z_top..z_bot (absolute), bottom edge flares out."""
        c = s.c; rows = []
        for i in range(nr + 1):
            k = i / nr; z = z_top + (z_bot - z_top) * k; row = []
            for j in range(nc + 1):
                t = (t0 + (t1 - t0) * j / nc) * side
                r = max(c.R_head(z, t), s.r_at(t) * .78) + off + flare * k ** 1.6
                row.append(s.pt(z, t, r))
            rows.append(row)
        s.b.grid(rows, s.b.metric(rows), weight or s.hw, mat, ref=s.axis_ref())
        if rim:
            s.tube(rows[-1], .0035, rim, 5, weight)
            s.tube([r[-1] for r in rows], .003, rim, 5, weight); s.tube([r[0] for r in rows], .003, rim, 5, weight)
        return rows

    def curtain(s, mat, drop, flare, t_open=.86, rows=7, rim=None, z0=None, back_only=True, dirt_up=None):
        """Neck curtain (lamellar plates) hanging from the helmet rim round the back and sides; blends head -> neck weights."""
        c = s.c; z0 = z0 if z0 is not None else s.hz(-.04); cur = []
        cw = lambda p, *_: (lambda k: c.one("head") * (1 - k) + c.one("neck") * k)(.35 * (1 - min(max((V(p).z - s.zb + .22) / .16, 0), 1)))
        for a in range(rows):
            k = a / (rows - 1); z = z0 - drop * k
            row = []
            for t in np.linspace(t_open, 2 * math.pi - t_open, 25):
                tt = t if t <= math.pi else t - 2 * math.pi
                r = s.r_at(t if t < math.pi else t - 2 * math.pi) * s.size + .014 + flare * k ** 1.3 + (.006 if t < 1.4 or t > 2 * math.pi - 1.4 else 0)
                p = s.pt(z, t, r); p.y += .012 * k
                row.append(p)
            cur.append(row)
        cur = cur[::-1]; s.b.grid(cur, s.b.metric(cur), cw, mat)
        if rim:
            s.tube(cur[0], .0035, rim, 5, cw); s.tube([r[0] for r in cur], .0035, rim, 5, cw); s.tube([r[-1] for r in cur], .0035, rim, 5, cw)
        return cur

    def topknot(s, mat, tilt=.42, big=1.0, hair_color=None):
        """A small topknot (own mesh) on the skull top; used by guan crowns and hairpin sets."""
        top = s.top_point(); ax = V((0, tilt, 1)).normalized(); b = s.b
        s.b.lathe([(.030 * big, -.012), (.026 * big, .004), (.030 * big, .018), (.034 * big, .034), (.031 * big, .052), (.020 * big, .066), (.0005, .071 * big)], top, ax, V((1, 0, 0)), mat, s.hw, 24)
        return top, ax

    def hair_mat(s, color="#2a2420"):
        c = s.c
        if "hair_solid" not in c.mats:
            c.mats["hair_solid"] = {"shader": "hair", "col": "char/tex/hero_hair.png", "tint": hexc(color), "solid": True}; c.slot_of["hair_solid"] = "headgear"
        return "hair_solid"


def tails(k, o, n, length, color, h=.0, w=(.03, .045), spread=.016, tex="linen", name="tail", preset="silk", back=.012, droop=0.0):
    """n cloth ribbons (game cloth sim) from the back of the head at height h (male metres above the brow line)."""
    c = k.c; mat = k.m(name, preset, color, 1.2, tex=tex, sway=0)
    for i in range(int(n)):
        off = (i - (n - 1) / 2) * spread * 2
        p = k.pt(k.hz(h), math.pi + off / .1, k.r_at(math.pi) * k.size + back)
        c.cloth("ribbon", "head", [p], length * k.sc, list(w), mat)
