"""Hero weapon of da_qiao: the silk war-parasol (type `parasol`).  Loaded by weapons/__init__.py (any hero_*.py with a TYPES dict).

Frame: a = along the shaft (Godot +Z), origin = right palm, butt at a = -0.20, canopy hub (apex) at a = +0.65, needle ferrule to a = +0.80.
The canopy opening is a model option `open` (0 closed, 0.5 half, 1 open).  The engine picks one mesh per pose scalar `open`
(fighter_body.gd weapon states): the base mesh is built at model.open, the state meshes <id>_closed and <id>_open at 0 and 1.
Parts: pale-green lacquered bamboo handle with nodes, bamboo shaft, runner and 16 iron stretchers, 16 bamboo ribs under an oil-paper
canopy (cloth) with pleats, painted peach blossoms (cloth_trim), iron wire ring and iron rim tips, bronze hub cap, steel needle ferrule,
jade bi pendant on a cord and a pink silk tassel (cloth entry).  Tier extras: steel rib strips (tier 2 and up), gold tips and a plum silk
rim binding (tier 3 and up), a glowing rim (tier 4).
"""
import math
import numpy as np
from .core import A, EA, ES, EU, unit, perp
from . import parts

NRIB = 16
APEX = 0.65


# ------------------------------------------------------------------------------------------------ canopy shape
def _rib_profile(op, L_closed, L_open, ns=17):
    """Returns (s, r, d) arrays along one rib: radial distance and distance below the apex.  The tangent angle from the axis goes from
    the hub value to the rim value; both grow with the opening (a closed parasol is a thin cone, an open one a shallow dome)."""
    L = L_closed + (L_open - L_closed) * op
    th_hub = math.radians(5.0 + 83.0 * op)
    th_rim = math.radians(1.5 + 40.0 * (op ** 0.8))
    s = np.linspace(0.0, 1.0, ns)
    tau = th_hub + (th_rim - th_hub) * (s ** 0.9)
    ds = s[1] - s[0]
    r = np.concatenate([[0.0], np.cumsum(0.5 * (np.sin(tau[1:]) + np.sin(tau[:-1])) * ds * L)])
    d = np.concatenate([[0.0], np.cumsum(0.5 * (np.cos(tau[1:]) + np.cos(tau[:-1])) * ds * L)])
    return s, r, d


class Canopy:
    def __init__(self, op, L_closed, L_open):
        self.op = op
        self.s, self.r, self.d = _rib_profile(op, L_closed, L_open)
        # pleat depth between the ribs: deep when closed, shallow scallops when open
        self.pleat = 0.46 * (1.0 - op) ** 1.3 + 0.045

    def rs(self, s):
        return float(np.interp(s, self.s, self.r))

    def ds(self, s):
        return float(np.interp(s, self.s, self.d))

    def point(self, s, phi, lift=0.0):
        """Outer surface point (weapon frame).  phi = angle around the shaft (0 = +s side).  lift moves the point along the outward normal."""
        r = self.rs(s) * (1.0 - self.pleat * (s ** 1.15) * abs(math.sin(NRIB * 0.5 * phi)))
        p = A(APEX - self.ds(s), r * math.cos(phi), r * math.sin(phi))
        if lift:
            p = p + self.normal(s, phi) * lift
        return p

    def rib_point(self, s, phi, lift=0.0):
        """Point on the rib line (pleat factor 0 on the rib)."""
        r = self.rs(s)
        p = A(APEX - self.ds(s), r * math.cos(phi), r * math.sin(phi))
        if lift:
            p = p + self.normal(s, phi, rib=True) * lift
        return p

    def normal(self, s, phi, rib=False):
        e = 0.02
        f = self.rib_point if rib else self.point
        s0, s1 = max(s - e, 0.0), min(s + e, 1.0)
        ts = f(s1, phi) - f(s0, phi)
        tp = f(s, phi + 0.02) - f(s, phi - 0.02)
        n = unit(np.cross(tp, ts))
        # outward = away from the shaft axis and towards +a at the dome
        out = A(0.35, math.cos(phi), math.sin(phi))
        return n if np.dot(n, out) > 0 else -n


