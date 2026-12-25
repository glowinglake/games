"""Beards and moustaches built as geometry: a shell fitted to the jaw (rays from the mouth), hanging strand sheets that stay in front of the neck and chest,
moustaches as flattened tubes on the upper lip.  Skinned to the head, the hanging part to head -> neck -> chest, so it moves with the body.  Strand map: beard_straight / beard_curly / hair_coarse_white.

Common options (every style):
  color  hex / palette key / word        grey 0..1 (mix toward grey)       length  m below the chin (hanging part) or word (chest mid_chest belt waist)
  width  half width factor of the hanging part (1 = default)               thick  stiffness / shell thickness factor (1)
  moustache  none | thin | thick | drooping | upturned | fu_manchu | handlebar | pencil   (every style may add one)      mcolor  hex (default = beard colour)
  texture straight | curly | white       flare  0..1.5 sideways flare of the hanging part (tiger whiskers)          tip  0..1 (1 = pointed, 0 = square cut)
  split  0..1  fork at the tip           grey_chin 0..1 (grey only at the chin)
Shared with the other slots: c.shared['beard_tail'] (lowest z of the beard), ['beard_front'] (most forward y of the hanging part).
Stubble is a face painter: appearance.beard {style: stubble, color, density} paints the jaw in the head texture (slots/face_paint.py).
"""
import math
import numpy as np
from mathutils import Vector as V
from . import style, headlib as H
from ..core import hexc, B
from ..geo import ss


def lm(c):
    """Face landmarks (Blender axes): mouth z, upper lip z, lower lip z, mouth corner half width, chin bottom z, chin front y, jaw half width."""
    if "beard_lm" in c.shared: return c.shared["beard_lm"]
    J = c.J; d = {}
    ez = c.eye_z
    def g(n, dz):
        return J[B + n] if (B + n) in J else None
    up = g("MUpperLip", 0); lo = g("MBottomLip", 0); rc = g("RMouthCorner", 0); lc = g("LMouthCorner", 0)
    d["up_z"] = float(up.z) if up else ez - .062; d["lo_z"] = float(lo.z) if lo else ez - .078
    d["mouth_z"] = (d["up_z"] + d["lo_z"]) / 2
    d["half_w"] = float(abs(rc.x - lc.x) / 2) if rc and lc else .026
    m = (c.bv[:, 2] < d["mouth_z"] - .02) & (c.bv[:, 2] > d["mouth_z"] - .12) & (np.abs(c.bv[:, 0]) < .04) & (c.bv[:, 1] < c.head_c[1] - .02) & np.isin(c.dom, list(c.HEAD))
    d["chin_z"] = float(c.bv[m][:, 2].min()) if m.any() else d["mouth_z"] - .06
    d["chin_y"] = float(c.bv[m][:, 1].min()) if m.any() else c.head_c[1] - .1
    c.shared["beard_lm"] = d
    return d


def _bmat(c, o, kind=None):
    kind = o.get("texture") or kind or "beard"
    kind = {"straight": "beard", "curly": "beard_curly", "white": "white", "grey": "white", "gray": "white"}.get(kind, kind)
    o2 = dict(o)
    g = float(o.get("grey", 0) or 0)
    return H.hair_mat(c, o2, kind if kind != "white" else "white", "beard_main", base="#1a1512", k=1.15)


def _mouth_origin(c):
    L = lm(c); return V((c.head_c[0], c.head_c[1], L["mouth_z"]))


