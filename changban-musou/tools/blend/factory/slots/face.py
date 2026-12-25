"""Face: structure (procedural head deformation + Rocketbox shape keys, baked into the mesh before the body is read), expression presets, skin tone and
texture painting (slots/face_paint.py), eye patch geometry.  Skin maps of the Rocketbox TGAs are converted to 1024 px PNG in assets/heroes/tex.

appearance.face (free words are understood: every key accepts several words, tokens split at _ and space, unknown words are ignored):
  expression  calm stern rage smile pain haughty sneer grin smirk sad surprised bored determined worried     (facial shape keys)
  shape       oval round square long oblong narrow heart gaunt lean broad heavy melon_seed                      (head structure)
  jaw         square heavy strong firm angular narrow sharp jowls weak pointed
  eyes        narrow wide large round small upturned phoenix deep_set hooded droopy almond
  brows       thick thin heavy upswept straight arched silkworm none           brow_color hex       brow_len 0.5..1.5
  nose        big small hawk hooked broken flat straight thin high           mouth  small wide full thin        cheeks gaunt hollow high full round
  ears        big large (Liu Bei)       age 20..80 (lines, sag)           weathered true|0..1 (sun-worn skin, creases)         wrinkles 0..1
  skin        fair pale tan ruddy dark bronze red sallow weathered_brown sunburnt ... or '#rrggbb' = TARGET average skin colour (any avatar)
              skin_k 0..1 strength of the tone; pallor 0..1; flush / cheeks rosy 0..1
  shape_keys  {"AU_04_BrowLowerer": 0.6, ...}                         any of the 176 Rocketbox keys, added on top
  paint       eye_color '#rrggbb', pupil 'gold_ring', eye_shadow hex, eyeliner hex, eye_corner_line hex, kohl hex, lips hex, rouge hex, powder 0..1,
              scar / scars (see face_paint.py), war_paint, marks, mark, brow_mark, tattoo, freckles 0..1, mole, eye_patch {side, color, cord}
Full list with examples: docs/factory/slots/face.md.
"""
import os
import re
import numpy as np
import bpy
from . import style
from .. import core, materials as M

EXPR = {
    "calm": {},
    "stern": {"AU_04_BrowLowerer": .55, "AU_23_LipTightener": .35, "AU_07_LidTightener": .2},
    "rage": {"AU_04_BrowLowerer": 1.0, "AU_07_LidTightener": .55, "AU_10_UpperLipRaiser": .45, "AU_23_LipTightener": .2, "AU_09_NoseWrinkler": .3},
    "smile": {"AU_12_LipCornerPuller": .55, "AU_06_CheekRaiser": .35},
    "pain": {"AU_04_BrowLowerer": .5, "AU_01_InnerBrowRaiser": .6, "AU_15_LipCornerDepressor": .6},
    "haughty": {"AU_02_OuterBrowRaiser": .35, "AU_41_LidDroop": .45, "AU_12_L_LipCornerPuller": .25},
    "sneer": {"AU_10_UpperLipRaiser": .6, "AU_09_NoseWrinkler": .4, "AU_12_L_LipCornerPuller": .3, "AU_41_LidDroop": .3},
    "grin": {"AU_12_LipCornerPuller": .8, "AU_06_CheekRaiser": .55, "AU_25_LipsPart": .3},
    "smirk": {"AU_12_L_LipCornerPuller": .55, "AU_44_R_Squint": .2},
    "sad": {"AU_01_InnerBrowRaiser": .5, "AU_15_LipCornerDepressor": .45, "AU_41_LidDroop": .25},
    "surprised": {"AU_01_InnerBrowRaiser": .6, "AU_02_OuterBrowRaiser": .6, "AU_05_UpperLidRaiser": .6, "AU_26_JawDrop": .25},
    "bored": {"AU_41_LidDroop": .5, "AU_15_LipCornerDepressor": .15},
    "determined": {"AU_04_BrowLowerer": .35, "AU_23_LipTightener": .55, "AU_24_LipPressor": .25},
    "worried": {"AU_01_InnerBrowRaiser": .45, "AU_04_BrowLowerer": .2, "AU_15_LipCornerDepressor": .3},
}
EXPR_ALIAS = {"stern_no_smile": "stern", "calm_scanning": "calm", "calm_sickly": "bored", "cold_half_smile": "smirk", "half_smile": "smirk", "playful_half_smile": "smirk",
              "wide_grin": "grin", "laugh": "grin", "angry": "rage", "fierce": "rage", "glare": "rage", "neutral": "calm", "proud": "haughty", "sullen": "bored", "steady": "calm", "attentive": "calm",
              "sneering": "sneer", "scowl": "rage", "frown": "stern", "happy": "smile", "worry": "worried", "sorrow": "sad"}

