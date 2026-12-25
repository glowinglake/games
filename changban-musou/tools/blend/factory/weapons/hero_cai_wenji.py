"""Jiaowei zither (guqin) of Cai Wenji.  Type `qin`.  One file per hero author: picked up by weapons/__init__.py (any hero_*.py with TYPES).

Frame (weapon frame of core.py): a = along the board (Godot +Z), s = across (+X), u = up (+Y).  Origin = the right palm.
The board hangs from the grip line: it spreads from the line towards -s, so that both palms (the right at a = 0, the left at a = reach)
hold the near rim.  The tail end (charred, narrow, curled) is behind the right palm, the wide head end ahead of the left palm.
`strings_side` picks the face that carries the strings: `up` = +u, `down` = -u (so that they look away from the body in a chest hold).

Model block (all keys are read, a typo prints WARN):
  board   {length 1.2, palm_at 0.24 (palm to tail end), head_width 0.19, tail_width 0.12, thick 0.052, crown 0.016, inset 0.022 (rim over the palm axis),
           notch 0.012 (waist on the far rim), strings_side up|down, char_length 0.15 (scorched part of the tail)}
  tail    {curl 0.035 (the tail end turns up)}
  strings {count 7, radius 0.0013, nut -0.09, bridge 0.86}
  studs   {count 13, radius 0.0086}
  bridge  {material jade}                  jade bars at the bridge and at the nut
  strap   {width 0.036, studs 5}            woven strap bands around the board (head and tail) with bronze studs
  tassel  {length 0.22}                     cream tassel on the head band (cloth entry)
  frost   {count 12}                        ice crystals on the board (surface `glow`, give tier_min.glow = 2)
  cracks  {count 6}                         ember cracks in the char (surface `gem`, give tier_min.gem = 3)
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, ss, perp
from . import parts


def build_qin(ctx):
    o = ctx.o
    b = o.sub("board"); tl = o.sub("tail"); st = o.sub("strings"); sd = o.sub("studs"); br = o.sub("bridge")
    sp = o.sub("strap"); ta = o.sub("tassel"); fr = o.sub("frost"); ck = o.sub("cracks")
    L = b("length", 1.2); palm_at = b("palm_at", 0.24)
    a_tail = -palm_at; a_head = a_tail + L
    hw_head = b("head_width", 0.19) / 2; hw_tail = b("tail_width", 0.12) / 2
    thick = b("thick", 0.052); crown = b("crown", 0.016); inset = b("inset", 0.022); notch = b("notch", 0.012)
    su = -1.0 if b("strings_side", "up") == "down" else 1.0
    char_len = b("char_length", 0.15)
    curl = tl("curl", 0.035)
    hc = thick / 2; he = hc - crown; hb = thick / 2
    rng = ctx.rng

    def P(a, s, u):
        return A(a, s, su * u)

    def tcoord(a):
        return (a - a_tail) / L

    def edges(a):
        t = tcoord(a)
        hw = hw_tail + (hw_head - hw_tail) * float(ss(0.0, 0.85, t))
        far = inset - 2 * hw + notch * math.exp(-((t - 0.58) / 0.09) ** 2)
        return inset, far

    def centre(a):
        n, f = edges(a); return (n + f) / 2, (n - f) / 2          # centre s, half width

    def curl_u(a):
        return curl * max(0.0, (a_tail + 0.13 - a) / 0.13) ** 2

    def top_u(a, x):
        sc, hwe = centre(a)
        return he + (hc - he) * (1 - (x / hwe) ** 2) + curl_u(a)

    def ring(a, k=1.0):
        sc, hwe = centre(a); cu = curl_u(a); n = 8
        pts = []
        for i in range(-n, n + 1):
            x = hwe * i / n
            pts.append((x, he + (hc - he) * (1 - (x / hwe) ** 2)))
        pts += [(hwe, he - 0.004), (hwe, -hb + 0.005), (hwe - 0.005, -hb), (-hwe + 0.005, -hb), (-hwe, -hb + 0.005), (-hwe, he - 0.004)]
        pts.append(pts[0])
        return [P(a, sc + x * k, (u * k) + cu) for x, u in pts]

    # ---- board: horn (charred tail) + lacquer
    a_split = a_tail + char_len
    stations = [(a_tail, 0.90), (a_tail + 0.004, 0.98)] + [(a, 1.0) for a in np.linspace(a_tail + 0.012, a_head - 0.012, 46)] + [(a_head - 0.004, 0.98), (a_head, 0.90)]
    rows_h = [ring(a, k) for a, k in stations if a <= a_split] + [ring(a_split)]
    rows_l = [ring(a_split)] + [ring(a, k) for a, k in stations if a > a_split]
    ctx.grid(rows_h, "horn", "row")
    ctx.grid(rows_l, "lacquer", "row")
    ctx.cap(ring(a_tail, 0.90)[:-1], -EA, "horn")
    ctx.cap(ring(a_head, 0.90)[:-1], EA, "lacquer")

    # ---- strings, nut and bridge
    n_str = st("count", 7); r_str = st("radius", 0.0013)
    a_nut = st("nut", -0.09); a_br = st("bridge", 0.86)
    pitch_nut, pitch_br = 0.0085, 0.0135
    for i in range(n_str):
        path = []
        for a in np.linspace(a_nut, a_br, 5):
            t = (a - a_nut) / (a_br - a_nut)
            x = (i - (n_str - 1) / 2) * (pitch_nut + (pitch_br - pitch_nut) * t)
            sc, hwe = centre(a)
            path.append(P(a, sc + x, top_u(a, x) + 0.0085))
        ctx.tube(path, r_str, "string", 5, cap=(True, True))
    jm = br("material", "jade")
    for a, rr, hgt in ((a_br, 0.0055, 0.0085), (a_nut, 0.0042, 0.0075)):
        sc, hwe = centre(a); half = (n_str - 1) / 2 * (pitch_br if a == a_br else pitch_nut) + 0.012
        path = [P(a, sc + x, top_u(a, x) + hgt - 0.0025) for x in np.linspace(-half, half, 5)]
        ctx.tube(path, rr, jm, 8, flat=(1.0, 1.0), cap=(True, True))
    # bronze cap strip near the head end (the yuezhi plate)
    ah = a_head - 0.028
    sc, hwe = centre(ah)
    ctx.tube([P(ah, sc + x, top_u(ah, x) + 0.003) for x in np.linspace(-hwe * 0.86, hwe * 0.86, 7)], 0.0045, "bronze", 8, flat=(0.7, 1.0), cap=(True, True))

    # ---- 13 studs (hui): pale discs along the far rim, at the classic string fractions
    n_st = sd("count", 13); rs = sd("radius", 0.0086)
    FR = [1 / 8, 1 / 6, 1 / 5, 1 / 4, 1 / 3, 2 / 5, 1 / 2, 3 / 5, 2 / 3, 3 / 4, 4 / 5, 5 / 6, 7 / 8]
    fr_list = FR if n_st == 13 else [(i + 1) / (n_st + 1) for i in range(n_st)]
    for k, f in enumerate(fr_list):
        a = a_br - f * (a_br - a_nut)
        sc, hwe = centre(a); x = -hwe * 0.70
        pos = P(a, sc + x, top_u(a, x) + 0.0015)
        r = rs * (1.3 if abs(f - 0.5) < 1e-6 else 1.0)
        ctx.lathe([(r, 0.0), (r, 0.0028), (r * 0.72, 0.0049), (r * 0.05, 0.0056)], "bone", at=pos, axis=su * EU, seg=10)

    # ---- strap bands with bronze studs, hanging loop and tassel
    sw = sp("width", 0.036); n_stud = sp("studs", 5)
    for a_c in (a_head - 0.085, a_tail + 0.09):
        rows = [ring(a_c - sw / 2, 1.045), ring(a_c - sw / 2 + 0.003, 1.06), ring(a_c + sw / 2 - 0.003, 1.06), ring(a_c + sw / 2, 1.045)]
        ctx.grid(rows, "wrap", "row")
        sc, hwe = centre(a_c)
        for j in range(n_stud):
            x = hwe * (-0.8 + 1.6 * j / max(n_stud - 1, 1))
            ctx.ball(P(a_c, sc + x, top_u(a_c, x) + 0.0078), 0.0062, "bronze", 8, 6, st=(1.0, 1.0, 0.7))
        # carrying loop under the board
        c = P(a_c, sc, -hb - 0.030)
        ctx.ring(c, EA, 0.026, 0.0042, "wrap", 14, 5, flat=(1.0, 0.55))
        ctx.ball(P(a_c, sc, -hb - 0.004), 0.0075, "bronze", 8, 6)
    ac_h = a_head - 0.085; sc, hwe = centre(ac_h)
    tpos = P(ac_h, sc, -hb - 0.058)
    parts.tassel_knot(ctx, tpos, -su * EU, "tassel", 0.9, mode="socket", length=ta("length", 0.22), width=(0.012, 0.05))

    # ---- frost crystals (tier 2 and up)
    for _ in range(fr("count", 12)):
        a = a_tail + 0.35 + rng.random() * 0.75
        sc, hwe = centre(a); x = -hwe * (0.55 + 0.45 * rng.random())
        base = P(a, sc + x, top_u(a, x))
        d = unit(su * EU * 1.0 + ES * (-0.35 - 0.3 * rng.random()) + EA * (rng.random() - 0.5) * 0.5)
        h = 0.016 + 0.024 * rng.random()
        ctx.lathe([(0.0062, 0.0), (0.0042, h * 0.5), (0.0001, h)], "glow", at=base, axis=d, seg=6)

    # ---- ember cracks in the char (tier 3)
    for i in range(ck("count", 6)):
        a0 = a_tail + 0.012 + (char_len - 0.03) * (i + 0.5) / 6
        sc, hwe = centre(a0); pts = []
        for j in range(7):
            x = -hwe * 0.9 + 1.8 * hwe * j / 6 + (rng.random() - 0.5) * 0.008
            a = a0 + (rng.random() - 0.5) * 0.012 + (0.006 if j % 2 else -0.006)
            pts.append(P(a, sc + x, top_u(a, x) + 0.0006))
        ctx.tube(pts, 0.0011, "gem", 4, cap=(True, True))

    # ---- sockets, tips, info
    sc_h, _ = centre(0.0)
    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(0.6)); ctx.socket("tail", P(a_tail, centre(a_tail)[0], 0.0))
    ctx.socket("head", P(a_head, centre(a_head)[0], 0.0)); ctx.sockets["tip"] = ctx.G(P(a_head, centre(a_head)[0], 0.0))
    ctx.socket("string_pluck", P(0.14, centre(0.14)[0], top_u(0.14, 0.0) + 0.012))
    ctx.socket("press_l", P(0.60, centre(0.60)[0], top_u(0.60, 0.0) + 0.012))
    ctx.socket("strap_head", P(ac_h, sc, -hb - 0.03)); ctx.socket("strap_tail", P(a_tail + 0.09, centre(a_tail + 0.09)[0], -hb - 0.03))
    ctx.tips = (P(0.45, centre(0.45)[0], 0.0), P(a_head, centre(a_head)[0], 0.0))
    ctx.info.update({"reach": 0.6, "two_hand": True, "grip_r": 0.015})


TYPES = {"qin": build_qin}
