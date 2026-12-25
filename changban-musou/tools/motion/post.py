"""Post-processing of retargeted clips (pure python): hold, reaction direction, polearm grips, peak times."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import rigmath as rm
from rigmath import add, sub, mul, dot, cross, norm, length, mmul, mvec, tr, eul, get_euler, cols, I3, D2R, R2D

JOINT_KEYS = ["pelvis_rot", "spine", "head", "ua_l", "la_l", "hand_l", "ua_r", "la_r", "hand_r", "ul_l", "ll_l", "ul_r", "ll_r"]

def _unwrap_all(c):
    names = list(c["j"].keys()) + ["foot_rot_l", "foot_rot_r"]
    for nm in names:
        arr = c["j"][nm] if nm in c["j"] else c[nm]
        for i in range(3):
            for k in range(1, len(arr)):
                d = arr[k][i] - arr[k - 1][i]
                arr[k][i] -= 360.0 * round(d / 360.0)

def hold(c, start_s=0.0, end_s=0.0):
    """Freeze the first / last pose for some seconds (loop = false afterwards)."""
    a = int(round(start_s * c["fps"])); b = int(round(end_s * c["fps"]))
    if a <= 0 and b <= 0: return c
    def pad(arr, last_travel=False):
        return [list(arr[0]) for _ in range(a)] + [list(x) for x in arr] + [list(arr[-1]) for _ in range(b)]
    for k in list(c["j"].keys()): c["j"][k] = pad(c["j"][k])
    for k in ("pelvis", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r", "travel"): c[k] = pad(c[k])
    c["yaw"] = [c["yaw"][0]] * a + c["yaw"] + [c["yaw"][-1]] * b
    for k in ("contact_l", "contact_r"): c[k] = [c[k][0]] * a + c[k] + [c[k][-1]] * b
    c["n"] += a + b; c["loop"] = False; c["dur"] = (c["n"] - 1) / c["fps"]
    return c

def react_dir(c, alpha_deg):
    """Turn the direction of a reaction (lean, recoil, stagger) by alpha degrees about the vertical axis
    while the body keeps facing forward. 0 = as captured. Positive turns the recoil toward the body's left."""
    a = alpha_deg * D2R
    # The conjugation below is exact only while the pelvis stands upright: for falls it twists the limbs. Refuse those clips.
    tilt = max(abs(v[0]) for v in c["j"]["pelvis_rot"]) + max(abs(v[0]) for v in c["j"]["spine"]) * 0.0
    pel_y = min(v[1] for v in c["pelvis"])
    if tilt > 70.0 or pel_y < -0.45:
        raise ValueError("react_dir is for upright reactions; this clip lies or falls (pelvis_rot x %.0f, pelvis y %.2f). Use mirror or another source." % (tilt, pel_y))
    Rv = rm.ry(a); RvT = tr(Rv)
    for nm in ("pelvis_rot", "spine", "head", "ua_l", "ua_r", "ul_l", "ul_r", "hand_l", "hand_r"):
        c["j"][nm] = [list(get_euler(mmul(mmul(Rv, eul(v)), RvT))) for v in c["j"][nm]]
    def rot_dev(arr, y_keep=True):
        p0 = arr[0]; out = []
        for v in arr:
            dx, dz = v[0] - p0[0], v[2] - p0[2]
            out.append([p0[0] + dx * math.cos(a) + dz * math.sin(a), v[1], p0[2] - dx * math.sin(a) + dz * math.cos(a)])
        return out
    # rotation about +Y by angle a maps +Z toward +X: (x,z) -> (x cos + z sin, -x sin + z cos)
    c["pelvis"] = rot_dev(c["pelvis"]); c["foot_l"] = rot_dev(c["foot_l"]); c["foot_r"] = rot_dev(c["foot_r"])
    c["travel"] = [[v[0] * math.cos(a) + v[1] * math.sin(a), -v[0] * math.sin(a) + v[1] * math.cos(a)] for v in c["travel"]]
    _unwrap_all(c)
    return c

