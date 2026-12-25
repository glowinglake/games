"""Weapon material roles.  Pure python (uses factory.materials only).

A weapon mesh has one surface per ROLE (surface name = role name).  A role maps to a material descriptor built from a
factory preset.  `model.colors` {role: "#rrggbb"} retints a role, `model.materials` {role: {...}} overrides any key of the
descriptor (and "preset": "<preset>" swaps the base preset).  Weapon roles keep `dirt` low: the char shader uses the vertex
height for mud, and a weapon sits near y = 0, so a high `dirt` would turn the whole weapon brown.
"""
from .. import materials as M

# role -> (builder(tint_or_None) -> descriptor, multiplier applied to a user tint)
def _metal(preset, tint0, mul, **kw):
    def f(t):
        d = M.make(preset, tint=t if t else tint0, **kw)
        if t: d["tint"] = [x * mul for x in d["tint"]]
        return d
    return f


def _plain(preset, tint0, **kw):
    return lambda t: M.make(preset, tint=t if t else tint0, **kw)


def _wood_kw(**kw):
    base = dict(dirt=0.05, uv=[2, 12])
    base.update(kw); return base


ROLES = {
    "blade":   _metal("blade", None, 1.55, dirt=0.0, uv_mul=2.0),
    "steel":   _metal("steel", "#8d96a4", 1.4, dirt=0.05, uv_mul=3.0),
    "iron":    _metal("steel", "#767c86", 1.2, dirt=0.08, rough=0.8, uv_mul=3.0),
    "trim":    _metal("trim", None, 1.65, dirt=0.06, rough=0.6),
    "bronze":  _metal("bronze", None, 1.0, dirt=0.08),
    "silver":  _metal("mirror", "#bfc6d2", 1.2, dirt=0.03),
    "wood":    _plain("wood", "#c48a58", **_wood_kw()),
    "lacquer": _plain("wood", "#5a0f0a", **_wood_kw(rough=0.34, nrm_depth=0.35, dirt=0.02)),
    "bamboo":  _plain("wood", "#c0a85a", **_wood_kw(rough=0.5)),
    "wrap":    _plain("cord", "#1c3f7a", dirt=0.04),
    "leather": _plain("leather", "#6a4630", dirt=0.05),
    "cloth":   _plain("silk", "#b01c14", cloth=1.0, sway=0.55, dirt=0.03),
    "cloth_trim": _plain("silk", "#e0b44a", cloth=1.0, sway=0.55, dirt=0.03),
    "tassel":  _plain("tassel", None, dirt=0.0),
    "jade":    _plain("steel", "#7fd9a6", gray=1.0, metal=0.0, rough=0.22, nrm_depth=0.05, dirt=0.0, uv=[3, 3]),
    "bone":    _plain("linen", "#e4dcc2", gray=1.0, metal=0.0, rough=0.7, dirt=0.05, uv=[8, 8]),
    "horn":    _plain("leather", "#2a2018", metal=0.0, rough=0.45, dirt=0.03, uv=[4, 8]),
    "feather": _plain("linen", "#f4f2ec", gray=1.0, metal=0.0, rough=0.92, dirt=0.02, uv=[10, 10], cloth=1.0),
    "feather_dark": _plain("linen", "#1d1d22", gray=1.0, metal=0.0, rough=0.92, dirt=0.02, uv=[10, 10], cloth=1.0),
    "glow":    _plain("steel", "#6fc4ff", gray=1.0, metal=0.0, rough=0.3, dirt=0.0, uv=[3, 3], emission=[0.43, 0.77, 1.0, 0.0]),
    "gem":     _plain("steel", "#e03030", gray=1.0, metal=0.0, rough=0.12, dirt=0.0, uv=[3, 3], emission=[0.88, 0.19, 0.19, 0.0]),
    "string":  _plain("cord", "#d8cfb4", dirt=0.02),
    "hair":    _plain("tassel", "#d8d4c8", dirt=0.0),
}

TIER_ROLE_DEFAULT = {"blade": "tint", "glow": "glow", "gem": "glow"}
ALIASES = {"gold": "trim"}


def descriptor(role, colors=None, over=None):
    """Material descriptor for a role. colors: model.colors, over: model.materials[role]."""
    colors = colors or {}
    over = dict(over or {})
    tint = colors.get(role)
    preset = over.pop("preset", None)
    if preset:
        t_over = over.pop("tint", None)
        d = ROLES[preset](tint if tint else t_over) if preset in ROLES else M.make(preset, tint=tint if tint else t_over)
    else:
        d = ROLES[role](tint)
        if "tint" in over:
            t = over.pop("tint"); d["tint"] = M.hexc(t) if isinstance(t, str) else [float(x) for x in t]
    for k, v in over.items():
        if k == "rough": d["rough_mul"] = v
        elif k == "metal": d["metal_mul"] = v
        elif k == "tex": d.update(M.TEXSETS[v])
        else: d[k] = v
    return d
