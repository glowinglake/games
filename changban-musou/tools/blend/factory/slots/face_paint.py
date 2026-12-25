"""Face texture painting.  Registered in face.PAINTERS (runs in prepare_skin on the 1024 px head and 512 px body colour arrays).

How it works: `posmap` rasterises the head faces into UV space and stores the 3D position of every texel, so every painter is a function of (x, z) on the front of
the face (x: +left of the wearer, z: height), measured against the eye / mouth / nose landmarks of the avatar (bones of the facial rig).  The same code therefore
fits any Rocketbox avatar.  Colours are sRGB values written straight into the maps.

Painters (all options come from appearance.face; see docs/factory/slots/face.md):
  tone         skin colour: word or '#hex' = TARGET average skin colour (the maps are rescaled per channel so every avatar reaches it); eyes, teeth protected, lips weakened
  scalp        bald / shaved: skin colour over the painted hair of the scalp (reads appearance.hair), stubble stubble on the jaw (reads appearance.beard)
  pallor flush powder        pale, rosy cheeks, white powder face
  age weathered wrinkles     forehead lines, crow's feet, nasolabial folds, eye bags, sun mottling (strength from age, weathered, wrinkles)
  brows        thick thin heavy upswept straight arched silkworm none, brow_color, brow_len
  makeup       eye_shadow eyeliner kohl eye_corner_line lips rouge       (or nested in `makeup`)
  scar / scars {at, kind: slash|claw|burn, length, angle, color, from}      war_paint {style: stripes|nose_stripe|bars|dots|king|half|eye_ring, color, stripes}
  marks        [{type: mole|dot|blossom|snowflake|glyph|smudge|teardrop, at, color, size, ground}]   brow_mark / mark (same, short form)   tattoo  freckles 0..1
  eye_color, pupil gold_ring    iris recolour (keeps pupil and shading)
"""
import math
import os
import numpy as np
from . import face as F
from . import headlib as H
from .. import core, materials as M
from mathutils import Vector as V


def posmap(c, size):
    """[size, size, 3] positions of the head surface per texel (nan outside the UV islands)."""
    pm = np.full((size, size, 3), np.nan, np.float32)
    for f, uvs, m in c.faces:
        if not c.matn[m].endswith("head"): continue
        for i in range(1, len(f) - 1):
            idx = (0, i, i + 1)
            U = np.array([(uvs[k][0] * size - .5, uvs[k][1] * size - .5) for k in idx]); P3 = c.bv[[f[k] for k in idx]]
            x0 = int(max(np.floor(U[:, 0].min()), 0)); x1 = int(min(np.ceil(U[:, 0].max()), size - 1)); y0 = int(max(np.floor(U[:, 1].min()), 0)); y1 = int(min(np.ceil(U[:, 1].max()), size - 1))
            if x1 < x0 or y1 < y0: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            (ax, ay), (bx, by), (cx, cy) = U
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9: continue
            w0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den; w1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den; w2 = 1 - w0 - w1
            ins = (w0 >= -.02) & (w1 >= -.02) & (w2 >= -.02)
            if not ins.any(): continue
            pm[gy[ins], gx[ins]] = w0[ins, None] * P3[0] + w1[ins, None] * P3[1] + w2[ins, None] * P3[2]
    return pm


def col(c, v, default="#000000"):
    return np.array(M.hexc(H.color(c, v, default)), np.float32)


