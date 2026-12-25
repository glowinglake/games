"""Small props: barrel crate stump log brazier lantern_post banner_pole arrow weapons shields helmet armour heap, sacks.
Each builder takes `it`, an Items (or a Kit): it.t(trim) gives the builder MB for that trim. Everything is modelled at the origin on y=0."""
import math, random
from mathutils import Vector, Matrix
from common import xf, V, lerp


class Items:
    """Namespaces parts of one item inside a shared kit: part names become '<item>-<trim>'."""

    def __init__(self, k, name):
        self.k, self.name = k, name
        self.mbs = {}

    def t(self, trim, ao=True, occ=True, tint=None, key=None):
        kk = (trim, key, ao, occ, tint)
        if kk not in self.mbs:
            sfx = ("-" + key) if key else ""
            if (ao, occ, tint) != (True, True, None):
                sfx += "-x%d" % len(self.mbs)
            self.mbs[kk] = self.k.mb("%s-%s%s" % (self.name, trim, sfx), trim, ao=ao, occ=occ, tint=tint)
        return self.mbs[kk]

    def named(self, part, trim, **kw):
        """A part with an explicit name (for animated or switchable parts): '<item>-<part>'."""
        return self.k.mb("%s-%s" % (self.name, part), trim, **kw)

    def anchor(self, n, p):
        self.k.anchor("%s-%s" % (self.name, n), p)

    def push(self, *a, **kw):
        self.k.push(*a, **kw)

    def pop(self):
        self.k.pop()


# ---------------------------------------------------------------- containers
def barrel(it, h=0.95, r=0.34):
    w = it.t("wood_plank")
    prof = [(0.0, 0.80), (0.05, 0.88), (0.22, 0.97), (0.5, 1.0), (0.78, 0.97), (0.95, 0.88), (1.0, 0.80)]
    rings = []
    for fy, fr in prof:
        rr = r * fr
        rings.append([V((math.cos(2 * math.pi * i / 12) * rr, fy * h, math.sin(2 * math.pi * i / 12) * rr)) for i in range(12)])
    w.loft(rings, closed=True, caps=(True, True), grain="y")
    iron = it.t("iron")
    for fy in (0.14, 0.33, 0.67, 0.86):
        # hoop radius follows the barrel profile
        for (y0, r0), (y1, r1) in zip(prof, prof[1:]):
            if y0 <= fy <= y1:
                rr = (r0 + (r1 - r0) * (fy - y0) / (y1 - y0)) * r + 0.012
        iron.cyl((0, fy * h - 0.025, 0), (0, fy * h + 0.025, 0), rr, rr, seg=12, caps=(False, False), grain="y")
    d = it.t("wood_dark")
    d.cyl((0, h * 0.985, 0), (0, h * 1.0 + 0.012, 0), r * 0.66, r * 0.66, seg=10, caps=(True, True), grain="y")


def crate(it, s=(0.8, 0.62, 0.8), m=None):
    w = it.t("wood_plank")
    d = it.t("wood_dark")
    sx, sy, sz = s
    if m is not None:
        it.push(m)
    w.box((0, sy / 2, 0), s)
    t = 0.07
    for ix in (-1, 1):
        for iz in (-1, 1):
            d.box((ix * (sx / 2 - t / 2 + 0.005), sy / 2, iz * (sz / 2 - t / 2 + 0.005)), (t, sy + 0.01, t), grain="y")
    for iy in (0.03, sy - 0.03):
        for ix in (-1, 1):
            d.box((ix * (sx / 2 + 0.003), iy, 0), (0.025, 0.06, sz), grain="z")
        for iz in (-1, 1):
            d.box((0, iy, iz * (sz / 2 + 0.003)), (sx, 0.06, 0.025), grain="x")
    # diagonal brace on two faces
    for iz in (-1, 1):
        d.beam((-sx * 0.38, 0.08, iz * (sz / 2 + 0.004)), (sx * 0.38, sy - 0.08, iz * (sz / 2 + 0.004)), 0.05, 0.02, up=(0, 0, 1))
    if m is not None:
        it.pop()


