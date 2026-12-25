"""Shoulder styles (silhouette first): beast heads, round/square/disc plates, spikes, dragon-scale flares, cloth and silk flaps, fur and pelt mantles,
scalloped women's plates, feather epaulets, mail cowls, bell tassels, tall fan collars, cloud collars/rank mantles, bare shoulders with straps/bandages, per-side mixes.

Common options: side (both|left|right), left/right (dict per side, style `mixed`), size (1.0), color, trim, metal (steel|gold|bronze|brass|iron|lacquer), lining.
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, alias, REG, ALIAS
from . import _util as U
from . import _beast
from ..core import hexc, IDX, BONES
from ..geo import ss


def _frame(c, s):
    S, E_, H, d, f, oo = U.arm_frame(c, s)
    return S, E_, d, f, oo, U.sg(s)


def _mats(c, o, name="shoulder", plate="steel", default_col=None, trim_default=None):
    """Plate, trim and dark materials from the options."""
    pal = c.palette; mk = o.get("metal") if o.get("metal") in U.KINDS else plate
    col = U.col(c, o, ("color", "metal", "plate"), default_col or pal.get("metal", "#c9d2de"))
    trim = U.col(c, o, ("trim", "edge", "border"), trim_default or pal.get("trim", "#c8923a"))
    k = 1.0 if mk in ("lacquer", "leather", "bronze", "brass", "gold", "cloth", "silk", "fur", "tiger", "scale", "dragon", "plate") else 1.0
    pm = U.mat(c, name + "_plate", mk, col)
    tm = U.mat(c, name + "_trim", "gold", trim)
    return pm, tm, col, trim


def _dome(c, s, o, R0, L, plate, trim, w, A=2.05, shape="round", t0=-.07, rim=.012, nv=8, nu=26, lining=None, p=4.0, rise=0.):
    """Cap over the shoulder: rings along the arm axis, radius R0 at the open end, closed toward the neck.  Returns (rows, geometry helper data)."""
    S, E_, d, f, oo, g = _frame(c, s)
    def rad(k, x):
        r = R0 * math.sqrt(max(1 - (1 - k) ** 2, 0)) * (.62 + .38 * k ** .5)
        if shape == "square":
            q = (abs(math.cos(x)) ** p + abs(math.sin(x)) ** p) ** (1 / p); r = r / q * .82
        return r + rim * ss(.82, 1, k) + rise * ss(.6, 1, k) * (abs(x) / A)
    rows = U.shell(c, S, d, oo, f, t0, t0 + L, rad, A, plate, w, nv, nu)
    b = c.b
    b.tube(rows[-1], .0058, trim, w, 6)
    if lining:
        U.shell(c, S, d, oo, f, t0 + .004, t0 + L - .003, lambda k, x: rad(k, x) - .008, A, lining, w, 3, nu, inward=True)
    return rows


# ------------------------------------------------------------------------------------------------------------ beast heads
def _head_mats(c, o, name="shoulder"):
    metal = o.get("metal") if o.get("metal") in U.KINDS else "gold"
    hc = U.col(c, o, ("head", "head_color", "metal"), None)
    skin = U.mat(c, name + "_beast", "brass" if metal in ("gold", "brass") else metal, hc or (U.col(c, o, ("trim",), None) if metal == "gold" else None))
    fang = U.mat(c, name + "_fang", "bone"); eye = c.use(name + "_eye", "trim", tint=hexc("#ffcf5a", 1.6), emission=[1, .7, .2, 2.2])
    inner = c.use(name + "_inner", "leather_red", tint=hexc("#5a0f0c"), dirt=.2)
    return dict(skin=skin, fang=fang, eye=eye, inner=inner, mane=U.mat(c, name + "_mane", "fur", U.col(c, o, ("mane",), "#d9a441"), k=1.0))


def _pauldron_base(c, s, o, plate, trim, w, R0, L, shape="round"):
    return _dome(c, s, o, R0, L, plate, trim, w, shape=shape)


@style("shoulders", "beast_head", doc="Beast-head pauldrons (tiger, lion, dragon, ox, wolf): modelled head with ears or horns, fangs and open jaws over a plate cap.",
       options={"kind": "tiger|lion|dragon|ox|wolf", "size": "1.0", "jaws": "open angle 0..1 (0.45)", "metal": "gold|bronze|brass|steel|iron", "color": "cap hex", "head": "head metal hex",
                "trim": "hex", "lining": "hex", "mane": "lion mane hex", "side": "both|left|right", "lames": "plate rows under the head (2)"})
def beast_head(c, o):
    size = float(o.get("size", 1)); kind = str(o.get("kind", o.get("head", "tiger") if not str(o.get("head", "")).startswith("#") else "tiger"))
    if kind in ("snarling_tiger", "true", "True"): kind = "tiger"
    plate, trim, col, tcol = _mats(c, o, "shoulder", "lacquer" if o.get("metal") == "lacquer" else "steel", default_col=None)
    pcol = U.col(c, o, ("color", "plate"), c.palette.get("accent", "#a8101c")); plate = U.mat(c, "shoulder_cap", "lacquer", pcol)
    hm = _head_mats(c, o)
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); w = U.wsh(c, s, .55); aw = U.arm_weight_fn(c, s)
        _dome(c, s, o, .085 * size, .13 * size, plate, trim, aw, A=1.9, lining=None)
        n = int(o.get("lames", 2))
        for q in range(n):
            t0 = .03 + q * .06 * size; r0 = (.092 + .01 * q) * size; rr = []
            rows = U.shell(c, S, d, oo, f, t0, t0 + .085 * size, lambda k, x, r0=r0: r0 + .012 * k, 1.75, plate, aw, 3, 18)
            c.b.tube(rows[-1], .0055, trim, aw, 6)
        head = S + V((g * .035, -.015, .10 * size)); fwd = V((g * .45, -1, .1)); L = .16 * size
        _beast.beast_head(c, head + fwd.normalized() * (.02 * size), fwd, V((0, 0, 1)), L, kind, hm, w, open_jaw=float(o.get("jaws", .5)))


# ------------------------------------------------------------------------------------------------------------ round / square / disc plates
@style("shoulders", "round_plates", doc="Rounded (or square) plate pauldrons with inlay ring, rivets, optional spikes, emblem and lining; also big discs (shape: disc).",
       options={"size": "1.0 (1.3 big, 1.7 huge)", "shape": "round|square|disc", "color": "hex", "trim": "hex", "inlay": "hex", "studs": "bool/hex", "spikes": "count", "spike_len": "m",
                "emblem": "none|tiger|lion|sun", "lining": "hex", "metal": "steel|iron|lacquer|bronze|gold", "rise": "upturned rim m", "side": "both|left|right"})
def round_plates(c, o):
    size = float(o.get("size", 1)); shape = str(o.get("shape", "round")).replace("round_disc", "disc")
    kind = o.get("metal") if o.get("metal") in U.KINDS else ("steel" if not o.get("leather") else "leather")
    plate, trim, col, tcol = _mats(c, o, "shoulder", kind)
    inlay = U.mat(c, "shoulder_inlay", "gold", U.col(c, o, ("inlay",), tcol))
    stud_c = U.col(c, o, ("studs",), None); studm = U.mat(c, "shoulder_stud", "bronze", stud_c) if stud_c else trim
    lin = None
    if o.get("lining"): lin = U.mat(c, "shoulder_lining", "silk", U.col(c, o, ("lining",), "#9e1b2a"))
    hm = _head_mats(c, dict(o, metal="gold"))
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s); wk = U.wsh(c, s, .6)
        if shape == "disc":
            R = .12 * size; cen = S + V((g * (.085 + .02 * size), -.005, .045))
            _dome(c, s, o, .07, .10, plate, trim, aw, A=1.8)
            U.disc(c, cen, V((g, 0, .15)), R, .016, plate, wk, 36, dome=.012, rim=.009, rim_m=trim)
            U.disc(c, cen + V((g * .014, 0, .002)), V((g, 0, .15)), R * .8, .003, inlay, wk, 30)
            if o.get("emblem", "tiger") in ("tiger", "lion", "dragon", "ox"):
                fw = V((g, 0, .15)).normalized(); _beast.beast_head(c, cen + fw * .022, fw, V((0, -1, 0)), R * 1.2, o.get("emblem", "tiger"), hm, wk, open_jaw=.25)
            for i in range(14):
                a = i / 14 * 6.283; p = cen + V((g * .02, math.cos(a) * R * .93, math.sin(a) * R * .93 * 1.0)); U.stud(c, p, V((g, 0, .15)), .006, studm, wk)
            continue
        rows = _dome(c, s, o, .112 * size, .17 * size, plate, trim, aw, shape=shape, lining=lin, rise=float(o.get("rise", 0)))
        for q in range(int(o.get("lames", 2))):
            t0 = .05 + q * .065 * size; r0 = (.118 + .012 * q) * size
            rl = U.shell(c, S, d, oo, f, t0, t0 + .08 * size, lambda k, x, r0=r0: r0 + .012 * k, 1.9, plate, aw, 3, 22); c.b.tube(rl[-1], .0055, trim, aw, 6)
        # inlay ring and rivets along the crown
        top = rows[len(rows) // 2]; q = len(top) // 2
        for i in (q - 6, q + 6): c.b.tube([V(rows[a][i]) + V((0, 0, .0015)) for a in range(1, len(rows))], .0042, inlay, aw, 6)
        if o.get("studs", True):
            for i in range(3, len(top) - 3, 3): U.stud(c, V(rows[-1][i]) + V((0, 0, .003)), V(rows[-1][i]) - V(rows[-4][i]), .0075 if size < 1.2 else .0095, studm, aw)
        em = str(o.get("emblem", "none"))
        crown = S + d * (.03 * size) + oo * (.098 * size)
        if em == "sun":
            U.disc(c, crown, oo, .035 * size, .004, inlay, aw, 20, dome=.004)
            for i in range(10):
                a = i / 10 * 6.283; xd = (f * math.cos(a) + d * math.sin(a))
                U.cone(c, crown + xd * .036 * size + oo * .003, crown + xd * .056 * size + oo * .003, .006 * size, inlay, aw, 5)
        elif em in ("tiger", "lion", "dragon", "ox"):
            _beast.beast_head(c, crown + oo * .004, oo, f, .07 * size, em, hm, aw, open_jaw=.2)
        n = int(o.get("spikes", 0))
        for i in range(n):
            x = (i - (n - 1) / 2) * (.8 / max(n - 1, 1)) * 1.6 if n > 1 else 0; k = .62
            base = S + d * (-.07 + .14 * size * k) + (oo * math.cos(x) + f * math.sin(x)) * (.095 * size * math.sqrt(max(1 - (1 - k) ** 2, 0)) * (.62 + .38 * k ** .5))
            dirn = (oo * math.cos(x) + f * math.sin(x)) * .8 + d * .2
            U.cone(c, base, base + dirn * float(o.get("spike_len", .08)) * size, .014 * size, trim, aw, 8)


alias("shoulders", "round_pauldrons", "round_plates")
alias("shoulders", "round_disc", "round_plates", shape="disc")
alias("shoulders", "tiger_head_discs", "round_plates", shape="disc", emblem="tiger", size=1.2)
alias("shoulders", "pauldron_short_raised", "round_plates", size=.85, rise=.012, lining="#9e1b2a")
alias("shoulders", "square_plates", "round_plates", shape="square")
alias("shoulders", "square_pauldrons", "round_plates", shape="square", size=1.1)
alias("shoulders", "leather_caps", "round_plates", size=.7, metal="leather", emblem="sun", studs=False, leather=True)
alias("shoulders", "studded_pauldron", "round_plates", size=1.0, metal="leather", studs=True, leather=True)
alias("shoulders", "beast_head_pauldrons", "beast_head")
alias("shoulders", "lion_head", "beast_head", kind="lion")
alias("shoulders", "lion_head_pauldrons", "beast_head", kind="lion")
alias("shoulders", "tiger_head", "beast_head", kind="tiger")
alias("shoulders", "dragon_head", "beast_head", kind="dragon")
alias("shoulders", "ox_head", "beast_head", kind="ox")


# ------------------------------------------------------------------------------------------------------------ spiked
@style("shoulders", "spiked", doc="Heavy spiked pauldrons: a thick cap with a ridge of long spikes (use side/left/right and spikes for lopsided designs).",
       options={"size": "1.0 (1.5 oversized)", "spikes": "count (3)", "spike_len": "m (0.11)", "color": "hex", "trim": "hex", "metal": "iron|steel|lacquer|bronze", "side": "both|left|right"})
def spiked(c, o):
    size = float(o.get("size", 1)); plate, trim, col, tcol = _mats(c, o, "shoulder", o.get("metal") if o.get("metal") in U.KINDS else "iron", default_col="#4a4e56")
    n = int(o.get("spikes", 3)); sl = float(o.get("spike_len", .11))
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        rows = _dome(c, s, o, .105 * size, .15 * size, plate, trim, aw, A=2.0, rim=.02)
        for q in range(2):
            t0 = .02 + q * .07 * size
            r = U.shell(c, S, d, oo, f, t0, t0 + .09 * size, lambda k, x, q=q: (.115 + .012 * q) * size + .014 * k, 1.85, plate, aw, 3, 20)
            c.b.tube(r[-1], .0065, trim, aw, 6)
        for i in range(n):
            x = (i - (n - 1) / 2) * .62 if n > 1 else 0; k = .55
            base = S + d * (-.07 + .15 * size * k) + (oo * math.cos(x) + f * math.sin(x)) * (.105 * size * math.sqrt(1 - (1 - k) ** 2) * (.62 + .38 * k ** .5) - .004)
            dirn = ((oo * math.cos(x) + f * math.sin(x)) * .9 + d * (-.1 + .18 * abs(x) * .0) + V((g * .25, 0, 0))).normalized()
            U.cone(c, base, base + dirn * sl * size * (1.0 if i == n // 2 else .8), .019 * size, plate, aw, 8)
            U.band(c, base, dirn, .021 * size, .005, trim, aw, xd=oo, n=12)


alias("shoulders", "spiked_pauldron", "spiked")
alias("shoulders", "spike_pauldrons", "spiked")


# ------------------------------------------------------------------------------------------------------------ dragon-scale flares
@style("shoulders", "scale_flare", doc="Big flared dragon-scale shoulders: stacked upturned scale layers with a gold rim, wider than the torso (use side for one-sided flares).",
       options={"size": "1.0 (0.8 small)", "layers": "count (3)", "color": "scale tint hex", "trim": "hex", "scale": "dragon|scale|steel|lacquer", "side": "both|left|right"})
def scale_flare(c, o):
    size = float(o.get("size", 1)); sc = o.get("scale") if o.get("scale") in U.KINDS else "dragon"
    pm = U.mat(c, "shoulder_scales", sc, U.col(c, o, ("color",), None)); tm = U.mat(c, "shoulder_trim", "gold", U.col(c, o, ("trim", "edge"), c.palette.get("trim", "#c8923a")))
    n = int(o.get("layers", 3))
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        for q in range(n):
            t0 = -.06 + q * .075 * size; r0 = (.088 + .022 * q) * size
            def rad(k, x, q=q, r0=r0): return r0 + .02 * size * k + .05 * size * (k ** 2) * (1 + .25 * q) - .018 * size * (1 - abs(x) / 2.1) * k
            rows = U.shell(c, S, d, oo, f, t0, t0 + .11 * size, rad, 2.1, pm, aw, 7, 26, shift=lambda k, g=g, q=q: V((g * .018 * k * k * size, 0, .028 * size * k * k)))
            c.b.tube(rows[-1], .0068, tm, aw, 6)
        U.shell(c, S, d, oo, f, -.07, .0, lambda k, x: .072 * math.sqrt(1 - (1 - k) ** 2 + .01), 1.9, tm, aw, 4, 18)


alias("shoulders", "dragon_scale", "scale_flare")
alias("shoulders", "flare_left_only", "scale_flare", side="left", size=.78, scale="lacquer", layers=2)
alias("shoulders", "flared", "scale_flare")
alias("shoulders", "flare", "scale_flare")


# ------------------------------------------------------------------------------------------------------------ cloth flaps
@style("shoulders", "cloth_flaps", doc="Draped cloth or silk flaps over the shoulders: outer cloth, contrasting lining, scalloped or straight hem, edge trim, optional hanging tail.",
       options={"color": "outer hex", "lining": "hex", "edge": "trim hex", "size": "1.0", "length": "m (0.2)", "tail": "bool", "silk": "bool (silk sheen)", "hem": "straight|scallop|point", "side": "both|left|right"})
def cloth_flaps(c, o):
    size = float(o.get("size", 1)); L = float(o.get("length", .24)) * size
    outer = U.mat(c, "shoulder_cloth", "silk" if o.get("silk", True) else "cloth", U.col(c, o, ("color", "outer"), c.palette.get("main", "#e8e8e4")), sway=.0, dirt=.3)
    lin = U.mat(c, "shoulder_lining", "silk", U.col(c, o, ("lining",), c.palette.get("accent", "#8c1c2b")), sway=.0, dirt=.3)
    tm = U.mat(c, "shoulder_trim", "gold", U.col(c, o, ("edge", "trim"), c.palette.get("trim", "#c3a15a")))
    hem = str(o.get("hem", "straight")); A = 1.75
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        def rad(k, x): return .082 + .05 * k ** 1.4 * size + .008 * math.sin(x * 4) * k
        def lenx(x):
            h = 1.0 - .22 * (abs(x) / A)
            if hem == "scallop": h *= 1 + .12 * math.cos(x * 6)
            elif hem == "point": h *= 1 + .3 * (1 - abs(x) / A)
            return h
        # rows with a per-angle hem length: k scales the axis position per column
        nv, nu = 8, 28; rows = []; xs = np.linspace(-A, A, nu + 1)
        for a in range(nv + 1):
            k = a / nv
            rows.append([S + d * (-.07 + (.07 + L * lenx(x)) * k) + V((g * .02 * k, 0, -.012 * k * k)) + (oo * math.cos(x) + f * math.sin(x)) * rad(k, x) for x in xs])
        ref = lambda p: S + d * (V(p) - S).dot(d)
        rr = rows[::-1]; c.b.grid(rr, c.b.metric(rr), aw, outer, ref=ref)
        c.b.grid([[V(p) - (V(p) - ref(p)).normalized() * .006 for p in r] for r in rr], c.b.metric(rr), aw, lin, ref=lambda p: 2 * ref(p) - V(p))
        c.b.tube(rows[-1], .0048, tm, aw, 6)
        c.b.tube([rows[a][0] for a in range(nv + 1)][::-1] + [rows[a][-1] for a in range(nv + 1)], .0035, tm, aw, 5)
        if o.get("tail", False):
            p0 = rows[-1][nu // 2]; U.cone(c, p0, p0 + d * .1 + V((0, 0, -.02)), .02, lin, aw, 8)


alias("shoulders", "silk_flaps", "cloth_flaps", silk=True)
alias("shoulders", "cloth_epaulets", "cloth_flaps", size=.8, length=.12, silk=False)
alias("shoulders", "epaulets", "cloth_flaps", size=.8, length=.12)
alias("shoulders", "silk_epaulets", "cloth_flaps", size=.8, length=.12)


# ------------------------------------------------------------------------------------------------------------ fur and pelt mantles
def _fur_head_mats(c, o):
    hm = _head_mats(c, dict(o, metal="steel")); fur = str(o.get("fur", o.get("kind", "tiger")))
    kind = fur if fur in U.KINDS else "tiger"
    hm["skin"] = U.mat(c, "shoulder_pelt_head", kind, U.col(c, o, ("head_color",), None)); return hm


@style("shoulders", "fur_mantle", doc="Thick fur collar-mantle that puffs over both shoulders (wolf, bear, white fur, tiger); ring of fur tufts.",
       options={"fur": "tiger|leopard|bear|wolf|fur(white)|sheep", "color": "tint hex", "size": "1.0", "drop": "m of drape (0.12)", "tufts": "bool"})
def fur_mantle(c, o):
    size = float(o.get("size", 1)); kind = o.get("fur") if o.get("fur") in U.KINDS else "wolf"
    fm = U.mat(c, "shoulder_fur", kind, U.col(c, o, ("color",), None)); w_ = U.wfix(c, {"chest": .7, "clav_l": .15, "clav_r": .15})
    drop = float(o.get("drop", .12))
    rows = U.collar_rows(c, .012, .05 * size, drop, nr=5, nt=44, wide=.07 * size)
    c.b.grid(rows[::-1], c.b.metric(rows[::-1]), w_, fm, ref=lambda p: V((0, c.cy(c.Z(1.5)), V(p).z - .3)))
    for k, rr in ((5, .034), (3, .03), (0, .026)):
        c.b.tube(rows[k][:-1], rr * size, fm, w_, 8, closed=True, up=[V((0, 0, 1))] * (len(rows[k]) - 1))
    if o.get("tufts", True):
        for i in range(0, 44, 1):
            p = rows[-1][i]; q = rows[-2][i]; U.cone(c, p, p + (p - q).normalized() * .03 + V((0, 0, -.025)), .014 * size, fm, w_, 5)


@style("shoulders", "pelt_mantle", doc="Animal pelt over one (or both) shoulder(s): snarling head on the shoulder top, paws hanging at the front, fur drape.",
       options={"fur": "tiger|leopard|bear|wolf", "head": "tiger|lion|wolf (head kind) or false", "paws": "bool", "side": "left|right|both (default left)", "color": "tint hex", "size": "1.0"})
def pelt_mantle(c, o):
    size = float(o.get("size", 1)); kind = o.get("fur") if o.get("fur") in U.KINDS else "tiger"
    fm = U.mat(c, "shoulder_pelt", kind, U.col(c, o, ("color",), None)); hm = _fur_head_mats(c, dict(o, fur=kind)); claw = U.mat(c, "shoulder_claw", "bone")
    sd = o.get("side", "left"); o2 = dict(o, side=sd)
    for s in U.sides(o2):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.wsh(c, s, .6); aw2 = U.arm_weight_fn(c, s)
        def rad(k, x): return .09 + .06 * k ** 1.2 * size + .012 * math.sin(x * 5) * k
        rows = U.shell(c, S, d, oo, f, -.075, .16 * size, rad, 2.4, fm, aw2, 9, 30, shift=lambda k: V((g * .02 * k, -.01 * k, -.01 * k)))
        for i in range(0, 31, 3):
            p = rows[-1][i]; U.cone(c, p, p + d * .035 + V((0, 0, -.01)), .013, fm, aw2, 5)
        for fb in (-1, 1):                       # pelt flaps hanging over the chest and the back
            r2 = []
            for a in range(5):
                k = a / 4
                r2.append([S + V((-g * (.01 + .075 * j / 6), fb * (.082 + .012 * k), .06 * (1 - k) - .24 * k * size - .012 * j / 6)) for j in range(7)])
            c.b.grid(r2[::-1], c.b.metric(r2), U.wsh(c, s, .25), fm, ref=lambda p, S=S, fb=fb: V((S.x, S.y, S.z - .1)))
        if o.get("head", "tiger") not in (False, "false", "none"):
            hk = str(o.get("head", "tiger")); hk = "tiger" if hk in ("snarling_tiger", "true", "True") else hk
            fwd = V((g * .15, -1, -.18)); _beast.beast_head(c, S + V((g * .03, -.05, .095 * size)) + fwd.normalized() * .02, fwd, V((0, 0, 1)), .17 * size, hk, hm, U.wsh(c, s, .35), open_jaw=.55)
        if o.get("paws", True):
            for i, dx in enumerate((-.03, .035)):
                pc = S + V((g * (.02 + dx) - g * .005, -.115 - i * .01, -.12 - .045 * i))
                U.blob(c, pc, V((0, -.2, -1)), .026, .095, fm, aw, 10)
                for q in (-1, 0, 1): U.cone(c, pc + V((q * .012, -.01, -.045)), pc + V((q * .014, -.016, -.075)), .005, claw, aw, 5)


alias("shoulders", "tiger_skin_mantle", "pelt_mantle", fur="tiger", head="tiger")
alias("shoulders", "leopard_skin_mantle", "pelt_mantle", fur="leopard", head="tiger")
alias("shoulders", "bear_pelt", "pelt_mantle", fur="bear", head="wolf")
alias("shoulders", "fur_collar", "fur_mantle")
alias("shoulders", "fur_trim", "fur_mantle", size=.8)


# ------------------------------------------------------------------------------------------------------------ small women's plates
@style("shoulders", "scallop_plates", doc="Small pauldrons of overlapping petal plates (rows of scallops) with optional fur trim; motif scallop|leaf|snowflake|petal.",
       options={"motif": "scallop|leaf|snowflake|petal", "size": "0.8..1.0", "rows": "count (3)", "color": "hex", "metal": "hex (alias of color)", "trim": "hex", "fur": "hex or true (fur trim)", "side": "both|left|right"})
def scallop_plates(c, o):
    size = float(o.get("size", .9)); motif = str(o.get("motif", "scallop")); n = int(o.get("rows", 3))
    pcol = U.col(c, o, ("color", "metal", "plate"), c.palette.get("metal", "#c4d2e0"))
    pm = U.mat(c, "shoulder_plate", "silver" if motif != "leaf" else "steel", pcol, k=1.0 if motif != "leaf" else 1.0); tm = U.mat(c, "shoulder_trim", "gold", U.col(c, o, ("trim", "edge"), c.palette.get("trim", "#c8923a")))
    furm = U.mat(c, "shoulder_fur", "fur", U.col(c, o, ("fur",), None)) if o.get("fur") else None
    NS = {"scallop": 7, "leaf": 6, "snowflake": 7, "petal": 5}.get(motif, 7)
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        for q in range(n):
            t0 = -.065 + q * .045 * size; A = 1.95 - .1 * q; hl = .085 * size
            def rad(k, x, q=q): return (.075 + .009 * q) * size * (.6 + .4 * math.sqrt(max(1 - (1 - k) ** 2, 0))) + .006 * k
            nv, nu = 5, 30; rows = []
            for a in range(nv + 1):
                k = a / nv; row = []
                for x in np.linspace(-A, A, nu + 1):
                    ph = (x / A + 1) / 2 * NS; fr = ph - math.floor(ph) - .5
                    sc = (1 - (2 * abs(fr)) ** 2) if motif in ("scallop", "petal") else (1 - 1.4 * abs(2 * fr) ** .8) if motif == "leaf" else (1 - (2 * abs(fr)) ** 1.5)
                    tt = (-.065 + q * .045 * size) + (hl * 1.05 + .02 * sc * size) * k
                    row.append(S + d * tt + (oo * math.cos(x) + f * math.sin(x)) * (rad(k, x) + .008 * k * k))
                rows.append(row)
            ref = lambda p, S=S: S + d * (V(p) - S).dot(d)
            rr = rows[::-1]; c.b.grid(rr, c.b.metric(rr), aw, pm, ref=ref); c.b.tube(rows[-1], .0042, tm, aw, 5)
        if motif == "snowflake":
            crown = S + d * (.02) + oo * (.088 * size)
            for i in range(6):
                a = i / 6 * 6.283; ax_ = f * math.cos(a) + d * math.sin(a)
                U.cone(c, crown + ax_ * .004, crown + ax_ * .036 + oo * .004, .006, tm, aw, 5)
                b2 = crown + ax_ * .022
                for sgn in (-1, 1): U.cone(c, b2, b2 + (ax_ * .7 + (f * math.sin(a) - d * math.cos(a)) * sgn * .7) * .016 + oo * .002, .003, tm, aw, 4)
            U.disc(c, crown, oo, .006, .004, tm, aw, 8)
        elif motif == "petal":
            U.disc(c, S + d * .015 + oo * .092 * size, oo, .014, .004, tm, aw, 12, dome=.004)
        if furm is not None:
            rows = U.shell(c, S, d, oo, f, -.08, -.02, lambda k, x: .068 * size + .018 * k, 2.1, furm, aw, 2, 20)
            c.b.tube(rows[-1], .02, furm, aw, 7)
            hemr = U.shell(c, S, d, oo, f, .0, .0, lambda k, x: .1 * size, 2.0, furm, aw, 1, 20) if False else None
            c.b.tube([S + d * (.12 * size + .01 * n) + (oo * math.cos(x) + f * math.sin(x)) * (.085 * size + .009 * n) for x in np.linspace(-1.9, 1.9, 26)], .014, furm, aw, 7)


alias("shoulders", "scalloped_plates", "scallop_plates")
alias("shoulders", "leaf_plates", "scallop_plates", motif="leaf", size=.8, rows=3)
alias("shoulders", "snowflake_plates", "scallop_plates", motif="snowflake")
alias("shoulders", "floral_plates", "scallop_plates", motif="petal")
alias("shoulders", "petal_plates", "scallop_plates", motif="petal")


# ------------------------------------------------------------------------------------------------------------ feather epaulets (wings)
@style("shoulders", "wing_epaulets", doc="Feather epaulets: fans of long feathers sweeping up and back from a small shoulder cap (wings).",
       options={"feather": "crane|pheasant", "count": "feathers per side (9)", "size": "1.0", "color": "cap hex", "trim": "hex", "tint": "feather tint hex", "side": "both|left|right"})
def wing_epaulets(c, o):
    size = float(o.get("size", 1)); n = int(o.get("count", 11)); kind = "pheasant" if o.get("feather") == "pheasant" else "feather"
    fm = c.use("shoulder_feather", "feather_pheasant" if kind == "pheasant" else "feather_crane", tint=hexc(o["tint"]) if o.get("tint") else None, sway=0.)
    plate, trim, col, tcol = _mats(c, o, "shoulder", "steel")
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.wsh(c, s, .5); aw2 = U.arm_weight_fn(c, s)
        _dome(c, s, o, .075 * size, .1 * size, plate, trim, aw2, A=1.8)
        base = S + V((g * .03, .04, .08))
        for i in range(n):
            u = i / (n - 1); ang = (-.25 + u * 1.45)            # angle from the outward horizontal to nearly up
            ln = (.26 + .2 * math.sin(u * 3.1 + .3)) * size * (1.1 if i in (n // 2, n // 2 + 1) else 1.0)
            dirn = V((g * math.cos(ang) * .55, .5 + .1 * u, math.sin(ang) * 1.05 + .35)).normalized()
            wid = .06 * size; side_v = dirn.cross(V((0, 0, 1))); side_v = side_v.normalized() if side_v.length > .1 else V((1, 0, 0))
            p0 = base + V((g * .01 * i, .0, .0) ) + V((0, 0, 0)); rows = []
            for a in range(5):
                k = a / 4; cen = p0 + dirn * (ln * k) + V((g * .02, .05, -.03)) * k * k * 0 + V((0, .06 * ln * k * k * 1.5, -.06 * ln * k * k))
                rows.append([cen + side_v * (wid * (j - 1) * (1 + .6 * math.sin(k * 3.1))) for j in range(3)])
            uv = [[(j / 2, a / 4) for j in range(3)] for a in range(5)]
            c.b.grid(rows, uv, aw, fm, flip=(g < 0), uv1=uv)
            c.b.grid(rows, uv, aw, fm, flip=(g >= 0), uv1=uv)


alias("shoulders", "feather_epaulets", "wing_epaulets")
alias("shoulders", "wings", "wing_epaulets")


# ------------------------------------------------------------------------------------------------------------ mail cowl
@style("shoulders", "chain_mail", doc="Chain-mail shoulder cowl: a ring-mail drape over each shoulder to the upper arm, leather edge, mail collar ring.",
       options={"size": "1.0", "color": "mail tint hex", "trim": "edge hex", "collar": "bool", "side": "both|left|right"})
def chain_mail(c, o):
    size = float(o.get("size", 1)); mm = U.mat(c, "shoulder_mail", "mail", U.col(c, o, ("color",), None)); lm = U.mat(c, "shoulder_edge", "leather", U.col(c, o, ("trim", "edge"), "#3a2c22"))
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        rows = U.shell(c, S, d, oo, f, -.075, .20 * size, lambda k, x: .088 + .05 * k ** 1.3 * size + .01 * math.sin(x * 6) * k, 2.6, mm, aw, 9, 30)
        c.b.tube(rows[-1], .0055, lm, aw, 6)
    if o.get("collar", True):
        zc = c.Z(1.53); wn = U.wfix(c, {"chest": .7, "neck": .3})
        for z, off, r in ((zc, .02, .012), (zc - .035, .028, .012)):
            pts = [c.torso_point(z, t, off) for t in np.linspace(-math.pi, math.pi, 36, endpoint=False)]
            c.b.tube(pts, r, mm, wn, 6, closed=True)


alias("shoulders", "mail_cowl", "chain_mail")
alias("shoulders", "mail_shoulders", "chain_mail")


# ------------------------------------------------------------------------------------------------------------ bell tassel
@style("shoulders", "bell_tassel", doc="Small leather strap pad with a bronze bell and a cloth-simulated tassel (usually one side only).",
       options={"side": "right (default)|left|both", "color": "pad hex", "tassel": "hex", "bell": "bronze|brass|gold|hex", "size": "1.0", "len": "tassel m (0.34)"})
def bell_tassel(c, o):
    o = dict(o); o.setdefault("side", "right"); size = float(o.get("size", 1))
    pad = U.mat(c, "shoulder_pad", "brigandine", U.col(c, o, ("color",), c.palette.get("main", "#1f7a8c")))
    tm = U.mat(c, "shoulder_trim", "gold", U.col(c, o, ("trim",), "#c9a24a")); bell = U.mat(c, "shoulder_bell", "bronze" if o.get("bell", "bronze") == "bronze" else "brass", None)
    tas = c.use("shoulder_tassel", "tassel", tint=hexc(U.col(c, o, ("tassel",), "#c9a24a")))
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        rows = _dome(c, s, o, .083 * size, .11 * size, pad, tm, aw, A=1.8)
        pos = S + V((g * .085 * size, -.005, .01)) + d * .0
        U.band(c, pos + V((0, 0, .02)), d, .052, .009, tm, aw, xd=oo, n=16)
        U.stud(c, pos + oo * .0 + V((g * .01, 0, .045)), V((0, 0, 1)), .01, tm, aw)
        bp = S + d * (.12 * size) + oo * .02 + V((g * .01, 0, -.02)) + f * .02
        c.b.tube([S + d * .11 + oo * .07 * size, bp], .004, tm, aw, 6)
        U.lathe_at(c, [(.001, .0), (.013, -.004), (.019, -.016), (.021, -.028), (.016, -.035), (.002, -.036)], bp + V((0, 0, -.02)), V((0, 0, 1)), bell, aw, 14)
        U.stud(c, bp + V((0, 0, -.052)), V((0, 0, -1)), .006, tm, aw)
        c.cloth("tassel", "ua_" + s, [bp + V((0, 0, -.054))], float(o.get("len", .34)), [.03, .045], tas)


alias("shoulders", "bell_tassel_right_only", "bell_tassel")
alias("shoulders", "tassel", "bell_tassel")


# ------------------------------------------------------------------------------------------------------------ collars and mantles
@style("shoulders", "fan_collar", doc="Tall fan-shaped collar of stiff plates standing behind the head and shoulders (peacock fan), gold-edged.",
       options={"plates": "count (11)", "height": "m (0.34)", "color": "outer hex", "trim": "hex", "lining": "hex", "spread": "radians (2.5)"})
def fan_collar(c, o):
    n = int(o.get("plates", 11)); H = float(o.get("height", .34)); spread = float(o.get("spread", 2.6))
    pm = U.mat(c, "shoulder_fan", "lacquer", U.col(c, o, ("color",), c.palette.get("accent", "#a8101c"))); tm = U.mat(c, "shoulder_trim", "gold", U.col(c, o, ("trim", "edge"), c.palette.get("trim", "#c8a24a")))
    lm = U.mat(c, "shoulder_lining", "silk", U.col(c, o, ("lining",), c.palette.get("main", "#e8e8e4")))
    w_ = U.wfix(c, {"chest": .7, "spine2": .3}); zb = c.Z(1.53); cyn = c.cy(zb) + .075
    for i in range(n):
        u = i / (n - 1) * 2 - 1; ang = u * spread / 2; hh = H * (1 - .28 * abs(u) ** 1.5) * (1.0 + .08 * math.cos(u * 6))
        # plate in plan angle `ang` behind the neck, leaning outward
        out = V((math.sin(ang), math.cos(ang), 0)); r0 = .125 + .02 * abs(u)
        p0 = V((0, cyn, zb)) + out * r0; lean = .55 + .1 * abs(u); rows = []
        wd = .052
        for a in range(6):
            k = a / 5; cen = p0 + out * (hh * k * lean) + V((0, 0, hh * k)); side = out.cross(V((0, 0, 1))).normalized()
            wk = wd * (1 + .5 * k) * (1 - .15 * ss(.8, 1, k)); rows.append([cen + side * wk * (j / 2 - 1) for j in range(5)])
            for j in range(5): rows[-1][j] = rows[-1][j] + out * (-.012 * (1 - (j / 2 - 1) ** 2) * k * 0)
        # rounded top: pull the corner columns down
        for j in (0, 4):
            rows[-1][j] = rows[-1][j] + V((0, 0, -.04 * wd / .052))
        c.b.grid(rows, c.b.metric(rows), w_, pm, ref=lambda p, o_=out: V(p) - o_ * 1.0)
        rows2 = [[V(p) + out * .004 for p in r] for r in rows]
        c.b.grid(rows2[::-1], c.b.metric(rows2), w_, lm, ref=lambda p, o_=out: V(p) + o_ * 1.0)
        c.b.tube([rows[0][0]] + [rows[a][0] for a in range(6)] + [rows[5][1], rows[5][2], rows[5][3]] + [rows[a][4] for a in range(5, -1, -1)], .004, tm, w_, 5)


alias("shoulders", "peacock_collar", "fan_collar")
alias("shoulders", "high_collar", "fan_collar", height=.22, plates=9)
alias("shoulders", "tall_collar", "fan_collar", height=.26, plates=9)


@style("shoulders", "cloud_collar", doc="Soft cloud collar / rank mantle laid over the shoulders: scalloped cloud edge, fringe, optional pattern and petal plates; size wide = rank mantle.",
       options={"size": "1.0 (1.4 wide mantle)", "color": "cloth hex", "edge": "trim hex", "fringe": "hex", "pattern_color": "hex", "plate_color": "hex", "petal_plates": "count per side (0..5)", "scallops": "count (10)", "tex": "brocade preset: cloud|crane|lotus|dragon"})
def cloud_collar(c, o):
    size = float(o.get("size", 1)); wide = o.get("size") == "wide"
    if wide: size = 1.35
    nsc = int(o.get("scallops", 10)); tex = {"cloud": "brocade_cloud", "black_cloud": "brocade_cloud", "crane": "brocade_crane", "lotus": "brocade_lotus", "dragon": "brocade_dragon"}.get(str(o.get("pattern", o.get("tex", "cloud"))), "brocade_cloud")
    body_c = U.col(c, o, ("color",), c.palette.get("main", "#f6dfe4"))
    cm = c.use("shoulder_collar", tex, tint=hexc(body_c, 1.0), sway=0.0, gray=.0 if False else 1.0, has_cord=1, cord_tint=hexc(U.col(c, o, ("pattern_color",), "#c2a45a")))
    em = U.mat(c, "shoulder_edge", "gold", U.col(c, o, ("edge", "trim"), c.palette.get("trim", "#d6b56a")))
    fr = U.mat(c, "shoulder_fringe", "silk", U.col(c, o, ("fringe",), "#c2517a")); w_ = U.wfix(c, {"chest": .7, "clav_l": .15, "clav_r": .15})
    def rfun(t):
        base = (.145 + .105 * abs(math.sin(t)) ** .9) * size + .02
        return base * (1 + .06 * math.cos(t * nsc * 2 * (1 if True else 0)) ** 2 * 0) + .018 * size * (math.cos(t * nsc) ** 2 - .5) * 2
    rows = U.collar_rows(c, .012, .06 * size, .13 * size, nr=6, nt=72, wide=.09 * size)
    c.b.grid(rows[::-1], c.b.metric(rows[::-1]), w_, cm, ref=lambda p: V((0, c.cy(c.Z(1.5)), c.Z(1.2))))
    c.b.tube(rows[-1][:-1], .0055, em, w_, 6, closed=True)
    for i in range(0, 72, 2):
        p = rows[-1][i]; c.b.tube([p, p + V((0, 0, -.035 - .01 * (i % 4 == 0)))], .0028, fr, w_, 4)
    npl = int(o.get("petal_plates", 0))
    if npl:
        pl = U.mat(c, "shoulder_petal", "lacquer", U.col(c, o, ("plate_color",), "#5a4a42")); aw_ = {s: U.wsh(c, s, .3) for s in ("l", "r")}
        for s in U.sides(o):
            S, E_, d, f, oo, g = _frame(c, s)
            for q in range(npl):
                ang = (q - (npl - 1) / 2) * .5; base = S + V((g * .02, 0, .085)) + (f * math.sin(ang) * .0) + d * (.0)
                cen = S + d * (-.01 + .035 * (1 - abs(ang))) + (oo * math.cos(ang * 1.6) + f * math.sin(ang * 1.6)) * .088
                nrm = (oo * math.cos(ang * 1.6) + f * math.sin(ang * 1.6)); tip = cen + nrm * .006 + d * .085 + (V((0, 0, -.03)))
                rows_ = []
                for a in range(4):
                    k = a / 3; cc = cen + (tip - cen) * k + nrm * (.012 * math.sin(k * 3.1)); wd = .028 * math.sin(k * 2.6 + .5) + .004
                    side = d.cross(nrm).normalized(); rows_.append([cc + side * wd * (j / 2 - 1) for j in range(5)])
                c.b.grid(rows_, c.b.metric(rows_), aw_[s], pl, ref=lambda p, S=S: V(p) + V((0, 0, 1)) * 0 + (V(p) - S).normalized() * -1.0)
                c.b.tube([r[0] for r in rows_] + [rows_[-1][1]] + [r[-1] for r in rows_[::-1]], .0038, em, aw_[s], 5)


alias("shoulders", "rank_mantle", "cloud_collar", size="wide", petal_plates=0)
alias("shoulders", "yunjian", "cloud_collar")
alias("shoulders", "mantle", "cloud_collar", size=1.2)


# ------------------------------------------------------------------------------------------------------------ bare shoulders
@style("shoulders", "bare", doc="No plates. Optional strap pad (strap: hex), bandage (bandage: hex, stain: hex) or bare skin; nothing is built for `none`.",
       options={"strap": "hex: leather strap across the shoulder", "pad": "bool strap pad", "bandage": "hex", "stain": "hex", "trim": "hex", "side": "both|left|right"})
def bare(c, o):
    strap = U.col(c, o, ("strap", "color") if o.get("strap") or o.get("pad") or o.get("style") in ("strap_pad", "strap_bare") else ("strap",), None)
    if o.get("style") in ("strap_pad", "strap_bare") and strap is None: strap = "#6b5a4a"
    for s in U.sides(o):
        S, E_, d, f, oo, g = _frame(c, s); aw = U.arm_weight_fn(c, s)
        if strap:
            lm = U.mat(c, "shoulder_strap", "leather", strap); tm = U.mat(c, "shoulder_trim", "silver", U.col(c, o, ("trim",), "#a8b9c9"))
            _dome(c, s, o, .082, .075, lm, tm, aw, A=1.6, rim=.004)
            c.b.tube([c.torso_point(c.Z(1.45), math.pi - .9 * g, .006), S + oo * .09 + d * .01, c.torso_point(c.Z(1.45), .9 * g, .006)], .012, lm, U.wfix(c, {"chest": .8, f"clav_{s}": .2}), 6)
        if o.get("bandage"):
            bm = U.mat(c, "shoulder_bandage", "cloth", U.col(c, o, ("bandage",), "#b8a98a"), dirt=.6)
            helix(c, S + d * .01, S + d * .15, .062, .06, 3.2, .045, bm, aw)
            if o.get("stain"):
                sm = U.mat(c, "shoulder_stain", "cloth", U.col(c, o, ("stain",), "#6a2a1a"), dirt=.8)
                helix(c, S + d * .06, S + d * .09, .0635, .0635, .6, .03, sm, aw, phase=1.2)


def helix(*a, **k): return U.helix(*a, **k)


alias("shoulders", "bare_bandaged", "bare", bandage="#b8a98a", stain="#6a2a1a")
alias("shoulders", "strap_pad", "bare")
alias("shoulders", "strap_bare", "bare")
alias("shoulders", "none", "bare")


# ------------------------------------------------------------------------------------------------------------ mixed sides
def _resolve(name):
    if name in ALIAS.get("shoulders", {}): a = ALIAS["shoulders"][name]; return a["style"], {k: v for k, v in a.items() if k != "style"}
    return name, {}


@style("shoulders", "mixed", doc="Different style per side: `left` and `right` are option dicts with their own `style`/`type` (or `bare`/`none`). Common options (color, trim...) are shared.",
       options={"left": "dict with style + options, or 'bare'", "right": "dict with style + options, or 'bare'"})
def mixed(c, o):
    common = {k: v for k, v in o.items() if k not in ("left", "right", "style")}
    for s in ("l", "r"):
        sub = o.get(U.SIDE_NAME[s])
        if sub is None or sub is False: continue
        if isinstance(sub, str): sub = {"style": sub}
        sub = dict(sub); name = sub.pop("style", None) or sub.pop("type", None) or ("bare" if sub.get("bare") else "round_plates")
        if sub.pop("bare", None) is True and name == "round_plates": name = "bare"
        st, defaults = _resolve(name)
        if name in ("bare", "none"): st = "bare"
        if st not in REG["shoulders"]: st = "round_plates"
        oo = dict(common, **defaults); oo.update(sub); oo["side"] = s; oo["style"] = name
        REG["shoulders"][st][0](c, oo)


def infer(o):
    """Style from free-form author keys when no style/type is given."""
    if o.get("left") or o.get("right"): return "mixed"
    if o.get("bandage") or o.get("strap"): return "bare"
    if o.get("spikes"): return "spiked"
    if o.get("fur"): return "fur_mantle"
    return "round_plates"


from . import INFER as _INFER
_INFER["shoulders"] = infer