class Ctx:
    def __init__(self, c, o, head, body):
        self.c = c; self.o = o; self.head = head; self.body = body; self.size = head.shape[0]
        pm = posmap(c, self.size); self.valid = ~np.isnan(pm[..., 0]); pm = np.nan_to_num(pm, nan=9.0)
        self.X = pm[..., 0]; self.Y = pm[..., 1]; self.Z = pm[..., 2]
        J = c.J; Bn = core.B
        def jp(n): return np.array(J[Bn + n][:]) if (Bn + n) in J else None
        LE, RE, MU, MB, MN = jp("LEye"), jp("REye"), jp("MUpperLip"), jp("MBottomLip"), jp("MNose")
        self.ez = float(c.eye_z); self.ex = float(abs(LE[0] - RE[0]) / 2) if LE is not None else .032
        self.E = {1: LE if LE is not None else np.array([self.ex, c.head_c[1] - .09, self.ez]), -1: RE if RE is not None else np.array([-self.ex, c.head_c[1] - .09, self.ez])}
        self.mz = float((MU[2] + MB[2]) / 2) if MU is not None else self.ez - .068
        self.lip_y = float(MU[1]) if MU is not None else c.head_c[1] - .1
        rc, lc = jp("RMouthCorner"), jp("LMouthCorner"); self.mw = float(abs(rc[0] - lc[0]) / 2) if rc is not None and lc is not None else .026
        self.nz = float(MN[2]) if MN is not None else self.ez - .035
        self.cy = c.head_c[1]
        self.front = self.valid & (self.Y < self.cy - .035) & (np.abs(self.X) < .1)
        # eyeballs: texels at the eyeball radius
        self.ball = np.zeros_like(self.valid)
        self.R = {}
        for s in (1, -1):
            E = self.E[s]; d = np.sqrt((self.X - E[0]) ** 2 + (self.Y - E[1]) ** 2 + (self.Z - E[2]) ** 2)
            cand = self.valid & (d < .02)
            if cand.sum() < 20: self.R[s] = .0115; continue
            hist, edges = np.histogram(d[cand], bins=np.arange(.004, .02, .0003)); k = int(np.argmax(hist)); R = float((edges[k] + edges[k + 1]) / 2); self.R[s] = R
            self.ball |= self.valid & (np.abs(d - R) < .0012) & ((((self.X - E[0]) / .0185) ** 2 + ((self.Z - E[2]) / .0125) ** 2) < 1)
        eo = np.zeros_like(self.valid)
        for s in (1, -1):
            E = self.E[s]; eo |= (((self.X - E[0]) / .0145) ** 2 + ((self.Z - E[2]) / .0092) ** 2 < 1)
        self.eye_open = eo
        mb = self.valid & (np.abs(self.X) < self.mw + .012) & (np.abs(self.Z - self.mz) < .03) & (self.Y < self.cy - .03)
        sy = float(np.percentile(self.Y[mb], 18)) if mb.any() else self.lip_y
        self.surf_y = sy
        self.mouth_in = self.valid & (self.Y > sy + .012) & (np.abs(self.X) < self.mw) & (np.abs(self.Z - self.mz) < .007)
        self.lips = self.valid & ~self.mouth_in & (np.abs(self.X) < self.mw * 1.04) & (np.abs(self.Z - self.mz) < .0105) & (self.Y < self.cy - .03)
        self.fidx = np.flatnonzero((self.front & ~self.eye_open & ~self.ball & ~self.mouth_in).ravel())
        self.fx = self.X.ravel()[self.fidx]; self.fz = self.Z.ravel()[self.fidx]
        self.flat = head.reshape(-1, 3)
        self.rng = np.random.default_rng(__import__('zlib').crc32(c.id.encode()))
        self.skin_mean = None

    # ---- primitives on the flat list of paintable front texels
    def box(self, cx, cz, rx, rz):
        m = (np.abs(self.fx - cx) < rx) & (np.abs(self.fz - cz) < rz); k = np.flatnonzero(m)
        return k

    def put(self, k, color, a):
        """blend `color` into the texels k (indices into fidx) with alpha array a"""
        a = np.clip(a, 0, 1)[:, None]; ix = self.fidx[k]
        self.flat[ix] = self.flat[ix] * (1 - a) + np.asarray(color, np.float32) * a

    def mulc(self, k, factor, a):
        a = np.clip(a, 0, 1)[:, None]; ix = self.fidx[k]
        self.flat[ix] = self.flat[ix] * (1 + (np.asarray(factor, np.float32) - 1) * a)

    def blob(self, cx, cz, sx, sz, color, a=1.0, rot=0.0, hard=False):
        k = self.box(cx, cz, sx * 3.2, sz * 3.2)
        if not len(k): return
        dx = self.fx[k] - cx; dz = self.fz[k] - cz
        if rot: dx, dz = dx * math.cos(rot) + dz * math.sin(rot), -dx * math.sin(rot) + dz * math.cos(rot)
        r2 = (dx / sx) ** 2 + (dz / sz) ** 2
        m = (np.clip(1.6 - r2 * 1.6, 0, 1) if hard else np.exp(-.5 * r2)) * a
        self.put(k, color, m)

    def line(self, pts, w, color, a=1.0, wt=None, noise=0.0):
        """polyline in (x, z); w = half width (m) or per point list; soft edge"""
        pts = np.asarray(pts, float); xs, zs = pts[:, 0], pts[:, 1]
        k = self.box((xs.min() + xs.max()) / 2, (zs.min() + zs.max()) / 2, (xs.max() - xs.min()) / 2 + max(np.max(w), .004) * 2, (zs.max() - zs.min()) / 2 + max(np.max(w), .004) * 2)
        if not len(k): return
        X = self.fx[k]; Z = self.fz[k]; best = np.full(len(k), 9.0); bt = np.zeros(len(k))
        for i in range(len(pts) - 1):
            p0 = pts[i]; p1 = pts[i + 1]; d = p1 - p0; L2 = max(float(d @ d), 1e-12)
            t = np.clip(((X - p0[0]) * d[0] + (Z - p0[1]) * d[1]) / L2, 0, 1)
            dist = np.hypot(X - (p0[0] + t * d[0]), Z - (p0[1] + t * d[1])); upd = dist < best
            best = np.where(upd, dist, best); bt = np.where(upd, (i + t) / (len(pts) - 1), bt)
        ww = np.interp(bt, np.linspace(0, 1, len(w)), w) if hasattr(w, "__len__") else w
        m = np.clip(1 - best / np.maximum(ww, 1e-6), 0, 1) ** .7
        if noise: m = m * (1 - noise * self.rng.random(len(k)))
        self.put(k, color, m * a)

    def dots(self, pts, r, color, a=1.0):
        for p in pts: self.blob(p[0], p[1], r, r, color, a, hard=True)