def sack(it, r=0.26, h=0.5, tint_trim="cloth_canvas"):
    c = it.t(tint_trim)
    rings = []
    prof = [(0.0, 0.55), (0.12, 0.92), (0.4, 1.0), (0.75, 0.8), (0.92, 0.4), (1.0, 0.15)]
    for fy, fr in prof:
        rings.append([V((math.cos(2 * math.pi * i / 8) * r * fr * (1.0 + 0.12 * math.sin(i * 2.3)), fy * h, math.sin(2 * math.pi * i / 8) * r * fr * 0.85)) for i in range(8)])
    c.loft(rings, closed=True, caps=(True, True), grain="y")


def stump(it, seed=1):
    rn = random.Random(seed)
    b = it.t("wood_bark")
    prof = [(0.0, 1.45), (0.07, 1.18), (0.22, 1.05), (0.4, 1.0), (0.46, 0.97)]
    seg = 10
    R = 0.36
    wob = [1.0 + rn.uniform(-0.08, 0.08) for _ in range(seg)]
    rings = []
    for fy, fr in prof:
        rings.append([V((math.cos(2 * math.pi * i / seg) * R * fr * wob[i], fy * 0.7, math.sin(2 * math.pi * i / seg) * R * fr * wob[i])) for i in range(seg)])
    b.loft(rings, closed=True, caps=(True, False), grain="y")
    top = it.t("wood_plank")
    y = prof[-1][0] * 0.7
    top.face([V((math.cos(2 * math.pi * i / seg) * R * 0.97 * wob[i], y + 0.003, math.sin(2 * math.pi * i / seg) * R * 0.97 * wob[i])) for i in reversed(range(seg))], hint=(0, 1, 0))
    for a in (0.5, 2.4, 4.3):
        b.cyl((math.cos(a) * 0.3, 0.07, math.sin(a) * 0.3), (math.cos(a) * 0.7, 0.0, math.sin(a) * 0.7), 0.1, 0.03, seg=6, caps=(False, True), grain="x")


def log(it, L=3.0, r=0.27, seed=2):
    rn = random.Random(seed)
    b = it.t("wood_bark")
    seg = 9
    rings = []
    n = 6
    for j in range(n + 1):
        z = -L / 2 + L * j / n
        rr = r * (1.0 - 0.12 * j / n) * (1.0 + rn.uniform(-0.04, 0.04))
        rings.append([V((math.cos(2 * math.pi * i / seg) * rr, r * 0.95 + math.sin(2 * math.pi * i / seg) * rr * 0.95, z)) for i in range(seg)])
    b.loft(rings, closed=True, caps=(False, False), grain="z")
    w = it.t("wood_plank")
    for j, sgn in ((0, -1), (n, 1)):
        ring = rings[j]
        face = [V((q.x * 0.98, q.y, q.z + sgn * 0.004)) for q in (ring if sgn < 0 else reversed(ring))]
        w.face(face, hint=(0, 0, sgn))
    b.cyl((0.1, r * 1.6, 0.5), (0.45, r * 2.0, 0.55), 0.05, 0.035, seg=5, grain="x")


# ---------------------------------------------------------------- light and fire
def brazier(it):
    i = it.t("iron")
    # tripod legs
    for a in (90, 210, 330):
        ar = math.radians(a)
        i.cyl((math.cos(ar) * 0.5, 0.0, math.sin(ar) * 0.5), (math.cos(ar) * 0.25, 0.82, math.sin(ar) * 0.25), 0.028, 0.022, seg=6, grain="y")
    # ring under the basket
    i.cyl((0, 0.55, 0), (0, 0.58, 0), 0.34, 0.34, seg=14, caps=(False, False))
    for a in (90, 210, 330):
        ar = math.radians(a)
        i.beam((math.cos(ar) * 0.34, 0.565, math.sin(ar) * 0.34), (math.cos(ar) * 0.3, 0.9, math.sin(ar) * 0.3), 0.03, 0.03)
    # basket: slats between a bottom and a top ring
    seg = 12
    for k in range(seg):
        a0 = 2 * math.pi * k / seg
        i.cyl((math.cos(a0) * 0.2, 0.82, math.sin(a0) * 0.2), (math.cos(a0) * 0.42, 1.12, math.sin(a0) * 0.42), 0.014, 0.014, seg=4, caps=(False, False))
    i.cyl((0, 1.1, 0), (0, 1.13, 0), 0.425, 0.425, seg=16, caps=(False, False))
    i.cyl((0, 0.96, 0), (0, 0.985, 0), 0.32, 0.32, seg=16, caps=(False, False))
    i.cyl((0, 0.8, 0), (0, 0.83, 0), 0.2, 0.2, seg=12, caps=(True, True))
    # handles
    for a in (0, 180):
        ar = math.radians(a)
        i.rope([(math.cos(ar) * 0.42, 1.12, math.sin(ar) * 0.42), (math.cos(ar) * 0.55, 1.1, math.sin(ar) * 0.55), (math.cos(ar) * 0.55, 1.0, math.sin(ar) * 0.55)], r=0.014, seg=4)
    e = it.t("ember", ao=False)
    e.cyl((0, 0.99, 0), (0, 1.0, 0), 0.38, 0.38, seg=12, caps=(True, False))
    for k, (x, z, s) in enumerate(((0.1, 0.05, 0.11), (-0.14, 0.1, 0.09), (0.0, -0.15, 0.1))):
        e.ball((x, 1.03, z), s, seg=6, rings=3, squash=(1, 0.7, 1))
    it.anchor("fire", (0, 1.05, 0))


