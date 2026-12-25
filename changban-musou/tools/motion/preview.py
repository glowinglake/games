#!/usr/bin/env python3
"""Stick-figure contact sheets of retargeted clips, using the port of rig.gd (same joint math as the game).

  python3 -I tools/motion/preview.py <out dir> <N frames> clip1.json [clip2.json ...]
  python3 -I tools/motion/preview.py --stack out.png a.png b.png ...    # stack finished sheets into one image

Polearm clips (key `ik`) are drawn with the arms solved from the grips and the shaft as a brown line. Row 1: side view (character faces right). Row 2: front view. Row 3: foot contacts (green = planted), pelvis height.
Gray lines = the source skeleton (scaled to our body) when the clip was solved with _debug.
Python needs Pillow (system python3 has it). No game code is started.
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rigmath as rm
from PIL import Image, ImageDraw, ImageFont

SEGS = [("pelvis", "spine1"), ("spine1", "spine2"), ("spine2", "chest"), ("chest", "neck"), ("neck", "head"),
        ("chest", "clav_l"), ("clav_l", "ua_l"), ("ua_l", "la_l"), ("la_l", "hand_l"),
        ("chest", "clav_r"), ("clav_r", "ua_r"), ("ua_r", "la_r"), ("la_r", "hand_r"),
        ("pelvis", "ul_l"), ("ul_l", "ll_l"), ("ll_l", "foot_l"), ("foot_l", "toe_l"),
        ("pelvis", "ul_r"), ("ul_r", "ll_r"), ("ll_r", "foot_r"), ("foot_r", "toe_r")]
DSEGS = [("pelvis", "spine_top"), ("spine_top", "neck"), ("neck", "head_top"),
         ("sh_l", "elb_l"), ("elb_l", "wr_l"), ("wr_l", "hand_tip_l"), ("sh_r", "elb_r"), ("elb_r", "wr_r"), ("wr_r", "hand_tip_r"),
         ("hip_l", "knee_l"), ("knee_l", "ankle_l"), ("ankle_l", "toe_l"), ("hip_r", "knee_r"), ("knee_r", "ankle_r"), ("ankle_r", "toe_r")]

def col_of(name):
    if name.endswith("_l") or name in ("clav_l",): return (30, 90, 220)
    if name.endswith("_r"): return (220, 50, 40)
    return (40, 40, 40)

def positions(clip, k):
    r = rm.Rig()
    r.solve(rm.pose_at(clip, k))
    return {n: r.pos(n) for n in r.names}

def render(clip, path, n=10, dbg=None, frames=None, cell=(150, 230)):
    N = clip["n"]
    lo, hi = frames if frames else (0, N - 1)
    picks = [round(lo + i * (hi - lo) / max(1, n - 1)) for i in range(n)] if n > 1 else [lo]
    cw, ch = cell
    W = cw * len(picks); H = ch * 2 + 110
    img = Image.new("RGB", (W, H), (250, 250, 248)); d = ImageDraw.Draw(img)
    try: font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 11)
    except Exception: font = ImageFont.load_default()
    sc = (ch - 36) / 2.0
    for ci, k in enumerate(picks):
        pos = positions(clip, k)
        for row in (0, 1):
            ox = ci * cw + cw / 2; base = ch * (row + 1) - 16
            d.line([(ci * cw + 3, base), (ci * cw + cw - 3, base)], fill=(205, 205, 205))
            def P(v):
                h = v[2] if row == 0 else -v[0]
                return (ox + h * sc, base - v[1] * sc)
            if dbg:
                for a, b in DSEGS:
                    if a in dbg and b in dbg:
                        d.line([P(dbg[a][k]), P(dbg[b][k])], fill=(170, 170, 170), width=2)
            for a, b in SEGS:
                d.line([P(pos[a]), P(pos[b])], fill=col_of(b), width=3)
            if clip.get("ik"):                      # polearm: the shaft through the rear grip, along the aim
                ik = clip["ik"]; g0 = ik["grip_" + ik["rear"]][k]; a = ik["aim"][k]
                d.line([P((g0[0] - a[0] * 0.4, g0[1] - a[1] * 0.4, g0[2] - a[2] * 0.4)), P((g0[0] + a[0] * 1.5, g0[1] + a[1] * 1.5, g0[2] + a[2] * 1.5))], fill=(140, 100, 40), width=2)
            hx, hy = P(pos["head"]); d.ellipse([hx - 7, hy - 16, hx + 7, hy - 2], outline=(40, 40, 40), width=2)
            for sd, c in (("l", clip["contact_l"][k]), ("r", clip["contact_r"][k])):
                fx, fy = P(pos["foot_" + sd])
                if c: d.ellipse([fx - 4, fy - 4, fx + 4, fy + 4], fill=(40, 180, 70))
        d.text((ci * cw + 3, 2), "f%d %.2fs" % (k, k / clip["fps"]), fill=(0, 0, 0), font=font)
    # bottom panel
    y0 = ch * 2 + 6; ph = 36
    x0 = 30; pw = W - 40
    for ri, sd in enumerate(("l", "r")):
        arr = clip["contact_" + sd]
        for k in range(N):
            if arr[k]:
                xa = x0 + k / max(1, N - 1) * pw; xb = x0 + (k + 1) / max(1, N - 1) * pw
                d.rectangle([xa, y0 + ri * 12, xb, y0 + ri * 12 + 10], fill=(40, 180, 70) if sd == "l" else (110, 200, 120))
    d.text((2, y0), "contact L", fill=(30, 90, 220), font=font); d.text((2, y0 + 12), "R", fill=(220, 50, 40), font=font)
    ys = [v[1] for v in clip["pelvis"]]; lo_y, hi_y = min(ys) - 0.02, max(ys) + 0.02
    py0 = y0 + 30
    d.rectangle([x0, py0, x0 + pw, py0 + ph + 14], outline=(180, 180, 180))
    pts = [(x0 + k / max(1, N - 1) * pw, py0 + ph + 14 - (ys[k] - lo_y) / (hi_y - lo_y) * (ph + 10) - 2) for k in range(N)]
    if len(pts) > 1: d.line(pts, fill=(60, 60, 60), width=1)
    d.text((2, py0), "pelvis y", fill=(0, 0, 0), font=font)
    tr = clip["travel"]; dist = math.hypot(tr[-1][0], tr[-1][1]) if N > 1 else 0
    info = "%s  n=%d %.2fs %s  travel %.2f m  yaw %.0f deg  %s" % (clip.get("name", "?"), N, clip["dur"], "loop" if clip.get("loop") else "once", dist, clip["yaw"][-1], clip.get("src", ""))
    d.text((8, H - 16), info, fill=(0, 0, 0), font=font)
    img.save(path)
    return path

def stack(out, paths):
    ims = [Image.open(p) for p in paths]
    W = max(i.width for i in ims); H = sum(i.height for i in ims)
    c = Image.new("RGB", (W, H), (255, 255, 255)); y = 0
    for i in ims: c.paste(i, (0, y)); y += i.height
    c.save(out); return out

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--stack":
        print(stack(a[1], a[2:]))
    else:
        out, n = a[0], int(a[1]); os.makedirs(out, exist_ok=True)
        for f in a[2:]:
            c = json.load(open(f))
            print(render(c, os.path.join(out, os.path.splitext(os.path.basename(f))[0] + ".png"), n))