def sidex(s):
    return 1 if s in ("l", "left", 1) else -1


def at_point(P, v, default=(0, 0)):
    """'under_left_eye', 'left_brow', 'cheek_r', 'forehead', ... -> (x, z) and the side sign"""
    if isinstance(v, (list, tuple)) and len(v) == 2: return float(v[0]), float(v[1]), 1
    t = str(v or "").lower().replace("-", "_").split("_")
    s = 1 if ("left" in t or "l" in t) else (-1 if ("right" in t or "r" in t) else 1)
    ex, ez, mz = P.ex, P.ez, P.mz
    if "forehead" in t or "brow" in t and "mark" in t: return 0.0, ez + .058, s
    if "under" in t or "eye" in t and "under" in t: return s * ex * 1.02, ez - .017, s
    if "brow" in t or "eyebrow" in t: return s * ex * 1.05, ez + .027, s
    if "temple" in t: return s * ex * 2.05, ez + .02, s
    if "jaw" in t: return s * .052, mz - .032, s
    if "chin" in t: return 0.0, mz - .045, s
    if "nose" in t: return 0.0, P.nz + .004, s
    if "neck" in t: return 0.0, mz - .09, s
    if "lip" in t or "mouth" in t: return s * P.mw, mz, s
    if "cheek" in t or "cheekbone" in t: return s * ex * 1.4, mz + .026, s
    if "eye" in t: return s * ex, ez, s
    return float(default[0]), float(default[1]), s


# ------------------------------------------------------------------------------------------------------------------------------ painters
def paint_tone(P, o):
    c = P.c; k = float(o.get("skin_k", 1.0)); s = o.get("skin", "default")
    tgt = None
    if isinstance(s, str):
        key = s.lower().replace(" ", "_")
        if key in F.TARGETS: tgt = F.TARGETS[key]
        elif s.startswith("#"): tgt = s
        else:
            for t in F._toks(s):
                if t in F.TARGETS: tgt = F.TARGETS[t]; break
            else:
                if key in F.TONES and key != "default": tgt = None
    base = np.array(F.TONES["default"], np.float32)
    # mean skin colour on forehead and cheeks
    reg = P.front & ~P.eye_open & ~P.ball & ~P.lips & ~P.mouth_in & (np.abs(P.X) < .05) & (P.Z > P.mz + .015) & (P.Z < P.ez + .055)
    mean = P.head[reg].mean(0) if reg.any() else np.array([.8, .65, .58], np.float32)
    if tgt is None and isinstance(s, str) and s in F.TONES and s != "default": T = np.array(F.TONES[s], np.float32)
    elif tgt is None: T = base
    else: T = np.clip(np.array(M.hexc(tgt), np.float32) / np.maximum(mean, .05), .3, 2.4)
    T = base + (T - base) * k
    w = np.ones(P.head.shape[:2], np.float32)
    w[P.ball] = 0.0; w[P.mouth_in] = 0.0
    lw = np.clip(1 - (((P.X) / (P.mw * 1.15)) ** 2 + ((P.Z - P.mz) / .012) ** 2), 0, 1) * P.valid * ~P.mouth_in * (P.Y < P.cy - .03); w *= 1 - .22 * lw
    P.head *= 1 + (T - 1) * w[..., None]
    P.body *= T
    P.c.shared["skin_baked"] = True; P.skin_mean = np.clip(mean * T, 0, 1)


def _hair_style(c):
    h = core.norm_slot(c.app.get("hair")) if "hair" in c.app else None
    st = (h or {}).get("style")
    from . import ALIAS
    if st in ALIAS.get("hair", {}): st = ALIAS["hair"][st]["style"]
    return st, (h or {})