def lantern(it, p, r=0.2, h=0.34, cap=True):
    """Hanging paper lantern: emissive body, bronze caps, tassel."""
    L = it.t("lantern_paper", ao=False, occ=False)
    prof = [(0.0, 0.45), (0.12, 0.85), (0.5, 1.0), (0.88, 0.85), (1.0, 0.45)]
    seg = 10
    rings = [[V((p[0] + math.cos(2 * math.pi * i / seg) * r * fr, p[1] - h / 2 + fy * h, p[2] + math.sin(2 * math.pi * i / seg) * r * fr)) for i in range(seg)] for fy, fr in prof]
    L.loft(rings, closed=True, caps=(True, True), grain="y")
    br = it.t("bronze")
    br.cyl((p[0], p[1] + h / 2, p[2]), (p[0], p[1] + h / 2 + 0.035, p[2]), r * 0.5, r * 0.4, seg=8, grain="y")
    br.cyl((p[0], p[1] - h / 2 - 0.035, p[2]), (p[0], p[1] - h / 2, p[2]), r * 0.4, r * 0.5, seg=8, grain="y")
    rd = it.t("cloth_red")
    rd.cyl((p[0], p[1] - h / 2 - 0.2, p[2]), (p[0], p[1] - h / 2 - 0.035, p[2]), 0.03, 0.008, seg=5, caps=(False, False), grain="y")
    rd.cyl((p[0], p[1] - h / 2 - 0.24, p[2]), (p[0], p[1] - h / 2 - 0.2, p[2]), 0.0, 0.03, seg=5, grain="y")


def lantern_post(it):
    wd = it.t("wood_dark")
    st = it.t("stone")
    wr = it.t("wood_red")
    st.box((0, 0.11, 0), (0.55, 0.22, 0.55), taper=(0.86, 0.86))
    wr.cyl((0, 0.22, 0), (0, 2.6, 0), 0.075, 0.06, seg=8, grain="y")
    wr.cyl((0, 0.22, 0), (0, 0.36, 0), 0.1, 0.085, seg=8, grain="y")
    wd.beam((0, 2.35, 0), (0.85, 2.38, 0), 0.07, 0.06, up=(0, 1, 0))
    wd.beam((0.05, 2.05, 0), (0.68, 2.33, 0), 0.04, 0.04)
    wd.cyl((0, 2.6, 0), (0, 2.72, 0), 0.04, 0.0, seg=6, grain="y")
    lantern(it, (0.85, 2.05, 0), r=0.2, h=0.36)
    it.t("rope").rope([(0.85, 2.38, 0), (0.85, 2.24, 0)], r=0.009, seg=4)
    it.anchor("light", (0.85, 2.05, 0))