# structure parameters (all signed, 0 = the avatar as it is).  Units: fractions of the head width/height unless noted (m).
#   width, length (lower face length), jaw_w, chin_len (m), chin_fwd (m), hollow (cheeks in +, out -), brow (m, brow ridge forward), eye_size, eye_tilt (outer corner up, m),
#   nose_size, nose_hump (m), nose_width, nose_flat, mouth_w, lips (m), ear_size, ear_out (m), forehead (m)
TOK = {
    "shape": {"round": {"width": .05, "length": -.03, "jaw_w": .03, "hollow": -.35}, "square": {"jaw_w": .09, "width": .02, "chin_len": -.004},
              "long": {"length": .07}, "oblong": {"length": .06, "jaw_w": .02}, "narrow": {"width": -.05, "jaw_w": -.06}, "heart": {"jaw_w": -.1, "chin_len": .004, "hollow": .25, "forehead": .003},
              "gaunt": {"hollow": .95, "brow": .003, "jaw_w": -.03, "length": .03}, "lean": {"hollow": .45, "jaw_w": -.02, "length": .02}, "broad": {"width": .07, "jaw_w": .05},
              "heavy": {"jaw_w": .06, "hollow": -.7, "width": .03}, "heavy_round": {}, "melon": {"jaw_w": -.06, "length": .03}, "seed": {}, "oval": {}, "big": {"width": .03},
              "leopard": {"width": .06, "jaw_w": .04, "brow": .003}, "heart_shaped": {}},
    "jaw": {"square": {"jaw_w": .1}, "heavy": {"jaw_w": .12, "chin_len": -.003, "chin_fwd": .004}, "strong": {"jaw_w": .06, "chin_fwd": .004}, "firm": {"jaw_w": .05, "chin_fwd": .003},
            "angular": {"jaw_w": .05, "chin_fwd": .003}, "narrow": {"jaw_w": -.1, "chin_len": .004}, "sharp": {"jaw_w": -.08, "chin_len": .006, "chin_fwd": .004}, "pointed": {"jaw_w": -.09, "chin_len": .008, "chin_fwd": .004},
            "jowls": {"jaw_w": .09, "hollow": -.6, "chin_len": -.004}, "weak": {"chin_fwd": -.006}, "wide": {"jaw_w": .09}},
    "eyes": {"narrow": {"eye_size": -.2}, "wide": {"eye_size": .16}, "large": {"eye_size": .18}, "big": {"eye_size": .18}, "round": {"eye_size": .12}, "bright": {"eye_size": .08}, "small": {"eye_size": -.22},
             "shrewd": {"eye_size": -.15}, "upturned": {"eye_tilt": .006}, "upturn": {"eye_tilt": .006}, "phoenix": {"eye_tilt": .005, "eye_size": -.1}, "sharp": {"eye_tilt": .004, "eye_size": -.05},
             "almond": {"eye_tilt": .003}, "deep": {"brow": .004, "eye_size": -.06}, "droopy": {"eye_tilt": -.004}, "downturned": {"eye_tilt": -.005}, "long": {"eye_size": -.06}},
    "nose": {"big": {"nose_size": .22}, "small": {"nose_size": -.22}, "hawk": {"nose_hump": .005, "nose_size": .1}, "hooked": {"nose_hump": .006, "nose_size": .12}, "aquiline": {"nose_hump": .004},
             "broken": {"nose_flat": .6, "nose_width": .15}, "flat": {"nose_flat": .9, "nose_width": .25}, "straight": {"nose_width": -.1}, "thin": {"nose_width": -.2}, "high": {"nose_size": .12, "nose_hump": .002},
             "strong": {"nose_size": .12}},
    "mouth": {"small": {"mouth_w": -.14}, "wide": {"mouth_w": .14}, "full": {"lips": .0025}, "thin": {"lips": -.0022}, "grin": {"mouth_w": .1}},
    "cheeks": {"gaunt": {"hollow": .8}, "hollow": {"hollow": .8}, "high": {"hollow": .35}, "sharp": {"hollow": .5}, "full": {"hollow": -.7}, "round": {"hollow": -.55}, "chubby": {"hollow": -.9}},
    "ears": {"big": {"ear_size": .2, "ear_out": .01}, "large": {"ear_size": .22, "ear_out": .01}, "huge": {"ear_size": .35, "ear_out": .016}, "small": {"ear_size": -.15}},
}
KEYS_FOR = {"gaunt": {"SR_03_Cheek_Suck": .5}, "narrow": {}, "hooded": {"AU_41_LidDroop": .45}, "half": {"AU_41_LidDroop": .4}, "heavy-lidded": {"AU_41_LidDroop": .5}, "slit": {"AU_42_Slit": .35}}
EYE_KEYS = {"narrow": {"AU_42_Slit": .3}, "hooded": {"AU_41_LidDroop": .5}, "half": {"AU_41_LidDroop": .45}, "heavy": {"AU_41_LidDroop": .4}, "wide": {"AU_05_UpperLidRaiser": .25}}