def paint_scalp(P, o):
    st, h = _hair_style(P.c)
    mode = "none"
    if st in ("none", "bald", False) or (h is None) or (st is None and "hair" in P.c.app and P.c.app["hair"] in (False, None, "none", "bald")): mode = "bald"
    elif st in ("shaved_braids",): mode = "shaved"
    if o.get("scalp") in ("bald", "shaved"): mode = o["scalp"]
    if mode == "none": return
    cx, cy = P.c.head_c; th = np.arctan2(P.X - cx, -(P.Y - cy)); z_edge = P.ez + (.082 if mode == "bald" else .098) - .0 * np.abs(th)
    if mode == "bald": z_edge = P.ez + np.interp(np.abs(th), [0, .6, 1.2, 1.6, 2.0, 2.6, 3.14], [.082, .074, .05, .035, .0, -.04, -.06])
    else: z_edge = P.ez + np.interp(np.abs(th), [0, .6, 1.2, 1.6, 2.0, 3.14], [.1, .098, .09, .088, .07, .05])
    m = P.valid & (P.Z > z_edge) & ~P.ball
    sk = P.skin_mean if P.skin_mean is not None else np.array([.75, .6, .52], np.float32)
    n = P.rng.normal(0, .012, P.head.shape[:2])[..., None]
    soft = np.clip((P.Z - z_edge) / .012, 0, 1)[..., None] * m[..., None]
    stub = np.clip(.45 - (.35 if mode == "bald" else 0), 0, 1)
    tgt = sk * (.88 if mode == "bald" else .62) + n
    P.head[:] = P.head * (1 - soft) + tgt * soft


def paint_stubble(P, o):
    b = core.norm_slot(P.c.app.get("beard")) if "beard" in P.c.app else None
    if not b: return
    st = str(b.get("style", ""))
    amt = float(b.get("stubble", 1.0 if st.startswith("stubble") else 0.0))
    if amt <= 0 and not st.startswith("stubble"): return
    colr = col(P.c, b.get("color"), "#1a1410"); L = P.mz
    k = np.flatnonzero((np.abs(P.fx) < .075) & (P.fz < P.mz + .02 + .03 * np.clip((np.abs(P.fx) - .03) / .04, 0, 1)) & (P.fz > P.mz - .09))
    if not len(k): return
    n = P.rng.random(len(k)); dens = amt * float(b.get("density", .8)) * (.45 + .55 * np.clip((P.mz - P.fz[k] + .06) / .08, 0, 1))
    P.put(k, colr, np.clip(.22 * dens * (.6 + .8 * P.rng.random(len(k))), 0, .6))
    P.mulc(k, np.array([.86, .86, .86]), np.full(len(k), .5 * min(amt, 1)))


def paint_pallor(P, o):
    pa = float(o.get("pallor", 0) or 0)
    if pa > 0:
        k = np.flatnonzero(np.ones(len(P.fx), bool)); P.put(k, np.array([.86, .82, .79]), np.full(len(k), .45 * pa))
    pw = float(o.get("powder", 0) or 0)
    if pw > 0:
        k = np.flatnonzero(np.ones(len(P.fx), bool)); P.put(k, np.array([.93, .9, .86]), np.full(len(k), .75 * pw))
    fl = o.get("flush", o.get("cheeks") if o.get("cheeks") in ("rosy", "ruddy", "pink", "flushed") else None)
    if fl:
        a = float(fl) if isinstance(fl, (int, float)) and not isinstance(fl, bool) else .45
        for s in (1, -1): P.blob(s * P.ex * 1.4, P.mz + .024, .02, .016, np.array([.86, .38, .36]), a * .5)
        P.blob(0, P.nz + .006, .012, .01, np.array([.86, .42, .38]), a * .25)
    if o.get("complexion") in ("red", "ruddy_greasy", "greasy"):
        pass


def paint_age(P, o):
    age = o.get("age"); wk = o.get("weathered"); wr = o.get("wrinkles")
    a = 0.0
    if isinstance(age, (int, float)): a = max(a, (float(age) - 32) / 40)
    if wk: a = max(a, .65 if wk is True else float(wk))
    if wr is not None and wr is not False: a = max(a, float(wr))
    if o.get("creases") in ("deep",): a = max(a, .8)
    a = float(np.clip(a, 0, 1))
    if a <= .02: return
    ez, ex, mz = P.ez, P.ex, P.mz; dk = np.array([.62, .5, .46]); sk = P.skin_mean if P.skin_mean is not None else np.array([.7, .55, .48])
    dk = np.clip(sk * .62, 0, 1)
    nl = 3 if a < .55 else 4
    for i in range(nl):                                           # forehead lines
        zz = ez + .043 + i * .0105; pts = [(x, zz + .0016 * (1 - (x / .05) ** 2) + .0006 * math.sin(x * 160 + i)) for x in np.linspace(-.05, .05, 12)]
        P.line(pts, .0011, dk, .42 * a, noise=.4)
    for s in (1, -1):
        for ang in (-.5, 0, .5):                                  # crow's feet
            p0 = (s * (ex + .015), ez - .001); p1 = (s * (ex + .015 + .018 * math.cos(ang)), ez - .001 + .014 * math.sin(ang) - .003)
            P.line([p0, p1], .0009, dk, .4 * a, noise=.3)
        P.line([(s * (P.mw + .004), P.nz - .003)] + [(s * (P.mw + .006 + .004 * t), P.nz - .003 - (P.nz - P.mz + .002) * t) for t in np.linspace(.2, 1, 8)], .001, dk, .5 * a, noise=.3)   # nasolabial
        P.blob(s * ex * 1.0, ez - .0165, .016, .0045, dk, .35 * a)    # eye bags
        P.blob(s * ex * 1.5, mz + .025, .02, .018, np.array([.9, .45, .38]), .22 * a * (1 if wk else 0))   # weathered cheeks
    P.line([(-.004, ez + .021), (-.0035, ez + .038)], .0009, dk, .5 * a); P.line([(.004, ez + .021), (.0035, ez + .038)], .0009, dk, .5 * a)   # frown
    if wk:
        k = np.arange(len(P.fx)); g = (np.sin(P.fx * 210 + 3) * np.sin(P.fz * 260 - 1) + np.sin(P.fx * 90 - P.fz * 120)) * .5
        P.mulc(k, np.array([.8, .78, .76]), np.clip(g, 0, 1) * .5 * a + P.rng.random(len(k)) * .06 * a)