def banner_pole(it):
    wd = it.t("wood_dark")
    st = it.t("stone")
    br = it.t("bronze")
    rd = it.t("cloth_red")
    wd.cyl((0, 0.0, 0), (0, 6.0, 0), 0.075, 0.05, seg=8, grain="y")
    wd.beam((-0.05, 5.4, 0), (1.55, 5.4, 0), 0.06, 0.06, up=(0, 1, 0))
    br.cyl((0, 6.0, 0), (0, 6.12, 0), 0.06, 0.05, seg=8, grain="y")
    br.cyl((0, 6.12, 0), (0, 6.5, 0), 0.05, 0.0, seg=4, grain="y")
    br.ball((1.58, 5.4, 0), 0.05, seg=6, rings=3)
    br.ball((-0.08, 5.4, 0), 0.05, seg=6, rings=3)
    rd.cyl((0, 5.85, 0), (0, 5.98, 0), 0.06, 0.07, seg=8, grain="y")
    rd.cyl((0, 5.5, 0), (0, 5.84, 0), 0.0, 0.05, seg=6, grain="y")
    # base: stone ring and wooden wedges
    for a in range(6):
        ar = 2 * math.pi * a / 6
        st.push(xf((math.cos(ar) * 0.28, 0, math.sin(ar) * 0.28), yaw=-math.degrees(ar)))
        st.box((0, 0.1, 0), (0.28, 0.2, 0.2), taper=(0.7, 0.7))
        st.pop()
    for a in range(4):
        ar = 2 * math.pi * a / 4 + 0.4
        wd.beam((math.cos(ar) * 0.45, 0.05, math.sin(ar) * 0.45), (math.cos(ar) * 0.08, 0.6, math.sin(ar) * 0.08), 0.07, 0.05)
    it.anchor("cloth", (0.02, 5.36, 0))
    it.anchor("top", (0, 6.5, 0))


# ---------------------------------------------------------------- weapons and gear
def arrow(it, stuck=True):
    """Standing arrow: tip at y=-0.15 (in the ground), nock end at y=0.70."""
    sh = it.t("bamboo", ao=False)
    ir = it.t("iron", ao=False)
    fl = it.t("cloth_canvas", ao=False)
    sh.cyl((0, -0.1, 0), (0, 0.70, 0), 0.0065, 0.0065, seg=4, caps=(False, True), grain="y")
    ir.cyl((0, -0.15, 0), (0, -0.05, 0), 0.0, 0.015, seg=4, grain="y")
    ir.cyl((0, -0.05, 0), (0, -0.01, 0), 0.015, 0.008, seg=4, caps=(False, False), grain="y")
    for k in range(3):
        a = k * math.pi / 3
        c, s = math.cos(a), math.sin(a)
        fl.face([V((c * 0.0, 0.50, s * 0.0)), V((c * 0.016, 0.50, s * 0.016)), V((c * 0.016, 0.64, s * 0.016)), V((0, 0.66, 0))], hint=(-s, 0, c))
        fl.face([V((-c * 0.016, 0.50, -s * 0.016)), V((0, 0.50, 0)), V((0, 0.66, 0)), V((-c * 0.016, 0.64, -s * 0.016))], hint=(-s, 0, c))


def spear_head(ir, x, y, z, L=0.26, w=0.05, t=0.012):
    """Flat two-sided leaf blade pointing +Z from (x, y, z)."""
    a = V((x, y, z))
    pts = [a, a + V((w, 0, L * 0.35)), a + V((0, 0, L)), a + V((-w, 0, L * 0.35))]
    ridge_t = a + V((0, t, L * 0.35))
    ridge_b = a + V((0, -t, L * 0.35))
    for p0, p1 in ((pts[0], pts[1]), (pts[1], pts[2]), (pts[2], pts[3]), (pts[3], pts[0])):
        ir.face([p0, p1, ridge_t], hint=V((0, 1, 0)))
        ir.face([p0, p1, ridge_b], hint=V((0, -1, 0)))


def spear_full(it, L=2.5):
    wd = it.t("wood_dark", ao=False)
    ir = it.t("iron", ao=False)
    rd = it.t("cloth_red", ao=False)
    r = 0.017
    wd.cyl((0, r, 0), (0, r, L), r, r * 0.9, seg=5, grain="z")
    ir.cyl((0, r, L), (0, r, L + 0.08), 0.026, 0.02, seg=6, grain="z")
    spear_head(ir, 0, r, L + 0.08)
    rd.cyl((0, r, L - 0.22), (0, r, L - 0.02), 0.03, 0.02, seg=6, caps=(False, False), grain="z")