# multipliers for the albedo (sRGB-encoded) of the Rocketbox skin maps (legacy mode: no avatar normalisation)
TONES = {"fair": (0.88, 0.80, 0.76), "pale": (0.97, 0.92, 0.90), "tan": (0.88, 0.71, 0.56), "ruddy": (1.0, 0.70, 0.60),
         "dark": (0.62, 0.50, 0.44), "bronze": (0.82, 0.60, 0.44), "default": (0.86, 0.76, 0.71)}
# target average skin colours (sRGB) used when `skin` is a word of this table or a hex: the texture is rescaled to hit it on every avatar
TARGETS = {"fair": "#e3bfa6", "pale": "#e8cdbd", "tan": "#cf9d72", "ruddy": "#d68a6c", "dark": "#7d5238", "bronze": "#b87a4c", "red": "#a8452f", "brick_red": "#a8452f", "sallow": "#c2ac84",
           "weathered_brown": "#8a6040", "weathered": "#a67c5a", "sunburnt": "#c4724f", "sun_bronzed": "#b88050", "sun-bronzed": "#b88050", "ruddy_tan": "#c88a64", "ruddy_greasy": "#c8805f",
           "honey": "#c8946a", "warm_honey": "#c8946a", "olive": "#b79a6a", "ash": "#b4a888", "grey": "#a8a49c", "sickly": "#b4a888", "dark_bronze": "#6b4630", "black": "#5a3a28", "pink": "#e8b4a0",
           "bronze_brown": "#6b4630", "brown": "#8a6040", "light": "#e3bfa6"}


def _toks(v):
    return [t for t in re.split(r"[ _\-,]+", str(v).lower()) if t]