def paint_brows(P, o):
    c = P.c; b = o.get("brows", o.get("brow")); bc = o.get("brow_color")
    if b is None and not bc and not o.get("brow_len"): return
    if isinstance(b, dict): bc = b.get("color", bc); b = b.get("style")
    tk = F._toks(b or "straight"); ex, ez = P.ex, P.ez
    if "none" in tk or "shaved" in tk:
        for s in (1, -1): P.blob(s * ex * 1.05, ez + .024, .03, .011, P.skin_mean if P.skin_mean is not None else np.array([.7, .55, .48]), .9)
        return
    thick = .0042; arch = .004; rise = .0; taper = "norm"
    if any(t in tk for t in ("thin", "fine", "slim", "narrow")): thick = .0024
    if any(t in tk for t in ("thick", "heavy", "bushy", "dark")): thick = .0066
    if "heavy" in tk or "bushy" in tk: thick = .0082
    if any(t in tk for t in ("upswept", "upturned", "rise", "up", "flame", "sword")): rise = .011; arch = .002
    if "outer" in tk and "rise" in tk: rise = .008
    if "silkworm" in tk: thick = .0066; rise = .007; taper = "worm"
    if any(t in tk for t in ("arched", "curved", "arch")): arch = .008
    if "straight" in tk: arch = .0005
    if "down" in tk or "slanting" in tk and "down" in tk: rise = -.007
    L = float(o.get("brow_len", 1.0)); colr = col(c, bc, "#1c1410") if bc else np.array([.1, .07, .05], np.float32)
    for s in (1, -1):
        pts = []; ws = []
        for t in np.linspace(0, 1, 14):
            x = s * (ex - .016 + (.046 * L) * t); z = ez + .0235 + arch * math.sin(math.pi * min(t / .75, 1) * .85) + rise * t ** 1.6
            pts.append((x, z)); ws.append(thick * (1 - .65 * t ** 1.7) if taper == "norm" else thick * math.sin(math.pi * (.08 + .84 * t)) ** .6)
        P.line(pts, ws, colr, .92, noise=.35)


def paint_makeup(P, o):
    c = P.c; mk = dict(o.get("makeup") or {}) if isinstance(o.get("makeup"), dict) else {}
    g = lambda k: mk.get(k, o.get(k))
    ex, ez, mz = P.ex, P.ez, P.mz
    es = g("eye_shadow")
    if es:
        for s in (1, -1): P.blob(s * ex, ez + .0105, .017, .0075, col(c, es), .6)
    for key, w in (("eyeliner", .0014), ("kohl", .0024)):
        v = g(key)
        if v:
            for s in (1, -1):
                pts = [(s * (ex - .014), ez + .0025), (s * (ex - .004), ez + .0075), (s * (ex + .008), ez + .0073), (s * (ex + .016), ez + .0035)] + ([(s * (ex + .028), ez + .0125)] if key == "eyeliner" else [])
                P.line(pts, w, col(c, v, "#101010"), .9)
                if key == "kohl": P.line([(s * (ex - .012), ez - .006), (s * (ex), ez - .0095), (s * (ex + .013), ez - .006)], w * .8, col(c, v), .8)
    v = g("eye_corner_line")
    if v:
        for s in (1, -1): P.line([(s * (ex + .014), ez + .001), (s * (ex + .026), ez + .007), (s * (ex + .037), ez + .0155)], .0017, col(c, v, "#b32030"), .95)
    v = g("lips") or g("lipstick")
    if v:
        k = np.flatnonzero((np.abs(P.fx) < P.mw * 1.05) & (np.abs(P.fz - mz) < .0105))
        if len(k): P.put(k, col(c, v, "#9a2a30"), np.clip(1 - (np.abs(P.fz[k] - mz) / .0105) ** 3, 0, 1) * np.clip(1 - (np.abs(P.fx[k]) / (P.mw * 1.05)) ** 4, 0, 1) * .8)
    v = g("rouge") or g("blush")
    if v:
        for s in (1, -1): P.blob(s * ex * 1.45, mz + .023, .021, .016, col(c, v, "#e87a8a"), .55)