def spear_broken(it):
    wd = it.t("wood_dark", ao=False)
    ir = it.t("iron", ao=False)
    rd = it.t("cloth_red", ao=False)
    r = 0.017
    wd.cyl((0, r, 0), (0, r, 1.15), r, r * 0.95, seg=5, grain="z")
    wd.cyl((0, r, 1.15), (0.02, r, 1.22), r * 0.95, 0.004, seg=5, grain="z")
    # the head half, lying beside it, turned
    wd.push(xf((0.35, 0, 1.25), yaw=-18))
    wd.cyl((0, r, 0), (0, r, 0.55), r * 0.9, r * 0.9, seg=5, grain="z")
    wd.cyl((0, r, 0), (-0.015, r, -0.07), r * 0.9, 0.004, seg=5, grain="z")
    wd.pop()
    ir.push(xf((0.35, 0, 1.25), yaw=-18))
    ir.cyl((0, r, 0.55), (0, r, 0.63), 0.026, 0.02, seg=6, grain="z")
    spear_head(ir, 0, r, 0.63)
    ir.pop()
    rd.push(xf((0.35, 0, 1.25), yaw=-18))
    rd.cyl((0, r, 0.33), (0, r, 0.53), 0.03, 0.02, seg=6, caps=(False, False), grain="z")
    rd.pop()


def dao(it):
    """Han ring-pommel dao, lying on its flat, blade along +Z."""
    ir = it.t("iron", ao=False)
    lt = it.t("leather", ao=False)
    br = it.t("bronze", ao=False)
    ir.box((0, 0.006, 0.62), (0.036, 0.011, 0.84))
    ir.tri(V((0.018, 0.0115, 1.04)), V((-0.018, 0.0115, 1.04)), V((0.0, 0.0115, 1.12)), hint=(0, 1, 0))
    ir.tri(V((-0.018, 0.0005, 1.04)), V((0.018, 0.0005, 1.04)), V((0.0, 0.0005, 1.12)), hint=(0, -1, 0))
    ir.tri(V((-0.018, 0.0115, 1.04)), V((-0.018, 0.0005, 1.04)), V((0.0, 0.0005, 1.12)), hint=(-1, 0, 0.3))
    ir.tri(V((0.018, 0.0115, 1.04)), V((0.018, 0.0005, 1.04)), V((0.0, 0.0005, 1.12)), hint=(1, 0, 0.3))
    br.cyl((0, 0.012, 0.2), (0, 0.012, 0.21), 0.035, 0.035, seg=8, grain="z")
    lt.cyl((0, 0.016, 0.0), (0, 0.016, 0.2), 0.016, 0.016, seg=6, grain="z")
    for a in range(8):
        a0, a1 = 2 * math.pi * a / 8, 2 * math.pi * (a + 1) / 8
        br.beam((math.cos(a0) * 0.035, 0.016, -0.04 + math.sin(a0) * 0.035), (math.cos(a1) * 0.035, 0.016, -0.04 + math.sin(a1) * 0.035), 0.012, 0.012)


def ji(it):
    """Halberd (ji), lying along +Z."""
    wd = it.t("wood_dark", ao=False)
    ir = it.t("iron", ao=False)
    r = 0.02
    wd.cyl((0, r, 0), (0, r, 2.2), r, r * 0.9, seg=6, grain="z")
    ir.cyl((0, r, 2.2), (0, r, 2.28), 0.03, 0.024, seg=6, grain="z")
    spear_head(ir, 0, r, 2.28, L=0.24, w=0.035)
    ir.beam((0, r, 2.12), (0.28, r, 2.16), 0.03, 0.01, up=(0, 1, 0))
    ir.beam((0.28, r, 2.16), (0.31, r, 2.34), 0.03, 0.01, up=(0, 1, 0))
    ir.beam((0.31, r, 2.34), (0.04, r, 2.2), 0.026, 0.01, up=(0, 1, 0))


