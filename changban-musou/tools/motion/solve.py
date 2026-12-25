"""Retarget solver (pure python, no Blender): source landmarks -> our 22-bone pose format.

Input: a cache file written by extract_blender.py and a clip spec (see retarget.py / docs/MOTIONS.md).
Output: motion dict (see docs/MOTIONS.md "File format").  Run with python3 -I.
"""
import gzip, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import rigmath as rm
from rigmath import (add, sub, mul, dot, cross, length, norm, mmul, mvec, tr, cols, col, eul, get_euler, I3, D2R, R2D)

FPS = 30.0
OUR = rm.rig()
PELVIS_H = OUR.offs[0][1]
ANKLE = rm.ANKLE
LEG_REACH = (length(OUR.offs[OUR.id["ll_l"]]) + length(OUR.offs[OUR.id["foot_l"]])) * 0.998

# ------------------------------------------------------------------ small helpers
def load_cache(path):
    with gzip.open(path, "rt") as fh:
        return json.load(fh)

def gsmooth(a, sigma, periodic=False):
    """Gaussian smoothing of a list of floats, sigma in samples."""
    n = len(a)
    if sigma < 0.3 or n < 3: return list(a)
    r = int(math.ceil(sigma * 3))
    ker = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-r, r + 1)]
    out = []
    for i in range(n):
        s = 0.0; w = 0.0
        for j, k in zip(range(i - r, i + r + 1), ker):
            if periodic: jj = j % n
            else: jj = min(n - 1, max(0, j))
            s += a[jj] * k; w += k
        out.append(s / w)
    return out

def unwrap(a):
    out = [a[0]]
    for x in a[1:]:
        d = x - out[-1]
        d -= 2 * math.pi * round(d / (2 * math.pi))
        out.append(out[-1] + d)
    return out

def shortest_arc(a, b):
    """Rotation matrix taking unit vector a to unit vector b by the shortest arc."""
    c = cross(a, b); sn = length(c); cs = dot(a, b)
    if sn < 1e-9:
        if cs > 0: return I3
        return rm.axis_angle((1.0, 0.0, 0.0), math.pi)
    return rm.axis_angle(c, math.atan2(sn, cs))

def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)

def angle_between(a, b):
    return math.acos(max(-1.0, min(1.0, dot(norm(a), norm(b)))))

def rotvec_mul(m, v): return mvec(m, v)

def solve_composite(R, scales, iters=10):
    """Find v (degrees) such that eul(v*s0) * eul(v*s1) * ... == R (Gauss-Newton on the rotation vector)."""
    def comp(v):
        m = I3
        for s in scales: m = mmul(m, eul(mul(v, s)))
        return m
    v = get_euler(R)  # starting guess
    v = tuple(v)
    for _ in range(iters):
        C = comp(v)
        err = rm.rotvec_of(mmul(R, tr(C)))
        if length(err) < 1e-5: break
        J = []
        d = 0.5
        for i in range(3):
            vv = list(v); vv[i] += d
            dr = rm.rotvec_of(mmul(comp(tuple(vv)), tr(C)))
            J.append(tuple(x / d for x in dr))  # column i: d rotvec / d degrees
        # solve J * dv = err   (J columns J[i])
        a = [[J[0][r], J[1][r], J[2][r]] for r in range(3)]
        det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0]) + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]))
        if abs(det) < 1e-12: break
        def det3(m): return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
        dv = []
        for c in range(3):
            mm = [row[:] for row in a]
            for r in range(3): mm[r][c] = err[r]
            dv.append(det3(mm) / det)
        v = tuple(x + y for x, y in zip(v, dv))
    return v