def _scar(P, sp):
    c = P.c; kind = sp.get("kind", "slash"); x, z, s = at_point(P, sp.get("at", "left_cheek"))
    ang = math.radians(float(sp.get("angle", -60 if s > 0 else -120))); ln = float(sp.get("length", .06)); colr = col(c, sp.get("color"), "#b98a6a")
    if sp.get("from") in ("eye_patch", "eye"):
        x, z, s = at_point(P, "left_eye" if (sp.get("side", "left") == "left") else "right_eye"); x += s * .004; z -= .012; ang = math.radians(-78 if s > 0 else -102)
    sk = P.skin_mean if P.skin_mean is not None else np.array([.7, .55, .48])
    if kind == "burn":
        r = float(sp.get("size", .035))
        for i in range(14):
            a = P.rng.uniform(0, 6.28); d = P.rng.uniform(0, r); P.blob(x + d * math.cos(a), z + d * math.sin(a), r * .38, r * .3, np.clip(sk * [1.0, .72, .66], 0, 1), .38)
        P.blob(x, z, r * .5, r * .42, colr, .22)
        return
    n = 3 if kind == "claw" else 1; sep = .0075
    for i in range(n):
        o_ = (i - (n - 1) / 2) * sep; px, pz = -math.sin(ang) * o_, math.cos(ang) * o_
        pts = [(x + px + math.cos(ang) * ln * (t - .5) + .004 * math.sin(t * 5) * (-math.sin(ang)), z + pz + math.sin(ang) * ln * (t - .5) + .004 * math.sin(t * 5) * math.cos(ang)) for t in np.linspace(0, 1, 9)]
        P.line(pts, .0044, np.clip(sk * .55, 0, 1), .55)
        P.line(pts, .0027, np.clip(np.array(colr) * np.array([1.1, .85, .85]), 0, 1), .95)
        P.line(pts, .0009, np.clip(np.array(colr) * 1.25 + .08, 0, 1), .7)
        if kind != "claw":
            for t in np.linspace(.12, .88, 6):
                cx_, cz_ = x + math.cos(ang) * ln * (t - .5), z + math.sin(ang) * ln * (t - .5)
                P.line([(cx_ - math.sin(ang) * .0042, cz_ + math.cos(ang) * .0042), (cx_ + math.sin(ang) * .0042, cz_ - math.cos(ang) * .0042)], .0006, np.clip(sk * .55, 0, 1), .55)


def paint_scars(P, o):
    sc = o.get("scars") if isinstance(o.get("scars"), (list, dict)) else None
    lst = []
    for v in (o.get("scar"), sc):
        if isinstance(v, dict): lst.append(v)
        elif isinstance(v, list): lst += [x for x in v if isinstance(x, dict)]
    for sp in lst: _scar(P, sp)
    for key in ("scars",):
        v = o.get(key)
        if isinstance(v, str) and v not in ("none", "no", "false"):
            t = F._toks(v); at = "_".join([w for w in t if w in ("left", "right", "cheek", "neck", "brow", "jaw", "forehead")]) or "left_cheek"
            _scar(P, {"at": at, "kind": "burn" if ("scorch" in t or "burn" in t) else "slash", "color": "#a07060" if "scorch" in t else "#b98a6a", "length": .07})
    if "scorch" in str(o.get("scars", "")): P.blob(0.075 if False else P.ex * 1.9, P.mz - .06, .03, .04, np.array([.5, .32, .28]), .0)