def shell(c, mat, o, top=None, bot=None, extra_len=0.0, off=.006, th_max=84, ncol=21, nrow=6, bottom_phi=None, hang=None, width=1.0, tip=0.0, flare=0.0, split=0.0, narrow=0.35, hang_rows=9, dbl=True, lens=None):
    """Jaw shell + hanging part.  top(th_deg) -> z of the upper edge; hang: z below the chin where the hanging part ends (0 = none).
    Columns run from the left sideburn around the chin to the right; hanging length follows a lens profile (longest at the centre)."""
    L = lm(c); org = _mouth_origin(c); b = c.b
    tt = np.linspace(-math.radians(th_max), math.radians(th_max), ncol)
    top = top or (lambda t: L["mouth_z"] - .012 + .05 * ss(25, 70, abs(t)) + .018 * ss(70, 90, abs(t)))
    rows = []
    phis = []; phib = []
    bot = bot or (lambda t: L["chin_z"] + .006 + (L["mouth_z"] - .02 - L["chin_z"]) * ss(22, 85, t))
    for th in tt:
        z = top(abs(math.degrees(th))); r = c.R_head(z, th)
        phis.append(math.atan2(z - org.z, max(r, .04)))
        zb = bot(abs(math.degrees(th))); rb = c.R_head(zb, th)
        phib.append(math.atan2(zb - org.z, max(rb, .04)))
    thick = off * float(o.get("thick", 1.0))
    for k in range(nrow):
        s = k / (nrow - 1); row = []
        for th, p0, p1 in zip(tt, phis, phib):
            ph = p0 + (p1 - p0) * s ** 1.15
            r = H.ray_out(c, th, ph, origin=org) + thick * (.55 + .45 * ss(0, .3, s))
            row.append(H.sph(c, th, ph, r, org))
        rows.append(row)
    ref = lambda p: V((c.head_c[0], c.head_c[1] + .02, p.z))
    hw = H.hang_w(c)
    allrows = [list(r) for r in rows]
    if hang and hang > 0.004:
        bot = rows[-1]; hrows = []
        zlen = lens or (lambda a: max(0.0, 1 - abs(a) ** (2.2 - 1.4 * (1 - tip))) if tip >= 0 else 1.0)
        ys = [p.y for p in bot]; xs = [p.x for p in bot]; zs = [p.z for p in bot]
        ncols = len(bot); front_min = 9
        grid_front = []; grid_rear = []
        for k in range(1, hang_rows + 1):
            t = k / hang_rows; row = []; rr = []
            for j in range(ncols):
                a = (j / (ncols - 1)) * 2 - 1
                prof = zlen(a) if split <= 0 else zlen(a) * (1 - split * math.exp(-(a * 4.5) ** 2) * .85)
                zl = zs[j] - hang * prof * t
                narrow_k = (1 - narrow * t) if flare <= 0 else (1 + flare * t * .9)
                x = xs[j] * narrow_k * width * (1 - .5 * ss(0, .3, t) * min(1.0, prof * 2.5))
                h = H.hit_front(c, x, zl)
                oy = thick + .012 + .02 * t
                yt = (h - oy) if h is not None else ys[j]
                prev = ys[j] if k == 1 else grid_front[-1][j].y
                y = min(yt, prev + .005)
                p = V((x, y, zl)); row.append(p)
                th_ = .016 * (1 - abs(a) ** 2) * (1 - .4 * t) * float(o.get("thick", 1.0))
                rr.append(V((x, y + th_ + .003, zl)))
                front_min = min(front_min, y)
            grid_front.append(row); grid_rear.append(rr)
        allrows += [list(r) for r in grid_front]
        c.shared["beard_tail"] = min(p.z for r in grid_front for p in r)
        c.shared["beard_front"] = front_min
    uv = []; Ls = [0.0]
    mid = len(allrows[0]) // 2
    for i in range(1, len(allrows)): Ls.append(Ls[-1] + (allrows[i][mid] - allrows[i - 1][mid]).length)
    for i, r in enumerate(allrows):
        u = np.concatenate([[0], np.cumsum([(r[j + 1] - r[j]).length for j in range(len(r) - 1)])])
        uv.append([(u[j], Ls[i]) for j in range(len(r))])
    b.grid(allrows, uv, hw, mat, ref=ref)
    if hang and hang > 0.004 and dbl:
        rr_all = [list(allrows[nrow - 1])] + grid_rear
        uv2 = [[(u, v) for (u, v) in uv[nrow - 1 + i]] for i in range(len(rr_all))]
        b.grid(rr_all, uv2, hw, mat, ref=lambda p: V((p.x, p.y - .3, p.z)))
    return allrows


