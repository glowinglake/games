"""Builds one hero: appearance block -> assets/heroes/<id>.bin/.json (+ textures).  Entry: tools/blend/hero_factory.py"""
import json
import math
import os
import sys
import time
import numpy as np
import bpy

from . import core, export, materials as M
from .core import Ctx, norm_slot, IDX, BONES, REF_HEIGHT
from . import slots
from .slots import face as face_slot, body as body_slot

STANCE_HANDS = {"one": ("grip", "relaxed"), "two": ("grip", "grip"), "dual": ("grip", "grip"), "bow": ("pinch", "grip"), "fist": ("fist", "fist"), "fan": ("grip", "open"), "caster": ("grip", "relaxed")}
ORDER = ["face", "body", "hair", "beard", "legs", "torso", "skirt", "shoulders", "arms", "cloak", "headgear", "extras"]
DEFAULT_STYLES = {}          # slot -> style used when the appearance leaves the slot out ("" = skip)


def normalise(app, defaults):
    """Returns {slot: options or None} with aliases resolved.  `defaults` = preset slot options used when a slot is absent."""
    app = dict(app or {})
    for a, t in slots.ALIASES.items():
        if a in app and t not in app: app[t] = app.pop(a)
    out = {}
    for s in ORDER:
        if s in app:
            v = app[s]
            if s == "body" and isinstance(v, str): v = {"avatar": v}
            if s == "extras":
                out[s] = [norm_slot(x) for x in (v if isinstance(v, list) else [v]) if norm_slot(x) is not None]
                for e in out[s]:
                    if "style" not in e and "kind" in e: e["style"] = e.pop("kind")
                continue
            out[s] = norm_slot(v) if s != "body" else (v if isinstance(v, dict) else {})
            if s == "body" and out[s] is not None: out[s].setdefault("style", "default")
        else:
            out[s] = defaults.get(s)
    return out


def run(hero_id, hero, out_dir, defaults=None, fast=False, ao_samples=48, soldier=False, crowd=False, tag=None):
    t0 = time.time()
    app = hero.get("appearance", {}) or {}
    c = Ctx(hero_id, hero, out_dir, soldier=soldier, crowd=crowd)
    body_opt = app.get("body")
    if isinstance(body_opt, dict): c.app = dict(app, body=body_opt.get("avatar") or body_opt.get("name"))
    elif isinstance(body_opt, str): c.app = dict(app)
    c.load_body()
    spec = normalise(app, defaults or {})
    stance = hero.get("stance", "one"); hr, hl = STANCE_HANDS.get(stance, STANCE_HANDS["one"])
    hov = app.get("hands") or {}
    c.hands = {"r": hov.get("r", hr), "l": hov.get("l", hl)}
    face_slot.apply_face_shapes(c)
    c.curl("r", c.hands["r"]); c.curl("l", c.hands["l"])
    c.read_body()
    body_slot.shape(c, spec.get("body") or {})
    c.make_trees(); c.measure(); c.build_fields()
    print("BODY", c.avatar, "height", round(c.height, 3), "head_top", round(c.head_top, 3), "eye_z", round(c.eye_z, 3), "head_c", c.head_c)
    for s in ORDER:
        o = spec.get(s)
        if s == "extras":
            for e in (o or []): slots.build_slot(c, "extras", e)
            continue
        if o is None: continue
        slots.build_slot(c, s, o)
    # per-part material overrides: appearance.materials.<slot or surface name> {tint, metal, rough, tex}
    for key, ov in (app.get("materials") or {}).items():
        for name in list(c.mats):
            if name == key or c.slot_of.get(name) == key or (key == "helmet" and c.slot_of.get(name) == "headgear"):
                d = c.mats[name]
                if "tint" in ov: d["tint"] = M.hexc(ov["tint"]) if not isinstance(ov["tint"], list) else ov["tint"]
                if "metal" in ov: d["metal_mul"] = ov["metal"]
                if "rough" in ov: d["rough_mul"] = ov["rough"]
                if "tex" in ov: d.update(M.TEXSETS[ov["tex"]])
    # scale: hero height 1.0 = REF_HEIGHT m
    hh = float(app.get("height", hero.get("height", 1.0))); S = REF_HEIGHT * hh / c.head_top
    for n in c.b.MATS:
        if n not in c.mats:
            print("WARN material without descriptor:", n); c.mats[n] = M.make("linen")
    ob = c.b.to_blender(hero_id)
    for o_ in bpy.data.objects: o_.hide_render = True
    export.bake_ao(ob, samples=(8 if fast else ao_samples))
    # bones
    bones = [{"name": n, "parent": IDX[p] if p else -1, "basis": c.REST[n][0].T.ravel().tolist(), "pos": (c.REST[n][1] * S).tolist()} for n, p, _ in BONES]
    csc = c.head_top * S / 1.87
    cloth = []
    for e in c.cloth_list:
        e = dict(e); e["pins"] = [[x * S for x in p] for p in e["pins"]]; e["len"] = e["len"] * S / csc
        e["width"] = [w * S / csc for w in e["width"]]; cloth.append(e)
    mats = {k: v for k, v in c.mats.items()}
    uv_of = lambda n: 1 if (mats.get(n, {}).get("use_uv1") or (mats.get(n, {}).get("shader") == "hair" and not mats[n].get("solid"))) else 2
    header = {"kind": "soldier" if soldier else "hero", "materials": mats, "bones": bones,
              "body": {"scale": hh, "height": round(c.head_top * S, 4), "ankle": round(float(c.P["foot_l"].z) * S, 4), "hands": c.hands, "avatar": c.avatar, "stance": stance},
              "sockets": c.sockets, "cloth": cloth, "scale": S, "build_seconds": round(time.time() - t0, 1)}
    os.makedirs(out_dir, exist_ok=True)
    head = export.write_mesh(ob, f"{out_dir}/{tag or hero_id}", builder=c.b, header=header, uv_set=uv_of, crowd=crowd, scale=S)
    print("BUILD", hero_id, "tris", head["tris"], "seconds", round(time.time() - t0, 1))
    return c, head