# ------------------------------------------------------------------ source resampling
class Source:
    def __init__(self, cache):
        self.c = cache
        self.fps = cache["fps"]
        self.frames = cache["frames"]
        self.t = [(f - self.frames[0]) / self.fps for f in self.frames]
        self.lm = cache["lm"]
        self.orient = {k: [((m[0], m[1], m[2]), (m[3], m[4], m[5]), (m[6], m[7], m[8])) for m in v] for k, v in cache["or"].items()}
        self.rest = cache["rest"]["lm"]

    def time_of_frame(self, f):
        # fractional source frame -> seconds from first sample
        fr = self.frames
        if f <= fr[0]: return 0.0
        if f >= fr[-1]: return self.t[-1]
        lo, hi = 0, len(fr) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if fr[mid] <= f: lo = mid
            else: hi = mid
        u = (f - fr[lo]) / (fr[hi] - fr[lo])
        return self.t[lo] + u * (self.t[hi] - self.t[lo])

    def _idx(self, t):
        lo, hi = 0, len(self.t) - 1
        if t <= self.t[0]: return 0, 0, 0.0
        if t >= self.t[-1]: return hi, hi, 0.0
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.t[mid] <= t: lo = mid
            else: hi = mid
        return lo, hi, (t - self.t[lo]) / (self.t[hi] - self.t[lo])

    def resample(self, times):
        lm = {k: [] for k in self.lm}
        orr = {k: [] for k in self.orient}
        for t in times:
            lo, hi, u = self._idx(t)
            for k, arr in self.lm.items():
                a, b = arr[lo], arr[hi]
                lm[k].append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u))
            for k, arr in self.orient.items():
                orr[k].append(arr[lo] if u < 1e-6 else rm.slerp_mat(arr[lo], arr[hi], u))
        return lm, orr

# ------------------------------------------------------------------ main solve
def auto_loop(src, t0, t1, period):
    """Find the best seamless cycle (start, end) inside [t0, t1] (source seconds) with length near `period` seconds."""
    nsamp = int((t1 - t0) * FPS)
    times = [t0 + k / FPS for k in range(nsamp + 1)]
    lm, _ = src.resample(times)
    feats = []
    H = max(1e-6, src.rest["pelvis"][2] - min(src.rest["toe_l"][2], src.rest["toe_r"][2]))
    for k in range(len(times)):
        l = sub(lm["hip_l"][k], lm["hip_r"][k]); a = math.atan2(-l[0], l[1])
        c, sn = math.cos(a), math.sin(a)
        left = (-sn, c, 0.0); fwd = (c, sn, 0.0)
        p = lm["pelvis"][k]
        f = [p[2] / H]
        for nm in ("elb_l", "wr_l", "elb_r", "wr_r", "knee_l", "ankle_l", "knee_r", "ankle_r", "head", "spine_top"):
            q = sub(lm[nm][k], p)
            f += [dot(q, left) / H, q[2] / H, dot(q, fwd) / H]
        feats.append(f)
    best = None
    lo, hi = max(8, int(period * FPS * 0.7)), int(period * FPS * 1.45)
    for T in range(lo, min(hi, len(feats) - 4) + 1):
        for i0 in range(0, len(feats) - T - 1, 1):
            jn = min(T, len(feats) - i0 - T)
            if jn < T: continue
            e = 0.0
            for j in range(0, T, 2):
                a, b = feats[i0 + j], feats[i0 + T + j]
                e += sum((x - y) ** 2 for x, y in zip(a, b))
            e /= (T / 2.0)
            # prefer longer cycles slightly when equal (full gait cycle = two steps), penalise odd choices
            e *= 1.0 + 0.0 * T
            if best is None or e < best[0]: best = (e, i0, T)
    if best is None: return t0, t1
    _, i0, T = best
    return t0 + i0 / FPS, t0 + (i0 + T) / FPS

