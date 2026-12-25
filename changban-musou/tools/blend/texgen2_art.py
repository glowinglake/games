"""Art textures for the hero factory: hair and beard strand maps, feather cards, beast-face relief atlas, face decals.
Plain python3 + numpy + Pillow (no Blender).  Registered in group "art"; run through tools/blend/texgen2.py --group art.

  hair_*/beard_*  tiling 1024 sets, strands run along v (image up-down), alpha-less, tinted at runtime (gray = 1)
  feather_*       non-tiling cards (RGBA cut-out, colour bled into the transparent area)
  beast_relief    1024 atlas, 4 beast faces (tiger, lion / dragon, ox), cut-out silhouettes, bronze/gold repousse relief
  scar_*, warpaint_*, brow_*, wrinkle_*   512 RGBA decals in char/tex/decals/
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import texlib as T
from texlib import *
from PIL import Image, ImageDraw, ImageFilter

TAU = 2 * np.pi
GRP = "art"


# ====================================================================================== shared helpers
def _wave(H, n, r, freqs, amps, phase=None, pj=1.0):
    """sum of sinusoids along v with integer cycle counts (so it tiles); returns (H, n) in px.  amps: scalar or (n,)."""
    v = (np.arange(H, dtype=F32) / H)[:, None]
    out = np.zeros((H, n), F32)
    for f, a in zip(freqs, amps):
        ph = r.random(n).astype(F32) if phase is None else (phase + (r.random(n) - 0.5) * pj).astype(F32)
        out += np.asarray(a, F32) * np.sin(TAU * (f * v + ph[None, :]))
    return out


def strand_render(W, H, cx, hw, amp, chunk=300):
    """Scatter n strands (columns of cx: centre x in px for every row) into height / id / profile maps.
    cx, hw (half width px), amp (height amplitude) are (H, n).  Overlaps resolve by the larger height (max)."""
    n = cx.shape[1]
    hb = np.zeros(H * W, F32); ib = np.zeros(H * W, np.int32); pb = np.zeros(H * W, F32)
    slope = (np.roll(cx, -1, 0) - np.roll(cx, 1, 0)) * 0.5        # px per row: a tilted strand is wider along the row
    rw_all = (np.sqrt(hw * hw * (1 + slope * slope)) + 0.75 + 0.5 * np.abs(slope)).astype(F32)
    Kk = int(np.ceil(rw_all.max()))
    offs = np.arange(-Kk, Kk + 1, dtype=np.int32)
    rows = (np.arange(H, dtype=np.int32) * W)[:, None, None]
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        c = cx[:, s:e]; rw = rw_all[:, s:e]; a = amp[:, s:e]
        px = np.floor(c).astype(np.int32)[..., None] + offs
        d = (px + 0.5) - c[..., None]
        p = np.clip(1 - (d / rw[..., None]) ** 2, 0, 1) ** 0.7
        v = p * a[..., None]
        m = v > 0.02
        idx = (rows + (px % W))[m]
        vv = v[m]; pp = p[m]
        ids = np.broadcast_to(np.arange(s, e, dtype=np.int32)[None, :, None], v.shape)[m]
        o = np.argsort(vv, kind="stable")
        idx, vv, pp, ids = idx[o], vv[o], pp[o], ids[o]
        keep = vv > hb[idx]
        idx = idx[keep]
        hb[idx] = vv[keep]; ib[idx] = ids[keep]; pb[idx] = pp[keep]
    return hb.reshape(H, W), ib.reshape(H, W), pb.reshape(H, W)


def strand_arrays(seed, W=1024, H=1024, n=1300, nl=34, hw=(0.6, 1.0), amp=(0.6, 1.0), lock_amp=3.0, lock_f=(1, 2, 3), own_amp=0.6,
                 own_f=(3, 5, 9), splay=0.3, wave=None, curl=None, bri=(0.35, 1.0), lock_bri=0.15, breaks=0.0, brk_w=7.0, brk_depth=0.55,
                 dark=0.0, dark_range=(0.15, 0.3), spread=1.0):
    """Hair field: n strands in nl locks.  Returns dict(h, ids, p, bri (H,n), rv (n,))."""
    r = np.random.default_rng(seed)
    # lock centres and strand membership: strand x0 scattered around lock centres (stratified), lock owns the nearest strands
    lock_x = (np.arange(nl) + 0.5 + (r.random(nl) - 0.5) * 0.6) * W / nl
    x0 = (np.arange(n) + r.random(n)) * W / n * spread + (1 - spread) * W / 2
    d = ((x0[:, None] - lock_x[None, :] + W / 2) % W) - W / 2
    lid = np.argmin(np.abs(d), 1)
    off = d[np.arange(n), lid]                                  # strand offset from its lock centre
    # lock-level motion
    lamps = lock_amp * (0.5 + r.random(nl))
    lw = _wave(H, nl, r, lock_f, [lamps / (1 + k) for k in range(len(lock_f))])
    sp = 1 + splay * _wave(H, nl, r, (1, 2), (1.0, 0.5))        # lock width factor along v (splay / converge)
    cxs = x0[None, :] + lw[:, lid] + off[None, :] * (sp[:, lid] - 1)
    if wave is not None:                                       # coherent waves: phase follows x, so neighbouring locks move together
        ph = wave.get("glob", 1) * lock_x / W + (r.random(nl) - 0.5) * wave.get("lock_jit", 0.12)
        a_l = wave["amp"] * (0.75 + 0.5 * r.random(nl))
        v = (np.arange(H, dtype=F32) / H)[:, None]
        wv = a_l[None, :] * np.sin(TAU * (wave["k"] * v + ph[None, :])) + 0.22 * a_l[None, :] * np.sin(TAU * (wave["k"] * 2 * v + 2 * ph[None, :] + 0.3))
        sph = (r.random(n) - 0.5) * wave.get("own_jit", 0.05)
        cxs = cxs + wv[:, lid]
        cxs = cxs + 0.5 * wave["amp"] * 0.12 * np.sin(TAU * (wave["k"] * (np.arange(H)[:, None] / H) + ph[lid][None, :] + sph[None, :] * 3))
    dep = np.zeros((H, n), F32)
    if curl is not None:                                       # helix: each strand spirals about the lock axis
        kk = r.integers(curl["k"][0], curl["k"][1] + 1, nl)
        lph = r.random(nl)
        rho = curl["rho"][0] + (curl["rho"][1] - curl["rho"][0]) * r.random(n)
        dph = (r.random(n) - 0.5) * curl.get("jit", 0.10)
        v = (np.arange(H, dtype=F32) / H)[:, None]
        dr = curl.get("drift", 0.0) * np.sin(TAU * (2 * v + r.random(nl)[None, :]))
        phase = TAU * (kk[lid][None, :] * v + lph[lid][None, :] + dph[None, :] + dr[:, lid])
        rmod = 1 + 0.3 * _wave(H, nl, r, (1, 2), (1.0, 0.5))
        cxs = cxs + (rho[None, :] * rmod[:, lid]) * np.sin(phase)
        dep = np.cos(phase)                                    # >0 turned towards the viewer
    cxs = cxs + _wave(H, n, r, own_f, [own_amp / (1 + 0.5 * k) for k in range(len(own_f))])
    hwv = hw[0] + (hw[1] - hw[0]) * r.random(n)
    hwm = np.broadcast_to(hwv[None, :], (H, n)).astype(F32) * (1 + 0.12 * _wave(H, n, r, (2, 5), (1.0, 0.5)))
    ampv = amp[0] + (amp[1] - amp[0]) * r.random(n)
    ampm = np.broadcast_to(ampv[None, :], (H, n)).astype(F32).copy()
    if curl is not None:
        ampm *= (0.82 + 0.18 * dep); hwm = hwm * (0.92 + 0.12 * dep)
    # brightness: per strand + per lock + slow drift along v
    b0 = bri[0] + (bri[1] - bri[0]) * r.random(n) ** 0.8
    lb = (r.random(nl) - 0.5) * 2 * lock_bri
    bm = (b0 + lb[lid])[None, :] * (1 + 0.14 * _wave(H, n, r, (1, 2, 4), (1.0, 0.6, 0.4)))
    if curl is not None: bm = bm * (0.86 + 0.14 * dep)
    if dark > 0:
        isd = r.random(n) < dark
        bm = np.where(isd[None, :], dark_range[0] + (dark_range[1] - dark_range[0]) * r.random(n)[None, :] * (0.8 + 0.2 * bm), bm)
    if breaks > 0:                                             # uneven lengths: tonal breaks along the strand
        vv = np.arange(H, dtype=F32)[:, None]
        for q in range(2):
            has = r.random(n) < breaks / (1 + q)
            pos = r.random(n) * H
            dv = np.abs(((vv - pos[None, :] + H / 2) % H) - H / 2)
            f = np.exp(-(dv / (brk_w * (0.6 + 0.8 * r.random(n))[None, :])) ** 2)
            bm = bm * (1 - brk_depth * f * has[None, :])
            hwm = hwm * (1 - 0.35 * f * has[None, :])
    return cxs.astype(F32), hwm.astype(F32), ampm.astype(F32), np.clip(bm, 0, 1.2).astype(F32), r.random(n).astype(F32)


def strand_field(seed, layers=None, W=1024, H=1024, **kw):
    """one or several strand layers (dicts of strand_arrays kwargs) composited by max height.  Returns dict(h, ids, p, bri (H,n), rv (n,))."""
    layers = layers or [kw]
    parts = [strand_arrays(seed + 101 * k, W=W, H=H, **l) for k, l in enumerate(layers)]
    cx, hw, am, bm, rv = [np.concatenate([q[i] for q in parts], -1 if i < 4 else 0) for i in range(5)]
    h, ids, p = strand_render(W, H, cx, hw, am)
    return dict(h=h, ids=ids, p=p, bri=bm, rv=rv)


def micro_fibre(seed, W=1024, H=1024, sx=0.55, sy=16.0):
    """long thin streak noise (std ~ 1), tiles"""
    z = np.random.default_rng(seed).standard_normal((H, W)).astype(F32)
    z = blur_aniso(z, sx, sy)
    return z / (z.std() + 1e-6)


def hair_maps(fld, seed, bg=0.14, rough=(0.46, 0.60), fibre=0.04, bri_gain=1.0, ao_min=0.45):
    """strand field -> (h, col, rough, ao)"""
    h = fld["h"]; H, W = h.shape
    rows = np.arange(H)[:, None]
    b = fld["bri"][rows, fld["ids"]] * bri_gain
    p = fld["p"]
    f1 = micro_fibre(seed + 5); f2 = micro_fibre(seed + 6, sx=0.8, sy=40); f3 = micro_fibre(seed + 7, sx=6, sy=90)
    b = b * (1 + 0.12 * f3)
    t = ss(0.02, 0.30, h)
    col = np.where(h > 0, b * (0.50 + 0.50 * p ** 0.8) * (1 + 0.07 * f2), 0) * t + bg * (1 - t) * (1 + 0.2 * f1)
    hh = h + fibre * f1 * ss(0.0, 0.3, h)
    cov = gblur(h, 1.3); cov2 = gblur(h, 6.0)
    ao = np.clip(ao_min + (1 - ao_min) * ss(0.05, 0.60, cov), 0, 1) * (0.72 + 0.28 * ss(0.25, 0.7, cov2))
    rg = rough[0] + (rough[1] - rough[0]) * fld["rv"][fld["ids"]]
    rg = np.where(h > 0, rg, 0.8)
    return hh, np.clip(col, 0, 1).astype(F32), rg.astype(F32), ao.astype(F32)


def hair_set(name, seed, nstr=3.5, bg=0.14, ao_min=0.45, fill=0.0, layers=None, **kw):
    """fill > 0 adds a darker under-layer of fill * n strands so locks never open onto bare scalp"""
    if layers is None:
        layers = [kw]
        if fill > 0:
            f = dict(kw); f["n"] = int(kw.get("n", 1300) * fill); f["amp"] = tuple(a * 0.8 for a in kw.get("amp", (0.6, 1.0)))
            f["bri"] = tuple(b * 0.55 for b in kw.get("bri", (0.35, 1.0))); f["nl"] = kw.get("nl", 34) // 2 + 3
            layers = [f, kw]
    fld = strand_field(seed, layers=layers)
    h, col, rg, ao = hair_maps(fld, seed, bg=bg, ao_min=ao_min)
    finish(name, h, gray(col), rg, 0.0, ao=ao, nstr=nstr, wrap=True)


# ====================================================================================== hair and beard sets
@texset("hair_straight", "straight dark hair, fine near-parallel strands along v", uv=(3, 3), tint="#4a3a30", slot="scalp / ponytail hair mesh",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _hair_straight(name):
    hair_set(name, 11, fill=0.5, n=1500, nl=40, hw=(0.55, 0.95), amp=(0.6, 1.0), lock_amp=5.5, own_amp=0.9, splay=0.3, bri=(0.3, 0.85), lock_bri=0.14)


@texset("hair_wavy", "wavy hair: 2-3 waves per tile, lock phases coherent", uv=(3, 3), tint="#5a4333", slot="scalp / ponytail hair mesh",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _hair_wavy(name):
    hair_set(name, 23, fill=0.5, n=1400, nl=36, hw=(0.6, 1.0), amp=(0.6, 1.0), lock_amp=2.0, own_amp=0.6, splay=0.25, bri=(0.3, 0.85), lock_bri=0.16,
             wave=dict(k=2, amp=13.0, glob=2, lock_jit=0.10, own_jit=0.05))


@texset("hair_coarse_white", "coarse wiry white / grey hair with a few dark strands", uv=(2.5, 2.5), tint="#f2efe8", slot="old hero hair / beard",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _hair_coarse_white(name):
    hair_set(name, 37, bg=0.42, ao_min=0.65, fill=0.6, n=720, nl=26, hw=(1.0, 1.9), amp=(0.6, 1.0), lock_amp=4.5, own_amp=1.6, own_f=(4, 7, 13), splay=0.4,
             bri=(0.5, 0.95), lock_bri=0.10, dark=0.07, dark_range=(0.18, 0.36))


@texset("beard_straight", "slightly coarse beard strands, a bit wavy, uneven lengths as tonal breaks", uv=(4, 4), tint="#40302a", slot="beard mesh",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _beard_straight(name):
    hair_set(name, 41, fill=0.5, n=1150, nl=36, hw=(0.8, 1.45), amp=(0.6, 1.0), lock_amp=3.0, own_amp=1.0, own_f=(3, 6, 11), splay=0.3, bri=(0.3, 0.85),
             lock_bri=0.16, wave=dict(k=3, amp=4.0, glob=1, lock_jit=0.3, own_jit=0.1), breaks=0.8, brk_w=7, brk_depth=0.6)


@texset("beard_curly", "dense short curly beard, spiralling strands", uv=(4, 4), tint="#3a2a22", slot="beard mesh",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _beard_curly(name):
    fill = dict(n=600, nl=18, hw=(0.8, 1.2), amp=(0.45, 0.8), lock_amp=14.0, lock_f=(1, 2, 3), own_amp=1.2, own_f=(4, 7, 13), splay=0.3, bri=(0.2, 0.5), lock_bri=0.06,
                curl=dict(k=(3, 7), rho=(10, 22), jit=0.12, drift=0.25))
    main = dict(n=1400, nl=30, hw=(0.75, 1.2), amp=(0.6, 1.0), lock_amp=15.0, lock_f=(1, 2, 3, 4), own_amp=0.8, own_f=(5, 9, 17), splay=0.4, bri=(0.35, 0.9),
                lock_bri=0.08, curl=dict(k=(8, 18), rho=(4, 12), jit=0.3, drift=0.3), breaks=0.3)
    hair_set(name, 53, layers=[fill, main], ao_min=0.4)


@texset("hair_braided", "three-strand plait along v, two braids side by side per tile", uv=(5, 5), tint="#4a3a30", slot="ponytail / braid mesh",
        group=GRP, kind="set", gray=1.0, metal_mul=0.0, rough_mul=1.0)
def _hair_braided(name):
    W = H = 1024; seed = 61
    r = np.random.default_rng(seed)
    # loose dark hair behind the braids (fills the gap between them)
    fld = strand_field(seed, layers=[dict(n=1100, nl=24, hw=(0.6, 1.1), amp=(0.5, 0.9), lock_amp=4, own_amp=0.8, splay=0.2, bri=(0.15, 0.4), lock_bri=0.06)])
    hb, colb, rgb_, aob = hair_maps(fld, seed, bg=0.14, ao_min=0.55)
    hb = hb * 0.5
    X = np.arange(W, dtype=F32)[None, :]; Y = np.arange(H, dtype=F32)[:, None]
    v01 = Y / H
    hh = hb.copy(); col = colb.copy(); rough = rgb_.copy(); ao = aob.copy()
    nz = fbm(4, 3, seed + 1, w=W, h=H, ky=16); nz2 = fbm(6, 3, seed + 2, w=W, h=H, ky=24)
    for b, (cxb, ph0) in enumerate(((256.0, 0.0), (768.0, 0.31))):
        P = 2; A = 100.0; Wr = 76.0
        best_z = np.full((H, W), -9.0, F32); bu = np.zeros((H, W), F32); bj = np.zeros((H, W), np.int32); inside_any = np.zeros((H, W), bool)
        for j in range(3):
            th = TAU * (P * v01 + ph0 - j / 3.0)
            xj = cxb + A * np.cos(th) + 3.0 * np.sin(TAU * (3 * v01 + 0.2 * j + b * 0.4))
            zj = np.sin(2 * th)                                        # right-side crossings: leftward mover on top, left-side: rightward
            wj = Wr * (1 + 0.07 * np.sin(TAU * (5 * v01 + j * 0.31 + b)))
            u = (X - xj) / wj + (nz - 0.5) * 0.10                      # ragged ribbon edge
            ins = np.abs(u) < 1.0
            upd = ins & (zj > best_z)
            best_z = np.where(upd, zj, best_z); bu = np.where(upd, u, bu); bj = np.where(upd, j, bj); inside_any |= ins
        s_ = (bu + 1) / 2
        li0 = np.floor(s_ * 34)
        lh = hash01((li0 + 211 * bj + 37 * b).astype(np.int64), seed + 3)
        ph = s_ * 34 + 0.55 * np.sin(TAU * (3 * v01 + lh)) + 0.35 * (nz2 - 0.5) * 2
        li = np.floor(ph); fr = ph - li
        lb = hash01((li + 211 * bj + 37 * b).astype(np.int64), seed)
        lines = np.sin(np.pi * fr) ** 0.65
        ph2 = s_ * 83 + 2.4 * (nz - 0.5)
        l2 = np.sin(np.pi * (ph2 - np.floor(ph2))) ** 0.7
        dome = np.sqrt(np.clip(1 - bu * bu, 0, 1))
        hr = 0.36 + 0.20 * best_z + 0.16 * dome + 0.22 * lines * (0.5 + 0.5 * lb) + 0.06 * l2
        bri = (0.40 + 0.50 * lb) * (0.55 + 0.45 * dome ** 0.6) * (0.78 + 0.22 * best_z) * (0.65 + 0.35 * lines)
        m = inside_any
        sm = np.clip(gblur(m.astype(F32), 0.8), 0, 1)
        hh = np.where(m, hr, hh); col = np.where(m, bri, col); rough = np.where(m, 0.45 + 0.15 * lb, rough)
        ao_r = 0.45 + 0.55 * ss(0.15, 0.75, dome) * (0.65 + 0.35 * ss(-0.9, 0.6, best_z))
        ao = np.where(m, ao_r, ao)
    # cast shadow of the upper ribbons onto the lower ones
    sh = np.clip((gblur(hh, 5.0) - hh) * 2.2, 0, 0.6)
    ao = ao * (1 - sh)
    finish(name, hh, gray(np.clip(col, 0, 1)), rough, 0.0, ao=np.clip(ao, 0, 1), nstr=3.0, wrap=True)


# ====================================================================================== feather cards
def bleed(col, alpha, thr=0.35):
    """colour bleed into the transparent area (so mipmaps / filtering show no dark halo): grow the opaque colours outwards at increasing blur radii"""
    w = (alpha > thr).astype(F32)
    out = col.copy(); done = w > 0.5
    for sg in (1.5, 3, 6, 12, 24, 48, 96):
        den = gblur(w, sg); num = gblur(col * w[..., None], sg)
        est = num / (den[..., None] + 1e-6)
        fill = (~done) & (den > 0.02)
        out = np.where(fill[..., None], est, out); done = done | fill
    return out


def _strip(pts, widths):
    """tapered ribbon polygon around a polyline"""
    pts = np.asarray(pts, float)
    tg = np.gradient(pts, axis=0); tg /= (np.linalg.norm(tg, axis=1, keepdims=True) + 1e-9)
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1); hw = np.asarray(widths, float)[:, None] / 2
    return [tuple(q) for q in np.concatenate([pts + nm * hw, (pts - nm * hw)[::-1]])]


class Feather:
    """Feather in local coordinates: s along the rachis from the base (0) to the tip (L), t across it (+ = right of the direction of travel)."""
    def __init__(self, origin, direction, L, bend):
        self.o = np.array(origin, float); d = np.array(direction, float); self.d = d / np.linalg.norm(d)
        self.n = np.array([-self.d[1], self.d[0]]); self.L = L; self.bend = bend

    def pos(self, s, t):
        s = np.asarray(s, float); t = np.asarray(t, float)
        return self.o[0] + s * self.d[0] + (t + self.bend(s)) * self.n[0], self.o[1] + s * self.d[1] + (t + self.bend(s)) * self.n[1]

    def inv(self, X, Y):
        dx = X - self.o[0]; dy = Y - self.o[1]
        s = dx * self.d[0] + dy * self.d[1]
        t = dx * self.n[0] + dy * self.n[1] - self.bend(s)
        return s, t


def feather_card(size, geo, wfun, seed, pitch, ang0, ang1, curve, wb_k, jit, split_p, split_deg, tip_fade, s_start, rach_w, ss_=3, miss_p=0.02, group=(10, 30)):
    """Draws the barbs of one feather.  wfun(side, s) -> half width of the vane (px) at rachis position s for side +-1.
    Returns dict: cov (alpha, antialiased), bri (per-barb brightness), hgt (per-barb height), rach (quill mask), plus the local coordinates s, t."""
    r = np.random.default_rng(seed)
    W, H = size; Wss, Hss = W * ss_, H * ss_
    im = Image.new("RGB", (Wss, Hss), (0, 0, 0)); dr = ImageDraw.Draw(im)
    L = geo.L
    for side in (-1, 1):
        s_i = s_start; gi = 0; gsize = int(r.integers(group[0], group[1] + 1)); gdelta = (r.random() - 0.5) * 2 * 0.03; split = r.random() < split_p
        sdeg = split_deg * (0.5 + r.random())
        gpos = 0; barbs = []
        while s_i < L - 2:
            u = s_i / L
            # barb group bookkeeping: splits open a wedge between two groups
            gpos += 1
            if gpos > gsize:
                gpos = 0; gsize = int(r.integers(group[0], group[1] + 1)); gdelta = (r.random() - 0.5) * 2 * 0.03
                split = r.random() < split_p; sdeg = split_deg * (0.5 + r.random())
            alpha = np.radians(ang0 + (ang1 - ang0) * u) * (1 + gdelta) + (r.random() - 0.5) * 0.04
            if split:
                if gpos < 5: alpha += np.radians(sdeg) * (1 - gpos / 5.0) ** 2 * (-1)         # barbs just above the split tilt up (more along the axis)
                if gsize - gpos < 5: alpha += np.radians(sdeg) * (1 - (gsize - gpos) / 5.0) ** 2   # barbs just below the split tilt outwards (less upward)
            keep = r.random() > (miss_p + tip_fade * ss(0.78, 1.0, u) * 0.55)
            if keep:
                barbs.append((s_i, alpha, 0.78 + 0.22 * r.random(), 0.55 + 0.45 * r.random(), r.random()))
            s_i += pitch * (0.7 + 0.6 * r.random())
        for (si, a0, bb, hh, rr) in barbs:
            # integrate the barb path until it leaves the vane outline
            dr_ = 2.5; ss_pos = si; tt = 0.0; a = a0; path = [(si, 0.0)]; rtot = 0.0
            for k in range(160):
                a = a0 - np.radians(curve) * (rtot / 200.0)
                ss_pos += np.cos(a) * dr_; tt += side * np.sin(a) * dr_; rtot += dr_
                path.append((ss_pos, tt))
                if abs(tt) >= wfun(side, ss_pos) * (1 + jit * (rr - 0.5) * 2): break
            n = len(path)
            if n < 3: continue
            # per-barb length jitter: the last point is placed shorter or a bit longer (ragged serrated outline)
            f = 1 + jit * 0.8 * (r.random() - 0.65)
            path = np.array(path); path[:, 0] = si + (path[:, 0] - si) * f; path[:, 1] *= f
            pts = np.stack(geo.pos(path[:, 0], path[:, 1]), 1) * ss_
            # barb ends a little past the outline for the tip fade: taper
            wb0 = pitch * np.sin(a0) * wb_k * ss_ * (1 - 0.5 * ss(0.8, 1.0, si / L))
            tt_ = np.linspace(0, 1, len(pts))
            wid = wb0 * (1 - 0.6 * tt_ ** 1.6) * np.clip(1.6 - 1.6 * tt_ ** 14, 0.12, 1)
            poly = _strip(pts, wid)
            dr.polygon(poly, fill=(255, int(bb * 255), int(hh * 255)))
    # rachis: tapered quill
    ss_s = np.linspace(0, L, 90)
    pts = np.stack(geo.pos(ss_s, np.zeros_like(ss_s)), 1) * ss_
    rw = (rach_w[0] + (rach_w[1] - rach_w[0]) * (ss_s / L) ** 0.8) * ss_
    rim = Image.new("L", (Wss, Hss), 0); ImageDraw.Draw(rim).polygon(_strip(pts, rw), fill=255)
    cov = np.asarray(im.resize((W, H), Image.BOX), F32) / 255.0
    rach = np.asarray(rim.resize((W, H), Image.BOX), F32) / 255.0
    c = cov[..., 0]
    bri = cov[..., 1] / (c + 1e-4); hgt = cov[..., 2] / (c + 1e-4)
    X, Y = np.meshgrid(np.arange(W, dtype=F32) + 0.5, np.arange(H, dtype=F32) + 0.5)
    s_, t_ = geo.inv(X, Y)
    return dict(cov=np.maximum(c, rach), bri=np.where(c > 0.02, bri, 1.0), hgt=np.where(c > 0.02, hgt, 0.0), rach=rach, s=s_, t=t_)


def feather_finish(name, fd, tone, rough0=0.55, nstr=3.5, vane_bulge=0.18, wfun=None, geo=None):
    cov = fd["cov"]; H, W = cov.shape
    bri = fd["bri"]; rach = fd["rach"]
    col = tone * (0.70 + 0.30 * (bri - 0.78) / 0.22)[..., None] if tone.ndim == 3 else tone * (0.70 + 0.30 * (bri - 0.78) / 0.22)
    if col.ndim == 2: col = gray(col)
    # relief: barbs as rounded ridges + the quill; a gentle bulge across the vane
    t = fd["t"]; s = fd["s"]
    wl = np.maximum(wfun(1, s), 1.0) if wfun else np.full_like(s, 100.0)
    wr = np.maximum(wfun(-1, s), 1.0) if wfun else wl
    wsd = np.where(t > 0, wl, wr)
    bulge = vane_bulge * (1 - np.clip(np.abs(t) / wsd, 0, 1) ** 1.5)
    h = gblur(cov * (0.30 + 0.55 * fd["hgt"]), 0.55) + rach * 0.9 + bulge * cov
    h = gblur(h, 0.45)
    ao = np.clip(0.55 + 0.45 * ss(0.30, 0.95, h), 0, 1) * (1 - 0.0)
    ao = np.where(rach > 0.2, 1.0, ao)
    rough = rough0 + 0.10 * (fd["bri"] < 0.85) + 0.08 * (fbm(24, 2, 3, w=W, h=H) - 0.5)
    alpha = np.clip(cov * 1.15 - 0.02, 0, 1)
    col = bleed(np.clip(col, 0, 1), alpha)
    nrm = normal(h, nstr, wrap=False)
    outside = (alpha < 0.05)[..., None]
    nrm = np.where(outside, np.array([0.5, 0.5, 1.0], F32), nrm)
    ao = np.where(alpha < 0.05, 1.0, ao)
    finish(name, h, col, np.where(alpha < 0.05, 0.6, rough), 0.0, ao=ao, alpha=alpha, nrm=nrm, wrap=False)


def _pheasant_tone(geo, fd, W, H, seed):
    s, t = fd["s"], fd["t"]; L = geo.L
    n1 = fbm(10, 4, seed, w=W, h=H); n2 = fbm(48, 3, seed + 1, w=W, h=H); n3 = fbm(90, 2, seed + 2, w=W, h=H)
    u = np.clip(s / L, 0, 1)
    per = 86 - 22 * u
    q = (s - 0.50 * np.abs(t)) / per + 0.30 * (n1 - 0.5) + 0.07 * (n2 - 0.5)
    f = q - np.floor(q)
    bar = ss(0.02, 0.10, f) * (1 - ss(0.44, 0.56, f))
    # lighter tip, no bars in the last part
    bar = bar * (1 - ss(0.93, 0.99, u) * 0.8)
    light = 0.80 + 0.12 * (n1 - 0.5) * 2 - 0.20 * ss(0.58, 0.78, n3) * (1 - bar)
    dark = 0.13 + 0.06 * (n2 - 0.5) * 2
    base = light * (1 - bar) + dark * bar
    edge = ss(0.55, 1.0, np.abs(t) / (112.0 * (1 - 0.3 * u)))
    base = base * (1 - 0.18 * edge * (1 - bar))
    near = 1 - ss(0.0, 0.16, np.abs(t) / 112.0)                       # dark seam along the rachis
    base = base * (1 - 0.55 * near * (0.6 + 0.4 * (1 - bar)))
    return np.clip(base, 0, 1)


def _pheasant_w(side, s, L=960.0, wmax=112.0):
    u = np.clip(np.asarray(s, float) / L, 0, 1)
    w = wmax * (0.12 * (1 - u) + 0.88 * np.sin(np.pi * u ** 0.62) ** 0.85)
    return w * (0.93 if side < 0 else 1.07)


@texset("feather_pheasant", "pheasant tail feather card: barred tan feather, serrated barbs, quill", uv=(1, 1), tint="#d3ac6c", slot="helmet plume / feather cards",
        group=GRP, kind="atlas", size=(512, 1024), gray=1.0, metal_mul=0.0, rough_mul=1.0, cut=0.5)
def _feather_pheasant(name):
    W, H = 512, 1024; L = 940.0
    bend = lambda s: -34 + 84 * (np.clip(np.asarray(s, float) / L, 0, 1)) ** 1.6
    geo = Feather((256, 992), (0, -1), L, bend)
    fd = feather_card((W, H), geo, lambda sd, s: _pheasant_w(sd, s, L), seed=5, pitch=2.2, ang0=54, ang1=40, curve=12, wb_k=1.35, jit=0.07,
                      split_p=0.45, split_deg=7, tip_fade=1.0, s_start=60, rach_w=(9.0, 1.6), miss_p=0.025, group=(8, 26))
    tone = _pheasant_tone(geo, fd, W, H, 7)
    rc = np.clip(0.85 - 0.55 * ss(0.8, 1.0, fd["s"] / L), 0, 1)
    tone = np.where(fd["rach"] > 0.5, rc, tone)
    feather_finish(name, fd, tone, wfun=lambda sd, s: _pheasant_w(sd, s, L), geo=geo)


def _crane_w(side, s, L=560.0, wmax=62.0):
    u = np.clip(np.asarray(s, float) / L, 0, 1)
    w = wmax * (0.12 * (1 - u) + 0.88 * np.sin(np.pi * u ** 0.85) ** 0.85)
    if side > 0:
        w = w * 0.62
    notch = 1 - 0.28 * np.exp(-((u - 0.70) / 0.05) ** 2) * (1 if side > 0 else 0.4)
    return w * notch


@texset("feather_crane", "crane flight feather card: white, black tip, tapered and fine, on the diagonal", uv=(1, 1), tint="#f4f1ea", slot="helmet plume / feather cards",
        group=GRP, kind="atlas", size=(512, 512), gray=1.0, metal_mul=0.0, rough_mul=1.0, cut=0.5)
def _feather_crane(name):
    W = H = 512; L = 560.0
    bend = lambda s: 16 * np.sin(np.pi * np.clip(np.asarray(s, float) / L, 0, 1)) * 0.7
    geo = Feather((62, 452), (0.7071, -0.7071), L, bend)
    fd = feather_card((W, H), geo, lambda sd, s: _crane_w(sd, s, L), seed=9, pitch=1.5, ang0=44, ang1=32, curve=9, wb_k=1.45, jit=0.06,
                      split_p=0.35, split_deg=5, tip_fade=0.6, s_start=36, rach_w=(5.0, 1.0), ss_=4, miss_p=0.02, group=(8, 22))
    s, t = fd["s"], fd["t"]
    n1 = fbm(8, 4, 11, w=W, h=H); n2 = fbm(40, 3, 12, w=W, h=H)
    q = s + 0.30 * np.abs(t) + (n1 - 0.5) * 70
    tipm = ss(0.62 * L - 16, 0.62 * L + 26, q)
    white = 0.95 - 0.10 * ss(0.5, 0.8, n2) - 0.05 * (n1 - 0.5)
    tone = white * (1 - tipm) + 0.07 * tipm * (0.8 + 0.4 * n2)
    tone = np.where(fd["rach"] > 0.5, np.where(tipm > 0.5, 0.15, 0.9), tone)
    feather_finish(name, fd, tone, rough0=0.5, nstr=3.0, vane_bulge=0.12, wfun=lambda sd, s: _crane_w(sd, s, L), geo=geo)


# ====================================================================================== face decals (512 RGBA, light on transparent)
class Paint:
    """two supersampled L canvases: A = coverage (255 where painted), V = tone of the stroke on top.  Coordinates and widths are fractions of the canvas."""
    def __init__(self, n=512, ss_=3):
        self.n = n; self.ss = ss_; self.N = n * ss_
        self.A = Image.new("L", (self.N, self.N), 0); self.V = Image.new("L", (self.N, self.N), 0)
        self.da = ImageDraw.Draw(self.A); self.dv = ImageDraw.Draw(self.V)

    def _px(self, pts): return np.asarray(pts, float) * self.N

    def stroke(self, pts, widths, v=255, a=255):
        """tapered ribbon through pts; widths scalar or per point (fractions of the canvas width)"""
        P = self._px(pts)
        w = np.broadcast_to(np.asarray(widths, float), (len(P),)) * self.N
        poly = _strip(P, np.maximum(w, 0.6))
        self.da.polygon(poly, fill=int(a)); self.dv.polygon(poly, fill=int(v))
        for q in (0, -1):
            r = max(0.3, w[q] / 2)
            if w[q] > 2.0:
                self.da.ellipse([P[q][0] - r, P[q][1] - r, P[q][0] + r, P[q][1] + r], fill=int(a)); self.dv.ellipse([P[q][0] - r, P[q][1] - r, P[q][0] + r, P[q][1] + r], fill=int(v))

    def blob(self, cx, cy, rx, ry=None, v=255, a=255):
        ry = rx if ry is None else ry; N = self.N
        box = [(cx - rx) * N, (cy - ry) * N, (cx + rx) * N, (cy + ry) * N]
        self.da.ellipse(box, fill=int(a)); self.dv.ellipse(box, fill=int(v))

    def arrays(self):
        a = np.asarray(self.A.resize((self.n, self.n), Image.BOX), F32) / 255.0
        v = np.asarray(self.V.resize((self.n, self.n), Image.BOX), F32) / 255.0
        return a, np.where(a > 0.01, v / np.maximum(a, 1e-3), 0.85)


def bez(p0, p1, p2, n=64):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = (np.asarray(q, float) for q in (p0, p1, p2))
    pts = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    tg = 2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)
    return pts, tg / np.linalg.norm(tg, axis=1, keepdims=True), t[:, 0]


def decal_out(name, a, v, seed, warp_px=2.2, soft=True, grain=0.12, vlo=0.76, edge=0.0, vgain=1.0):
    """hand-painted finish: warp the shapes with noise, break up the edges, grain in the tone; light grey colour, alpha = shape"""
    n = a.shape[0]
    ox = (fbm(7, 3, seed, w=n) - 0.5) * 2 * warp_px; oy = (fbm(7, 3, seed + 1, w=n) - 0.5) * 2 * warp_px
    ox += (fbm(26, 2, seed + 2, w=n) - 0.5) * 2 * warp_px * 0.5; oy += (fbm(26, 2, seed + 3, w=n) - 0.5) * 2 * warp_px * 0.5
    a = warp(a, ox, oy); v = warp(v, ox, oy)
    g = fbm(80, 3, seed + 4, w=n)
    if edge > 0:
        a = np.clip((a + (g - 0.5) * edge - 0.5) * 2.2 + 0.5, 0, 1) if not soft else a * np.clip(1 + (g - 0.5) * edge * 2.5, 0, 1.3)
    a = np.clip(gblur(a, 0.6), 0, 1)
    tone = np.clip(vlo + (1 - vlo) * np.clip(v * vgain, 0, 1) * (1 + (g - 0.5) * grain * 2), vlo * 0.9, 1.0)
    save_png("decals/" + name, gray(tone), np.clip(a, 0, 1))


def _decal(name, desc, tint, slot):
    return texset(name, desc, uv=(1, 1), tint=tint, slot=slot, group=GRP, kind="decal", size=(512, 512), gray=1.0)


def streak_field(n, seed, along_deg, freq=60, k=3):
    """noise elongated along a direction (for finger / dry-brush streaks), 0..1"""
    z = fbm(freq, k, seed, w=n, ky=max(2, freq // 14))
    th = np.radians(along_deg)
    gx, gy = np.meshgrid(np.arange(n, dtype=F32), np.arange(n, dtype=F32))
    # rotate: sample the stretched noise at coordinates along / across the direction
    c, s_ = np.cos(th), np.sin(th)
    u = (gx - n / 2) * c + (gy - n / 2) * s_; w_ = -(gx - n / 2) * s_ + (gy - n / 2) * c
    return warp(z, (w_ + n / 2) - gx, (u + n / 2) - gy)


@_decal("scar_1", "long diagonal slash scar, raised ridge with cross stitch marks", "#c27c74", "face decal (cheek / brow)")
def _scar_1(name):
    n = 512; P = Paint(n); seed = 101; r = np.random.default_rng(seed)
    pts, tg, t = bez((0.11, 0.80), (0.44, 0.58), (0.89, 0.21))
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    wd = 0.004 + 0.020 * np.sin(np.pi * t) ** 0.55
    P.stroke(pts, wd * 2.4, v=150, a=70)                                      # soft reddened halo
    P.stroke(pts, wd, v=255, a=255)                                           # ridge
    for tt in np.linspace(0.14, 0.86, 9):                                     # cross stitch marks
        k = int(tt * 63); c = pts[k]; d = nm[k]; ln = 0.040 + 0.012 * r.random()
        sh = (r.random() - 0.5) * 0.008
        a0 = c + tg[k] * sh - d * ln; a1 = c + tg[k] * sh + d * ln
        tl = tg[k] * (r.random() - 0.5) * 0.03
        P.stroke(np.linspace(a0 - tl, a1 + tl, 6), 0.0052 * (0.8 + 0.4 * r.random()), v=215, a=235)
    a, v = P.arrays()
    # raised ridge shading: light edge towards the upper left, shadow towards the lower right
    ridge = gblur(((v > 0.97) * a).astype(F32), 1.4)
    sh = ridge - np.roll(np.roll(ridge, 2, 0), 2, 1)
    v = np.clip(0.88 + 1.1 * sh, 0.5, 1.0) * (0.92 + 0.08 * v)
    decal_out(name, a, v, seed, warp_px=2.4, edge=0.3)


@_decal("scar_2", "short deep claw scar: three parallel slashes", "#b8706a", "face decal (cheek / chest)")
def _scar_2(name):
    n = 512; P = Paint(n); seed = 111; r = np.random.default_rng(seed)
    for k in range(3):
        p0 = np.array([0.13 + 0.20 * k, 0.10 + 0.03 * k]); p2 = np.array([0.31 + 0.28 * k, 0.90 - 0.04 * k - 0.0])
        p1 = (p0 + p2) / 2 + np.array([0.10 + 0.01 * k, -0.07])
        pts, tg, t = bez(p0, p1, p2, 80)
        wd = 0.003 + 0.030 * np.sin(np.pi * t ** 0.85) ** 0.7
        P.stroke(pts, wd * 1.9, v=140, a=70)                                    # torn skin around the cut
        P.stroke(pts, wd, v=255, a=255)
        P.stroke(pts, wd * 0.30, v=0, a=255)                                  # deep groove: no light in the middle (value 0 -> dark after tint)
    a, v = P.arrays()
    # raise the lips of the cut: lighter border, darker bottom
    inner = gblur(v, 0.0)
    v = np.where(a > 0.3, np.clip(0.50 + 0.5 * v + 0.15, 0, 1), v)
    lip = gblur(a, 1.8)
    v = v * (0.75 + 0.25 * np.clip(2.0 * (a - lip) + 0.6, 0, 1.4))
    decal_out(name, a, np.clip(v, 0, 1), seed, warp_px=2.6, edge=0.35)


@_decal("scar_3", "curved old burn / cut scar, uneven edges, mottled", "#c98d84", "face decal (cheek / forehead)")
def _scar_3(name):
    n = 512; P = Paint(n); seed = 121; r = np.random.default_rng(seed)
    pts, tg, t = bez((0.14, 0.30), (0.62, 0.02), (0.84, 0.72), 120)
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    base = 0.016 + 0.040 * np.sin(np.pi * t) ** 0.8
    wob = 1 + 0.55 * (fbm(5, 3, 3, w=120, h=1)[0] - 0.5) * 2 if False else 1 + 0.45 * np.sin(t * 17 + 1.3) * np.sin(t * 5.3)
    P.stroke(pts, base * wob * 1.9, v=170, a=60)
    P.stroke(pts, base * wob, v=235, a=235)
    for k in range(34):                                                        # uneven lumps along the scar edge
        i = int(r.integers(4, 116)); side = 1 if r.random() < 0.5 else -1
        c = pts[i] + nm[i] * side * base[i] * wob[i] * (0.3 + 0.7 * r.random()) * 0.5
        P.blob(c[0], c[1], 0.006 + 0.012 * r.random(), 0.005 + 0.010 * r.random(), v=int(200 + 55 * r.random()), a=int(150 + 100 * r.random()))
    for k in range(3):                                                         # a few thin side scratches
        i = int(r.integers(30, 90)); side = 1 if k % 2 else -1
        q0 = pts[i] + nm[i] * side * base[i] * 0.8; q1 = q0 + nm[i] * side * (0.05 + 0.04 * r.random()) + tg[i] * 0.02
        P.stroke(np.linspace(q0, q1, 6), np.linspace(0.006, 0.0015, 6), v=210, a=150)
    a, v = P.arrays()
    mott = fbm(14, 4, 7, w=n)
    v = np.clip(v * (0.84 + 0.30 * gblur(mott, 2.0) * 1.4), 0, 1)
    decal_out(name, gblur(a, 0.9) * (0.82 + 0.18 * mott), v, seed, warp_px=3.4, edge=0.25, grain=0.14)


def _dry_stroke(n, p0, p1, w0, w1, seed, bow=0.0, dry=0.6, streaks=22):
    """finger / dry-brush stroke analytic: returns alpha, tone (n x n).  p0, p1 in fractions"""
    r = np.random.default_rng(seed)
    gx, gy = np.meshgrid((np.arange(n, dtype=F32) + 0.5) / n, (np.arange(n, dtype=F32) + 0.5) / n)
    p0 = np.array(p0, F32); p1 = np.array(p1, F32); d = p1 - p0; L = float(np.linalg.norm(d)); d /= L; nr = np.array([-d[1], d[0]], F32)
    u = ((gx - p0[0]) * d[0] + (gy - p0[1]) * d[1]) / L
    vv = (gx - p0[0]) * nr[0] + (gy - p0[1]) * nr[1]
    vv = vv - bow * np.sin(np.pi * np.clip(u, 0, 1)) * 4 * 0.25
    w = w0 + (w1 - w0) * np.clip(u, 0, 1)
    w = w * (1 + 0.10 * np.sin(u * 9 + seed))
    q = vv / (w / 2)                                                          # -1..1 across
    # streaks: 1D noise across the stroke, changing slowly along it
    xs = np.linspace(-1, 1, streaks * 3)
    ks = r.random((6, len(xs))).astype(F32)
    ui = np.clip(u, 0, 0.999) * 5; u0 = np.floor(ui).astype(int); fu = (ui - u0)
    qi = np.clip((q + 1) / 2 * (len(xs) - 1), 0, len(xs) - 1.001); q0 = np.floor(qi).astype(int); fq = qi - q0
    def smp(k0, k1):
        a0 = ks[k0 % 6, q0] * (1 - fq) + ks[k0 % 6, q0 + 1] * fq; a1 = ks[k1 % 6, q0] * (1 - fq) + ks[k1 % 6, q0 + 1] * fq
        return a0 * (1 - fu) + a1 * fu
    stk = smp(u0, u0 + 1)
    stk = np.clip(0.5 + (stk - 0.5) * 1.6, 0, 1)
    edge = np.clip((1 - np.abs(q)) * 4.0, 0, 1)
    # ends: round start, dry ragged end
    start = np.clip(u * L / (w * 0.55) + 0.1, 0, 1)
    endp = (1 - u) / 0.22
    dryfade = np.clip(endp + (stk - 0.5) * 2.2 * dry + 0.2, 0, 1)
    a = edge * start * np.where(u > 0.0, dryfade, 1.0) * (u <= 1.0)
    a = a * (0.72 + 0.28 * stk) ** 0.8
    tone = 0.62 + 0.38 * stk
    return np.clip(a, 0, 1), tone


@_decal("warpaint_1", "three bold diagonal finger stripes", "#b3261e", "face decal (cheek / forehead)")
def _wp1(name):
    n = 512; seed = 131
    A = np.zeros((n, n), F32); V = np.full((n, n), 0.85, F32)
    for k in range(3):
        st = np.array([0.18 + 0.21 * k, 0.14 - 0.04 * k]); en = st + np.array([0.20, 0.76 + 0.0 * k])
        a, t = _dry_stroke(n, st, en, 0.115 - 0.005 * k, 0.092, seed + k, bow=0.02 * (k - 1), dry=0.7)
        V = np.where(a > A * 0.9, t, V); A = np.maximum(A, a)
    decal_out(name, A, V, seed, warp_px=2.0, edge=0.2, grain=0.2, vlo=0.74)


@_decal("warpaint_2", "vertical stripe across the eye with dots and tapered brush flicks", "#f0ece0", "face decal (eye)")
def _wp2(name):
    n = 512; seed = 141; r = np.random.default_rng(seed)
    a, t = _dry_stroke(n, (0.5, 0.10), (0.5, 0.90), 0.11, 0.075, seed, dry=0.5)
    # taper both ends: multiply by a lens profile
    gy = (np.arange(n, dtype=F32) + 0.5)[:, None] / n
    lens = np.clip(np.abs(np.sin(np.pi * np.clip((gy - 0.10) / 0.80, 0, 1))) ** 0.35 * 1.2, 0, 1)
    A = a * lens; V = t
    P = Paint(n)
    for sd in (-1, 1):
        for k, (yy, rr) in enumerate(((0.28, 0.030), (0.50, 0.038), (0.72, 0.028))):
            cx = 0.5 + sd * (0.27 + (r.random() - 0.5) * 0.02); cy = yy + (r.random() - 0.5) * 0.03
            P.blob(cx, cy, rr * (0.9 + 0.2 * r.random()), rr * (0.9 + 0.2 * r.random()), v=int(215 + 40 * r.random()))
            for q in range(3):                                                   # drip / splash dot
                P.blob(cx + sd * (0.045 + 0.02 * r.random()) , cy + (r.random() - 0.5) * 0.07, 0.008 + 0.007 * r.random(), v=int(220 + 35 * r.random()))
        for yy, ln in ((0.38, 0.14), (0.62, 0.12)):                              # tapered flicks away from the stripe
            y0 = yy + (r.random() - 0.5) * 0.02
            P.stroke(np.linspace((0.5 + sd * 0.06, y0), (0.5 + sd * (0.06 + ln), y0 + 0.035 * (-1 if yy < 0.5 else 1)), 12), np.linspace(0.026, 0.002, 12), v=235)
    a2, v2 = P.arrays()
    V = np.where(a2 > A, v2, V); A = np.maximum(A, a2)
    decal_out(name, A, V, seed, warp_px=2.0, edge=0.2, grain=0.2, vlo=0.76)


def brow_decal(name, seed, p0, p1, p2, T, n_hair, hair_len, hair_w, ang_head, lick=0.0, base_a=0.40, head_bias=0.0, up_sign=-1):
    """eyebrow from hair strokes along a bezier centreline.  T(t): brow thickness (fraction of the canvas) along it."""
    n = 512; P = Paint(n, 3); r = np.random.default_rng(seed)
    pts, tg, t = bez(p0, p1, p2, 80)
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1) * np.where((-tg[:, 0:1] * 0 + (np.stack([-tg[:, 1], tg[:, 0]], 1))[:, 1:2]) * up_sign > 0, 1, -1)   # normal pointing up (image -y)
    Tt = T(t)
    # soft underlayer so the brow has body between the hairs
    P.stroke(pts[3:-4], Tt[3:-4] * 0.70, v=205, a=int(255 * base_a))
    for i in range(n_hair):
        tt = (r.random() ** (1.0 + head_bias) if head_bias else r.random()) * 0.97
        k = int(np.clip(tt * 79, 0, 79)); c = pts[k]; up = nm[k]; tgv = tg[k]
        o = (r.random() - 0.5) * Tt[k] * 0.95
        st = c + up * o
        th = np.radians(ang_head * (1 - tt) ** 1.3 + (r.random() - 0.5) * 14)
        dv = tgv * np.cos(th) + up * np.sin(th)
        ln = hair_len * (0.65 + 0.7 * r.random())
        lim = (Tt[k] * 0.5 * 1.08 - o) / max(np.sin(th), 0.18)
        ln = min(ln, max(lim, hair_len * 0.35) + 0.012) if o > -Tt[k] * 0.3 else ln
        mid = st + dv * ln * 0.5 + up * ln * 0.07 * (1 + r.random()); en = st + dv * ln
        hp, _, _ = bez(st, mid, en, 9)
        P.stroke(hp, np.linspace(hair_w, hair_w * 0.15, 9) * (0.75 + 0.5 * r.random()), v=int(185 + 70 * r.random()), a=255)
    for i in range(int(lick)):                                                  # flame licks along the upper edge
        tt = 0.08 + 0.80 * r.random(); k = int(tt * 79); c = pts[k]
        st = c + nm[k] * Tt[k] * 0.35; dv = tg[k] * 0.93 + nm[k] * 0.36 + nm[k] * 0.0
        ln = hair_len * (1.1 + 1.0 * r.random()) * (1 - 0.5 * tt)
        hp, _, _ = bez(st, st + dv * ln * 0.5 + nm[k] * 0.02, st + dv * ln + nm[k] * 0.025, 9)
        P.stroke(hp, np.linspace(hair_w * 1.3, hair_w * 0.12, 9), v=int(200 + 55 * r.random()), a=255)
    a, v = P.arrays()
    decal_out(name, a, v, seed, warp_px=1.6, soft=True, grain=0.18, vlo=0.74)


@_decal("brow_thin", "thin arched eyebrow, hair strokes", "#2a1d16", "face decal (brow)")
def _brow_thin(name):
    brow_decal(name, 151, (0.13, 0.60), (0.46, 0.30), (0.83, 0.59), lambda t: 0.012 + 0.032 * np.sin(np.pi * t ** 0.85) ** 0.8 + 0.012 * np.exp(-t / 0.08),
               420, 0.075, 0.0065, 65, base_a=0.35)


@_decal("brow_thick", "thick bushy eyebrow, hair strokes", "#251912", "face decal (brow)")
def _brow_thick(name):
    brow_decal(name, 161, (0.14, 0.60), (0.46, 0.34), (0.78, 0.58), lambda t: 0.028 + 0.090 * np.sin(np.pi * t ** 0.8) ** 0.75 + 0.020 * np.exp(-t / 0.10),
               1350, 0.115, 0.0105, 70, base_a=0.55, lick=0)


@_decal("brow_upswept", "upswept flame-like eyebrow tapering to the temple", "#231710", "face decal (brow)")
def _brow_up(name):
    brow_decal(name, 171, (0.12, 0.76), (0.50, 0.68), (0.82, 0.16), lambda t: 0.012 + 0.088 * (1 - t) ** 0.9 * np.sin(np.pi * np.clip(t * 0.9 + 0.12, 0, 1)) ** 0.5 + 0.01,
               1000, 0.105, 0.0095, 40, base_a=0.50, lick=34)


@_decal("wrinkle_1", "forehead lines: four soft curved horizontal creases", "#6b4a3c", "face decal (forehead)")
def _wr1(name):
    n = 512; P = Paint(n); seed = 181; r = np.random.default_rng(seed)
    ys = (0.24, 0.42, 0.60, 0.77); xs0 = (0.18, 0.12, 0.14, 0.22); xs1 = (0.82, 0.88, 0.85, 0.78)
    for k in range(4):
        x0 = xs0[k] + (r.random() - 0.5) * 0.03; x1 = xs1[k] + (r.random() - 0.5) * 0.03
        sag = 0.035 + 0.01 * r.random()
        pts, tg, t = bez((x0, ys[k] + 0.010), ((x0 + x1) / 2, ys[k] - sag), (x1, ys[k] + 0.012), 100)
        wd = 0.007 + 0.014 * np.sin(np.pi * t) ** 0.7
        # broken into 2-3 segments with small gaps
        cuts = np.sort(r.random(2) * 0.6 + 0.2) if k % 2 == 0 else np.array([0.5])
        segs = np.split(np.arange(100), [int(c * 100) for c in cuts])
        for sg in segs:
            if len(sg) < 6: continue
            sg = sg[2:-2] if len(segs) > 1 else sg
            P.stroke(pts[sg], wd[sg] * 2.2, v=170, a=int(70 + 30 * r.random()))
            P.stroke(pts[sg], wd[sg], v=255, a=int(190 + 50 * r.random()))
    a, v = P.arrays()
    decal_out(name, gblur(a, 2.0) * 1.15, gblur(v, 1.2), seed, warp_px=3.2, edge=0.18, grain=0.12, vlo=0.80)


@_decal("wrinkle_2", "crow's feet and nasolabial fold lines", "#6b4a3c", "face decal (eye corner / cheek)")
def _wr2(name):
    n = 512; P = Paint(n); seed = 191; r = np.random.default_rng(seed)
    c = np.array([0.60, 0.26])
    for k, ang in enumerate((-38, -12, 14, 40)):                                  # crow's feet: fan at the outer eye corner
        th = np.radians(ang); L = 0.26 - 0.03 * abs(k - 1.5) + 0.02 * r.random()
        end = c + L * np.array([np.cos(th), np.sin(th)])
        mid = c + 0.5 * L * np.array([np.cos(th + 0.12), np.sin(th + 0.12)])
        dirv = np.array([np.cos(th), np.sin(th)])
        pts, tg, t = bez(c + dirv * 0.030 + (0.0, (k - 1.5) * 0.012), mid, end, 40)
        P.stroke(pts, 0.017 * (1 - t) ** 0.7 + 0.004, v=255, a=255)
        P.stroke(pts, (0.017 * (1 - t) ** 0.7 + 0.004) * 2.0, v=190, a=70)
    # nasolabial fold: from the nose wing curving round the mouth corner
    pts, tg, t = bez((0.26, 0.46), (0.14, 0.62), (0.30, 0.90), 80)
    wd = 0.005 + 0.016 * np.sin(np.pi * (0.1 + 0.8 * t)) ** 0.8
    P.stroke(pts, wd * 2.4, v=170, a=70); P.stroke(pts, wd, v=255, a=235)
    pts2, tg2, t2 = bez((0.34, 0.58), (0.27, 0.70), (0.38, 0.88), 60)
    P.stroke(pts2, 0.004 + 0.007 * np.sin(np.pi * t2) ** 0.8, v=235, a=120)          # fainter second fold
    P.stroke(bez((0.46, 0.38), (0.52, 0.42), (0.62, 0.40), 30)[0], 0.003 + 0.005 * np.sin(np.pi * np.linspace(0, 1, 30)), v=230, a=100)  # eye bag
    a, v = P.arrays()
    decal_out(name, np.clip(gblur(a, 1.0) * 1.45, 0, 1), gblur(v, 1.2), seed, warp_px=3.0, edge=0.18, grain=0.12, vlo=0.80)


# ====================================================================================== beast-face relief atlas
class Relief:
    """Height-field builder for one 512 px beast face (symmetric about x = 0.5).  Coordinates are fractions of the canvas, y down.
    ell / stroke / poly add (mode "add"), carve ("sub") or raise to a level ("max") rounded shapes into self.h; sil collects the silhouette."""
    def __init__(self, S=512):
        self.S = S; self.h = np.zeros((S, S), F32); self.sil = np.zeros((S, S), F32)
        g = (np.arange(S, dtype=F32) + 0.5) / S
        self.X, self.Y = np.meshgrid(g, g)

    def cv(self): return Cv(self.S, ss=3, mirror=True)

    def _apply(self, f, amp, mode):
        if mode == "add": self.h += amp * f
        elif mode == "sub": self.h -= amp * f
        elif mode == "max": self.h = np.maximum(self.h, amp * f)
        elif mode == "set": self.h = self.h * (1 - np.clip(f, 0, 1)) + amp * np.clip(f, 0, 1)

    def ell(self, cx, cy, rx, ry, amp, p=0.5, rot=0.0, mode="add", mirror=True, sil=False):
        """analytic rounded dome on an ellipse; p = 0.5 hemisphere, 1 parabola, small = flat top with steep sides"""
        for k, (x0, rr) in enumerate(((cx, rot), (1 - cx, -rot))):
            if k == 1 and (not mirror or abs(cx - 0.5) < 1e-6): continue
            c, s_ = np.cos(rr), np.sin(rr)
            dx = self.X - x0; dy = self.Y - cy
            u = (dx * c + dy * s_) / rx; v = (-dx * s_ + dy * c) / ry
            q = u * u + v * v
            if sil: self.sil = np.maximum(self.sil, np.clip((1 - np.sqrt(q)) * min(rx, ry) * self.S + 0.5, 0, 1))
            if amp: self._apply(np.clip(1 - q, 0, 1) ** p, amp, mode)

    def layer(self, draw, amp, blur=2.0, mode="add", sil=False, shape=True):
        """draw(cv) paints a mask (mirrored); it is blurred and added / carved"""
        cv = self.cv(); draw(cv); m = cv.array()
        if sil: self.sil = np.maximum(self.sil, m)
        if amp:
            b = gblur(m, blur) if blur > 0.05 else m
            if shape: b = ss(0.02, 0.98, b)
            self._apply(b, amp, mode)
        return m

    def stroke(self, pts, w0, w1=None, amp=0.1, blur=None, mode="add", power=1.0, sil=False):
        wm = (w0(0.0) if callable(w0) else max(w0, w1 if w1 is not None else w0)) * self.S
        return self.layer(lambda c: c.curve(pts, w0, w1, 255, power=power), amp, blur if blur is not None else max(0.7, 0.2 * wm), mode, sil)

    def strokes(self, lst, amp, blur=1.5, mode="add", sil=False):
        def d(c):
            for q in lst: c.curve(q[0], q[1], q[2] if len(q) > 2 else None, 255)
        return self.layer(d, amp, blur, mode, sil)

    def flat(self, cx, cy, r, level, soft=0.012):
        """flatten the relief inside a disc to `level` (soft edge), e.g. to put a face disc over the mane roots"""
        d = np.sqrt((self.X - cx) ** 2 + (self.Y - cy) ** 2)
        self.h = self.h * ss(r, r - soft, d) * 0 + self.h * (1 - ss(r + soft, r - soft, d)) + level * ss(r + soft, r - soft, d)

    def lines(self, lst, w, amp, blur=0.8, mode="add", sil=False):
        def d(c):
            for q in lst: c.curve(q, w, w, 255)
        return self.layer(d, amp, blur, mode, sil)

    def torus(self, cx, cy, Rr, w, amp, mode="add", mirror=True, sil=False):
        """analytic ring (round cross-section): centre radius Rr, tube half width w"""
        for k, x0 in enumerate((cx, 1 - cx)):
            if k == 1 and (not mirror or abs(cx - 0.5) < 1e-6): continue
            d = np.sqrt((self.X - x0) ** 2 + (self.Y - cy) ** 2)
            f = np.clip(1 - ((d - Rr) / w) ** 2, 0, 1)
            if sil: self.sil = np.maximum(self.sil, np.clip((1 - np.abs(d - Rr) / w) * w * self.S + 0.5, 0, 1))
            self._apply(np.sqrt(f), amp, mode)

    def spiral(self, cx, cy, r0, r1, turns, w0, w1, amp, a0=0.0, cw=1, blur=1.4, mode="add", sil=False):
        return self.layer(lambda c: c.spiral(cx, cy, r0, r1, turns, w0, w1, a0, 255, cw), amp, blur, mode, sil)

    def poly(self, pts, amp, blur=2.0, mode="add", sil=False):
        return self.layer(lambda c: c.poly(pts, 255), amp, blur, mode, sil)

    def finish_sil(self):
        return np.clip(gblur(self.sil, 0.5), 0, 1)

    def base(self, bevel=7.0, dome=26.0, a_bevel=0.34, a_dome=0.22):
        sil = np.clip(self.sil, 0, 1)
        e = gblur(sil, bevel); self.h += a_bevel * ss(0.30, 0.98, e) ** 0.9 * sil
        self.h += a_dome * ss(0.0, 1.0, gblur(sil, dome)) * sil

    def finalize(self, rim=0.10, rim_at=0.80):
        """clip the relief to the silhouette and add the raised border bead"""
        sil = np.clip(self.sil, 0, 1)
        ed = gblur(sil, 3.2)
        self.h = np.maximum(self.h, 0) * ss(0.15, 0.6, ed)
        self.h += rim * np.exp(-((ed - rim_at) / 0.075) ** 2) * sil
        return self.h


def lock_pts(p0, ang, L, curl, n=14, curl2=0.0):
    """polyline of a curved lock: start p0, heading ang (rad, y down), length L, turning by `curl` rad over its length"""
    pts = [tuple(p0)]; x, y = p0
    for i in range(n):
        t = (i + 1) / n; a = ang + curl * t + curl2 * t * t
        x += np.cos(a) * L / n; y += np.sin(a) * L / n; pts.append((x, y))
    return pts


def cross_marks(pts, ts, half, w=0.006):
    """short strokes across a polyline at fractions ts (growth rings on horns, scales): returns list of stroke point lists"""
    P = np.array(pts, float); seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)]); L = cum[-1]
    out = []
    for t in ts:
        d = t * L; i = int(np.clip(np.searchsorted(cum, d) - 1, 0, len(P) - 2)); f = (d - cum[i]) / max(seg[i], 1e-9)
        c = P[i] * (1 - f) + P[i + 1] * f; tg = (P[i + 1] - P[i]) / max(seg[i], 1e-9); nm = np.array([-tg[1], tg[0]])
        hw = half * (1 - 0.55 * t)
        out.append([tuple(c - nm * hw), tuple(c + nm * hw * 0.2), tuple(c + nm * hw)])
    return out


def tufts(cv, cx, cy, rx, ry, a0, a1, n, length, sweep, wide=0.8, v=255):
    """fur tufts: triangles on an ellipse between angles a0..a1 (degrees, y down), tips swept by `sweep` degrees"""
    for a in np.linspace(a0, a1, n):
        da = abs(a1 - a0) / n * wide * 0.5
        def E(deg, k=1.0): t = np.radians(deg); return (cx + rx * k * np.cos(t), cy + ry * k * np.sin(t))
        cv.poly([E(a - da, 0.96), E(a + sweep, 1.0 + length), E(a + da, 0.96)], v)


def beast_tiger(R):
    # ---- silhouette: broad round head, round ears, swept cheek ruff locks, jaw
    ruff = []
    for k, ph in enumerate(np.linspace(122, 192, 6)):
        a = np.radians(ph); ex = 0.5 + 0.29 * np.cos(a); ey = 0.565 + 0.25 * np.sin(a)
        L = 0.155 - 0.010 * abs(k - 2.5); ang = a
        ruff.append(lock_pts((ex, ey), ang, L, -0.9))
    def sil(c):
        c.ellipse(0.5, 0.565, 0.325, 0.285)
        c.ellipse(0.25, 0.27, 0.105, 0.105)
        c.ellipse(0.5, 0.78, 0.20, 0.10)
        for q in ruff: c.curve(q, 0.085, 0.006, 255)
    R.layer(sil, 0, sil=True)
    R.base()
    for q in ruff:
        R.stroke(q, 0.075, 0.006, 0.07, blur=1.8)
        R.stroke(q[1:-3], 0.006, 0.003, 0.07, blur=0.8, mode="sub")
    # ---- ears
    R.ell(0.25, 0.27, 0.105, 0.105, 0.20, 0.5)
    R.ell(0.255, 0.285, 0.068, 0.068, 0.24, 0.6, mode="sub")
    R.ell(0.255, 0.295, 0.040, 0.040, 0.11, 0.5)
    # ---- brows (angry, sloping to the nose), forehead mark, cheek stripes
    R.stroke([(0.20, 0.50), (0.27, 0.415), (0.37, 0.41), (0.465, 0.48)], 0.066, 0.022, 0.26)
    for y, hw in ((0.275, 0.125), (0.325, 0.10), (0.375, 0.075)):
        R.stroke([(0.5 - hw, y + 0.004), (0.5, y - 0.004), (0.5 + hw, y + 0.004)], 0.026, 0.026, 0.20)
    R.stroke([(0.5, 0.255), (0.5, 0.435)], 0.030, 0.030, 0.22)
    for (p0, p1) in (((0.115, 0.455), (0.245, 0.495)), ((0.10, 0.545), (0.235, 0.56)), ((0.125, 0.64), (0.25, 0.625)), ((0.19, 0.725), (0.30, 0.675)),
                     ((0.215, 0.33), (0.30, 0.385)), ((0.33, 0.275), (0.375, 0.345)), ((0.40, 0.25), (0.43, 0.30)), ((0.15, 0.37), (0.22, 0.42))):
        R.stroke([p0, ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - 0.01), p1], 0.056, 0.008, 0.30, blur=1.2)
    # ---- eyes
    R.ell(0.350, 0.51, 0.095, 0.066, 0.26, 0.7, mode="sub", rot=0.28)
    R.ell(0.350, 0.51, 0.074, 0.050, 0.22, 0.5, rot=0.28)
    R.ell(0.352, 0.512, 0.027, 0.027, 0.26, 0.5, mode="sub")
    R.stroke([(0.265, 0.545), (0.31, 0.485), (0.37, 0.468), (0.435, 0.505)], 0.016, 0.014, 0.14, blur=1.1)
    R.stroke([(0.28, 0.555), (0.35, 0.575), (0.42, 0.56)], 0.012, 0.012, 0.10, blur=1.0)
    # ---- nose bridge and pad
    R.poly([(0.465, 0.44), (0.535, 0.44), (0.56, 0.60), (0.44, 0.60)], 0.13, blur=4.0)
    R.poly([(0.425, 0.605), (0.575, 0.605), (0.545, 0.655), (0.5, 0.685), (0.455, 0.655)], 0.26, blur=2.5)
    R.ell(0.462, 0.625, 0.018, 0.011, 0.18, 0.6, mode="sub", rot=0.4)
    R.stroke([(0.5, 0.66), (0.5, 0.715)], 0.012, 0.012, 0.14, blur=0.9, mode="sub")
    # ---- whisker pads and mouth
    R.ell(0.425, 0.73, 0.088, 0.066, 0.22, 0.5)
    for (x, y) in ((0.38, 0.715), (0.42, 0.705), (0.46, 0.72), (0.39, 0.75), (0.43, 0.752)):
        R.ell(x, y, 0.008, 0.008, 0.11, 0.5, mode="sub")
    R.ell(0.5, 0.79, 0.125, 0.052, 0.26, 0.6, mode="sub")
    R.stroke([(0.5, 0.715), (0.455, 0.75), (0.385, 0.76), (0.335, 0.79)], 0.016, 0.011, 0.14, blur=1.0, mode="sub")
    for x in (0.438, 0.562):
        R.poly([(x - 0.024, 0.752), (x + 0.024, 0.752), (x, 0.84)], 0.34, blur=1.3)
    for x in (0.475, 0.525):
        R.poly([(x - 0.012, 0.835), (x + 0.012, 0.835), (x, 0.79)], 0.24, blur=1.0)
    R.ell(0.5, 0.875, 0.10, 0.036, 0.16, 0.6)
    R.finalize()
    return R


def beast_lion(R):
    cx0, cy0 = 0.5, 0.525

    def mane(n, th0, th1, r0, r1, swirl, hook, wob, shift=0.0):
        out = []
        for k, th in enumerate(np.linspace(th0, th1, n)):
            th += shift
            a = np.radians(th); sgn = 1.0 if th < 180 else -1.0
            rr1 = r1 * (1 - wob * (k % 2))
            p0 = (cx0 + r0 * np.cos(a), cy0 + r0 * np.sin(a))
            w_ = (0.12 if k % 2 else -0.12) * sgn                 # slight S
            out.append(lock_pts(p0, a + w_ * 0.5, rr1 - r0, sgn * swirl + w_, n=16, curl2=sgn * hook - w_ * 1.6))
        return out
    outer = mane(14, 92, 268, 0.22, 0.485, 0.10, 1.10, 0.10)
    inner = mane(13, 98, 262, 0.22, 0.40, 0.10, 1.00, 0.08, shift=6.5)
    petal = lambda w0, p=1.5: (lambda t: w0 * (1 - t ** p) ** 0.9 + 0.008)
    def sil(c):
        c.ellipse(cx0, cy0, 0.29, 0.29)
        for q in outer: c.curve(q, petal(0.088), None, 255)
        for q in inner: c.curve(q, petal(0.082), None, 255)
    R.layer(sil, 0, sil=True)
    R.base(a_dome=0.08)
    for q in outer:
        R.stroke(q, petal(0.078), None, 0.16, blur=1.3)
    for q in inner:
        R.stroke(q, petal(0.072), None, 0.20, blur=1.2)
    for q in outer + inner:
        R.stroke(q[2:-3], 0.007, 0.003, 0.12, blur=0.7, mode="sub")
    # ---- face disc: flatten the mane roots under it, then raise the face
    R.flat(cx0, cy0 + 0.005, 0.262, 0.46)
    R.ell(cx0, cy0 + 0.005, 0.262, 0.262, 0.24, 0.45)
    R.torus(cx0, cy0 + 0.005, 0.252, 0.011, 0.20)
    R.ell(0.325, 0.30, 0.058, 0.058, 0.22, 0.5); R.ell(0.328, 0.31, 0.033, 0.033, 0.16, 0.6, mode="sub")
    R.stroke([(0.275, 0.475), (0.33, 0.43), (0.41, 0.435), (0.47, 0.48)], 0.060, 0.026, 0.28)
    for dy in (0.0, 0.04):
        R.stroke([(0.44, 0.385 + dy), (0.47, 0.375 + dy), (0.5, 0.38 + dy)], 0.012, 0.012, 0.13, blur=0.9, mode="sub")
    R.stroke([(0.5, 0.35), (0.5, 0.45)], 0.012, 0.012, 0.13, blur=0.9, mode="sub")
    R.ell(0.372, 0.50, 0.074, 0.050, 0.28, 0.7, mode="sub", rot=0.22)
    R.ell(0.372, 0.50, 0.056, 0.037, 0.20, 0.5, rot=0.22)
    R.ell(0.374, 0.502, 0.019, 0.019, 0.26, 0.5, mode="sub")
    R.stroke([(0.30, 0.525), (0.34, 0.48), (0.40, 0.475), (0.445, 0.51)], 0.014, 0.012, 0.14, blur=1.0)
    R.poly([(0.465, 0.455), (0.535, 0.455), (0.565, 0.59), (0.435, 0.59)], 0.13, blur=4.0)
    for dx in (0.032, 0.058):
        R.stroke([(0.5 - dx - 0.012, 0.475), (0.5 - dx, 0.535), (0.5 - dx - 0.01, 0.58)], 0.008, 0.008, 0.11, blur=0.8, mode="sub")
    R.poly([(0.415, 0.595), (0.585, 0.595), (0.595, 0.63), (0.55, 0.665), (0.5, 0.675), (0.45, 0.665), (0.405, 0.63)], 0.32, blur=2.2)
    R.ell(0.455, 0.633, 0.026, 0.014, 0.26, 0.6, mode="sub", rot=0.35)
    R.stroke([(0.5, 0.67), (0.5, 0.72)], 0.012, 0.012, 0.15, blur=0.9, mode="sub")
    R.ell(0.43, 0.72, 0.09, 0.060, 0.24, 0.5, rot=0.15)
    for (x, y) in ((0.385, 0.705), (0.425, 0.695), (0.465, 0.71), (0.395, 0.74), (0.435, 0.74)):
        R.ell(x, y, 0.008, 0.008, 0.11, 0.5, mode="sub")
    R.ell(0.5, 0.78, 0.135, 0.060, 0.32, 0.6, mode="sub")
    R.ell(0.5, 0.805, 0.075, 0.030, 0.17, 0.5)
    R.stroke([(0.5, 0.805), (0.5, 0.83)], 0.006, 0.006, 0.09, blur=0.6, mode="sub")
    for x in (0.425, 0.575):
        R.poly([(x - 0.026, 0.74), (x + 0.026, 0.74), (x, 0.827)], 0.38, blur=1.2)
    for x in (0.465, 0.535):
        R.poly([(x - 0.014, 0.835), (x + 0.014, 0.835), (x, 0.79)], 0.28, blur=1.0)
    R.finalize()
    return R


def beast_dragon(R):
    S = R.S
    horn = [(0.385, 0.30), (0.33, 0.20), (0.24, 0.12), (0.13, 0.085), (0.075, 0.03)]
    tine1 = [(0.30, 0.17), (0.295, 0.09), (0.33, 0.035)]
    tine2 = [(0.205, 0.105), (0.17, 0.035), (0.20, 0.01)]
    whisk = [(0.405, 0.665), (0.30, 0.72), (0.18, 0.70), (0.09, 0.76), (0.07, 0.86), (0.135, 0.915), (0.19, 0.87)]
    flames = []
    for k, (y0, ang, L, cur, c2) in enumerate(((0.35, 3.75, 0.20, 0.5, 1.2), (0.44, 3.45, 0.25, 0.7, 1.4), (0.54, 3.10, 0.24, -0.5, -1.3), (0.63, 2.85, 0.20, -0.6, -1.3))):
        flames.append(lock_pts((0.27, y0), ang, L, cur, n=16, curl2=c2))
    petal = lambda w0, p=1.5: (lambda t: w0 * (1 - t ** p) ** 0.9 + 0.008)
    def sil(c):
        c.ellipse(0.5, 0.40, 0.205, 0.17)
        c.ellipse(0.5, 0.55, 0.265, 0.20)
        c.ellipse(0.5, 0.70, 0.18, 0.13)
        c.ellipse(0.5, 0.83, 0.10, 0.08)
        c.curve(horn, 0.078, 0.014, 255)
        c.curve(tine1, 0.034, 0.008, 255); c.curve(tine2, 0.030, 0.008, 255)
        c.curve(whisk, 0.032, 0.008, 255)
        for q in flames: c.curve(q, petal(0.085), None, 255)
        c.poly([(0.30, 0.33), (0.20, 0.27), (0.13, 0.33), (0.16, 0.42), (0.26, 0.42)], 255)     # fin ear
    R.layer(sil, 0, sil=True)
    R.base(a_dome=0.12)
    R.stroke(horn, 0.068, 0.012, 0.20, blur=1.5)
    R.stroke(tine1, 0.026, 0.006, 0.16, blur=1.0); R.stroke(tine2, 0.022, 0.006, 0.16, blur=1.0)
    R.lines(cross_marks(horn, np.linspace(0.12, 0.85, 8), 0.030), 0.007, 0.10, blur=0.7, mode="sub")
    R.stroke(whisk, 0.026, 0.006, 0.18, blur=1.0)
    for q in flames:
        R.stroke(q, petal(0.072), None, 0.14, blur=1.3)
        R.stroke(q[2:-3], 0.006, 0.003, 0.10, blur=0.7, mode="sub")
    R.poly([(0.285, 0.345), (0.21, 0.30), (0.16, 0.345), (0.19, 0.405), (0.255, 0.405)], 0.14, blur=1.6)
    R.poly([(0.27, 0.355), (0.215, 0.325), (0.19, 0.355), (0.21, 0.385), (0.25, 0.385)], 0.14, blur=1.2, mode="sub")
    # head masses
    R.ell(0.5, 0.40, 0.19, 0.16, 0.20, 0.5)
    R.ell(0.5, 0.57, 0.24, 0.17, 0.16, 0.5)
    R.ell(0.5, 0.69, 0.17, 0.11, 0.20, 0.5)
    # forehead ridge and pearl, scales
    R.stroke([(0.5, 0.245), (0.5, 0.375)], 0.030, 0.014, 0.20)
    R.ell(0.5, 0.40, 0.030, 0.030, 0.24, 0.5)
    for row, y in enumerate(np.arange(0.225, 0.37, 0.034)):
        for x in np.arange(0.40 if row % 2 else 0.43, 0.62, 0.060):
            R.stroke([(x - 0.022, y), (x, y + 0.018), (x + 0.022, y)], 0.008, 0.008, 0.12, blur=0.7, mode="sub")
    # brows: heavy arches, ending in flame curls
    R.stroke([(0.195, 0.43), (0.235, 0.355), (0.32, 0.325), (0.41, 0.355), (0.45, 0.40)], 0.058, 0.020, 0.26)
    R.stroke([(0.195, 0.43), (0.165, 0.46), (0.15, 0.50), (0.175, 0.52)], 0.026, 0.008, 0.16, blur=1.0)
    # eyes: big and round
    R.ell(0.33, 0.445, 0.080, 0.072, 0.26, 0.7, mode="sub")
    R.ell(0.33, 0.445, 0.062, 0.058, 0.22, 0.5)
    R.ell(0.332, 0.447, 0.026, 0.030, 0.26, 0.5, mode="sub")
    R.torus(0.33, 0.445, 0.066, 0.008, 0.14)
    # snout: bulbous nose, flared nostrils, upper lip lines
    R.ell(0.5, 0.605, 0.085, 0.048, 0.28, 0.5)
    for sd in (0.425,):
        R.ell(sd, 0.608, 0.040, 0.030, 0.24, 0.6, mode="sub", rot=0.35)
        R.ell(sd - 0.012, 0.604, 0.020, 0.015, 0.10, 0.5)
    R.poly([(0.47, 0.37), (0.53, 0.37), (0.55, 0.56), (0.45, 0.56)], 0.10, blur=4.0)
    R.stroke([(0.38, 0.655), (0.44, 0.69), (0.5, 0.70)], 0.012, 0.010, 0.12, blur=0.9, mode="sub")
    # mouth: wide grin, fangs, tongue
    R.ell(0.5, 0.765, 0.15, 0.052, 0.28, 0.6, mode="sub")
    R.ell(0.5, 0.79, 0.07, 0.026, 0.15, 0.5)
    for x in (0.38, 0.62):
        R.poly([(x - 0.026, 0.725), (x + 0.026, 0.725), (x, 0.815)], 0.36, blur=1.2)
    for x in (0.455, 0.545):
        R.poly([(x - 0.015, 0.724), (x + 0.015, 0.724), (x, 0.79)], 0.26, blur=1.0)
    R.stroke([(0.5, 0.84), (0.5, 0.90)], 0.050, 0.020, 0.15)                       # beard tuft
    R.finalize()
    return R


def beast_ox(R):
    horn = [(0.325, 0.325), (0.215, 0.345), (0.115, 0.29), (0.065, 0.165), (0.115, 0.04)]
    ear = [(0.285, 0.445), (0.19, 0.405), (0.10, 0.42), (0.045, 0.465), (0.115, 0.505), (0.21, 0.51), (0.285, 0.50)]
    def sil(c):
        c.ellipse(0.5, 0.42, 0.230, 0.20)                                            # forehead
        c.poly([(0.27, 0.46), (0.73, 0.46), (0.715, 0.68), (0.67, 0.82), (0.33, 0.82), (0.285, 0.68)], 255)   # cheeks to muzzle
        c.ellipse(0.5, 0.775, 0.185, 0.118)                                          # muzzle
        c.curve(horn, 0.098, 0.012, 255)
        c.poly(ear, 255)
        c.ring(0.5, 0.865, 0.062, 0.030, 255)                                        # nose ring
        for (x, y) in ((0.435, 0.205), (0.5, 0.175)): c.ellipse(x, y, 0.058, 0.058)  # forehead tuft
    R.layer(sil, 0, sil=True)
    R.base(a_dome=0.12)
    R.stroke(horn, 0.086, 0.010, 0.20, blur=2.0)
    R.lines(cross_marks(horn, np.linspace(0.10, 0.78, 7), 0.044), 0.009, 0.10, blur=0.8, mode="sub")
    R.poly(ear, 0.14, blur=1.8)
    R.poly([(0.265, 0.455), (0.19, 0.43), (0.11, 0.445), (0.085, 0.47), (0.125, 0.49), (0.205, 0.49), (0.26, 0.485)], 0.12, blur=1.4, mode="sub")
    for dy in (-0.01, 0.0, 0.01):
        R.stroke([(0.25, 0.47 + dy), (0.18, 0.455 + dy), (0.10, 0.47 + dy)], 0.004, 0.004, 0.08, blur=0.6)
    R.ell(0.5, 0.42, 0.22, 0.19, 0.20, 0.5)
    R.ell(0.5, 0.66, 0.20, 0.19, 0.14, 0.6)
    # forehead tuft: curls
    R.ell(0.435, 0.205, 0.056, 0.056, 0.10, 0.5); R.ell(0.5, 0.175, 0.056, 0.056, 0.10, 0.5)
    R.spiral(0.435, 0.205, 0.008, 0.044, 1.9, 0.013, 0.008, 0.26, a0=0.5, cw=1, blur=0.8, mode="sub")
    R.spiral(0.5, 0.175, 0.008, 0.044, 1.9, 0.013, 0.008, 0.26, a0=1.2, cw=1, blur=0.8, mode="sub")
    for (x0, y0) in ((0.40, 0.30), (0.44, 0.29), (0.5, 0.285)):                    # hair flow on the forehead
        R.stroke(lock_pts((x0, y0), 1.7 if x0 < 0.5 else 1.57, 0.10, -0.5 if x0 < 0.5 else 0.0), 0.007, 0.003, 0.10, blur=0.7, mode="sub")
    R.stroke([(0.255, 0.465), (0.30, 0.425), (0.38, 0.42), (0.455, 0.455)], 0.056, 0.022, 0.26)
    R.ell(0.325, 0.49, 0.068, 0.054, 0.28, 0.7, mode="sub", rot=0.12)
    R.ell(0.325, 0.49, 0.050, 0.040, 0.20, 0.5, rot=0.12)
    R.ell(0.328, 0.492, 0.020, 0.024, 0.26, 0.5, mode="sub")
    R.stroke([(0.265, 0.50), (0.30, 0.46), (0.355, 0.455), (0.395, 0.485)], 0.012, 0.010, 0.13, blur=1.0)
    R.poly([(0.465, 0.36), (0.535, 0.36), (0.575, 0.67), (0.425, 0.67)], 0.13, blur=4.0)
    R.ell(0.5, 0.775, 0.16, 0.105, 0.26, 0.5)
    for sd in (0.425,):
        R.ell(sd, 0.755, 0.034, 0.048, 0.26, 0.6, mode="sub", rot=0.3)
        R.ell(sd - 0.008, 0.748, 0.012, 0.020, 0.11, 0.5)
    R.stroke([(0.5, 0.80), (0.5, 0.835)], 0.012, 0.012, 0.15, blur=0.9, mode="sub")
    R.stroke([(0.35, 0.835), (0.43, 0.858), (0.5, 0.862), (0.57, 0.858), (0.65, 0.835)], 0.012, 0.012, 0.15, blur=0.9, mode="sub")
    R.torus(0.5, 0.865, 0.062, 0.017, 0.32)
    R.ell(0.5, 0.80, 0.014, 0.014, 0.24, 0.5)
    R.finalize()
    return R


def beast_maps(R, seed):
    """relief -> (col, nrm, rough, ao, alpha) for one face: cast bronze / gold repousse (neutral grey albedo, tinted by `tint`)"""
    S = R.S
    al = R.finish_sil()
    n1 = fbm(40, 3, seed, w=S); n2 = fbm(8, 4, seed + 1, w=S); n3 = fbm(120, 2, seed + 2, w=S)
    h = R.h + (n3 - 0.5) * 0.010 + (n1 - 0.5) * 0.008                        # hammered / chased surface
    cav, edge = masks(h, 3, 20)
    cav2, _ = masks(h, 8, 60)
    grime = np.clip(cav * 2.0 + cav2 * 1.1 + ss(0.55, 0.85, n2) * 0.25 * (0.4 + cav), 0, 1)
    wear = ss(0.15, 0.7, edge * (0.6 + 0.8 * n1))
    col = np.clip(0.64 + 0.28 * wear - 0.52 * grime + 0.06 * (n1 - 0.5), 0.05, 1.0)
    rough = np.clip(0.36 + 0.20 * grime - 0.13 * wear + 0.10 * (n3 - 0.5), 0.22, 0.60)
    ao = np.clip(1 - 0.80 * cav2 - 0.55 * cav, 0.1, 1)
    return col, h, rough, ao, al


@texset("beast_relief", "bronze / gold repousse beast-face medallions: tiger, lion / dragon, ox (one per 512 quarter)", uv=(1, 1), tint="#e0b050",
        slot="belly plates, shoulder beast heads", group=GRP, kind="atlas", size=(1024, 1024), gray=1.0, metal_mul=1.0, rough_mul=1.0, cut=0.5)
def _beast_relief(name):
    faces = ["tiger", "lion", "dragon", "ox"]
    cols, nrms, roughs, aos, als = [], [], [], [], []
    for k, kind in enumerate(faces):
        R = beast_face(kind)
        col, h, rough, ao, al = beast_maps(R, 31 + k)
        nrm = normal(h, 15.0, wrap=False)
        nrm = np.where((al < 0.04)[..., None], np.array([0.5, 0.5, 1.0], F32), nrm)
        c3 = bleed(gray(col), al)
        cols.append(c3); nrms.append(nrm); roughs.append(np.where(al < 0.04, 0.5, rough)); aos.append(np.where(al < 0.04, 1.0, ao)); als.append(al)
    blk = lambda L: np.concatenate([np.concatenate([L[0], L[1]], 1), np.concatenate([L[2], L[3]], 1)], 0)
    finish(name, None, blk(cols), blk(roughs), 1.0, ao=blk(aos), alpha=blk(als), nrm=blk(nrms), wrap=False)


def beast_face(kind, seed=0):
    R = Relief(512)
    {"tiger": beast_tiger, "lion": beast_lion, "dragon": beast_dragon, "ox": beast_ox}[kind](R)
    return R


# ==== END