def structure(o):
    """Canonical structure parameters and extra shape keys from the free-form face options."""
    P = {}; K = {}
    def add(d):
        for k, v in d.items(): P[k] = P.get(k, 0) + v
    for cat, keys in (("shape", ("shape", "face_shape", "head")), ("jaw", ("jaw", "chin")), ("eyes", ("eyes", "eye")), ("nose", ("nose",)), ("mouth", ("mouth", "lips")),
                      ("cheeks", ("cheeks", "cheekbones", "cheek")), ("ears", ("ears", "ear"))):
        for k in keys:
            v = o.get(k)
            if isinstance(v, str):
                tk = _toks(v)
                for t in tk:
                    if t in TOK[cat]: add(TOK[cat][t])
                if cat == "eyes":
                    for t in tk:
                        if t in EYE_KEYS: K.update(EYE_KEYS[t])
                if cat == "shape" and "gaunt" in tk: K["SR_03_Cheek_Suck"] = .45
    for b in ("brow", "brows"):
        v = o.get(b)
        if isinstance(v, str):
            tk = _toks(v)
            if any(t in tk for t in ("heavy", "thick", "bushy")): add({"brow": .0025})
    age = o.get("age")
    if isinstance(age, (int, float)) and age > 45: add({"hollow": (age - 45) / 40 * .35, "jaw_w": (age - 45) / 40 * .04})
    return P, K


def _expr_vals(e):
    e = str(e or "calm").lower()
    e = EXPR_ALIAS.get(e, e)
    if e not in EXPR:
        for t in _toks(e):
            t = EXPR_ALIAS.get(t, t)
            if t in EXPR: e = t; break
        else: e = "calm"
    return dict(EXPR[e])


def apply_face_shapes(c):
    o = core.norm_slot(c.app.get("face")) or {}
    vals = _expr_vals(o.get("expression"))
    P, K = structure(o)
    for k, v in K.items(): vals.setdefault(k, v)
    for k, v in (o.get("shape_keys") or {}).items(): vals[k] = v
    if vals: c.set_shape_keys(vals)
    P.update({k: float(v) for k, v in (o.get("struct") or {}).items()})
    if any(abs(v) > 1e-6 for v in P.values()):
        try: deform(c, P)
        except Exception as e: print("WARN face structure failed:", e)