def moustache(c, o, kind, mat=None):
    L = lm(c); mat = mat or _bmat(c, dict(o, color=o.get("mcolor", o.get("color")), grey=o.get("mgrey", o.get("grey", 0))), None)
    hw = H.head_w(c); z0 = L["up_z"] + .005; hwid = L["half_w"]
    spec = {"thin": (.0048, .6, 1.0, .0, 0, 0), "pencil": (.0035, .5, .8, 0, 0, 0), "thick": (.0105, .7, 1.25, .012, 0, 0), "drooping": (.0075, .65, 1.45, .045, 0, 0),
            "upturned": (.007, .65, 1.25, -.03, 0, 1), "fu_manchu": (.0065, .6, 1.3, .17, 0, 0), "handlebar": (.0075, .65, 1.9, -.03, 0, 1), "bushy": (.0125, .7, 1.4, .02, 0, 0)}[kind]
    rad, flat, wmul, droop, _, curl = spec
    for sgn in (1, -1):
        pts = []; n = 9
        wx = hwid * wmul + (.02 if kind == "handlebar" else 0)
        for i in range(n):
            t = i / (n - 1)
            x = sgn * (.003 + (wx - .003) * (t ** .9)) if kind != "fu_manchu" else sgn * (.003 + (hwid * 1.05 - .003) * min(t * 1.4, 1) ** .9 + .004 * t)
            zz = z0 - .008 * math.sin(min(t * 1.2, 1) * 1.2) - (droop * max(0, t - .5) ** 1.3 * 2.2 if droop > 0 else droop * max(0, t - .55) * 2.2 if droop < 0 else 0)
            if kind == "handlebar" and t > .75: zz += .028 * ((t - .75) / .25) ** 1.4; x += sgn * .006 * ((t - .75) / .25)
            if kind == "fu_manchu" and t > .55: x = sgn * (hwid * 1.05 + .004 + .006 * (t - .55))
            h = H.hit_front(c, x, zz, c.T_head)
            y = (h if h is not None else c.head_c[1] - .1) - (.003 + .003 * (1 - t))
            if kind in ("handlebar", "upturned") and t > .65: y -= .012 * ((t - .65) / .35)
            pts.append(V((x, y, zz)))
        if kind == "fu_manchu": pts = pts[:5] + [pts[4] + V((sgn * .004, -.004, -.03 * k)) for k in range(1, 7)]
        r = [rad * (1.1 - .8 * (i / (len(pts) - 1)) ** 1.5) + .001 for i in range(len(pts))]
        if kind in ("handlebar", "upturned"): r = [rad * (1.0 - .55 * (i / (len(pts) - 1))) for i in range(len(pts))]
        H.lock(c, mat, pts, r, flat, hw if kind != "fu_manchu" else H.hang_w(c), 6, (0, 1, 0) if False else (0, 0, 1))
    c.shared["beard_tail"] = min(c.shared.get("beard_tail", 9), z0 - (droop if droop > 0 else 0))


def _length(c, o, default):
    """Hanging length below the chin in metres from options: length m / word."""
    L = lm(c); v = o.get("length", default)
    if v is None: return default
    words = {"chest": .17, "mid_chest": .26, "belt": .42, "waist": .5, "collar": .1, "short": .06, "neck": .05}
    if isinstance(v, str):
        if v in words: return words[v]
        try: v = float(v)
        except ValueError: return default
    return float(v)


def _mo(c, o, default=None):
    m = o.get("moustache", default)
    if isinstance(m, dict): m = m.get("style")
    if m in (None, False, "none", "None", ""): return None
    m = {"full": "thick", "mid": "thick", "short": "thin", "tidy": "thin", "full_moustache": "thick", "droop": "drooping", "long": "drooping", "stiff": "thick", "t": "thin"}.get(m, m)
    return m if m in ("thin", "thick", "drooping", "upturned", "fu_manchu", "handlebar", "pencil", "bushy") else "thin"


def _finish(c, o, default_mo=None):
    m = _mo(c, o, default_mo)
    if m: moustache(c, o, m)


@style("beard", "none", doc="Clean shaven.")
def none_(c, o): pass


