#!/usr/bin/env python3
"""Render the Hud with a mock battle, without the engine.

  python3 tools/ui/hud_preview.py tools/ui/scenarios/hud.json [--out /tmp/ui_preview/hud] [--only name] [--bg scene:day|scene:dusk|scene:night|#rrggbb]
                                  [--size 1280x720] [--scale 0.5] [--ss 2] [--dev-dir DIR] [-v]

The real hud.gd and its helpers run through gdlite (tools/ui/README.md). The mock battle is tools/ui/tests/support/hud_mock.gd (a Battle stand-in
with real Fighter objects). The camera is a Python stand-in with a real perspective projection (the `Camera3D.test_set_projection` test API of the
tool is a flat projection, good for tests but not for officer bars at different depths). A painted game scene (sky, ground, soldier silhouettes at the
mock positions) sits behind the Hud so that contrast over bright and dark backgrounds can be judged. The hurt vignette shader is ported to numpy.

Scenario: a JSON list of shots: name, scene (HudMock preset: calm combat boss tutorial behind defeat worst), size [w,h], t (seconds to run, 30 steps
per second), bg ("scene:dusk" default), profile ({"settings": {...}, "seen": {...}}), events: [{"at": seconds, "hud": "say", "args": [...]},
{"at": s, "set": {"kos": 342}}, {"at": s, "player": {"pos": [x, z], "phase": "attack", "move_id": "L1", "gauge": 100}},
{"at": s, "fighter": {"id": "xu_huang", "hp": 0.2, "phase": "attack", "pos": [x, z]}}]. Args: {"v3": [x, y, z]} is a Vector3, {"v2": [x, y]} a Vector2.
A shot with "screen": "ClassName" draws that Control class alone (development sheets in --dev-dir)."""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import json  # noqa: E402

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from gdlite import canvas, engine, rt  # noqa: E402
from gdlite.loader import Loader, format_exc  # noqa: E402
from gdlite.values import Vector2, Vector3  # noqa: E402

SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "next", "game", "scripts"))
SUPPORT = os.path.join(HERE, "tests", "support")
STEP = 1.0 / 30.0

PROMPTS = {"light": "J / LMB", "heavy": "K / RMB", "cam_left": "Left", "cam_right": "Right", "cam_up": "Up", "cam_down": "Down"}


class PerspCamera(engine.Camera3D):
    """Camera3D with a real perspective projection. unproject_position gives viewport units (the same units as the Hud size)."""

    def __init__(self):
        super().__init__()
        self._g_pos = (0.0, 5.0, 8.0)
        self._g_yaw = 0.0
        self._g_pitch = -0.2
        self._g_vfov = 60.0
        self._g_vsize = (1920.0, 1080.0)
        self.global_rotation = Vector3(0, 0, 0)

    def sync(self, pos, yaw, pitch, fov, vsize):
        self._g_pos = (pos.x, pos.y, pos.z)
        self._g_yaw, self._g_pitch, self._g_vfov, self._g_vsize = yaw, pitch, fov, vsize
        self.global_rotation = Vector3(pitch, yaw, 0.0)
        self.global_position = Vector3(*self._g_pos)
        self.fov = fov

    def local(self, v):
        dx, dy, dz = v.x - self._g_pos[0], v.y - self._g_pos[1], v.z - self._g_pos[2]
        c, s = math.cos(-self._g_yaw), math.sin(-self._g_yaw)
        x1, z1 = dx * c + dz * s, -dx * s + dz * c
        c2, s2 = math.cos(-self._g_pitch), math.sin(-self._g_pitch)
        y2, z2 = dy * c2 - z1 * s2, dy * s2 + z1 * c2
        return x1, y2, z2

    def is_position_behind(self, v):
        return self.local(v)[2] >= -0.05

    def unproject_position(self, v):
        x, y, z = self.local(v)
        depth = max(-z, 0.001)
        f = (self._g_vsize[1] * 0.5) / math.tan(math.radians(self._g_vfov) * 0.5)
        return Vector2(self._g_vsize[0] * 0.5 + x / depth * f, self._g_vsize[1] * 0.5 - y / depth * f)


