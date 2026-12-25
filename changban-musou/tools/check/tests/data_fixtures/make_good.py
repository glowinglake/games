#!/usr/bin/env python3
"""Generates the hand-designed GOOD fixture tree (good/) used by test_validate_data.py.

Run once: python3 tools/check/tests/data_fixtures/make_good.py
The output is committed; tests read the JSON files, not this script. Three heroes (shu, wei, wu) with different
forms, rhythms and effects, three weapons, two campaigns, tiny dummy assets and mini docs with the closed lists.
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "good")


def w(path, obj=None, text=None, binary=False):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    if text is not None:
        open(full, "w", encoding="utf-8").write(text)
    elif binary:
        open(full, "wb").write(b"\0\0")
    else:
        open(full, "w", encoding="utf-8").write(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


# ------------------------------------------------------------------------------------------ heroes
RANGE = {
    "spine": ((-10, 25), (-70, 70), (-10, 10)), "head": ((-8, 8), (-20, 20), (0, 0)),
    "ua_r": ((-110, -20), (-80, 60), (-20, 20)), "la_r": ((-80, -5), (0, 0), (0, 0)), "sword": ((60, 95), (0, 0), (0, 0)),
    "ua_l": ((-90, 0), (-40, 80), (-20, 20)), "la_l": ((-80, -5), (0, 0), (0, 0)),
    "ul_r": ((-50, 40), (0, 0), (-8, 4)), "ll_r": ((0, 60), (0, 0), (0, 0)),
    "ul_l": ((-50, 40), (0, 0), (-4, 8)), "ll_l": ((0, 60), (0, 0), (0, 0)),
}


def rand_pose(rnd, joints=None):
    out = {}
    for j, rg in RANGE.items():
        if joints and j not in joints:
            continue
        out[j] = [round(rnd.uniform(*r), 0) if r[0] != r[1] else 0 for r in rg]
    return out


# id: (dur, cancel, light, heavy, [(t, dmg, range, arc)], lunge, armor)
MOVE_TABLE = {
    "L1": (0.46, 0.27, "L2", "H2", [(0.16, 12, 2.7, 80)], 3.0, False),
    "L2": (0.46, 0.27, "L3", "H3", [(0.15, 12, 2.7, 80)], 2.5, False),
    "L3": (0.52, 0.32, "L4", "H4", [(0.20, 14, 2.9, 90)], 3.0, False),
    "L4": (0.56, 0.40, "L5", "H5", [(0.17, 12, 3.0, 120), (0.33, 12, 3.0, 120)], 2.0, False),
    "L5": (0.70, 0.52, "", "", [(0.30, 16, 3.4, 150)], 3.5, True),
    "H1": (0.66, 0.50, "L1", "", [(0.30, 30, 3.8, 60)], 5.0, False),
    "H2": (0.64, 0.46, "L1", "", [(0.28, 20, 3.0, 100)], 3.0, False),
    "H3": (0.90, 0.72, "L1", "", [(0.30, 10, 3.1, 180), (0.45, 10, 3.1, 180), (0.60, 10, 3.1, 180), (0.75, 10, 3.1, 180)], 4.0, True),
    "H4": (0.80, 0.62, "L1", "", [(0.36, 34, 5.0, 140)], 3.0, False),
    "H5": (1.05, 0.86, "L1", "", [(0.55, 44, 5.4, 160)], 2.0, True),
    "JL": (0.42, 0.40, "", "", [(0.14, 14, 3.0, 100)], 2.0, True),
    "JH": (0.95, 0.80, "L1", "", [(0.42, 32, 4.4, 150)], 0.0, False),
    "DA": (0.50, 0.31, "L2", "H2", [(0.14, 13, 3.2, 75)], 8.0, False),
    "MU": (2.0, 99.0, "", "", [], 4.0, 2),
    "MF": (1.1, 99.0, "", "", [(0.6, 70, 8.0, 180)], 0.0, 2),
}

HEROES = {
    "fx_shu": dict(seed=11, kingdom="shu", gender="m", name="Fixture Shu", name_cn="蜀測試", courtesy="Zhi", title="The Fixture Spear",
                   stance="one", element="none", flavor="blade", scale=1.0, trail="blade", swing="swing_lblade", vox="m",
                   extra_fx=[{"t": 0.30, "type": "crescent_flat", "reach": 5}], mf_fx=[{"t": 0.55, "type": "finish_slam"}, {"t": 0.6, "type": "shock_ring", "radius": 8}],
                   palette=dict(main="#e8e8e4", accent="#1c3f7a", metal="#c9d2de", trim="#c8923a", fx="#9fc4ff", fx2="#ffffff"),
                   stats=dict(hp=100, atk=1.0, **{"def": 1.0}, speed=6.6, musou=1.0), difficulty=1, height=1.0, body="male_a",
                   weapon=dict(type="sword", grip="one", length=1.1, dual=False, name="Fixture Blade", tint="#9fc4ff")),
    "fx_wei": dict(seed=29, kingdom="wei", gender="m", name="Fixture Wei", name_cn="魏測試", courtesy="Wen", title="The Fixture Flame",
                   stance="two", element="fire", flavor="fire", scale=1.12, trail="flame", swing="swing_hblade", vox="m",
                   extra_fx=[{"t": 0.36, "type": "pillar_fire", "at": "target", "radius": 1.4}], mf_fx=[{"t": 0.5, "type": "finish_nova"}, {"t": 0.6, "type": "storm_ember", "radius": 5}],
                   palette=dict(main="#2a2a30", accent="#a31515", metal="#8f959e", trim="#d6a64a", fx="#ff6a2a", fx2="#ffe08a"),
                   stats=dict(hp=120, atk=1.05, **{"def": 1.1}, speed=6.2, musou=1.0), difficulty=2, height=1.08, body="male_b",
                   weapon=dict(type="guandao", grip="two", length=2.0, dual=False, name="Fixture Halberd", tint="#ff6a2a")),
    "fx_wu": dict(seed=47, kingdom="wu", gender="f", name="Fixture Wu", name_cn="吳測試", courtesy="Wei", title="The Fixture Frost",
                  stance="dual", element="ice", flavor="ice", scale=0.92, trail="ice", swing="swing_lblade", vox="f",
                  extra_fx=[{"t": 0.30, "type": "spikes_ice", "reach": 7}], mf_fx=[{"t": 0.55, "type": "finish_ice_age"}, {"t": 0.6, "type": "storm_snow", "radius": 6}],
                  palette=dict(main="#e6f0f5", accent="#2a8fa8", metal="#bcd0da", trim="#7fd6e8", fx="#7fd6e8", fx2="#ffffff"),
                  stats=dict(hp=90, atk=0.95, **{"def": 0.9}, speed=7.1, musou=1.1), difficulty=2, height=0.94, body="female_a",
                  weapon=dict(type="twin blades", grip="dual", length=0.8, dual=True, name="Fixture Twins", tint="#7fd6e8")),
}


def make_move(hid, h, mid, rnd):
    dur0, cancel0, light, heavy, hits, lunge, armor = MOVE_TABLE[mid]
    s = h["scale"]
    dur, cancel = round(dur0 * s, 2), (cancel0 if cancel0 >= 90 else round(cancel0 * s, 2))
    hit_list = []
    for (t, dmg, rg, arc) in hits:
        hit_list.append({"t": round(t * s, 2), "shape": "arc", "range": rg, "arc": arc, "dmg": dmg, "knock": 3.0,
                         "launch": 4.0 if mid in ("L5", "H2", "JL") else 0.0, "stun": 0.45, "stop": 0.035, "ground": False, "break": 0})
    if mid == "MU":
        dur = 2.0
        for k in range(8):
            hit_list.append({"t": round(0.3 + 0.2 * k, 2), "shape": "arc", "range": 4.6, "arc": 180, "dmg": 17, "knock": 3.0, "launch": 4.0, "stun": 0.35, "stop": 0.02, "ground": True, "break": 0})
    if mid == "MF":
        hit_list[0]["launch"] = 10.0
        hit_list[0]["shake"] = 0.9
    if mid == "H3" and h["trail"] == "flame":
        for x in hit_list:
            x["element"] = "fire"
    # keys: 4-5 poses
    times = [0.0, 0.2 * dur, 0.5 * dur, dur]
    if mid in ("H5", "H1", "H4"):
        times = [0.0, 0.2 * dur, 0.4 * dur, 0.7 * dur, dur]
    keys = []
    for i, t in enumerate(times):
        pose = rand_pose(rnd, ["spine", "ua_r", "la_r", "sword", "ua_l", "ul_r", "ll_r", "ul_l", "ll_l"] if i % 2 == 0 else ["spine", "ua_r", "la_r", "sword"])
        keys.append({"t": round(t, 2), "spin": 0.0, "lift": 0, "pose": pose})
    if mid == "JH":
        keys[2]["lift"] = 1.2
    if mid == "H5":
        keys[2]["lift"] = 1.6
    m = {"name": "%s %s" % (h["name"].split()[-1], mid), "dur": dur, "cancel": cancel, "light": light, "heavy": heavy, "lunge": lunge,
         "armor": armor, "turn": False, "hits": hit_list, "keys": keys,
         "fx": [{"t": round(0.05 * s, 2), "dur": round(dur * 0.8, 2), "type": "trail", "style": ("musou" if mid in ("MU", "MF") else ("heavy" if mid.startswith("H") else h["trail"]))}],
         "sfx": [{"t": round(0.08 * s, 2), "key": "%s_%s" % (h["swing"], "heavy" if mid.startswith("H") or mid == "MF" else "light"), "db": -4.0}]}
    if mid in ("H4",):
        m["fx"] = m["fx"] + h["extra_fx"]
    if mid.startswith("H") or mid in ("MF",):
        m["sfx"].append({"t": round(0.1 * s, 2), "key": "vox_%s_grunt_heavy" % h["vox"], "db": -2.0})
    if mid == "MU":
        m.update({"steer": True, "loop": [0.8, 1.8]})
        spins = [0.0, 360.0, 900.0, 1080.0]
        keys = []
        base = rand_pose(rnd, ["spine", "ua_r", "la_r", "sword", "ua_l"])
        for t, sp, lf in zip([0.0, 0.8, 1.3, 1.8, 2.0], [0.0, 360.0, 720.0, 1080.0, 1080.0], [0, 0.1, 0.3, 0.1, 0.0]):
            pose = {k: list(v) for k, v in base.items()}
            if abs(t - 1.3) < 1e-6:
                pose["spine"] = [pose["spine"][0] - 10, pose["spine"][1], 0]
            keys.append({"t": t, "spin": sp, "lift": lf, "pose": pose})
        m["keys"] = keys
        m["fx"] = [{"t": 0.05, "dur": 99.0, "type": "trail", "style": "musou"}]
        m["sfx"] = [{"t": 0.0, "key": "vox_%s_musou_cry" % h["vox"], "db": -2.0}, {"t": 0.25, "key": "%s_spin" % h["swing"], "db": -10.0}]
    if mid == "MF":
        m["fx"] = [{"t": 0.0, "dur": 0.8, "type": "trail", "style": "musou"}] + h["mf_fx"]
        m["sfx"].append({"t": 0.6, "key": "musou_finisher_%s" % h["flavor"], "db": 1.0})
    return m


def make_hero(hid, h):
    rnd = random.Random(h["seed"])
    guard = rand_pose(rnd)
    moves = {mid: make_move(hid, h, mid, rnd) for mid in MOVE_TABLE}
    if hid == "fx_wei":
        moves["L1"]["hits"][0]["t"] = 0.18
        moves["H1"]["tele"] = 0.05
    return {
        "id": hid, "name": h["name"], "name_cn": h["name_cn"], "courtesy": h["courtesy"], "kingdom": h["kingdom"], "gender": h["gender"],
        "title": h["title"],
        "bio": "This hero exists to test the validator. They live only in a fixture folder. Nothing here is a real person.",
        "quote_start": "The test begins.", "quote_win": "The test is passed.", "quote_defeat": "The test failed.",
        "stats": h["stats"], "difficulty": h["difficulty"], "height": h["height"], "radius": round(0.45 * h["height"], 2),
        "appearance": {"body": h["body"], "face": {"shape": hid[-2:]}, "hair": {"style": "straight", "color": h["palette"]["accent"]},
                       "materials": {"plate": {"tex": "char/tex/steel_col.png", "tint": h["palette"]["metal"], "metal": 1, "rough": 0.4}}},
        "weapon": hid, "palette": h["palette"], "stance": h["stance"], "element": h["element"], "musou_flavor": h["flavor"], "da_run": False,
        "guard_pose": guard, "moves": moves,
    }


def make_weapon(hid, h):
    wd = h["weapon"]
    tiers = []
    skills = ["none", "range", "attack_speed", h["flavor"] if h["flavor"] in ("fire", "ice") else "critical_ko"]
    for i in range(4):
        tiers.append({"name": "%s %d" % (wd["name"], i + 1), "atk": round(1.0 + 0.2 * i, 2), "reach": round(1.0 + 0.05 * i, 2), "speed": 1.0,
                      "element": "none" if i == 0 else h["element"], "skill": skills[i], "glow": round(0.3 * i, 2), "cost": 0 if i == 0 else 400 * i,
                      "tint": wd["tint"]})
    model = {"blade": {"len": wd["length"], "width": 0.08}, "guard": "disc"}
    if wd["dual"]:
        model["left"] = {"blade": {"len": wd["length"], "width": 0.08}}
    return {"id": hid, "hero": hid, "name": wd["name"], "name_cn": "測試", "type": wd["type"], "grip": wd["grip"], "lore": "A fixture weapon.",
            "length": wd["length"], "dual": wd["dual"], "model": model, "tiers": tiers}


# ------------------------------------------------------------------------------------------ campaigns
def camp_a():
    return {
        "id": "fx_camp_a", "order": 1, "title": "Fixture Gate", "title_cn": "測試門", "year": 200, "place": "Test Plain", "kingdom": "shu",
        "default_heroes": ["fx_shu"],
        "intro": ["A river lies before the army.", "Beyond the river stands a walled camp.", "Open the gate and take the camp."],
        "outro_win": ["The camp is taken."], "outro_lose": ["The army falls back."],
        "map": {"theme": "plains", "size": [200, 160], "seed": 7, "time": "dusk", "sky": "plains",
                "sun": {"elev": 13, "azim": -35, "color": "#ffc794", "energy": 2.7}, "fog": {"density": 0.001, "color": "#5c6b94"},
                "weather": "clear", "ground": {"base": "dry"},
                "terrain": [{"type": "hills", "amp": 1.0}, {"type": "mound", "pos": [60, 40], "radius": 8, "height": 4}],
                "walls": [{"path": [[-100, 10], [100, 10]], "style": "rammed", "height": 7, "thick": 3,
                           "gates": [{"id": "gate_n", "at": 0.5, "kind": "great", "open": False}]}],
                "water": [{"kind": "river", "path": [[-100, -40], [100, -40]], "width": 12, "depth": 1.5, "flow": [1, 0], "ways": []}],
                "landmarks": [{"id": "bridge_1", "type": "bridge_stone", "pos": [0, -40], "yaw": 0, "scale": 1.0, "params": {"length": 20}},
                              {"id": "camp_hall", "type": "hall", "pos": [0, 70], "yaw": 180}],
                "props": [{"type": "tent", "pos": [-30, 20], "yaw": 15}], "fires": [{"pos": [10, 5], "radius": 2.5, "kind": "camp"}],
                "music": "battle_01", "ambience": "amb_plains"},
        "start": {"pos": [0, -60], "yaw": 0},
        "soldiers": {"enemy": 120, "ally": 30, "mix": {"spear": 0.6, "sword": 0.25, "archer": 0.1, "captain": 0.05}},
        "bases": [{"id": "south_camp", "name": "South Camp", "pos": [-40, -55], "radius": 9, "owner": "player", "captain": False},
                  {"id": "north_camp", "name": "North Camp", "pos": [0, 40], "radius": 9, "owner": "enemy", "captain": True}],
        "officers": [
            {"id": "boss_a", "hero": "fx_wei", "team": "enemy", "pos": [10, 50], "level": 1.2, "ai": "duelist", "boss": True, "arrive": "start",
             "lines": {"taunt": "You will not pass.", "low": "Hold the line!", "defeat": "I yield."}},
            {"id": "guard_a", "hero": None, "generic": {"name": "Gate Guard", "look": "spear_red", "weapon": "spear"}, "team": "enemy",
             "pos": [-20, 30], "level": 1.0, "ai": "guardian", "boss": False, "arrive": "start", "lines": {"taunt": "Halt!"}},
            {"id": "ally_lord", "hero": "fx_shu", "team": "ally", "pos": [-30, -58], "level": 1.0, "ai": "tactician", "boss": False, "arrive": "start",
             "lines": {"taunt": "Follow me!"}},
            {"id": "reinforce_b", "hero": "fx_wu", "team": "enemy", "pos": [40, 70], "level": 1.1, "ai": "charger", "boss": False, "arrive": "event",
             "lines": {"taunt": "I come late, but I come."}},
        ],
        "objectives": [
            {"id": "o1", "text": "Capture the North Camp", "type": "capture", "target": "north_camp", "main": True, "after": []},
            {"id": "o2", "text": "Defeat the enemy commander", "type": "defeat", "target": "boss_a", "main": True, "after": ["o1"]},
            {"id": "o3", "text": "Keep the ally lord alive", "type": "protect", "target": "ally_lord", "main": True, "after": []},
            {"id": "o4", "text": "Defeat 60 soldiers", "type": "kos", "count": 60, "main": False, "after": []},
            {"id": "o5", "text": "Hold out for one minute", "type": "survive", "time": 60, "main": False, "after": ["o1"]},
        ],
        "lose": [{"type": "player_dead"}, {"type": "timer", "time": 900}, {"type": "ally_dead", "target": "ally_lord"}, {"type": "base_lost", "target": "south_camp"}],
        "events": [
            {"id": "e_start", "when": {"type": "start"}, "once": True, "do": [{"type": "say", "speaker": "ally_lord", "text": "Cross the bridge and open the gate.", "time": 4}, {"type": "message", "text": "Cross the river.", "kind": "info"}]},
            {"id": "e_gate", "when": {"type": "time", "t": 30}, "once": True, "do": [{"type": "open_gate", "id": "gate_n"}, {"type": "message", "text": "The gate is open.", "kind": "good"}]},
            {"id": "e_reinf", "when": {"type": "officer_dead", "id": "guard_a"}, "once": True,
             "do": [{"type": "spawn_officer", "officer": "reinforce_b"}, {"type": "weather", "weather": "rain"}, {"type": "music", "track": "boss"}]},
            {"id": "e_kos", "when": {"type": "kos", "count": 40}, "once": True,
             "do": [{"type": "spawn_wave", "team": 1, "count": 12, "pos": [40, 70], "order": "hunt"}, {"type": "morale", "team": 1, "delta": -0.1}]},
            {"id": "e_enter", "when": {"type": "enter", "area": "north_camp"}, "once": True,
             "do": [{"type": "say", "speaker": "boss_a", "text": "Who dares enter my camp?", "time": 3}, {"type": "camera", "pos": [0, 40], "time": 3},
                    {"type": "objective_add", "objective": {"id": "o6", "text": "Defeat the late reinforcements", "type": "defeat", "target": "reinforce_b", "main": False, "after": ["o1"]}}]},
            {"id": "e_hp", "when": {"type": "hp_below", "ratio": 0.3, "target": "player"}, "once": True, "do": [{"type": "message", "text": "Your health is low.", "kind": "warn"}]},
            {"id": "e_base", "when": {"type": "base_captured", "id": "north_camp", "team": 0}, "once": True,
             "do": [{"type": "fire_attack", "pos": [0, 45], "radius": 8, "time": 10}, {"type": "retreat", "team": 1, "ids": []}, {"type": "order", "team": 1, "order": "hunt"}]},
            {"id": "e_obj", "when": {"type": "objective", "id": "o1"}, "once": True, "do": [{"type": "ally_order", "id": "ally_lord", "order": "goto", "pos": [0, 30]}, {"type": "timer", "time": 600, "text": "Reach the camp"}]},
        ],
        "rewards": {"gold": 500, "xp": 300, "unlock_heroes": [], "unlock_campaigns": ["fx_camp_b"]}, "par": {"time": 480, "kos": 150},
    }


def camp_b():
    return {
        "id": "fx_camp_b", "order": 2, "title": "Fixture Pass", "title_cn": "測試關", "year": 205, "place": "Test Pass", "kingdom": "wei",
        "default_heroes": ["fx_wei", "fx_wu"],
        "intro": ["A narrow pass lies ahead.", "The enemy holds the heights.", "Break through before dark."],
        "outro_win": ["The pass is open."], "outro_lose": ["The pass is lost."],
        "map": {"theme": "fortress", "size": [160, 200], "seed": 3, "time": "morning", "sky": "fortress", "weather": "clear",
                "music": "battle_02", "ambience": "amb_fortress"},
        "start": {"pos": [0, 80], "yaw": 180},
        "soldiers": {"enemy": 100, "ally": 20, "mix": {"spear": 0.5, "sword": 0.3, "archer": 0.15, "captain": 0.05}},
        "bases": [{"id": "pass_gate", "name": "Pass Gate", "pos": [0, -60], "radius": 10, "owner": "enemy", "captain": True}],
        "officers": [{"id": "warden", "hero": None, "generic": {"name": "Pass Warden", "look": "heavy_blue", "weapon": "halberd"}, "team": "enemy",
                      "pos": [0, -70], "level": 1.3, "ai": "guardian", "boss": True, "arrive": "start",
                      "lines": {"taunt": "Turn back.", "low": "Not yet!", "defeat": "The pass falls."}}],
        "objectives": [{"id": "p1", "text": "Capture the Pass Gate", "type": "capture", "target": "pass_gate", "main": True, "after": []},
                       {"id": "p2", "text": "Reach the far end", "type": "reach", "target": [0, -85, 8], "main": True, "after": ["p1"]}],
        "lose": [{"type": "player_dead"}, {"type": "timer", "time": 800}],
        "events": [{"id": "pe_start", "when": {"type": "start"}, "do": [{"type": "message", "text": "Break through the pass.", "kind": "info"}]}],
        "rewards": {"gold": 600, "xp": 350, "unlock_heroes": ["fx_wu"], "unlock_campaigns": []}, "par": {"time": 420, "kos": 120},
    }


FX_DOC = """# Effect catalog (fixture subset)
- `trail`: the sword ribbon. `style`: `blade heavy musou ink flame ice lightning petals water wind dragon dark poison light spirit`.
- `crescent`: a wave. Presets: **crescent_flat crescent_up**.
- `shockwave`: Presets: **shock_ring shock_dome**.
- `pillar`: Presets: **pillar_fire pillar_light**.
- `spikes`: Presets: **spikes_ice spikes_earth**.
- `storm`: Presets: **storm_snow storm_ember**.
Old calls as types: `hit` (`heavy`), `slam`, `sweep`, `musou_burst`.
**finish_slam finish_nova finish_ice_age**
"""

SOUND_DOC = """# Sound keys (fixture subset)
## 1. How to use a key
Text.
## 2. Sound effect keys
| key | var | note |
|---|---|---|
| `swing_lblade_light` | 3 | x |
| `swing_lblade_heavy` | 3 | x |
| `swing_lblade_spin` | 3 | x |
| `swing_hblade_light` | 3 | x |
| `swing_hblade_heavy` | 3 | x |
| `swing_hblade_spin` | 3 | x |
| `vox_m_grunt_heavy` | 3 | x |
| `vox_f_grunt_heavy` | 3 | x |
| `vox_m_musou_cry` | 3 | x |
| `vox_f_musou_cry` | 3 | x |
| `musou_finisher_blade` | 3 | x |
| `musou_finisher_fire` | 3 | x |
| `musou_finisher_ice` | 3 | x |
| `hit_flesh_light` | 3 | x |
| `amb_plains` | 1 | x |
| `amb_fortress` | 1 | x |
## 3. Music track ids
| id | use |
|---|---|
| `battle_01` | x |
| `battle_02` | x |
| `boss` | x |
| `victory` | x |
| `defeat` | x |
"""


HERO_DOC_TMPL = """<!--HERO id=%(id)s|kingdom=%(kingdom)s|gender=%(gender)s|weapon=%(wname)s|rhythm=r|effect=e|element=%(element)s|stance=%(stance)s-->