@style("beard", "stubble", doc="Stubble: no geometry, the face painter darkens the jaw in the head texture (colour, density, stubble 0..1); optional moustache geometry.",
       options={"color": "hex", "density": "0.3..1", "moustache": "..."})
def stubble(c, o):
    _finish(c, o, None)


@style("beard", "full_square", default=True, doc="Full square-cut beard from sideburn to sideburn, hanging `length` below the chin (default 0.22), cut straight at the bottom; moustache optional.",
       options={"color": "hex", "length": "m or word", "width": "0.7..1.4", "thick": "factor", "moustache": "thin|thick|drooping|...", "grey": "0..1", "tip": "0..1 (0 square)"})
def full_square(c, o):
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .22), width=float(o.get("width", 1.0)), tip=float(o.get("tip", 0)), narrow=.18, off=.008)
    _finish(c, o, "thick")


@style("beard", "long_flowing", doc="Guan Yu beard: one silky mass to the belt or waist, rounded point; `wind` lifts the tail; moustache optional.",
       options={"color": "hex", "length": "m or word (default belt 0.42)", "width": "0.7..1.4", "grey": "0..1", "moustache": "...", "tip": "0..1"})
def long_flowing(c, o):
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .42), width=float(o.get("width", 1.0)), tip=float(o.get("tip", .8)), narrow=.28, off=.009, hang_rows=14)
    _finish(c, o, "drooping")


@style("beard", "forked", doc="Full beard to mid chest with a fork at the tip (two points); option split 0..1.",
       options={"color": "hex", "length": "m or word", "split": "0..1", "grey": "0..1", "moustache": "..."})
def forked(c, o):
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .26), split=float(o.get("split", .7)), tip=float(o.get("tip", .2)), narrow=.2, off=.008, hang_rows=12)
    _finish(c, o, "thick")


@style("beard", "tiger", doc="Tiger whiskers (Zhang Fei): wide stiff beard that flares sideways and out, to the collarbone; `flare` 0..1.5.",
       options={"color": "hex", "length": "m", "flare": "0..1.5", "width": "factor", "moustache": "...", "thick": "factor"})
def tiger(c, o):
    o = dict(o); o.setdefault("thick", 1.5)
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .14), width=float(o.get("width", 1.15)), tip=-1, flare=float(o.get("flare", .6)), narrow=0, off=.012, hang_rows=8)
    _finish(c, o, "bushy")


@style("beard", "short_bristle", doc="Short coarse stiff bristle cut along the jaw line (veterans): shell 5 to 10 mm, tiny hanging part; texture curly when coarse.",
       options={"color": "hex", "grey": "0..1", "length": "m (0..0.05)", "thick": "factor", "moustache": "..."})
def short_bristle(c, o):
    o = dict(o); o.setdefault("texture", "curly")
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .03), tip=0, narrow=.1, off=.008, hang_rows=3)
    _finish(c, o, None)


@style("beard", "trimmed", doc="Neat short trimmed full beard hugging the jaw (4 to 6 mm), cheek line high, optional length of 0.05.",
       options={"color": "hex", "grey": "0..1", "length": "m", "moustache": "...", "texture": "straight|curly"})
def trimmed(c, o):
    mat = _bmat(c, o); shell(c, mat, o, hang=_length(c, o, .0), off=.0055, top=lambda t: lm(c)["mouth_z"] + .02 + .03 * ss(60, 90, t))
    _finish(c, o, "thin")


@style("beard", "goatee", doc="Chin tuft below the lower lip, hanging `length` (default 0.05), narrow; optional moustache: the classic goatee.",
       options={"color": "hex", "length": "m", "width": "0.6..1.5", "moustache": "...", "grey": "0..1"})
def goatee(c, o):
    mat = _bmat(c, o)
    shell(c, mat, o, top=lambda t: lm(c)["lo_z"] - .004 - .01 * ss(10, 30, t), bot=lambda t: lm(c)["chin_z"] + .006 + .02 * ss(10, 30, t), th_max=30, ncol=13, hang=_length(c, o, .05), width=float(o.get("width", 1.3)), tip=.9, narrow=.4, off=.007, nrow=4)
    _finish(c, o, None)