def fk_positions(c, names):
    out = {n: [] for n in names}
    for k in range(c["n"]):
        r = rm.rig(); r.solve(rm.pose_at(c, k))
        for n in names: out[n].append(r.pos(n))
    return out

def polearm(c, rear="r", pitch=4.0, reach_min=0.38, reach_max=0.72, shaft="hands"):
    """Two-handed polearm grips from the arm capture: rear hand = `rear`; the other hand slides on the shaft.
    Adds c["ik"] = {grip_r, grip_l, aim, reach} (root space, same keys as the Rig / move data)."""
    r = rm.rig()
    P = fk_positions(c, ["hand_l", "hand_r", "chest"])
    lead = "l" if rear == "r" else "r"
    grips = {"l": [], "r": []}; aims = []; reaches = []
    for k in range(c["n"]):
        w = {s: P["hand_" + s][k] for s in ("l", "r")}
        d = sub(w[lead], w[rear])
        dist = length(d)
        if shaft == "forward" or dist < 0.12:
            aim = norm((0.0, math.sin(pitch * D2R), math.cos(pitch * D2R)))
            if shaft != "forward": aim = norm((d[0] * 0.3, math.sin(pitch * D2R), 1.0))
        else:
            aim = norm(d)
        aims.append(aim)
        reaches.append(max(reach_min, min(reach_max, dist)))
        for s in ("l", "r"):
            sg = 1.0 if s == "l" else -1.0
            fwd = (0.0, -0.6, 0.6)
            yy = mul(norm(sub(fwd, mul(aim, dot(fwd, aim)))), -1.0)
            hb = cols(cross(yy, aim), yy, aim)
            palm = add(w[s], mvec(hb, (-sg * 0.022, -0.088, 0.0)))
            grips[s].append(palm)
    # the shaft is held in the rear hand; the front hand is placed by reach along the aim
    gr = grips[rear]
    c["ik"] = {"rear": rear, "grip_r": [list(g) for g in grips["r"]], "grip_l": [list(g) for g in grips["l"]],
               "aim": [list(a) for a in aims], "reach": reaches}
    if rear == "r":
        c["ik"]["grip_l"] = [list(add(grips["r"][k], mul(aims[k], reaches[k]))) for k in range(c["n"])]
    else:
        c["ik"]["grip_r"] = [list(add(grips["l"][k], mul(aims[k], reaches[k]))) for k in range(c["n"])]
    return c


# ------------------------------------------------------------------------------------------------ reaction strength

def _ref_line(arr, n):
    a0, a1 = arr[0], arr[-1]
    return [[a0[i] + (a1[i] - a0[i]) * k / max(1, n - 1) for i in range(len(a0))] for k in range(n)]

def react_gain(c, gain):
    """Scale the deviation of a reaction from its start-to-end pose: spine, head, pelvis_rot, pelvis dip by `gain`, arms by
    1 + 0.7 (gain - 1). Legs and feet stay (the feet are planted). Use it for light hits that do not read from the game camera."""
    if isinstance(gain, (int, float)): gain = {"spine": gain, "head": gain, "pelvis_rot": gain, "dip": gain, "arms": 1.0 + 0.7 * (gain - 1.0)}
    # a dict gives per-group gains; each value is a number or [gx, gy, gz]; groups: spine head pelvis_rot arms dip
    n = c["n"]
    for nm, key in (("spine", "spine"), ("head", "head"), ("pelvis_rot", "pelvis_rot"), ("ua_l", "arms"), ("ua_r", "arms"),
                    ("la_l", "arms"), ("la_r", "arms"), ("hand_l", "arms"), ("hand_r", "arms")):
        g = gain.get(key, 1.0)
        g = [float(g)] * 3 if isinstance(g, (int, float)) else [float(x) for x in g]
        if g == [1.0, 1.0, 1.0]: continue
        ref = _ref_line(c["j"][nm], n)
        c["j"][nm] = [[ref[k][i] + (c["j"][nm][k][i] - ref[k][i]) * g[i] for i in range(3)] for k in range(n)]
    gd = float(gain.get("dip", 1.0))
    if gd != 1.0:
        ref = _ref_line(c["pelvis"], n)
        c["pelvis"] = [[c["pelvis"][k][0], ref[k][1] + (c["pelvis"][k][1] - ref[k][1]) * gd, c["pelvis"][k][2]] for k in range(n)]
    return c