# ------------------------------------------------------------------------------------------------ builder
def build_parasol(ctx):
    o = ctx.o
    op = float(min(max(o("open", 0.5), 0.0), 1.0))
    st = o.sub("states"); st("closed", 0.0); st("open", 1.0); o("length", None)
    cb = o.sub("canopy"); hb = o.sub("handle"); sb = o.sub("shaft"); fb = o.sub("ferrule"); pb = o.sub("pendant"); tb = o.sub("tassel")
    L_closed = cb("rib_closed", 0.58); L_open = cb("rib_open", 0.74)
    n_bl = int(cb("blossoms", 9)); blossom_r = cb("blossom_size", 0.031)
    cv = Canopy(op, L_closed, L_open)
    rim_s = 1.0
    ribw = cb("rib_width", 0.0036)

    # ---- handle: pale-green lacquered bamboo with nodes, butt cap in bronze
    a_but = -0.20
    hr = parts.clamp_grip(hb("radius", 0.0165))
    prof = [(hr * 0.7, a_but), (hr * 0.98, a_but + 0.008), (hr, a_but + 0.03)]
    for k in range(1, 12):
        prof.append((hr, a_but + 0.03 + (0.075 - (a_but + 0.03)) * k / 11.0))
    ctx.lathe(prof, hb("material", "lacquer"), seg=18, sx=1.0)
    for a_n in hb("nodes", [-0.12, -0.035, 0.035]):           # bamboo nodes: slim raised rings
        ctx.lathe([(hr * 0.98, a_n - 0.007), (hr * 1.10, a_n - 0.002), (hr * 1.12, a_n + 0.002), (hr * 0.98, a_n + 0.007)], "bamboo", seg=18)
    ctx.lathe([(0.0001, a_but - 0.012), (hr * 0.8, a_but - 0.010), (hr * 1.18, a_but + 0.002), (hr * 1.18, a_but + 0.014), (hr * 0.95, a_but + 0.020)], "bronze", seg=18)
    ctx.lathe([(hr * 0.98, 0.075), (hr * 1.2, 0.079), (hr * 1.2, 0.088), (hr * 0.72, 0.094)], "bronze", seg=18)      # collar between handle and shaft
    ctx.grip_zone(-0.06, 0.06, hr)

    # ---- shaft
    r0 = sb("radius", 0.0105); r1 = r0 * 0.8
    sh = [(r0 + (r1 - r0) * t, 0.094 + (APEX - 0.094) * t) for t in np.linspace(0, 1, 9)]
    ctx.lathe(sh, "bamboo", seg=12)
    for a_n in (0.22, 0.40):
        ctx.lathe([(r0 * 0.9, a_n - 0.006), (r0 * 1.22, a_n - 0.002), (r0 * 1.22, a_n + 0.002), (r0 * 0.9, a_n + 0.006)], "bamboo", seg=12)

    # ---- hub cap and needle ferrule (steel)
    ctx.lathe([(r1 * 0.9, APEX - 0.012), (0.017, APEX - 0.006), (0.0175, APEX + 0.004), (0.011, APEX + 0.014), (0.0075, APEX + 0.020)], "bronze", seg=16)
    fl = fb("length", 0.15); a_tip = APEX + 0.02 + fl - 0.02
    ctx.lathe([(0.0072, APEX + 0.018), (0.0060, APEX + 0.05), (0.0042, APEX + 0.10), (0.0020, APEX + 0.138), (0.0004, a_tip)], "steel", seg=10)
    ctx.lathe([(0.0066, APEX + 0.045), (0.0085, APEX + 0.050), (0.0085, APEX + 0.054), (0.0058, APEX + 0.060)], "bronze", seg=10)   # ring on the needle

    # ---- canopy: one oil-paper shell with pleats between 16 bamboo ribs
    K = 10; M = 3
    phis = [2 * math.pi * (i * M + j) / (NRIB * M) for i in range(NRIB) for j in range(M)] + [2 * math.pi]
    ss = np.linspace(0.0, rim_s, K + 1)
    rows = [[cv.point(float(s_), ph) for ph in phis] for s_ in ss]
    ctx.grid(rows, "cloth", "row", crisp=False)
    # inner face of the shell: the camera behind the hero sees the inside of the guard canopy; give it a slightly shifted second skin with
    # lining colour (same role) so that the ribs read as lying between two layers
    # bamboo ribs: slightly inside the paper
    rib_pts = 9
    rib_hi = [float(x) for x in np.linspace(0.04, rim_s, rib_pts)]
    for i in range(NRIB):
        ph = 2 * math.pi * i / NRIB
        path = [cv.rib_point(s_, ph, lift=-0.0042) for s_ in rib_hi]
        ctx.tube(path, [ribw * (1.0 - 0.3 * s_) for s_ in rib_hi], "bamboo", 5, flat=(0.6, 1.0), cap=(False, True))
    # tier 2+: steel strips on top of the ribs (iron-rib parasol)
    for i in range(NRIB):
        ph = 2 * math.pi * i / NRIB
        path = [cv.rib_point(s_, ph, lift=0.0030) for s_ in rib_hi[1:]]
        ctx.tube(path, [0.0021 * (1.0 - 0.25 * s_) for s_ in rib_hi[1:]], "steel", 4, flat=(0.45, 1.0), cap=(False, True))

    # iron wire ring (bracing) at 62 % of the rib and the stretchers to the runner
    s_w = 0.62
    wire = [cv.rib_point(s_w, 2 * math.pi * i / NRIB, lift=-0.007) for i in range(NRIB)]
    ctx.tube(wire, 0.0014, "iron", 4, closed=True)
    s_st = 0.50
    a_mid = APEX - cv.ds(s_st)
    a_run = max(0.12, a_mid - math.sqrt(max(0.40 ** 2 - cv.rs(s_st) ** 2, 0.04 ** 2)))
    for i in range(NRIB):
        ph = 2 * math.pi * i / NRIB
        top = cv.rib_point(s_st, ph, lift=-0.0055)
        low = A(a_run, 0.0075 * math.cos(ph), 0.0075 * math.sin(ph))
        ctx.tube([low, top], 0.0019, "iron", 4, cap=(False, True))
    ctx.lathe([(0.0125, a_run - 0.012), (0.0155, a_run - 0.006), (0.0155, a_run + 0.010), (0.0125, a_run + 0.016)], "iron", seg=14)       # runner

    # iron rim wire and rim tips; tier 3 gold bead on every tip; tier 4 glowing rim; tier 3 plum silk binding band
    rim = [cv.point(rim_s, 2 * math.pi * i / (NRIB * 6), lift=-0.0012) for i in range(NRIB * 6 + 1)]
    ctx.tube(rim, 0.0017, "iron", 4, closed=False)
    glow = [cv.point(rim_s, 2 * math.pi * i / (NRIB * 6), lift=0.0042) for i in range(NRIB * 6 + 1)]
    ctx.tube(glow, 0.0026, "glow", 5)
    band = [[cv.point(s_, ph, lift=0.0008) for ph in phis] for s_ in (0.935, 0.975)]
    ctx.grid(band, "wrap", "row")
    for i in range(NRIB):
        ph = 2 * math.pi * i / NRIB
        e0 = cv.rib_point(rim_s, ph, lift=-0.001); e1 = cv.rib_point(rim_s - 0.03, ph, lift=-0.001)
        d = unit(e0 - e1)
        ctx.lathe([(0.0042, 0.0), (0.0050, 0.006), (0.0032, 0.016), (0.0006, 0.024)], "iron", at=e0 - d * 0.004, axis=d, seg=8)
        ctx.ball(e0 + d * 0.019, 0.0048, "trim", 8, 6)

    # peach blossoms painted on the paper (cloth_trim): five rounded petals around a centre, laid on the surface
    rng = ctx.rng
    placed = []
    tries = 0
    while len(placed) < n_bl and tries < 400:
        tries += 1
        s_ = 0.28 + 0.64 * rng.random(); ph = 2 * math.pi * rng.random()
        if cv.rs(s_) < 0.14: continue
        p = cv.point(s_, ph)
        if any(np.linalg.norm(p - q) < 0.085 for q, _, _ in placed): continue
        # keep off the rib lines: a flower sits on a panel
        pm = (ph / (2 * math.pi / NRIB)) % 1.0
        if pm < 0.22 or pm > 0.78: continue
        placed.append((p, s_, ph))
    for p, s_, ph in placed:
        n = cv.normal(s_, ph); tu = unit(cv.point(min(s_ + 0.02, 1.0), ph) - cv.point(max(s_ - 0.02, 0.0), ph)); tv = unit(np.cross(n, tu))
        size = min(blossom_r * (0.8 + 0.4 * rng.random()), 0.34 * cv.rs(s_) * 2 * math.pi / NRIB * 1.4)
        rot = rng.random() * 6.28
        for k in range(5):
            w0 = rot + 2 * math.pi * k / 5
            dirv = tu * math.cos(w0) + tv * math.sin(w0); side = np.cross(n, dirv)
            rws = []
            for t, w in ((0.0, 0.0), (0.35, 0.70), (0.72, 0.62), (1.0, 0.18)):
                cols = []
                for c in (-1.0, 0.0, 1.0):
                    cols.append(p + dirv * size * t + side * size * 0.55 * w * c + n * (0.0020 + 0.0035 * t * (1 - t) + 0.001 * abs(c) * t))
                rws.append(cols)
            ctx.grid(rws, "cloth_trim", ("dir", n))
        ctx.ball(p + n * 0.0032, 0.0028, "trim", 6, 4)

    # ---- pendant (jade bi disc on a cord) and the pink silk tassel at the butt
    ctx.ring(A(a_but - 0.002, 0.0, 0.0), EU, 0.004, 0.0012, "wrap", 10, 4)
    cord = [A(a_but - 0.012, 0, 0), A(a_but - 0.018, 0.0, -0.012), A(a_but - 0.022, 0.0, -0.028)]
    ctx.tube(cord, 0.0016, "wrap", 4)
    ctx.ring(A(a_but - 0.022, 0.0, -0.045), ES, 0.0165, 0.0062, "jade", 22, 8, flat=(1.0, 0.55))
    parts.tassel_knot(ctx, A(a_but - 0.014, 0.012, 0.0), -EA, tb("material", "tassel"), 1.0, cord="wrap", mode=tb("mode", "socket"), length=tb("length", 0.26),
                      width=tuple(tb("width", [0.014, 0.055])))

    ctx.socket("grip_r", A(0)); ctx.socket("grip_l", A(-0.11)); ctx.sockets["tip"] = ctx.G(A(a_tip)); ctx.sockets["butt"] = ctx.G(A(a_but))
    ctx.sockets["hub"] = ctx.G(A(APEX)); ctx.sockets["rim"] = ctx.G(cv.point(rim_s, 0.0))
    ctx.tips = (A(0.45), A(a_tip))
    ctx.info.update({"reach": -0.11, "two_hand": False, "grip_r": hr, "hit_center": ctx.G(A(0.40)), "hit_radius": round(float(cv.rs(1.0)), 3)})


TYPES = {"parasol": build_parasol}
