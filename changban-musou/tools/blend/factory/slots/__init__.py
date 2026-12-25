"""Slot registry.  Every slot module registers styles:

    from . import style
    @style("torso", "scale_cuirass", doc="...", options={"color": "plate tint (hex)", ...})
    def scale_cuirass(c, o): ...        # c = core.Ctx, o = normalised option dict (appearance.torso)

`build_slot(c, slot, o)` looks the style up; unknown styles print a warning and use the slot's default (first registered).
`docs()` returns the whole registry for the documentation generator (tools/blend/gen_docs.py).
"""
import importlib

REG = {}        # slot -> {style: (fn, doc, options)}
ORDER = ["body", "face", "hair", "beard", "legs", "torso", "skirt", "shoulders", "arms", "cloak", "headgear", "extras"]
ALIASES = {"helmet": "headgear", "head": "headgear", "headwear": "headgear", "hat": "headgear", "armor": "torso", "armour": "torso", "pauldrons": "shoulders", "cape": "cloak"}
MODULES = ["body", "face", "face_paint", "hair", "hair_styles", "beard", "head_alias", "legs", "torso", "skirt", "shoulders", "arms", "cloak", "headgear", "headgear_helmets", "headgear_hats", "headgear_women", "headgear_alias", "extras",
           "cloak_mantle", "cloak_robes", "extras_wear", "extras_cloth", "extras_back", "cloak_alias", "extras_alias", "torso_armor", "torso_cloth", "limbs_shoulders", "limbs_arms", "limbs_skirt", "limbs_legs", "limbs_alias", "female_dress", "female_shoes"]   # append your extra modules here   (cloak_lib / extras_lib are helpers, not slot modules)


def style(slot, name, doc="", options=None, default=False):
    def deco(fn):
        REG.setdefault(slot, {})[name] = (fn, doc, options or {})
        if default: REG[slot]["_default"] = name
        return fn
    return deco


ALIAS = {}      # slot -> {free-form name: {"style": canonical, **default options}}   (names invented by hero authors in the briefs)


INFER = {}      # fix(limbs): slot -> fn(options) -> style name.  Used when a hero author wrote options but no style (e.g. {"right": {...}, "left": {...}} or {"vambraces": ...})


def alias(slot, name, style, **opts):
    """Registers a synonym: appearance.<slot>.style == name is built as `style` with `opts` as defaults (the author's own options win)."""
    ALIAS.setdefault(slot, {})[name] = dict(opts, style=style)


def load_all():
    for m in MODULES:
        try:
            importlib.import_module(f"{__name__}.{m}")
        except ModuleNotFoundError as e:
            if e.name != f"{__name__}.{m}": raise


def lookup(slot, st):
    reg = REG.get(slot, {})
    if st in reg and st != "_default": return st
    return None


def build_slot(c, slot, o):
    reg = REG.get(slot)
    if not reg: print("WARN no slot module for", slot); return
    st = o.get("style") if o else None
    if o is None: return
    if st is None and slot in INFER:                                      # fix(limbs): style inferred from the author's free-form options
        try: st = INFER[slot](o)
        except Exception as e: print("WARN infer", slot, e)
    if st in ALIAS.get(slot, {}):
        a = ALIAS[slot][st]; o = dict(a, **{k: v for k, v in o.items() if k != "style"}); st = a["style"]
    if st not in reg or st == "_default":
        dflt = reg.get("_default") or next(k for k in reg if k != "_default")
        if st is not None: print(f"WARN {slot}: unknown style '{st}', using '{dflt}' (known: {', '.join(k for k in reg if k != '_default')})")
        st = dflt
    c.cur_slot = slot
    snap = c.snapshot()
    try:
        reg[st][0](c, o)
    except Exception as e:          # never lose the whole hero because of one option: retry with colors only, then skip the slot
        import traceback; traceback.print_exc()
        print(f"WARN {slot}/{st}: failed with the given options ({type(e).__name__}: {e}); retrying with the style defaults and colors only")
        c.restore(snap)
        keep = {k: v for k, v in o.items() if k == "style" or (isinstance(v, str) and v.startswith("#"))}
        try:
            reg[st][0](c, keep)
        except Exception as e2:
            traceback.print_exc(); c.restore(snap)
            print(f"WARN {slot}/{st}: skipped ({type(e2).__name__}: {e2})")
