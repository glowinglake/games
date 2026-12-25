#!/usr/bin/env python3
"""validate_data.py: strict validator for the JSON content of the game (no engine needed).

    python3 tools/check/validate_data.py [root] [--json] [-v] [--strict-assets] [--partial]
                                         [--only index,heroes,weapons,campaigns,cross,unique,balance]
                                         [--hero ID ...] [--campaign ID ...] [--files PATH ...] [--no-warn] [--fail-on-warning]

`root` is the Godot project folder (default `next/game`); data lives in `<root>/data`, assets in `<root>/assets`.
Exit code 1 when there is at least one error. `--partial` does not demand 10 heroes per kingdom and 10 campaigns (use it while
the authors are still writing); `--hero zhao_yun` shows only the diagnostics of that hero's files (all checks still run).
As a library:

    import validate_data
    diags = validate_data.validate("next/game")          # list[Diag]; Diag.file / .path / .severity / .code / .msg

Severity: error = the engine would misbehave or the contract is broken; warning = unusual, unknown to the engine, or a design smell.
A crash inside a check is reported as one error with code `internal` (set VD_DEBUG=1 to get the traceback instead).

What is checked (contract: docs/ARCHITECTURE.md sections 4-6, docs/INTERFACES.md, docs/MAP_KIT.md, docs/factory/POSE.md, docs/reports/director.md):
  1. schemas, ranges, closed lists     heroes, weapons, campaigns, index.json; moves, hits, keys, ik, fx, sfx, projectiles, events, objectives
  2. cross references                  hero <-> weapon <-> index <-> campaigns, assets, sound keys, music, sky, brief documents
  3. uniqueness of heroes              pose keys (exact copy = error), timings, effect lists, appearance, palette, names
  4. combo graph of every hero         reachability from L1/H1/JL/JH/DA/MU/MF (charge moves count), dead references, longest chain
  5. balance                           damage rules of the contract, dps / reach / finisher outliers (needs 8 heroes), weapon tiers
  6. campaign logic and reachability   objectives (types, targets, cycles, timers), events (triggers that can never fire), officers, bases,
                                       and a flood fill over walls, water, mounds and gates (gates that no event opens stay closed)
  7. assets                            res:// paths, textures, weapon meshes, hero meshes, portraits, sky files

Where the truth lives:
  - Director types and action params are read from scripts/battle/director.gd (a type or param that it does not read is reported);
  - closed lists of fx types and sound keys come from docs/FX_CATALOG.md and docs/SOUND_KEYS.md, themes from assets/world/themes.json,
    skies from assets/world/hdri, hero and campaign briefs from docs/HEROES.md and docs/CAMPAIGNS.md (differences are warnings);
  - a data key that the engine scripts never mention is a warning ("unknown key"); owners can extend any closed list without code
    changes in tools/check/data/closed_lists.json: {"list_name": ["extra", "values"]} (see DEFAULT_LISTS for the names).
A value outside a closed list is a warning (the lists grow); a wrong type, a missing required key or an impossible number is an error.
Repeated warnings of one kind in one file are merged into one line with the count.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_ROOT = os.path.join(PROJECT, "next", "game")

# --------------------------------------------------------------------------------------------------------------------
# Diagnostics
# --------------------------------------------------------------------------------------------------------------------


class Diag:
    __slots__ = ("file", "path", "severity", "code", "msg")

    def __init__(self, file, path, severity, code, msg):
        self.file = file
        self.path = path
        self.severity = severity
        self.code = code
        self.msg = msg

    def to_dict(self):
        return {"file": self.file, "path": self.path, "severity": self.severity, "code": self.code, "msg": self.msg}

    def __repr__(self):
        return "Diag(%s %s %s %s: %s)" % (self.file, self.path or "-", self.severity, self.code, self.msg)

    def key(self):
        return (self.file, self.path, self.severity, self.code, self.msg)


# --------------------------------------------------------------------------------------------------------------------
# Closed lists (defaults; docs and closed_lists.json extend them)
# --------------------------------------------------------------------------------------------------------------------

DEFAULT_LISTS = {
    "kingdoms": ["wei", "shu", "wu"],
    "index_groups": ["shu", "wei", "wu", "other"],
    "genders": ["m", "f"],
    "stances": ["one", "two", "dual", "bow", "fist", "fan", "caster"],
    "grips": ["one", "two", "dual", "bow", "fist", "fan", "staff"],
    "elements": ["none", "fire", "ice", "lightning", "wind", "water", "poison", "light", "dark"],
    "statuses": ["", "none", "burn", "freeze", "shock", "poison", "slow"],
    "skills": ["none", "fire", "ice", "lightning", "wind", "poison", "lifesteal", "musou_gain", "attack_speed", "range",
               "guard_break", "armor", "critical_ko", "wave_on_h4", "heal_on_ko"],
    "hit_shapes": ["arc", "circle", "line", "ring", "cone_far"],
    "proj_kinds": ["arrow", "wave", "fireball", "tornado", "bolt", "orb", "talisman", "blade", "ice", "water", "petals",
                   "dart", "meteor", "spear", "boomerang"],
    "joints3": ["spine", "head", "ua_r", "la_r", "ua_l", "la_l", "ul_r", "ll_r", "ul_l", "ll_l", "sword", "sword_l",
                "hand_r", "hand_l", "pelvis_rot", "toe_l", "toe_r"],
    "joints1": ["pull"],
    "ik3": ["grip_r", "grip_l", "aim", "pole_r", "pole_l", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r"],
    "ik1": ["reach"],
    "trail_styles": ["blade", "heavy", "musou", "ink", "flame", "ice", "lightning", "petals", "water", "wind", "dragon",
                     "dark", "poison", "light", "spirit"],
    "engine_fx": ["trail", "sweep", "slam", "musou_burst"],
    "fx_anchors": ["root", "feet", "chest", "head", "hand_r", "hand_l", "tip", "base", "target"],
    "fx_dirs": ["forward", "back", "left", "right", "up", "down"],
    "palette_keys": ["main", "accent", "metal", "trim", "fx", "fx2"],
    "color_names": ["fire", "ice", "lightning", "wind", "water", "poison", "light", "dark", "gold", "jade", "ink", "earth",
                    "white", "red", "blue", "green", "purple", "pink", "none"],
    "ai_kinds": ["duelist", "charger", "guardian", "ranger", "tactician", "coward"],
    "difficulties": ["easy", "normal", "hard", "nightmare"],
    "themes": ["plains", "fortress", "river_night", "forest_fire", "mountain", "snow", "castle_town", "marsh", "canyon",
               "autumn_plateau"],
    "weather": ["clear", "rain", "snow", "ash", "leaves", "embers", "fog"],
    "times": ["dawn", "morning", "noon", "afternoon", "dusk", "night"],
    "terrain_types": ["hills", "ridge", "cliffs", "mound", "sea"],
    "sides": ["n", "s", "e", "w", "all"],
    "water_kinds": ["river", "lake", "marsh", "sea"],
    "wall_styles": ["rammed", "brick", "stone", "palisade", "fence", "ruin"],
    "gate_kinds": ["great", "town", "small", "postern"],
    "fire_kinds": ["camp", "burn", "torch"],
    "landmark_types": ["hall", "palace", "house", "house_big", "shop", "shrine", "pagoda", "paifang", "altar", "stone_lion",
                       "stele", "well", "stall", "gate_tower", "watchtower", "beacon", "corner_tower", "bridge_stone",
                       "bridge_wood", "boat_bridge", "warship", "warship_small", "boat", "pier", "siege_ladder", "catapult",
                       "ram", "siege_tower", "camp", "tent", "tent_big", "tent_round", "barricade", "cart", "wagon",
                       "haystack", "wreck"],
    "bridge_types": ["bridge_stone", "bridge_wood", "boat_bridge", "pier"],
    "prop_types": ["scatter", "pine", "pine_snow", "fir", "cypress", "broadleaf", "maple", "willow", "bamboo", "dead",
                   "burnt", "boulder", "rock_cluster", "rock_spire", "bush", "crops", "reeds", "stump", "log", "barrel",
                   "crate", "lantern_post", "brazier", "banner_pole", "arrows", "spears", "shields", "corpses_pile",
                   "tent", "tent_big", "tent_round", "cart", "wagon", "haystack", "barricade", "wreck", "camp"],
    "objective_types": ["defeat", "capture", "reach", "survive", "protect", "kos", "escort", "defend_base"],
    "lose_types": ["player_dead", "timer", "ally_dead", "base_lost"],
    "when_types": ["start", "time", "objective", "officer_dead", "base_captured", "enter", "kos", "hp_below"],
    "do_types": ["say", "message", "spawn_officer", "spawn_wave", "open_gate", "weather", "music", "objective_add",
                 "fire_attack", "morale", "camera", "retreat", "timer", "order", "ally_order"],
    "message_kinds": ["info", "good", "warn", "bad", "loot"],
    "wave_orders": ["hunt", "advance", "base", "hold"],
    "team_orders": ["hunt", "advance", "hold", "retreat", "base"],
    "ally_orders": ["follow", "goto", "hold"],
    "base_owners": ["enemy", "player", "ally", "neutral", "0", "1", "-1"],
    "base_styles": ["flag", "camp", "gate"],
    "teams": ["enemy", "player", "ally", "0", "1"],
    "arrive": ["start", "event"],
    "soldier_mix": ["spear", "sword", "archer", "captain"],
    "move_extra_ids": [],
    "musou_flavors": ["blade", "earth", "fire", "ice", "lightning", "wind", "water", "light", "dark", "poison"],
    # filled from the docs when they exist; the defaults keep the check useful when a doc is missing
    "fx_types": [],
    "sfx_keys": [],
    "music_tracks": ["title", "menu", "hero_select", "briefing", "boss", "victory", "results", "defeat", "motif_wei",
                     "motif_shu", "motif_wu", "stinger_musou", "stinger_officer", "stinger_base"]
                    + ["battle_%02d" % i for i in range(1, 11)],
    "ambience": ["amb_plains", "amb_fortress", "amb_river_night", "amb_forest_fire", "amb_mountain", "amb_snow",
                 "amb_castle_town", "amb_marsh", "amb_canyon", "amb_plateau", "amb_battle_far", "amb_rain", "amb_night",
                 "amb_fire_roar", "amb_crowd_far"],
    "skies": [],
}

NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
REQUIRED_LIGHT = ["L1", "L2", "L3", "L4", "L5"]
REQUIRED_HEAVY = ["H1", "H2", "H3", "H4", "H5"]
REQUIRED_SPECIAL = ["JL", "JH", "DA", "MU", "MF"]
REQUIRED_MOVES = REQUIRED_LIGHT + REQUIRED_HEAVY + REQUIRED_SPECIAL
MOVE_ID_RE = re.compile(r"^(L[1-6]|H[1-6])$")
ENTRY_MOVES = ["L1", "H1", "JL", "JH", "DA", "MU", "MF"]
STANCE_GRIP = {"one": ["one"], "two": ["two"], "dual": ["dual"], "bow": ["bow"], "fist": ["fist"], "fan": ["fan"],
               "caster": ["staff", "fan", "one", "two"]}

# Value ranges: (hard_lo, soft_lo, soft_hi, hard_hi). Outside hard = error, outside soft = warning.
RANGES_OTHER = {    # enemy-only officers and bosses: slower, tougher, wider
    "hp": (50, 80, 600, 1500), "atk": (0.5, 0.8, 2.2, 4.0), "def": (0.5, 0.8, 2.2, 4.0), "speed": (3.0, 4.0, 8.5, 11.0),
    "musou": (0.3, 0.6, 2.0, 4.0),
}
RANGES = {
    "hp": (50, 80, 160, 400),
    "atk": (0.5, 0.8, 1.35, 2.5),
    "def": (0.5, 0.8, 1.35, 2.5),
    "speed": (4.5, 5.8, 7.8, 10.0),
    "musou": (0.4, 0.7, 1.5, 3.0),
    "difficulty": (1, 1, 5, 10),
    "height": (0.7, 0.85, 1.2, 1.5),
    "radius": (0.2, 0.3, 0.9, 1.4),
}


def _read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def director_lists(root):
    """Types that scripts/battle/director.gd really handles, read from its source (empty dict when the file is absent)."""
    path = os.path.join(root, "scripts", "battle", "director.gd")
    if not os.path.isfile(path):
        return {}
    try:
        text = _read_text(path)
    except OSError:
        return {}

    def body(fn):
        m = re.search(r"^func %s\(.*?(?=^func |\Z)" % re.escape(fn), text, re.M | re.S)
        return m.group(0) if m else ""

    def strings(fn, var):
        return sorted(set(re.findall(r'\b%s == "([a-z_]+)"' % var, body(fn))))

    out = {
        "do_types": strings("_do", "t"),
        "objective_types": strings("_eval_objective", "t"),
        "lose_types": strings("_build_lose", "t"),
        "when_types": sorted(set(strings("_poll_events", "wt")) | set(strings("_when_matches", "kind"))),
    }
    return {k: v for k, v in out.items() if v}


def director_action_params(root):
    """{action type: set of params the Director reads} from scripts/battle/director.gd (empty when the file is absent)."""
    path = os.path.join(root, "scripts", "battle", "director.gd")
    if not os.path.isfile(path):
        return {}
    try:
        text = _read_text(path)
    except OSError:
        return {}

    def func_body(fn):
        m = re.search(r"^func %s\(.*?(?=^func |\Z)" % re.escape(fn), text, re.M | re.S)
        return m.group(0) if m else ""

    def reads(src, var="a"):
        out = set(re.findall(r'\b%s\.get\("(\w+)"' % var, src))
        out |= set(re.findall(r'\b%s\[\"(\w+)\"\]' % var, src))
        out |= set(re.findall(r'\b%s\.has\("(\w+)"\)' % var, src))
        return out

    body = func_body("_do")
    out = {}
    parts = re.split(r'\n\t(?:el)?if t == "(\w+)":\n', body)
    # parts: [head, type1, branch1, type2, branch2, ...]
    for i in range(1, len(parts) - 1, 2):
        t, branch = parts[i], parts[i + 1]
        params = reads(branch)
        for helper in re.findall(r"\b(_do_\w+)\(a\)", branch):
            params |= reads(func_body(helper))
        out[t] = params
    return out


ENGINE_FILES = ("battle/move_set.gd", "battle/fighter.gd", "battle/projectiles.gd", "battle/hit_shape.gd", "battle/battle_core.gd",
                "battle/officer_ai.gd", "battle/director.gd", "core/game_data.gd")


def engine_strings(root):
    """Every quoted identifier in the engine scripts that read the data. A data key that the engine never mentions is probably
    a typo (or an engine request); a key that it mentions is accepted without a warning."""
    out = set()
    for rel in ENGINE_FILES:
        path = os.path.join(root, "scripts", rel)
        if os.path.isfile(path):
            try:
                out.update(re.findall(r'"([a-z_][a-z0-9_]*)"', _read_text(path)))
            except OSError:
                pass
    return out


def _merge_lists(root, docs_dir):
    lists = {k: list(v) for k, v in DEFAULT_LISTS.items()}
    notes = []

    def add(name, values):
        cur = lists.setdefault(name, [])
        seen = set(cur)
        for v in values:
            if v not in seen:
                cur.append(v)
                seen.add(v)

    # docs/FX_CATALOG.md : fx types and presets
    fx = os.path.join(docs_dir, "FX_CATALOG.md")
    if os.path.isfile(fx):
        text = _read_text(fx)
        names = set()
        for seg in re.findall(r"\*\*([^*]+)\*\*", text):
            toks = seg.split()
            if toks and all(re.fullmatch(r"[a-z][a-z0-9_]*", t) for t in toks) and any("_" in t for t in toks):
                names.update(toks)
        for m in re.finditer(r"^\s*(?:-\s+)?`([a-z][a-z0-9_]*)`", text, re.M):
            names.add(m.group(1))
        for tok in re.findall(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`", text):
            names.add(tok)
        for m in re.finditer(r"Old calls as types:(.*)", text):
            names.update(re.findall(r"`([a-z][a-z0-9_]*)`", m.group(1)))
        for m in re.finditer(r"^### 2\.\d.*$", text, re.M):
            pass
        # backticked words in the engine-handled list
        add("fx_types", sorted(names))
        # trail styles written as `style`: `blade heavy ...`
        m = re.search(r"`style`:\s*`([a-z_ ]+)`", text)
        if m:
            add("trail_styles", m.group(1).split())
    else:
        notes.append("docs/FX_CATALOG.md not found: fx types are not checked")
    # docs/SOUND_KEYS.md : sound keys, ambience, music
    sk = os.path.join(docs_dir, "SOUND_KEYS.md")
    if os.path.isfile(sk):
        text = _read_text(sk)
        sec2 = text.split("## 2.", 1)[-1].split("## 3.", 1)[0] if "## 2." in text else text
        keys = set(re.findall(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`", sec2))
        for m in re.finditer(r"^\|\s*`([a-z][a-z0-9_]*)`\s*\|\s*\d+\s*\|", sec2, re.M):
            keys.add(m.group(1))
        # aliases: `swing` -> `swing_lblade_light`
        for m in re.finditer(r"`([a-z][a-z0-9_]*)`\s*->\s*`([a-z][a-z0-9_]*)`", text):
            keys.add(m.group(1))
        add("sfx_keys", sorted(keys))
        sec3 = text.split("## 3. Music track ids", 1)[-1]
        tracks = re.findall(r"^\|\s*`([a-z][a-z0-9_]*)`\s*\|", sec3, re.M)
        add("music_tracks", tracks)
        amb = re.findall(r"^\|\s*`(amb_[a-z0-9_]+)`", text, re.M)
        add("ambience", amb)
    else:
        notes.append("docs/SOUND_KEYS.md not found: sound keys are not checked")
    # world assets
    themes = os.path.join(root, "assets", "world", "themes.json")
    if os.path.isfile(themes):
        try:
            add("themes", list(json.loads(_read_text(themes)).keys()))
        except Exception:
            pass
    hd = os.path.join(root, "assets", "world", "hdri")
    if os.path.isdir(hd):
        add("skies", sorted({os.path.splitext(f)[0].split(".")[0] for f in os.listdir(hd) if f.endswith((".hdr", ".exr"))}))
    # the Director (scripts/battle/director.gd) is the truth for event, action, objective and lose types
    dl = director_lists(root)
    for name, vals in dl.items():
        add(name, vals)
    # owner extensions
    extra = os.path.join(HERE, "data", "closed_lists.json")
    if os.path.isfile(extra):
        try:
            for k, v in json.loads(_read_text(extra)).items():
                if isinstance(v, list):
                    add(k, v)
        except Exception as ex:  # pragma: no cover
            notes.append("closed_lists.json unreadable: %s" % ex)
    return lists, notes


# --------------------------------------------------------------------------------------------------------------------
# Context and helpers
# --------------------------------------------------------------------------------------------------------------------


class SafeSet(set):
    """A set whose `in` never raises on unhashable JSON values (lists, objects): they are simply not members."""

    def __contains__(self, item):
        try:
            return set.__contains__(self, item)
        except TypeError:
            return False


class Ctx:
    def __init__(self, root, strict_assets=False, docs=None, counts=None, n_campaigns=10, expect_all=True):
        self.root = os.path.abspath(root)
        self.data = os.path.join(self.root, "data")
        self.assets = os.path.join(self.root, "assets")
        self.rel_base = os.path.dirname(os.path.dirname(self.root)) if os.path.basename(self.root) == "game" else self.root
        self.docs = docs or os.path.join(os.path.dirname(os.path.dirname(self.root)), "docs")
        if not os.path.isdir(self.docs):
            self.docs = os.path.join(PROJECT, "docs")
        self.strict_assets = strict_assets
        self.counts = counts if counts is not None else {"shu": 10, "wei": 10, "wu": 10}
        self.n_campaigns = n_campaigns
        self.expect_all = expect_all
        self.diags = []
        self._seen = set()
        self.lists, self.notes = _merge_lists(self.root, self.docs)
        self.sets = {k: SafeSet(v) for k, v in self.lists.items()}
        self.action_params = director_action_params(self.root)
        self.engine_strings = engine_strings(self.root)
        self.stats = {}
        self.verbose_lines = []

    def rel(self, path):
        try:
            return os.path.relpath(path, self.rel_base)
        except ValueError:
            return path

    def add(self, file, path, severity, code, msg):
        d = Diag(file, path, severity, code, msg)
        k = d.key()
        if k in self._seen:
            return
        self._seen.add(k)
        self.diags.append(d)


class FV:
    """Diagnostics of one file."""

    def __init__(self, ctx, file):
        self.ctx = ctx
        self.file = file
        self.pending = {}

    def e(self, path, code, msg):
        self.ctx.add(self.file, path, "error", code, msg)

    def w(self, path, code, msg):
        self.ctx.add(self.file, path, "warning", code, msg)

    def agg(self, path, code, key, msg):
        """A warning that repeats in many places of one file: reported once at flush(), with the count and the first path."""
        e = self.pending.get((code, key))
        if e is None:
            self.pending[(code, key)] = [path, msg, 1]
        else:
            e[2] += 1

    def flush(self):
        for (code, key), (path, msg, n) in self.pending.items():
            self.ctx.add(self.file, path, "warning", code, msg + (" (%d places, first here)" % n if n > 1 else ""))
        self.pending = {}


def P(path, key):
    if isinstance(key, int):
        return "%s[%d]" % (path, key)
    return "%s.%s" % (path, key) if path else str(key)


def as_list(v):
    """v when it is a list, else an empty list (JSON of an unexpected shape must not crash a check)."""
    return v if isinstance(v, list) else []


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def tname(x):
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "bool"
    if isinstance(x, int):
        return "int"
    if isinstance(x, float):
        return "float"
    if isinstance(x, str):
        return "string"
    if isinstance(x, list):
        return "array"
    if isinstance(x, dict):
        return "object"
    return type(x).__name__


KIND_OK = {
    "str": lambda v: isinstance(v, str),
    "str+": lambda v: isinstance(v, str) and v.strip() != "",
    "num": is_num,
    "int": is_int,
    "bool": lambda v: isinstance(v, bool),
    "list": lambda v: isinstance(v, list),
    "dict": lambda v: isinstance(v, dict),
    "color": lambda v: isinstance(v, str) and bool(COLOR_RE.match(v)),
    "vec2": lambda v: isinstance(v, list) and len(v) == 2 and all(is_num(a) for a in v),
    "vec3": lambda v: isinstance(v, list) and len(v) == 3 and all(is_num(a) for a in v),
    "id": lambda v: isinstance(v, str) and bool(NAME_RE.match(v)),
}
KIND_NAME = {
    "str": "a string", "str+": "a non-empty string", "num": "a number", "int": "an integer", "bool": "true or false",
    "list": "an array", "dict": "an object", "color": 'a color "#rrggbb"', "vec2": "[x, z]", "vec3": "[x, y, z]",
    "id": "an id (lowercase letters, digits, underscore)",
}


def check_kind(fv, v, kind, path):
    if KIND_OK[kind](v):
        return True
    fv.e(path, "type", "expected %s, found %s%s" % (KIND_NAME[kind], tname(v), (" %r" % (v,)) if not isinstance(v, (list, dict)) and v is not None else ""))
    return False


def want(fv, d, key, kind, path, required=True, collect=None):
    """Fetch d[key] and check the kind. Returns the value, or None when missing or wrong.
    With `collect` (a list) a missing key is appended there instead of reported (the caller reports all at once)."""
    p = P(path, key)
    if not isinstance(d, dict) or key not in d:
        if required:
            if collect is not None:
                collect.append(key)
            else:
                fv.e(p, "missing", "required key %r is absent" % key)
        return None
    v = d[key]
    if v is None:
        if required:
            fv.e(p, "type", "expected %s, found null" % KIND_NAME[kind])
        return None
    return v if check_kind(fv, v, kind, p) else None


def rng(fv, v, path, key, what=None, wide=False):
    """Range check with RANGES[key] (hard_lo, soft_lo, soft_hi, hard_hi); `wide` uses RANGES_OTHER where it has the key."""
    if v is None:
        return
    lo, slo, shi, hi = (RANGES_OTHER if wide and key in RANGES_OTHER else RANGES)[key]
    what = what or key
    if v < lo or v > hi:
        fv.e(path, "range", "%s %s is outside the allowed range %s..%s" % (what, v, lo, hi))
    elif v < slo or v > shi:
        fv.w(path, "range", "%s %s is outside the usual range %s..%s" % (what, v, slo, shi))


def num_range(fv, v, path, lo=None, hi=None, slo=None, shi=None, what="value", code="range"):
    if v is None:
        return
    if (lo is not None and v < lo) or (hi is not None and v > hi):
        fv.e(path, code, "%s %s is outside %s..%s" % (what, v, "-inf" if lo is None else lo, "inf" if hi is None else hi))
    elif (slo is not None and v < slo) or (shi is not None and v > shi):
        fv.w(path, code, "%s %s is outside the usual range %s..%s" % (what, v, slo if slo is not None else "-inf", shi if shi is not None else "inf"))


ENGINE_KNOWN_DICTS = ("hero", "move", "hit", "projectile", "key")


def unknown_keys(fv, d, known, path, what):
    if not isinstance(d, dict):
        return
    engine = fv.ctx.engine_strings if what in ENGINE_KNOWN_DICTS else ()
    for k in d:
        if k not in known and k not in engine:
            fv.agg(P(path, k), "unknown-key", (what, k), "unknown key %r in %s (typo? known: %s)" % (k, what, ", ".join(sorted(known)[:12]) + (" ..." if len(known) > 12 else "")))


def closed(fv, v, listname, path, what, severity="warning"):
    """Warn when a string value is outside a closed list. Empty list = not checked."""
    if not isinstance(v, str):
        return
    s = fv.ctx.sets.get(listname)
    if s and v not in s:
        near = nearest(v, s)
        msg = "%s %r is not in the list %s%s" % (what, v, listname, (" (did you mean %r?)" % near) if near else "")
        (fv.e if severity == "error" else fv.w)(path, "unknown-value", msg)


def nearest(v, candidates):
    best, bd = None, 99
    for c in candidates:
        if abs(len(c) - len(v)) > 3:
            continue
        d = _lev(v, c)
        if d < bd:
            best, bd = c, d
    return best if bd <= max(1, len(v) // 4) else None


def _lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# --------------------------------------------------------------------------------------------------------------------
# Loading JSON (duplicate keys, NaN, encoding)
# --------------------------------------------------------------------------------------------------------------------


def _bad_const(name):
    raise ValueError("JSON constant %s is not allowed" % name)


def load_json(ctx, path):
    """Returns the parsed object or None (a diagnostic was added)."""
    rel = ctx.rel(path)
    fv = FV(ctx, rel)
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as ex:
        fv.e("", "io", "cannot read file: %s" % ex)
        return None
    if raw.startswith(b"\xef\xbb\xbf"):
        fv.w("", "encoding", "file starts with a UTF-8 BOM (Godot's JSON parser rejects it)")
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as ex:
        fv.e("", "encoding", "file is not UTF-8: %s" % ex)
        return None
    dups = []

    def hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                dups.append(k)
            d[k] = v
        return d

    try:
        obj = json.loads(text, object_pairs_hook=hook, parse_constant=_bad_const)
    except json.JSONDecodeError as ex:
        fv.e("", "json", "invalid JSON at line %d column %d: %s" % (ex.lineno, ex.colno, ex.msg))
        return None
    except ValueError as ex:
        fv.e("", "json", str(ex))
        return None
    for k in sorted(set(dups)):
        fv.e("", "duplicate-key", "key %r appears twice in one object (the last one wins in Godot, probably a mistake)" % k)
    return obj


def list_files(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.endswith(".json") and not f.startswith("."))


# --------------------------------------------------------------------------------------------------------------------
# Pose math (same interpolation as docs/factory/POSE.md `PoseMath.joints`)
# --------------------------------------------------------------------------------------------------------------------


def _smooth(f):
    return f * f * (3.0 - 2.0 * f)


def sample_pose(keys, t, base):
    """Returns (joints: {name: [x,y,z] or float}, spin, lift). `keys` must be sorted by t and valid."""
    n = len(keys)
    if n == 0:
        return dict(base), 0.0, 0.0
    if n == 1:
        k = keys[0]
        j = dict(base)
        j.update(k.get("pose", {}))
        return j, float(k.get("spin", 0.0)), float(k.get("lift", 0.0))
    i = 0
    for idx, k in enumerate(keys):
        if k["t"] <= t:
            i = idx
    i = min(i, n - 2)
    a, b = keys[i], keys[i + 1]
    span = b["t"] - a["t"]
    f = 0.0 if span <= 1e-9 else min(1.0, max(0.0, (t - a["t"]) / span))
    fs = _smooth(f)
    pa, pb = a.get("pose", {}), b.get("pose", {})
    out = {}
    for name in set(base) | set(pa) | set(pb):
        va = pa.get(name, base.get(name))
        vb = pb.get(name, base.get(name))
        if va is None or vb is None:
            out[name] = va if vb is None else vb
            continue
        if isinstance(va, list) and isinstance(vb, list) and len(va) == len(vb):
            out[name] = [va[q] + (vb[q] - va[q]) * fs for q in range(len(va))]
        elif is_num(va) and is_num(vb):
            out[name] = va + (vb - va) * fs
        else:
            out[name] = va
    sa, sb = float(a.get("spin", 0.0)), float(b.get("spin", 0.0))
    la, lb = float(a.get("lift", 0.0)), float(b.get("lift", 0.0))
    return out, sa + (sb - sa) * f, la + (lb - la) * fs


def pose_vector(joints, names):
    v = []
    for n in names:
        x = joints.get(n)
        if isinstance(x, list):
            v.extend(float(q) for q in x)
        elif is_num(x):
            v.extend([float(x), 0.0, 0.0])
        else:
            v.extend([0.0, 0.0, 0.0])
    return v


def clean_pose(pose, j3, j1, ik3=(), ik1=()):
    """Only the entries that check_pose accepts (so that sampling never sees bad data); IK entries included."""
    out = {}
    if isinstance(pose, dict):
        for name, v in pose.items():
            if (name in j3 or name in ik3) and KIND_OK["vec3"](v):
                out[name] = [float(q) for q in v]
            elif (name in j1 or name in ik1) and is_num(v):
                out[name] = float(v)
    return out


def clean_ik(ik, ik3, ik1):
    out = {}
    if isinstance(ik, dict):
        for name, v in ik.items():
            if name in ik3 and KIND_OK["vec3"](v):
                out[name] = [float(q) for q in v]
            elif name in ik1 and is_num(v):
                out[name] = float(v)
    return out


IK_FORM = ["grip_r", "grip_l", "aim", "reach", "foot_l", "foot_r"]
WEAPON_JOINTS = {"sword", "sword_l", "hand_r", "hand_l"}


# --------------------------------------------------------------------------------------------------------------------
# Heroes
# --------------------------------------------------------------------------------------------------------------------

HERO_REQ = [("id", "id"), ("name", "str+"), ("name_cn", "str+"), ("courtesy", "str"), ("kingdom", "str+"), ("gender", "str+"),
            ("title", "str+"), ("bio", "str+"), ("quote_start", "str+"), ("quote_win", "str+"), ("quote_defeat", "str+"),
            ("stats", "dict"), ("difficulty", "int"), ("height", "num"), ("appearance", "dict"), ("weapon", "id"),
            ("palette", "dict"), ("stance", "str+"), ("guard_pose", "dict"), ("moves", "dict"), ("element", "str+")]
HERO_OPT = ["run_pose", "idle_pose", "radius", "da_run", "bones", "voice", "portrait", "notes", "tags", "musou_flavor", "guard_counter", "boss", "card_pose", "rage"]
MOVE_KEYS = {"name", "dur", "cancel", "light", "heavy", "lunge", "armor", "turn", "hits", "keys", "fx", "sfx", "projectiles",
             "steer", "loop", "hang", "dive", "end_on_land", "tele", "desc", "notes", "charge", "freeze"}
HIT_KEYS = {"t", "shape", "range", "arc", "offset", "width", "inner", "from", "dmg", "knock", "launch", "stun", "stop",
            "ground", "break", "shake", "punch", "vfx", "element", "status", "unblockable", "sfx", "heavy", "musou", "delay", "mark",
            "trigger_marks"}
HIT_SHAPE_REQ = {"arc": ["range", "arc"], "circle": ["range"], "line": ["range", "width"], "ring": ["range", "inner"],
                 "cone_far": ["from", "range", "arc"]}
PROJ_KEYS = {"t", "kind", "speed", "life", "radius", "count", "spread", "pierce", "dmg", "knock", "launch", "homing", "color",
             "color2", "offset", "yaw", "interval", "status", "element", "stun", "stop", "size", "explode", "fuse"}
APPEARANCE_PARTS = ["body", "face", "hair", "beard", "helmet", "headgear", "torso", "shoulders", "arms", "hands", "skirt", "legs", "cloak",
                    "extras", "materials"]


class HeroInfo:
    def __init__(self, hid, data, file):
        self.id = hid
        self.data = data
        self.file = file
        self.moves = {}      # id -> info dict
        self.ok = True


def check_color_value(fv, v, path, hero_palette=None, ctx_lists=None):
    """fx color: palette key, element/color name, #rrggbb or [r,g,b]."""
    if isinstance(v, str):
        if v.startswith("#"):
            if not COLOR_RE.match(v):
                fv.e(path, "color", "color %r is not #rrggbb" % v)
        else:
            if v not in fv.ctx.sets["palette_keys"] and v not in fv.ctx.sets["color_names"] and v not in fv.ctx.sets["elements"]:
                fv.w(path, "unknown-value", "color %r is neither a palette key, an element/color name, nor #rrggbb" % v)
    elif isinstance(v, list):
        if not (len(v) == 3 and all(is_num(x) for x in v)):
            fv.e(path, "color", "color array must be [r, g, b] numbers")
    else:
        fv.e(path, "type", "color must be a string or [r, g, b], found %s" % tname(v))