def bow(it):
    wd = it.t("wood_dark", ao=False)
    rp = it.t("rope", ao=False)
    pts = []
    n = 8
    for i in range(n + 1):
        t = i / n
        z = (t - 0.5) * 1.5
        x = 0.16 * math.cos(t * math.pi - math.pi / 2) ** 2 * 0.0 + 0.06 * math.sin(t * math.pi) ** 2 - 0.025 * (abs(t - 0.5) * 2) ** 3
        pts.append((x, 0.014, z))
    for a, b in zip(pts, pts[1:]):
        wd.beam(a, b, 0.024, 0.026, up=(0, 1, 0))
    rp.rope([(pts[0][0], 0.014, pts[0][2]), (-0.0, 0.014, 0.0), (pts[-1][0], 0.014, pts[-1][2])], r=0.004, seg=3)


def shield_round(it, r=0.36, rim=True):
    """Round shield lying face up on the ground, domed, with boss."""
    lt = it.t("leather", ao=False)
    wd = it.t("wood_dark", ao=False)
    ir = it.t("iron", ao=False)
    seg = 14
    face = [(0.0, 0.082), (0.18, 0.078), (0.45, 0.066), (0.75, 0.052), (0.96, 0.042)]
    rings = [[V((math.cos(2 * math.pi * i / seg) * r * fr, y, math.sin(2 * math.pi * i / seg) * r * fr)) for i in range(seg)] for fr, y in face]
    lt.loft(rings, closed=True, caps=(False, False), hint=(0, 1, 0))
    # top cap
    wd.cyl((0, 0.0, 0), (0, 0.04, 0), r * 0.97, r * 0.97, seg=seg, caps=(True, False), grain="x")
    if rim:
        ir.cyl((0, 0.0, 0), (0, 0.05, 0), r * 1.0, r * 1.0, seg=seg, caps=(False, False), grain="x")
    ir.ball((0, 0.082, 0), 0.075, seg=8, rings=3, squash=(1, 0.55, 1))


def shield_tall(it):
    """Han rectangular infantry shield (dun) lying, 0.5 x 0.95."""
    wd = it.t("wood_plank", ao=False)
    lt = it.t("leather", ao=False)
    ir = it.t("iron", ao=False)
    wd.box((0, 0.02, 0), (0.5, 0.04, 0.95))
    lt.box((0, 0.05, 0), (0.46, 0.012, 0.9))
    ir.ball((0, 0.06, 0), 0.06, seg=8, rings=3, squash=(1, 0.5, 1))
    for z in (-0.47, 0.47):
        ir.box((0, 0.03, z), (0.52, 0.045, 0.02))


def helmet(it, m=None):
    """Han iron helmet with a lamellar neck guard and a red plume, resting on its crown-down? no: upright."""
    ir = it.t("iron")
    rd = it.t("cloth_red")
    lt = it.t("leather")
    if m is not None:
        it.push(m)
    seg = 10
    prof = [(0.0, 0.118, 0.0), (0.03, 0.118, 0.055), (0.09, 0.105, 0.1), (0.15, 0.07, 0.15), (0.185, 0.03, 0.175)]
    rings = [[V((math.cos(2 * math.pi * i / seg) * r, y, math.sin(2 * math.pi * i / seg) * r)) for i in range(seg)] for (y0, r, y) in [(p[0], p[1], p[2] + 0.02) for p in prof]]
    ir.loft(rings, closed=True, caps=(False, True), grain="y")
    # lamellar neck guard: three flaring bands
    for k in range(3):
        y1 = 0.065 - k * 0.05
        y0 = y1 - 0.05
        r1 = 0.125 + k * 0.03
        r0 = 0.145 + k * 0.03
        lt.cyl((0, y0 + 0.02, 0), (0, y1 + 0.02, 0), r0, r1, seg=10, caps=(False, False), grain="y")
    ir.cyl((0, 0.195, 0), (0, 0.225, 0), 0.025, 0.018, seg=6, grain="y")
    rd.cyl((0, 0.225, 0), (0.0, 0.31, 0.0), 0.022, 0.0, seg=6, grain="y")
    rd.cyl((0, 0.225, 0), (0.0, 0.26, -0.09), 0.02, 0.0, seg=6, grain="y")
    if m is not None:
        it.pop()


