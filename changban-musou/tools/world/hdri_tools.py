"""Radiance .hdr (RGBE) tools for the world HDRIs: read, write (RLE), tonemap, sun/ambient analysis.  python3 -I only.
Godot equirect mapping:  u = atan2(x, -z) / 2pi + 0.5,  v = acos(y) / pi   (x right, y up, -z forward)

  hdri_tools.py analyse <in.hdr> <out.json>            sun_dir / sun_color / sun_irradiance / ambient_color / has_sun
  hdri_tools.py sheet <out.png> <a.hdr> <b.hdr> ...    tonemapped contact sheet with the analysed sun position marked
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw

CONE_DEG = 20.0   # half angle of the cone used for the sun irradiance


def read_hdr(path):
    f = open(path, "rb")
    while True:
        l = f.readline()
        if l.strip() == b"":
            break
    res = f.readline().split()
    h, w = int(res[1]), int(res[3])
    data = np.frombuffer(f.read(), dtype=np.uint8)
    out = np.zeros((h, w, 4), np.uint8)
    p = 0
    for y in range(h):
        assert data[p] == 2 and data[p + 1] == 2, "only new-style RLE .hdr is supported"
        p += 4
        for c in range(4):
            x = 0
            while x < w:
                n = int(data[p]); p += 1
                if n > 128:
                    n -= 128; out[y, x:x + n, c] = data[p]; p += 1
                else:
                    out[y, x:x + n, c] = data[p:p + n]; p += n
                x += n
    e = out[..., 3].astype(np.int32)
    scale = np.where(e == 0, 0.0, np.ldexp(1.0, e - 136))
    return out[..., :3].astype(np.float32) * scale[..., None].astype(np.float32)


def to_rgbe(img):
    m = img.max(axis=2)
    mant, ex = np.frexp(np.maximum(m, 1e-32))
    scale = np.where(m < 1e-32, 0.0, mant * 256.0 / np.maximum(m, 1e-32))
    rgb = np.clip(img * scale[..., None], 0, 255).astype(np.uint8)
    e = np.where(m < 1e-32, 0, ex + 128).astype(np.uint8)
    return np.dstack([rgb, e])


def write_hdr(path, img):
    """new-style RLE Radiance file (what Godot and Poly Haven use)."""
    h, w, _ = img.shape
    rgbe = to_rgbe(img.astype(np.float32))
    out = bytearray(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n" + f"-Y {h} +X {w}\n".encode())
    for y in range(h):
        out += bytes([2, 2, w >> 8, w & 255])
        for c in range(4):
            row = rgbe[y, :, c]
            x = 0
            while x < w:
                # run of equal bytes?
                r = 1
                while x + r < w and r < 127 and row[x + r] == row[x]:
                    r += 1
                if r >= 4:
                    out += bytes([128 + r, int(row[x])]); x += r
                else:
                    s = x; x += 1
                    while x < w and x - s < 128:
                        r = 1
                        while x + r < w and r < 4 and row[x + r] == row[x]:
                            r += 1
                        if r >= 4:
                            break
                        x += 1
                    out += bytes([x - s]) + bytes(row[s:x].tolist())
    open(path, "wb").write(bytes(out))


def lum(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def tonemap(img, key=0.18, white=None):
    L = lum(img)
    avg = math.exp(np.mean(np.log(np.clip(np.minimum(L, np.percentile(L, 99.5)), 1e-4, None))))
    x = img * (key / max(avg, 1e-6))
    x = x / (1.0 + x)
    x = np.clip(x, 0, 1) ** (1 / 2.2)
    return (x * 255).astype(np.uint8)


def dirs(h, w):
    v = (np.arange(h) + 0.5) / h
    u = (np.arange(w) + 0.5) / w
    th = v * math.pi
    ph = (u - 0.5) * 2 * math.pi
    y = np.cos(th)[:, None] * np.ones((1, w))
    s = np.sin(th)[:, None]
    x = s * np.sin(ph)[None, :]
    z = -s * np.cos(ph)[None, :]
    d = np.stack([x, y, z], -1).astype(np.float64)
    dom = ((2 * math.pi / w) * (math.pi / h) * np.sin(th))[:, None] * np.ones((1, w))
    return d, dom


def dir_to_uv(d):
    u = math.atan2(d[0], -d[2]) / (2 * math.pi) + 0.5
    v = math.acos(max(-1, min(1, d[1]))) / math.pi
    return u, v


def downsample(img, w=1024):
    h0, w0, _ = img.shape
    f = w0 // w
    if f <= 1:
        return img
    return img[: h0 // f * f, : w0 // f * f].reshape(h0 // f, f, w0 // f, f, 3).mean(axis=(1, 3))


def analyse(img):
    small = downsample(img, 1024)
    h, w, _ = small.shape
    d, dom = dirs(h, w)
    L = lum(small)
    # smoothed peak (3x3 box) so one hot pixel cannot win
    k = np.pad(L, 1, mode="edge")
    Ls = sum(k[i:i + h, j:j + w] for i in range(3) for j in range(3)) / 9.0
    up = d[..., 1] > 0.05
    med = float(np.median(L[up]))
    j, i = np.unravel_index(np.argmax(np.where(up, Ls, 0)), Ls.shape)
    peak = float(Ls[j, i])
    s0 = d[j, i]
    has_sun = peak / max(med, 1e-6) > 20.0   # a visible sun or moon: clear peak over the median sky
    cosang = lambda c: np.clip((d * c).sum(-1), -1, 1)
    if has_sun:
        reg = (cosang(s0) > math.cos(math.radians(12))) & (Ls >= 0.35 * peak)
        wgt = (L * dom * reg)
        sd = (d * wgt[..., None]).sum((0, 1))
        sd /= np.linalg.norm(sd)
        sc = (small * (dom * reg)[..., None]).sum((0, 1))
    else:
        # broadest bright direction: maximise the cosine-weighted cone irradiance on a coarse grid
        sm = downsample(small, 256)
        h2, w2, _ = sm.shape
        d2, dom2 = dirs(h2, w2)
        L2 = lum(sm)
        flat_d = d2.reshape(-1, 3); flat_w = (L2 * dom2).reshape(-1)
        cands = [dirs_unit for dirs_unit in []]
        best, bd = -1, None
        cc = math.cos(math.radians(CONE_DEG))
        for el in range(5, 86, 4):
            for az in range(0, 360, 6):
                e, a = math.radians(el), math.radians(az)
                c = np.array([math.cos(e) * math.sin(a), math.sin(e), -math.cos(e) * math.cos(a)])
                cs = flat_d @ c
                m = cs > cc
                E = float((flat_w[m] * cs[m]).sum())
                if E > best:
                    best, bd = E, c
        # refine: centroid of the cone around the best grid direction
        cs = flat_d @ bd
        m = cs > cc
        sd = (flat_d[m] * (flat_w[m] * cs[m])[:, None]).sum(0)
        sd /= np.linalg.norm(sd)
        reg = cosang(sd) > math.cos(math.radians(CONE_DEG))
        sc = (small * (dom * reg)[..., None]).sum((0, 1))
    sc = sc / max(sc.max(), 1e-9)
    cs = cosang(sd)
    cone = cs > math.cos(math.radians(CONE_DEG))
    Ecol = (small * (dom * cs * cone)[..., None]).sum((0, 1))
    E = float((L * dom * cs * cone).sum())
    # ambient: cosine weighted upper hemisphere, without the sun neighbourhood
    ch = d[..., 1]
    wa = dom * np.clip(ch, 0, None) * (cs < math.cos(math.radians(25)))
    amb = (small * wa[..., None]).sum((0, 1)) / wa.sum()
    ambL = float(lum(amb))
    amb_n = amb / max(amb.max(), 1e-9)
    el = math.degrees(math.asin(max(-1, min(1, sd[1]))))
    az = math.degrees(math.atan2(sd[0], sd[2]))   # MAP_KIT convention: atan2(x, z), 0 = +Z
    return {
        "sun_dir": [round(float(v), 5) for v in sd],
        "sun_color": [round(float(v), 4) for v in sc],
        "sun_irradiance": round(E, 4),
        "ambient_color": [round(float(v), 4) for v in amb_n],
        "has_sun": bool(has_sun),
        "ambient_luminance": round(ambL, 5),
        "sun_peak_radiance": round(peak, 3),
        "sun_elev_deg": round(el, 2),
        "sun_azim_deg": round(az, 2),
        "cone_half_angle_deg": CONE_DEG,
    }


def sheet(out, paths, tw=640):
    ims = []
    for p in paths:
        img = read_hdr(p)
        a = analyse(img)
        t = Image.fromarray(tonemap(downsample(img, 1024)))
        t = t.resize((tw, tw // 2), Image.LANCZOS)
        dr = ImageDraw.Draw(t)
        u, v = dir_to_uv(a["sun_dir"])
        x, y = u * tw, v * tw / 2
        dr.ellipse([x - 9, y - 9, x + 9, y + 9], outline=(255, 0, 0), width=2)
        dr.line([x - 14, y, x + 14, y], fill=(255, 0, 0)); dr.line([x, y - 14, x, y + 14], fill=(255, 0, 0))
        dr.text((4, 3), f"{os.path.basename(p)[:44]} sun={a['has_sun']} el={a['sun_elev_deg']:.0f} E={a['sun_irradiance']:.1f}", fill=(255, 255, 0))
        ims.append(t)
    cols = 2
    rows = (len(ims) + cols - 1) // cols
    S = Image.new("RGB", (cols * tw, rows * tw // 2), (20, 20, 20))
    for i, t in enumerate(ims):
        S.paste(t, ((i % cols) * tw, (i // cols) * tw // 2))
    S.save(out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "analyse":
        a = analyse(read_hdr(sys.argv[2]))
        json.dump(a, open(sys.argv[3], "w"), indent=1)
        print(json.dumps(a))
    elif cmd == "sheet":
        sheet(sys.argv[2], sys.argv[3:])