def paint_war(P, o):
    wp = o.get("war_paint") or o.get("warpaint")
    if not wp: return
    if isinstance(wp, str): wp = {"style": wp}
    st = F._toks(wp.get("style", "stripes")); colr = col(P.c, wp.get("color"), "#a8261f"); ex, ez, mz = P.ex, P.ez, P.mz; n = int(wp.get("stripes", 3))
    if "nose" in st and "stripe" in st or "bridge" in st:
        P.line([(-ex * 2.0, ez - .014), (-ex, ez - .008), (0, ez - .006), (ex, ez - .008), (ex * 2.0, ez - .014)], .0045, colr, .85)
    if "stripes" in st or "ochre" in st or "under" in st or "tribal" in st:
        for s in (1, -1):
            for i in range(n):
                x0 = s * (ex - .01 + i * .011); P.line([(x0, ez - .012), (x0 + s * .008, ez - .045 - .004 * i)], .0034, colr, .88, noise=.2)
    if "bars" in st or "cheek" in st:
        for s in (1, -1):
            for i in range(n): P.line([(s * (ex * 1.2 + i * .004), mz + .03 + i * .01), (s * (ex * 2.1 + i * .004), mz + .036 + i * .01 - .006)], .0035, colr, .88)
    if "dots" in st or "dotted" in st:
        for s in (1, -1):
            for i in range(3):
                for j in range(5): P.blob(s * (ex * 1.2 + j * .0085), mz + .045 - i * .012 - j * .0015, .0022, .0022, colr, .9, hard=True)
    if "king" in st:
        for i, w in enumerate((.02, .016, .02)): P.line([(-w, ez + .042 + i * .011), (w, ez + .042 + i * .011)], .0027, colr, .9)
        P.line([(0, ez + .038), (0, ez + .08)], .0027, colr, .9)
    if "half" in st:
        k = np.flatnonzero(P.fx * (1 if wp.get("side", "left") == "left" else -1) > .002); P.put(k, colr, np.full(len(k), .8))
    if "ring" in st or "eye" in st and "ring" in st:
        for s in (1, -1): P.blob(s * ex, ez, .025, .018, colr, .55)


def paint_marks(P, o):
    c = P.c; lst = []
    for key in ("marks", "mark", "brow_mark"):
        v = o.get(key)
        if isinstance(v, dict): lst.append(dict(v, **({"at": "forehead"} if key == "brow_mark" and "at" not in v else {})))
        elif isinstance(v, list): lst += [x for x in v if isinstance(x, dict)]
        elif isinstance(v, str) and key == "brow_mark": lst.append({"type": v, "at": "forehead", "color": o.get("brow_mark_color")})
    if o.get("mole"): lst.append({"type": "mole", "at": o["mole"] if isinstance(o["mole"], str) else "under_left_eye", "color": "#1a1210"})
    sk = P.skin_mean if P.skin_mean is not None else np.array([.7, .55, .48])
    for m in lst:
        t = str(m.get("type", "dot")).lower(); x, z, s = at_point(P, m.get("at", "cheek_l")); sz = float(m.get("size", .012)); cc = col(c, m.get("color"), "#1a1210")
        if t in ("mole", "dot", "beauty_mark", "beauty"): P.blob(x, z, max(sz, .0016) * .5, max(sz, .0016) * .5, cc, .95, hard=True)
        elif t in ("smudge", "ink_smudge", "soot", "sooty_smudge", "ink"):
            P.blob(x, z, sz * .9, sz * .6, cc, .55, rot=.5); P.blob(x + sz * .4, z - sz * .2, sz * .5, sz * .35, cc, .45)
        elif t in ("blossom", "peach_blossom", "flower", "peach", "plum"):
            for i in range(5):
                a = i * 2 * math.pi / 5 + math.pi / 2; P.blob(x + math.cos(a) * sz * .55, z + math.sin(a) * sz * .55, sz * .42, sz * .42, cc, .9, hard=True)
            P.blob(x, z, sz * .22, sz * .22, np.array([.95, .8, .35]), .95, hard=True)
        elif t in ("snowflake", "snow", "star"):
            for i in range(3):
                a = i * math.pi / 3; P.line([(x - math.cos(a) * sz, z - math.sin(a) * sz), (x + math.cos(a) * sz, z + math.sin(a) * sz)], sz * .13, cc, .95)
            P.blob(x, z, sz * .2, sz * .2, np.clip(cc * .6 + .4, 0, 1), .9, hard=True)
        elif t in ("glyph", "talisman_glyph", "talisman", "rune"):
            gr = col(c, m.get("ground"), "#d9b72a"); w = sz * .85
            P.blob(x, z, w * .95, w * 1.15, gr, .8, hard=True)
            for p in ([(-w * .6, w * .8), (w * .6, w * .8)], [(0, w * .9), (0, -w * .9)], [(-w * .55, 0), (w * .55, 0)], [(-w * .5, -w * .6), (w * .5, -w * .3)], [(-w * .4, w * .35), (w * .45, -w * .25)]):
                P.line([(x + p[0][0], z + p[0][1]), (x + p[1][0], z + p[1][1])], sz * .08, cc, .95)
        elif t in ("teardrop", "tear"):
            P.line([(x, z), (x, z - sz * 1.4)], sz * .22, cc, .9); P.blob(x, z - sz * 1.6, sz * .3, sz * .3, cc, .95, hard=True)
        elif t in ("stripe", "line"):
            P.line([(x - sz, z), (x + sz, z)], sz * .15, cc, .9)
    if o.get("freckles"):
        a = float(o["freckles"]) if not isinstance(o["freckles"], bool) else .6; n = int(70 * a) + 10
        for _ in range(n):
            s = 1 if P.rng.random() > .5 else -1; x = s * abs(P.rng.normal(P.ex * 1.1, .02)) if P.rng.random() > .3 else P.rng.normal(0, .007)
            z = P.nz - .004 + P.rng.normal(.008, .01); P.blob(x, z, .0009, .0009, np.clip(sk * .72 * np.array([1, .85, .78]), 0, 1), .7, hard=True)
    tat = o.get("tattoo") or o.get("tattoos")
    if tat:
        tc = col(c, tat.get("color") if isinstance(tat, dict) else None, "#1c2c4a")
        for s in (1, -1):
            for i in range(4): P.line([(s * (P.ex * 1.8 - .004 * (i % 2)), P.mz + .05 - i * .009), (s * (P.ex * 1.8 + .004 * ((i + 1) % 2)), P.mz + .05 - i * .009 - .005)], .0016, tc, .8)
        P.line([(-.012, P.ez + .05), (0, P.ez + .062), (.012, P.ez + .05)], .0018, tc, .85)