def check_pose(fv, pose, path, what="pose"):
    """Joints of a pose. IK entries (grip_r, aim, reach, foot_l ...) are also allowed here: docs/factory/POSE.md merges them with the joints."""
    if not isinstance(pose, dict):
        fv.e(path, "type", "%s must be an object of joints" % what)
        return
    j3, j1 = fv.ctx.sets["joints3"], fv.ctx.sets["joints1"]
    ik3, ik1 = fv.ctx.sets["ik3"], fv.ctx.sets["ik1"]
    ik_part = {k: v for k, v in pose.items() if k in ik3 or k in ik1}
    if ik_part:
        check_ik(fv, ik_part, path)
        pose = {k: v for k, v in pose.items() if k not in ik_part}
    for name, val in pose.items():
        p = P(path, name)
        if name in j3:
            if not KIND_OK["vec3"](val):
                fv.e(p, "type", "joint %r must be [x, y, z] degrees" % name)
                continue
            m = max(abs(q) for q in val)
            hard, soft = (2160, 900) if name in WEAPON_JOINTS else (720, 250)      # a weapon may spin several turns between two keys
            if m > hard:
                fv.e(p, "range", "joint angle %s is beyond %d degrees (radians by mistake?)" % (m, hard))
            elif m > soft:
                fv.w(p, "range", "joint angle %s is very large" % m)
        elif name in j1:
            if not is_num(val):
                fv.e(p, "type", "joint %r must be a number" % name)
            else:
                num_range(fv, val, p, -1, 2, 0, 1.1, what=name)
        else:
            near = nearest(name, list(j3) + list(j1) + list(ik3) + list(ik1))
            fv.e(p, "unknown-joint", "unknown joint %r%s (joints: %s; ik: %s)" % (name, (", did you mean %r?" % near) if near else "", " ".join(sorted(j3 | j1)), " ".join(sorted(ik3 | ik1))))


def check_ik(fv, ik, path):
    if not isinstance(ik, dict):
        fv.e(path, "type", "ik must be an object")
        return
    ik3, ik1 = fv.ctx.sets["ik3"], fv.ctx.sets["ik1"]
    for name, val in ik.items():
        p = P(path, name)
        if name in ik3:
            if not KIND_OK["vec3"](val):
                fv.e(p, "type", "ik %r must be [x, y, z]" % name)
            elif name == "aim":
                ln = math.sqrt(sum(q * q for q in val))
                if ln < 1e-6:
                    fv.e(p, "range", "aim must not be the zero vector")
                elif abs(ln - 1.0) > 0.2:
                    fv.w(p, "range", "aim should be a unit vector (length %.2f)" % ln)
            elif max(abs(q) for q in val) > 8 and not name.startswith("foot_rot"):
                fv.w(p, "range", "ik position %s is more than 8 m from the root" % val)
        elif name in ik1:
            if not is_num(val):
                fv.e(p, "type", "ik %r must be a number" % name)
            else:
                num_range(fv, val, p, -2.5, 2.5, what=name)
        else:
            fv.e(p, "unknown-joint", "unknown ik entry %r (known: %s)" % (name, " ".join(sorted(ik3 | ik1))))


def check_fx_list(fv, fx, path, dur, hero_gender=None):
    ctx = fv.ctx
    if not isinstance(fx, list):
        fv.e(path, "type", "fx must be an array")
        return []
    sig = []
    for i, e in enumerate(fx):
        p = P(path, i)
        if not isinstance(e, dict):
            fv.e(p, "type", "fx entry must be an object")
            continue
        t = want(fv, e, "t", "num", p)
        if t is not None:
            if t < 0:
                fv.e(P(p, "t"), "range", "fx time %s is negative" % t)
            elif dur is not None and t > dur + 0.5:
                fv.w(P(p, "t"), "range", "fx time %s is later than the move (%s s)" % (t, dur))
        typ = want(fv, e, "type", "str+", p)
        if typ is None:
            continue
        if typ == "trail":
            d = want(fv, e, "dur", "num", p)
            num_range(fv, d, P(p, "dur"), 0.01, 120, what="trail dur")
            st = e.get("style")
            if st is None:
                fv.w(P(p, "style"), "missing", "trail without style (default blade)")
            elif isinstance(st, str):
                closed(fv, st, "trail_styles", P(p, "style"), "trail style")
            else:
                fv.e(P(p, "style"), "type", "trail style must be a string")
            sig.append("trail:%s" % (st,))
        elif typ in ("sweep", "slam"):
            if "range" in e:
                num_range(fv, e["range"] if is_num(e["range"]) else None, P(p, "range"), 0.1, 40, what="range")
            sig.append(typ)
        elif typ == "musou_burst":
            sig.append(typ)
        else:
            if typ not in ctx.sets["engine_fx"]:
                closed(fv, typ, "fx_types", P(p, "type"), "fx type")
            sig.append("%s:%s:%s" % (typ, e.get("mode", e.get("style", e.get("kind", ""))), e.get("color", "")))
        for ck in ("color", "color2"):
            if ck in e:
                check_color_value(fv, e[ck], P(p, ck))
        if "at" in e:
            if isinstance(e["at"], str):
                closed(fv, e["at"], "fx_anchors", P(p, "at"), "fx anchor")
            else:
                fv.e(P(p, "at"), "type", "at must be a string")
        if "dir" in e:
            if isinstance(e["dir"], str):
                closed(fv, e["dir"], "fx_dirs", P(p, "dir"), "fx dir")
            elif not KIND_OK["vec3"](e["dir"]):
                fv.e(P(p, "dir"), "type", "dir must be a name or [x, y, z]")
        if "offset" in e and not KIND_OK["vec3"](e["offset"]):
            fv.e(P(p, "offset"), "type", "offset must be [x, y, z]")
        for nk, lo, hi in (("size", 0.01, 30), ("time", 0, 60), ("intensity", 0, 20), ("delay", 0, 30), ("reach", 0, 60),
                           ("radius", 0, 60), ("height", 0, 60), ("width", 0, 30)):
            if nk in e:
                if not is_num(e[nk]):
                    fv.e(P(p, nk), "type", "%s must be a number" % nk)
                else:
                    num_range(fv, e[nk], P(p, nk), lo, hi, what=nk)
        if "count" in e:
            if not is_int(e["count"]):
                fv.e(P(p, "count"), "type", "count must be an integer")
            else:
                num_range(fv, e["count"], P(p, "count"), 0, 500, what="count")
        if "prio" in e and not (is_int(e["prio"]) and 0 <= e["prio"] <= 2):
            fv.e(P(p, "prio"), "range", "prio must be 0, 1 or 2")
    return sig


def check_sfx_list(fv, sfx, path, dur, gender):
    if not isinstance(sfx, list):
        fv.e(path, "type", "sfx must be an array")
        return []
    keys = []
    for i, e in enumerate(sfx):
        p = P(path, i)
        if not isinstance(e, dict):
            fv.e(p, "type", "sfx entry must be an object")
            continue
        t = want(fv, e, "t", "num", p)
        if t is not None:
            if t < 0:
                fv.e(P(p, "t"), "range", "sfx time %s is negative" % t)
            elif dur is not None and t > dur + 0.3:
                fv.w(P(p, "t"), "range", "sfx time %s is later than the move (%s s)" % (t, dur))
        k = want(fv, e, "key", "str+", p)
        if k is not None:
            keys.append(k)
            closed(fv, k, "sfx_keys", P(p, "key"), "sound key")
            m = re.match(r"^vox_([mf])_", k)
            if m and gender in ("m", "f") and m.group(1) != gender:
                fv.e(P(p, "key"), "gender", "voice key %r does not match the hero's gender %r (use vox_%s_*)" % (k, gender, gender))
            if k.startswith("hit_"):
                fv.w(P(p, "key"), "hit-sound", "do not put hit sounds in a move's sfx list: the engine plays hit_* itself")
        if "db" in e:
            if not is_num(e["db"]):
                fv.e(P(p, "db"), "type", "db must be a number")
            else:
                num_range(fv, e["db"], P(p, "db"), -60, 24, -30, 12, what="db")
        if "pitch" in e:
            if not is_num(e["pitch"]):
                fv.e(P(p, "pitch"), "type", "pitch must be a number")
            else:
                num_range(fv, e["pitch"], P(p, "pitch"), -24, 24, -12, 12, what="pitch")
    return keys


def check_projectiles(fv, projs, path, dur):
    if not isinstance(projs, list):
        fv.e(path, "type", "projectiles must be an array")
        return 0.0
    total = 0.0
    for i, pr in enumerate(projs):
        p = P(path, i)
        if not isinstance(pr, dict):
            fv.e(p, "type", "projectile must be an object")
            continue
        unknown_keys(fv, pr, PROJ_KEYS, p, "projectile")
        t = want(fv, pr, "t", "num", p)
        num_range(fv, t, P(p, "t"), 0, dur, what="projectile time")
        kind = want(fv, pr, "kind", "str+", p)
        closed(fv, kind, "proj_kinds", P(p, "kind"), "projectile kind")
        sp = want(fv, pr, "speed", "num", p)
        num_range(fv, sp, P(p, "speed"), 0, 120, 0, 60, what="speed")
        life = want(fv, pr, "life", "num", p)
        num_range(fv, life, P(p, "life"), 0.02, 20, 0.08, 8, what="life")
        rad = want(fv, pr, "radius", "num", p)
        num_range(fv, rad, P(p, "radius"), 0.02, 8, 0.03, 3, what="radius")
        cnt = 1
        if "count" in pr:
            if is_int(pr["count"]):
                cnt = pr["count"]
                num_range(fv, cnt, P(p, "count"), 1, 60, what="count")
            else:
                fv.e(P(p, "count"), "type", "count must be an integer")
        dmg = want(fv, pr, "dmg", "num", p)
        num_range(fv, dmg, P(p, "dmg"), 1, 120, 5, 60, what="projectile dmg")
        if dmg is not None:
            total += dmg * max(1, cnt)
        for k, lo, hi in (("knock", 0, 40), ("launch", 0, 40), ("homing", 0, 30), ("spread", 0, 360), ("interval", 0.02, 3), ("yaw", -360, 360)):
            if k in pr:
                if is_num(pr[k]):
                    num_range(fv, pr[k], P(p, k), lo, hi, what=k)
                else:
                    fv.e(P(p, k), "type", "%s must be a number" % k)
        if "pierce" in pr and not isinstance(pr["pierce"], bool):
            fv.e(P(p, "pierce"), "type", "pierce must be true or false")
        if "offset" in pr and not KIND_OK["vec3"](pr["offset"]):
            fv.e(P(p, "offset"), "type", "offset must be [x, y, z]")
        for ck in ("color", "color2"):
            if ck in pr:
                check_color_value(fv, pr[ck], P(p, ck))
        if "element" in pr:
            closed(fv, pr["element"], "elements", P(p, "element"), "element")
    return total


def check_hit(fv, h, path, dur, mid):
    """Returns (t, dmg, range) or None."""
    if not isinstance(h, dict):
        fv.e(path, "type", "hit must be an object")
        return None
    unknown_keys(fv, h, HIT_KEYS, path, "hit")
    t = want(fv, h, "t", "num", path)
    if t is not None:
        if t < 0 or (dur is not None and t > dur + 1e-6):
            fv.e(P(path, "t"), "range", "hit time %s is outside the move (0..%s)" % (t, dur))
    shape = want(fv, h, "shape", "str+", path)
    if shape is not None and shape not in HIT_SHAPE_REQ:
        fv.e(P(path, "shape"), "unknown-value", "unknown hit shape %r (shapes: %s)" % (shape, " ".join(HIT_SHAPE_REQ)))
        shape = None
    if shape:
        for rk in HIT_SHAPE_REQ[shape]:
            if rk not in h:
                fv.e(P(path, rk), "missing", "shape %r needs %r" % (shape, rk))
    rngv = None
    if "range" in h:
        if is_num(h["range"]):
            rngv = float(h["range"])
            num_range(fv, rngv, P(path, "range"), 0.2, 80, 0.8, 24, what="range")
        else:
            fv.e(P(path, "range"), "type", "range must be a number")
    if "arc" in h:
        if is_num(h["arc"]):
            num_range(fv, h["arc"], P(path, "arc"), 0, 180, what="arc (half angle in degrees)")
        else:
            fv.e(P(path, "arc"), "type", "arc must be a number (half angle, degrees)")
    for k, lo, hi in (("width", 0.05, 12), ("inner", 0, 30), ("from", 0, 40)):
        if k in h:
            if is_num(h[k]):
                num_range(fv, h[k], P(path, k), lo, hi, what=k)
            else:
                fv.e(P(path, k), "type", "%s must be a number" % k)
    if "offset" in h and not is_num(h["offset"]):
        fv.e(P(path, "offset"), "type", "offset must be a number (metres forward)")
    if "inner" in h and is_num(h.get("inner")) and rngv is not None and h["inner"] >= rngv:
        fv.e(P(path, "inner"), "range", "inner radius %s must be smaller than range %s" % (h["inner"], rngv))
    dmg = want(fv, h, "dmg", "num", path)
    if dmg is not None and dmg <= 0:
        fv.e(P(path, "dmg"), "range", "dmg must be positive")
    absent_default = []
    for k, lo, hi, slo, shi in (("knock", -40, 40, -20, 20), ("launch", 0, 40, 0, 16), ("stun", 0, 6, 0, 2.5), ("stop", 0, 1, 0, 0.3),
                                ("break", 0, 200, 0, 100), ("shake", 0, 3, None, None), ("punch", 0, 30, None, None)):
        req = k in ("knock", "launch", "stun", "stop", "break")
        v = want(fv, h, k, "num", path, required=req, collect=absent_default if req else None)
        num_range(fv, v, P(path, k), lo, hi, slo, shi, what=k)
    if absent_default:
        fv.agg(path, "missing-default", ("hit", tuple(absent_default)), "hit lacks %s (the engine uses 0; the contract lists them, write them down)" % ", ".join(absent_default))
    if "ground" in h and not isinstance(h["ground"], bool):
        fv.e(P(path, "ground"), "type", "ground must be true or false")
    if "element" in h:
        closed(fv, h["element"], "elements", P(path, "element"), "element")
    if "status" in h:
        closed(fv, h["status"], "statuses", P(path, "status"), "status")
    return (t, dmg, rngv)


def check_charge(fv, ch, path, dur, hero):
    """Hold-to-charge heavy (docs/reports/requests.md, hero author request 1)."""
    if not isinstance(ch, dict):
        fv.e(path, "type", "charge must be an object {t, stages, moves, walk, armor_stage, fx}")
        return
    unknown_keys(fv, ch, {"t", "stages", "moves", "walk", "armor_stage", "fx"}, path, "charge")
    t = want(fv, ch, "t", "num", path)
    if t is not None and dur is not None and not (0 <= t <= dur):
        fv.e(P(path, "t"), "range", "charge.t %s is outside the move (0..%s)" % (t, dur))
    stages = want(fv, ch, "stages", "list", path)
    n = 0
    if stages is not None:
        n = len(stages)
        if not stages or not all(is_num(x) and x > 0 for x in stages) or stages != sorted(stages):
            fv.e(P(path, "stages"), "type", "stages must be a non-empty, increasing list of hold times in seconds")
    moves = want(fv, ch, "moves", "list", path)
    if moves is not None:
        mv = hero.get("moves") if isinstance(hero.get("moves"), dict) else {}
        for i, mid in enumerate(moves):
            if not isinstance(mid, str) or mid not in mv:
                fv.e(P(P(path, "moves"), i), "combo-ref", "charge move %r does not exist in moves" % (mid,))
        if stages is not None and len(moves) < n:
            fv.e(P(path, "moves"), "range", "charge needs one move for each stage (%d stages, %d moves)" % (n, len(moves)))
    if "walk" in ch:
        num_range(fv, ch["walk"] if is_num(ch["walk"]) else None, P(path, "walk"), 0, 8, what="walk")
    if "armor_stage" in ch and not (is_int(ch["armor_stage"]) and 1 <= ch["armor_stage"] <= max(n, 1)):
        fv.e(P(path, "armor_stage"), "range", "armor_stage must be an integer 1..%d" % max(n, 1))
    for i, e in enumerate(as_list(ch.get("fx"))):
        ep = P(P(path, "fx"), i)
        if not isinstance(e, dict):
            fv.e(ep, "type", "charge fx entry must be an object")
            continue
        if not (is_int(e.get("stage")) and 1 <= e["stage"] <= max(n, 1)):
            fv.e(P(ep, "stage"), "range", "fx stage must be an integer 1..%d" % max(n, 1))
        want(fv, e, "type", "str+", ep)


def check_freeze(fv, fr, path, dur):
    if not isinstance(fr, list):
        fv.e(path, "type", "freeze must be an array of {t, dur, fx}")
        return
    for i, e in enumerate(fr):
        p = P(path, i)
        if not isinstance(e, dict):
            fv.e(p, "type", "freeze entry must be an object")
            continue
        unknown_keys(fv, e, {"t", "dur", "fx"}, p, "freeze")
        t = want(fv, e, "t", "num", p)
        if t is not None and dur is not None and not (0 <= t <= dur):
            fv.e(P(p, "t"), "range", "freeze time %s is outside the move (0..%s)" % (t, dur))
        d = want(fv, e, "dur", "num", p)
        num_range(fv, d, P(p, "dur"), 0.02, 3, 0.05, 1.0, what="freeze dur")
        if "fx" in e:
            check_fx_list(fv, e["fx"], P(p, "fx"), None)