# ---------------------------------------------------------------- background scene

SCENES = {
    "day": {"sky": ((0.45, 0.68, 0.95), (0.80, 0.90, 0.98)), "ground": ((0.52, 0.55, 0.36), (0.38, 0.40, 0.26)), "figure": (0.10, 0.09, 0.09)},
    "dusk": {"sky": ((0.20, 0.16, 0.30), (0.95, 0.55, 0.28)), "ground": ((0.22, 0.16, 0.12), (0.10, 0.07, 0.06)), "figure": (0.03, 0.025, 0.03)},
    "night": {"sky": ((0.01, 0.015, 0.04), (0.06, 0.08, 0.14)), "ground": ((0.05, 0.06, 0.07), (0.02, 0.025, 0.03)), "figure": (0.01, 0.01, 0.015)},
}


def lerp3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def paint_scene(cv, kind, mock, cam, vsize, seed=3):
    """Fills cv.buf with a sky, a ground and silhouettes at the mock positions. kind: scene name or '#rrggbb' (flat color)."""
    H, W = cv.H, cv.W
    if kind.startswith("#"):
        c = kind.lstrip("#")
        cv.buf[..., :3] = np.array([int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)
        cv.buf[..., 3] = 1.0
        return
    sc = SCENES.get(kind, SCENES["dusk"])
    hor = cam.unproject_position(Vector3(cam._g_pos[0] - math.sin(cam._g_yaw) * 5000.0, cam._g_pos[1], cam._g_pos[2] - math.cos(cam._g_yaw) * 5000.0)).y
    hy = int(np.clip(hor / vsize[1] * H, 0, H))
    ys = np.arange(H, dtype=np.float32)[:, None]
    sky_t = np.clip(ys / max(hy, 1), 0, 1)
    sky = np.array(sc["sky"][0], np.float32) * (1 - sky_t[..., None]) + np.array(sc["sky"][1], np.float32) * sky_t[..., None]
    g_t = np.clip((ys - hy) / max(H - hy, 1), 0, 1)
    gr = np.array(sc["ground"][0], np.float32) * (1 - g_t[..., None]) + np.array(sc["ground"][1], np.float32) * g_t[..., None]
    img = np.where((ys < hy)[..., None], sky, gr)
    img = np.broadcast_to(img, (H, W, 3)).copy()
    rng = np.random.default_rng(seed)
    # soft mountains at the horizon
    xs = np.arange(W, dtype=np.float32)
    ridge = hy - (np.sin(xs / W * 9.0) * 0.5 + np.sin(xs / W * 23.0 + 1.0) * 0.25 + 0.9) * H * 0.035
    rows = np.arange(H, dtype=np.float32)[:, None]
    mt = (rows >= ridge[None, :]) & (rows < hy + 2)
    img[mt] = img[mt] * 0.55 + np.array(sc["sky"][1], np.float32) * 0.18
    # ground texture
    noise = rng.random((H // 8 + 1, W // 8 + 1)).astype(np.float32)
    noise = np.kron(noise, np.ones((8, 8), np.float32))[:H, :W]
    gmask = (rows >= hy)
    img += (noise[..., None] - 0.5) * 0.06 * gmask[..., None]
    pil = Image.fromarray(np.clip(img * 255, 0, 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(pil)
    fig = tuple(int(v * 255) for v in sc["figure"])
    k = W / vsize[0]

    def figure(x, z, h, col, team=1):
        foot = cam.unproject_position(Vector3(x, 0.0, z))
        head = cam.unproject_position(Vector3(x, h, z))
        if cam.is_position_behind(Vector3(x, h * 0.5, z)):
            return
        px, py = foot.x * k, foot.y * k
        qy = head.y * k
        ht = py - qy
        if ht < 2 or px < -50 or px > W + 50:
            return
        w = ht * 0.16
        dr.ellipse([px - w * 0.8, qy, px + w * 0.8, qy + ht * 0.16], fill=col)
        dr.rectangle([px - w, qy + ht * 0.16, px + w, qy + ht * 0.62], fill=col)
        dr.rectangle([px - w * 0.8, qy + ht * 0.62, px + w * 0.8, py], fill=col)
        if team == 1 and ht > 12:
            dr.line([px + w * 1.4, qy - ht * 0.05, px + w * 1.4, py - ht * 0.1], fill=col, width=max(1, int(ht * 0.03)))

    for t in (1, 0):
        pts = mock.soldiers.get(t) if isinstance(mock.soldiers, dict) else None
        for p in (pts or []):
            figure(p.x, p.y, 1.7, fig, t)
    for f in mock.fighters:
        col = tuple(int(v * 255) for v in ((0.22, 0.06, 0.05) if f.team == 1 else (0.06, 0.1, 0.2)))
        if sc is SCENES["day"]:
            col = tuple(min(255, c * 2) for c in col)
        figure(f.global_position.x, f.global_position.z, 1.9 if f is mock.player else 1.8, col, f.team)
    cv.buf[..., :3] = np.asarray(pil, np.float32) / 255.0
    cv.buf[..., 3] = 1.0


def apply_vignette(cv, params):
    """numpy port of shaders/fx_hurt.gdshader (blend_premul_alpha, grain fixed to 0.5)."""
    hurt, low, pulse = float(params.get("hurt", 0.0)), float(params.get("low", 0.0)), float(params.get("pulse", 0.0))
    if hurt < 0.004 and low < 0.004:
        return
    H, W = cv.H, cv.W
    u = (np.arange(W, dtype=np.float32) + 0.5) / W
    v = (np.arange(H, dtype=np.float32) + 0.5) / H
    px = (u[None, :] * 2 - 1) * 1.35
    py = (v[:, None] * 2 - 1)
    r = np.sqrt(px * px + py * py)

    def sstep(a, b, x):
        t = np.clip((x - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)
    vig = sstep(0.45, 1.65, r)
    k = (hurt * hurt * 0.6 + hurt * 0.4) * 0.75
    lo = low * (0.45 + 0.55 * pulse)
    val = vig * (k + lo * 0.8)
    mix = np.array([0.55, 0.05, 0.02], np.float32)[None, None, :] * (1 - vig[..., None]) + np.array([0.85, 0.2, 0.08], np.float32)[None, None, :] * vig[..., None]
    col = mix * val[..., None] * (0.85 + 0.5 * 0.3)
    dark = val * 0.5
    flash = sstep(0.85, 1.0, np.float32(hurt)) * (1 - sstep(0.0, 1.4, r)) * 0.12
    col = col + np.stack([flash, flash * 0.8, flash * 0.6], axis=-1)
    a = np.clip(dark + flash, 0, 0.9)
    cv.buf[..., :3] = col + cv.buf[..., :3] * (1 - a[..., None])


# ---------------------------------------------------------------- scenario plumbing

def conv(v):
    """JSON value -> gdlite value."""
    if isinstance(v, dict):
        if set(v) == {"v3"}:
            return Vector3(*v["v3"])
        if set(v) == {"v2"}:
            return Vector2(*v["v2"])
        return {k: conv(x) for k, x in v.items()}
    if isinstance(v, list):
        return [conv(x) for x in v]
    return v


def find_fighter(mock, oid):
    for f in mock.fighters:
        if f.officer_id == oid:
            return f
    return None


def set_pos(f, xz):
    f.position = Vector3(xz[0], 0.0, xz[1])
    f.global_position = f.position


def apply_event(ev, hud, mock):
    if "hud" in ev:
        rt.g_call(hud, ev["hud"], *[conv(a) for a in ev.get("args", [])])
    if "set" in ev:
        for k, v in ev["set"].items():
            mock.put(k, conv(v))
    if "state" in ev:  # hud_state keys, e.g. {"morale_ally": 0.5}
        for k, v in ev["state"].items():
            mock.state[k] = conv(v)
    if "player" in ev:
        for k, v in ev["player"].items():
            if k == "pos":
                set_pos(mock.player, v)
            else:
                setattr(mock.player, k, conv(v))
    if "fighter" in ev:
        d = dict(ev["fighter"])
        f = find_fighter(mock, d.pop("id"))
        if f is not None:
            for k, v in d.items():
                if k == "hp":
                    f.hp = f.hp_max * v
                elif k == "pos":
                    set_pos(f, v)
                elif k == "lock":
                    mock.lock_target = f if v else None
                else:
                    setattr(f, k, conv(v))


def run_shot(loader, shot, args):
    name = shot["name"]
    ww, wh = (int(v) for v in (args.size or shot.get("size", [1920, 1080])))
    stretch = min(ww / 1920.0, wh / 1080.0)
    w, h = ww / stretch, wh / stretch
    env = loader.build_env()
    ns = env.ns
    style, profile = ns["UiStyle"], ns["Profile"]
    style.log_fit = True
    style.fit_log = []
    profile.path = "user://preview_profile.json"
    for suf in ("", ".bak", ".tmp", ".corrupt"):
        p = engine.to_host(profile.path + suf)
        if os.path.exists(p):
            os.remove(p)
    profile.reset_memory()
    d = profile.data()
    for k, v in (shot.get("profile") or {}).items():
        if k in ("settings", "seen"):
            d[k].update(v)
        else:
            d[k] = v
    orig_prompt = getattr(engine.Controls, "_g_orig_prompt", None) or engine.Controls.prompt
    engine.Controls._g_orig_prompt = orig_prompt
    engine.Controls.prompt = staticmethod(lambda a: PROMPTS.get(a) or orig_prompt(a))
    root = engine.TREE.root
    root._g_size = Vector2(w, h)
    cam = PerspCamera()
    root._g_camera = cam
    bg = args.bg or shot.get("bg") or "scene:dusk"
    t0 = time.time()
    if "screen" in shot:
        screen = ns[shot["screen"]].new()
        root.add_child(screen)
        screen.size = Vector2(w, h)
        screen._g_tick(0.0)
        calls = engine.collect_draw(screen)
        cv = canvas.Canvas(w, h, stretch * args.scale, args.ss, (0.07, 0.06, 0.06, 1.0))
        paint_flat(cv, bg)
        for c in calls:
            cv.draw(c)
        return finish(cv, args, name, len(calls), style, calls, w, h, t0, None)
    mock = ns["HudMock"].new()
    mock.preset(shot.get("scene", "calm"))
    hud = ns["Hud"].new()
    root.add_child(hud)
    hud.size = Vector2(w, h)
    hud.setup(mock)
    events = sorted(shot.get("events", []), key=lambda e: e.get("at", 0.0))
    steps = max(1, int(round(float(shot.get("t", 0.5)) / STEP)))
    ei = 0
    for i in range(steps + 1):
        now = i * STEP
        while ei < len(events) and events[ei].get("at", 0.0) <= now + 1e-6:
            apply_event(events[ei], hud, mock)
            ei += 1
        mock.elapsed += STEP
        cam.sync(mock.cam_pos, mock.cam_yaw, mock.cam_pitch, mock.cam_fov, (w, h))
        hud.feed(mock, STEP if i > 0 else 0.0)
    vp = dict(hud.vignette())
    vp["low"] = 0.0   # the low health tint is drawn by the Hud itself (edges only)
    if hud._vig is not None:
        hud._vig.visible = False
    calls = engine.collect_draw(hud)
    cv = canvas.Canvas(w, h, stretch * args.scale, args.ss, (0.07, 0.06, 0.06, 1.0))
    scene = bg if bg.startswith("scene:") or bg.startswith("#") else "scene:dusk"
    paint_scene(cv, scene.split(":", 1)[1] if scene.startswith("scene:") else scene, mock, cam, (w, h))
    apply_vignette(cv, vp)
    for c in calls:
        cv.draw(c)
    return finish(cv, args, name, len(calls), style, calls, w, h, t0, hud)


def paint_flat(cv, bg):
    c = bg.lstrip("#") if bg.startswith("#") else "181414"
    cv.buf[..., :3] = np.array([int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def text_boxes_outside(calls, w, h):
    out = []
    for c in calls:
        if c[0] != "text" or not c[5].strip():
            continue
        _, xf, chain, x, y, text, size = c[:7]
        if chain is None or chain.primary is None:
            continue
        tw, asc, desc = chain.width(text, size), chain.ascent(size), chain.descent(size)
        a, b, cc, d, e, f = xf
        xs, ys = [], []
        for px, py in ((x, y - asc), (x + tw, y - asc), (x + tw, y + desc), (x, y + desc)):
            xs.append(a * px + cc * py + e)
            ys.append(b * px + d * py + f)
        if min(xs) < -1 or min(ys) < -1 or max(xs) > w + 1 or max(ys) > h + 1:
            out.append("%r (%d..%d, %d..%d)" % (text[:40], min(xs), max(xs), min(ys), max(ys)))
    return out


def finish(cv, args, name, ncalls, style, calls, w, h, t0, hud):
    img = cv.image()
    os.makedirs(args.out, exist_ok=True)
    out = os.path.join(args.out, name + ".png")
    img.save(out)
    return {"name": name, "png": out, "calls": ncalls, "fit": list(style.fit_log), "text_out": text_boxes_outside(calls, w, h),
            "size": (img.width, img.height), "render_s": time.time() - t0}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario")
    ap.add_argument("--out", default="/tmp/ui_preview/hud")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--size", default=None, help="override every shot size, for example 1280x720")
    ap.add_argument("--ss", type=int, default=2)
    ap.add_argument("--bg", default=None, help="scene:dusk | scene:day | scene:night | #rrggbb (flat color behind the Hud); overrides the bg of the shots")
    ap.add_argument("--dev-dir", action="append", default=[], help="extra folder with .gd files (development sheets)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if args.size:
        args.size = args.size.lower().split("x")
    with open(os.path.abspath(args.scenario)) as f:
        shots = json.load(f)
    if isinstance(shots, dict):
        shots = shots.get("shots", [])
    if args.only:
        shots = [s for s in shots if s["name"] in args.only]
    rt.State.echo = args.verbose
    t0 = time.time()
    loader = Loader([SCRIPTS, SUPPORT] + [os.path.abspath(d) for d in args.dev_dir], verbose=args.verbose)
    print("translated %d scripts in %.1fs, skipped %d" % (len(loader.infos), time.time() - t0, len(loader.skipped)))
    for p, e in loader.skipped:
        if "/ui/" in p or "/support/" in p or p.endswith("hud_mock.gd"):
            print("  skipped %s: %s" % (os.path.relpath(p, HERE), e))
    failed_any = False
    for shot in shots:
        t1 = time.time()
        try:
            r = run_shot(loader, shot, args)
        except Exception as ex:
            failed_any = True
            print("%s: ERROR" % shot.get("name", "?"))
            print("   " + format_exc(ex).replace("\n", "\n   "))
            if args.verbose:
                import traceback
                traceback.print_exc()
            continue
        print("%s  calls=%d fit=%d text_outside=%d  (%dx%d, %.1fs)" % (r["png"], r["calls"], len(r["fit"]), len(r["text_out"]), r["size"][0], r["size"][1], time.time() - t1))
        for l in r["fit"][:14]:
            print("    fit: " + l)
        if len(r["fit"]) > 14:
            print("    fit: ... %d more" % (len(r["fit"]) - 14))
        for l in r["text_out"][:8]:
            print("    text outside window: " + l)
    if rt.State.dummy_consts:
        print("WARNING unknown engine constants (dummy ints): " + ", ".join(sorted(rt.State.dummy_consts)))
    uw = sorted(set(rt.State.warnings))
    if uw:
        print("script warnings (%d unique): %s" % (len(uw), "; ".join(w[:90] for w in uw[:6])))
    sys.exit(1 if failed_any else 0)


if __name__ == "__main__":
    main()