def _env(u, peak):
    """0 -> 1 at u = peak (fast, ease-out), then back to 0 at u = 1 (slow ease)."""
    if u <= peak:
        x = u / max(peak, 1e-6)
        return 1.0 - (1.0 - x) ** 2
    x = (u - peak) / max(1.0 - peak, 1e-6)
    return (1.0 - x) ** 1.6

def react_add(c, add_spec):
    """Add a recoil to a clip: joint offsets (degrees) that rise fast to their peak at `peak` (0..1 of the clip) and fall off slowly.
    {"peak": 0.2, "spine": [-25,0,0], "head": [-18,0,0], "ua_l": [-30,0,40], "la_l": [-20,0,0], "dip": 0.05}. Offsets are in
    the clip's own joint axes (arm x negative = forward/up, spine x positive = bend forward). `dip` lowers the pelvis (metres)."""
    n = c["n"]; pk = float(add_spec.get("peak", 0.25))
    for nm, off in add_spec.items():
        if nm in ("peak", "dip"): continue
        c["j"][nm] = [[c["j"][nm][k][i] + off[i] * _env(k / max(1, n - 1), pk) for i in range(3)] for k in range(n)]
    if add_spec.get("dip"):
        c["pelvis"] = [[p[0], p[1] - float(add_spec["dip"]) * _env(k / max(1, n - 1), pk), p[2]] for k, p in enumerate(c["pelvis"])]
    return c