def solve_clip(cache, spec):
    src = Source(cache)
    fps_src = src.fps
    f_first, f_last = spec.get("frames", [src.frames[0], src.frames[-1]])
    loop = bool(spec.get("loop", False))
    speed = float(spec.get("speed", 1.0))
    t0 = src.time_of_frame(f_first); t1 = src.time_of_frame(f_last)
    if spec.get("loop") == "auto":
        t0, t1 = auto_loop(src, t0, t1, float(spec.get("period", 1.0)))
        loop = True
    dur_src = t1 - t0
    if dur_src <= 1e-6: raise ValueError("empty frame range")
    dur_out = dur_src / speed
    if loop:
        n = max(4, int(round(dur_out * FPS)))
        dt_src = dur_src / n                  # exact period, one extra sample is used for closure only
        times = [t0 + k * dt_src for k in range(n + 1)]
    else:
        n = max(2, int(round(dur_out * FPS)) + 1)
        dt_src = dur_src / (n - 1)
        times = [t0 + k * dt_src for k in range(n)]
    if spec.get("reverse"): times = times[::-1] if not loop else [t0 + (n - k) * dt_src for k in range(n + 1)]
    eff_speed = dt_src * FPS                  # source seconds per output frame * 30 = real speed factor
    dt = 1.0 / FPS
    lm, orr = src.resample(times)
    M = len(times)                            # samples incl. closure sample for loops
    L = lambda name, k: lm[name][k]

    # ---- scale and ground
    rest = src.rest
    gr = min(rest["toe_l"][2], rest["toe_r"][2])          # ground height of the rest pose (ball of the foot)
    pel_rest_h = rest["pelvis"][2] - gr
    s = PELVIS_H / pel_rest_h
    g0 = float(spec.get("ground", 0.0))
    a_src = {sd: rest["ankle_" + sd][2] - gr for sd in ("l", "r")}
    t_src = {sd: rest["toe_" + sd][2] - gr for sd in ("l", "r")}
    # rest foot pitch/yaw (flat foot reference)
    def foot_dir_rest(sd):
        d = sub(tuple(rest["toe_" + sd]), tuple(rest["ankle_" + sd]))
        return d
    # rest heading from the hips line
    hl0 = sub(tuple(rest["hip_l"]), tuple(rest["hip_r"]))
    psi_rest = math.atan2(-hl0[0], hl0[1])  # heading of (left x up) : fwd = (ly, -lx) -> atan2(-lx, ly)

    # ---- heading per sample (pelvis hips line), unwrapped
    psi = []
    prev = None
    for k in range(M):
        l = sub(L("hip_l", k), L("hip_r", k))
        lh = (l[0], l[1])
        if math.hypot(*lh) < 0.35 * length(l):
            l2 = sub(L("sh_l", k), L("sh_r", k)); lh = (l2[0], l2[1])
        if math.hypot(*lh) < 1e-6 and prev is not None: psi.append(prev); continue
        ang = math.atan2(-lh[0], lh[1])
        psi.append(ang); prev = ang
    psi = unwrap(psi)
    root_mode = spec.get("root", "uniform" if loop else "smooth")
    sig_s = float(spec.get("sigma", 0.2))
    if root_mode == "exact": sig_s = 0.0
    sig = sig_s * FPS   # sigma in output samples (30 per second)
    P = [L("pelvis", k) for k in range(M)]
    px = [p[0] for p in P]; py = [p[1] for p in P]
    if root_mode == "uniform":
        psi_out = [sum(psi[:n]) / n] * M
        vx = (px[n] - px[0]) / (n * dt_src / 1.0)  # world units per source second
        vy = (py[n] - py[0]) / (n * dt_src / 1.0)
        mx = sum(px[:n]) / n; my = sum(py[:n]) / n
        rx = [mx + vx * (times[k] - (times[0] + times[n]) / 2) for k in range(M)]
        ry = [my + vy * (times[k] - (times[0] + times[n]) / 2) for k in range(M)]
    else:
        psi_out = gsmooth(psi, float(spec.get("sigma_yaw", sig_s)) * FPS, False) if sig_s > 0 else list(psi)
        rx = gsmooth(px, sig, False); ry = gsmooth(py, sig, False)

    # heading definition: ang = atan2(-lx, ly) with left=(lx,ly): left = (-sin(ang), cos(ang)); fwd = (cos(ang), sin(ang))
    def axes(k):
        a = psi_out[k]
        left = (-math.sin(a), math.cos(a), 0.0); fwd = (math.cos(a), math.sin(a), 0.0)
        return left, fwd
    Mroot = []
    for k in range(M):
        left, fwd = axes(k)
        Mroot.append(cols(left, (0.0, 0.0, 1.0), fwd))   # world <- root
    RootT = [tr(m) for m in Mroot]

    def to_loc(v, k):  # world displacement -> root coordinates (x left, y up, z forward)
        return mvec(RootT[k], v)
    def to_loc_pt(v, k):
        return mvec(RootT[k], (v[0] - rx[k], v[1] - ry[k], v[2]))

    # ---- body orientation (from landmark geometry, so it does not depend on the rest pose of the source rig)
    def frame_from(left, up_hint):
        l = norm(left)
        fw = norm(cross(l, up_hint))
        if length(fw) < 1e-6: fw = (0.0, 0.0, 1.0)
        up = norm(cross(fw, l))
        return cols(l, up, fw)
    head_delta = cache.get("rig") in ("ual1", "ual2", "s100", "cmu")
    out_pelvis_rot = []; out_spine = []; out_head = []
    Opel_loc = []; Och_loc = []
    for k in range(M):
        Opw = frame_from(sub(L("hip_l", k), L("hip_r", k)), sub(L("spine_mid", k), L("pelvis", k)))
        shl = sub(L("sh_l", k), L("sh_r", k))
        Ocw = frame_from(shl, sub(L("neck", k), L("spine_mid", k)))
        hu = sub(L("head", k), L("neck", k))
        l_ = sub(shl, mul(norm(hu), dot(shl, norm(hu))))
        Ohw = frame_from(l_, hu)
        Op = mmul(RootT[k], Opw)
        Oc = mmul(RootT[k], Ocw)
        Oh = mmul(RootT[k], Ohw)
        Opel_loc.append(Op)
        out_pelvis_rot.append(get_euler(Op))
        sp = solve_composite(mmul(tr(Op), Oc), (0.28, 0.36, 0.36))
        out_spine.append(sp)
        C = I3
        for sc in (0.28, 0.36, 0.36): C = mmul(C, eul(mul(sp, sc)))
        Cw = mmul(Op, C)
        Och_loc.append(Cw)
        hd = solve_composite(mmul(tr(Cw), Oh), (0.4, 0.6))
        if head_delta:
            Rd = mmul(tr(Cw), mmul(RootT[k], orr["head"][k]))
            hd = (hd[0], get_euler(Rd)[1], hd[2])
        out_head.append(hd)

    # ---- limbs
    arm = {"l": [], "r": []}; forearm = {"l": [], "r": []}; hand = {"l": [], "r": []}
    leg = {"l": [], "r": []}; shin = {"l": [], "r": []}
    prevX = {}
    for sd in ("l", "r"):
        sg = 1.0 if sd == "l" else -1.0
        for k in range(M):
            Cw = Och_loc[k]; Op = Opel_loc[k]
            # arm
            sh = L("sh_" + sd, k); el = L("elb_" + sd, k); wr = L("wr_" + sd, k); ht = L("hand_tip_" + sd, k)
            u = norm(to_loc(sub(el, sh), k)); f = norm(to_loc(sub(wr, el), k)); hv = norm(to_loc(sub(ht, wr), k))
            cu = cross(u, f); ang = math.asin(min(1.0, length(cu))) if dot(u, f) > 0 else math.pi - math.asin(min(1.0, length(cu)))
            ref = prevX.get(("a", sd), mvec(Cw, (1, 0, 0)))
            ref = norm(sub(ref, mul(u, dot(ref, u))))
            if length(cu) > 1e-6:
                xp = mul(norm(cu), -1.0)
                w = smoothstep(math.radians(3), math.radians(14), ang)
                X = norm(add(mul(ref, 1 - w), mul(xp, w))) if w < 1 else xp
            else:
                X = ref
            if length(X) < 1e-6: X = ref
            prevX[("a", sd)] = X
            Y = mul(u, -1.0); X = norm(sub(X, mul(Y, dot(X, Y)))); Z = cross(X, Y)
            Rua = cols(X, Y, Z)
            rise = 0.0
            for _ in range(3):
                Rcl = eul((0, -sg * rise * 6.0, sg * rise * 24.0))
                uaL = get_euler(mmul(tr(mmul(Cw, Rcl)), Rua))
                rise = max(0.0, min(1.0, (-uaL[0] - 70.0) / 110.0))
            theta = -ang * R2D
            arm[sd].append(uaL); forearm[sd].append((max(-175.0, theta), 0.0, 0.0))
            Rla = mmul(Rua, eul((theta, 0, 0)))
            v = mvec(tr(Rla), hv)
            hx = math.atan2(-v[2], -v[1]) * R2D; hz = math.asin(max(-1.0, min(1.0, v[0]))) * R2D
            hand[sd].append((max(-80.0, min(80.0, hx)), 0.0, max(-45.0, min(45.0, hz))))
            # leg
            hp = L("hip_" + sd, k); kn = L("knee_" + sd, k); an = L("ankle_" + sd, k)
            u = norm(to_loc(sub(kn, hp), k)); f = norm(to_loc(sub(an, kn), k))
            cu = cross(u, f); ang = math.asin(min(1.0, length(cu))) if dot(u, f) > 0 else math.pi - math.asin(min(1.0, length(cu)))
            ref = prevX.get(("l", sd), mvec(Op, (1, 0, 0)))
            ref = norm(sub(ref, mul(u, dot(ref, u))))
            if length(cu) > 1e-6:
                xp = norm(cu)
                w = smoothstep(math.radians(3), math.radians(14), ang)
                X = norm(add(mul(ref, 1 - w), mul(xp, w))) if w < 1 else xp
            else:
                X = ref
            if length(X) < 1e-6: X = ref
            prevX[("l", sd)] = X
            Y = mul(u, -1.0); X = norm(sub(X, mul(Y, dot(X, Y)))); Z = cross(X, Y)
            # swing-twist: the hip keeps a plausible twist (+-50 deg), the rest of the knee-plane twist goes into the knee's y
            up_ = mvec(tr(Op), u); xp_ = mvec(tr(Op), X)
            Q = shortest_arc((0.0, -1.0, 0.0), up_)
            xv = mvec(tr(Q), xp_)
            tau0 = math.atan2(-xv[2], xv[0])
            lim = math.radians(50.0)
            tau = max(-lim, min(lim, tau0))
            ulL = get_euler(mmul(Q, rm.ry(tau)))
            dl = ((tau0 - tau + math.pi) % (2 * math.pi) - math.pi) * smoothstep(math.radians(2), math.radians(15), ang)
            leg[sd].append(ulL); shin[sd].append((ang * R2D, max(-90.0, min(90.0, dl * R2D)), 0.0))

    # ---- pelvis offset and foot targets (root space, metres)
    pelvis = []
    for k in range(M):
        pl = to_loc_pt(P[k], k)
        pelvis.append((s * pl[0], s * (P[k][2] - g0) - PELVIS_H, s * pl[2]))
    foot = {"l": [], "r": []}; frot = {"l": [], "r": []}; sole = {"l": [], "r": []}
    fyaw_world = {"l": [], "r": []}
    d_rest = {sd: foot_dir_rest(sd) for sd in ("l", "r")}
    def pitch_yaw(dv):
        h = math.hypot(dv[0], dv[2])
        return math.atan2(dv[1], h), math.atan2(dv[0], dv[2])   # root coords: x left, z forward
    # rest pitch/yaw in a heading-aligned frame
    la0 = (-math.sin(psi_rest), math.cos(psi_rest), 0.0); fw0 = (math.cos(psi_rest), math.sin(psi_rest), 0.0)
    Mr0 = tr(cols(la0, (0, 0, 1), fw0))
    rest_py = {sd: pitch_yaw(mvec(Mr0, d_rest[sd])) for sd in ("l", "r")}
    for sd in ("l", "r"):
        sg = 1.0 if sd == "l" else -1.0
        for k in range(M):
            an = L("ankle_" + sd, k); to = L("toe_" + sd, k)
            loc = to_loc_pt(an, k)
            sh_ = an[2] - g0 - a_src[sd]
            sole[sd].append(sh_ * s)
            foot[sd].append([s * loc[0], ANKLE + s * sh_, s * loc[2]])
            dv = to_loc(sub(to, an), k)
            p, y = pitch_yaw(dv)
            frot[sd].append([-(p - rest_py[sd][0]) * R2D, (y - rest_py[sd][1]) * R2D, 0.0])

    rx_src, ry_src = list(rx), list(ry)
    # ---- in-place sources (game-ready exports without root motion): give the root the speed of the stance feet
    inplace_v = 0.0
    disp_src = math.hypot(px[n if loop else M - 1] - px[0], py[n if loop else M - 1] - py[0]) * s if M > 2 else 0.0
    if spec.get("travel_from_feet", loop and root_mode == "uniform") and disp_src < 0.05 * max(1.0, (M - 1) * dt):
        sp_list = []
        for k in range(1, M):
            for sd in ("l", "r"):
                other = "r" if sd == "l" else "l"
                if sole[sd][k] < 0.08 and sole[sd][k] <= sole[other][k] + 0.002 and sole[sd][k - 1] < 0.10:
                    sp_list.append(-(foot[sd][k][2] - foot[sd][k - 1][2]) / dt)
        if len(sp_list) > 3:
            sp_list.sort()
            inplace_v = max(0.0, sp_list[len(sp_list) // 2])
        if spec.get("speed_mps") is not None: inplace_v = float(spec["speed_mps"])
        if inplace_v > 0.05:
            for k in range(M):
                left, fwd = axes(k)
                d = inplace_v / s * (k * dt)
                rx[k] += fwd[0] * d; ry[k] += fwd[1] * d
    # ---- contacts and plant fix
    plant = spec.get("plant", True)
    contact = {"l": [0] * M, "r": [0] * M}
    for sd in ("l", "r"):
        wpos = []
        for k in range(M):
            left, fwd = axes(k)
            wx = rx[k] + left[0] * foot[sd][k][0] / s + fwd[0] * foot[sd][k][2] / s
            wy = ry[k] + left[1] * foot[sd][k][0] / s + fwd[1] * foot[sd][k][2] / s
            wpos.append((wx * s, wy * s))
        raw = [0] * M
        for k in range(M):
            k0, k1 = max(0, k - 1), min(M - 1, k + 1)
            vel = math.hypot(wpos[k1][0] - wpos[k0][0], wpos[k1][1] - wpos[k0][1]) / max(1e-6, (k1 - k0) * dt)
            hh = sole[sd][k]
            tg = to_loc_pt(L("toe_" + sd, k), k)
            hh = min(hh, (L("toe_" + sd, k)[2] - g0 - t_src[sd]) * s)
            raw[k] = 1 if (hh < float(spec.get("contact_h", 0.045)) and vel < float(spec.get("contact_v", 0.55))) else 0
        # remove short blips
        c = raw[:]
        k = 0
        while k < M:
            if c[k] == 0:
                j = k
                while j < M and c[j] == 0: j += 1
                if j - k <= 2 and k > 0 and j < M:
                    for q in range(k, j): c[q] = 1
                k = j
            else: k += 1
        k = 0
        while k < M:
            if c[k] == 1:
                j = k
                while j < M and c[j] == 1: j += 1
                if j - k < 4:
                    for q in range(k, j): c[q] = 0
                k = j
            else: k += 1
        contact[sd] = c
        if not plant: continue
        # segments
        k = 0
        while k < M:
            if c[k] == 1:
                j = k
                while j < M and c[j] == 1: j += 1
                seg = list(range(k, j))
                xs = sorted(wpos[q][0] for q in seg); ys = sorted(wpos[q][1] for q in seg)
                fx, fy = xs[len(xs) // 2], ys[len(ys) // 2]
                zs = sorted(frot[sd][q][1] for q in seg)
                fyaw = zs[len(zs) // 2]
                for q in seg:
                    ds = (q - k) + 1 if k > 0 else 99          # no ramp at the clip start / end: nothing to unplant to
                    de = (j - 1 - q) + 1 if j < M else 99
                    w = min(1.0, min(ds, de) / 3.0)
                    w = w * w * (3 - 2 * w)
                    cx = wpos[q][0] * (1 - w) + fx * w; cy = wpos[q][1] * (1 - w) + fy * w
                    left, fwd = axes(q)
                    dx, dy = cx / s - rx[q], cy / s - ry[q]
                    foot[sd][q][0] = s * (dx * left[0] + dy * left[1])
                    foot[sd][q][2] = s * (dx * fwd[0] + dy * fwd[1])
                    foot[sd][q][1] = ANKLE * w + foot[sd][q][1] * (1 - w)
                    frot[sd][q][1] = frot[sd][q][1] * (1 - w) + fyaw * w
                    frot[sd][q][0] = frot[sd][q][0] * (1 - w)  # flat foot while planted
                k = j
            else: k += 1

    # ---- keep planted legs reachable (lower the pelvis a little, never lift it)
    for k in range(M):
        worst = 0.0
        Op = Opel_loc[k]
        for sd in ("l", "r"):
            if not contact[sd][k]: continue
            sg = 1.0 if sd == "l" else -1.0
            hip = add(add((0.0, PELVIS_H, 0.0), pelvis[k]), mvec(Op, OUR.offs[OUR.id["ul_" + sd]]))
            d = sub(tuple(foot[sd][k]), hip)
            over = length(d) - LEG_REACH
            if over > 0: worst = max(worst, over * length(d) / max(0.15, abs(d[1])))
        if worst > 0:
            pelvis[k] = (pelvis[k][0], pelvis[k][1] - min(worst, 0.08), pelvis[k][2])

    # ---- clamp the foot targets to what the legs can reach (the Rig would clamp them anyway, but then planted feet drift)
    for k in range(M):
        Op = Opel_loc[k]
        for sd in ("l", "r"):
            hip = add(add((0.0, PELVIS_H, 0.0), pelvis[k]), mvec(Op, OUR.offs[OUR.id["ul_" + sd]]))
            d = sub(tuple(foot[sd][k]), hip)
            dl = length(d)
            if dl > LEG_REACH * 0.995:
                nd = add(hip, mul(d, LEG_REACH * 0.995 / dl))
                foot[sd][k] = [nd[0], nd[1], nd[2]]
    # ---- loop closure (spread the end-start difference over the cycle) and drop the closure sample
    chans = {"pelvis_rot": out_pelvis_rot, "spine": out_spine, "head": out_head, "pelvis": pelvis}
    for sd in ("l", "r"):
        chans["ua_" + sd] = arm[sd]; chans["la_" + sd] = forearm[sd]; chans["hand_" + sd] = hand[sd]
        chans["ul_" + sd] = leg[sd]; chans["ll_" + sd] = shin[sd]
        chans["foot_" + sd] = foot[sd]; chans["foot_rot_" + sd] = frot[sd]
    N = n if loop else M
    if loop:
        for name, arr in chans.items():
            e = [arr[n][i] - arr[0][i] for i in range(3)]
            # wrap angles of angular channels
            if name not in ("pelvis",) and not name.startswith("foot_") or name.startswith("foot_rot"):
                e = [((x + 180.0) % 360.0) - 180.0 for x in e]
            for k in range(n):
                f = k / n
                arr[k] = [arr[k][i] - e[i] * f for i in range(3)]
    # make angles continuous (unwrap per joint) so interpolation never takes the long way
    ang_names = [k for k in chans if k not in ("pelvis",) and not k.startswith("foot_") or k.startswith("foot_rot")]
    for name in ang_names:
        arr = chans[name]
        for i in range(3):
            for k in range(1, N):
                d = arr[k][i] - arr[k - 1][i]
                arr[k] = list(arr[k]); arr[k - 1] = list(arr[k - 1])
                arr[k][i] -= 360.0 * round(d / 360.0)
    # ---- travel (root path in the start-heading frame) and yaw
    travel = []; yaw = []
    l0, f0_ = axes(0)
    for k in range(N):
        dx, dy = rx[k] - rx[0], ry[k] - ry[0]
        travel.append((s * (dx * l0[0] + dy * l0[1]), s * (dx * f0_[0] + dy * f0_[1])))
        yaw.append((psi_out[k] - psi_out[0]) * R2D)
    out = {
        "n": N, "fps": FPS, "loop": loop, "dur": N / FPS if loop else (N - 1) / FPS,
        "j": {}, "pelvis": [list(x) for x in pelvis[:N]],
        "travel": [list(x) for x in travel], "yaw": yaw,
        "contact_l": contact["l"][:N], "contact_r": contact["r"][:N],
    }
    for name in ("pelvis_rot", "spine", "head", "ua_l", "la_l", "hand_l", "ua_r", "la_r", "hand_r", "ul_l", "ll_l", "ul_r", "ll_r"):
        out["j"][name] = [list(x) for x in chans[name][:N]]
    for sd in ("l", "r"):
        out["foot_" + sd] = [list(x) for x in chans["foot_" + sd][:N]]
        out["foot_rot_" + sd] = [list(x) for x in chans["foot_rot_" + sd][:N]]
    if spec.get("_debug"):
        dbg = {}
        for name in ("pelvis", "spine_top", "neck", "head", "sh_l", "elb_l", "wr_l", "hand_tip_l", "sh_r", "elb_r", "wr_r", "hand_tip_r",
                     "hip_l", "knee_l", "ankle_l", "toe_l", "hip_r", "knee_r", "ankle_r", "toe_r"):
            if name not in lm: continue
            arr = []
            for k in range(N):
                p_ = lm[name][k]
                a = mvec(RootT[k], (p_[0] - rx_src[k], p_[1] - ry_src[k], p_[2]))
                arr.append((s * a[0], s * (p_[2] - g0), s * a[2]))
            dbg[name] = arr
        dbg["head_top"] = [tuple(dbg["head"][k][i] + (dbg["head"][k][i] - dbg["neck"][k][i]) * 1.2 for i in range(3)) for k in range(N)]
        out["_dbg"] = dbg
    # stats
    if inplace_v > 0.05:
        mps = inplace_v
    elif loop:
        mps = math.hypot(px[n] - px[0], py[n] - py[0]) * s / (n / FPS)
    else:
        mps = math.hypot(rx[N - 1] - rx[0], ry[N - 1] - ry[0]) * s / max(1e-6, out["dur"])
    out["meta"] = {"scale": round(s, 4), "speed_factor": round(eff_speed, 3), "root_mps": round(mps, 3),
                   "src_fps": round(fps_src, 3), "src_frames": [f_first, f_last], "root_mode": root_mode}
    return mirror(out) if spec.get("mirror") else out

def mirror(c):
    """Left/right mirror of a finished clip."""
    def m3(v): return [v[0], -v[1], -v[2]]
    out = dict(c)
    j = {}
    for name, arr in c["j"].items():
        if name.endswith("_l"): tgt = name[:-2] + "_r"
        elif name.endswith("_r"): tgt = name[:-2] + "_l"
        else: tgt = name
        j[tgt] = [m3(v) for v in arr]
    out["j"] = j
    out["pelvis"] = [[-v[0], v[1], v[2]] for v in c["pelvis"]]
    for key in ("foot", ):
        out["foot_l"] = [[-v[0], v[1], v[2]] for v in c["foot_r"]]
        out["foot_r"] = [[-v[0], v[1], v[2]] for v in c["foot_l"]]
        out["foot_rot_l"] = [m3(v) for v in c["foot_rot_r"]]
        out["foot_rot_r"] = [m3(v) for v in c["foot_rot_l"]]
    out["contact_l"], out["contact_r"] = c["contact_r"], c["contact_l"]
    out["travel"] = [[-v[0], v[1]] for v in c["travel"]]
    out["yaw"] = [-v for v in c["yaw"]]
    return out
