"""Beast heads for armor (pauldrons, belt plates, aprons, mantles).  beast_head() builds a stylised head with ears, horns, fangs and an open lower jaw
from lofted ellipse stations, in the local frame of `fwd`/`up` (units of L metres).  Kinds: tiger lion dragon ox wolf.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import _util as U

# stations (x along the muzzle, z centre, half width, half height) of the upper head; jaw = lower jaw stations
HEADS = {
    "tiger": dict(
        st=[(-.45, .02, .03, .03), (-.38, .03, .26, .27), (-.15, .05, .40, .38), (.10, .03, .42, .36), (.32, -.02, .36, .28), (.52, -.07, .33, .22),
            (.72, -.09, .32, .18), (.88, -.09, .24, .14), (.97, -.08, .12, .09), (1.0, -.08, .02, .02)],
        jaw=[(.10, -.24, .28, .09), (.30, -.28, .30, .10), (.55, -.28, .27, .09), (.78, -.25, .20, .07), (.9, -.23, .08, .05), (.93, -.22, .02, .02)],
        ears=[((-.18, .30, .30), (-.24, .36, .58), .11)], fangs=.22, horns=[], mane=0, nose=(.97, -.04), eye=(.30, .30, .12), brow=.035),
    "lion": dict(
        st=[(-.40, .02, .03, .03), (-.34, .03, .26, .27), (-.12, .05, .38, .36), (.10, .02, .40, .34), (.30, -.04, .35, .27), (.48, -.09, .32, .21),
            (.64, -.11, .31, .18), (.78, -.11, .25, .14), (.86, -.10, .12, .09), (.88, -.10, .02, .02)],
        jaw=[(.10, -.24, .27, .09), (.28, -.28, .29, .10), (.50, -.27, .25, .09), (.70, -.24, .18, .07), (.8, -.22, .07, .05), (.83, -.21, .02, .02)],
        ears=[((-.14, .30, .28), (-.18, .34, .46), .09)], fangs=.2, horns=[], mane=1, nose=(.87, -.05), eye=(.28, .29, .12), brow=.04),
    "dragon": dict(
        st=[(-.45, .05, .03, .03), (-.38, .06, .22, .24), (-.15, .08, .30, .30), (.12, .06, .28, .26), (.38, .02, .22, .19), (.68, -.02, .19, .13),
            (.98, -.04, .17, .10), (1.2, -.04, .18, .09), (1.38, -.03, .22, .10), (1.46, -.02, .12, .06), (1.5, -.02, .02, .02)],
        jaw=[(.12, -.18, .20, .07), (.40, -.22, .20, .07), (.80, -.20, .16, .06), (1.15, -.17, .15, .05), (1.36, -.15, .10, .04), (1.4, -.14, .02, .02)],
        ears=[], fangs=.2, horns=[[(-.05, .20, .26), (-.35, .27, .50), (-.75, .31, .68), (-1.1, .28, .70)]], mane=2, nose=(1.46, 0.0), eye=(.30, .24, .13), brow=.04, whisk=True),
    "ox": dict(
        st=[(-.40, .02, .03, .03), (-.33, .03, .30, .30), (-.10, .05, .44, .40), (.14, .02, .46, .36), (.36, -.06, .42, .30), (.56, -.14, .40, .26),
            (.74, -.18, .42, .22), (.88, -.19, .38, .19), (.97, -.18, .20, .12), (1.0, -.18, .02, .02)],
        jaw=[(.15, -.30, .30, .09), (.40, -.36, .30, .10), (.66, -.36, .30, .09), (.86, -.33, .22, .07), (.93, -.31, .02, .02)],
        ears=[((-.12, .44, .12), (-.12, .85, .22), .12)], fangs=.0, horns=[[(-.15, .38, .30), (-.15, .70, .36), (-.02, .92, .62), (.12, .88, .98)]], mane=0, nose=(.99, -.14),
        eye=(.28, .40, .12), brow=.04, ring=True),
    "wolf": dict(
        st=[(-.45, .02, .03, .03), (-.38, .03, .24, .25), (-.15, .05, .34, .33), (.10, .03, .33, .29), (.35, -.03, .26, .20), (.62, -.08, .20, .14),
            (.88, -.10, .17, .11), (1.08, -.10, .10, .07), (1.18, -.09, .02, .02)],
        jaw=[(.10, -.23, .24, .08), (.34, -.26, .20, .08), (.62, -.24, .15, .06), (.92, -.21, .09, .04), (1.1, -.19, .02, .02)],
        ears=[((-.12, .22, .30), (-.20, .27, .70), .13)], fangs=.17, horns=[], mane=0, nose=(1.17, -.09), eye=(.28, .22, .11), brow=.035),
}
ALIASES = {"leopard": "tiger", "panther": "tiger", "beast": "tiger", "tiger_head": "tiger", "lion_head": "lion", "dragon_head": "dragon", "ox_head": "ox", "bull": "ox", "buffalo": "ox",
           "snarling_tiger": "tiger", "fox": "wolf", "bear": "tiger", "boar": "ox"}


def beast_head(c, org, fwd, up, L, kind, mats, w, open_jaw=.45, mane_dir=None):
    """mats: dict(skin, fang, eye, inner[, mane]) material names.  Returns nothing; adds geometry."""
    kind = ALIASES.get(kind, kind); sp = HEADS.get(kind, HEADS["tiger"]); b = c.b
    fwd = V(fwd).normalized(); up = (V(up) - fwd * V(up).dot(fwd)).normalized(); rt = fwd.cross(up); org = V(org)
    P = lambda x, y, z: org + fwd * (x * L) + rt * (y * L) + up * (z * L)
    seg = 14
    def loft(st, m, xf=None):
        rows = []
        for (x, cz, ry, rz) in st:
            row = []
            for q in np.linspace(0, 2 * math.pi, seg + 1):
                y = math.cos(q) * ry; z = cz + math.sin(q) * rz; xx = x
                if xf: xx, y, z = xf(x, y, z)
                row.append(P(xx, y, z))
            rows.append(row)
        cen = [sum((V(p) for p in r[:-1]), V()) / seg for r in rows]
        b.grid(rows, b.metric(rows), w, m, ref=lambda p: min(cen, key=lambda q: (q - V(p)).length_squared))
    skin, fang, eye, inner = mats["skin"], mats["fang"], mats["eye"], mats["inner"]
    loft(sp["st"], skin)
    th = open_jaw; hx, hz = sp["jaw"][0][0], sp["jaw"][0][1]
    def rot(x, y, z):
        dx = x - hx; dz = z - hz
        return hx + dx * math.cos(th) + dz * math.sin(th), y, hz - dx * math.sin(th) + dz * math.cos(th)
    loft(sp["jaw"], skin, rot)
    # mouth interior: dark wedge between the jaws
    if th > .08:
        jx = [s[0] for s in sp["jaw"]]; xe = sp["jaw"][-3][0]
        rows = []
        for q in (-1, 1):
            pass
        top = [P(*rot(x, y, cz + rz * .8)) for (x, cz, ry, rz) in sp["jaw"][:-2] for y in (0,)]
        roof = [P(x, 0, cz - rz * .9) for (x, cz, ry, rz) in sp["st"][3:-2]]
        # fan between the jaw floor line and the roof line (dark red)
        n = min(len(top), len(roof)); rows = [[P(*rot(sp["jaw"][i][0], -sp["jaw"][i][2] * .8, sp["jaw"][i][1] + .02)) for i in range(n)],
                                                 [P(*rot(sp["jaw"][i][0], sp["jaw"][i][2] * .8, sp["jaw"][i][1] + .02)) for i in range(n)]]
        b.grid(rows, b.metric(rows), w, inner, flip=False, ref=lambda p: P(.5, 0, -.9))
    # fangs
    fl = sp["fangs"]
    if fl > 0:
        x = sp["st"][-3][0] - .05; zt = sp["st"][-3][1] - sp["st"][-3][3] * .9; yy = sp["st"][-3][2] * .6
        for sy in (-1, 1):
            U.cone(c, P(x, sy * yy, zt + .03), P(x + .01, sy * yy, zt - fl), .045 * L, fang, w, 8)
            xj, yj, zj = rot(sp["jaw"][-3][0] - .02, sy * sp["jaw"][-3][2] * .6, sp["jaw"][-3][1] + sp["jaw"][-3][3] * .8)
            xt, yt, zt2 = rot(sp["jaw"][-3][0], sy * sp["jaw"][-3][2] * .6, sp["jaw"][-3][1] + sp["jaw"][-3][3] * .8 + fl * .8)
            U.cone(c, P(xj, yj, zj - .02), P(xt, yt, zt2), .035 * L, fang, w, 8)
    # eyes, brows, nose
    ex, ey, ez = sp["eye"]
    for sy in (-1, 1):
        U.blob(c, P(ex, sy * ey, ez), fwd, .065 * L, .12 * L, eye, w, 8)
        b.tube([P(ex + .16, sy * (ey - .14), ez + .09), P(ex + .02, sy * ey, ez + .13), P(ex - .16, sy * (ey + .05), ez + .10)], [.03 * L, .045 * L, .02 * L], skin, w, 6)
    nx, nz = sp["nose"]
    U.blob(c, P(nx, 0, nz), fwd, .075 * L, .13 * L, eye, w, 8)
    for (a, bb, r) in sp["ears"]:
        for sy in (-1, 1):
            U.cone(c, P(a[0], sy * a[1], a[2]), P(bb[0], sy * bb[1], bb[2]), r * L, skin, w, 10)
    for hp in sp["horns"]:
        for sy in (-1, 1):
            path = [P(x, sy * y, z) for (x, y, z) in hp]; n = len(path)
            b.tube(path, [L * (.075 * (1 - i / n) + .008) for i in range(n)], fang if kind == "ox" else skin, w, 8, up=[up] * n)
    if sp.get("whisk"):
        for sy in (-1, 1):
            for k in (0, 1):
                b.tube([P(1.2, sy * .14, -.02 - k * .05), P(.9, sy * (.45 + k * .1), -.10 - k * .1), P(.45, sy * (.8 + k * .2), -.05 - k * .25), P(.1, sy * (1.0 + k * .2), -.3 - k * .3)], [.012 * L, .014 * L, .01 * L, .004 * L], skin, w, 5)
    if sp.get("ring"):
        U.band(c, P(nx + .02, 0, nz - .13), fwd, .08 * L, .014 * L, skin, w, xd=up, n=14)
    if sp["mane"] == 1:
        mn = mats.get("mane", skin)
        for ring, (r0, r1, n, dx) in enumerate(((.42, .95, 20, -.18), (.34, 1.15, 18, -.42))):
            for i in range(n):
                a = (i + .5 * ring) / n * 2 * math.pi
                U.cone(c, P(dx, math.cos(a) * r0, math.sin(a) * r0), P(dx - .45, math.cos(a) * r1, math.sin(a) * r1 - .06), .085 * L, mn, w, 7)
    elif sp["mane"] == 2:
        mn = mats.get("mane", skin)
        for i in range(8):
            U.cone(c, P(-.38 - i * .1, 0, .28 + .06 * i), P(-.55 - i * .1, 0, .50 + .02 * i), .07 * L, mn, w, 6)