def settle(c, hold_s=0.08, back_s=0.35):
    """Hold the last pose, then ease every joint, the pelvis and the feet back to the first pose (a hit that returns to guard).
    Contacts are off while the pose returns."""
    h = int(round(hold_s * c["fps"])); b = int(round(back_s * c["fps"]))
    n0 = c["n"]
    def seq(arr):
        last = arr[-1]; first = arr[0]
        out = [list(x) for x in arr] + [list(last) for _ in range(h)]
        for i in range(1, b + 1):
            u = i / b; w = u * u * (3 - 2 * u)
            out.append([last[q] + (first[q] - last[q]) * w for q in range(len(last))])
        return out
    for k in list(c["j"].keys()): c["j"][k] = seq(c["j"][k])
    for k in ("pelvis", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r"): c[k] = seq(c[k])
    c["travel"] = [list(x) for x in c["travel"]] + [list(c["travel"][-1]) for _ in range(h + b)]
    c["yaw"] = list(c["yaw"]) + [c["yaw"][-1]] * (h + b)
    for k in ("contact_l", "contact_r"): c[k] = list(c[k]) + [c[k][-1]] * h + [0] * b
    c["n"] = n0 + h + b; c["loop"] = False; c["dur"] = (c["n"] - 1) / c["fps"]
    return c

# ------------------------------------------------------------------------------------------------ ground and floor

AIR_TAGS = ("air", "jump", "fall", "launch", "roll", "dodge", "leap")

def auto_ground(c, tags):
    """A clip without any planted foot (ACCAD Female1, hand-keyed UAL idles) can float: lower the pelvis and the foot targets so the
    lowest ankle of the clip is at ankle height. Not for clips tagged air/jump/fall/roll/dodge."""
    if any(t in AIR_TAGS for t in tags): return c
    if sum(c["contact_l"]) + sum(c["contact_r"]) > 0: return c
    low = min(min(f[1] for f in c["foot_l"]), min(f[1] for f in c["foot_r"]))
    over = low - rm.ANKLE
    if over < 0.02: return c
    for p in c["pelvis"]: p[1] -= over
    for s in ("foot_l", "foot_r"):
        for f in c[s]: f[1] -= over
    c["meta"]["auto_ground_cm"] = round(over * 100, 1)
    return c

TRUNK = ("pelvis", "spine1", "spine2", "chest", "neck", "head")
FLOOR = {"pelvis": 0.10, "spine1": 0.11, "spine2": 0.12, "chest": 0.12, "neck": 0.08, "head": 0.09, "ua_l": 0.06, "ua_r": 0.06,
         "la_l": 0.05, "la_r": 0.05, "hand_l": 0.04, "hand_r": 0.04, "ul_l": 0.08, "ul_r": 0.08, "ll_l": 0.07, "ll_r": 0.07,
         "foot_l": 0.05, "foot_r": 0.05, "toe_l": 0.02, "toe_r": 0.02}

def floor_clamp(c):
    """Frames with a horizontal torso (lying, getting up): lift the whole body so that no joint sinks into the floor
    (UAL lying poses put the pelvis 1 cm above the ground). The lift is smoothed over 5 frames and fades in with the tilt."""
    n = c["n"]; r = rm.rig(); lift = [0.0] * n
    tmp = dict(c); tmp["feet_ik"] = False
    for k in range(n):
        r.solve(rm.pose_at(tmp, k, grips=False))
        pel = r.pos("pelvis"); ch = r.pos("neck")
        v = ch[1] - pel[1]; l = length(sub(ch, pel))
        up = v / max(l, 1e-6)                    # 1 = upright, 0 = horizontal
        w = max(0.0, min(1.0, (0.70 - up) / 0.35))
        if w <= 0: continue
        need = max(FLOOR[nm] - r.pos(nm)[1] for nm in TRUNK)
        lift[k] = max(0.0, need) * w
    sm = [sum(lift[max(0, k - 2):k + 3]) / len(lift[max(0, k - 2):k + 3]) for k in range(n)]
    sm = [max(a, b * 0.9) for a, b in zip(sm, lift)]
    if max(sm) < 0.004: return c
    for k in range(n):
        c["pelvis"][k][1] += sm[k]
        for s in ("foot_l", "foot_r"): c[s][k][1] += sm[k]
    c["meta"]["floor_lift_cm"] = round(max(sm) * 100, 1)
    return c

# ------------------------------------------------------------------------------------------------ polearm: limits, synthetic thrust, baked arms

def aim_limit(c, lat_deg=20.0):
    """Keep the shaft within `lat_deg` of the body's forward direction (yaw about the vertical axis). A spear thrust points forward:
    boxing hand lines point across the body (40-55 degrees). The lead grip moves along the new aim."""
    ik = c["ik"]; n = c["n"]; rear = ik["rear"]; lim = lat_deg * D2R
    for k in range(n):
        a = ik["aim"][k]
        yaw = math.atan2(a[0], a[2]) if (a[0] or a[2]) else 0.0
        hor = math.hypot(a[0], a[2])
        if abs(yaw) > lim or a[2] < 0:
            yaw = max(-lim, min(lim, yaw if a[2] >= 0 else (lim if yaw > 0 else -lim)))
            hor = max(hor, 0.35)
            a = [hor * math.sin(yaw), a[1], hor * math.cos(yaw)]
            na = norm(a); ik["aim"][k] = [na[0], na[1], na[2]]
            r0 = ik["grip_" + rear][k]; lead = "l" if rear == "r" else "r"
            ik["grip_" + lead][k] = [r0[i] + na[i] * ik["reach"][k] for i in range(3)]
    return c

def bake_arms(c):
    """Write the arm joints (ua, la, hand) that reproduce the grip-IK wrists with plain FK, so that consumers without grip IK (crowd
    baking, previews with grips=False) show the same arms. The IK arm uses a different clavicle rule than FK, so the arm is
    re-solved against the FK clavicle (3 passes). Worst wrist error in cm: c["meta"]["bake_err_cm"]."""
    n = c["n"]; r = rm.rig(); worst = 0.0
    tmp = dict(c); tmp["feet_ik"] = False
    for k in range(n):
        r.solve(rm.pose_at(tmp, k, grips=True))
        tgt = {s: (r.pos("hand_" + s), r.basis("hand_" + s), r.pos("la_" + s)) for s in ("l", "r")}
        guess = {}
        for s in ("l", "r"):
            pr = r.basis("clav_" + s); ru = r.basis("ua_" + s); rl = r.basis("la_" + s); rh = r.basis("hand_" + s)
            guess[s] = [get_euler(mmul(tr(pr), ru)), get_euler(mmul(tr(ru), rl)), get_euler(mmul(tr(rl), rh))]
        for _ in range(3):
            p = rm.pose_at(tmp, k, grips=False)
            for s in ("l", "r"):
                p["ua_" + s], p["la_" + s], p["hand_" + s] = guess[s]
            r.solve(p)
            for s in ("l", "r"):
                wrist, hb, elbow = tgt[s]
                a = r.pos("ua_" + s); d = norm(sub(wrist, a)); e = sub(elbow, a)
                pole = sub(e, mul(d, dot(e, d)))
                r._two_bone("ua_" + s, "la_" + s, "hand_" + s, wrist, pole, -1.0)
                pc = r.basis("clav_" + s); ru = r.basis("ua_" + s); rl = r.basis("la_" + s)
                guess[s] = [get_euler(mmul(tr(pc), ru)), get_euler(mmul(tr(ru), rl)), get_euler(mmul(tr(rl), hb))]
        for s in ("l", "r"):
            c["j"]["ua_" + s][k], c["j"]["la_" + s][k], c["j"]["hand_" + s][k] = [list(g) for g in guess[s]]
        p = rm.pose_at(tmp, k, grips=False); r.solve(p)
        for s in ("l", "r"): worst = max(worst, length(sub(r.pos("hand_" + s), tgt[s][0])))
    _unwrap_all(c)
    c["meta"]["bake_err_cm"] = round(worst * 100, 1)
    return c

def _sstep(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def spear(c, t_hit, rear="r", t_in=0.30, t_hold=0.10, t_out=0.35, lat=14.0, pitch_guard=14.0, pitch_hit=-2.0,
          reach_guard=0.60, reach_hit=0.74, guard_rear=(0.02, -0.42, 0.12), hit_rear=(0.10, -0.22, 0.46)):
    """Synthetic spear thrust: the body (legs, pelvis, torso) is the captured footwork, the hands are placed by IK on the shaft.
    Phase p: 0 guard (rear hand at the hip, tip up a little), rises to 1 over `t_in` seconds ending at `t_hit` (rear hand drives
    forward, front hand slides to the reach), stays `t_hold`, returns over `t_out`. Offsets are in the chest frame (x left, y up,
    z forward) from the rear shoulder; x is positive toward the body centre for either rear hand. The shaft points where the chest faces, at most `lat` degrees off the root's forward."""
    n = c["n"]; fps = c["fps"]; r = rm.rig(); lead = "l" if rear == "r" else "r"
    tmp = dict(c); tmp["feet_ik"] = True
    ik = {"rear": rear, "grip_r": [], "grip_l": [], "aim": [], "reach": []}
    lim = lat * D2R
    for k in range(n):
        t = k / fps
        p = _sstep((t - (t_hit - t_in)) / t_in)
        if t > t_hit + t_hold: p = 1.0 - _sstep((t - t_hit - t_hold) / t_out)
        r.solve(rm.pose_at(tmp, k, grips=False))
        cb = r.basis("chest"); cz = col_(cb, 2)
        cy = math.atan2(cz[0], cz[2])
        yaw = max(-lim, min(lim, cy))
        pit = (pitch_guard + (pitch_hit - pitch_guard) * p) * D2R
        aim = (math.cos(pit) * math.sin(yaw), math.sin(pit), math.cos(pit) * math.cos(yaw))
        shoulder = r.pos("ua_" + rear)
        off = tuple(guard_rear[i] + (hit_rear[i] - guard_rear[i]) * p for i in range(3))
        if rear == "l": off = (-off[0], off[1], off[2])
        g_rear = add(shoulder, mvec(cb, off))
        reach = reach_guard + (reach_hit - reach_guard) * p
        g_lead = add(g_rear, mul(aim, reach))
        ik["grip_" + rear].append([round(x, 4) for x in g_rear]); ik["grip_" + lead].append([round(x, 4) for x in g_lead])
        ik["aim"].append([round(x, 4) for x in aim]); ik["reach"].append(round(reach, 4))
    c["ik"] = ik
    return c

def col_(m, i): return (m[0][i], m[1][i], m[2][i])

def peaks(c):
    """Peak speeds (m/s, world) of hands and feet and their times; helps authors time the hit."""
    names = ["hand_l", "hand_r", "foot_l", "foot_r", "head"]
    P = fk_positions(c, names)
    out = {}
    for nm in names:
        best = (0.0, 0)
        for k in range(1, c["n"]):
            a = P[nm][k]; b = P[nm][k - 1]
            ya = c["yaw"][k] * D2R; yb = c["yaw"][k - 1] * D2R
            def world(p, y, t):
                return (t[0] + p[0] * math.cos(y) + p[2] * math.sin(y), p[1], t[1] - p[0] * math.sin(y) + p[2] * math.cos(y))
            wa = world(a, ya, c["travel"][k]); wb = world(b, yb, c["travel"][k - 1])
            v = length(sub(wa, wb)) * c["fps"]
            if v > best[0]: best = (v, k)
        out[nm] = [round(best[1] / c["fps"], 3), round(best[0], 2)]
    return out

def _wrap(a): return ((a + 180.0) % 360.0) - 180.0
def _cdist(a, b):
    return sum(abs(_wrap(x - y)) for x, y in zip(a, b))

def normalize_eulers(c, names=("ua_l", "ua_r", "ul_l", "ul_r", "pelvis_rot", "spine", "head")):
    """Each rotation has two Euler triples in YXZ order; pick the branch with the smaller angles (and continuity, cyclic for
    loops), then unwrap and re-centre each component by whole turns."""
    loop = c.get("loop", False)
    for nm in names:
        seq = c["j"][nm]; n = len(seq)
        cand = []
        for v in seq:
            a = [_wrap(v[0]), _wrap(v[1]), _wrap(v[2])]
            b = [_wrap(-180.0 - v[0]), _wrap(v[1] + 180.0), _wrap(v[2] + 180.0)]
            cand.append((a, b))
        cost = [[0.15 * sum(abs(x) for x in cd) for cd in cc] for cc in cand]
        INF = 1e18
        def run(start):
            best = [[cost[0][0] if start == 0 else INF, cost[0][1] if start == 1 else INF]]; back = [[0, 0]]
            for k in range(1, n + (1 if loop else 0)):
                kk = k % n
                row = []; bk = []
                for jx in (0, 1):
                    if loop and k == n and jx != start: row.append(INF); bk.append(0); continue
                    opts = [best[k - 1][i] + _cdist(cand[(k - 1) % n][i], cand[kk][jx]) for i in (0, 1)]
                    i = 0 if opts[0] <= opts[1] else 1
                    row.append(opts[i] + (cost[kk][jx] if k < n else 0.0)); bk.append(i)
                best.append(row); back.append(bk)
            last = len(best) - 1
            jx = 0 if best[last][0] <= best[last][1] else 1
            total = best[last][jx]
            pick = [0] * (last + 1)
            for k in range(last, -1, -1):
                pick[k] = jx; jx = back[k][jx]
            return total, pick[:n]
        r0 = run(0); r1 = run(1)
        pick = (r0 if r0[0] <= r1[0] else r1)[1]
        out = [list(cand[k][pick[k]]) for k in range(n)]
        for k in range(1, n):
            for i in range(3):
                d = out[k][i] - out[k - 1][i]
                out[k][i] -= 360.0 * round(d / 360.0)
        for i in range(3):
            m = sum(v[i] for v in out) / n
            sh = 360.0 * round(m / 360.0)
            if sh:
                for v in out: v[i] -= sh
        c["j"][nm] = out
    return c

def clean_contacts(c, vmax=0.3):
    """Un-flag contact frames where the foot slides (falls, rolls): contact then means 'planted'."""
    n = c["n"]
    for s in ("l", "r"):
        f = c["foot_" + s]; ct = c["contact_" + s]; w = []
        for k in range(n):
            y = c["yaw"][k] * D2R; t = c["travel"][k]; q = f[k]
            w.append((t[0] + q[0] * math.cos(y) + q[2] * math.sin(y), t[1] - q[0] * math.sin(y) + q[2] * math.cos(y)))
        new = list(ct)
        for k in range(n):
            if not ct[k]: continue
            a, b = max(0, k - 1), min(n - 1, k + 1)
            v = math.hypot(w[b][0] - w[a][0], w[b][1] - w[a][1]) / max(1e-6, (b - a) / c["fps"])
            if v > vmax: new[k] = 0
        k = 0
        while k < n:
            if new[k]:
                j = k
                while j < n and new[j]: j += 1
                if j - k < 3:
                    for q in range(k, j): new[q] = 0
                k = j
            else: k += 1
        c["contact_" + s] = new
    return c

def ik_check(c):
    """Leg IK is only used when the Rig reaches the foot targets (lying and falling poses often do not). Sets c["feet_ik"]."""
    r = rm.rig(); worst = 0.0; bad = 0
    tmp = dict(c); tmp["feet_ik"] = True
    for k in range(c["n"]):
        r.solve(rm.pose_at(tmp, k))
        for s in ("l", "r"):
            m = length(sub(r.pos("foot_" + s), tuple(c["foot_" + s][k])))
            worst = max(worst, m)
            if m > 0.04: bad += 1
    c["feet_ik"] = not (worst > 0.08 or bad > 0.08 * c["n"] * 2)
    c["meta"]["ik_miss_cm"] = round(worst * 100, 1)
    return c

def in_place(c):
    """Remove root travel and heading change (a cheer that spins and walks away, used in place). Joint angles stay."""
    c["travel"] = [[0.0, 0.0] for _ in range(c["n"])]
    c["yaw"] = [0.0] * c["n"]
    c["meta"]["in_place"] = True
    return c

def apply(c, spec):
    tags = spec.get("tags", [])
    if spec.get("react_gain"): c = react_gain(c, spec["react_gain"])
    if spec.get("react_add"): c = react_add(c, spec["react_add"])
    if spec.get("react_dir"): c = react_dir(c, float(spec["react_dir"]))
    if spec.get("settle"): c = settle(c, **spec["settle"])
    if spec.get("hold_start") or spec.get("hold_end"): c = hold(c, float(spec.get("hold_start", 0)), float(spec.get("hold_end", 0)))
    if spec.get("polearm"):
        po = dict(spec["polearm"]); lat = po.pop("lateral", None)
        c = polearm(c, **po)
        if lat is not None: c = aim_limit(c, float(lat))
    if spec.get("spear"): c = spear(c, **spec["spear"])
    if c.get("ik") and spec.get("bake", True): c = bake_arms(c)
    if spec.get("in_place"): c = in_place(c)
    c["meta"]["peak"] = peaks(c)
    c = normalize_eulers(c)
    c = clean_contacts(c)
    if spec.get("ground", True) is not False: c = auto_ground(c, tags)
    if spec.get("floor", True) is not False: c = floor_clamp(c)
    c = ik_check(c)
    return c