def paint_eyes(P, o):
    c = P.c; ec = o.get("eye_color"); pupil = o.get("pupil")
    if not ec and not pupil: return
    colr = col(c, ec, "#6a4a2a") if ec else None
    for s in (1, -1):
        E = P.E[s]; d = np.hypot(P.X - E[0], P.Z - E[2]); R = P.R.get(s, .0115)
        m = P.ball & (d < .0063) & (P.Y < E[1] - R * .55)
        if not m.any(): continue
        lum = (P.head[..., 0] * .3 + P.head[..., 1] * .59 + P.head[..., 2] * .11)
        if colr is not None:
            f = np.clip(lum / .3, .25, 1.7)[..., None]; w = np.clip((.0063 - d) / .0012, 0, 1)[..., None] * m[..., None]
            P.head[:] = P.head * (1 - w) + np.clip(colr * f, 0, 1) * w
        if pupil in ("gold_ring", "ring") and colr is not None:
            ring = (m & (np.abs(d - .0036) < .0007))[..., None]; P.head[:] = np.where(ring, np.array([.95, .8, .2], np.float32), P.head)


def run(c, o, head, body):
    P = Ctx(c, o, head, body)
    for fn in (paint_tone, paint_scalp, paint_pallor, paint_age, paint_brows, paint_makeup, paint_stubble, paint_scars, paint_war, paint_marks, paint_eyes):
        try: fn(P, o)
        except Exception as e:
            import traceback; traceback.print_exc(); print("WARN face painter", fn.__name__, "failed:", e)


def _painter(c, o, head, body):
    run(c, o, head, body)


F.PAINTERS.append(_painter)


def build_geometry(c, o):
    """Eye patch with cord (geometry): o.eye_patch {side: left|right, color, cord}."""
    ep = o.get("eye_patch")
    if not ep: return
    if isinstance(ep, str): ep = {"side": ep}
    s = 1 if str(ep.get("side", "left")).startswith("l") else -1
    E = c.J[core.B + ("LEye" if s > 0 else "REye")]; ex, ez = float(E[0]), float(E[2])
    leather = c.use("eyepatch", "leather_dark", tint=H.color(c, ep.get("color"), "#14100e")); cord = c.use("eyepatch_cord", "rope_cord", tint=H.color(c, ep.get("cord"), "#a02820"))
    rows = []; rx, rz = .029, .0235; nr = 4; na = 24
    for k in range(nr + 1):
        r = k / nr; row = []
        for a in np.linspace(0, 2 * math.pi, na + 1):
            x = ex + math.cos(a) * rx * r; z = ez + .002 + math.sin(a) * rz * r
            y = H.hit_front(c, x, z, c.T_head)
            y = (y if y is not None else c.head_c[1] - .1) - (.0035 + .0035 * (1 - r * r) + .001)
            row.append(V((x, y, z)))
        rows.append(row)
    rows = rows[::-1]
    uv = [[(p.x * 4, p.z * 4) for p in r] for r in rows]
    hw = lambda p, *_: c.one("head")
    c.b.grid(rows, uv, hw, leather, ref=lambda p: V((p.x, p.y + .05, p.z)))
    ring = [c.head_point(ez + .036 + .006 * math.cos(t), t, .0035) for t in np.linspace(0, 2 * math.pi, 49)]
    c.b.tube(ring, .0022, cord, hw, 6)
    for dx in (-.022, .022):
        x = ex + dx; z0 = ez + rz * .5
        yy = H.hit_front(c, x, z0, c.T_head); yp = (yy if yy is not None else c.head_c[1] - .1) - .004
        top = H.hit_front(c, x, ez + .036, c.T_head); yt = (top if top is not None else c.head_c[1] - .1) - .004
        c.b.tube([V((x, yp, z0)), V((x, (yp + yt) / 2 - .001, (z0 + ez + .036) / 2)), V((x, yt, ez + .036))], .0021, cord, hw, 6)
    c.shared["eye_patch"] = s