def check_guard_counter(fv, gc, hero, path):
    if not isinstance(gc, dict):
        fv.e(path, "type", "guard_counter must be an object {move, from, dmg, cooldown}")
        return
    unknown_keys(fv, gc, {"move", "from", "dmg", "cooldown"}, path, "guard_counter")
    mv = hero.get("moves") if isinstance(hero.get("moves"), dict) else {}
    mid = want(fv, gc, "move", "str+", path)
    if mid is not None and mid not in mv:
        fv.e(P(path, "move"), "combo-ref", "guard_counter move %r does not exist in moves" % mid)
    f = want(fv, gc, "from", "num", path)
    if f is not None and f < 0:
        fv.e(P(path, "from"), "range", "from must be >= 0")
    if f is not None and isinstance(mv.get(mid), dict) and is_num(mv[mid].get("dur")) and f >= mv[mid]["dur"]:
        fv.e(P(path, "from"), "range", "from %s is not before the end of move %s (%s s)" % (f, mid, mv[mid]["dur"]))
    num_range(fv, want(fv, gc, "dmg", "num", path), P(path, "dmg"), 0.1, 4, 0.3, 2.0, what="dmg multiplier")
    num_range(fv, want(fv, gc, "cooldown", "num", path), P(path, "cooldown"), 0, 60, 0.3, 15, what="cooldown")


def check_move(fv, hero, mid, m, path, guard):
    """Check one move. Returns an info dict for the hero level checks."""
    ctx = fv.ctx
    info = {"id": mid, "ok": False}
    if not isinstance(m, dict):
        fv.e(path, "type", "move must be an object")
        return info
    unknown_keys(fv, m, MOVE_KEYS, path, "move")
    if mid in ("MU", "MF"):
        kind = mid
    elif mid in ("JL", "DA") or mid.startswith("L"):
        kind = "light"
    elif mid == "JH" or mid.startswith("H"):
        kind = "heavy"
    else:
        kind = "other"
    name = want(fv, m, "name", "str+", path)
    if name and len(name) > 28:
        fv.w(P(path, "name"), "range", "move name is longer than 28 characters")
    dur = want(fv, m, "dur", "num", path)
    if dur is not None and dur <= 0:
        fv.e(P(path, "dur"), "range", "dur %s must be positive" % dur)
        dur = None
    if dur is not None:
        if mid == "MU":
            num_range(fv, dur, P(path, "dur"), 0.5, 10, 1.0, 6, what="dur")
        else:
            num_range(fv, dur, P(path, "dur"), 0.12, 8, 0.25, 3.5, what="dur")
    absent_default = []
    cancel = want(fv, m, "cancel", "num", path, collect=absent_default)
    if cancel is not None and cancel < 0:
        fv.e(P(path, "cancel"), "range", "cancel must be >= 0")
    for ref in ("light", "heavy"):
        if ref not in m:
            absent_default.append(ref)
        elif m[ref] is not None and not isinstance(m[ref], str):
            fv.e(P(path, ref), "type", "%s must be a move id string or \"\"" % ref)
    lunge = want(fv, m, "lunge", "num", path, collect=absent_default)
    num_range(fv, lunge, P(path, "lunge"), -20, 30, -4, 16, what="lunge")
    if "armor" not in m:
        absent_default.append("armor")
    else:
        a = m["armor"]
        if not (isinstance(a, bool) or (is_int(a) and 0 <= a <= 2)):
            fv.e(P(path, "armor"), "type", "armor must be false, true, 0, 1 or 2")
    if "turn" not in m:
        absent_default.append("turn")
    elif not isinstance(m["turn"], bool):
        fv.e(P(path, "turn"), "type", "turn must be true or false")
    for bk in ("steer", "end_on_land"):
        if bk in m and not isinstance(m[bk], bool):
            fv.e(P(path, bk), "type", "%s must be true or false" % bk)
    for nk, lo, hi in (("hang", 0, 3), ("dive", 0, 60), ("tele", 0, 2)):
        if nk in m:
            if is_num(m[nk]):
                num_range(fv, m[nk], P(path, nk), lo, hi, what=nk)
            else:
                fv.e(P(path, nk), "type", "%s must be a number" % nk)
    # hits and projectiles
    hits_raw = want(fv, m, "hits", "list", path)
    hits = []
    if hits_raw is not None:
        for i, h in enumerate(hits_raw):
            r = check_hit(fv, h, P(P(path, "hits"), i), dur, mid)
            if r and r[0] is not None and r[1] is not None:
                hits.append(r)
        ts = [h[0] for h in hits]
        if ts != sorted(ts):
            fv.w(P(path, "hits"), "order", "hits are not sorted by time")
    proj_total = 0.0
    nproj = 0
    if "projectiles" in m:
        proj_total = check_projectiles(fv, m["projectiles"], P(path, "projectiles"), dur)
        nproj = len(m["projectiles"]) if isinstance(m["projectiles"], list) else 0
    if hits_raw is not None and not hits_raw and nproj == 0:
        fv.e(P(path, "hits"), "empty", "move has neither hits nor projectiles")
    # keys
    keys = []
    kraw = want(fv, m, "keys", "list", path)
    if kraw is not None:
        prev = None
        okkeys = True
        for i, k in enumerate(kraw):
            kp = P(P(path, "keys"), i)
            if not isinstance(k, dict):
                fv.e(kp, "type", "key must be an object")
                okkeys = False
                continue
            unknown_keys(fv, k, {"t", "spin", "lift", "pose", "ik"}, kp, "key")
            t = want(fv, k, "t", "num", kp)
            if t is None:
                okkeys = False
                continue
            if prev is not None and t <= prev:
                fv.e(P(kp, "t"), "order", "key times must increase (%s after %s)" % (t, prev))
                okkeys = False
            prev = t
            if "spin" in k:
                if is_num(k["spin"]):
                    num_range(fv, k["spin"], P(kp, "spin"), -20000, 20000, what="spin")
                else:
                    fv.e(P(kp, "spin"), "type", "spin must be a number (degrees)")
            if "lift" in k:
                if is_num(k["lift"]):
                    num_range(fv, k["lift"], P(kp, "lift"), -1, 10, -0.4, 5.5, what="lift")
                else:
                    fv.e(P(kp, "lift"), "type", "lift must be a number (metres)")
            if "pose" not in k:
                fv.e(P(kp, "pose"), "missing", "key without pose")
            else:
                check_pose(fv, k["pose"], P(kp, "pose"))
            if "ik" in k:
                check_ik(fv, k["ik"], P(kp, "ik"))
            keys.append({"t": float(t), "spin": float(k["spin"]) if is_num(k.get("spin")) else 0.0,
                         "lift": float(k["lift"]) if is_num(k.get("lift")) else 0.0,
                         "pose": dict(clean_pose(k.get("pose"), ctx.sets["joints3"], ctx.sets["joints1"], ctx.sets["ik3"], ctx.sets["ik1"]),
                                      **clean_ik(k.get("ik"), ctx.sets["ik3"], ctx.sets["ik1"]))})
        if okkeys and keys:
            if len(keys) < 3 and mid not in ("DA",):
                fv.w(P(path, "keys"), "few-keys", "only %d keys: anticipation, strike and recovery need at least 3" % len(keys))
            if keys[0]["t"] > 0.011:
                fv.w(P(path, "keys[0].t"), "range", "first key starts at %s, not at 0 (the pose before it is the guard pose)" % keys[0]["t"])
            if dur is not None:
                if keys[-1]["t"] > dur + 0.05:
                    fv.w(P(P(path, "keys"), len(keys) - 1), "range", "last key at %s is after the end of the move (%s)" % (keys[-1]["t"], dur))
                elif keys[-1]["t"] < dur - 0.06:
                    fv.w(P(P(path, "keys"), len(keys) - 1), "range", "last key at %s ends well before the move (%s): the last pose is held" % (keys[-1]["t"], dur))
        elif not okkeys:
            keys = []
        elif not kraw:
            fv.e(P(path, "keys"), "empty", "move has no keys")
    # fx and sfx
    fxsig = []
    sfxkeys = []
    if "fx" in m:
        fxsig = check_fx_list(fv, m["fx"], P(path, "fx"), dur)
    else:
        absent_default.append("fx")
    if "sfx" in m:
        sfxkeys = check_sfx_list(fv, m["sfx"], P(path, "sfx"), dur, hero.get("gender"))
    else:
        absent_default.append("sfx")
    if absent_default:
        fv.agg(path, "missing-default", ("move", tuple(absent_default)), "move lacks %s (the engine uses defaults; the contract lists them, write them down)" % ", ".join(absent_default))
    if "sfx" in m and isinstance(m["sfx"], list) and not m["sfx"] and mid != "DA":
        fv.w(P(path, "sfx"), "empty", "move has no sounds")
    # damage rules
    total = sum(h[1] for h in hits) + proj_total
    maxhit = max([h[1] for h in hits] + [0.0])
    first = min([h[0] for h in hits], default=None)
    if hits:
        if kind == "light":
            imax = max(range(len(hits)), key=lambda i: hits[i][1])
            hp = P(P(P(path, "hits"), imax), "dmg")
            if hits[imax][1] < 5 or hits[imax][1] > 24:
                fv.e(hp, "balance", "light hit dmg %s is far outside 10-16" % hits[imax][1])
            elif hits[imax][1] < 10 or hits[imax][1] > 16:
                fv.w(hp, "balance", "light hit dmg %s is outside 10-16" % hits[imax][1])
            for i, h in enumerate(hits):
                if h[1] < 2:
                    fv.e(P(P(P(path, "hits"), i), "dmg"), "balance", "hit dmg %s is almost nothing" % h[1])
        elif kind == "heavy":
            if total < 8 or maxhit > 80 or total > 160:
                fv.e(P(path, "hits"), "balance", "heavy move damage (total %s, biggest hit %s) is far outside 18-45" % (round(total, 1), maxhit))
            elif total < 18 or maxhit > 45 or total > 70:
                fv.w(P(path, "hits"), "balance", "heavy move damage (total %s, biggest hit %s) is outside 18-45" % (round(total, 1), maxhit))
        elif mid == "MU":
            for i, h in enumerate(hits):
                hp = P(P(P(path, "hits"), i), "dmg")
                if h[1] < 8 or h[1] > 28:
                    fv.e(hp, "balance", "musou loop hit dmg %s is far outside 14-20" % h[1])
                elif h[1] < 14 or h[1] > 20:
                    fv.w(hp, "balance", "musou loop hit dmg %s is outside 14-20" % h[1])
        elif mid == "MF":
            if total < 40 or maxhit > 130:
                fv.e(P(path, "hits"), "balance", "finisher damage (total %s, biggest hit %s) is far outside 60-90" % (round(total, 1), maxhit))
            elif not (60 <= maxhit <= 90 or 60 <= total <= 90):
                fv.w(P(path, "hits"), "balance", "finisher damage (total %s, biggest hit %s) is outside 60-90" % (round(total, 1), maxhit))
    if first is not None:
        if mid == "L1":
            if first < 0.05 or first > 0.35:
                fv.e(P(path, "hits[0].t"), "timing", "first hit of L1 at %s s is far outside 0.10-0.24" % first)
            elif first < 0.10 or first > 0.24:
                fv.w(P(path, "hits[0].t"), "timing", "first hit of L1 at %s s is outside 0.10-0.24" % first)
        elif kind == "light" and mid != "DA":
            if first < 0.06 or first > 0.5:
                fv.w(P(path, "hits[0].t"), "timing", "first hit at %s s is unusual for a light move (0.08-0.45)" % first)
        elif kind == "heavy":
            tele = m.get("tele") if is_num(m.get("tele")) else 0.0
            if first + tele < 0.235 and mid != "JH":
                fv.w(P(path, "hits[0].t"), "timing", "heavy move wind-up %s s is shorter than 0.25 s (readable for AI use); raise the first hit or add 'tele'" % first)
    if dur is not None and hits and mid not in ("MU",) and max(h[0] for h in hits) > dur - 0.05:
        fv.w(P(path, "hits"), "no-recovery", "the last hit at %s s leaves less than 0.05 s of recovery before the move ends (%s s)" % (max(h[0] for h in hits), dur))
    # combo window
    if dur is not None and cancel is not None:
        has_ref = bool(m.get("light")) or bool(m.get("heavy"))
        sentinel = cancel >= 90
        if has_ref and not sentinel:
            if cancel > dur:
                fv.e(P(path, "cancel"), "timing", "cancel %s is later than dur %s although the move has follow-ups" % (cancel, dur))
            elif cancel >= dur:
                fv.w(P(path, "cancel"), "timing", "cancel %s equals dur %s: the follow-up window opens only when the move ends" % (cancel, dur))
            elif first is not None and cancel < first - 0.01:
                fv.w(P(path, "cancel"), "timing", "cancel window opens (%s) before the first hit (%s)" % (cancel, first))
        if not sentinel and cancel > dur + 1e-6 and not has_ref:
            fv.w(P(path, "cancel"), "timing", "cancel %s is later than dur %s" % (cancel, dur))
    # optional engine-request fields
    if "charge" in m:
        check_charge(fv, m["charge"], P(path, "charge"), dur, hero)
    if "freeze" in m:
        check_freeze(fv, m["freeze"], P(path, "freeze"), dur)
    # musou specifics
    if mid == "MU":
        lp = m.get("loop")
        if lp is None:
            fv.e(P(path, "loop"), "missing", "MU needs loop: [t0, t1]")
        elif not (isinstance(lp, list) and len(lp) == 2 and all(is_num(x) for x in lp)):
            fv.e(P(path, "loop"), "type", "loop must be [t0, t1]")
        else:
            t0, t1 = float(lp[0]), float(lp[1])
            if not (0 <= t0 < t1) or (dur is not None and t1 > dur + 1e-6):
                fv.e(P(path, "loop"), "range", "loop [%s, %s] must satisfy 0 <= t0 < t1 <= dur (%s)" % (t0, t1, dur))
            elif keys:
                j0, s0, l0 = sample_pose(keys, t0, guard)
                j1, s1, l1 = sample_pose(keys, t1, guard)
                if abs(((s1 - s0) + 180.0) % 360.0 - 180.0) > 1.0:
                    fv.e(P(path, "keys"), "loop-spin", "spin at loop start (%.1f) and loop end (%.1f) differ modulo 360 by %.1f degrees: the loop jumps" % (s0, s1, abs(((s1 - s0) + 180.0) % 360.0 - 180.0)))
                names = sorted(set(j0) | set(j1))
                v0, v1 = pose_vector(j0, names), pose_vector(j1, names)
                if names:
                    md = sum(abs(a - b) for a, b in zip(v0, v1)) / max(1, len(v0))
                    if md > 20:
                        fv.w(P(path, "keys"), "loop-seam", "pose at loop start and loop end differ by %.0f degrees on average: visible jump at the loop seam" % md)
                if abs(l1 - l0) > 0.12:
                    fv.w(P(path, "keys"), "loop-seam", "lift at loop start (%.2f) and end (%.2f) differ" % (l0, l1))
            if hits and not any(t0 - 1e-6 <= h[0] <= t1 + 1e-6 for h in hits):
                fv.e(P(path, "hits"), "loop-hits", "no hit inside the loop [%s, %s]: holding musou would do nothing" % (t0, t1))
        if m.get("light") or m.get("heavy"):
            fv.w(path, "chain", "MU should not have light/heavy follow-ups (it ends with MF)")
    elif "loop" in m:
        fv.w(P(path, "loop"), "unknown-key", "loop is only used by MU")
    if mid == "MF":
        if m.get("light") or m.get("heavy"):
            fv.e(path, "chain", "MF must not have follow-ups")
        if "loop" in m:
            fv.e(P(path, "loop"), "type", "MF is a separate move and has no loop")
        if dur is not None and dur < 0.6:
            fv.w(P(path, "dur"), "range", "the finisher is very short (%s s) for the biggest moment of the hero" % dur)
        if not any(e.get("type") not in ("trail", "sweep", "slam") for e in (as_list(m.get("fx"))) if isinstance(e, dict)):
            fv.w(P(path, "fx"), "finisher-fx", "finisher has only basic effects (trail, sweep, slam): add a finisher or a custom effect")
    info.update({"ok": True, "dur": dur, "cancel": cancel, "hits": hits, "total": total, "first": first, "maxhit": maxhit,
                 "keys": keys, "raw_keys": kraw if isinstance(kraw, list) else [], "fxsig": fxsig, "sfx": sfxkeys, "kind": kind, "light": m.get("light") or "",
                 "heavy": m.get("heavy") or "", "nproj": nproj,
                 "reach": max([h[2] for h in hits if h[2] is not None] + [0.0]), "lunge": lunge or 0.0,
                 "elements": sorted({h for h in [m.get("element")] if h})})
    return info


# --------------------------------------------------------------------------------------------------------------------
# Assets
# --------------------------------------------------------------------------------------------------------------------


def asset_path(ctx, res):
    """res://x/y -> absolute path under the project root; None if it is not a res:// path."""
    if res.startswith("res://"):
        return os.path.join(ctx.root, res[6:])
    return None


def asset_missing(fv, path, what, abs_path, ctx=None):
    ctx = ctx or fv.ctx
    msg = "%s do not exist yet" % what if what.startswith(("weapon mesh files", "hero mesh")) else "%s does not exist: %s" % (what, ctx.rel(abs_path))
    if ctx.strict_assets:
        fv.e(path, "asset", msg)
    else:
        fv.w(path, "asset", msg + " (an error under --strict-assets)")


def walk_res_strings(fv, obj, path):
    if isinstance(obj, str):
        if obj.startswith("res://"):
            ap = asset_path(fv.ctx, obj)
            if ap and not os.path.exists(ap):
                asset_missing(fv, path, "resource %s" % obj, ap)
    elif isinstance(obj, list):
        for i, x in enumerate(obj):
            walk_res_strings(fv, x, P(path, i))
    elif isinstance(obj, dict):
        for k, x in obj.items():
            walk_res_strings(fv, x, P(path, k))


def tex_exists(ctx, tex):
    if tex.startswith("res://"):
        return os.path.exists(asset_path(ctx, tex))
    for base in (ctx.assets, os.path.join(ctx.assets, "char", "tex"), os.path.join(ctx.assets, "heroes", "tex"),
                 os.path.join(ctx.assets, "heroes"), os.path.join(ctx.assets, "world", "tex")):
        if os.path.exists(os.path.join(base, tex)):
            return True
    return False


# --------------------------------------------------------------------------------------------------------------------
# Hero file
# --------------------------------------------------------------------------------------------------------------------

CJK_RE = re.compile(r"[\u3400-\u9fff]")


def sentence_count(text):
    return len([s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s])


def check_appearance(fv, ap, path):
    unknown_keys(fv, ap, set(APPEARANCE_PARTS), path, "appearance")
    if not ap:
        fv.w(path, "appearance-empty", "appearance is empty: the factory has nothing to build (docs/ARCHITECTURE.md 4.2)")
        return
    if "body" not in ap:
        fv.w(P(path, "body"), "missing", "appearance has no body (the rocketbox avatar name)")
    elif isinstance(ap["body"], dict):
        av = ap["body"].get("avatar")
        if not isinstance(av, str) or not av.strip():
            fv.e(P(P(path, "body"), "avatar"), "type", "body.avatar must be a non-empty string")
    elif not isinstance(ap["body"], str) or not ap["body"].strip():
        fv.e(P(path, "body"), "type", "body must be a non-empty string or object with avatar")
    for part in APPEARANCE_PARTS:
        if part in ("body", "materials", "extras") or part not in ap:
            continue
        v = ap[part]
        if v is not None and not isinstance(v, (dict, str, bool)):
            fv.e(P(path, part), "type", "%s must be an object (factory options), found %s" % (part, tname(v)))
    if "extras" in ap and not isinstance(ap["extras"], list):
        fv.e(P(path, "extras"), "type", "extras must be an array")
    if "materials" in ap:
        mats = ap["materials"]
        if not isinstance(mats, dict):
            fv.e(P(path, "materials"), "type", "materials must be an object {part: {tex, tint, metal, rough}}")
        else:
            for part, md in mats.items():
                mp = P(P(path, "materials"), part)
                if not isinstance(md, dict):
                    fv.e(mp, "type", "material override must be an object")
                    continue
                if "tint" in md:
                    t = md["tint"]
                    if isinstance(t, str):
                        if not COLOR_RE.match(t):
                            fv.e(P(mp, "tint"), "color", "tint %r is not #rrggbb" % t)
                    elif not (isinstance(t, list) and len(t) in (3, 4) and all(is_num(x) for x in t)):
                        fv.e(P(mp, "tint"), "color", "tint must be #rrggbb or [r, g, b]")
                for nk in ("metal", "rough"):
                    if nk in md and not is_num(md[nk]):
                        fv.e(P(mp, nk), "type", "%s must be a number" % nk)
                    elif nk in md:
                        num_range(fv, md[nk], P(mp, nk), 0, 4, what=nk)
                if isinstance(md.get("tex"), str) and ("/" in md["tex"] or "." in md["tex"]):
                    if not tex_exists(fv.ctx, md["tex"]):
                        asset_missing(fv, P(mp, "tex"), "texture %r" % md["tex"], os.path.join(fv.ctx.assets, md["tex"]))


def check_hero(ctx, filepath, data, stem):
    rel = ctx.rel(filepath)
    fv = FV(ctx, rel)
    hi = HeroInfo(stem, data, rel)
    if not isinstance(data, dict):
        fv.e("", "type", "a hero file must contain one JSON object")
        hi.ok = False
        return hi
    if stem.startswith("officer_"):
        # Generic officer archetype templates only carry appearance/palette/body data, not full playable movesets.
        for k, kind in [("id", "id"), ("name", "str+"), ("kingdom", "str+"), ("gender", "str+"), ("appearance", "dict")]:
            want(fv, data, k, kind, "")
        kg = data.get("kingdom")
        if isinstance(kg, str) and kg not in (ctx.sets["index_groups"] | {"qun", "other", "yellow"}):
            fv.e("kingdom", "unknown-value", "kingdom %r is not one of other qun shu wei wu yellow" % kg)
        if isinstance(data.get("appearance"), dict):
            check_appearance(fv, data["appearance"], "appearance")
        return hi
    absent = []
    for k, kind in HERO_REQ:
        want(fv, data, k, kind, "", collect=absent)
    if absent:
        fv.e("", "missing", "%d required key(s) are absent: %s" % (len(absent), ", ".join(absent)))
    unknown_keys(fv, data, {k for k, _ in HERO_REQ} | set(HERO_OPT), "", "hero")
    hid = data.get("id")
    if isinstance(hid, str):
        hi.id = hid
        if hid != stem:
            fv.e("id", "id", "id %r does not match the file name %r" % (hid, stem + ".json"))
    # simple scalars
    kingdom = data.get("kingdom")
    if isinstance(kingdom, str):
        s = ctx.sets["index_groups"] | {"qun", "other"}
        if kingdom not in s:
            fv.e("kingdom", "unknown-value", "kingdom %r is not one of %s" % (kingdom, " ".join(sorted(s))))
    g = data.get("gender")
    if isinstance(g, str) and g not in ctx.sets["genders"]:
        fv.e("gender", "unknown-value", "gender must be 'm' or 'f', found %r" % g)
    if is_int(data.get("difficulty")):
        rng(fv, data["difficulty"], "difficulty", "difficulty")
    if is_num(data.get("height")):
        rng(fv, data["height"], "height", "height")
    if "radius" in data:
        if is_num(data["radius"]):
            rng(fv, data["radius"], "radius", "radius")
        else:
            fv.e("radius", "type", "radius must be a number")
    if "da_run" in data and not isinstance(data["da_run"], bool):
        fv.e("da_run", "type", "da_run must be true or false")
    st = data.get("stance")
    if isinstance(st, str) and st not in ctx.sets["stances"]:
        fv.e("stance", "unknown-value", "stance %r is not one of %s" % (st, " ".join(ctx.lists["stances"])))
    el = data.get("element")
    if isinstance(el, str) and el not in ctx.sets["elements"]:
        fv.e("element", "unknown-value", "element %r is not one of %s" % (el, " ".join(ctx.lists["elements"])))
    mfl = data.get("musou_flavor")
    if mfl is not None:
        if not isinstance(mfl, str):
            fv.e("musou_flavor", "type", "musou_flavor must be a string")
        elif mfl not in ctx.sets["musou_flavors"]:
            fv.e("musou_flavor", "unknown-value", "musou_flavor %r is not one of %s" % (mfl, " ".join(ctx.lists["musou_flavors"])))
    nm = data.get("name_cn")
    if isinstance(nm, str) and nm.strip() and not CJK_RE.search(nm):
        fv.w("name_cn", "text", "name_cn has no Chinese characters")
    bio = data.get("bio")
    if isinstance(bio, str) and bio.strip():
        n = sentence_count(bio)
        if n < 3 or n > 4:
            fv.w("bio", "text", "bio has %d sentence(s) (expected 3-4)" % n)
        if len(bio) > 700:
            fv.w("bio", "text", "bio is %d characters long (keep it under 700)" % len(bio))
    for qk in ("quote_start", "quote_win", "quote_defeat"):
        q = data.get(qk)
        if isinstance(q, str) and len(q) > 110:
            fv.w(qk, "text", "quote is %d characters long (keep it under 110)" % len(q))
    # stats
    stats = data.get("stats")
    if isinstance(stats, dict):
        for sk in ("hp", "atk", "def", "speed", "musou"):
            v = want(fv, stats, sk, "num", "stats")
            if v is not None:
                rng(fv, v, "stats.%s" % sk, sk, wide=data.get("kingdom") not in ("shu", "wei", "wu"))
        unknown_keys(fv, stats, {"hp", "atk", "def", "speed", "musou"}, "stats", "stats")
    # palette
    pal = data.get("palette")
    if isinstance(pal, dict):
        for pk in ctx.lists["palette_keys"]:
            want(fv, pal, pk, "color", "palette")
        unknown_keys(fv, pal, ctx.sets["palette_keys"], "palette", "palette")
    # appearance
    ap = data.get("appearance")
    if isinstance(ap, dict):
        check_appearance(fv, ap, "appearance")
    walk_res_strings(fv, data.get("appearance"), "appearance")
    # poses
    guard = {}
    gp = data.get("guard_pose")
    if isinstance(gp, dict):
        check_pose(fv, gp, "guard_pose", "guard_pose")
        guard = clean_pose(gp, ctx.sets["joints3"], ctx.sets["joints1"], ctx.sets["ik3"], ctx.sets["ik1"])
        if gp and "spine" not in gp:
            fv.w("guard_pose", "missing", "guard_pose has no spine")
    for pk in ("run_pose", "idle_pose"):
        if pk in data:
            check_pose(fv, data[pk], pk, pk)
    if "guard_counter" in data:
        check_guard_counter(fv, data["guard_counter"], data, "guard_counter")
    # moves
    moves = data.get("moves")
    if isinstance(moves, dict):
        charge_ids = set()
        for m0 in moves.values():
            if isinstance(m0, dict) and isinstance(m0.get("charge"), dict):
                charge_ids.update(x for x in as_list(m0["charge"].get("moves")) if isinstance(x, str))
        lacking = [mid for mid in REQUIRED_MOVES if mid not in moves]
        if lacking:
            fv.e("moves", "missing", "%d required move(s) are absent: %s" % (len(lacking), ", ".join(lacking)))
        for mid, m in moves.items():
            if mid not in REQUIRED_MOVES and not MOVE_ID_RE.match(mid) and mid not in ctx.sets["move_extra_ids"] and mid not in charge_ids:
                fv.w(P("moves", mid), "unknown-move", "unusual move id %r (required: L1-L5, H1-H5, JL JH DA MU MF; extra: L6, H6)" % mid)
            hi.moves[mid] = check_move(fv, data, mid, m, P("moves", mid), guard)
        combo_analysis(fv, hi, moves)
        mf = hi.moves.get("MF")
        if mf and mf.get("sfx") is not None:
            flavor = data.get("musou_flavor") if isinstance(data.get("musou_flavor"), str) else (data.get("element") if isinstance(data.get("element"), str) and data.get("element") != "none" else "blade")
            want_key = "musou_finisher_%s" % flavor
            if ctx.sets.get("sfx_keys") and want_key not in mf["sfx"]:
                fv.w("moves.MF.sfx", "finisher-sound", "the finisher should play %r (flavor %r); SOUND_KEYS.md: every musou cast ends with musou_finisher_<flavor>" % (want_key, flavor))
        if "MU" in moves and "MF" in moves and moves["MU"] is moves["MF"]:
            fv.e("moves.MF", "chain", "MF must be a separate move from MU")
    fv.flush()
    return hi