## %(name)s [%(id)s]
- **Body:** Age 30, h %(height).2f = 1.8 m.
- **Suggested stats:** hp %(hp)d, atk %(atk).2f, def %(def).2f, speed %(speed).1f, musou %(musou).2f, difficulty %(difficulty)d.
"""

CAMP_DOC = """# CAMPAIGNS (fixture)
| # | id | Title | Year, season | Map theme | Time and weather | Kingdom, default hero | Unique mechanic | Difficulty |
|---|---|---|---|---|---|---|---|---|
| 1 | `fx_camp_a` | Fixture Gate | 200, summer | plains | dusk | shu, fx_shu | none | 1 |
| 2 | `fx_camp_b` | Fixture Pass | 205, autumn | fortress | morning | wei, fx_wei | none | 2 |

| Campaign | Unlocks heroes | Unlocks campaign |
|---|---|---|
| fx_camp_a | none | fx_camp_b |
| fx_camp_b | fx_wu | none |
"""


def main():
    hero_doc = "# HEROES (fixture)\n"
    for hid, h in HEROES.items():
        st = h["stats"]
        hero_doc += HERO_DOC_TMPL % dict(id=hid, kingdom=h["kingdom"], gender=h["gender"], wname=h["weapon"]["name"], element=h["element"], stance=h["stance"],
                                       name=h["name"], height=h["height"], hp=st["hp"], atk=st["atk"], speed=st["speed"], musou=st["musou"],
                                       difficulty=h["difficulty"], **{"def": st["def"]})
    w("docs/HEROES.md", text=hero_doc)
    w("docs/CAMPAIGNS.md", text=CAMP_DOC)
    w("docs/FX_CATALOG.md", text=FX_DOC)
    w("docs/SOUND_KEYS.md", text=SOUND_DOC)
    for hid, h in HEROES.items():
        w("game/data/heroes/%s.json" % hid, make_hero(hid, h))
        w("game/data/weapons/%s.json" % hid, make_weapon(hid, h))
        w("game/assets/heroes/%s.bin" % hid, binary=True)
        w("game/assets/heroes/%s.json" % hid, {"format": "cbm2"})
        w("game/assets/ui/portraits/%s.png" % hid, binary=True)
        w("game/assets/weapons/%s.bin" % hid, binary=True)
        w("game/assets/weapons/%s.json" % hid, {"format": "cbm2"})
        if h["weapon"]["dual"]:
            w("game/assets/weapons/%s_l.bin" % hid, binary=True)
            w("game/assets/weapons/%s_l.json" % hid, {"format": "cbm2"})
    w("game/data/campaigns/fx_camp_a.json", camp_a())
    w("game/data/campaigns/fx_camp_b.json", camp_b())
    w("game/data/index.json", {"heroes": {"shu": ["fx_shu"], "wei": ["fx_wei"], "wu": ["fx_wu"], "other": []}, "campaigns": ["fx_camp_a", "fx_camp_b"]})
    w("game/assets/char/tex/steel_col.png", binary=True)
    for sky in ("plains", "fortress"):
        w("game/assets/world/hdri/%s.hdr" % sky, binary=True)
    w("game/assets/world/themes.json", {"plains": {}, "fortress": {}})


if __name__ == "__main__":
    main()
