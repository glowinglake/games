"""Base body: turns the Rocketbox clothes into sleeves and trousers, keeps skin, boots and the face.

appearance.body can be the avatar name (string) or a dict:
  avatar   "Male_Adult_09" ...  (Rocketbox avatar, see docs/HERO_FACTORY.md for the catalog)
  bulk     girth multiplier of torso and limbs (1.0)       belly   forward belly bulge 0..1       (shape, applied before dressing)
  sleeves  "cloth" | "bare"       trousers  "cloth" | "bare"      boots "boot" | "bare" | "sandal"
  sleeve_color, trousers_color, boot_color: hex
The `height` of the hero json (not here) scales the whole figure.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style
from .. import core
from ..core import IDX, BONES, hexc


def shape(c, o):
    """Heroic head normalization, V-taper athletic bulk, and belly, applied before BVH trees are built."""
    if c.id == "zhao_yun":
        return
    bv = c.bv; W = c.W; P = c.P
    out = bv.copy()
    # 1. Heroic head-size normalization (never moves skeleton bones so all motion clips remain intact).
    hh = float(c.app.get("height", c.hero.get("height", 1.0)))
    if getattr(c, "avatar", "") == "Female_Adult_12":
        hs = 0.84
    else:
        hs = max(0.81, min(0.91, 0.90 / (1.0 + 0.55 * max(0.0, hh - 1.0))))
    neck_z = float(P["neck"].z)
    ramp = np.clip((bv[:, 2] - (neck_z - 0.025)) / 0.070, 0.0, 1.0)
    ramp = ramp * ramp * (3.0 - 2.0 * ramp)
    hw = np.clip(ramp * (W[:, IDX["head"]] + 0.7 * W[:, IDX["neck"]]), 0.0, 1.0)
    piv = np.array([0.0, float(P["head"].y), neck_z + 0.05])
    out = out + (out - piv) * (hs - 1.0) * hw[:, None]

    # 2. V-taper athletic bulk (broad heroic shoulders/chest, tapered waist/legs) and tamed belly.
    bulk = float(o.get("bulk", 1.0)); belly = float(o.get("belly", 0.0))
    if abs(bulk - 1) >= 1e-3 or belly >= 1e-3:
        axes = {}
        for k in ("ua", "la", "ul", "ll"):
            for s in ("l", "r"):
                a = P[k + "_" + s]; b = P[core.CHILD[k] + "_" + s]; axes[k + "_" + s] = (np.array(a), np.array(b))
        for name, (a, b) in axes.items():
            w = W[:, IDX[name]]
            if w.max() < 1e-3: continue
            d = (b - a); L = np.linalg.norm(d); d /= L
            t = (bv - a) @ d; foot = a + np.outer(t, d); off = bv - foot
            out += (off * (bulk - 1) * (0.50 if name[:2] in ("ua", "la") else 0.42) * w[:, None])
        w_up = W[:, [IDX[n] for n in ("spine2", "chest")]].sum(1)
        w_lo = W[:, [IDX[n] for n in ("pelvis", "spine1")]].sum(1)
        cx = np.array([0, c.J[core.B + "Spine"].y, 0.])
        off = bv.copy(); off[:, 2] = 0; off[:, 1] -= cx[1]
        out += off * (bulk - 1) * (0.78 * w_up + 0.38 * w_lo)[:, None]
        if belly > 0:
            tw = w_up + w_lo
            zc = c.J[core.B + "Spine"].z - .02; zz = np.exp(-((bv[:, 2] - zc) / .13) ** 2) * (bv[:, 1] < cx[1] + .02) * np.exp(-(bv[:, 0] / .2) ** 2)
            out[:, 1] -= belly * .06 * zz * tw
    c.bv = out


@style("body", "default", default=True, doc="Rocketbox body: sleeves, trousers, boots, hands and face from the avatar.")
def body_default(c, o):
    app = c.app; bv = c.bv; dom = c.dom; W = c.W; b = c.b
    nrm = np.zeros_like(bv)
    for f, _, _ in c.faces:
        a, b_, cc = bv[f[0]], bv[f[1]], bv[f[2]]; n = np.cross(b_ - a, cc - a)
        for i in f: nrm[i] += n
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    S = c.sets
    hand = S("hand_l", "hand_r"); feet = S("foot_l", "foot_r", "toe_l", "toe_r"); legs = S("ul_l", "ul_r", "ll_l", "ll_r"); arms = S("ua_l", "ua_r", "la_l", "la_r", "clav_l", "clav_r")
    def region(f):
        k = np.bincount([dom[i] for i in f]).argmax()
        return "hand" if k in hand else "boot" if k in feet else "trousers" if k in legs or k == IDX["pelvis"] else "sleeve" if k in arms else "torso"
    infl = np.zeros(len(bv))
    for i in range(len(bv)):
        armw = W[i][[IDX[x] for x in ("ua_l", "ua_r")]].sum() + .5 * W[i][[IDX[x] for x in ("la_l", "la_r")]].sum(); legw = W[i][[IDX[x] for x in ("ul_l", "ul_r")]].sum()
        infl[i] = .013 * armw + .012 * legw
    sleeves = o.get("sleeves", "cloth"); trousers = o.get("trousers", "cloth"); boots = o.get("boots", "boot")
    pal = c.palette
    sc = o.get("sleeve_color") or app.get("arms", {}).get("sleeve") if isinstance(app.get("arms"), dict) else o.get("sleeve_color")
    tc = o.get("trousers_color") or (app.get("legs", {}).get("trousers") if isinstance(app.get("legs"), dict) else None)
    # fix(limbs): free-form words from hero authors ("leather", "none") are not colours; arms.sleeve_color; per-side bare arms; bare feet from the legs slot
    _hexok = lambda v: isinstance(v, str) and len(v) == 7 and v[0] == "#"
    _a = app.get("arms") if isinstance(app.get("arms"), dict) else {}; _l = app.get("legs") if isinstance(app.get("legs"), dict) else {}
    sc = sc if _hexok(sc) else (_a.get("sleeve_color") if _hexok(_a.get("sleeve_color")) else None); tc = tc if _hexok(tc) else None
    _isb = lambda d: isinstance(d, dict) and (d.get("bare") is True or d.get("sleeve") in ("none", "bare") or d.get("style") in ("bare_arms", "bare") or d.get("type") in ("bare_arms", "bare"))
    bare_sides = ({"l", "r"} if (sleeves == "bare" or _isb(_a)) else set()) | {s_ for s_, n_ in (("l", "left"), ("r", "right")) if _isb(_a.get(n_))}
    if _l.get("feet") == "bare" or _l.get("style") == "barefoot": boots = "bare"
    if _l.get("trousers") == "bare" or _l.get("style") == "bare_legs": trousers = "bare"
    from . import art_cloth as AC           # art 2026-12-23: undershirt sleeves and trousers are woven cloth with a tone-on-tone pattern, not plain linen
    AC.robe_mat(c, o, "sleeve", sc or pal.get("main", "#e8e8e4"), 1.1, role="sleeve", defaults=("diamond", "keyfret", "cloud", "wave"), sway=0.0, dirt=.3)
    c.use("trousers", "cotton_fine", tint=hexc(tc or pal.get("main", "#e8e8e4"), .85))
    c.use("boot", "leather_dark", tint=o.get("boot_color") or "#3b2c22", dirt=.5)
    groups = {}
    for f, uv, m in c.faces:
        mn = c.matn[m].split("_")[-1]
        if mn == "opacity":
            if not c.soldier: groups.setdefault("hair", []).append((f, uv))
            continue
        if mn == "head": k = "face"
        else:
            r = region(f)
            if r == "torso": c.shared.setdefault("torso_faces", []).append((f, uv)); continue    # fix(torso): kept for bare-chest torso styles (torso_kit.skin_torso)
            k = {"hand": "skin", "boot": "boot", "trousers": "trousers", "sleeve": "sleeve", "torso": "sleeve"}[r]
            if k == "sleeve" and (sleeves == "bare" or BONES[np.bincount([dom[i] for i in f]).argmax()][0][-1:] in bare_sides): k = "skin"      # fix(limbs)
            if k == "trousers" and trousers == "bare": k = "skin"
            if k == "boot" and boots == "bare": k = "skin"
        groups.setdefault(k, []).append((f, uv))
    c.region_groups = groups
    for k, fl in groups.items():
        if k == "hair":
            continue                      # hair cards are emitted by the hair slot
        used = sorted({i for f, _ in fl for i in f}); mp = {i: n for n, i in enumerate(used)}
        off = infl if k in ("sleeve", "trousers") else np.zeros(len(bv)) + (.004 if k == "boot" else 0)
        vs = [bv[i] + nrm[i] * off[i] for i in used]; fuv2 = []
        for f, _ in fl:
            q = []
            for i in f:
                bb = dom[i]; p = bv[i]; oo = np.array(c.P[BONES[bb][0]]); q.append(((math.atan2(p[0] - oo[0], -(p[1] - oo[1])) * .09), p[2]))
            us = [a[0] for a in q]
            if max(us) - min(us) > .25: q = [(a[0] + (.5655 if a[0] < 0 else 0), a[1]) for a in q]
            fuv2.append(q)
        b.push_faces(vs, [[mp[i] for i in f] for f, _ in fl], [W[i] for i in used], [u for _, u in fl], fuv2, k)
    c.shared["body_nrm"] = nrm