# --------------------------------------------------------------------------------------------------------------------
# Combo graph and per-hero numbers
# --------------------------------------------------------------------------------------------------------------------


def combo_analysis(fv, hi, moves):
    info = hi.moves
    edges = {}
    for mid, m in moves.items():
        if not isinstance(m, dict):
            continue
        out = []
        for ref in ("light", "heavy"):
            r = m.get(ref)
            if isinstance(r, str) and r:
                if r not in moves:
                    fv.e(P(P("moves", mid), ref), "combo-ref", "%s of %s points to the missing move %r" % (ref, mid, r))
                else:
                    out.append(r)
        if isinstance(m.get("charge"), dict):       # a held heavy continues in the charge moves (their existence is checked in check_charge)
            out.extend(x for x in as_list(m["charge"].get("moves")) if isinstance(x, str) and x in moves)
        edges[mid] = out
    for n in range(1, 6):
        m = moves.get("L%d" % n)
        nxt = "H%d" % (n + 1)
        if isinstance(m, dict) and isinstance(m.get("heavy"), str) and m["heavy"] and m["heavy"] != nxt and nxt in moves:
            fv.w(P(P("moves", "L%d" % n), "heavy"), "combo-convention", "L%d.heavy is %r; the contract says Hn follows n-1 lights, so %s is expected" % (n, m["heavy"], nxt))
    entries = [e for e in ENTRY_MOVES if e in moves]
    seen = set(entries)
    q = deque(entries)
    while q:
        n = q.popleft()
        for t in edges.get(n, []):
            if t not in seen:
                seen.add(t)
                q.append(t)
    for mid in moves:
        if mid not in seen:
            fv.e(P("moves", mid), "combo-unreachable", "move %s can never be played: no entry move and no light/heavy reference leads to it" % mid)

    def eff(mid, last):
        i = info.get(mid) or {}
        d, c = i.get("dur"), i.get("cancel")
        if d is None:
            return 0.0
        if last or c is None or c >= 90 or c > d:
            return d
        return c

    best = {"dps": 0.0, "path": [], "time": 0.0, "dmg": 0.0}
    longest = {"n": 0, "time": 0.0, "path": []}

    def dfs(path, dmg, time):
        nonlocal best, longest
        mid = path[-1]
        i = info.get(mid) or {}
        nexts = [t for t in edges.get(mid, []) if t not in path]
        total_time = time + eff(mid, True)
        total_dmg = dmg + (i.get("total") or 0.0)
        if total_time > 0:
            dps = total_dmg / total_time
            if dps > best["dps"] and len(path) >= 2:
                best = {"dps": dps, "path": list(path), "time": total_time, "dmg": total_dmg}
        if len(path) > longest["n"] or (len(path) == longest["n"] and total_time > longest["time"]):
            longest = {"n": len(path), "time": total_time, "path": list(path)}
        if len(path) >= 9:
            return
        for t in nexts:
            dfs(path + [t], total_dmg, time + eff(mid, False))

    for start in ("L1", "H1"):
        if start in moves and start in info and info[start].get("ok"):
            dfs([start], 0.0, 0.0)
    hi.best = best
    hi.longest = longest
    # light chain only
    chain, t, d = [], 0.0, 0.0
    cur = "L1"
    while cur in moves and cur not in chain and cur in info:
        chain.append(cur)
        nxt = (moves[cur].get("light") if isinstance(moves[cur], dict) else "") or ""
        i = info[cur]
        last = not (nxt and nxt in moves and nxt not in chain)
        t += eff(cur, last)
        d += i.get("total") or 0.0
        cur = nxt
    hi.light_chain = {"moves": chain, "dmg": d, "time": t, "dps": (d / t) if t > 0 else 0.0}
    if len(chain) < 4:
        fv.w("moves.L1", "combo", "the light chain L1->light is only %d moves long (%s); the contract wants L1-L5" % (len(chain), "->".join(chain)))


# --------------------------------------------------------------------------------------------------------------------
# Weapon file
# --------------------------------------------------------------------------------------------------------------------

WEAPON_REQ = [("id", "id"), ("hero", "id"), ("name", "str+"), ("name_cn", "str+"), ("type", "str+"), ("grip", "str+"),
              ("lore", "str+"), ("length", "num"), ("dual", "bool"), ("model", "dict"), ("tiers", "list")]
TIER_KEYS = {"name", "atk", "reach", "speed", "element", "skill", "glow", "cost", "tint", "name_cn", "desc"}


class WeaponInfo:
    def __init__(self, wid, data, file):
        self.id = wid
        self.data = data
        self.file = file


def check_weapon(ctx, filepath, data, stem):
    rel = ctx.rel(filepath)
    fv = FV(ctx, rel)
    wi = WeaponInfo(stem, data, rel)
    if not isinstance(data, dict):
        fv.e("", "type", "a weapon file must contain one JSON object")
        return wi
    absent = []
    for k, kind in WEAPON_REQ:
        want(fv, data, k, kind, "", collect=absent)
    if absent:
        fv.e("", "missing", "%d required key(s) are absent: %s" % (len(absent), ", ".join(absent)))
    unknown_keys(fv, data, {k for k, _ in WEAPON_REQ} | {"left", "notes"}, "", "weapon")
    wid = data.get("id")
    if isinstance(wid, str):
        wi.id = wid
        if wid != stem:
            fv.e("id", "id", "id %r does not match the file name %r" % (wid, stem + ".json"))
    grip = data.get("grip")
    if isinstance(grip, str) and grip not in ctx.sets["grips"]:
        fv.e("grip", "unknown-value", "grip %r is not one of %s" % (grip, " ".join(ctx.lists["grips"])))
    if is_num(data.get("length")):
        num_range(fv, data["length"], "length", 0.1, 6, 0.25, 4.2, what="length")
    if isinstance(data.get("dual"), bool) and isinstance(grip, str):
        if data["dual"] != (grip == "dual"):
            fv.e("dual", "consistency", "dual is %s but grip is %r" % (data["dual"], grip))
    model = data.get("model")
    if isinstance(model, dict):
        if not model:
            fv.w("model", "empty", "model has no factory options")
        walk_res_strings(fv, model, "model")
        if data.get("dual") is True and "left" not in model:
            fv.w("model", "dual", "dual weapon: model has no 'left' options for the second mesh")
    tiers = data.get("tiers")
    if isinstance(tiers, list):
        if len(tiers) != 4:
            fv.e("tiers", "tiers", "a weapon has exactly 4 tiers, found %d" % len(tiers))
        prev = None
        for i, t in enumerate(tiers):
            p = P("tiers", i)
            if not isinstance(t, dict):
                fv.e(p, "type", "tier must be an object")
                prev = None
                continue
            unknown_keys(fv, t, TIER_KEYS, p, "tier")
            want(fv, t, "name", "str+", p)
            atk = want(fv, t, "atk", "num", p)
            reach = want(fv, t, "reach", "num", p)
            spd = want(fv, t, "speed", "num", p)
            glow = want(fv, t, "glow", "num", p)
            cost = want(fv, t, "cost", "int", p)
            tint = want(fv, t, "tint", "color", p)
            num_range(fv, atk, P(p, "atk"), 0.5, 3.0, 0.9, 2.0, what="atk")
            num_range(fv, reach, P(p, "reach"), 0.6, 2.0, 0.9, 1.4, what="reach")
            num_range(fv, spd, P(p, "speed"), 0.6, 1.6, 0.9, 1.3, what="speed")
            num_range(fv, glow, P(p, "glow"), 0, 5, 0, 2.5, what="glow")
            if cost is not None and cost < 0:
                fv.e(P(p, "cost"), "range", "cost must be >= 0")
            el = t.get("element")
            if el is None:
                fv.e(P(p, "element"), "missing", "required key 'element' is absent ('none' for none)")
            elif isinstance(el, str):
                if el not in ctx.sets["elements"]:
                    fv.e(P(p, "element"), "unknown-value", "element %r is not one of %s" % (el, " ".join(ctx.lists["elements"])))
            else:
                fv.e(P(p, "element"), "type", "element must be a string")
            sk = t.get("skill")
            if sk is None:
                fv.e(P(p, "skill"), "missing", "required key 'skill' is absent ('none' for none)")
            elif isinstance(sk, str):
                if sk not in ctx.sets["skills"]:
                    near = nearest(sk, ctx.sets["skills"])
                    fv.e(P(p, "skill"), "unknown-skill", "skill %r is not in the closed list (%s)%s" % (sk, " ".join(ctx.lists["skills"]), (", did you mean %r?" % near) if near else ""))
            else:
                fv.e(P(p, "skill"), "type", "skill must be a string")
            cur = {"atk": atk, "reach": reach, "cost": cost, "glow": glow}
            if prev is not None:
                if cur["atk"] is not None and prev["atk"] is not None and cur["atk"] <= prev["atk"]:
                    fv.e(P(p, "atk"), "tiers", "tier atk %s must be higher than the tier before (%s)" % (cur["atk"], prev["atk"]))
                if cur["cost"] is not None and prev["cost"] is not None and cur["cost"] <= prev["cost"]:
                    fv.e(P(p, "cost"), "tiers", "tier cost %s must be higher than the tier before (%s)" % (cur["cost"], prev["cost"]))
                if cur["reach"] is not None and prev["reach"] is not None and cur["reach"] < prev["reach"]:
                    fv.e(P(p, "reach"), "tiers", "tier reach %s must not be lower than the tier before (%s)" % (cur["reach"], prev["reach"]))
                if cur["glow"] is not None and prev["glow"] is not None and cur["glow"] < prev["glow"]:
                    fv.w(P(p, "glow"), "tiers", "tier glow %s is lower than the tier before (%s)" % (cur["glow"], prev["glow"]))
            else:
                if cost is not None and cost != 0:
                    fv.w(P(p, "cost"), "tiers", "tier 0 should cost 0 (the hero owns it at the start)")
                if atk is not None and abs(atk - 1.0) > 0.001:
                    fv.w(P(p, "atk"), "tiers", "tier 0 atk should be 1.0 (the base of all damage numbers)")
                if reach is not None and abs(reach - 1.0) > 0.001:
                    fv.w(P(p, "reach"), "tiers", "tier 0 reach should be 1.0")
            prev = cur
        if len(tiers) == 4 and all(isinstance(t, dict) for t in tiers):
            if len({json.dumps([t.get("tint"), t.get("glow")], sort_keys=True) for t in tiers}) == 1:
                fv.w("tiers", "tiers", "all four tiers have the same tint and glow: tiers change ornament, tint and glow (ARCHITECTURE 5)")
    # mesh files
    missing_meshes = []
    for suffix in ([""] + (["_l"] if data.get("dual") is True else [])):
        for ext in (".bin", ".json"):
            ap = os.path.join(ctx.assets, "weapons", "%s%s%s" % (wi.id, suffix, ext))
            if not os.path.isfile(ap):
                missing_meshes.append(os.path.basename(ap))
    if missing_meshes:
        asset_missing(fv, "", "weapon mesh files (%s)" % ", ".join(missing_meshes), os.path.join(ctx.assets, "weapons"))
    fv.flush()
    return wi


# --------------------------------------------------------------------------------------------------------------------
# index.json
# --------------------------------------------------------------------------------------------------------------------


class IndexInfo:
    def __init__(self):
        self.groups = {}
        self.campaigns = []
        self.ok = False
        self.file = ""


def check_index(ctx, path):
    ii = IndexInfo()
    ii.file = ctx.rel(path)
    fv = FV(ctx, ii.file)
    if not os.path.isfile(path):
        fv.e("", "missing-file", "data/index.json does not exist")
        return ii
    data = load_json(ctx, path)
    if data is None:
        return ii
    if not isinstance(data, dict):
        fv.e("", "type", "index.json must contain one JSON object")
        return ii
    absent = []
    heroes = want(fv, data, "heroes", "dict", "", collect=absent)
    camps = want(fv, data, "campaigns", "list", "", collect=absent)
    if absent:
        fv.e("", "missing", "required key(s) absent: %s" % ", ".join(absent))
    for k in data:
        if k not in ("heroes", "campaigns"):
            fv.w(P("", k), "unknown-key", "unknown top-level key %r in index.json (known: heroes, campaigns)" % k)
    seen = {}
    if heroes is not None:
        for grp, lst in heroes.items():
            gp = P("heroes", grp)
            if grp not in ctx.sets["index_groups"]:
                fv.w(gp, "unknown-value", "unknown hero group %r (groups: %s)" % (grp, " ".join(ctx.lists["index_groups"])))
            if not isinstance(lst, list):
                fv.e(gp, "type", "hero group must be an array of ids")
                continue
            ids = []
            for i, hid in enumerate(lst):
                p = P(gp, i)
                if not (isinstance(hid, str) and NAME_RE.match(hid)):
                    fv.e(p, "type", "hero id must be a lowercase id string, found %r" % (hid,))
                    continue
                if hid in seen:
                    fv.e(p, "duplicate", "hero %r appears twice (also in %s)" % (hid, seen[hid]))
                    continue
                seen[hid] = gp
                ids.append(hid)
            ii.groups[grp] = ids
        for grp, n in ctx.counts.items():
            have = len(ii.groups.get(grp, []))
            if ctx.expect_all and have != n:
                fv.e(P("heroes", grp), "count", "%s needs %d playable heroes, index lists %d" % (grp, n, have))
    if camps is not None:
        seen_c = set()
        for i, cid in enumerate(camps):
            p = P("campaigns", i)
            if not (isinstance(cid, str) and NAME_RE.match(cid)):
                fv.e(p, "type", "campaign id must be a lowercase id string, found %r" % (cid,))
                continue
            if cid in seen_c:
                fv.e(p, "duplicate", "campaign %r appears twice" % cid)
                continue
            seen_c.add(cid)
            ii.campaigns.append(cid)
        if ctx.expect_all and len(ii.campaigns) != ctx.n_campaigns:
            fv.e("campaigns", "count", "the game needs %d campaigns in order, index lists %d" % (ctx.n_campaigns, len(ii.campaigns)))
    ii.ok = True
    fv.flush()
    return ii


# --------------------------------------------------------------------------------------------------------------------
# Cross references between heroes, weapons, index
# --------------------------------------------------------------------------------------------------------------------


def cross_check(ctx, ii, heroes, weapons, hero_files, weapon_files):
    idx_fv = FV(ctx, ii.file or "next/game/data/index.json")
    index_ids = {}
    for grp, ids in ii.groups.items():
        for hid in ids:
            index_ids[hid] = grp
    if ii.ok:
        missing = [h for h in index_ids if h not in hero_files]
        if missing:
            idx_fv.e("heroes", "missing-file", "%d hero file(s) listed in the index do not exist yet in data/heroes/: %s" % (len(missing), ", ".join(missing)))
        for stem, f in hero_files.items():
            if stem not in index_ids and not stem.startswith("officer_"):
                FV(ctx, ctx.rel(f)).e("", "not-in-index", "hero %r is not listed in data/index.json" % stem)
    for hid, hi in heroes.items():
        fv = FV(ctx, hi.file)
        d = hi.data
        if not isinstance(d, dict):
            continue
        grp = index_ids.get(hid)
        kg = d.get("kingdom")
        if grp is not None and isinstance(kg, str):
            if kg != grp and not (grp == "other" and kg in ("other", "qun")):
                fv.e("kingdom", "kingdom", "kingdom %r does not match the index group %r" % (kg, grp))
        if hid.startswith("officer_"):
            continue
        lacking = [what for sub, what in (("heroes", "hero mesh assets/heroes/%s.*" % hid), ("ui/portraits", "portrait assets/ui/portraits/%s.*" % hid))
                   if not glob.glob(os.path.join(ctx.assets, sub, hid + "*"))]
        if lacking:
            asset_missing(fv, "", " and ".join(lacking), os.path.join(ctx.assets, "heroes"))
        wid = d.get("weapon")
        if isinstance(wid, str):
            if wid != hid:
                fv.w("weapon", "weapon-id", "hero.weapon is %r; the contract names weapon files after the hero (data/weapons/%s.json)" % (wid, hid))
            if wid not in weapon_files:
                fv.e("weapon", "missing-file", "weapon file data/weapons/%s.json does not exist" % wid)
            else:
                wi = weapons.get(wid)
                if wi is not None and isinstance(wi.data, dict):
                    if wi.data.get("hero") != hid:
                        FV(ctx, wi.file).e("hero", "weapon-hero", "weapon.hero is %r but hero %r uses this weapon" % (wi.data.get("hero"), hid))
                    st, grip = d.get("stance"), wi.data.get("grip")
                    if isinstance(st, str) and isinstance(grip, str) and st in STANCE_GRIP and grip not in STANCE_GRIP[st]:
                        fv.w("stance", "stance-grip", "stance %r does not fit the weapon grip %r (expected %s)" % (st, grip, "/".join(STANCE_GRIP[st])))
                    # hero element vs weapon: informational only
    for wid, f in weapon_files.items():
        if not any(isinstance(h.data, dict) and h.data.get("weapon") == wid for h in heroes.values()) and (wid in index_ids or not heroes):
            pass
        if wid not in heroes and wid not in {h.data.get("weapon") for h in heroes.values() if isinstance(h.data, dict)}:
            FV(ctx, ctx.rel(f)).w("", "orphan", "no hero uses weapon %r" % wid)


# --------------------------------------------------------------------------------------------------------------------
# Uniqueness (form, time, effect) and balance
# --------------------------------------------------------------------------------------------------------------------

SAMPLES = 9


def move_form(hi, mid, ctx_sets):
    """Pose samples of a move: {name: flat list of SAMPLES x 3 floats} for the form joints, the IK entries (x60: metres to
    degree-like units) and 'lift' (x40), plus the set of names the move keys explicitly. None when the move has no keys."""
    mi = hi.moves.get(mid)
    if not mi or not mi.get("keys") or mi.get("dur") is None:
        return None
    guard = clean_pose(hi.data.get("guard_pose"), ctx_sets["joints3"], ctx_sets["joints1"], ctx_sets["ik3"], ctx_sets["ik1"])
    names = FORM_JOINTS + IK_FORM
    out = {n: [] for n in names + ["lift"]}
    dur = mi["dur"]
    for s in range(SAMPLES):
        t = dur * s / (SAMPLES - 1)
        j, spin, lift = sample_pose(mi["keys"], t, guard)
        for n in names:
            v = j.get(n)
            k = 60.0 if n in IK_FORM else 1.0
            if isinstance(v, list):
                out[n].extend(k * q for q in v)
            elif is_num(v):
                out[n].extend([k * v, 0.0, 0.0])
            else:
                out[n].extend([0.0, 0.0, 0.0])
        out["lift"].extend([lift * 40.0, 0.0, 0.0])
    keyed = set()
    for k in mi["keys"]:
        keyed.update(n for n in k["pose"] if n in out)
        if k.get("lift"):
            keyed.add("lift")
    return {"v": out, "keyed": keyed}


def form_distance(fa, fb):
    """Mean absolute difference (degree-like units) over the components of the joints that either move keys explicitly."""
    names = fa["keyed"] | fb["keyed"]
    if not names:
        return None
    tot, n = 0.0, 0
    for name in names:
        va, vb = fa["v"][name], fb["v"][name]
        tot += sum(abs(x - y) for x, y in zip(va, vb))
        n += len(va)
    return tot / n


FORM_JOINTS = ["spine", "head", "ua_r", "la_r", "ua_l", "la_l", "ul_r", "ll_r", "ul_l", "ll_l", "sword", "pelvis_rot"]


def timing_sig(hi, mid):
    mi = hi.moves.get(mid)
    if not mi or mi.get("dur") is None:
        return None
    c = mi.get("cancel")
    return [mi["dur"], (c if c is not None and c < 90 else mi["dur"])] + [h[0] for h in mi["hits"]]


def timing_close(a, b, tol=0.03):
    if a is None or b is None or len(a) != len(b):
        return False
    return all(abs(x - y) <= tol * max(abs(x), abs(y), 0.2) for x, y in zip(a, b))


def hero_fx_set(hi):
    s = set()
    for mi in hi.moves.values():
        for x in mi.get("fxsig", []):
            s.add(x)
    return s


def check_uniqueness(ctx, heroes, verbose=False):
    ids = sorted(h for h, hi in heroes.items() if hi.ok and isinstance(hi.data, dict) and hi.moves)
    forms = {}
    for hid in ids:
        hi = heroes[hid]
        forms[hid] = {mid: move_form(hi, mid, ctx.sets) for mid in REQUIRED_MOVES if mid in hi.moves}
    ranking = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            ha, hb = heroes[a], heroes[b]
            fa, fb = FV(ctx, ha.file), FV(ctx, hb.file)
            common = [m for m in REQUIRED_MOVES if forms[a].get(m) and forms[b].get(m)]
            if not common:
                continue
            exact, near, same_time = [], [], []
            dists = []
            for mid in common:
                d = form_distance(forms[a][mid], forms[b][mid])
                if d is None:
                    continue
                dists.append(d)
                ka = json.dumps(ha.moves[mid]["raw_keys"], sort_keys=True)
                kb = json.dumps(hb.moves[mid]["raw_keys"], sort_keys=True)
                if ka == kb:
                    exact.append(mid)
                elif d < 5.0:
                    near.append(mid)
                if timing_close(timing_sig(ha, mid), timing_sig(hb, mid)):
                    same_time.append(mid)
            for mid in exact:
                msg = "move %s has exactly the same keys as hero %s (copy and recolor is not allowed)"
                fa.e(P("moves", mid) + ".keys", "dup-keys", msg % (mid, b))
                fb.e(P("moves", mid) + ".keys", "dup-keys", msg % (mid, a))
            n = len(common)
            if len(near) + len(exact) >= max(3, int(0.3 * n)) and (near or exact):
                msg = "%d of %d moves have almost the same poses as hero %s (%s)"
                fa.e("moves", "dup-form", msg % (len(near) + len(exact), n, b, " ".join(exact + near)))
                fb.e("moves", "dup-form", msg % (len(near) + len(exact), n, a, " ".join(exact + near)))
            elif near:
                for mid in near:
                    fa.w(P("moves", mid) + ".keys", "near-form", "move %s is nearly the same pose sequence as %s of hero %s (mean difference below 5 degrees)" % (mid, mid, b))
                    fb.w(P("moves", mid) + ".keys", "near-form", "move %s is nearly the same pose sequence as %s of hero %s (mean difference below 5 degrees)" % (mid, mid, a))
            if len(same_time) >= max(4, int(0.6 * n)):
                msg = "%d of %d moves have the same timing (dur, cancel, hit times) as hero %s"
                sev = fa.e if len(same_time) >= int(0.9 * n) else fa.w
                sev("moves", "dup-timing", msg % (len(same_time), n, b))
                (fb.e if len(same_time) >= int(0.9 * n) else fb.w)("moves", "dup-timing", msg % (len(same_time), n, a))
            sa, sb = hero_fx_set(ha), hero_fx_set(hb)
            jac = (len(sa & sb) / len(sa | sb)) if (sa | sb) else 0.0
            mfa = tuple(ha.moves["MF"]["fxsig"]) if "MF" in ha.moves else None
            mfb = tuple(hb.moves["MF"]["fxsig"]) if "MF" in hb.moves else None
            if mfa and mfa == mfb and len(mfa) >= 2:
                fa.e("moves.MF.fx", "dup-fx", "the finisher has the same effect list as hero %s" % b)
                fb.e("moves.MF.fx", "dup-fx", "the finisher has the same effect list as hero %s" % a)
            if jac >= 0.8 and len(sa | sb) >= 5:
                fa.w("moves", "near-fx", "%d%% of all effects are shared with hero %s" % (100 * jac, b))
                fb.w("moves", "near-fx", "%d%% of all effects are shared with hero %s" % (100 * jac, a))
            ranking.append(((sum(dists) / len(dists)) if dists else 99.0, a, b, len(exact), len(near), len(same_time), jac, n))
    # appearance, palette, weapon model, names
    seen = {}
    for hid in ids:
        d = heroes[hid].data
        fv = FV(ctx, heroes[hid].file)
        ap = d.get("appearance")
        if isinstance(ap, dict) and ap:
            base = json.dumps({k: v for k, v in ap.items() if k != "materials"}, sort_keys=True)
            full = json.dumps(ap, sort_keys=True)
            for key, prev in (("ap_full", full), ("ap_base", base)):
                other = seen.get((key, prev))
                if other is not None:
                    FV(ctx, heroes[hid].file).e("appearance", "dup-appearance", "appearance is %s hero %s%s" % ("identical to" if key == "ap_full" else "the same (except materials) as", other, "" if key == "ap_full" else ": silhouette must differ first, then color"))
                    break
                seen[(key, prev)] = hid
        pal = d.get("palette")
        if isinstance(pal, dict) and "main" in pal and "accent" in pal:
            key = ("pal", str(pal.get("main")).lower(), str(pal.get("accent")).lower())
            if key in seen:
                fv.w("palette", "dup-palette", "palette main and accent equal those of hero %s" % seen[key])
            else:
                seen[key] = hid
        for fld in ("name", "name_cn", "title"):
            v = d.get(fld)
            if isinstance(v, str):
                key = (fld, v.strip().lower())
                if key in seen:
                    fv.e(fld, "dup-text", "%s %r is also used by hero %s" % (fld, v, seen[key]))
                else:
                    seen[key] = hid
    ranking.sort()
    ctx.stats["similarity"] = ranking
    return ranking