def deform(c, P):
    """Bakes the structure parameters into the head mesh: mixes the shape keys, moves the head vertices (smooth falloffs around landmarks), writes the result
    into the basis and zeroes all keys, so the body reader sees the final face."""
    body = c.body; me = body.data; sk = me.shape_keys
    n = len(me.vertices)
    if sk:
        nk = body.shape_key_add(name="__mix", from_mix=True)
        mix = np.empty(n * 3, np.float32); nk.data.foreach_get("co", mix)
        body.shape_key_remove(nk)
        co = mix.reshape(n, 3).astype(np.float64)
    else:
        co = np.array([v.co[:] for v in me.vertices], np.float64)
    MW = np.array(body.matrix_world); R = MW[:3, :3]; t0 = MW[:3, 3]
    W = co @ R.T + t0
    hv = set()
    for poly in me.polygons:
        if me.materials[poly.material_index].name.endswith("head"): hv.update(poly.vertices)
    hm = np.zeros(n, bool); hm[list(hv)] = True
    J = c.J; Bn = core.B
    def jp(nm): return np.array(J[Bn + nm][:]) if (Bn + nm) in J else None
    LE = jp("LEye"); RE = jp("REye"); MU = jp("MUpperLip"); MB = jp("MBottomLip"); MN = jp("MNose")
    hz = W[hm]
    ez = float((LE[2] + RE[2]) / 2) if LE is not None else float(hz[:, 2].max() - .135)
    ex = float(abs(LE[0] - RE[0]) / 2) if LE is not None else .032
    mz = float((MU[2] + MB[2]) / 2) if MU is not None else ez - .068
    cx0 = 0.0; cy0 = float(np.median(hz[(hz[:, 2] > ez - .02) & (hz[:, 2] < ez + .06)][:, 1]))
    front = hm & (W[:, 1] < cy0 - .02)
    fm = (W[:, 2] < mz - .01) & (np.abs(W[:, 0]) < .045) & front & (W[:, 2] > mz - .15)
    cz = float(W[fm][:, 2].min()) if fm.any() else mz - .06
    nz = (MN[2] if MN is not None else ez - .035); ny = float(MN[1]) if MN is not None else cy0 - .09
    X = W[:, 0]; Y = W[:, 1]; Z = W[:, 2]
    ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    gs = lambda d, s: np.exp(-.5 * (d / s) ** 2)
    wn = ss(cz - .075, cz + .012, Z) * hm                       # fades to nothing at the neck
    out = W.copy()
    sgn = np.sign(X)
    # head width: all head vertices
    if P.get("width"): out[:, 0] += X * P["width"] * wn
    # lower face length: stretch below the eyes
    if P.get("length"): out[:, 2] += -(ez - Z) * P["length"] * wn * (Z < ez) * ss(ez + .01, ez - .03, Z)
    # jaw width (below the mouth, fades up to the cheeks)
    wl = ss(ez - .025, mz - .005, Z) * wn
    if P.get("jaw_w"): out[:, 0] += X * P["jaw_w"] * .6 * wl * (1 + .4 * ss(mz - .02, cz, Z))
    wc = ss(mz - .012, cz + .004, Z) * wn * gs(X, .05 + .03 * (1 - 0)) * (front | (Y < cy0))
    if P.get("chin_len"): out[:, 2] += -P["chin_len"] * wc * (Z < mz)
    if P.get("chin_fwd"): out[:, 1] += -P["chin_fwd"] * wc * front
    # cheeks: hollow (+) / full (-)
    g = gs(np.abs(X) - ex * 1.35, .03) * gs(Z - (mz + .03), .035) * front * hm
    if P.get("hollow"):
        out[:, 0] += -sgn * .008 * P["hollow"] * g
        out[:, 1] += .005 * P["hollow"] * g
    # brow ridge
    if P.get("brow"): out[:, 1] += -P["brow"] * gs(Z - (ez + .028), .011) * gs(X, .06) * front
    if P.get("forehead"): out[:, 1] += -P["forehead"] * gs(Z - (ez + .075), .02) * gs(X, .05) * front
    # eyes: size about the eye centres, tilt of the outer corner
    for s_, E in ((1, LE), (-1, RE)):
        if E is None: continue
        d2 = ((X - E[0]) / .02) ** 2 + ((Z - E[2]) / .02) ** 2; ge = np.exp(-d2) * front * hm
        if P.get("eye_size"):
            out[:, 0] += (X - E[0]) * P["eye_size"] * ge; out[:, 2] += (Z - E[2]) * P["eye_size"] * ge
        if P.get("eye_tilt"):
            out[:, 2] += P["eye_tilt"] * np.clip((np.abs(X) - ex) / .018, -1, 1) * ge
    # nose
    gn = gs(X, .02) * gs(Z - nz, .028) * front
    if P.get("nose_size"):
        out[:, 1] += (Y - (ny + .03)) * P["nose_size"] * gn * .8; out[:, 2] += (Z - nz) * P["nose_size"] * gn * .35; out[:, 0] += X * P["nose_size"] * gn * .5
    if P.get("nose_hump"): out[:, 1] += -P["nose_hump"] * gs(Z - (ez - .014), .013) * gs(X, .008) * front
    if P.get("nose_width"): out[:, 0] += X * P["nose_width"] * gn * 1.2
    if P.get("nose_flat"):
        out[:, 1] += P["nose_flat"] * .006 * gs(Z - (ez - .012), .016) * gs(X, .014) * front; out[:, 0] += X * P["nose_flat"] * .3 * gn
    # mouth
    gm = gs(Z - mz, .02) * front * gs(X, .05)
    if P.get("mouth_w"): out[:, 0] += X * P["mouth_w"] * gm
    if P.get("lips"): out[:, 1] += -P["lips"] * gm * gs(X, .03)
    # ears
    hw = float(np.abs(hz[:, 0]).max())
    ea = ss(hw * .78, hw * .92, np.abs(X)) * gs(Z - (ez - .01), .035) * hm * (Y > cy0 - .05)
    if P.get("ear_size") or P.get("ear_out"):
        root = np.stack([sgn * hw * .86, np.full(n, cy0 + .012), np.full(n, ez - .012)], 1)
        out += (W - root) * (P.get("ear_size", 0)) * ea[:, None]; out[:, 0] += sgn * P.get("ear_out", 0) * ea
    # write back
    d = (out - W) * hm[:, None]
    new = (W + d - t0) @ np.linalg.inv(R).T
    if sk:
        for kb in sk.key_blocks: kb.value = 0
        sk.key_blocks[0].data.foreach_set("co", new.astype(np.float32).ravel())
    me.vertices.foreach_set("co", new.astype(np.float32).ravel()); me.update()
    bpy.context.view_layer.update()