def armor_heap(it, seed=3, n=9):
    """No gore: a heap of dropped lamellar armour, helmets, shields and weapons on a low mound."""
    rn = random.Random(seed)
    ir = it.t("iron")
    lt = it.t("leather")
    cl = it.t("cloth_canvas")
    rd = it.t("cloth_red")
    wd = it.t("wood_dark")
    # packed ground mound under it (leather, dark): flattened ellipsoid
    lt.ball((0, 0.0, 0), 1.2, seg=10, rings=4, squash=(1.0, 0.22, 0.85))
    # armour coats: tilted slabs with lamellar rows
    for k in range(n):
        a = rn.uniform(0, 2 * math.pi)
        r = rn.uniform(0.0, 0.8) * (1 - 0.4 * k / n)
        y = 0.12 + 0.07 * (k // 3) + rn.uniform(0, 0.05)
        yaw = rn.uniform(0, 360)
        tilt = rn.uniform(-18, 18)
        m = xf((math.cos(a) * r, y, math.sin(a) * r), yaw=yaw, pitch=tilt, roll=rn.uniform(-14, 14))
        lt.push(m); ir.push(m); cl.push(m)
        lt.box((0, 0.05, 0), (0.55, 0.1, 0.72), taper=(0.9, 0.9))
        for row in range(6):
            zz = -0.30 + row * 0.12
            ir.box((0, 0.108, zz), (0.5, 0.022, 0.1))
        cl.box((0, 0.1, 0.38), (0.5, 0.03, 0.1))
        ir.box((-0.32, 0.07, 0.0), (0.12, 0.05, 0.44))
        ir.box((0.32, 0.07, 0.0), (0.12, 0.05, 0.44))
        lt.pop(); ir.pop(); cl.pop()
    # helmets
    for k in range(5):
        a = rn.uniform(0, 2 * math.pi)
        r = rn.uniform(0.25, 0.9)
        m = xf((math.cos(a) * r, 0.1 + rn.uniform(0, 0.25) * (1 - r), math.sin(a) * r), yaw=rn.uniform(0, 360), roll=rn.uniform(-100, 100) if k % 2 else rn.uniform(-15, 15))
        helmet(it, m)
    # shields
    for k in range(4):
        a = rn.uniform(0, 2 * math.pi)
        r = rn.uniform(0.35, 1.0)
        m = xf((math.cos(a) * r, 0.14 + rn.uniform(0, 0.22) * (1.1 - r), math.sin(a) * r), yaw=rn.uniform(0, 360), pitch=rn.uniform(-35, 35), roll=rn.uniform(-35, 35))
        it.push(m)
        shield_round(it, r=rn.uniform(0.3, 0.38))
        it.pop()
    # weapons sticking out and lying on top
    for k in range(4):
        a = rn.uniform(0, 2 * math.pi)
        m = xf((math.cos(a) * 0.3, 0.2 + rn.uniform(0, 0.15), math.sin(a) * 0.3), yaw=math.degrees(a) + rn.uniform(-30, 30), pitch=-rn.uniform(3, 16))
        it.push(m)
        if k % 2 == 0:
            spear_full(it, L=1.3)
        else:
            spear_broken(it)
        it.pop()
    for k in range(2):
        a = rn.uniform(0, 2 * math.pi)
        it.push(xf((math.cos(a) * 0.5, 0.3, math.sin(a) * 0.5), yaw=rn.uniform(0, 360), pitch=rn.uniform(-10, 10)))
        dao(it)
        it.pop()
    # a bundle of cloth
    cl.ball((-0.3, 0.3, 0.35), 0.18, seg=7, rings=3, squash=(1.3, 0.6, 1))
    rd.ball((0.35, 0.28, -0.3), 0.14, seg=7, rings=3, squash=(1.3, 0.5, 1))


# ---------------------------------------------------------------- kit assembly
PROP_ITEMS = [
    ("barrel", barrel), ("crate", crate), ("sack", sack), ("stump", stump), ("log", log), ("brazier", brazier), ("lantern_post", lantern_post),
    ("banner_pole", banner_pole), ("arrow", arrow), ("spear", spear_full), ("spear_broken", spear_broken), ("dao", dao), ("ji", ji), ("bow", bow),
    ("shield", shield_round), ("shield_tall", shield_tall), ("helmet", helmet), ("armor_heap", armor_heap),
]