def check_balance(ctx, heroes, weapons):
    rows = []
    for hid, hi in sorted(heroes.items()):
        if not hi.ok or not hi.moves or not isinstance(hi.data, dict):
            continue
        st = hi.data.get("stats") if isinstance(hi.data.get("stats"), dict) else {}
        atk = st.get("atk") if is_num(st.get("atk")) else 1.0
        best = getattr(hi, "best", {"dps": 0.0})
        light = getattr(hi, "light_chain", {"dps": 0.0})
        reach = max([mi.get("reach", 0.0) for m, mi in hi.moves.items() if mi.get("kind") in ("light", "heavy")] + [0.0])
        mu = hi.moves.get("MU", {}).get("total", 0.0) or 0.0
        mf = hi.moves.get("MF", {}).get("total", 0.0) or 0.0
        rows.append({"id": hid, "dps": best["dps"] * atk, "light_dps": light["dps"] * atk, "reach": reach, "mu": mu, "mf": mf,
                     "chain": getattr(hi, "longest", {}).get("n", 0), "chain_t": getattr(hi, "longest", {}).get("time", 0.0), "best_path": "->".join(best.get("path", []))})
    ctx.stats["balance"] = rows
    if len(rows) < 8:
        return          # the median of a few heroes says nothing
    for key, label, tol in (("dps", "best-chain damage per second", 0.40), ("light_dps", "light-chain damage per second", 0.40),
                            ("reach", "longest reach", 0.50), ("mf", "finisher damage", 0.60)):
        vals = sorted(r[key] for r in rows if r[key] > 0)
        if len(vals) < 3:
            continue
        med = vals[len(vals) // 2] if len(vals) % 2 else 0.5 * (vals[len(vals) // 2 - 1] + vals[len(vals) // 2])
        for r in rows:
            if r[key] > 0 and abs(r[key] - med) > tol * med:
                FV(ctx, heroes[r["id"]].file).w("moves", "balance-outlier", "%s %.1f is %d%% %s the median %.1f of all heroes" % (label, r[key], round(100 * abs(r[key] - med) / med), "above" if r[key] > med else "below", med))


# --------------------------------------------------------------------------------------------------------------------
# Map geometry: obstacles, flood fill
# --------------------------------------------------------------------------------------------------------------------

WALL_THICK = {"rammed": 3.0, "brick": 3.0, "stone": 3.0, "palisade": 0.7, "fence": 0.3, "ruin": 3.0}
GATE_WIDTH = {"great": 10.0, "town": 7.0, "small": 4.0, "postern": 2.5}
BODY_PAD = 0.5


def _seg_dist(px, pz, x0, z0, x1, z1):
    """Distance from points (arrays) to segment."""
    import numpy as np
    dx, dz = x1 - x0, z1 - z0
    l2 = dx * dx + dz * dz
    if l2 < 1e-12:
        return np.hypot(px - x0, pz - z0)
    t = np.clip(((px - x0) * dx + (pz - z0) * dz) / l2, 0.0, 1.0)
    return np.hypot(px - (x0 + t * dx), pz - (z0 + t * dz))


def _pt_seg_dist(px, pz, x0, z0, x1, z1):
    dx, dz = x1 - x0, z1 - z0
    l2 = dx * dx + dz * dz
    if l2 < 1e-12:
        return math.hypot(px - x0, pz - z0)
    t = max(0.0, min(1.0, ((px - x0) * dx + (pz - z0) * dz) / l2))
    return math.hypot(px - (x0 + t * dx), pz - (z0 + t * dz))


def _pt_in_poly(px, pz, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if (zi > pz) != (zj > pz) and px < (xj - xi) * (pz - zi) / (zj - zi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _vec2_list(v):
    if isinstance(v, list) and all(KIND_OK["vec2"](p) for p in v):
        return [(float(p[0]), float(p[1])) for p in v]
    return None


class Obstacles:
    """Solid parts of a map: wall capsules, mound circles, water. Built from the `map` block; tolerant of bad data."""

    def __init__(self, mp):
        self.half = (100.0, 80.0)
        size = mp.get("size") if isinstance(mp, dict) else None
        if KIND_OK["vec2"](size):
            self.half = (size[0] / 2.0, size[1] / 2.0)
        self.circles = []      # (x, z, r, label)
        self.walls = []        # dicts: pts, hw, gates [(center_m, width, id)], broken [(m0, m1)], id
        self.water = []        # dicts: kind 'poly'|'capsule', geometry, shallow
        self.ways = []         # capsules (x0,z0,x1,z1,hw)
        self.gate_ids = {}     # id -> initially open
        self.solid_landmarks = []
        if not isinstance(mp, dict):
            return
        for t in as_list(mp.get("terrain")):
            if isinstance(t, dict) and t.get("type") == "mound" and KIND_OK["vec2"](t.get("pos")) and is_num(t.get("radius")):
                self.circles.append((t["pos"][0], t["pos"][1], float(t["radius"]), "mound"))
        for lst_key in ("landmarks", "props"):
            for it in as_list(mp.get(lst_key)):
                if isinstance(it, dict) and it.get("solid") is True and KIND_OK["vec2"](it.get("pos")) and is_num(it.get("r")):
                    self.circles.append((it["pos"][0], it["pos"][1], float(it["r"]), "solid %s" % (it.get("id") or it.get("type"))))
        for w in as_list(mp.get("walls")):
            pts = _vec2_list(w.get("path")) if isinstance(w, dict) else _vec2_list(w)
            if not pts or len(pts) < 2:
                continue
            wd = w if isinstance(w, dict) else {}
            style = wd.get("style") if isinstance(wd.get("style"), str) else "rammed"
            thick = wd.get("thick") if is_num(wd.get("thick")) else WALL_THICK.get(style, 3.0)
            cum = [0.0]
            for i in range(1, len(pts)):
                cum.append(cum[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
            total = cum[-1]
            gates = []
            for g in as_list(wd.get("gates")):
                if not isinstance(g, dict) or "at" not in g:
                    continue
                at = g["at"]
                if is_int(at):
                    c = cum[min(max(at, 0), len(pts) - 1)]
                elif is_num(at):
                    c = min(max(float(at), 0.0), 1.0) * total
                else:
                    continue
                gid = g.get("id") if isinstance(g.get("id"), str) else None
                width = GATE_WIDTH.get(g["kind"] if isinstance(g.get("kind"), str) else "", 7.0)
                gates.append((c, width, gid))
                if gid:
                    self.gate_ids[gid] = bool(g.get("open") is True)
            broken = []
            for b in as_list(wd.get("broken")):
                if isinstance(b, list) and len(b) == 2 and all(is_num(x) for x in b):
                    broken.append((b[0] * total, b[1] * total))
            self.walls.append({"pts": pts, "cum": cum, "hw": float(thick) / 2.0, "gates": gates, "broken": broken, "id": wd.get("id")})
        for wt in as_list(mp.get("water")):
            if not isinstance(wt, dict):
                continue
            shallow = wt.get("shallow") is True
            for w in as_list(wt.get("ways")):
                if isinstance(w, list) and len(w) == 5 and all(is_num(x) for x in w):
                    self.ways.append(tuple(float(x) for x in w))
            kind = wt.get("kind")
            if kind == "river":
                pts = _vec2_list(wt.get("path"))
                if pts and len(pts) >= 2 and is_num(wt.get("width")):
                    self.water.append({"type": "river", "pts": pts, "hw": float(wt["width"]) / 2.0, "shallow": shallow})
            elif kind in ("lake", "marsh"):
                poly = _vec2_list(wt.get("poly"))
                if poly and len(poly) >= 3:
                    self.water.append({"type": "poly", "poly": poly, "shallow": shallow})
        for lm in as_list(mp.get("landmarks")):
            if isinstance(lm, dict) and lm.get("type") in ("bridge_stone", "bridge_wood", "boat_bridge", "pier") and KIND_OK["vec2"](lm.get("pos")):
                params = lm.get("params") if isinstance(lm.get("params"), dict) else {}
                ln = params.get("length") if is_num(params.get("length")) else 36.0
                yaw = math.radians(lm.get("yaw")) if is_num(lm.get("yaw")) else 0.0
                dx, dz = math.sin(yaw) * ln / 2.0, math.cos(yaw) * ln / 2.0
                x, z = lm["pos"]
                self.ways.append((x - dx, z - dz, x + dx, z + dz, 3.5))

    def wall_segments(self, open_gates):
        """Capsules (x0, z0, x1, z1, hw, id) of walls after removing breaches and the gates in `open_gates` (a set of ids, '*' = all)."""
        out = []
        for w in self.walls:
            cuts = list(w["broken"])
            for c, width, gid in w["gates"]:
                if "*" in open_gates or (gid is not None and gid in open_gates):
                    cuts.append((c - width / 2.0, c + width / 2.0))
            cuts.sort()
            pts, cum = w["pts"], w["cum"]
            for i in range(1, len(pts)):
                a, b = cum[i - 1], cum[i]
                if b - a < 1e-9:
                    continue
                spans = [(a, b)]
                for c0, c1 in cuts:
                    nxt = []
                    for s0, s1 in spans:
                        if c1 <= s0 or c0 >= s1:
                            nxt.append((s0, s1))
                        else:
                            if c0 > s0:
                                nxt.append((s0, c0))
                            if c1 < s1:
                                nxt.append((c1, s1))
                    spans = nxt
                (x0, z0), (x1, z1) = pts[i - 1], pts[i]
                for s0, s1 in spans:
                    f0, f1 = (s0 - a) / (b - a), (s1 - a) / (b - a)
                    out.append((x0 + (x1 - x0) * f0, z0 + (z1 - z0) * f0, x0 + (x1 - x0) * f1, z0 + (z1 - z0) * f1, w["hw"], w["id"]))
        return out

    def blocked_at(self, x, z, open_gates=("*",), pad=0.0):
        """Label of the solid thing at the point, or None."""
        for cx, cz, r, label in self.circles:
            if math.hypot(x - cx, z - cz) < r + pad:
                return label
        for x0, z0, x1, z1, hw, wid in self.wall_segments(set(open_gates)):
            if _pt_seg_dist(x, z, x0, z0, x1, z1) < hw + pad:
                return "wall %s" % (wid or "")
        for wt in self.water:
            if wt["shallow"]:
                continue
            hit = False
            if wt["type"] == "river":
                pts = wt["pts"]
                hit = any(_pt_seg_dist(x, z, pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]) < wt["hw"] for i in range(1, len(pts)))
            else:
                hit = _pt_in_poly(x, z, wt["poly"])
            if hit and not any(_pt_seg_dist(x, z, w[0], w[1], w[2], w[3]) < w[4] for w in self.ways):
                return "water"
        return None

    def grid(self, open_gates, cell=1.0):
        """Boolean numpy grid of walkable cells. Index [iz, ix]; cell centre = (-hx + (ix + .5) * cell, -hz + (iz + .5) * cell)."""
        import numpy as np
        hx, hz = self.half
        nx, nz = int(math.ceil(2 * hx / cell)), int(math.ceil(2 * hz / cell))
        xs = -hx + (np.arange(nx) + 0.5) * cell
        zs = -hz + (np.arange(nz) + 0.5) * cell
        X, Z = np.meshgrid(xs, zs)
        blocked = np.zeros((nz, nx), dtype=bool)

        def window(x0, z0, x1, z1, r):
            ix0 = max(0, int((min(x0, x1) - r + hx) / cell) - 1)
            ix1 = min(nx, int((max(x0, x1) + r + hx) / cell) + 2)
            iz0 = max(0, int((min(z0, z1) - r + hz) / cell) - 1)
            iz1 = min(nz, int((max(z0, z1) + r + hz) / cell) + 2)
            return ix0, ix1, iz0, iz1

        for cx, cz, r, _ in self.circles:
            ix0, ix1, iz0, iz1 = window(cx, cz, cx, cz, r + BODY_PAD)
            if ix0 < ix1 and iz0 < iz1:
                sub = np.hypot(X[iz0:iz1, ix0:ix1] - cx, Z[iz0:iz1, ix0:ix1] - cz) < r + BODY_PAD
                blocked[iz0:iz1, ix0:ix1] |= sub
        for x0, z0, x1, z1, hw, _ in self.wall_segments(set(open_gates)):
            r = hw + BODY_PAD
            ix0, ix1, iz0, iz1 = window(x0, z0, x1, z1, r)
            if ix0 < ix1 and iz0 < iz1:
                blocked[iz0:iz1, ix0:ix1] |= _seg_dist(X[iz0:iz1, ix0:ix1], Z[iz0:iz1, ix0:ix1], x0, z0, x1, z1) < r
        wmask = np.zeros((nz, nx), dtype=bool)
        for wt in self.water:
            if wt["shallow"]:
                continue
            if wt["type"] == "river":
                pts = wt["pts"]
                for i in range(1, len(pts)):
                    (x0, z0), (x1, z1) = pts[i - 1], pts[i]
                    ix0, ix1, iz0, iz1 = window(x0, z0, x1, z1, wt["hw"] + 1)
                    if ix0 < ix1 and iz0 < iz1:
                        wmask[iz0:iz1, ix0:ix1] |= _seg_dist(X[iz0:iz1, ix0:ix1], Z[iz0:iz1, ix0:ix1], x0, z0, x1, z1) < wt["hw"]
            else:
                poly = wt["poly"]
                px = [p[0] for p in poly]
                pz = [p[1] for p in poly]
                ix0, ix1, iz0, iz1 = window(min(px), min(pz), max(px), max(pz), 1)
                if ix0 < ix1 and iz0 < iz1:
                    sx, sz = X[iz0:iz1, ix0:ix1], Z[iz0:iz1, ix0:ix1]
                    inside = np.zeros(sx.shape, dtype=bool)
                    j = len(poly) - 1
                    for i in range(len(poly)):
                        xi, zi = poly[i]
                        xj, zj = poly[j]
                        cond = ((zi > sz) != (zj > sz)) & (sx < (xj - xi) * (sz - zi) / (zj - zi + 1e-12) + xi)
                        inside ^= cond
                        j = i
                    wmask[iz0:iz1, ix0:ix1] |= inside
        for x0, z0, x1, z1, hw in self.ways:
            ix0, ix1, iz0, iz1 = window(x0, z0, x1, z1, hw + 1)
            if ix0 < ix1 and iz0 < iz1:
                wmask[iz0:iz1, ix0:ix1] &= ~(_seg_dist(X[iz0:iz1, ix0:ix1], Z[iz0:iz1, ix0:ix1], x0, z0, x1, z1) < hw + BODY_PAD)
        blocked |= wmask
        return ~blocked, (hx, hz, cell, nx, nz)

    @staticmethod
    def flood(free, meta, sx, sz):
        """4-connected flood fill from world point (sx, sz) by row runs and union-find.
        Returns a bool grid of reached cells (or None if the start is blocked)."""
        import numpy as np
        hx, hz, cell, nx, nz = meta
        ix, iz = int((sx + hx) / cell), int((sz + hz) / cell)
        if not (0 <= ix < nx and 0 <= iz < nz):
            return None
        if not free[iz, ix]:
            best = None
            for r in range(1, 4):
                for dz in range(-r, r + 1):
                    for dx in range(-r, r + 1):
                        jx, jz = ix + dx, iz + dz
                        if 0 <= jx < nx and 0 <= jz < nz and free[jz, jx]:
                            best = (jx, jz)
                            break
                    if best:
                        break
                if best:
                    break
            if not best:
                return None
            ix, iz = best
        runs = []          # (row, x0, x1) with x1 exclusive
        rows = []          # per row: list of run ids
        for z in range(nz):
            row = free[z]
            if not row.any():
                rows.append([])
                continue
            d = np.diff(np.concatenate(([0], row.view(np.uint8), [0])).astype(np.int8))
            starts = np.flatnonzero(d == 1).tolist()
            ends = np.flatnonzero(d == -1).tolist()
            ids = []
            for a, b in zip(starts, ends):
                ids.append(len(runs))
                runs.append((z, a, b))
            rows.append(ids)
        parent = list(range(len(runs)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for z in range(1, nz):
            prev, cur = rows[z - 1], rows[z]
            if not prev or not cur:
                continue
            i = j = 0
            while i < len(prev) and j < len(cur):
                _, a0, a1 = runs[prev[i]]
                _, b0, b1 = runs[cur[j]]
                if a0 < b1 and b0 < a1:
                    ra, rb = find(prev[i]), find(cur[j])
                    if ra != rb:
                        parent[ra] = rb
                if a1 < b1:
                    i += 1
                else:
                    j += 1
        start_run = next(i for i in rows[iz] if runs[i][1] <= ix < runs[i][2])
        comp = find(start_run)
        out = np.zeros((nz, nx), dtype=bool)
        for i, (z, a, b) in enumerate(runs):
            if find(i) == comp:
                out[z, a:b] = True
        return out

    @staticmethod
    def reached(reach, meta, x, z, radius=0.0):
        hx, hz, cell, nx, nz = meta
        r = int(math.ceil(max(radius, 1.5) / cell))
        ix, iz = int((x + hx) / cell), int((z + hz) / cell)
        for dz in range(-r, r + 1):
            for dx in range(-r, r + 1):
                jx, jz = ix + dx, iz + dz
                if 0 <= jx < nx and 0 <= jz < nz and reach[jz, jx] and math.hypot(dx, dz) * cell <= max(radius, 1.5) + 0.8:
                    return True
        return False


# --------------------------------------------------------------------------------------------------------------------
# Campaign file
# --------------------------------------------------------------------------------------------------------------------

CAMPAIGN_REQ = [("id", "id"), ("order", "int"), ("title", "str+"), ("title_cn", "str+"), ("year", "int"), ("place", "str+"),
                ("kingdom", "str+"), ("default_heroes", "list"), ("intro", "list"), ("outro_win", "list"), ("outro_lose", "list"),
                ("map", "dict"), ("start", "dict"), ("soldiers", "dict"), ("bases", "list"), ("officers", "list"),
                ("objectives", "list"), ("lose", "list"), ("events", "list"), ("rewards", "dict"), ("par", "dict")]
CAMPAIGN_OPT = {"geo", "notes", "briefing", "tips", "difficulty", "enemy_kingdom"}
MAP_KEYS = {"theme", "size", "seed", "time", "sky", "sun", "fog", "weather", "ground", "terrain", "roads", "water", "walls",
            "landmarks", "props", "fires", "music", "ambience", "areas", "nav", "walls_nav", "exposure", "notes"}
OFFICER_KEYS = {"id", "hero", "generic", "team", "pos", "level", "ai", "boss", "arrive", "lines", "captain_of", "hp_mult", "notes", "mount"}
BASE_KEYS = {"id", "name", "pos", "radius", "owner", "captain", "style", "gate", "notes"}
OBJ_KEYS = {"id", "text", "type", "target", "count", "time", "main", "after", "since", "to", "pos", "area", "goal", "ally", "escort",
            "who", "mode", "radius", "notes"}
LINE_MAX = 90
GATE_ID_KEYS = ("id", "gate")


WHEN_PARAMS = {"start": set(), "time": {"t", "time", "every"}, "kos": {"count"}, "enter": {"area", "pos", "radius", "r"},
               "hp_below": {"ratio", "target"}, "objective": {"id"}, "officer_dead": {"id", "team"}, "base_captured": {"id", "team"}}


class CampInfo:
    def __init__(self, cid, data, file):
        self.id = cid
        self.data = data
        self.file = file


def _p2(v):
    return (float(v[0]), float(v[1])) if KIND_OK["vec2"](v) else None


def text_lines(fv, v, path, minimum, maximum, what):
    if not isinstance(v, list):
        return
    if len(v) < minimum:
        fv.e(path, "text", "%s needs at least %d line(s), found %d" % (what, minimum, len(v)))
    if maximum and len(v) > maximum:
        fv.w(path, "text", "%s has %d paragraphs (expected %d-%d)" % (what, len(v), minimum, maximum))
    for i, s in enumerate(v):
        p = P(path, i)
        if not isinstance(s, str) or not s.strip():
            fv.e(p, "type", "text line must be a non-empty string")
        elif len(s) > 220:
            fv.e(p, "text", "text line is %d characters long (limit 90, hard limit 220)" % len(s))
        elif len(s) > LINE_MAX:
            fv.w(p, "text", "text line is %d characters long (limit %d)" % (len(s), LINE_MAX))


def _team_val(v):
    """Normalized team of a team value: 0, 1 or None."""
    if v in (0, "0", "player", "ally"):
        return 0
    if v in (1, "1", "enemy"):
        return 1
    return None


class CampaignChecker:
    def __init__(self, ctx, filepath, data, stem, hero_ids, campaign_ids, order_expected):
        self.ctx = ctx
        self.file = ctx.rel(filepath)
        self.fv = FV(ctx, self.file)
        self.d = data
        self.stem = stem
        self.hero_ids = hero_ids
        self.campaign_ids = campaign_ids
        self.order_expected = order_expected
        self.officers = {}     # id -> (def, path)
        self.bases = {}        # id -> (def, path)
        self.areas = {}        # id -> (pos, radius)
        self.gates = {}        # id -> initially open
        self.obj_ids = set()
        self.added_obj_ids = set()
        self.spawned = set()   # officer ids spawned by events
        self.opened_gates = set()
        self.obst = Obstacles({})
        self.size = (200.0, 160.0)
        self.points = []       # (path, (x, z), label, radius) to test for reachability
        self.lose_timer = None
        self.size_bad = False
        self.start_bad = False
        self.unread = {}       # (what, key) -> [paths]: keys that nothing reads, reported once per key at the end
        self.info = CampInfo(stem, data, self.file)

    # ---------------------------------------------------------------- helpers
    def e(self, path, code, msg):
        self.fv.e(path, code, msg)

    def w(self, path, code, msg):
        self.fv.w(path, code, msg)

    def in_bounds(self, p, margin=0.0):
        return abs(p[0]) <= self.size[0] / 2.0 - margin and abs(p[1]) <= self.size[1] / 2.0 - margin

    def point(self, path, v, label, reach=True, edge_warn=True, radius=0.0, blocked_is_warning=False, check_blocked=True):
        """Validate a [x, z] position: shape, bounds, solid obstacles. Registers it for the reachability pass."""
        if not KIND_OK["vec2"](v):
            self.e(path, "type", "%s position must be [x, z] (two numbers)" % label)
            return None
        p = (float(v[0]), float(v[1]))
        if self.size_bad:
            return p
        if not self.in_bounds(p):
            self.e(path, "bounds", "%s %s is outside the map (x +-%g, z +-%g)" % (label, list(v), self.size[0] / 2, self.size[1] / 2))
            return p
        if edge_warn and not self.in_bounds(p, 2.0):
            self.w(path, "bounds", "%s %s is within 2 m of the map edge" % (label, list(v)))
        what = self.obst.blocked_at(p[0], p[1], open_gates=("*",), pad=0.3) if check_blocked else None
        if what:
            (self.w if blocked_is_warning else self.e)(path, "blocked", "%s %s is inside %s" % (label, list(v), what))
        elif reach:
            self.points.append((path, p, label, radius))
        return p

    def resolve_area(self, spec):
        """-> (pos, radius) or None. spec: area id, [x, z(, r)], {pos, radius}."""
        if isinstance(spec, str):
            return self.areas.get(spec)
        if isinstance(spec, list) and len(spec) in (2, 3) and all(is_num(x) for x in spec):
            return ((float(spec[0]), float(spec[1])), float(spec[2]) if len(spec) == 3 else 6.0)
        if isinstance(spec, dict) and KIND_OK["vec2"](spec.get("pos")):
            return (_p2(spec["pos"]), float(spec.get("radius", spec.get("r", 6.0))) if is_num(spec.get("radius", spec.get("r", 6.0))) else 6.0)
        return None

    def officer_team(self, oid):
        o = self.officers.get(oid)
        return _team_val(o[0].get("team", "enemy")) if o else None

    def id_list(self, v):
        if isinstance(v, str):
            return [v] if v else []
        if isinstance(v, list):
            return [x for x in v if isinstance(x, str)]
        return []

    def unk(self, d, known, path, what):
        """Record keys of `d` outside `known`; reported once per key at the end (flush_unread)."""
        if isinstance(d, dict):
            for k in d:
                if k not in known:
                    group = what.split(" ", 1)[0] if what.startswith(("action ", "when ")) else what
                    self.unread.setdefault((group, k), []).append((P(path, k), what))

    def flush_unread(self):
        for (group, k), items in sorted(self.unread.items()):
            paths = [x[0] for x in items]
            kinds = sorted({x[1].split(" ", 1)[1] for x in items if " " in x[1]})
            more = " (%d places, first here)" % len(paths) if len(paths) > 1 else ""
            where = (" of %s%s" % (group, "s " + ", ".join(kinds) if group == "action" and len(kinds) > 1 else (" " + kinds[0] if kinds else "")))
            if group == "action":
                self.w(paths[0], "unread-param", "param %r%s is not read by the Director (an engine request that is not built yet, or a typo)%s" % (k, where, more))
            elif group == "when":
                self.w(paths[0], "unread-param", "param %r%s trigger is not read by the Director%s" % (k, where, more))
            else:
                self.w(paths[0], "unknown-key", "unknown key %r in %s (an engine request, or a typo)%s" % (k, group, more))
        self.unread = {}

    # ---------------------------------------------------------------- top level
    def run(self):
        d, fv = self.d, self.fv
        if not isinstance(d, dict):
            self.e("", "type", "a campaign file must contain one JSON object")
            return self.info
        absent = []
        for k, kind in CAMPAIGN_REQ:
            want(fv, d, k, kind, "", collect=absent)
        if absent:
            self.e("", "missing", "%d required key(s) are absent: %s" % (len(absent), ", ".join(absent)))
        unknown_keys(fv, d, {k for k, _ in CAMPAIGN_REQ} | CAMPAIGN_OPT, "", "campaign")
        cid = d.get("id")
        if isinstance(cid, str):
            self.info.id = cid
            if cid != self.stem:
                self.e("id", "id", "id %r does not match the file name %r" % (cid, self.stem + ".json"))
        order = d.get("order")
        if is_int(order):
            if order < 1 or order > self.ctx.n_campaigns:
                self.e("order", "range", "order %d must be 1..%d" % (order, self.ctx.n_campaigns))
            elif self.order_expected is not None and order != self.order_expected:
                self.e("order", "order", "order is %d but index.json lists this campaign at position %d" % (order, self.order_expected))
        if self.order_expected is None and self.ctx.expect_all and self.campaign_ids:
            self.e("", "not-in-index", "campaign %r is not listed in data/index.json" % self.stem)
        yr = d.get("year")
        if is_int(yr):
            num_range(fv, yr, "year", 184, 280, what="year")
        kg = d.get("kingdom")
        if isinstance(kg, str) and kg not in self.ctx.sets["kingdoms"] | {"other", "qun"}:
            self.e("kingdom", "unknown-value", "kingdom %r is not one of wei shu wu other" % kg)
        geo = d.get("geo")
        if geo is not None and not (isinstance(geo, list) and len(geo) == 2 and all(is_num(x) for x in geo)):
            self.e("geo", "type", "geo must be [lon, lat]")
        text_lines(fv, d.get("intro"), "intro", 1, 5, "intro")
        if isinstance(d.get("intro"), list) and 0 < len(d["intro"]) < 3:
            self.w("intro", "text", "intro has %d paragraph(s) (expected 3-5)" % len(d["intro"]))
        text_lines(fv, d.get("outro_win"), "outro_win", 1, 6, "outro_win")
        text_lines(fv, d.get("outro_lose"), "outro_lose", 1, 6, "outro_lose")
        dh = d.get("default_heroes")
        if isinstance(dh, list):
            if not dh:
                self.e("default_heroes", "empty", "default_heroes needs at least one hero")
            for i, h in enumerate(dh):
                if not isinstance(h, str):
                    self.e(P("default_heroes", i), "type", "hero id must be a string")
                elif h not in self.hero_ids:
                    self.e(P("default_heroes", i), "unknown-hero", "hero %r does not exist" % h)
        mp = d.get("map")
        if isinstance(mp, dict):
            self.check_map(mp)
        else:
            self.obst = Obstacles({})
        self.collect_ids()
        self.check_start()
        self.check_soldiers()
        self.check_bases()
        self.check_officers()
        self.check_lose()
        self.check_objectives()
        self.check_events()
        self.check_rewards()
        self.check_reachability()
        self.flush_unread()
        self.fv.flush()
        return self.info

    # ---------------------------------------------------------------- map
    def check_map(self, mp):
        fv = self.fv
        ctx = self.ctx
        unknown_keys(fv, mp, MAP_KEYS, "map", "map")
        theme = want(fv, mp, "theme", "str+", "map")
        closed(fv, theme, "themes", "map.theme", "theme")
        size = want(fv, mp, "size", "vec2", "map")
        if size is not None:
            for i, s in enumerate(size):
                num_range(fv, s, P("map.size", i), 60, 600, 120, 300, what="map size")
            if all(60 <= v <= 600 for v in size):
                self.size = (float(size[0]), float(size[1]))
            else:
                self.size_bad = True
        if "seed" in mp and not is_int(mp["seed"]):
            self.e("map.seed", "type", "seed must be an integer")
        if "time" in mp:
            if isinstance(mp["time"], str):
                closed(fv, mp["time"], "times", "map.time", "time of day")
            else:
                self.e("map.time", "type", "time must be a string")
        sky = mp.get("sky", theme if isinstance(theme, str) else None)
        if isinstance(sky, str):
            if ctx.sets.get("skies") and sky not in ctx.sets["skies"]:
                self.e("map.sky", "unknown-value", "sky %r has no file in assets/world/hdri (%s)" % (sky, " ".join(sorted(ctx.sets["skies"]))))
        elif "sky" in mp:
            self.e("map.sky", "type", "sky must be a string")
        if "sun" in mp:
            sun = mp["sun"]
            if not isinstance(sun, dict):
                self.e("map.sun", "type", "sun must be an object {elev, azim, color, energy}")
            else:
                for k, lo, hi in (("elev", -20, 90), ("azim", -720, 720), ("energy", 0, 12)):
                    if k in sun:
                        if is_num(sun[k]):
                            num_range(fv, sun[k], P("map.sun", k), lo, hi, what=k)
                        else:
                            self.e(P("map.sun", k), "type", "%s must be a number" % k)
                if "color" in sun:
                    check_kind(fv, sun["color"], "color", "map.sun.color")
        if "fog" in mp:
            fog = mp["fog"]
            if not isinstance(fog, dict):
                self.e("map.fog", "type", "fog must be an object {density, color}")
            else:
                if "density" in fog:
                    if is_num(fog["density"]):
                        num_range(fv, fog["density"], "map.fog.density", 0, 0.1, 0, 0.02, what="fog density")
                    else:
                        self.e("map.fog.density", "type", "density must be a number")
                if "color" in fog:
                    check_kind(fv, fog["color"], "color", "map.fog.color")
        if "weather" in mp:
            if isinstance(mp["weather"], str):
                closed(fv, mp["weather"], "weather", "map.weather", "weather")
            else:
                self.e("map.weather", "type", "weather must be a string")
        for k, lst in (("music", "music_tracks"), ("ambience", "ambience")):
            if k in mp:
                if isinstance(mp[k], str):
                    closed(fv, mp[k], lst, "map." + k, k)
                else:
                    self.e("map." + k, "type", "%s must be a string" % k)
        for k in ("terrain", "roads", "water", "walls", "landmarks", "props", "fires"):
            if k in mp and not isinstance(mp[k], list):
                self.e("map." + k, "type", "%s must be an array" % k)
        self.obst = Obstacles(mp)
        for i, t in enumerate(as_list(mp.get("terrain"))):
            p = P("map.terrain", i)
            if not isinstance(t, dict):
                self.e(p, "type", "terrain feature must be an object")
                continue
            closed(fv, t.get("type"), "terrain_types", P(p, "type"), "terrain type")
            if "side" in t:
                closed(fv, t["side"], "sides", P(p, "side"), "side")
            if t.get("type") == "mound":
                if not KIND_OK["vec2"](t.get("pos")):
                    self.e(P(p, "pos"), "missing", "mound needs pos [x, z]")
                elif not self.in_bounds(_p2(t["pos"])):
                    self.e(P(p, "pos"), "bounds", "mound %s is outside the walkable area" % list(t["pos"]))
                if not (is_num(t.get("radius")) and t["radius"] > 0):
                    self.e(P(p, "radius"), "missing", "mound needs a positive radius")
        for i, w in enumerate(as_list(mp.get("walls"))):
            self.check_wall(P("map.walls", i), w)
        for i, wt in enumerate(as_list(mp.get("water"))):
            p = P("map.water", i)
            if not isinstance(wt, dict):
                self.e(p, "type", "water must be an object")
                continue
            kind = wt.get("kind")
            if not isinstance(kind, str):
                self.e(P(p, "kind"), "missing", "water needs a kind (river, lake, marsh, sea)")
            else:
                closed(fv, kind, "water_kinds", P(p, "kind"), "water kind")
            if kind == "river":
                if _vec2_list(wt.get("path")) is None or len(as_list(wt.get("path"))) < 2:
                    self.e(P(p, "path"), "missing", "river needs a path of at least two [x, z] points")
                if not is_num(wt.get("width")) or wt["width"] <= 0:
                    self.e(P(p, "width"), "missing", "river needs a positive width")
            elif kind in ("lake", "marsh"):
                if _vec2_list(wt.get("poly")) is None or len(as_list(wt.get("poly"))) < 3:
                    self.e(P(p, "poly"), "missing", "%s needs poly: at least three [x, z] points" % kind)
            for j, way in enumerate(as_list(wt.get("ways"))):
                if not (isinstance(way, list) and len(way) == 5 and all(is_num(x) for x in way)):
                    self.e(P(P(p, "ways"), j), "type", "way must be [x0, z0, x1, z1, half_width]")
        self.areas = {}
        for i, lm in enumerate(as_list(mp.get("landmarks"))):
            p = P("map.landmarks", i)
            if not isinstance(lm, dict):
                self.e(p, "type", "landmark must be an object")
                continue
            lid = lm.get("id")
            if lid is not None and not isinstance(lid, str):
                self.e(P(p, "id"), "type", "landmark id must be a string")
            lt = want(fv, lm, "type", "str+", p)
            closed(fv, lt, "landmark_types", P(p, "type"), "landmark type")
            if "pos" not in lm:
                self.e(P(p, "pos"), "missing", "landmark needs pos [x, z]")
            else:
                pp = _p2(lm["pos"])
                if pp is None:
                    self.e(P(p, "pos"), "type", "landmark pos must be [x, z]")
                elif not self.in_bounds(pp):
                    self.w(P(p, "pos"), "bounds", "landmark %s is outside the walkable area (fine for scenery)" % list(lm["pos"]))
                if isinstance(lid, str) and pp is not None:
                    rr = lm.get("radius", lm.get("r", 6.0))
                    self.areas[lid] = (pp, float(rr) if is_num(rr) else 6.0)
        ar = mp.get("areas")
        if isinstance(ar, list):
            for i, a in enumerate(ar):
                if isinstance(a, dict) and isinstance(a.get("id"), str) and KIND_OK["vec2"](a.get("pos", a.get("center"))):
                    rr = a.get("radius", a.get("r", 6.0))
                    self.areas[a["id"]] = (_p2(a.get("pos", a.get("center"))), float(rr) if is_num(rr) else 6.0)
        elif isinstance(ar, dict):
            for k, a in ar.items():
                if isinstance(a, dict) and KIND_OK["vec2"](a.get("pos", a.get("center"))):
                    rr = a.get("radius", a.get("r", 6.0))
                    self.areas[k] = (_p2(a.get("pos", a.get("center"))), float(rr) if is_num(rr) else 6.0)
        for i, pr in enumerate(as_list(mp.get("props"))):
            p = P("map.props", i)
            if not isinstance(pr, dict):
                self.e(p, "type", "prop must be an object")
                continue
            pt = want(fv, pr, "type", "str+", p)
            closed(fv, pt, "prop_types", P(p, "type"), "prop type")
            if pt == "scatter":
                if "kind" not in pr:
                    self.e(P(p, "kind"), "missing", "scatter needs kind")
                else:
                    closed(fv, pr["kind"], "prop_types", P(p, "kind"), "scatter kind")
                if not (is_int(pr.get("count")) and pr["count"] > 0):
                    self.e(P(p, "count"), "missing", "scatter needs a positive integer count")
                a = pr.get("in")
                if not (isinstance(a, dict) and any(k in a for k in ("rect", "circle", "ring", "poly"))):
                    self.e(P(p, "in"), "missing", "scatter needs in: {rect|circle|ring|poly: ...}")
                else:
                    for shape, n in (("rect", 4), ("circle", 3), ("ring", 4)):
                        if shape in a and not (isinstance(a[shape], list) and len(a[shape]) == n and all(is_num(x) for x in a[shape])):
                            self.e(P(P(p, "in"), shape), "type", "%s needs %d numbers (see MAP_KIT 5)" % (shape, n))
                    if "poly" in a and (_vec2_list(a["poly"]) is None or len(a["poly"]) < 3):
                        self.e(P(P(p, "in"), "poly"), "type", "poly needs at least three [x, z] points")
                for av in as_list(pr.get("avoid")):
                    if av not in ("roads", "water", "walls", "landmarks", "center"):
                        self.w(P(p, "avoid"), "unknown-value", "avoid %r is not one of roads water walls landmarks center" % (av,))
            elif "pos" in pr and not KIND_OK["vec2"](pr["pos"]):
                self.e(P(p, "pos"), "type", "prop pos must be [x, z]")
        for i, f in enumerate(as_list(mp.get("fires"))):
            p = P("map.fires", i)
            if not isinstance(f, dict):
                self.e(p, "type", "fire must be an object")
                continue
            if "pos" not in f or not KIND_OK["vec2"](f["pos"]):
                self.e(P(p, "pos"), "missing", "fire needs pos [x, z]")
            if "kind" in f:
                closed(fv, f["kind"], "fire_kinds", P(p, "kind"), "fire kind")
        for i, r in enumerate(as_list(mp.get("roads"))):
            p = P("map.roads", i)
            if not isinstance(r, dict) or _vec2_list(r.get("path")) is None:
                self.e(p, "type", "road must be an object with a path of [x, z] points")
        walk_res_strings(fv, mp, "map")

    def check_wall(self, p, w):
        fv = self.fv
        if isinstance(w, list):
            if _vec2_list(w) is None or len(w) < 2:
                self.e(p, "type", "wall polyline needs at least two [x, z] points")
            return
        if not isinstance(w, dict):
            self.e(p, "type", "wall must be an object {path, style, ...} or a polyline")
            return
        pts = w.get("path")
        pts_ok = _vec2_list(pts) is not None and len(pts) >= 2
        if not pts_ok:
            self.e(P(p, "path"), "missing", "wall needs a path of at least two [x, z] points")
            for g in as_list(w.get("gates")):
                if isinstance(g, dict) and isinstance(g.get("id"), str):
                    self.gates.setdefault(g["id"], g.get("open") is True)
            return
        if "style" in w:
            closed(fv, w["style"], "wall_styles", P(p, "style"), "wall style")
        for k in ("height", "thick"):
            if k in w:
                if is_num(w[k]):
                    num_range(fv, w[k], P(p, k), 0.1, 40, what=k)
                else:
                    self.e(P(p, k), "type", "%s must be a number" % k)
        for j, g in enumerate(as_list(w.get("gates"))):
            gp = P(P(p, "gates"), j)
            if not isinstance(g, dict):
                self.e(gp, "type", "gate must be an object")
                continue
            gid = want(fv, g, "id", "str+", gp)
            if gid is not None:
                if gid in self.gates:
                    self.e(P(gp, "id"), "duplicate", "gate id %r is used twice" % gid)
                self.gates[gid] = g.get("open") is True
            at = g.get("at")
            if at is None:
                self.e(P(gp, "at"), "missing", "gate needs 'at' (fraction 0..1 as float, or a vertex index as int)")
            elif isinstance(at, bool) or not is_num(at):
                self.e(P(gp, "at"), "type", "gate 'at' must be a number")
            elif isinstance(at, float) and not (0.0 <= at <= 1.0):
                self.e(P(gp, "at"), "range", "gate 'at' fraction %s must be within 0..1 (use an int for a vertex index)" % at)
            elif is_int(at) and at >= len(pts):
                self.e(P(gp, "at"), "range", "gate vertex index %d is beyond the %d path points" % (at, len(pts)))
            if "kind" in g:
                closed(fv, g["kind"], "gate_kinds", P(gp, "kind"), "gate kind")
            if "open" in g and not isinstance(g["open"], bool):
                self.e(P(gp, "open"), "type", "open must be true or false")
        for j, b in enumerate(as_list(w.get("broken"))):
            if not (isinstance(b, list) and len(b) == 2 and all(is_num(x) for x in b) and 0 <= b[0] < b[1] <= 1):
                self.e(P(P(p, "broken"), j), "range", "broken must be [t0, t1] with 0 <= t0 < t1 <= 1")

    # ---------------------------------------------------------------- start, soldiers
    def check_start(self):
        st = self.d.get("start")
        if not isinstance(st, dict):
            return
        pos = want(self.fv, st, "pos", "vec2", "start")
        if pos is None:
            self.start_bad = True
        else:
            n = len(self.ctx.diags)
            self.point("start.pos", pos, "start", edge_warn=True)
            if any(d.severity == "error" and d.file == self.file and d.path == "start.pos" for d in self.ctx.diags[n:]):
                self.start_bad = True
        yaw = want(self.fv, st, "yaw", "num", "start")
        num_range(self.fv, yaw, "start.yaw", -720, 720, what="yaw")

    def check_soldiers(self):
        s = self.d.get("soldiers")
        if not isinstance(s, dict):
            return
        fv = self.fv
        en = want(fv, s, "enemy", "int", "soldiers")
        al = want(fv, s, "ally", "int", "soldiers")
        num_range(fv, en, "soldiers.enemy", 0, 340, 60, 300, what="enemy soldiers")
        num_range(fv, al, "soldiers.ally", 0, 200, 0, 120, what="ally soldiers")
        mix = want(fv, s, "mix", "dict", "soldiers")
        if mix is not None:
            tot = 0.0
            ok = True
            for k, v in mix.items():
                if k not in self.ctx.sets["soldier_mix"]:
                    self.w(P("soldiers.mix", k), "unknown-key", "unknown soldier kind %r (spear sword archer captain)" % k)
                if not is_num(v) or v < 0 or v > 1:
                    self.e(P("soldiers.mix", k), "range", "mix share %r must be a number 0..1" % (v,))
                    ok = False
                else:
                    tot += v
            if ok and abs(tot - 1.0) > 0.01:
                self.e("soldiers.mix", "mix-sum", "mix shares add up to %.3f, not 1.0" % tot)
        unknown_keys(fv, s, {"enemy", "ally", "mix", "reserve", "look", "looks", "notes"}, "soldiers", "soldiers")
        self.enemy_count = en or 0

    # ---------------------------------------------------------------- bases
    def check_bases(self):
        bl = self.d.get("bases")
        if not isinstance(bl, list):
            return
        fv = self.fv
        for i, b in enumerate(bl):
            p = P("bases", i)
            if not isinstance(b, dict):
                self.e(p, "type", "base must be an object")
                continue
            self.unk(b, BASE_KEYS, p, "base")
            bid = want(fv, b, "id", "id", p)
            want(fv, b, "name", "str+", p)
            pos = want(fv, b, "pos", "vec2", p)
            rad = want(fv, b, "radius", "num", p)
            num_range(fv, rad, P(p, "radius"), 2, 40, 4, 25, what="base radius")
            own = b.get("owner")
            if own is None:
                self.e(P(p, "owner"), "missing", "base needs owner (enemy, player or neutral)")
            elif str(own).lower() not in self.ctx.sets["base_owners"]:
                self.e(P(p, "owner"), "unknown-value", "owner %r is not one of enemy player ally neutral" % (own,))
            if "captain" in b and not isinstance(b["captain"], bool):
                self.e(P(p, "captain"), "type", "captain must be true or false")
            if "style" in b:
                closed(fv, b["style"], "base_styles", P(p, "style"), "base style")
            if isinstance(b.get("gate"), str):
                self.base_gate_refs = getattr(self, "base_gate_refs", [])
                self.base_gate_refs.append((P(p, "gate"), b["gate"]))
            if bid is not None:
                if bid in self.bases:
                    self.e(P(p, "id"), "duplicate", "base id %r is used twice" % bid)
                self.bases[bid] = (b, p)
                if pos is not None and rad is not None:
                    self.areas[bid] = (_p2(pos), float(rad))
            if pos is not None:
                self.point(P(p, "pos"), pos, "base %s" % (bid or i), radius=rad or 0.0, edge_warn=False)
        for pth, g in getattr(self, "base_gate_refs", []):
            if self.d.get("map") and g not in self.gates:
                self.e(pth, "ref", "base refers to gate %r which is not defined in map.walls[].gates" % g)

    # ---------------------------------------------------------------- officers
    def check_officers(self):
        ol = self.d.get("officers")
        if not isinstance(ol, list):
            return
        fv = self.fv
        if len(ol) > 30:
            self.w("officers", "range", "%d officers: more than 30 is unusual" % len(ol))
        for i, o in enumerate(ol):
            p = P("officers", i)
            if not isinstance(o, dict):
                self.e(p, "type", "officer must be an object")
                continue
            self.check_officer_def(o, p)
            oid = o.get("id")
            if isinstance(oid, str):
                if oid in self.officers:
                    self.e(P(p, "id"), "duplicate", "officer id %r is used twice" % oid)
                self.officers[oid] = (o, p)
        # captain_of needs bases (second pass: bases are registered earlier)
        for oid, (o, p) in self.officers.items():
            co = o.get("captain_of")
            if co is not None:
                if not isinstance(co, str) or co not in self.bases:
                    self.e(P(p, "captain_of"), "ref", "captain_of %r is not a base id" % (co,))

    def check_officer_def(self, o, p, inline=False):
        fv = self.fv
        self.unk(o, OFFICER_KEYS, p, "officer")
        oid = want(fv, o, "id", "id", p)
        hero = o.get("hero")
        gen = o.get("generic")
        if "hero" not in o and gen is None:
            self.e(P(p, "hero"), "missing", "officer needs 'hero' (hero id or null with 'generic')")
        if hero is not None:
            if not isinstance(hero, str):
                self.e(P(p, "hero"), "type", "hero must be a hero id or null")
            elif hero not in self.hero_ids:
                self.e(P(p, "hero"), "unknown-hero", "hero %r does not exist" % hero)
        else:
            if not isinstance(gen, dict):
                self.e(P(p, "generic"), "missing", "an officer without hero needs generic: {name, look, weapon}")
            else:
                want(fv, gen, "name", "str+", P(p, "generic"))
                for k in ("look", "weapon"):
                    if k not in gen:
                        self.e(P(P(p, "generic"), k), "missing", "generic needs %r" % k)
        if hero is not None and gen is not None and not isinstance(gen, dict):
            self.e(P(p, "generic"), "type", "generic must be an object")
        team = o.get("team", "enemy")
        if _team_val(team) is None and not (isinstance(team, str) and team in self.ctx.sets["teams"]):
            self.e(P(p, "team"), "unknown-value", "team %r must be enemy/player/ally or 0/1" % (team,))
        if "pos" in o:
            self.point(P(p, "pos"), o["pos"], "officer %s" % (oid or ""), reach=True)
        elif not inline:
            self.e(P(p, "pos"), "missing", "officer needs pos [x, z]")
        lv = o.get("level", 1.0)
        if is_num(lv):
            num_range(fv, lv, P(p, "level"), 0.2, 4, 0.5, 2.5, what="level")
        else:
            self.e(P(p, "level"), "type", "level must be a number")
        ai = o.get("ai")
        if ai is None:
            self.e(P(p, "ai"), "missing", "officer needs ai (%s)" % " ".join(self.ctx.lists["ai_kinds"]))
        elif isinstance(ai, str):
            if ai not in self.ctx.sets["ai_kinds"]:
                self.e(P(p, "ai"), "unknown-value", "ai %r is not one of %s" % (ai, " ".join(self.ctx.lists["ai_kinds"])))
        else:
            self.e(P(p, "ai"), "type", "ai must be a string")
        if "boss" in o and not isinstance(o["boss"], bool):
            self.e(P(p, "boss"), "type", "boss must be true or false")
        arr = o.get("arrive", "start")
        if arr not in self.ctx.sets["arrive"]:
            self.e(P(p, "arrive"), "unknown-value", "arrive must be 'start' or 'event', found %r" % (arr,))
        lines = o.get("lines")
        if lines is not None:
            if not isinstance(lines, dict):
                self.e(P(p, "lines"), "type", "lines must be an object {taunt, low, defeat}")
            else:
                for k, s in lines.items():
                    lp = P(P(p, "lines"), k)
                    if k not in ("taunt", "low", "defeat"):
                        self.w(lp, "unknown-key", "unknown line kind %r (taunt, low, defeat)" % k)
                    if not isinstance(s, str) or not s.strip():
                        self.e(lp, "type", "line must be a non-empty string")
                    elif len(s) > 220:
                        self.e(lp, "text", "line is %d characters long (limit 90, hard limit 220)" % len(s))
                    elif len(s) > LINE_MAX:
                        self.w(lp, "text", "line is %d characters long (limit %d)" % (len(s), LINE_MAX))
        elif not inline and o.get("boss") is True:
            self.w(P(p, "lines"), "missing", "a boss officer should have taunt/low/defeat lines")
        return oid

    # ---------------------------------------------------------------- ids
    def collect_ids(self):
        for o in as_list(self.d.get("objectives")):
            if isinstance(o, dict) and isinstance(o.get("id"), str):
                self.obj_ids.add(o["id"])
        for e in as_list(self.d.get("events")):
            for a in (e.get("do") if isinstance(e, dict) and isinstance(e.get("do"), list) else []):
                if isinstance(a, dict) and a.get("type") == "objective_add":
                    ob = a.get("objective", a.get("objectives"))
                    for x in (ob if isinstance(ob, list) else [ob]):
                        if isinstance(x, dict) and isinstance(x.get("id"), str):
                            self.added_obj_ids.add(x["id"])
                elif isinstance(a, dict) and a.get("type") == "open_gate":
                    g = a.get("id", a.get("gate"))
                    if isinstance(g, str):
                        self.opened_gates.add(g)
                elif isinstance(a, dict) and a.get("type") == "spawn_officer":
                    src = a.get("officer", a.get("def"))
                    if isinstance(src, str):
                        self.spawned.add(src)
                    elif isinstance(src, dict) and isinstance(src.get("id"), str):
                        self.spawned.add(src["id"])
                    elif isinstance(a.get("id"), str):
                        self.spawned.add(a["id"])
        for lose in as_list(self.d.get("lose")):
            if isinstance(lose, dict) and lose.get("type") == "timer" and is_num(lose.get("time")) and lose["time"] > 0:
                self.lose_timer = lose["time"] if self.lose_timer is None else min(self.lose_timer, lose["time"])

    # ---------------------------------------------------------------- lose conditions
    def check_lose(self):
        ll = self.d.get("lose")
        if not isinstance(ll, list):
            return
        fv = self.fv
        has_pd = False
        for i, l in enumerate(ll):
            p = P("lose", i)
            if not isinstance(l, dict):
                self.e(p, "type", "lose condition must be an object")
                continue
            t = want(fv, l, "type", "str+", p)
            if t is None:
                continue
            self.unk(l, {"type", "time", "target", "text", "from", "until", "notes"}, p, "lose entry")
            for k in ("from", "until"):
                if k in l and (not isinstance(l[k], str) or (l[k] not in self.obj_ids and l[k] not in self.added_obj_ids)):
                    self.e(P(p, k), "ref", "lose entry %s %r is not an objective id" % (k, l[k]))
            if t not in self.ctx.sets["lose_types"]:
                self.e(P(p, "type"), "unknown-value", "lose type %r is not one of %s" % (t, " ".join(self.ctx.lists["lose_types"])))
                continue
            if t == "player_dead":
                has_pd = True
            elif t == "timer":
                tm = want(fv, l, "time", "num", p)
                num_range(fv, tm, P(p, "time"), 30, 7200, 120, 2400, what="timer")
                par = self.d.get("par")
                if tm and isinstance(par, dict) and is_num(par.get("time")) and tm < par["time"] * 1.1:
                    self.w(P(p, "time"), "timing", "timer %s s is not longer than par time %s s: an S rank would be impossible" % (tm, par["time"]))
            elif t == "ally_dead":
                tg = l.get("target")
                if not isinstance(tg, str) or tg not in self.officers:
                    self.e(P(p, "target"), "ref", "ally_dead target %r is not an officer id" % (tg,))
                elif self.officer_team(tg) != 0:
                    self.w(P(p, "target"), "ref", "ally_dead target %r is not on the player side" % tg)
            elif t == "base_lost":
                tg = l.get("target")
                if tg is not None:
                    for b in self.id_list(tg):
                        if b not in self.bases:
                            self.e(P(p, "target"), "ref", "base_lost target %r is not a base id" % b)
        if not has_pd:
            self.w("lose", "missing", "no player_dead condition (the Director adds it, but write it down)")

    # ---------------------------------------------------------------- objectives
    def check_objectives(self):
        ol = self.d.get("objectives")
        if not isinstance(ol, list):
            return
        fv = self.fv
        defs = {}
        for i, o in enumerate(ol):
            p = P("objectives", i)
            if not isinstance(o, dict):
                self.e(p, "type", "objective must be an object")
                continue
            self.check_objective(o, p, defs, added=False)
        if ol and not any(isinstance(o, dict) and o.get("main", True) is True and not (o.get("type") == "protect" and not o.get("time") and not o.get("after")) for o in ol):
            self.e("objectives", "no-main", "no main objective that can end the battle with a victory")
        if ol and not any(isinstance(o, dict) and not o.get("after") and o.get("type") != "protect" for o in ol):
            self.e("objectives", "no-start", "every objective waits for another (no objective is active at the start)")
        # after graph: cycles
        graph = {oid: [a for a in self.id_list(od.get("after")) if a in defs] for oid, od in defs.items()}
        color = {}

        def dfs(n, stack):
            color[n] = 1
            for m in graph.get(n, []):
                if color.get(m) == 1:
                    self.e("objectives", "cycle", "objectives wait for each other: %s" % " -> ".join(stack + [n, m]))
                elif m not in color:
                    dfs(m, stack + [n])
            color[n] = 2

        for n in graph:
            if n not in color:
                dfs(n, [])
        # time budget along the main chain
        if self.lose_timer is not None:
            for oid, od in defs.items():
                if od.get("main", True) is True and od.get("type") in ("survive", "defend_base") and is_num(od.get("time")):
                    chain = od["time"]
                    cur = od
                    seen = set()
                    while cur is not None and id(cur) not in seen:
                        seen.add(id(cur))
                        nxt = None
                        for a in self.id_list(cur.get("after")):
                            if a in defs:
                                nxt = defs[a]
                                if defs[a].get("type") in ("survive", "defend_base") and is_num(defs[a].get("time")):
                                    chain += defs[a]["time"]
                                break
                        cur = nxt
                    if chain >= self.lose_timer:
                        self.e("objectives", "unwinnable", "objective %r needs %s s of waiting in total but the lose timer is %s s" % (oid, chain, self.lose_timer))

    def check_objective(self, o, p, defs, added):
        fv = self.fv
        self.unk(o, OBJ_KEYS, p, "objective")
        oid = want(fv, o, "id", "id", p)
        text = want(fv, o, "text", "str+", p)
        if text is not None and len(text) > 90:
            (self.e if len(text) > 220 else self.w)(P(p, "text"), "text", "objective text is %d characters long (limit 90)" % len(text))
        typ = want(fv, o, "type", "str+", p)
        if "main" in o and not isinstance(o["main"], bool):
            self.e(P(p, "main"), "type", "main must be true or false")
        if oid is not None:
            if oid in defs:
                self.e(P(p, "id"), "duplicate", "objective id %r is used twice" % oid)
            defs[oid] = o
        af = o.get("after", [])
        if not isinstance(af, (list, str)):
            self.e(P(p, "after"), "type", "after must be a list of objective ids")
        else:
            for a in self.id_list(af):
                if a not in self.obj_ids and a not in self.added_obj_ids:
                    self.e(P(p, "after"), "ref", "after refers to the unknown objective %r" % a)
                elif a == oid:
                    self.e(P(p, "after"), "cycle", "objective waits for itself")
        if typ is None:
            return
        if typ not in self.ctx.sets["objective_types"]:
            self.e(P(p, "type"), "unknown-value", "objective type %r is not one of %s" % (typ, " ".join(self.ctx.lists["objective_types"])))
            return
        tg = o.get("target")
        cnt = o.get("count")
        if cnt is not None and not (is_int(cnt) and cnt >= 0):
            self.e(P(p, "count"), "type", "count must be an integer >= 0")
        if typ == "defeat":
            if tg is None:
                self.e(P(p, "target"), "missing", "defeat needs target: officer id, list of ids, or 'all_officers'")
            elif isinstance(tg, str) and tg in ("all_officers", "all"):
                pass
            else:
                ids = self.id_list(tg)
                if not ids or (isinstance(tg, list) and len(ids) != len(tg)):
                    self.e(P(p, "target"), "type", "target must be an officer id or a list of officer ids")
                for oid2 in ids:
                    if oid2 not in self.officers and oid2 not in self.spawned:
                        self.e(P(p, "target"), "ref", "defeat target %r is not an officer of this campaign" % oid2)
                    elif oid2 in self.officers and self.officer_team(oid2) == 0:
                        self.w(P(p, "target"), "ref", "defeat target %r is on the player side" % oid2)
                    elif oid2 in self.officers and self.officers[oid2][0].get("arrive", "start") == "event" and oid2 not in self.spawned:
                        self.e(P(p, "target"), "unreachable", "officer %r arrives by event but no event spawns it: the objective can never be completed" % oid2)
                if isinstance(cnt, int) and ids and cnt > len(ids):
                    self.e(P(p, "count"), "range", "count %d is larger than the %d targets" % (cnt, len(ids)))
        elif typ in ("capture", "defend_base"):
            ids = self.id_list(tg)
            if not ids:
                self.e(P(p, "target"), "missing", "%s needs target: a base id" % typ)
            for b in ids:
                if b not in self.bases:
                    self.e(P(p, "target"), "ref", "target %r is not a base id" % b)
                else:
                    own = str(self.bases[b][0].get("owner", "enemy")).lower()
                    if typ == "capture" and own in ("player", "ally", "0"):
                        self.w(P(p, "target"), "trivial", "base %r already belongs to the player: capture is complete at once" % b)
                    if typ == "defend_base" and own not in ("player", "ally", "0") and not self.added_obj_ids and not any(
                            isinstance(x, dict) and x.get("type") == "capture" and b in self.id_list(x.get("target")) for x in (as_list(self.d.get("objectives")))):
                        self.w(P(p, "target"), "ref", "base %r does not belong to the player at the start and no capture objective takes it: defend_base only counts time while the player owns it" % b)
            if typ == "defend_base":
                tm = want(fv, o, "time", "num", p)
                num_range(fv, tm, P(p, "time"), 5, 3600, 20, 900, what="defend time")
                if len(ids) > 1:
                    self.w(P(p, "target"), "type", "defend_base takes one base id")
            if isinstance(cnt, int) and cnt > len(ids) > 0:
                self.e(P(p, "count"), "range", "count %d is larger than the %d targets" % (cnt, len(ids)))
        elif typ == "reach":
            ar = self.resolve_area(tg)
            if tg is None:
                self.e(P(p, "target"), "missing", "reach needs target: area id, [x, z, r] or {pos, radius}")
            elif ar is None:
                self.e(P(p, "target"), "ref", "reach target %r is not a base id, landmark id, map area, [x, z(, r)] or {pos}" % (tg,))
            else:
                self.point(P(p, "target"), list(ar[0]), "reach area", radius=ar[1], edge_warn=False)
        elif typ == "survive":
            tm = want(fv, o, "time", "num", p)
            num_range(fv, tm, P(p, "time"), 5, 3600, 20, 900, what="survive time")
        elif typ == "kos":
            if not (is_int(cnt) and cnt > 0):
                self.e(P(p, "count"), "missing", "kos needs a positive integer count")
            elif getattr(self, "enemy_count", 0) and cnt > 2.0 * self.enemy_count:
                self.w(P(p, "count"), "balance", "count %d is more than twice the %d enemy soldiers" % (cnt, self.enemy_count))
        elif typ == "protect":
            ids = self.id_list(tg)
            if len(ids) != 1:
                self.e(P(p, "target"), "missing", "protect needs target: one ally officer id")
            for a in ids:
                if a not in self.officers and a not in self.spawned:
                    self.e(P(p, "target"), "ref", "protect target %r is not an officer" % a)
                elif a in self.officers and self.officer_team(a) != 0:
                    self.e(P(p, "target"), "ref", "protect target %r is not on the player side (team ally)" % a)
            if "time" in o:
                num_range(fv, o["time"] if is_num(o["time"]) else None, P(p, "time"), 0, 3600, what="protect time")
        elif typ == "escort":
            ally = o.get("ally", o.get("escort", o.get("who")))
            dest = None
            for k in ("to", "pos", "area", "goal"):
                if k in o:
                    dest = o[k]
                    break
            if dest is None:
                dest = tg
            elif ally is None and isinstance(tg, str):
                ally = tg
            if ally is None and isinstance(tg, str) and self.resolve_area(tg) is None:
                ally = tg
            if not isinstance(ally, str) or ally == "":
                self.e(p, "missing", "escort needs the ally officer (ally / escort / who / target) and a destination (to / pos / area / goal)")
            elif ally not in self.officers and ally not in self.spawned:
                self.e(p, "ref", "escort ally %r is not an officer" % ally)
            elif ally in self.officers and self.officer_team(ally) != 0:
                self.e(p, "ref", "escort ally %r is not on the player side" % ally)
            ar = self.resolve_area(dest)
            if ar is None:
                self.e(p, "missing", "escort destination %r is not an area id, [x, z(, r)] or {pos}" % (dest,))
            else:
                self.point(P(p, "to"), list(ar[0]), "escort destination", radius=ar[1], edge_warn=False)
        if o.get("since") not in (None, "active", "start"):
            self.w(P(p, "since"), "unknown-value", "since should be 'active' or 'start'")

    # ---------------------------------------------------------------- events
    def check_events(self):
        el = self.d.get("events")
        if not isinstance(el, list):
            return
        fv = self.fv
        seen = set()
        for i, ev in enumerate(el):
            p = P("events", i)
            if not isinstance(ev, dict):
                self.e(p, "type", "event must be an object")
                continue
            unknown_keys(fv, ev, {"id", "when", "once", "do", "notes"}, p, "event")
            eid = want(fv, ev, "id", "id", p)
            if eid is not None:
                if eid in seen:
                    self.e(P(p, "id"), "duplicate", "event id %r is used twice" % eid)
                seen.add(eid)
            once = ev.get("once", True)
            if "once" in ev and not isinstance(ev["once"], bool):
                self.e(P(p, "once"), "type", "once must be true or false")
                once = True
            when = want(fv, ev, "when", "dict", p)
            if when is not None:
                self.check_when(when, P(p, "when"), once)
            do = want(fv, ev, "do", "list", p)
            if do is not None:
                if not do:
                    self.w(P(p, "do"), "empty", "event has no actions")
                for j, a in enumerate(do):
                    self.check_action(a, P(P(p, "do"), j), ev)
        self.check_event_graph()

    def check_event_graph(self):
        """Events that can never fire because they wait for objectives that only they (or each other) add."""
        el = [e for e in (as_list(self.d.get("events"))) if isinstance(e, dict)]
        adds = []
        for ev in el:
            a = set()
            for act in (ev.get("do") if isinstance(ev.get("do"), list) else []):
                if isinstance(act, dict) and act.get("type") == "objective_add":
                    ob = act.get("objective", act.get("objectives"))
                    for x in (ob if isinstance(ob, list) else [ob]):
                        if isinstance(x, dict) and isinstance(x.get("id"), str):
                            a.add(x["id"])
            adds.append(a)
        reach = set(self.obj_ids)
        fired = set()
        changed = True
        while changed:
            changed = False
            for i, ev in enumerate(el):
                if i in fired:
                    continue
                w = ev.get("when") if isinstance(ev.get("when"), dict) else {}
                can = True
                if w.get("type") == "objective":
                    ids = self.id_list(w.get("id")) if w.get("id") not in (None, "*", "") else None
                    can = (ids is None) or any(x in reach for x in ids)
                if can:
                    fired.add(i)
                    if not adds[i] <= reach:
                        reach |= adds[i]
                        changed = True
        for i, ev in enumerate(el):
            w = ev.get("when") if isinstance(ev.get("when"), dict) else {}
            if w.get("type") != "objective":
                continue
            ids = self.id_list(w.get("id")) if w.get("id") not in (None, "*", "") else []
            if i not in fired:
                self.w(P(P("events", i), "when"), "never", "event waits for objective(s) %s which are only added by events that wait for each other: it never fires" % ", ".join(ids))
            elif ids and any(x in adds[i] for x in ids):
                self.w(P(P("events", i), "when"), "cycle", "event adds the objective %s that triggers it" % ", ".join(x for x in ids if x in adds[i]))

    def check_when(self, w, p, once):
        fv = self.fv
        t = want(fv, w, "type", "str+", p)
        if t is None:
            return
        if t not in self.ctx.sets["when_types"]:
            self.e(P(p, "type"), "unknown-value", "event trigger %r is not one of %s" % (t, " ".join(self.ctx.lists["when_types"])))
            return
        if self.ctx.action_params and t in WHEN_PARAMS:
            self.unk(w, WHEN_PARAMS[t] | {"type"}, p, "when %s" % t)
        if t == "start":
            if once is False:
                self.w(p, "never", "a 'start' trigger fires once; once:false has no effect")
        elif t == "time":
            tm = w.get("t", w.get("time"))
            if not is_num(tm) or tm < 0:
                self.e(p, "missing", "time trigger needs t (seconds, >= 0)")
            else:
                if tm > 7200:
                    self.e(P(p, "t"), "range", "time %s is beyond two hours" % tm)
                if self.lose_timer is not None and tm >= self.lose_timer:
                    self.w(P(p, "t"), "never", "time %s s is not before the lose timer (%s s): the event never fires" % (tm, self.lose_timer))
            if once is False:
                ev = w.get("every")
                if ev is not None and not (is_num(ev) and ev >= 1):
                    self.e(P(p, "every"), "range", "every must be a number >= 1 (seconds)")
        elif t == "kos":
            if not (is_int(w.get("count")) and w["count"] > 0):
                self.e(P(p, "count"), "missing", "kos trigger needs a positive integer count")
        elif t == "enter":
            if "area" in w:
                if not isinstance(w["area"], str) or w["area"] not in self.areas:
                    self.e(P(p, "area"), "ref", "area %r is not a base id, landmark id or map area" % (w["area"],))
                else:
                    pos, r = self.areas[w["area"]]
            elif "pos" in w:
                self.point(P(p, "pos"), w["pos"], "enter area", radius=float(w.get("radius", w.get("r", 6.0))) if is_num(w.get("radius", w.get("r", 6.0))) else 6.0, edge_warn=False)
            else:
                self.e(p, "missing", "enter trigger needs area (id) or pos [x, z] (+ radius)")
        elif t == "hp_below":
            r = w.get("ratio", 0.5)
            if not (is_num(r) and 0 < r < 1):
                self.e(P(p, "ratio"), "range", "ratio must be a number between 0 and 1")
            tg = w.get("target", "player")
            if isinstance(tg, str):
                if tg not in ("player", "") and tg not in self.officers and tg not in self.spawned:
                    self.e(P(p, "target"), "ref", "hp_below target %r is not 'player' or an officer id" % tg)
            else:
                self.e(P(p, "target"), "type", "target must be 'player' or an officer id")
        elif t == "objective":
            ids = self.id_list(w.get("id")) if "id" in w and w["id"] is not None else []
            if "id" not in w:
                self.w(p, "missing", "objective trigger without id fires for every objective")
            for oid in ids:
                if oid not in self.obj_ids and oid not in self.added_obj_ids:
                    self.e(P(p, "id"), "ref", "trigger waits for the unknown objective %r" % oid)
        elif t == "officer_dead":
            if w.get("id") not in (None, "*", ""):
                for oid in self.id_list(w["id"]):
                    if oid != "*" and oid not in self.officers and oid not in self.spawned:
                        self.e(P(p, "id"), "ref", "trigger waits for the unknown officer %r" % oid)
                    elif oid in self.officers and self.officers[oid][0].get("arrive", "start") == "event" and oid not in self.spawned:
                        self.e(P(p, "id"), "never", "officer %r arrives by event but no event spawns it: this trigger never fires" % oid)
            if "team" in w and w["team"] not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1 (integer)")
        elif t == "base_captured":
            if w.get("id") not in (None, "*", ""):
                for b in self.id_list(w["id"]):
                    if b not in self.bases:
                        self.e(P(p, "id"), "ref", "trigger waits for the unknown base %r" % b)
            if "team" in w and w["team"] not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1 (integer)")

    def check_action(self, a, p, ev):
        fv = self.fv
        if not isinstance(a, dict):
            self.e(p, "type", "action must be an object")
            return
        t = want(fv, a, "type", "str+", p)
        if t is None:
            return
        if t not in self.ctx.sets["do_types"]:
            self.e(P(p, "type"), "unknown-value", "action %r is not one of %s" % (t, " ".join(self.ctx.lists["do_types"])))
            return
        ap = self.ctx.action_params.get(t)
        if ap is not None:
            allowed = set(ap) | {"type"}
            if t == "spawn_officer":
                allowed |= OFFICER_KEYS | {"officer", "def"}
            self.unk(a, allowed, p, "action %s" % t)
        if t == "say":
            sp = a.get("speaker")
            if isinstance(sp, str):
                # the Director shows any other string as a plain name ("Player", "hud", "Huang Gai"); an id-like string is most likely a typo
                if NAME_RE.match(sp) and sp not in self.officers and sp not in self.spawned and sp not in self.hero_ids and sp not in ("player", "hud", "narrator"):
                    self.w(P(p, "speaker"), "ref", "speaker %r looks like an id but is not an officer id or hero id (it would be shown as a plain name)" % sp)
            elif isinstance(sp, dict):
                if not isinstance(sp.get("name"), str):
                    self.e(P(p, "speaker"), "missing", "speaker object needs a name")
            else:
                self.e(P(p, "speaker"), "missing", "say needs speaker (officer id, hero id or {name, team})")
            self.line_text(a, p, "text")
            if "time" in a:
                num_range(fv, a["time"] if is_num(a["time"]) else None, P(p, "time"), 0.5, 20, 1.5, 9, what="say time")
        elif t == "message":
            self.line_text(a, p, "text")
            if "kind" in a:
                closed(fv, a["kind"], "message_kinds", P(p, "kind"), "message kind")
        elif t == "spawn_officer":
            self.check_spawn_officer(a, p)
        elif t == "spawn_wave":
            team = a.get("team", 1)
            if team not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1 (integer)")
            cnt = a.get("count", 10)
            if not (is_int(cnt) and 1 <= cnt <= 60):
                self.e(P(p, "count"), "range", "count must be an integer 1..60 (a wave of the Director)")
            if "pos" in a:
                self.check_pos_ref(a["pos"], P(p, "pos"), "wave position")
            od = a.get("order", "hunt")
            if isinstance(od, str):
                closed(fv, od, "wave_orders", P(p, "order"), "wave order")
                if od == "base" and not (isinstance(a.get("base"), str) and a["base"] in self.bases):
                    self.e(P(p, "base"), "ref", "order 'base' needs base: a base id")
                if od == "advance" and "to" in a:
                    self.check_pos_ref(a["to"], P(p, "to"), "advance target")
            if "mix" in a:
                mx = a["mix"]
                if not isinstance(mx, dict) or not all(k in self.ctx.sets["soldier_mix"] and is_num(v) and v >= 0 for k, v in mx.items()):
                    self.e(P(p, "mix"), "type", "mix must be {spear, sword, archer, captain: number >= 0}")
                elif mx and abs(sum(mx.values()) - 1.0) > 0.01:
                    self.w(P(p, "mix"), "mix-sum", "mix shares add up to %.3f, not 1.0 (they are normalized)" % sum(mx.values()))
        elif t == "open_gate":
            g = a.get("id", a.get("gate"))
            if not isinstance(g, str) or g == "":
                self.e(p, "missing", "open_gate needs id: a gate id")
            elif g not in self.gates:
                self.e(p, "ref", "gate %r is not defined in map.walls[].gates" % g)
        elif t == "weather":
            w = a.get("weather")
            if not isinstance(w, str):
                self.e(P(p, "weather"), "missing", "weather action needs weather: %s" % " ".join(self.ctx.lists["weather"]))
            else:
                closed(fv, w, "weather", P(p, "weather"), "weather")
        elif t == "music":
            tr = a.get("track")
            if not isinstance(tr, str):
                self.e(P(p, "track"), "missing", "music action needs track")
            else:
                closed(fv, tr, "music_tracks", P(p, "track"), "music track")
        elif t == "objective_add":
            ob = a.get("objective", a.get("objectives"))
            items = ob if isinstance(ob, list) else [ob]
            if ob is None:
                self.e(p, "missing", "objective_add needs objective (or objectives)")
            defs = {}
            for k, x in enumerate(items):
                if isinstance(x, dict):
                    self.check_objective(x, P(P(p, "objective"), k) if isinstance(ob, list) else P(p, "objective"), defs, added=True)
                elif x is not None:
                    self.e(p, "type", "objective must be an object")
        elif t == "fire_attack":
            self.point_field(a, "pos", p, "fire attack", reach=False, check_blocked=False)
            for k, lo, hi in (("radius", 1, 40), ("time", 1, 180)):
                if k in a:
                    num_range(fv, a[k] if is_num(a[k]) else None, P(p, k), lo, hi, what=k)
        elif t == "morale":
            if a.get("team", 1) not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1")
            dl = a.get("delta")
            if not is_num(dl):
                self.w(P(p, "delta"), "missing", "morale without delta does nothing in the Director (it reads only team and delta)")
            else:
                num_range(fv, dl, P(p, "delta"), -1, 1, what="delta")
        elif t == "camera":
            if "pos" in a:
                self.point_field(a, "pos", p, "camera", reach=False, edge_warn=False, check_blocked=False)
            elif "focus" in a:
                f = a["focus"]
                if not isinstance(f, str) or (f not in self.officers and f not in self.spawned and f not in self.areas):
                    self.e(P(p, "focus"), "ref", "camera focus %r is not an officer id or area id" % (f,))
            else:
                self.e(p, "missing", "camera needs pos [x, z] or focus (id)")
            if "time" in a:
                num_range(fv, a["time"] if is_num(a["time"]) else None, P(p, "time"), 0.5, 20, 1, 10, what="camera time")
        elif t == "retreat":
            if a.get("team", 1) not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1")
            for oid in self.id_list(a.get("ids", [])):
                if oid not in self.officers and oid not in self.spawned:
                    self.e(P(p, "ids"), "ref", "retreat names the unknown officer %r" % oid)
        elif t == "timer":
            if a.get("cancel") is True:
                pass
            elif not (is_num(a.get("time")) and a["time"] > 0):
                self.w(P(p, "time"), "missing", "timer without time > 0 and without cancel: true does nothing in the Director")
        elif t == "order":
            if a.get("team", 1) not in (0, 1):
                self.e(P(p, "team"), "range", "team must be 0 or 1")
            od = a.get("order", "hunt")
            closed(fv, od, "team_orders", P(p, "order"), "order")
            if "pos" in a:
                self.check_pos_ref(a["pos"], P(p, "pos"), "order position")
            if od == "base" or "base" in a:
                if not (isinstance(a.get("base"), str) and a["base"] in self.bases):
                    self.e(P(p, "base"), "ref", "base %r is not a base id" % (a.get("base"),))
        elif t == "ally_order":
            aid = a.get("id")
            if not isinstance(aid, str) or (aid not in self.officers and aid not in self.spawned):
                self.e(P(p, "id"), "ref", "ally_order id %r is not an officer" % (aid,))
            elif aid in self.officers and self.officer_team(aid) != 0:
                self.e(P(p, "id"), "ref", "ally_order id %r is not on the player side" % aid)
            od = a.get("order", "follow")
            closed(fv, od, "ally_orders", P(p, "order"), "ally order")
            if od == "goto":
                if "pos" not in a:
                    self.e(p, "missing", "goto needs pos [x, z]")
                else:
                    self.check_pos_ref(a["pos"], P(p, "pos"), "goto position")

    def line_text(self, a, p, key):
        s = a.get(key)
        if not isinstance(s, str) or not s.strip():
            self.e(P(p, key), "missing", "%s needs non-empty %s" % (a.get("type"), key))
        elif len(s) > 220:
            self.e(P(p, key), "text", "text is %d characters long (limit 90, hard limit 220)" % len(s))
        elif len(s) > LINE_MAX:
            self.w(P(p, key), "text", "text is %d characters long (limit %d)" % (len(s), LINE_MAX))

    def point_field(self, a, key, p, label, reach=True, edge_warn=True, check_blocked=True):
        if key not in a:
            self.e(P(p, key), "missing", "%s needs %s [x, z]" % (label, key))
            return None
        return self.point(P(p, key), a[key], label, reach=reach, edge_warn=edge_warn, check_blocked=check_blocked)

    def check_pos_ref(self, v, p, label):
        """A position that may also be an area id or an officer id."""
        if isinstance(v, str):
            if v not in self.areas and v not in self.officers and v not in self.spawned:
                self.e(p, "ref", "%s %r is not an area id or officer id" % (label, v))
            return
        self.point(p, v, label, edge_warn=False, blocked_is_warning=True)

    def check_spawn_officer(self, a, p):
        src = a.get("officer", a.get("def"))
        oid = None
        if isinstance(src, dict):
            oid = self.check_officer_def(src, P(p, "officer" if "officer" in a else "def"), inline=True)
        elif isinstance(src, str):
            oid = src
            if oid not in self.officers:
                self.e(P(p, "officer"), "ref", "spawn_officer names the unknown officer %r" % oid)
        elif "hero" in a or "generic" in a:
            d2 = {k: v for k, v in a.items() if k != "type"}
            oid = self.check_officer_def(d2, p, inline=True)
        elif isinstance(a.get("id"), str):
            oid = a["id"]
            if oid not in self.officers:
                self.e(P(p, "id"), "ref", "spawn_officer names the unknown officer %r" % oid)
        else:
            self.e(p, "missing", "spawn_officer needs officer (id or object), or id of a listed officer, or hero/generic")
        if "pos" in a:
            self.point(P(p, "pos"), a["pos"], "spawn position", edge_warn=False, blocked_is_warning=True)
        if oid in self.officers and self.officers[oid][0].get("arrive", "start") == "start":
            self.w(p, "arrive", "officer %r already stands on the map from the start (arrive is 'start'); set arrive: \"event\"" % oid)

    # ---------------------------------------------------------------- rewards, par
    def check_rewards(self):
        fv = self.fv
        r = self.d.get("rewards")
        if isinstance(r, dict):
            unknown_keys(fv, r, {"gold", "xp", "unlock_heroes", "unlock_campaigns", "notes"}, "rewards", "rewards")
            g = want(fv, r, "gold", "int", "rewards")
            x = want(fv, r, "xp", "int", "rewards")
            num_range(fv, g, "rewards.gold", 1, 100000, 100, 5000, what="gold")
            num_range(fv, x, "rewards.xp", 1, 100000, 100, 5000, what="xp")
            for k, pool, what in (("unlock_heroes", self.hero_ids, "hero"), ("unlock_campaigns", self.campaign_ids, "campaign")):
                v = want(fv, r, k, "list", "rewards")
                for i, h in enumerate(v or []):
                    if not isinstance(h, str):
                        self.e(P(P("rewards", k), i), "type", "%s id must be a string" % what)
                    elif pool and h not in pool:
                        self.e(P(P("rewards", k), i), "ref", "%s %r does not exist" % (what, h))
                    elif k == "unlock_campaigns" and h == self.stem:
                        self.e(P(P("rewards", k), i), "ref", "a campaign cannot unlock itself")
        par = self.d.get("par")
        if isinstance(par, dict):
            unknown_keys(fv, par, {"time", "kos"}, "par", "par")
            t = want(fv, par, "time", "num", "par")
            k = want(fv, par, "kos", "int", "par")
            num_range(fv, t, "par.time", 1, 7200, 120, 1500, what="par time")
            num_range(fv, k, "par.kos", 1, 3000, 40, 1200, what="par kos")
            en = getattr(self, "enemy_count", 0)
            if k and en and k > 2.5 * en:
                self.w("par.kos", "balance", "par kos %d is more than 2.5 times the %d enemy soldiers (the Director's total budget)" % (k, en))

    # ---------------------------------------------------------------- reachability
    def check_reachability(self):
        if not self.points:
            return
        st = self.d.get("start")
        sp = _p2(st.get("pos")) if isinstance(st, dict) else None
        if sp is None or self.start_bad or self.size_bad:
            return
        try:
            import numpy  # noqa: F401
        except ImportError:  # pragma: no cover
            return
        open_now = {g for g, o in self.gates.items() if o}
        open_all = open_now | set(self.opened_gates) | set()
        free_all, meta = self.obst.grid(open_all)
        reach_all = Obstacles.flood(free_all, meta, sp[0], sp[1])
        if reach_all is None:
            self.e("start.pos", "blocked", "start position %s is not on walkable ground" % list(sp))
            return
        free_now, meta2 = self.obst.grid(open_now)
        reach_now = Obstacles.flood(free_now, meta2, sp[0], sp[1])
        needs_gate = []
        for path, p, label, radius in self.points:
            if not Obstacles.reached(reach_all, meta, p[0], p[1], radius):
                extra = ""
                closed_gates = sorted(g for g in self.gates if g not in open_all)
                if closed_gates:
                    extra = " (gates that no event opens: %s)" % ", ".join(closed_gates)
                self.e(path, "unreachable", "%s %s cannot be reached on foot from the start: walls, water or mounds in the way%s" % (label, [round(p[0], 1), round(p[1], 1)], extra))
            elif reach_now is not None and not Obstacles.reached(reach_now, meta2, p[0], p[1], radius):
                needs_gate.append(label)
        if needs_gate:
            self.ctx.stats.setdefault("needs_gate", {})[self.stem] = needs_gate


# --------------------------------------------------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------------------------------------------------

SECTIONS = ("index", "heroes", "weapons", "campaigns", "cross", "unique", "balance")


def guarded(ctx, where, fn, *args):
    """Run a check; a crash inside it becomes one 'internal' error (a bug of this tool or data of an unexpected shape)."""
    try:
        return fn(*args)
    except Exception as ex:  # noqa: BLE001
        if os.environ.get("VD_DEBUG"):
            raise
        import traceback
        tb = traceback.extract_tb(ex.__traceback__)[-1]
        rel = ctx.rel(where) if os.path.isabs(str(where)) else str(where)
        ctx.add(rel, "", "error", "internal", "validate_data crashed in %s (%s: %s at line %d): report this to the checker, the file may be only partly checked" % (getattr(fn, "__name__", "check"), type(ex).__name__, ex, tb.lineno))
        return None


CROSS_CODES = {"missing-file", "not-in-index", "kingdom", "weapon-id", "weapon-hero", "stance-grip", "orphan", "order"}


def sections_of(d):
    """Sections a diagnostic belongs to (see SECTIONS): by file folder, plus unique / balance / cross by code."""
    f = d.file.replace("\\", "/")
    out = set()
    if f.endswith("data/index.json"):
        out.add("index")
    for folder in ("heroes", "weapons", "campaigns"):
        if "/data/%s/" % folder in "/" + f:
            out.add(folder)
    if d.code.startswith(("dup-", "near-")):
        out.add("unique")
    if d.code.startswith("balance"):
        out.add("balance")
    if d.code in CROSS_CODES:
        out.add("cross")
    return out


def validate(root=DEFAULT_ROOT, strict_assets=False, only=None, docs=None, counts=None, n_campaigns=10, expect_all=True,
             ctx_out=None):
    """Validate everything under `root`/data. Returns a list of Diag (also on a partially filled tree).

    only: optional iterable of SECTIONS; keeps only the diagnostics of those sections."""
    diags = _validate(root, strict_assets, docs, counts, n_campaigns, expect_all, ctx_out)
    if only:
        want_sections = set(only)
        diags = [d for d in diags if sections_of(d) & want_sections]
    return diags


def _validate(root, strict_assets, docs, counts, n_campaigns, expect_all, ctx_out):
    ctx = Ctx(root, strict_assets=strict_assets, docs=docs, counts=counts, n_campaigns=n_campaigns, expect_all=expect_all)
    if ctx_out is not None:
        ctx_out.append(ctx)
    only = set(SECTIONS)
    data = ctx.data
    if not os.path.isdir(data):
        FV(ctx, ctx.rel(data)).e("", "missing-file", "data folder does not exist")
        return ctx.diags
    # --- index
    ii = check_index(ctx, os.path.join(data, "index.json"))
    # --- heroes
    hero_files = {os.path.splitext(f)[0]: os.path.join(data, "heroes", f) for f in list_files(os.path.join(data, "heroes"))}
    weapon_files = {os.path.splitext(f)[0]: os.path.join(data, "weapons", f) for f in list_files(os.path.join(data, "weapons"))}
    camp_files = {os.path.splitext(f)[0]: os.path.join(data, "campaigns", f) for f in list_files(os.path.join(data, "campaigns"))}
    heroes, weapons = {}, {}
    for stem, f in hero_files.items():
        obj = load_json(ctx, f)
        if obj is None:
            continue
        if "heroes" in only or "unique" in only or "balance" in only or "cross" in only:
            heroes[stem] = guarded(ctx, f, check_hero, ctx, f, obj, stem) or HeroInfo(stem, obj, ctx.rel(f))
            if not heroes[stem].moves and heroes[stem].ok and heroes[stem].data is obj and not isinstance(obj, dict):
                heroes[stem].ok = False
    for stem, f in weapon_files.items():
        obj = load_json(ctx, f)
        if obj is None:
            continue
        weapons[stem] = guarded(ctx, f, check_weapon, ctx, f, obj, stem) or WeaponInfo(stem, obj, ctx.rel(f))
    guarded(ctx, ii.file or "data", cross_check, ctx, ii, heroes, weapons, hero_files, weapon_files)
    guarded(ctx, "data/heroes", check_uniqueness, ctx, heroes)
    guarded(ctx, "data/heroes", check_balance, ctx, heroes, weapons)
    # --- campaigns
    hero_ids = set(hero_files) | {h for ids in ii.groups.values() for h in ids}
    camp_ids = set(ii.campaigns) | set(camp_files)
    if ii.ok:
        miss_c = [cid for cid in ii.campaigns if cid not in camp_files]
        if miss_c:
            FV(ctx, ii.file).e("campaigns", "missing-file", "%d campaign file(s) listed in the index do not exist yet in data/campaigns/: %s" % (len(miss_c), ", ".join(miss_c)))
    ctx.stats["campaigns"] = {}
    camp_data = {}
    for stem, f in camp_files.items():
        obj = load_json(ctx, f)
        if obj is None:
            continue
        pos = (ii.campaigns.index(stem) + 1) if stem in ii.campaigns else None
        cc = CampaignChecker(ctx, f, obj, stem, hero_ids, camp_ids, pos)
        guarded(ctx, f, cc.run)
        camp_data[stem] = obj
    if ii.ok and camp_data and ctx.expect_all:
        guarded(ctx, ii.file, check_unlocks, ctx, ii, camp_data)
    guarded(ctx, "docs", brief_checks, ctx, heroes, camp_data)
    return ctx.diags


def parse_hero_briefs(docs):
    path = os.path.join(docs, "HEROES.md")
    if not os.path.isfile(path):
        return {}
    text = _read_text(path)
    marks = list(re.finditer(r"<!--HERO ([^>]*?)-->", text))
    out = {}
    for i, m in enumerate(marks):
        fields = {}
        for kv in m.group(1).split("|"):
            if "=" in kv:
                k, v = kv.split("=", 1)
                fields[k.strip()] = v.strip()
        hid = fields.get("id")
        if not hid:
            continue
        block = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        st = re.search(r"Suggested stats:\*\*\s*hp (\d+), atk ([\d.]+), def ([\d.]+), speed ([\d.]+), musou ([\d.]+), difficulty (\d+)", block)
        if st:
            fields["stats"] = {"hp": float(st.group(1)), "atk": float(st.group(2)), "def": float(st.group(3)), "speed": float(st.group(4)),
                               "musou": float(st.group(5)), "difficulty": int(st.group(6))}
        h = re.search(r"\*\*Body:\*\*[^\n]*?\bh (\d+\.\d+)", block)
        if h:
            fields["height"] = float(h.group(1))
        out[hid] = fields
    return out


def parse_campaign_briefs(docs):
    path = os.path.join(docs, "CAMPAIGNS.md")
    if not os.path.isfile(path):
        return {}, {}
    text = _read_text(path)
    over, unlock = {}, {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 9 and cells[0].isdigit() and re.fullmatch(r"`[a-z_0-9]+`", cells[1]):
            cid = cells[1].strip("`")
            year = re.search(r"\b(\d{3})\b", cells[3])
            kh = [x.strip() for x in cells[6].split(",")]
            over[cid] = {"order": int(cells[0]), "year": int(year.group(1)) if year else None, "theme": cells[4], "kingdom": kh[0],
                         "hero": kh[1] if len(kh) > 1 else None, "difficulty": int(cells[8]) if cells[8].isdigit() else None}
        elif len(cells) == 3 and cells[0] in over:
            heroes = [x.strip() for x in cells[1].split(",") if re.fullmatch(r"[a-z_]+", x.strip()) and x.strip() != "none"]
            nxt = cells[2] if re.fullmatch(r"[a-z_0-9]+", cells[2]) and cells[2] != "none" else None
            unlock[cells[0]] = {"heroes": heroes, "next": nxt}
    return over, unlock


def brief_checks(ctx, heroes, camp_data):
    """Compare the data with the design briefs of the researcher (docs/HEROES.md, docs/CAMPAIGNS.md), when they exist."""
    briefs = parse_hero_briefs(ctx.docs)
    for hid, hi in heroes.items():
        b = briefs.get(hid)
        d = hi.data
        if not b or not isinstance(d, dict):
            continue
        fv = FV(ctx, hi.file)
        if b.get("kingdom") and isinstance(d.get("kingdom"), str) and d["kingdom"] != b["kingdom"]:
            fv.e("kingdom", "brief", "kingdom %r differs from the brief in docs/HEROES.md (%r)" % (d["kingdom"], b["kingdom"]))
        if b.get("gender") and isinstance(d.get("gender"), str) and d["gender"] != b["gender"]:
            fv.e("gender", "brief", "gender %r differs from the brief in docs/HEROES.md (%r)" % (d["gender"], b["gender"]))
        for k in ("element", "stance"):
            if b.get(k) and isinstance(d.get(k), str) and d[k] != b[k]:
                fv.w(k, "brief", "%s %r differs from the brief in docs/HEROES.md (%r)" % (k, d[k], b[k]))
        if b.get("height") and is_num(d.get("height")) and abs(d["height"] - b["height"]) > 0.04:
            fv.w("height", "brief", "height %s differs from the brief (%s)" % (d["height"], b["height"]))
        bs = b.get("stats")
        if bs and isinstance(d.get("stats"), dict):
            for k, bv in bs.items():
                if k == "difficulty":
                    if is_int(d.get("difficulty")) and d["difficulty"] != bv:
                        fv.w("difficulty", "brief", "difficulty %s differs from the brief (%s)" % (d["difficulty"], bv))
                    continue
                v = d["stats"].get(k)
                if is_num(v) and bv and abs(v - bv) / bv > 0.2:
                    fv.w("stats.%s" % k, "brief", "%s %s differs from the suggested %s by more than 20%%" % (k, v, bv))
    over, unlock = parse_campaign_briefs(ctx.docs)
    themes = {}
    for cid, d in camp_data.items():
        if not isinstance(d, dict):
            continue
        fv = FV(ctx, ctx.rel(os.path.join(ctx.data, "campaigns", cid + ".json")))
        th = (d.get("map") or {}).get("theme") if isinstance(d.get("map"), dict) else None
        if isinstance(th, str):
            if th in themes:
                fv.w("map.theme", "dup-theme", "theme %r is also used by campaign %s (the game has 10 different maps)" % (th, themes[th]))
            else:
                themes[th] = cid
        b = over.get(cid)
        if b:
            if b["year"] and is_int(d.get("year")) and d["year"] != b["year"]:
                fv.w("year", "brief", "year %s differs from the brief in docs/CAMPAIGNS.md (%s)" % (d["year"], b["year"]))
            if isinstance(th, str) and th != b["theme"]:
                fv.w("map.theme", "brief", "theme %r differs from the brief (%r)" % (th, b["theme"]))
            if isinstance(d.get("kingdom"), str) and d["kingdom"] != b["kingdom"]:
                fv.w("kingdom", "brief", "kingdom %r differs from the brief (%r)" % (d["kingdom"], b["kingdom"]))
            dh = d.get("default_heroes")
            if b["hero"] and isinstance(dh, list) and b["hero"] not in dh:
                fv.w("default_heroes", "brief", "default_heroes lacks %r from the brief" % b["hero"])
        u = unlock.get(cid)
        r = d.get("rewards")
        if u is not None and isinstance(r, dict):
            if isinstance(r.get("unlock_heroes"), list) and sorted(r["unlock_heroes"]) != sorted(u["heroes"]):
                fv.w("rewards.unlock_heroes", "brief", "unlock_heroes %s differ from the unlock plan in docs/CAMPAIGNS.md (%s)" % (r["unlock_heroes"], u["heroes"]))
            nxt = [u["next"]] if u["next"] else []
            if isinstance(r.get("unlock_campaigns"), list) and sorted(r["unlock_campaigns"]) != sorted(nxt):
                fv.w("rewards.unlock_campaigns", "brief", "unlock_campaigns %s differ from the unlock plan (%s)" % (r["unlock_campaigns"], nxt))


def check_unlocks(ctx, ii, camp_data):
    """Every hero can be played somewhere and every campaign can be unlocked (warnings: Profile may add its own rules)."""
    fv = FV(ctx, ii.file)
    have = {"zhao_yun", "zhang_fei", "cao_cao", "zhang_liao", "sun_ce", "sun_shangxiang"}
    for cid, d in camp_data.items():
        if isinstance(d, dict):
            for key in ("default_heroes",):
                if isinstance(d.get(key), list):
                    have.update(h for h in d[key] if isinstance(h, str))
            r = d.get("rewards")
            if isinstance(r, dict) and isinstance(r.get("unlock_heroes"), list):
                have.update(h for h in r["unlock_heroes"] if isinstance(h, str))
    for grp in ("shu", "wei", "wu"):
        for i, hid in enumerate(ii.groups.get(grp, [])):
            if hid not in have:
                fv.w(P(P("heroes", grp), i), "unobtainable", "hero %r is neither a default hero nor unlocked by any campaign reward" % hid)
    unlocked = set()
    for cid in ii.campaigns:
        d = camp_data.get(cid)
        if isinstance(d, dict) and isinstance(d.get("rewards"), dict) and isinstance(d["rewards"].get("unlock_campaigns"), list):
            unlocked.update(c for c in d["rewards"]["unlock_campaigns"] if isinstance(c, str))
    for i, cid in enumerate(ii.campaigns):
        if i > 0 and cid not in unlocked:
            fv.w(P("campaigns", i), "unobtainable", "campaign %r is not unlocked by any campaign reward (unlock_campaigns)" % cid)


def filter_diags(diags, files=None, heroes=None, campaigns=None, no_warn=False):
    out = diags
    sel = set()
    if files:
        for f in files:
            sel.add(os.path.normpath(f))
    if heroes:
        sel.update(os.path.normpath("next/game/data/heroes/%s.json" % h) for h in heroes)
        sel.update(os.path.normpath("next/game/data/weapons/%s.json" % h) for h in heroes)
    if campaigns:
        sel.update(os.path.normpath("next/game/data/campaigns/%s.json" % c) for c in campaigns)
    if sel:
        def match(d):
            n = os.path.normpath(d.file)
            return any(n == s or n.endswith(os.sep + s) or s.endswith(os.sep + n) or os.path.basename(n) == os.path.basename(s) and os.path.basename(os.path.dirname(n)) == os.path.basename(os.path.dirname(s)) for s in sel)
        out = [d for d in out if match(d)]
    if no_warn:
        out = [d for d in out if d.severity == "error"]
    return out


def format_text(diags, verbose=False, ctx=None, color=False):
    by_file = {}
    for d in diags:
        by_file.setdefault(d.file, []).append(d)
    lines = []
    for f in sorted(by_file):
        lines.append(f)
        items = sorted(by_file[f], key=lambda d: (d.severity != "error", d.path, d.code))
        for d in items:
            lines.append("  %-7s %-34s [%s] %s" % (d.severity, d.path or "-", d.code, d.msg))
        lines.append("")
    ne = sum(1 for d in diags if d.severity == "error")
    nw = sum(1 for d in diags if d.severity == "warning")
    if ctx is not None and verbose:
        for n in ctx.notes:
            lines.append("note: " + n)
        sim = as_list(ctx.stats.get("similarity"))
        if sim:
            lines.append("most similar hero pairs (mean pose difference in degrees over the shared moves):")
            for dist, a, b, ex, nr, st, jac, n in sim[:10]:
                lines.append("  %-14s %-14s pose %.1f  same-keys %d  near-keys %d  same-timing %d/%d  shared-fx %d%%" % (a, b, dist, ex, nr, st, n, round(100 * jac)))
            lines.append("")
        bal = as_list(ctx.stats.get("balance"))
        if bal:
            lines.append("balance (best-chain dps x atk, light-chain dps x atk, longest reach, MU total, MF total, longest chain):")
            for r in bal:
                lines.append("  %-14s dps %5.1f light %5.1f reach %4.1f MU %6.1f MF %5.1f chain %d moves %.1fs  %s" % (r["id"], r["dps"], r["light_dps"], r["reach"], r["mu"], r["mf"], r["chain"], r["chain_t"], r["best_path"]))
            lines.append("")
        ng = ctx.stats.get("needs_gate")
        if ng:
            for cid, labels in ng.items():
                lines.append("campaign %s: reachable only after a gate opens: %s" % (cid, ", ".join(labels)))
            lines.append("")
    lines.append("%d errors, %d warnings" % (ne, nw))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate the JSON content of the game (heroes, weapons, campaigns, index).")
    ap.add_argument("root", nargs="?", default=DEFAULT_ROOT, help="Godot project folder (default: next/game)")
    ap.add_argument("--json", action="store_true", help="print diagnostics as JSON")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print similarity pairs, balance table and notes")
    ap.add_argument("--strict-assets", action="store_true", help="missing asset files are errors (default: warnings)")
    ap.add_argument("--only", help="comma list: " + ",".join(SECTIONS))
    ap.add_argument("--files", nargs="*", help="show only diagnostics of these files")
    ap.add_argument("--hero", nargs="*", help="show only diagnostics of these hero ids (hero and weapon file)")
    ap.add_argument("--campaign", nargs="*", help="show only diagnostics of these campaign ids")
    ap.add_argument("--no-warn", action="store_true", help="hide warnings")
    ap.add_argument("--fail-on-warning", action="store_true", help="exit code 1 also for warnings")
    ap.add_argument("--partial", action="store_true", help="do not require 10 heroes per kingdom and 10 campaigns")
    ap.add_argument("--docs", help="folder with FX_CATALOG.md and SOUND_KEYS.md (default: docs next to the project)")
    args = ap.parse_args(argv)
    holder = []
    diags = validate(args.root, strict_assets=args.strict_assets, only=args.only.split(",") if args.only else None,
                     docs=args.docs, expect_all=not args.partial, ctx_out=holder)
    ctx = holder[0] if holder else None
    shown = filter_diags(diags, args.files, args.hero, args.campaign, args.no_warn)
    ne = sum(1 for d in shown if d.severity == "error")
    nw = sum(1 for d in shown if d.severity == "warning")
    if args.json:
        print(json.dumps({"errors": ne, "warnings": nw, "diagnostics": [d.to_dict() for d in shown]}, indent=1))
    else:
        print(format_text(shown, args.verbose, ctx))
    return 1 if ne or (args.fail_on_warning and nw) else 0


if __name__ == "__main__":
    sys.exit(main())