@style("beard", "thin_goatee", doc="Long thin sage's goatee (Zhang Jiao, Sima Yi): narrow chin beard hanging 0.12 to 0.45 m, pointed.",
       options={"color": "hex", "length": "m or word (default 0.3)", "moustache": "...", "grey": "0..1", "width": "factor"})
def thin_goatee(c, o):
    mat = _bmat(c, o)
    shell(c, mat, o, top=lambda t: lm(c)["lo_z"] - .006, bot=lambda t: lm(c)["chin_z"] + .006 + .02 * ss(8, 24, t), th_max=24, ncol=11, hang=_length(c, o, .3), width=float(o.get("width", 1.0)), tip=1.0, narrow=.45, off=.006, nrow=4, hang_rows=12)
    _finish(c, o, "thin")


@style("beard", "three_tufts", doc="Three tufts (opera laosheng, Zhuge Liang): three separate silky locks from the chin, the middle longest; options length, moustache.",
       options={"color": "hex", "length": "m (default 0.2)", "moustache": "...", "spacing": "m"})
def three_tufts(c, o):
    mat = _bmat(c, o); L = lm(c); ln = _length(c, o, .2); sp = float(o.get("spacing", .022))
    for i, a in enumerate((-1, 0, 1)):
        x0 = a * sp; z0 = L["lo_z"] - .018; h = H.hit_front(c, x0, z0, c.T_head); y0 = (h if h is not None else L["chin_y"]) - .004
        zl = L["chin_z"] - ln * (1 if a == 0 else .78)
        pts = []; n = 10; prev_y = y0
        for k in range(n):
            t = k / (n - 1); z = z0 + (zl - z0) * t; x = x0 * (1 + .9 * t)
            hh = H.hit_front(c, x, z); y = (hh - .016 - .012 * t) if hh is not None else prev_y
            y = min(y, prev_y + .004); prev_y = y; pts.append(V((x, y, z)))
        H.lock(c, mat, pts, [.0125 * (1 - t ** 1.8 * .85) + .0015 for t in np.linspace(0, 1, n)], .5, H.hang_w(c), 6, (1, 0, 0))
        c.shared["beard_tail"] = min(c.shared.get("beard_tail", 9), pts[-1].z)
    _finish(c, o, "thin")


@style("beard", "moustache", doc="Moustache only. `kind`: thin | thick | drooping | upturned | fu_manchu | handlebar | pencil | bushy (or o.moustache).",
       options={"color": "hex", "kind": "moustache shape", "grey": "0..1"})
def moustache_only(c, o):
    k = o.get("kind") or o.get("moustache") or "thin"
    moustache(c, o, _mo(c, {"moustache": k}) or "thin")


@style("beard", "sideburns", doc="Sideburns / mutton chops from the ears down the cheeks to the jaw corner; option length (how far toward the chin, 0.3..1), moustache optional.",
       options={"color": "hex", "length": "0..1 (default 0.55)", "width": "factor", "moustache": "...", "grey": "0..1"})
def sideburns(c, o):
    mat = _bmat(c, o); L = lm(c); org = _mouth_origin(c); ln = float(o.get("length", .55)) if not isinstance(o.get("length"), str) else .55
    for sgn in (1, -1):
        tt = np.linspace(math.radians(70), math.radians(98), 5) * sgn; rows = []
        for k in range(6):
            s = k / 5; row = []
            for th in tt:
                z = c.eye_z - .005 - s * (c.eye_z - .005 - (L["mouth_z"] - .035)) * ln - .0
                r = c.R_head(z, th) + .006; row.append(V((c.head_c[0] + math.sin(th) * r, c.head_c[1] - math.cos(th) * r, z)))
            rows.append(row)
        uv = [[(j * .008, i * .02) for j in range(5)] for i in range(6)]
        c.b.grid(rows, uv, H.head_w(c), mat, ref=lambda p: V((c.head_c[0], c.head_c[1], p.z)))
    _finish(c, o, None)


@style("beard", "patchy_old", doc="Sparse patchy old man's beard: short irregular tufts on the chin and jaw, grey by default; options density 0..1.",
       options={"color": "hex", "grey": "0..1", "density": "0.3..1", "moustache": "thin|..."})