def tone(o):
    """Legacy multiplier tone (used when `skin` is a legacy word and no target mapping is wanted)."""
    s = o.get("skin", "default")
    k = float(o.get("skin_k", 1.0))
    t = TONES.get(s) or tuple(M.hexc(s))
    base = TONES["default"]
    return [base[i] + (t[i] - base[i]) * k for i in range(3)]


def _img(path, size, nonc=True):
    im = bpy.data.images.load(path); im.colorspace_settings.name = "Non-Color"
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    bpy.data.images.remove(im)
    while a.shape[0] > size: a = (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4
    return a


def save_png(path, a):
    h, w = a.shape[:2]; im = bpy.data.images.new(os.path.basename(path), w, h, alpha=True); im.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32); px[..., :a.shape[2]] = np.clip(a, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)


PAINTERS = []       # functions (c, o, head_rgb, body_rgb) -> None, edit the arrays in place; slots/face_paint.py registers the full set


def prepare_skin(c, o):
    d = os.path.join(core.AV, c.avatar); files = os.listdir(d)
    def find(sub):
        m = [f for f in files if f.endswith(".tga") and sub in f]; return os.path.join(d, m[0]) if m else None
    out = os.path.join(core.ROOT, "next", "game", "assets", "heroes", "tex"); os.makedirs(out, exist_ok=True)
    hc = find("head_color"); hn = find("head_normal"); bc = find("body_color")
    head = _img(hc, 1024)[..., :3]; body = _img(bc, 512)[..., :3]
    c.shared["skin_baked"] = False
    for f in PAINTERS: f(c, o, head, body)
    save_png(f"{out}/{c.id}_head_col.png", head); save_png(f"{out}/{c.id}_body_col.png", body)
    if hn: save_png(f"{out}/{c.id}_head_nrm.png", _img(hn, 1024)[..., :3])
    else: save_png(f"{out}/{c.id}_head_nrm.png", np.broadcast_to(np.array([.5, .5, 1.], np.float32), (4, 4, 3)).copy())
    # tone is baked into the maps by face_paint (with eyes, teeth and lips protected); otherwise the shader tint carries it
    t = (1.0, 1.0, 1.0) if c.shared.get("skin_baked") else tone(o)
    descs = M.skin_descriptor(c.id, tint=t)
    descs["skin"]["nrm"] = descs["face"]["nrm"]
    return descs


@style("face", "default", default=True, doc="Skin maps of the chosen Rocketbox avatar with structure, tone, expression and painting (see the module docstring).",
       options={"expression": "calm stern rage smile pain haughty sneer grin smirk sad surprised bored determined worried", "shape": "oval round square long narrow heart gaunt lean broad heavy",
                "jaw": "square heavy strong angular narrow sharp pointed jowls weak", "eyes": "narrow wide large small upturned phoenix deep_set hooded", "brows": "thick thin upswept straight arched",
                "nose": "big small hawk broken flat", "mouth": "small wide full thin", "cheeks": "gaunt full", "ears": "big", "age": "20..80", "skin": "word or #hex target colour", "weathered": "bool|0..1",
                "scar": "{at, kind, color}", "war_paint": "{style, color}", "marks": "[{type, at, color, size}]", "eye_color": "hex", "eye_patch": "{side, color, cord}", "makeup": "{...}"})
def face_default(c, o):
    d = prepare_skin(c, o)
    c.mats["face"] = d["face"]; c.mats["skin"] = d["skin"]; c.slot_of["face"] = c.slot_of["skin"] = "face"
    from . import face_paint
    face_paint.build_geometry(c, o)
