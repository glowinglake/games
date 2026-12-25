"""Cloth basics, fur coats, skin-like leathers and natural materials (group "fur").  System python3 + numpy + Pillow; no Blender.
Imported by texgen2.py.  Helpers: lnoise / weave2 (thread-level weave with slubs), splat (periodic painter's-algorithm strand renderer),
nmix (normal from several height layers), blur_dir (directional periodic blur)."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import texlib as T
from texlib import *

TWO_PI = 2 * np.pi
G = "fur"


# ====================================================================== helpers
def nmix(*hs):
    """OpenGL normal map from height layers [(height, slope strength), ...] (periodic)"""
    dx = 0; dy = 0
    for h, s in hs:
        dx = dx + (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * (0.5 * s)
        dy = dy + (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * (0.5 * s)
    nx = -dx; ny = dy
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + 1.0)
    return (np.stack([nx * inv, ny * inv, inv], -1) * 0.5 + 0.5).astype(F32)


def lnoise(nl, nk, seed, length=N):
    """smooth random function along each of nl lines: array (length, nl) in 0..1, periodic along the length"""
    r = np.random.default_rng(seed)
    k = r.random((nl, nk)).astype(F32)
    t = np.arange(length, dtype=F32) * nk / length
    i0 = np.floor(t).astype(int); f = t - i0; s = f * f * (3 - 2 * f); i1 = (i0 + 1) % nk
    v = k[:, i0] * (1 - s)[None, :] + k[:, i1] * s[None, :]
    return v.T.astype(F32)


def blur_dir(a, ang, s_par, s_perp):
    """periodic Gaussian blur, sigma s_par along direction ang (radians, image coords x right, y down) and s_perp across"""
    h, w = a.shape[:2]
    fx = np.fft.rfftfreq(w).astype(F32)[None, :]; fy = np.fft.fftfreq(h).astype(F32)[:, None]
    c, s = np.cos(ang), np.sin(ang)
    fp = fx * c + fy * s; fq = -fx * s + fy * c
    k = np.exp(-2 * np.pi ** 2 * ((s_par * fp) ** 2 + (s_perp * fq) ** 2)).astype(F32)
    return np.fft.irfft2(np.fft.rfft2(a) * k, s=(h, w)).astype(F32)


def streaks(seed, sx, sy, w=N, ang=None):
    """unit-variance random fibre streaks, elongated along y (sy>sx) or x; ang = direction for diagonal streaks"""
    r = np.random.default_rng(seed)
    a = r.standard_normal((w, w)).astype(F32)
    b = blur_aniso(a, sx, sy) if ang is None else blur_dir(a, ang, sy, sx)
    return b / (b.std() + 1e-6)


def nrm01(a):
    lo, hi = np.percentile(a, 1), np.percentile(a, 99)
    return np.clip((a - lo) / (hi - lo + 1e-6), 0, 1).astype(F32)


def _pattern(i, j, kind):
    if kind == "plain": return (i + j) % 2 == 0
    if kind == "twill": return ((i - j) % 4) < 2
    if kind == "satin": return ((i - 2 * j) % 5) != 0
    if kind == "basket": return ((i // 2 + j // 2) % 2) == 0
    if kind == "rib": return (i % 2 == 0) | (j % 4 != 0)
    raise ValueError(kind)


def weave2(tx, ty=None, kind="plain", seed=0, w=N, rot=0, wob=0.12, wobk=5, slub=0.5, tvar=0.3, fuzz=0.3, width=0.88,
           flat=0.0, zamp=0.35, twist=0.0, nk=9, pitch_w=0.25, wmax=0.99, fvar=1.0, fgain=1.0, gapcv=0.35, smooth=0.0, tear=None):
    """Thread level woven structure.  tx, ty = warp (vertical) / weft (horizontal) threads per tile (or rot = n for a 45 degree lattice
    with n cells per tile axis).  Height of each thread = centre line (rises where it floats over) + round (flat>0: flat strip) section; the
    pixel takes the higher of the two threads.  Returns dict H (0..1+), cv (thread brightness ~0..1), top_w (warp thread on top),
    cover (a thread is present), over, fx, fy, pw, pf, ti, tj."""
    ty = ty or tx
    gx, gy = grid(w)
    if rot:
        X = (gx + gy) * rot; Y = (gx - gy) * rot; nx_t = ny_t = rot
    else:
        X = gx * tx; Y = gy * ty; nx_t, ny_t = tx, ty
    if wob:
        X = X + wob * pnoise(wobk, wobk, seed + 1, w); Y = Y + wob * pnoise(wobk, wobk, seed + 2, w)
    i = np.floor(X).astype(int); j = np.floor(Y).astype(int)
    fx = (X - i).astype(F32); fy = (Y - j).astype(F32)
    over = _pattern(i, j, kind)
    r = np.random.default_rng(seed)
    if rot:
        ti = i % rot; tj = j % rot
        posw = ((Y + (i // rot) * rot) % (2 * rot)) / (2 * rot); posf = ((X + (j // rot) * rot) % (2 * rot)) / (2 * rot)
        ntw = ntf = rot
    else:
        ti = i % tx; tj = j % ty
        posw = (Y % ty) / ty; posf = (X % tx) / tx
        ntw, ntf = tx, ty
    rw = np.minimum((posw * w).astype(int), w - 1); rf = np.minimum((posf * w).astype(int), w - 1)
    swa = lnoise(ntw, nk, seed + 11, w)[rw, ti]; sfa = lnoise(ntf, nk, seed + 12, w)[rf, tj]       # slubs along each thread (0..1)
    tvw = r.random(ntw).astype(F32)[ti]; tvf = r.random(ntf).astype(F32)[tj]
    ww = np.clip(width + (swa - 0.5) * slub * 0.55, 0.45, wmax); wf = np.clip(width + (sfa - 0.5) * slub * 0.55, 0.45, wmax)
    if tear is not None:       # (field, threshold, per-warp-thread shift px, per-weft-thread shift px): threads are cut where the field exceeds thr
        Fz, thr, shw, shf = tear
        Fw = warp(Fz, np.zeros_like(Fz), shw[ti]); Ff = warp(Fz, shf[tj], np.zeros_like(Fz))
        ww = ww * (1 - 0.5 * ss(thr - 0.12, thr - 0.02, Fw)); wf = wf * (1 - 0.5 * ss(thr - 0.12, thr - 0.02, Ff))
    p = 2.0 + flat * 10.0
    dw = np.abs(2 * fx - 1) / ww; df = np.abs(2 * fy - 1) / wf
    pw = np.sqrt(np.clip(1 - dw ** p, 0, 1)).astype(F32); pf = np.sqrt(np.clip(1 - df ** p, 0, 1)).astype(F32)
    # thread centre line: high where the thread floats over, low where it goes under; continuous across cell borders (floats stay level)
    ow = over.astype(F32); of = (~over).astype(F32)
    ow_a = _pattern(i, j - 1, kind).astype(F32); ow_b = _pattern(i, j + 1, kind).astype(F32)
    of_a = 1 - _pattern(i - 1, j, kind).astype(F32); of_b = 1 - _pattern(i + 1, j, kind).astype(F32)
    def zc(cur, a, b, f):
        z = cur + 0.5 * (a - cur) * (1 - ss(0.0, 0.45, f)) + 0.5 * (b - cur) * ss(0.55, 1.0, f)
        return 0.30 + pitch_w * 1.6 * z - 0.07 * 0 + 0.07 * np.sin(np.pi * f) * (2 * cur - 1)
    zw = zc(ow, ow_a, ow_b, fy); zf = zc(of, of_a, of_b, fx)
    zs_w = zamp * (0.75 + 0.5 * swa); zs_f = zamp * (0.75 + 0.5 * sfa)
    Hw = np.where(pw > 0, zw + zs_w * pw, 0.0); Hf = np.where(pf > 0, zf + zs_f * pf, 0.0)
    alpha = None
    if tear is not None:
        aw = 1 - ss(thr - 0.006, thr + 0.006, Fw); af = 1 - ss(thr - 0.006, thr + 0.006, Ff)
        Hw = np.where(aw > 0.5, Hw, 0.0); Hf = np.where(af > 0.5, Hf, 0.0)
        alpha = np.maximum(np.maximum(aw * (pw > 0), af * (pf > 0)), np.minimum(aw, af)).astype(F32)
    top_w = Hw >= Hf
    H = np.maximum(Hw, Hf).astype(F32)
    cover = H > 0
    # brightness of the thread on top
    if rot:
        sw_ = streaks(seed + 21, 0.7, 7, w, ang=-np.pi / 4); sf_ = streaks(seed + 22, 0.7, 7, w, ang=np.pi / 4)
    else:
        sw_ = streaks(seed + 21, 0.6, 7, w); sf_ = streaks(seed + 22, 7, 0.6, w)
    fib = np.where(top_w, sw_, sf_)
    tvw = (tvw - 0.5) + 0.5; tvf = (tvf - 0.5) * fvar + 0.5
    tvv = np.where(top_w, tvw, tvf); slv = np.where(top_w, swa, sfa); prof = np.where(top_w, pw, pf)
    cv = 0.62 + (tvv - 0.5) * tvar * 1.6 + (slv - 0.5) * slub * 0.5 + fib * 0.05 * fuzz * 3
    if twist:
        tws = np.where(top_w, np.sin(TWO_PI * (Y * 1.4 + (fx - 0.5) * 1.1)), np.sin(TWO_PI * (X * 1.4 + (fy - 0.5) * 1.1)))
        cv = cv + twist * tws * 0.5; H = H + twist * 0.06 * tws * cover
    cv = cv * (0.62 + 0.38 * np.clip(prof, 0, 1) ** 0.6) * np.where(cover, 1.0, gapcv) * np.where(top_w, 1.0, fgain)
    if smooth: cv = gblur(cv.astype(F32), smooth); H = gblur(H, smooth * 0.7)
    return dict(tv=tvv, prof=prof, across=np.where(top_w, fx, fy), along=np.where(top_w, Y, X), tid=np.where(top_w, ti, tj + 4096), alpha=alpha, ti=ti, tj=tj, H=H, cv=cv.astype(F32), top_w=top_w, cover=cover, over=over, fx=fx, fy=fy, pw=pw, pf=pf, swa=swa, sfa=sfa, X=X, Y=Y, fib=fib)


def cloth_ao(H, k=0.9, s=1.5):
    return np.clip(0.30 + 0.95 * gblur(np.clip(H, 0, 1.2), s) * k, 0.0, 1.0).astype(F32)


# ---------------------------------------------------------------- strand renderer (periodic painter's algorithm)
class Bufs:
    def __init__(self, w=N, col=(0.1, 0.1, 0.1), h=0.0, ao=0.3):
        self.w = w
        col = np.asarray(col, F32); self.col = np.empty((w * w, 3), F32); self.col[:] = col.reshape(-1, 3) if col.ndim == 3 else col
        self.h = np.full(w * w, h, F32); self.ao = np.full(w * w, ao, F32); self.t = np.zeros(w * w, F32); self.lay = np.zeros(w * w, F32)

    def img(self):
        w = self.w
        return self.col.reshape(w, w, 3), self.h.reshape(w, w), self.ao.reshape(w, w), self.t.reshape(w, w), self.lay.reshape(w, w)


def _col3(a, n):
    a = np.asarray(a, F32)
    if a.ndim == 0: a = np.full(3, a, F32)
    return np.broadcast_to(a, (n, 3)) if a.ndim == 1 else a


def splat(B, x, y, th, L, r, c0, c1, cm=None, tm=0.6, bend=0.0, curl=0.0, wav=0.0, wphase=0.0, wfreq=2.0, rmin=0.5, rpow=0.7,
          h0=0.2, h1=0.6, a0=0.4, a1=1.0, prof=0.12, lay=0.0, step=1.0, chunk=3000, grav=0.0):
    """Draws n tapered curved strands into Bufs B, in the given order (later strands cover earlier ones).  All geometry in pixels.
    x,y root, th start angle (rad, y down), L length, r root radius, bend = total extra rotation along the strand, curl = total turns*2pi
    of a spiral (curls), wav = amplitude of a wave in the angle, c0 root colour, cm colour at t=tm, c1 tip colour, h0/h1 height at root/tip,
    a0/a1 AO at root/tip.  Every parameter is scalar or an (n,) array (colours (3,) or (n,3))."""
    w = B.w; n = len(x)
    def v(a): return np.broadcast_to(np.asarray(a, F32), (n,)).astype(F32)
    x, y, th, L, r, bend, curl, wav, wphase, wfreq, tm, h0, h1, a0, a1, lay, grav, rpow = [v(a) for a in (x, y, th, L, r, bend, curl, wav, wphase, wfreq, tm, h0, h1, a0, a1, lay, grav, rpow)]
    c0 = _col3(c0, n); c1 = _col3(c1, n); cm = (c0 + c1) * 0.5 if cm is None else _col3(cm, n)
    K = int(np.ceil(float(L.max()) / step)) + 1
    rmax = float(np.max(r))
    R = 1 if rmax <= 1.45 else (2 if rmax <= 2.45 else 3)
    offs = [(dx, dy) for dy in range(-R, R + 1) for dx in range(-R, R + 1)]
    ko = np.arange(K, dtype=F32)[None, :]
    for s0 in range(0, n, chunk):
        sl = slice(s0, min(n, s0 + chunk))
        Ls = L[sl][:, None]; t = ko * step / Ls; valid = t <= 1.0
        tc = np.minimum(t, 1.0)
        ang = th[sl][:, None] + bend[sl][:, None] * tc ** 1.5 + curl[sl][:, None] * tc + wav[sl][:, None] * np.sin(TWO_PI * wfreq[sl][:, None] * tc + wphase[sl][:, None])
        ang = ang + grav[sl][:, None] * tc * (np.pi / 2 - ang) * 0.5
        px = x[sl][:, None] + np.concatenate([np.zeros((ang.shape[0], 1), F32), np.cumsum(np.cos(ang) * step, 1)[:, :-1]], 1)
        py = y[sl][:, None] + np.concatenate([np.zeros((ang.shape[0], 1), F32), np.cumsum(np.sin(ang) * step, 1)[:, :-1]], 1)
        rr = np.maximum(r[sl][:, None] * (1 - tc) ** rpow[sl][:, None], rmin)
        w1 = np.clip(tc / tm[sl][:, None], 0, 1)[..., None]; w2 = np.clip((tc - tm[sl][:, None]) / (1 - tm[sl][:, None] + 1e-6), 0, 1)[..., None]
        cc = c0[sl][:, None, :] + (cm[sl] - c0[sl])[:, None, :] * w1 + (c1[sl] - cm[sl])[:, None, :] * w2
        hh = h0[sl][:, None] + (h1[sl] - h0[sl])[:, None] * tc
        aa = a0[sl][:, None] + (a1[sl] - a0[sl])[:, None] * tc
        ix0 = np.floor(px).astype(np.int32); iy0 = np.floor(py).astype(np.int32)
        IDX = []; CO = []; HH = []; AA = []; TT = []
        for dx, dy in offs:
            ix = ix0 + dx; iy = iy0 + dy
            d = np.sqrt((px - (ix + 0.5)) ** 2 + (py - (iy + 0.5)) ** 2)
            m = valid & (d <= rr)
            IDX.append(np.where(m, ((iy % w) * w + (ix % w)), -1)); HH.append(hh + prof * np.sqrt(np.clip(1 - (d / rr) ** 2, 0, 1)))
        # order: strand, step, stamp
        IDX = np.stack(IDX, -1); HHs = np.stack(HH, -1)
        m = IDX >= 0
        idx = IDX[m]
        B.col[idx] = np.broadcast_to(cc[:, :, None, :], IDX.shape + (3,))[m]
        B.h[idx] = HHs[m]
        B.ao[idx] = np.broadcast_to(aa[:, :, None], IDX.shape)[m]
        B.t[idx] = np.broadcast_to(tc[:, :, None], IDX.shape)[m]
        B.lay[idx] = np.broadcast_to(lay[sl][:, None, None], IDX.shape)[m]


# ====================================================================== CLOTH BASICS
@texset("satin", "plain satin: 5-harness warp-face weave, strong sheen (low roughness, streaks along the warp), soft folds baked into the normal",
        uv=(3, 3), tint="#a8b0c4", slot="silk lining, sashes, banners, robes", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=1.0,
        presets=[("satin_red", {"tint": "#9a1a1c"}), ("satin_gold", {"tint": "#d8b040"})])
def _satin(name):
    S = 7; nt = 160
    gx, gy = grid()
    X = gx * nt + 0.05 * pnoise(6, 6, S + 1); Y = gy * nt + 0.05 * pnoise(6, 6, S + 2)
    i = np.floor(X).astype(int); j = np.floor(Y).astype(int); fx = (X - i).astype(F32); fy = (Y - j).astype(F32)
    r = np.random.default_rng(S)
    tvw = r.random(nt).astype(F32)[i % nt]
    sl = lnoise(nt, 5, S + 3)[np.minimum((((Y % nt) / nt) * N).astype(int), N - 1), i % nt]
    prof = np.sqrt(np.clip(1 - (np.abs(2 * fx - 1) / 1.08) ** 5, 0, 1)).astype(F32)
    under = (((i - 2 * j) % 5) == 0).astype(F32)
    dimple = under * np.exp(-((fy - 0.5) / 0.30) ** 2)                      # interlace point: the warp thread dips under a weft
    H = 0.55 * prof * (0.92 + 0.08 * tvw) - 0.22 * dimple * prof
    # soft silk folds: long undulations baked into the normal (the light of the sheen follows them)
    f1 = fbm(2, 3, S + 3); f2 = pnoise(3, 3, S + 4); f3 = pnoise(7, 5, S + 5)
    fold = (f2 * 1.0 + f3 * 0.40 + (f1 - 0.5) * 0.5).astype(F32)
    fold = gblur(warp(fold, np.zeros_like(fold), gx * N), 3)          # long drapes running diagonally (shear by one full tile: still tiles)
    fn = fold / (np.abs(fold).max() + 1e-6)
    nrm = nmix((H, 2.2), (fold, 26.0))
    sk = streaks(S + 30, 0.6, 14.0)                                         # sheen streaks along the warp
    lum = 0.60 * (0.93 + 0.10 * tvw + 0.08 * (sl - 0.5)) * (1 + 0.025 * sk) * (1 - 0.09 * dimple) * (0.72 + 0.28 * prof ** 0.5) * (1 + 0.20 * fn)
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.26 + 0.045 * sk + 0.14 * dimple + 0.12 * (1 - prof) + 0.04 * (tvw - 0.5), 0.14, 0.7)
    ao = np.clip(0.62 + 0.38 * prof - 0.30 * dimple + 0.10 * fn, 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nrm)


@texset("hemp_coarse", "coarse hemp / sacking: plain weave 100 threads per tile, slubby irregular threads with visible gaps",
        uv=(4, 4), tint="#b09468", slot="sacks, ropes' cloth, coarse robes, bags", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.0,
        presets=[("hemp_dark", {"tint": "#6a5538"})])
def _hemp(name):
    S = 21
    W = weave2(100, 100, "plain", seed=S, wob=0.25, wobk=6, slub=0.9, tvar=0.2, fuzz=0.3, width=0.82, zamp=0.45, twist=0.22, nk=7, pitch_w=0.3)
    H = W["H"]; cover = W["cover"]
    r = np.random.default_rng(S)
    fz = gblur(r.standard_normal((N, N)).astype(F32), 0.8); fz /= fz.std()
    Hn = H + 0.035 * fz * cover
    mott = fbm(4, 4, S + 5)
    lum = np.clip(W["cv"] * (0.82 + 0.34 * mott) * (0.9 + 0.1 * fz), 0, 1)
    lum = lum * np.where(cover, 1.0, 0.45)
    col = gray(np.clip(lum * 0.95 + 0.05, 0, 1))
    ao = np.clip(cloth_ao(H, 0.9, 1.8), 0, 1)
    rough = np.clip(0.88 + 0.06 * fz + 0.04 * (W["fib"]), 0.7, 1.0)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((Hn, 5.0)))


@texset("cotton_fine", "fine plain cotton weave, 256 threads per tile, light mottling",
        uv=(5, 5), tint="#d8d2c4", slot="linings, undershirts, light robes", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=0.8,
        presets=[("cotton_dark", {"tint": "#3c4258"})])
def _cotton(name):
    S = 33
    W = weave2(256, 256, "plain", seed=S, wob=0.15, wobk=8, slub=0.35, tvar=0.10, fuzz=0.2, width=0.9, zamp=0.4, pitch_w=0.2, nk=12, gapcv=0.8, smooth=0.55)
    H = W["H"]; cover = W["cover"]
    mott = fbm(3, 5, S + 2); mott2 = fbm(10, 3, S + 3)
    lum = np.clip(W["cv"] * (0.88 + 0.22 * mott) * (0.95 + 0.1 * mott2) + 0.12, 0, 1)
    col = gray(lum)
    fuz = streaks(S + 4, 0.7, 0.7)
    ao = np.clip(cloth_ao(H, 0.8, 1.0) * 0.6 + 0.4, 0, 1)
    rough = np.clip(0.86 + 0.04 * fuz + 0.05 * (mott - 0.5), 0.7, 1.0)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((H, 3.4), (gblur(mott2, 3), 10.0)))


@texset("quilted", "diamond stitched padded cloth: puffy diamond cells, running-stitch seams, plain weave on top",
        uv=(4, 4), tint="#7a6a58", slot="padded jackets, gambesons, cushions", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.5, nrm_depth=1.2,
        presets=[("quilted_red", {"tint": "#8a2220"}), ("quilted_blue", {"tint": "#2c3f6a"})])
def _quilted(name):
    S = 41; n = 3
    gx, gy = grid()
    wob = 0.012
    A = (gx + gy) * n + wob * n * pnoise(3, 3, S + 1); B = (gx - gy) * n + wob * n * pnoise(3, 3, S + 2)
    # per-cell puff variation uses the integer cell ids (cells are periodic with the tile: ids shift by n)
    ia = np.floor(A).astype(int); ib = np.floor(B).astype(int)
    u = (A - ia) - 0.5; v = (B - ib) - 0.5
    cid = (ia % (2 * n)) * 31 + (ib % (2 * n)) * 17        # not exactly periodic for odd shifts; cells repeat with period n in both ia, ib
    cid = ((ia % n) * 7 + (ib % n) * 13)
    rr = hash01(cid, S)
    rq = ((2 * np.abs(u)) ** 3.0 + (2 * np.abs(v)) ** 3.0) ** (1 / 3.0)       # rounded-square distance from the cell centre
    pillow = np.clip(1 - rq ** 2.2, 0, 1) ** 0.6
    puff = (0.78 + 0.34 * rr) * pillow
    # soft lumpy filling
    lump = fbm(6, 3, S + 3)
    puff = puff * (0.9 + 0.2 * lump)
    ds = np.minimum(0.5 - np.abs(u), 0.5 - np.abs(v))              # distance to the seam in cell units
    seam = 1 - ss(0.0, 0.07, ds)
    # running stitch along the seam: position along the seam line
    along = np.where((0.5 - np.abs(u)) < (0.5 - np.abs(v)), B, A)
    dash = (np.abs(((along * 4.0) % 1.0) - 0.5) < 0.30).astype(F32)
    st_w = 0.020
    stitch = (1 - ss(st_w * 0.5, st_w * 1.4, ds)) * ss(0.12, 0.2, 0.30 - np.abs(((along * 4.0) % 1.0) - 0.5))
    stitch = stitch * dash
    # weave on the cells (follows the puff a little)
    W = weave2(128, 128, "plain", seed=S, wob=0.2, slub=0.4, tvar=0.12, fuzz=0.2, width=0.88, zamp=0.4, pitch_w=0.2)
    Hc = W["H"]
    H = puff * 1.0
    Hn = H * (1 - seam * 0.0)
    pinch = ss(0.02, 0.22, ds)                                         # 0 in the seam, 1 in the puff
    Hfull = puff * pinch ** 0.7
    lum = W["cv"] * (0.82 + 0.28 * Hfull) * (0.7 + 0.3 * pinch)
    lum = lum * (1 - 0.35 * seam)
    lum = np.where(stitch > 0.3, 0.80 + 0.12 * W["fib"] * 0.1, lum)
    col = gray(np.clip(lum, 0, 1))
    nrm = nmix((gblur(Hfull, 3), 36.0), (Hc, 1.6), (gblur(stitch, 0.8), 5.0))
    ao = np.clip(0.35 + 0.65 * ss(0.0, 0.3, ds) ** 0.8 * (0.8 + 0.2 * pillow), 0, 1)
    ao = np.minimum(ao, 0.55 + 0.45 * np.clip(cloth_ao(Hc, 0.9, 1.2), 0, 1))
    rough = np.clip(0.80 - 0.05 * Hfull + 0.1 * seam, 0.5, 0.95)
    finish(name, None, col, rough, 0.0, ao, nrm=nrm)


@texset("tattered", "tattered cloth for cloaks and banners: coarse weave with clustered torn holes, frayed thread ends and loose threads; col alpha = cut-out (1 cloth, 0 hole)",
        uv=(3, 3), tint="#8c7c64", slot="cloaks, banners, rags", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, cut=0.5, has_cord=0, dirt=0.7, nrm_depth=1.0,
        presets=[("tattered_dark", {"tint": "#3a3530", "cut": 0.5, "has_cord": 0})])
def _tattered(name):
    S = 55; nt = 80
    r = np.random.default_rng(S)
    a = fbm(3, 4, S + 1); b = fbm(9, 4, S + 2); c = fbm(24, 3, S + 3)
    F = 1.25 * (a - 0.5) + 0.55 * (b - 0.5) + 0.18 * (c - 0.5)
    thr = float(np.quantile(F, 0.90))
    sv = fbm(20, 3, S + 4, ky=2); sh = fbm(2, 3, S + 5, ky=20)       # torn slits along the warp and the weft, only where the cloth is worn
    F = F + 0.9 * ss(0.66, 0.72, sv) * ss(0.52, 0.64, a) + 0.9 * ss(0.68, 0.74, sh) * ss(0.52, 0.64, a)
    gx, gy = grid()
    for k in range(4):                                                   # a few large holes
        cx, cy = r.random(2); rad = r.uniform(0.05, 0.10); sq = r.uniform(0.6, 1.3)
        dx = ((gx - cx + 0.5) % 1) - 0.5; dy = ((gy - cy + 0.5) % 1) - 0.5
        d = np.sqrt(dx * dx + (dy * sq) ** 2) / rad * (0.78 + 0.5 * b)
        F = F + (thr + 0.5 - F) * np.exp(-d ** 3) * 0.95 * ss(0.0, 1.0, 1.2 - d)
    heavy = lambda n: (r.random(n) - 0.5) * 2 * (10 + 90 * r.random(n) ** 5)
    shw = heavy(nt).astype(F32); shf = heavy(nt).astype(F32)
    W = weave2(nt, nt, "plain", seed=S, wob=0.3, wobk=5, slub=1.0, tvar=0.18, fuzz=0.35, width=0.80, zamp=0.45, twist=0.2, nk=6, pitch_w=0.3, tear=(F, thr, shw, shf))
    H = W["H"]; cover = W["cover"]; alpha = W["alpha"]
    mott = fbm(4, 4, S + 5); fz = gblur(r.standard_normal((N, N)).astype(F32), 0.8); fz /= fz.std()
    edge = ss(thr - 0.07, thr - 0.0, F)                                  # near a tear: lighter, fresh fibre
    lum = W["cv"] * (0.78 + 0.42 * mott) * (0.9 + 0.1 * fz) * (1 + 0.28 * edge) * np.where(cover, 1.0, 0.5)
    lum = np.clip(lum * 0.95 + 0.04, 0, 1)
    # colour under the holes: the mean colour, so mipmaps do not bleed dark
    mean = float((lum * alpha).sum() / (alpha.sum() + 1e-6))
    lum = np.where(alpha > 0.02, lum, mean)
    col = gray(lum)
    ao = np.where(alpha > 0.02, cloth_ao(H, 0.9, 1.8), 1.0)
    rough = np.clip(0.9 + 0.05 * fz, 0.7, 1.0)
    finish(name, None, col, rough, 0.0, ao, alpha=alpha, nrm=nmix((H + 0.035 * fz * cover, 5.0)))


@texset("flag_cloth", "plain slightly worn flag cloth: fine plain weave, sun-bleached patches, a faint fold-crease grid, a few loose fibres",
        uv=(2, 2), tint="#b8a890", slot="flags, banners, war pennants", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0,
        presets=[("flag_red", {"tint": "#a8281c"}), ("flag_blue", {"tint": "#24407a"}), ("flag_yellow", {"tint": "#c8a02c"})])
def _flag(name):
    S = 63
    W = weave2(224, 224, "plain", seed=S, wob=0.1, wobk=8, slub=0.45, tvar=0.14, fuzz=0.25, width=0.9, zamp=0.4, pitch_w=0.2, nk=10, gapcv=0.8, smooth=0.5)
    H = W["H"]
    gx, gy = grid()
    bleach = ss(0.50, 0.78, fbm(3, 5, S + 2) * 0.7 + fbm(8, 3, S + 3) * 0.3)
    stain = ss(0.62, 0.85, fbm(4, 4, S + 6))
    # fold creases: a folded-flag grid (2 vertical, 3 horizontal) with wobbling, broken lines
    wv = 0.012 * pnoise(3, 6, S + 7); wh = 0.012 * pnoise(6, 3, S + 8)
    dv = np.abs(((gx + wv + 0.25) % 0.5) - 0.25); dh = np.abs(((gy + wh + 0.13) % (1 / 3.0)) - 1 / 6.0)
    sev = ss(0.35, 0.65, fbm(4, 3, S + 9)) * 0.75 + 0.1
    cr = np.maximum(np.exp(-(dv / 0.0045) ** 2), np.exp(-(dh / 0.0045) ** 2)) * sev
    sag = np.maximum(np.exp(-(dv / 0.035) ** 2), np.exp(-(dh / 0.035) ** 2)) * sev
    wr = ridge(5, 4, S + 10)
    crease_h = -0.45 * cr - 0.15 * sag + 0.10 * wr
    # frayed look: fine loose fibres lying on the cloth
    r = np.random.default_rng(S)
    Bf = Bufs(N, col=(0, 0, 0), h=0.0, ao=1.0); n = 2600
    splat(Bf, r.random(n) * N, r.random(n) * N, r.random(n) * TWO_PI, r.uniform(6, 16, n), 0.55, 0.5, 0.85, bend=r.normal(0, 1.2, n), rmin=0.4, h0=0.12, h1=0.14, prof=0.04, lay=1.0, chunk=2600)
    _, hf, _, _, lay = Bf.img()
    fib = gblur(lay, 0.45)
    lum = W["cv"] * (0.92 + 0.12 * fbm(6, 3, S + 11)) * (1 + 0.30 * bleach) * (1 - 0.22 * stain) * (1 - 0.10 * sag) * (1 + 0.06 * cr)
    lum = np.clip(lum * (1 - fib) + fib * 0.88, 0, 1)
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.86 + 0.08 * bleach - 0.10 * cr + 0.04 * fib, 0.5, 1.0)
    ao = np.clip(0.5 + 0.5 * cloth_ao(H, 0.8, 1.0) - 0.12 * sag, 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((H + 0.15 * fib, 3.0), (gblur(crease_h, 1.2), 14.0)))


# ==== END OF CLOTH (more sets are added below)


# ====================================================================== FUR
def flow_field(seed, amp=0.45, k=3, base=np.pi / 2):
    """strand flow angle (rad, image coords) at every pixel: mostly downward with smooth periodic variation"""
    return (base + amp * (pnoise(k, k, seed, N) + 0.5 * pnoise(2 * k, 2 * k, seed + 1, N))).astype(F32)


def fur_layer(B, coat, flow, rng, n, L, r, dark=0.5, mid=1.0, tm=0.55, tip=None, tipmix=0.0, tipmul=1.0, jit=0.12, spread=0.25, bend=0.2, curl=0.0,
              wav=0.0, h0=0.1, h1=0.5, a0=0.3, a1=1.0, lay=0.0, rmin=0.5, rpow=0.7, prof=0.12, gain=None, tipfrac=1.0, chunk=3000, wfreq=2.0, light=None, spiral=None):
    """One layer of strands.  coat = HxWx3 colour sampled at each root.  tip = colour the tip fades to (mixed by tipmix; tipfrac of the strands get it),
    tipmul = the tip colour multiplier of the coat colour otherwise."""
    w = B.w
    x = rng.random(n).astype(F32) * w; y = rng.random(n).astype(F32) * w
    ix = x.astype(int); iy = y.astype(int)
    th = flow[iy, ix] + rng.normal(0, spread, n).astype(F32)
    key = -(x * np.cos(th) + y * np.sin(th))
    o = np.argsort(key)                                  # lowest roots first, upper strands lie over them (shingle order)
    x, y, th, ix, iy = x[o], y[o], th[o], ix[o], iy[o]
    cr = coat[iy, ix]
    kj = (1 + rng.normal(0, jit, n)).astype(F32)[:, None]
    cr = cr * kj
    Ls = rng.uniform(L[0], L[1], n).astype(F32); rs = rng.uniform(r[0], r[1], n).astype(F32)
    c0 = cr * dark; cm = cr * mid
    c1 = cr * tipmul
    if tip is not None and tipmix > 0:
        tm_ = (rng.random(n) < tipfrac).astype(F32)[:, None] * tipmix * (0.5 + 0.5 * rng.random(n).astype(F32))[:, None]
        c1 = c1 * (1 - tm_) + np.asarray(tip, F32)[None, :] * tm_ * kj
    splat(B, x, y, th, Ls, rs, c0, c1, cm, tm, bend=(TWO_PI * rng.choice([-1, 1], n) * rng.uniform(spiral[0], spiral[1], n) if spiral else rng.normal(0, bend, n)), curl=(TWO_PI * rng.choice([-1, 1], n) * (rng.uniform(curl[0], curl[1], n) if isinstance(curl, tuple) else curl * rng.uniform(0.7, 1.3, n))) if curl else 0.0,
          wav=wav, wphase=rng.random(n) * TWO_PI, wfreq=wfreq, rmin=rmin, rpow=rpow, h0=h0, h1=h1 * rng.uniform(0.8, 1.15, n), a0=a0, a1=a1, prof=prof,
          lay=lay, chunk=chunk)


def fur_finish(name, B, rough0=0.72, nstr=9.0, blur=0.6, rough_tip=-0.08, ao_floor=0.0, ao_gamma=1.0, ao_mul=1.0):
    col, h, ao, t, lay = B.img()
    colb = gblur(col, blur); hb = gblur(h, blur * 1.2)
    ao = np.clip((gblur(ao, 1.1) * ao_mul) ** ao_gamma, ao_floor, 1)
    t = gblur(t, 1.0)
    rough = np.clip(rough0 + rough_tip * t + 0.05 * (1 - t) * (1 - ao), 0.3, 1.0)
    finish(name, None, colb, rough, 0.0, ao, nrm=nmix((hb, nstr)))


@texset("fur_wolf", "grey-brown wolf fur: darker saddle, pale underfur tips, dark-tipped guard hairs (baked colours)",
        uv=(2, 2), tint="#ffffff", slot="cloaks, collars, hides", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.12, nrm_depth=1.0)
def _fur_wolf(name):
    S = 101; rng = np.random.default_rng(S)
    sad = ss(0.47, 0.62, fbm(2, 3, S + 1) * 0.8 + fbm(5, 3, S + 6) * 0.2); mott = fbm(9, 3, S + 2)
    clump = hash01(worley(24, S + 3)["id"], S)
    light = np.array([0.55, 0.52, 0.47], F32); dark = np.array([0.25, 0.23, 0.21], F32)
    coat = mix(light, dark, sad) * (0.80 + 0.30 * mott + 0.22 * clump)[..., None]
    flow = flow_field(S, 0.5, 5)
    B = Bufs(N, col=coat * 0.34, h=0.0, ao=0.3)
    fur_layer(B, coat, flow, rng, 30000, (10, 17), (1.15, 1.4), dark=0.55, mid=1.0, tip=(0.80, 0.76, 0.66), tipmix=0.7, tipfrac=0.55, spread=0.7, bend=0.6, h0=0.04, h1=0.22, a0=0.35, a1=0.8, lay=0.0)
    fur_layer(B, coat, flow, rng, 42000, (16, 28), (1.1, 1.3), dark=0.62, mid=1.15, tm=0.6, tip=(0.86, 0.80, 0.68), tipmix=0.55, tipfrac=0.35, tipmul=0.78, spread=0.28, bend=0.45, wav=0.12, h0=0.12, h1=0.5, a0=0.45, a1=0.95, lay=0.5)
    fur_layer(B, coat, flow, rng, 3200, (30, 46), (1.3, 1.6), dark=0.7, mid=1.3, tm=0.55, tip=(0.06, 0.055, 0.05), tipmix=0.9, tipfrac=0.7, spread=0.13, bend=0.3, wav=0.25, h0=0.3, h1=0.9, a0=0.6, a1=1.0, lay=1.0, rmin=0.45)
    fur_finish(name, B, 0.74, 9.0)


@texset("fur_tiger", "tiger pelt: orange with black tapered warped stripes and cream-white patches (baked colours)",
        uv=(2, 2), tint="#ffffff", slot="cloaks, hides, trophy rugs", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=1.0)
def _fur_tiger(name):
    S = 111; rng = np.random.default_rng(S)
    gx, gy = grid()
    white = ss(0.55, 0.66, fbm(2, 3, S + 1) * 0.75 + fbm(5, 3, S + 8) * 0.25)
    ph = gx * 9 + 0.75 * pnoise(3, 4, S + 2) + 0.30 * pnoise(8, 8, S + 3) + 0.12 * pnoise(16, 16, S + 9)      # 9 warped bands across the tile
    band = 0.5 + 0.5 * np.cos(TWO_PI * ph)
    tap = ss(0.30, 0.72, fbm(3, 3, S + 4) * 0.6 + fbm(6, 4, S + 5) * 0.4)
    thr = 0.30 + 0.95 * (1 - tap) + 0.28 * white
    stripe = ss(thr, thr + 0.10, band) * (1 - 0.0 * white)
    orange = np.array([0.86, 0.43, 0.10], F32); orange2 = np.array([0.78, 0.30, 0.07], F32); cream = np.array([0.94, 0.89, 0.77], F32); black = np.array([0.05, 0.035, 0.03], F32)
    base = mix(orange, orange2, fbm(7, 3, S + 6)); base = mix(base, cream, white)
    coat = mix(base, black, stripe) * (0.88 + 0.24 * fbm(12, 3, S + 7))[..., None]
    flow = flow_field(S, 0.28, 4)
    B = Bufs(N, col=coat * 0.38, h=0.0, ao=0.3)
    fur_layer(B, coat, flow, rng, 32000, (9, 15), (1.1, 1.3), dark=0.6, mid=0.95, tm=0.6, tip=(0.95, 0.80, 0.55), tipmix=0.3, tipfrac=0.3, spread=0.4, bend=0.4, h0=0.04, h1=0.2, a0=0.35, a1=0.8, lay=0.0)
    fur_layer(B, coat, flow, rng, 46000, (14, 24), (1.05, 1.25), dark=0.7, mid=1.08, tm=0.6, tip=(0.97, 0.9, 0.7), tipmix=0.3, tipfrac=0.15, tipmul=0.9, jit=0.1, spread=0.16, bend=0.3, wav=0.08, h0=0.12, h1=0.5, a0=0.45, a1=0.95, lay=0.5)
    fur_layer(B, coat, flow, rng, 2200, (26, 36), (1.2, 1.4), dark=0.75, mid=1.1, tip=(0.0, 0.0, 0.0), tipmix=0.0, tipmul=0.95, spread=0.1, bend=0.2, wav=0.2, h0=0.3, h1=0.9, a0=0.6, a1=1.0, lay=1.0, rmin=0.45)
    fur_finish(name, B, 0.72, 9.0)


@texset("fur_leopard", "leopard pelt: golden coat with dark rosettes (broken ring of spots round a darker tan centre) and solid spots (baked colours)",
        uv=(2, 2), tint="#ffffff", slot="cloaks, hides, trophy rugs", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=1.0)
def _fur_leopard(name):
    S = 121; rng = np.random.default_rng(S)
    W1 = worley(5, S + 1, jitter=0.7)
    f1 = W1["f1"]; cid = W1["id"]
    ang = np.arctan2(W1["dy"], W1["dx"])
    rr = 0.28 + 0.07 * hash01(cid, S + 2)
    wd = 0.075 + 0.03 * hash01(cid, S + 3)
    nsp = 5 + (hash01(cid, S + 4) * 3).astype(int)
    brk = np.cos(ang * nsp + hash01(cid, S + 5) * TWO_PI + 1.2 * pnoise(14, 14, S + 6))
    ring = ss(wd * 1.1, wd * 0.35, np.abs(f1 - rr + 0.03 * pnoise(20, 20, S + 7))) * ss(-0.55, 0.05, brk)
    centre = ss(rr - wd * 0.2, rr - wd * 1.3, f1)
    W2 = worley(11, S + 8, jitter=0.9)
    spots = ss(0.22, 0.14, W2["f1"] + 0.03 * pnoise(30, 30, S + 9)) * (hash01(W2["id"], S + 10) > 0.35) * ss(rr + wd * 1.6, rr + wd * 2.4, f1)
    gold = np.array([0.80, 0.58, 0.24], F32); pale = np.array([0.92, 0.80, 0.55], F32); tan = np.array([0.62, 0.40, 0.16], F32); dk = np.array([0.07, 0.045, 0.03], F32)
    base = mix(gold, pale, ss(0.45, 0.7, fbm(3, 3, S + 11))) * (0.9 + 0.2 * fbm(10, 3, S + 12))[..., None]
    coat = mix(base, tan, centre * 0.75)
    coat = mix(coat, dk, np.maximum(ring, spots))
    flow = flow_field(S, 0.28, 4)
    B = Bufs(N, col=coat * 0.38, h=0.0, ao=0.3)
    fur_layer(B, coat, flow, rng, 32000, (9, 15), (1.1, 1.3), dark=0.6, mid=0.95, tm=0.6, tip=(0.96, 0.84, 0.58), tipmix=0.3, tipfrac=0.3, spread=0.4, bend=0.4, h0=0.04, h1=0.2, a0=0.35, a1=0.8, lay=0.0)
    fur_layer(B, coat, flow, rng, 46000, (14, 24), (1.05, 1.25), dark=0.7, mid=1.08, tm=0.6, tip=(0.97, 0.88, 0.62), tipmix=0.3, tipfrac=0.15, tipmul=0.92, jit=0.1, spread=0.16, bend=0.3, wav=0.08, h0=0.12, h1=0.5, a0=0.45, a1=0.95, lay=0.5)
    fur_layer(B, coat, flow, rng, 2200, (26, 36), (1.2, 1.4), dark=0.75, mid=1.1, tipmul=0.95, spread=0.1, bend=0.2, wav=0.2, h0=0.3, h1=0.9, a0=0.6, a1=1.0, lay=1.0, rmin=0.45)
    fur_finish(name, B, 0.72, 9.0)


@texset("fur_bear", "dark brown-black bear fur: coarse, dense, grizzled brown tips, subtle sheen (baked colours)",
        uv=(2, 2), tint="#ffffff", slot="cloaks, hides, mantles", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.15, nrm_depth=1.0)
def _fur_bear(name):
    S = 131; rng = np.random.default_rng(S)
    mott = fbm(4, 4, S + 1); clump = hash01(worley(18, S + 2)["id"], S)
    dkc = np.array([0.19, 0.135, 0.095], F32); br = np.array([0.40, 0.27, 0.16], F32)
    coat = mix(dkc, br, ss(0.35, 0.8, mott * 0.7 + fbm(10, 3, S + 3) * 0.3)) * (0.78 + 0.44 * clump)[..., None]
    flow = flow_field(S, 0.55, 4)
    B = Bufs(N, col=coat * 0.4, h=0.0, ao=0.3)
    fur_layer(B, coat, flow, rng, 26000, (12, 20), (1.4, 1.7), dark=0.6, mid=1.0, tip=(0.46, 0.33, 0.20), tipmix=0.6, tipfrac=0.5, spread=0.6, bend=0.7, h0=0.04, h1=0.25, a0=0.35, a1=0.8, lay=0.0)
    fur_layer(B, coat, flow, rng, 34000, (18, 32), (1.4, 1.7), dark=0.62, mid=1.2, tm=0.55, tip=(0.55, 0.40, 0.23), tipmix=0.7, tipfrac=0.4, spread=0.3, bend=0.5, wav=0.2, h0=0.12, h1=0.55, a0=0.45, a1=0.95, lay=0.5)
    fur_layer(B, coat, flow, rng, 6500, (28, 46), (1.6, 2.0), dark=0.7, mid=1.35, tm=0.5, tip=(0.62, 0.46, 0.27), tipmix=0.6, tipfrac=0.3, spread=0.16, bend=0.4, wav=0.3, h0=0.3, h1=0.95, a0=0.6, a1=1.0, lay=1.0, rmin=0.5)
    fur_finish(name, B, 0.66, 10.0, rough_tip=-0.16)


@texset("fur_white", "white / pale grey fox or ermine fur: fine, fluffy, wavy strands with a few dark tips (near-neutral so it also takes a tint)",
        uv=(2, 2), tint="#ffffff", slot="collars, trims, cloaks", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.1, nrm_depth=0.9,
        presets=[("fur_grey", {"tint": "#8a8a90"}), ("fur_cream", {"tint": "#f0dcb4"})])
def _fur_white(name):
    S = 141; rng = np.random.default_rng(S)
    pale = np.array([0.94, 0.925, 0.90], F32); grey = np.array([0.80, 0.79, 0.77], F32)
    coat = mix(pale, grey, ss(0.45, 0.80, fbm(3, 4, S + 1)) * 0.8) * (0.92 + 0.12 * fbm(12, 3, S + 2))[..., None]
    flow = flow_field(S, 0.7, 5)
    B = Bufs(N, col=coat * 0.55, h=0.0, ao=0.35)
    fur_layer(B, coat, flow, rng, 40000, (12, 20), (0.95, 1.15), dark=0.66, mid=1.0, tip=(0.98, 0.97, 0.95), tipmix=0.4, tipfrac=0.4, spread=0.9, bend=1.0, wav=0.4, h0=0.04, h1=0.25, a0=0.4, a1=0.85, lay=0.0, wfreq=1.5)
    fur_layer(B, coat, flow, rng, 40000, (16, 30), (0.9, 1.1), dark=0.75, mid=1.05, tm=0.6, spread=0.45, bend=0.9, wav=0.45, h0=0.12, h1=0.55, a0=0.5, a1=0.97, lay=0.5, wfreq=1.8)
    fur_layer(B, coat, flow, rng, 2600, (26, 42), (1.0, 1.2), dark=0.8, mid=1.04, tm=0.6, tip=(0.18, 0.16, 0.15), tipmix=0.95, tipfrac=0.10, spread=0.25, bend=0.7, wav=0.5, h0=0.3, h1=0.9, a0=0.65, a1=1.0, lay=1.0, rmin=0.45)
    fur_finish(name, B, 0.78, 8.0, rough_tip=-0.06, blur=0.75)


@texset("sheepskin", "curly woolly fleece: dense small curls of curled strands in clumps, cream (neutral enough to tint)",
        uv=(2, 2), tint="#ffffff", slot="linings, collars, cloaks, saddle blankets", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.2, nrm_depth=1.0,
        presets=[("sheepskin_dark", {"tint": "#6a5a4a"})])
def _sheepskin(name):
    S = 151; rng = np.random.default_rng(S)
    Wc = worley(9, S + 1, jitter=0.9)
    cl = hash01(Wc["id"], S + 2); fcl = Wc["f1"]
    cream = np.array([0.90, 0.82, 0.66], F32)
    coat = cream * (0.80 + 0.30 * cl + 0.08 * fbm(8, 3, S + 3))[..., None] * (0.80 + 0.20 * ss(0.8, 0.2, fcl))[..., None]
    flow = np.full((N, N), np.pi / 2, F32) + 1.2 * pnoise(6, 6, S + 4)
    B = Bufs(N, col=coat * 0.62, h=0.0, ao=0.4)
    fur_layer(B, coat, flow, rng, 2600, (80, 120), (4.8, 5.4), dark=0.62, mid=0.97, tm=0.5, tipmul=1.05, spread=3.0, spiral=(0.8, 1.4), h0=0.05, h1=0.40, a0=0.35, a1=0.88, lay=0.0, rmin=2.2, rpow=0.30, prof=0.4, chunk=500)
    fur_layer(B, coat, flow, rng, 3600, (54, 82), (3.6, 4.2), dark=0.68, mid=1.05, tm=0.5, tipmul=1.07, spread=3.0, spiral=(0.9, 1.6), h0=0.15, h1=0.70, a0=0.45, a1=0.96, lay=0.5, rmin=1.7, rpow=0.30, prof=0.3, chunk=500)
    fur_layer(B, coat, flow, rng, 3600, (38, 56), (2.6, 3.1), dark=0.74, mid=1.12, tm=0.5, tipmul=1.1, spread=3.0, spiral=(1.0, 1.7), h0=0.3, h1=0.95, a0=0.55, a1=1.0, lay=1.0, rmin=1.3, rpow=0.35, prof=0.25, chunk=500)
    fur_finish(name, B, 0.86, 9.0, rough_tip=-0.04)


# ==== END OF FUR
# ====================================================================== SKIN-LIKE AND LEATHER
def pebbles(k, seed, w=N, soft=0.28, jitter=0.95):
    """Worley pebble relief: height 0 in the grooves, ~1 on the cell tops (random per cell).  Returns dict h, id, f1, d (f2-f1)"""
    W = worley(k, seed, jitter=jitter, w=w)
    d = W["f2"] - W["f1"]
    top = ss(0.0, soft, d)
    cell = hash01(W["id"], seed + 5)
    return dict(h=(top * (0.78 + 0.22 * cell) * (1 - 0.18 * ss(0.0, 0.7, W["f1"]))).astype(F32), id=W["id"], f1=W["f1"], d=d, cell=cell, dx=W["dx"], dy=W["dy"])


@texset("reptile_scale", "lizard / crocodile skin: irregular hex-ish scales with raised centres and keels, large on the back, small regular rows on the belly",
        uv=(4, 4), tint="#5c6a3c", slot="boots, belts, armor panels, shields", group=G, gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.3, nrm_depth=1.0,
        presets=[("reptile_brown", {"tint": "#6a4a30"}), ("reptile_dark", {"tint": "#2c3a30"})])
def _reptile(name):
    S = 201; r = np.random.default_rng(S)
    gx, gy = grid()
    ph = gy + 0.05 * pnoise(3, 3, S + 1) + 0.025 * pnoise(8, 6, S + 2)
    m = 0.5 + 0.5 * np.sin(TWO_PI * ph)
    belly = m > 0.5                                             # False = back (large scales), True = belly (small, regular)
    edge_line = np.exp(-((m - 0.5) / 0.012) ** 2)               # the dark line where the two scalings meet
    A = worley(10, S + 3, jitter=0.9); Bw = worley(24, S + 4, jitter=0.25)
    def scales(Wd, gsoft, rad, keel, lift):
        d = Wd["f2"] - Wd["f1"]; cell = hash01(Wd["id"], S + 7)
        g = ss(0.0, gsoft, d)                                     # 0 in the groove
        dome = np.clip(1 - (Wd["f1"] / rad) ** 2, 0, 1)
        kl = np.exp(-(Wd["dx"] / 0.14) ** 2) * keel * np.clip(1 - Wd["f1"] / rad, 0, 1)
        tail = lift * ss(-0.35, 0.35, -Wd["dy"])                  # the lower (free) edge of each scale rides up over the next one
        Hh = g * (0.55 + 0.30 * dome + tail * 0.3 + kl) * (0.92 + 0.08 * cell)
        return Hh.astype(F32), g, cell, dome, tail, (g * (0.65 * dome + 0.45 * tail + 3.0 * kl)).astype(F32)
    Ha, ga, ca, da, ta, ra = scales(A, 0.12, 0.75, 0.14, 0.5); Hb, gb, cb, db, tb, rb = scales(Bw, 0.20, 0.70, 0.06, 0.4)
    sel = lambda a_, b_: np.where(belly, b_, a_)
    H = sel(Ha, Hb); Hd = sel(ra, rb); g = sel(ga, gb); cell = sel(ca, cb); dome = sel(da, db); tail = sel(ta, tb)
    micro = fbm(100, 2, S + 5); pits = fbm(200, 1, S + 6)
    H = H + 0.03 * (micro - 0.5) * g + 0.03 * (pits - 0.5) * g
    tone = fbm(3, 4, S + 8) * 0.6 + fbm(9, 3, S + 9) * 0.4
    lum = (0.52 + 0.30 * (tone - 0.5) + 0.26 * (cell - 0.5)) * (0.40 + 0.60 * g ** 0.8) * (0.70 + 0.30 * dome ** 0.8) * (1 + 0.14 * tail) * (1 - 0.8 * edge_line)
    lum = lum * (1 + 0.20 * (micro - 0.5))
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.50 + 0.30 * (1 - g) + 0.08 * (micro - 0.5) - 0.06 * dome, 0.3, 1.0)
    ao = np.clip((0.30 + 0.70 * ss(0.0, 0.35, H)) * (1 - 0.6 * edge_line), 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((gblur(H, 0.8), 4.0), (gblur(Hd, 2.5), 9.0)))


@texset("leather_dark", "tanned dark leather: fine pebbled grain, soft creases, polished high points and edge scuffs (neutral grey-brown)",
        uv=(3, 3), tint="#7a5a44", slot="belts, boots, straps, bracers", group=G, gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.35, nrm_depth=1.0,
        presets=[("leather_black", {"tint": "#2a2624"}), ("leather_red", {"tint": "#7a2e22"})])
def _leather_dark(name):
    S = 211; r = np.random.default_rng(S)
    P1 = pebbles(78, S + 1, soft=0.55); P2 = pebbles(150, S + 2, soft=0.6)
    big = fbm(3, 4, S + 3)
    rg = ridge(4, 4, S + 4, gain=0.55)
    crease = ss(0.70, 0.93, rg) * ss(0.35, 0.65, fbm(2, 3, S + 5))              # soft wrinkles where the hide folded
    crease_w = gblur(crease, 2.0)
    grain_k = 0.65 + 0.35 * ss(0.3, 0.7, fbm(3, 3, S + 6)) - 0.25 * crease_w            # grain flattens in stretched areas
    H = gblur((P1["h"] * 0.7 + P2["h"] * 0.3), 1.0) * grain_k * 0.9 - 0.55 * crease_w + 0.30 * (big - 0.5) + 0.04 * (fbm(60, 2, S + 7) - 0.5)
    wear = ss(0.58, 0.78, fbm(6, 4, S + 8) * 0.7 + fbm(24, 3, S + 9) * 0.3)
    hi = ss(0.35, 0.8, H - gblur(H, 6) + 0.5)
    polish = wear * hi
    lum = (0.46 + 0.10 * (big - 0.5) * 2) * (0.80 + 0.20 * (0.4 * P1["cell"] + 0.6) * np.clip(0.4 + gblur(P1["h"], 1.0), 0, 1.1)) * (1 - 0.30 * crease_w)
    lum = lum * (1 + 0.45 * polish) + 0.04 * polish
    col = np.stack([lum * 1.10, lum * 0.97, lum * 0.86], -1)
    rough = np.clip(0.60 - 0.28 * polish - 0.05 * P1["h"] + 0.12 * (1 - P1["h"]) + 0.05 * (big - 0.5), 0.25, 1.0)
    ao = np.clip(0.55 + 0.45 * ss(0.0, 0.5, gblur(P1["h"], 0.8)) - 0.25 * crease_w, 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((gblur(H, 0.5), 5.4)))


@texset("leather_cracked", "old dry cracked leather: dark craquelure plates with deep cracks, light edges where the dye is lost, flaked-off plates",
        uv=(3, 3), tint="#6e5240", slot="worn straps, old armor backing, shields, boots", group=G, gray=1.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.5, nrm_depth=1.1,
        presets=[("leather_cracked_black", {"tint": "#3a322c"})])
def _leather_cracked(name):
    S = 221; r = np.random.default_rng(S)
    gx, gy = grid()
    ox = (fbm(4, 3, S + 1) - 0.5) * 70; oy = (fbm(4, 3, S + 2) - 0.5) * 70
    W1 = worley(10, S + 3, jitter=1.0); 
    d1 = warp(W1["f2"] - W1["f1"], ox, oy); f1 = warp(W1["f1"], ox, oy); cid = warp(hash01(W1["id"], S + 4), ox, oy)
    cid = hash01(W1["id"], S + 4)                              # cell id unwarped (flaking is per plate)
    W2 = worley(26, S + 5, jitter=1.0)
    d2 = warp(W2["f2"] - W2["f1"], ox * 0.5, oy * 0.5)
    zone = ss(0.38, 0.65, fbm(2, 3, S + 6))                    # how far the cracking has gone
    cw = 0.035 + 0.09 * zone
    crack = 1 - ss(0.0, cw, d1)
    crack2 = (1 - ss(0.0, 0.055, d2)) * ss(0.45, 0.75, zone)
    crack = np.maximum(crack, crack2 * 0.9)
    edge = ss(cw * 3.2, cw * 0.8, d1)                         # pale rim along a crack
    flake = (cid > 0.90 - 0.10 * zone).astype(F32)
    flake = gblur(flake, 1.2)
    G1 = pebbles(70, S + 7, soft=0.32)
    plate = 0.70 + 0.12 * (1 - ss(0.0, 0.8, f1)) + 0.14 * (G1["h"] - 0.5) + 0.05 * (fbm(40, 3, S + 8) - 0.5)
    H = plate * (1 - crack) * (1 - 0.55 * flake) + 0.08 * edge * (1 - flake) - 0.0 * crack
    H = H * (1 - 0.9 * crack) + 0.03 * crack
    lum = (0.27 + 0.05 * (fbm(5, 4, S + 9) - 0.5)) * (0.72 + 0.28 * G1["h"])
    lum = lum * (1 + 1.35 * edge * (1 - crack)) * (1 - 0.88 * crack)
    lum = lum * (1 - flake) + flake * (0.42 + 0.06 * G1["cell"])
    col = np.stack([lum * 1.08, lum * 0.95, lum * 0.82], -1)
    rough = np.clip(0.80 + 0.12 * crack + 0.12 * edge - 0.12 * (1 - crack) * (1 - edge) + 0.08 * flake, 0.4, 1.0)
    ao = np.clip(0.18 + 0.82 * ss(0.0, 0.5, H) * (1 - 0.5 * crack), 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((gblur(H, 0.7), 7.5)))


# ==== END OF SKIN
# ====================================================================== NATURAL MATERIALS
@texset("straw_weave", "woven straw for hats: flat straw strips in a diagonal plain weave, split-fibre streaks, sun-bleached tone variation (baked colours)",
        uv=(6, 6), tint="#ffffff", slot="straw hats, mats, capes", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.25, nrm_depth=1.0)
def _straw(name):
    S = 301; n = 10
    W = weave2(0, 0, "plain", seed=S, rot=n, wob=0.05, wobk=4, slub=0.35, tvar=0.12, fuzz=0.3, width=0.96, flat=0.7, zamp=0.28, pitch_w=0.30, nk=5, gapcv=0.35)
    H = W["H"]; cover = W["cover"]; tv = W["tv"]; across = W["across"]
    r = np.random.default_rng(S)
    split = 0.5 + 0.5 * np.cos(TWO_PI * across * 5 + 1.5 * pnoise(12, 12, S + 2))          # fibres inside a strip
    bleach = ss(0.40, 0.72, fbm(3, 4, S + 3)) ; bleach2 = fbm(9, 3, S + 4)
    pale = np.array([0.93, 0.83, 0.54], F32); gold = np.array([0.80, 0.62, 0.30], F32); brown = np.array([0.62, 0.44, 0.22], F32)
    c = mix(gold, pale, np.clip(tv * 1.1 + 0.1, 0, 1))
    c = mix(c, brown, ss(0.08, 0.0, tv) * 0.5)
    c = mix(c, np.array([0.95, 0.90, 0.72], F32), bleach * 0.40)
    fib = W["fib"]
    lum = (0.90 + 0.14 * (bleach2 - 0.5)) * (1 + 0.06 * fib + 0.05 * (split - 0.5))
    col = c * (lum * W["cv"] / 0.62)[..., None]
    H2 = H + 0.025 * (split - 0.5) * cover + 0.012 * fib * cover
    rough = np.clip(0.66 + 0.08 * fib * 0.5 + 0.1 * (1 - cover) - 0.06 * bleach, 0.4, 1.0)
    ao = cloth_ao(H, 0.95, 1.5)
    finish(name, None, np.clip(col, 0, 1), rough, 0.0, ao, nrm=nmix((H2, 5.0)))


@texset("bamboo_weave", "woven split-bamboo strips in an over-two-under-two basket weave with node marks and fibre lines (baked pale bamboo colours)",
        uv=(4, 4), tint="#ffffff", slot="hats, baskets, mats, shields' backing", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.25, nrm_depth=1.0)
def _bamboo(name):
    S = 311; nt = 16
    W = weave2(nt, nt, "basket", seed=S, wob=0.03, wobk=4, slub=0.2, tvar=0.14, fuzz=0.2, width=0.94, flat=0.8, zamp=0.28, pitch_w=0.38, nk=4, gapcv=0.3)
    H = W["H"]; cover = W["cover"]; tv = W["tv"]
    off = hash01(W["tid"], S + 1) * 4.0
    u = ((W["along"] + off) / 4.0) % 1.0
    node = np.exp(-((u - 0.5) / 0.04) ** 2); halo = np.exp(-((u - 0.5) / 0.12) ** 2)
    fib = W["fib"]
    pale = np.array([0.84, 0.77, 0.54], F32); green = np.array([0.68, 0.71, 0.46], F32); tan = np.array([0.76, 0.62, 0.40], F32)
    c = mix(pale, green, np.clip(tv * 1.2 - 0.1, 0, 1) * 0.7)
    c = mix(c, tan, ss(0.6, 1.0, tv) * 0.5)
    c = mix(c, np.array([0.42, 0.38, 0.20], F32), node * 0.85)
    lum = (0.94 + 0.12 * (fbm(5, 3, S + 2) - 0.5)) * (1 + 0.05 * fib) * (1 + 0.10 * halo) * W["cv"] / 0.62
    col = c * lum[..., None]
    H2 = H + 0.07 * node * cover + 0.02 * fib * cover
    rough = np.clip(0.56 + 0.05 * fib + 0.12 * (1 - cover) + 0.1 * node, 0.35, 1.0)
    ao = cloth_ao(H, 0.95, 2.5)
    finish(name, None, np.clip(col, 0, 1), rough, 0.0, ao, nrm=nmix((gblur(H2, 0.6), 4.2)))


def wood_pattern(S, R, warp, knots, ring_sharp=0.2, kw=(6, 2), irregular=0.8, arch=False):
    """Ring pattern of a plank with the grain along image y (v).  Returns dict ring (0 early wood .. 1 late wood band), knot (0..1 core), p, kd."""
    gx, gy = grid()
    p = gx * R + warp[0] * pnoise(kw[0], kw[1], S) + warp[1] * pnoise(kw[0] * 2, kw[1] + 1, S + 1) + warp[2] * pnoise(kw[0] * 4, kw[1] * 3 + 1, S + 2)
    p = p + irregular * 0.5 * pnoise(3, 2, S + 3) * R * 0.04 * 6
    if arch:                                                   # cathedral figure: rings arch over a stretched centre
        xc = 0.5 + 0.06 * pnoise(2, 2, S + 9)
        p = p + R * 0.22 * np.exp(-((gx - xc) / 0.17) ** 2) * (0.5 - 0.5 * np.cos(TWO_PI * (gy + 0.15 * pnoise(2, 3, S + 10))))
    r = np.random.default_rng(S)
    kn = np.zeros((N, N), F32); kb = np.zeros((N, N), F32)
    for k in range(knots):
        cx, cy = r.random(2); rk = r.uniform(0.035, 0.06)
        dx = ((gx - cx + 0.5) % 1) - 0.5; dy = ((gy - cy + 0.5) % 1) - 0.5
        d2 = (dx / rk) ** 2 + (dy / (rk * 2.8)) ** 2
        p = p + r.uniform(1.6, 2.6) * np.exp(-d2 * 0.5) * np.sign(dx + 1e-4) ** 0
        kn = np.maximum(kn, np.exp(-(d2 * 1.8) ** 2)); kb = np.maximum(kb, np.exp(-d2 * 0.35))
    t = p % 1.0
    ring = 1 - ss(0.0, ring_sharp, t) * (1 - ss(0.80, 0.97, t))                 # thin dark band at each ring boundary, wide pale body
    late = ss(0.55, 0.95, t) * 0.5 + ring * 0.5
    return dict(late=late.astype(F32), knot=kn, knot_b=kb, p=p, t=t)


@texset("wood_dark", "dark lacquered wood: long grain along v with rings, knots and open pores under a glossy lacquer (roughness 0.25 with orange peel)",
        uv=(2, 6), tint="#ffffff", slot="spear shafts, bow limbs, furniture, scabbards", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.1, nrm_depth=0.8,
        presets=[("wood_red_lacquer", {"tint": "#e0502c"}), ("wood_black_lacquer", {"tint": "#4a4442"})])
def _wood_dark(name):
    S = 321
    Wd = wood_pattern(S, 15, (1.0, 0.35, 0.12), 2, 0.22, (5, 2))
    late = Wd["late"]; kn = Wd["knot"]; kb = Wd["knot_b"]
    pore = ss(1.9, 2.6, streaks(S + 4, 0.8, 16.0)) * (1 - 0.7 * kb)
    fibre = streaks(S + 5, 0.55, 40.0)
    light = np.array([0.34, 0.185, 0.085], F32); dark = np.array([0.12, 0.062, 0.03], F32); core = np.array([0.045, 0.02, 0.01], F32)
    c = mix(light, dark, late)
    c = c * (1 + 0.04 * fibre)[..., None] * (0.88 + 0.24 * fbm(3, 4, S + 6, ky=2))[..., None]
    c = mix(c, core, kn * 0.9)
    c = c * (1 - 0.40 * pore)[..., None]
    peel = fbm(48, 3, S + 7); peel2 = fbm(90, 2, S + 8)
    Hn = 0.5 * peel + 0.25 * peel2 - 0.15 * pore - 0.05 * late + 0.03 * fibre * 0.2
    rough = np.clip(0.25 + 0.06 * (peel - 0.5) + 0.30 * pore + 0.03 * late, 0.12, 1.0)
    ao = np.clip(1 - 0.6 * pore - 0.2 * kn, 0, 1)
    finish(name, None, np.clip(c, 0, 1), rough, 0.0, ao, nrm=nmix((gblur(Hn, 1.4), 3.2), (late * 0.05, 6.0)))


@texset("wood_light", "light pale wood: ring figure with arched grain, a knot, clearly visible open pores and fibre lines, matte (roughness 0.6)",
        uv=(2, 6), tint="#ffffff", slot="bow staffs, shields' boards, handles, furniture", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, rough_mul=1.0, dirt=0.2, nrm_depth=1.0,
        presets=[("wood_mid", {"tint": "#c89a68"}), ("wood_weathered", {"tint": "#9a9084"})])
def _wood_light(name):
    S = 331
    Wd = wood_pattern(S, 9, (0.65, 0.16, 0.035), 1, 0.30, (4, 2), arch=True)
    late = Wd["late"]; kn = Wd["knot"]; kb = Wd["knot_b"]; p = Wd["p"]
    pore = ss(1.5, 2.3, streaks(S + 4, 0.7, 12.0)) * (0.4 + 0.6 * late) * (1 - 0.6 * kb)
    fibre = streaks(S + 5, 0.5, 30.0)
    pale = np.array([0.84, 0.69, 0.47], F32); band = np.array([0.66, 0.49, 0.29], F32); core = np.array([0.34, 0.20, 0.10], F32)
    c = mix(pale, band, late * 0.8)
    c = c * (1 + 0.05 * fibre)[..., None] * (0.92 + 0.16 * fbm(3, 4, S + 6, ky=2))[..., None]
    c = mix(c, core, kn * 0.85)
    c = c * (1 - 0.40 * pore)[..., None]
    Hn = -0.35 * pore + 0.06 * late + 0.05 * fibre + 0.03 * (fbm(60, 2, S + 7) - 0.5)
    rough = np.clip(0.58 + 0.12 * pore + 0.05 * (1 - late) + 0.03 * fibre, 0.3, 1.0)
    ao = np.clip(1 - 0.55 * pore - 0.2 * kn, 0, 1)
    finish(name, None, np.clip(c, 0, 1), rough, 0.0, ao, nrm=nmix((gblur(Hn, 0.6), 5.0)))


@texset("paper_scroll", "paper / parchment scroll: fibre structure, soft mottling, foxing spots, faint fold lines, no text (baked pale colour)",
        uv=(2, 2), tint="#ffffff", slot="scrolls, banners' paper, lanterns, letters", group=G, gray=0.0, cloth=0.0, metal_mul=0.0, dirt=0.05, nrm_depth=0.9,
        presets=[("paper_old", {"tint": "#d8b880"})])
def _paper(name):
    S = 341; r = np.random.default_rng(S)
    gx, gy = grid()
    # fibres: short thin lines in all directions, light and dark
    def fibres(seed, n):
        rr = np.random.default_rng(seed)
        B = Bufs(N, col=(0, 0, 0), h=0.0, ao=1.0)
        splat(B, rr.random(n) * N, rr.random(n) * N, rr.random(n) * TWO_PI, rr.uniform(8, 34, n), 0.55, 1.0, 1.0, bend=rr.normal(0, 0.9, n), rmin=0.45, rpow=0.3, h0=0.5, h1=0.5, prof=0.0, lay=1.0, chunk=4000)
        return gblur(B.lay.reshape(N, N), 0.55)
    fl = fibres(S + 1, 14000); fd = fibres(S + 2, 14000)
    mott = fbm(3, 5, S + 3) * 0.6 + fbm(10, 4, S + 4) * 0.4
    grain = fbm(150, 2, S + 5)
    # foxing: brown blotches, clustered
    fx = Cv(N, ss=1, wrap=True); cl = fbm(3, 3, S + 6)
    placed = 0
    while placed < 340:
        x, y = r.random(2)
        if cl[int(y * N), int(x * N)] < r.uniform(0.40, 0.78): continue
        rad = r.choice([0.0016, 0.0026, 0.004, 0.007, 0.012], p=[0.30, 0.28, 0.22, 0.14, 0.06])
        fx.ellipse(x, y, rad, None, int(r.uniform(90, 255))); placed += 1
    fox = gblur(fx.array(), 1.6)
    fox2 = gblur(fox, 5.0)
    # folds: one vertical, two horizontal, wobbling and broken
    wv = 0.014 * pnoise(2, 5, S + 7); wh = 0.014 * pnoise(5, 2, S + 8)
    dv = (((gx + wv) % 1.0) - 0.5) * N                           # signed distance in px to the vertical fold (one per tile, at x = 0.5)
    dh = (((gy + wh + 0.2) % 1.0) - 0.5) * N                     # and one horizontal fold
    sev = (0.45 + 0.35 * fbm(3, 3, S + 9)) * 0.55
    def fold(d):
        a = np.abs(d)
        return (-0.22 * np.exp(-(d / 2.2) ** 2) + 0.14 * np.sign(d) * np.exp(-(d / 22.0) ** 2) * 0.6), np.exp(-(d / 2.4) ** 2), np.exp(-(d / 18.0) ** 2)
    hv, cv_, sv = fold(dv); hh, ch_, sh = fold(dh)
    Hf = (hv + hh) * sev
    crease = np.maximum(cv_, ch_) * sev; shade = np.maximum(sv, sh) * sev
    base = np.array([0.87, 0.79, 0.62], F32); stain = np.array([0.68, 0.50, 0.27], F32); fox_c = np.array([0.56, 0.36, 0.17], F32)
    c = mix(base, stain, ss(0.45, 0.75, mott) * 0.55) * (0.94 + 0.12 * grain)[..., None]
    c = c * (1 + 0.07 * fl - 0.09 * fd)[..., None]
    c = mix(c, fox_c, np.clip(fox * 0.75 + fox2 * 0.18, 0, 0.8))
    c = c * (1 - 0.10 * shade)[..., None]
    c = mix(c, np.array([0.93, 0.88, 0.74], F32), crease * 0.5)
    Hn = 0.22 * (fl - fd) + 0.05 * (grain - 0.5) + 0.04 * (mott - 0.5) + Hf * 1.0
    rough = np.clip(0.86 + 0.05 * (grain - 0.5) - 0.06 * crease, 0.5, 1.0)
    ao = np.clip(1 - 0.12 * crease - 0.08 * shade + 0.06 * (fl - fd), 0, 1)
    finish(name, None, np.clip(c, 0, 1), rough, 0.0, ao, nrm=nmix((gblur(Hn, 0.5), 5.0), (gblur(Hf, 1.0), 9.0)))


@texset("rope_cord", "twisted 3-strand rope running along v: two parallel ropes fill the tile width, twisted strands with counter-twisted fibres and fuzz (neutral grey for tinting)",
        uv=(4, 4), tint="#a89060", slot="ropes, cords, bowstrings, tassel cords, lashings", group=G, gray=1.0, cloth=1.0, metal_mul=0.0, dirt=0.3, nrm_depth=1.0,
        presets=[("rope_red", {"tint": "#8a1c14"}), ("rope_dark", {"tint": "#4a3c2a"})])
def _rope(name):
    S = 351; nt = 1
    gx, gy = grid()
    rid = np.floor(gx * 2).astype(int)
    u = ((gx * 2) % 1.0) * 2 - 1                                       # -1 .. 1 across each rope
    th = np.arcsin(np.clip(u, -0.999, 0.999))                          # azimuth on the rope surface (front half)
    yy = gy + 0.010 * pnoise(2, 4, S + 1) + 0.005 * pnoise(5, 9, S + 2)     # slightly irregular lay
    best = np.full((N, N), 9.0, F32); bid = np.zeros((N, N), int); bd = np.zeros((N, N), F32)
    for k in range(3):
        phi = TWO_PI * nt * yy + TWO_PI * k / 3.0 + (rid % 2) * 0.9      # the second rope is out of phase
        d = (th - phi + np.pi) % TWO_PI - np.pi                       # signed angular distance to strand k centre
        ad = np.abs(d)
        m = ad < best
        best = np.where(m, ad, best); bid = np.where(m, k, bid); bd = np.where(m, d, bd)
    s_ = np.clip(bd / (np.pi / 3.0), -1, 1)                            # -1 .. 1 across the strand (nearest strand)
    prof = np.cos(s_ * np.pi / 2) ** 0.8
    cyl = np.sqrt(np.clip(1 - u ** 2, 0, 1))
    edge = ss(0.02, 0.24, 1 - np.abs(u))
    # fibres: a strand-space streak texture (streaks along the strand), sheared so the fibres twist against the strand lay
    St = streaks(S + 4, 5.0, 45.0); St2 = streaks(S + 6, 1.6, 14.0)
    sy = ((yy % 1.0) * N).astype(int) % N
    ux = ((s_ * 0.5 + 0.5) + bid + 3 * rid) / 6.0
    sx = ((ux % 1.0) * N).astype(int) % N
    fib = St[sy, sx]; fib2 = St2[sy, sx]
    lay_lines = 0.5 + 0.5 * np.cos(TWO_PI * (4.0 * (s_ * 0.5 + 0.5) + 6.0 * yy + 0.15 * bid))      # twisted yarn lines inside each strand (counter lay)
    lay_lines = ss(0.55, 0.95, lay_lines) * prof
    sb = np.array([0.0, 0.06, -0.05], F32)[bid] + 0.10 * (lnoise(6, 6, S + 5)[np.minimum((yy % 1 * N).astype(int), N - 1), (rid * 3 + bid) % 6] - 0.5)
    H = cyl * (0.30 + 0.70 * prof ** 1.1) * edge ** 0.5
    H = H + 0.03 * lay_lines + 0.025 * fib * prof + 0.012 * fib2 * prof
    rr = np.random.default_rng(S)
    n = 3500; B = Bufs(N, col=(0, 0, 0), h=0.0, ao=1.0)
    splat(B, rr.random(n) * N, rr.random(n) * N, rr.normal(np.pi / 2 - 0.9, 0.45, n), rr.uniform(6, 16, n), 0.5, 1.0, 1.0, bend=rr.normal(0, 0.6, n), rmin=0.4, rpow=0.3, h0=0.5, h1=0.5, prof=0.0, lay=1.0, chunk=4000)
    fz = gblur(B.lay.reshape(N, N), 0.5) * (np.abs(u) < 0.995) * 0.55
    lum = (0.58 + sb + 0.07 * fib + 0.04 * fib2 - 0.10 * lay_lines) * (0.18 + 0.82 * (0.6 * prof ** 0.7 + 0.4 * cyl)) * (0.35 + 0.65 * edge) * (0.40 + 0.60 * ss(0.0, 0.45, prof))
    lum = lum * (1 - fz) + fz * np.clip(lum * 1.6 + 0.1, 0, 1)
    gap = 1 - ss(0.0, 0.05, 1 - np.abs(u))                              # the dark crack between two ropes (also the tile seam): constant, so it tiles exactly
    lum = lum * (1 - gap) + 0.05 * gap
    col = gray(np.clip(lum, 0, 1))
    rough = np.clip(0.88 + 0.04 * fib - 0.04 * prof, 0.6, 1.0) * (1 - gap) + 0.92 * gap
    ao = np.clip(0.15 + 0.85 * (0.35 * prof + 0.65 * cyl) ** 1.4 * edge ** 0.7, 0, 1)
    finish(name, None, col, rough, 0.0, ao, nrm=nmix((gblur(H, 0.5), 9.0), (fz * 0.1, 3.0)))


# ==== END OF NATURAL (all sets registered)