def patchy_old(c, o):
    o = dict(o); o.setdefault("grey", .75); mat = _bmat(c, o); L = lm(c); rng = np.random.default_rng(int(o.get("seed", 21)))
    n = int(14 * float(o.get("density", .7)) + 6)
    org = _mouth_origin(c)
    for i in range(n):
        th = max(-80, min(80, rng.normal(0, 38))); thr = math.radians(th); ph = math.radians(-rng.uniform(8, 50) - (10 if abs(th) > 50 else 0))
        p0 = H.sph(c, thr, ph, H.ray_out(c, thr, ph, origin=org) + .004, org)
        ln = rng.uniform(.03, .08) * (1.4 if abs(th) < 20 else 1)
        d = V((math.sin(thr), -math.cos(thr), 0))
        pts = [p0, p0 + d * .004 + V((0, 0, -ln * .35)), p0 + d * .007 + V((rng.normal(0, .004), 0, -ln * .7)), p0 + d * .008 + V((rng.normal(0, .006), 0, -ln))]
        H.lock(c, mat, pts, [.0085, .0078, .006, .0015], .5, H.hang_w(c), 5, (1, 0, 0))
        c.shared["beard_tail"] = min(c.shared.get("beard_tail", 9), pts[-1].z)
    _finish(c, o, "thin")


@style("beard", "braided", doc="Beard braided into `count` (1..3) braids that hang from the chin; option ties (cord colour), length, beads.",
       options={"color": "hex", "count": "1..3", "length": "m", "ties": "hex", "moustache": "..."})
def braided(c, o):
    mat = _bmat(c, o, "braid") if False else H.hair_mat(c, o, "braid", "beard_braid", base="#1a1512"); L = lm(c); n = int(o.get("count", 2)); ln = _length(c, o, .2)
    sm = _bmat(c, o); shell(c, sm, o, hang=0.0, off=.006, top=lambda t: L["mouth_z"] - .005 + .03 * ss(60, 90, t))
    tm = c.use("beard_ties", "leather_dark", tint=H.color(c, o.get("ties"), "#7a5a3a"))
    xs = {1: [0], 2: [-.018, .018], 3: [-.03, 0, .03]}.get(n, [0])
    for x0 in xs:
        z0 = L["lo_z"] - .02; h = H.hit_front(c, x0, z0, c.T_head); y0 = (h if h is not None else L["chin_y"]) - .006
        pts = []; prev = y0; m = 12
        for k in range(m):
            t = k / (m - 1); z = z0 + (L["chin_z"] - ln - z0) * t; hh = H.hit_front(c, x0, z)
            y = min((hh - .02 - .01 * t) if hh is not None else prev, prev + .004); prev = y; pts.append(V((x0 * (1 + .3 * t), y, z)))
        tw = [1 + .14 * math.sin(i * 2.6) for i in range(m)]
        H.lock(c, mat, pts, [.0105 * (1 - .3 * i / m) for i in range(m)], .9, H.hang_w(c), 8, (1, 0, 0), 1.0, tw)
        H.blob(c, tm, pts[-1] + V((0, 0, .01)), V((0, 0, -1)), [(.0085, 0), (.0095, .003), (.0095, .012), (.007, .015)], H.hang_w(c), 8)
        c.shared["beard_tail"] = min(c.shared.get("beard_tail", 9), pts[-1].z - .01)
    _finish(c, o, "thin")


@style("beard", "chin_strap", doc="Thin line of beard along the jaw (chin strap), 8 mm wide; option moustache.",
       options={"color": "hex", "grey": "0..1", "moustache": "..."})
def chin_strap(c, o):
    mat = _bmat(c, o); L = lm(c)
    shell(c, mat, o, top=lambda t: L["lo_z"] - .012 - .008 * ss(30, 80, t) + .03 * ss(75, 95, t), bot=lambda t: L["chin_z"] + .012 + (L["mouth_z"] - .02 - L["chin_z"]) * ss(22, 85, t), th_max=84, ncol=21, nrow=3, off=.0045)
    _finish(c, o, None)
