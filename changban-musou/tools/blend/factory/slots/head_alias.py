"""Free-word resolver for hair and beard styles.  The hero authors wrote style names in their own words (`topknot_crown_long_loose`, `thin_moustache_chin_tuft`,
`curly_big_topknot_wild_to_shoulders` ...).  `slots.ALIAS['hair']` and `['beard']` are dictionaries that match a name by its tokens, so any such phrase builds
the closest canonical style; the options the author wrote next to the style always win over the defaults derived here.  Canonical names (and anything
registered with `slots.alias`) are matched first.  Rules: `hair_rules` and `beard_rules` below (first match wins).
"""
import re
from . import ALIAS, REG, load_all


def _toks(s):
    return [t for t in re.split(r"[ _\-,]+", str(s).lower()) if t]


LEN_WORDS = ("shoulder", "shoulders", "chest", "waist", "hip", "knee", "nape", "back")


def hair_rules(st):
    t = _toks(st); T = set(t); o = {}
    if "mid" in T and "back" in T: o["length"] = "mid_back"
    for w in ("waist", "hip", "chest", "shoulder", "shoulders", "knee"):
        if w in T: o["length"] = w
    if T & {"bald", "shaven", "none", "hairless"}: return "none", {}
    if "shaved" in T or "shave" in T: return ("shaved_braids", dict(o, count=2)) if (T & {"braid", "braids"}) or "qiang" in T or "xiongnu" in T else ("none", {})
    if "snake" in T or "spiral" in T: return "snake_bun", dict(o, fall=o.get("length", "waist"))
    if "buns" in T or ("twin" in T and "bun" in T) or ("double" in T and ("bun" in T or "buns" in T)):
        return "twin_buns", dict(o, pos="high" if "high" in T else ("low" if ("low" in T or "double" in T) else "mid"), **({"side_locks": True} if "side" in T else {}))
    if "fallen" in T or ("low" in T and "bun" in T) or "horse" in T: return "low_bun", dict(o, side="none" if "centre" in T or "center" in T else "right", fall=o.get("length", "mid_back"))
    if "bun" in T or "chignon" in T or "court" in T: return "court_bun", dict(o, fall=o.get("length", None) or "mid_back")
    if T & {"braid", "braids", "plait", "plaits"}:
        n = 2 if ("twin" in T or "two" in T or "braids" in T) else 3 if "three" in T else 1
        return "braids", dict(o, count=n, front=("chest" in T) or n == 2)
    if "ponytail" in T or "tail" in T and "topknot" not in T and "knot" not in T:
        return "ponytail", dict(o, pos="high" if "high" in T else ("low" if "low" in T else "mid"), flame_tips=("flame" in T) or None, side_locks=2 if ("side" in T and "locks" in T) else None)
    if "messy" in T: return "messy_knot", o
    if T & {"curly", "wild", "mane", "shaggy", "matted"}: return "mane", dict(o, **({"length": "shoulder"} if "shoulders" in T else {}))
    if "topknot" in T or "knot" in T or "guan" in T:
        if ("long" in T and "loose" in T) or "loose" in T: return "long_loose", dict(o, topknot=True, crown=("crown" in T) or None)
        if "scholar" in T: return "hair_sticks", dict(o, count=2)
        d = dict(o)
        if "crown" in T: d["crown"] = True
        if "tail" in T: d["tail"] = o.get("length") or .5
        if "small" in T or "short" in T or "cropped" in T or "stubby" in T: d.update(knot_h=.045, knot_r=.022)
        if "tall" in T or "high" in T: d.update(knot_h=.085)
        d.pop("length", None)
        return "topknot", d
    if "loose" in T or "long" in T or "flowing" in T: return "long_loose", o
    if T & {"bangs", "fringe", "bob"}: return "bangs", dict(o, length=o.get("length", .2))
    if "swept" in T or "sweep" in T: return "side_swept", o
    if "stubble" in T or "bristle" in T: return "bristle", {}
    if T & {"crop", "cropped", "short", "crew", "cap"}: return "crop", {}
    return None


def beard_rules(st):
    t = _toks(st); T = set(t); o = {}
    if T & {"none", "clean", "shaven", "false"}: return "none", {}
    mo = None
    if T & {"moustache", "mustache", "moustaches"}:
        mo = "thin" if (T & {"thin", "short", "fine", "pencil"}) else "thick" if (T & {"thick", "full", "heavy", "bushy"}) else "drooping" if "drooping" in T else "thin"
        if T & {"handlebar"}: mo = "handlebar"
        if T & {"fu", "manchu"}: mo = "fu_manchu"
        if "upturned" in T: mo = "upturned"
    for w, v in (("mid", None), ("chest", "chest"), ("belt", "belt"), ("waist", "waist"), ("collar", "collar"), ("collarbone", "collar")):
        if w in T and v: o["length"] = v
    if "mid" in T and "chest" in T: o["length"] = "mid_chest"
    if "stubble" in T: return "stubble", dict(moustache=mo) if mo else {}
    if T & {"goatee", "tuft", "chin"} and not (T & {"full", "square"}): return ("thin_goatee" if ("thin" in T and "goatee" in T) else "goatee"), dict(o, moustache=mo)
    if T & {"tiger", "whiskers", "whisker"}: return "tiger", dict(o, moustache=mo or "bushy")
    if "forked" in T or "fork" in T: return "forked", dict(o, moustache=mo)
    if "braided" in T: return "braided", dict(o, moustache=mo)
    if "three" in T: return "three_tufts", dict(o, moustache=mo or "thin")
    if "patchy" in T or "sparse" in T: return "patchy_old", dict(o, moustache=mo)
    if "sideburns" in T or "chops" in T: return "sideburns", dict(o, moustache=mo)
    if "strap" in T: return "chin_strap", dict(o, moustache=mo)
    if T & {"flowing", "long", "silky"}: return "long_flowing", dict(o, moustache=mo or "drooping")
    if T & {"bristle", "coarse", "stiff"}: return "short_bristle", dict(o, moustache=mo)
    if "curly" in T: return "trimmed", dict(o, texture="curly", moustache=mo or "thick")
    if T & {"full", "square"}: return "full_square", dict(o, moustache=mo or "thick")
    if mo and "beard" not in T: return "moustache", {"kind": mo}
    if T & {"trimmed", "fine", "neat", "short", "tidy", "jaw"}: return "trimmed", dict(o, moustache=mo)
    return None


class Fuzzy(dict):
    """ALIAS table that also resolves free words through `rule`.  Explicit entries (slots.alias) win."""
    def __init__(self, slot, rule):
        super().__init__(); self.slot = slot; self.rule = rule

    def _resolve(self, k):
        if not isinstance(k, str) or k in REG.get(self.slot, {}): return None
        r = self.rule(k)
        if r is None: return None
        st, opts = r
        if st not in REG.get(self.slot, {}): return None
        return dict({a: b for a, b in opts.items() if b is not None}, style=st)

    def __contains__(self, k):
        return dict.__contains__(self, k) or self._resolve(k) is not None

    def __getitem__(self, k):
        return dict.__getitem__(self, k) if dict.__contains__(self, k) else self._resolve(k)

    def get(self, k, d=None):
        return self[k] if k in self else d


for _slot, _rule in (("hair", hair_rules), ("beard", beard_rules)):
    old = ALIAS.get(_slot, {})
    f = Fuzzy(_slot, _rule); f.update(old); ALIAS[_slot] = f
