#!/usr/bin/env python3
"""Validates the UI-preview fixtures written by _build.py. Prints OK or the list of failures."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REAL_INDEX = os.path.join(HERE, "..", "..", "..", "next", "game", "data", "index.json")

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def load(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    data = json.loads(text)
    # pretty-printed with one tab, real UTF-8 characters (no \u escapes)
    check(text == json.dumps(data, ensure_ascii=False, indent="\t") + "\n", "format (1-tab indent, no escapes): " + path)
    check("\\u" not in text, "unicode escapes found: " + path)
    return data


def words(s):
    return s.split()


def sentences(s):
    return len(re.findall(r"[.!?](?:\s|$)", s))


def is_hex(s):
    return isinstance(s, str) and re.fullmatch(r"#[0-9a-f]{6}", s) is not None


def is_cjk(s):
    return isinstance(s, str) and len(s) > 0 and all("\u4e00" <= c <= "\u9fff" for c in s)


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


MOVE_IDS = ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MU", "MF"]
STANCES = {"one", "two", "dual", "bow", "fist", "fan", "caster"}
ELEMENTS = {"none", "fire", "ice", "lightning", "wind", "water", "poison", "light", "dark"}
SKILLS = {"none", "fire", "ice", "lightning", "wind", "poison", "lifesteal", "musou_gain", "attack_speed", "range",
          "guard_break", "armor", "critical_ko", "wave_on_h4", "heal_on_ko"}
GRIPS = {"one", "two", "dual", "bow", "fist", "fan", "staff"}
THEMES = {"plains", "fortress", "river_night", "forest_fire", "mountain", "snow", "castle_town", "marsh", "canyon",
          "autumn_plateau"}
WEATHER = {"clear", "rain", "snow", "ash", "leaves", "embers", "fog"}
OBJ_TYPES = {"defeat", "capture", "reach", "survive", "protect", "kos", "escort", "defend_base"}
YEARS = {"yellow_turban": 184, "hulao_gate": 190, "guandu": 200, "changban": 208, "red_cliffs": 208,
         "tong_gate": 211, "hefei": 215, "dingjun": 219, "yiling": 222, "wuzhang": 234}
STARTERS = ["zhao_yun", "guan_yu", "cao_cao", "xiahou_dun", "sun_ce", "zhou_yu"]
FEMALE = {"huang_yueying", "zhurong", "zhen_ji", "cai_wenji", "sun_shangxiang", "da_qiao", "xiao_qiao"}
LONG_BIO = {"zhou_yu", "cao_cao", "liu_bei", "lu_bu"}

HERO_KEYS = {"id", "name", "name_cn", "courtesy", "kingdom", "gender", "title", "bio", "quote_start", "quote_win",
             "quote_defeat", "stats", "difficulty", "height", "weapon", "stance", "element", "palette", "moves"}
WEAPON_KEYS = {"id", "hero", "name", "name_cn", "type", "grip", "lore", "length", "dual", "tiers"}
TIER_KEYS = {"name", "atk", "reach", "speed", "element", "skill", "glow", "cost", "tint"}
CAMPAIGN_KEYS = {"id", "order", "title", "title_cn", "year", "place", "kingdom", "default_heroes", "intro",
                 "outro_win", "outro_lose", "objectives", "rewards", "par", "map"}
OBJ_KEYS = {"id", "text", "type", "main", "target", "count", "time"}


def main():
    # ---- index
    real = load_plain(REAL_INDEX)
    idx_path = os.path.join(HERE, "index.json")
    check(os.path.exists(idx_path), "missing index.json")
    index = json.load(open(idx_path, encoding="utf-8"))
    check(index == real, "index.json differs from the real index.json")
    hero_kingdom = {}
    for k in ("shu", "wei", "wu", "other"):
        for h in real["heroes"][k]:
            hero_kingdom[h] = k
    hero_ids = [h for k in ("shu", "wei", "wu", "other") for h in real["heroes"][k]]
    campaign_ids = real["campaigns"]
    check(len(hero_ids) == 36 and len(set(hero_ids)) == 36, "index must list 36 unique heroes")
    check([len(real["heroes"][k]) for k in ("shu", "wei", "wu", "other")] == [10, 10, 10, 6], "index kingdom sizes")
    check(len(campaign_ids) == 10, "index must list 10 campaigns")
    playable = {h for h in hero_ids if hero_kingdom[h] != "other"}

    # ---- file sets
    for kind, ids in (("heroes", hero_ids), ("weapons", hero_ids), ("campaigns", campaign_ids)):
        found = sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(HERE, kind, "*.json")))
        check(found == sorted(ids), "%s files do not match index (extra %s, missing %s)" % (
            kind, sorted(set(found) - set(ids)), sorted(set(ids) - set(found))))

    # ---- heroes
    all_moves = {}
    palettes = set()
    mains = set()
    for hid in hero_ids:
        p = os.path.join(HERE, "heroes", hid + ".json")
        if not os.path.exists(p):
            continue
        h = load(p)
        t = "hero %s: " % hid
        check(set(h) == HERO_KEYS, t + "keys %s" % sorted(set(h) ^ HERO_KEYS))
        check(h.get("id") == hid, t + "id")
        for k in ("name", "title", "bio", "quote_start", "quote_win", "quote_defeat", "courtesy"):
            check(isinstance(h.get(k), str), t + k + " type")
        for k in ("name", "title", "bio", "quote_start", "quote_win", "quote_defeat"):
            check(isinstance(h.get(k), str) and h[k].strip() != "", t + k + " empty")
        check(is_cjk(h.get("name_cn")), t + "name_cn must be CJK characters")
        check(h.get("kingdom") == hero_kingdom[hid], t + "kingdom")
        check(h.get("gender") == ("f" if hid in FEMALE else "m"), t + "gender")
        check(h.get("weapon") == hid, t + "weapon")
        check(h.get("stance") in STANCES, t + "stance")
        check(h.get("element") in ELEMENTS, t + "element")
        check(isinstance(h.get("difficulty"), int) and not isinstance(h["difficulty"], bool)
              and 1 <= h["difficulty"] <= 5, t + "difficulty")
        check(is_num(h.get("height")) and 0.9 <= h["height"] <= 1.15, t + "height")
        st = h.get("stats", {})
        check(set(st) == {"hp", "atk", "def", "speed", "musou"}, t + "stats keys")
        check(isinstance(st.get("hp"), int) and 80 <= st["hp"] <= 140, t + "hp")
        for k in ("atk", "def"):
            check(is_num(st.get(k)) and 0.8 <= st[k] <= 1.3, t + k)
        check(is_num(st.get("speed")) and 5.8 <= st["speed"] <= 7.4, t + "speed")
        check(is_num(st.get("musou")) and 0.8 <= st["musou"] <= 1.4, t + "musou")
        pal = h.get("palette", {})
        check(set(pal) == {"main", "accent", "metal", "trim", "fx", "fx2"}, t + "palette keys")
        check(all(is_hex(v) for v in pal.values()), t + "palette hex")
        check(len(set(pal.values())) == 6, t + "palette has repeated colors")
        palettes.add(tuple(sorted(pal.items())))
        mains.add(pal.get("main"))
        # moves
        mv = h.get("moves", {})
        check(list(mv) == MOVE_IDS, t + "moves ids %s" % list(mv))
        for mid, m in mv.items():
            check(isinstance(m, dict) and set(m) == {"name"} and isinstance(m["name"], str), t + "move %s shape" % mid)
            n = m.get("name", "") if isinstance(m, dict) else ""
            check(1 <= len(words(n)) <= 3, t + "move %s name word count: %r" % (mid, n))
            check(n == n.strip() and n != "", t + "move %s name blank" % mid)
            all_moves.setdefault(n.lower(), []).append((hid, mid))
        # text lengths
        title, bio = h.get("title", ""), h.get("bio", "")
        if hid == "zhuge_liang":
            check(len(title) == 38, t + "title must be 38 chars, is %d" % len(title))
        elif hid in ("huang_yueying", "sun_shangxiang"):
            check(len(title) >= 30, t + "title must be 30+ chars, is %d" % len(title))
        elif hid == "zhurong":
            check(len(title) >= 28, t + "title must be 28+ chars, is %d" % len(title))
        else:
            check(12 <= len(title) <= 26, t + "title must be 12-26 chars, is %d" % len(title))
        if hid in LONG_BIO:
            check(370 <= len(bio) <= 390, t + "bio must be 370-390 chars, is %d" % len(bio))
            check(sentences(bio) == 4, t + "long bio must have 4 sentences, has %d" % sentences(bio))
        else:
            check(160 <= len(bio) <= 260, t + "bio must be 160-260 chars, is %d" % len(bio))
            check(sentences(bio) == 3, t + "bio must have 3 sentences, has %d" % sentences(bio))
    for n, where in all_moves.items():
        check(len(where) == 1, "move name %r is used more than once: %s" % (n, where))
    check(len(all_moves) == 36 * 15, "expected 540 distinct move names, got %d" % len(all_moves))
    check(len(palettes) == 36, "palettes must all differ")
    check(len(mains) == 36, "main palette colors must all differ")

    # ---- weapons
    for hid in hero_ids:
        p = os.path.join(HERE, "weapons", hid + ".json")
        if not os.path.exists(p):
            continue
        w = load(p)
        t = "weapon %s: " % hid
        check(set(w) == WEAPON_KEYS, t + "keys %s" % sorted(set(w) ^ WEAPON_KEYS))
        check(w.get("id") == hid and w.get("hero") == hid, t + "id/hero")
        check(isinstance(w.get("name"), str) and w["name"] != "", t + "name")
        check(is_cjk(w.get("name_cn")), t + "name_cn must be CJK characters")
        check(isinstance(w.get("type"), str) and w["type"] != "", t + "type")
        check(w.get("grip") in GRIPS, t + "grip")
        check(isinstance(w.get("dual"), bool), t + "dual type")
        hp = os.path.join(HERE, "heroes", hid + ".json")
        if os.path.exists(hp):
            hero = json.load(open(hp, encoding="utf-8"))
            check(w.get("dual") == (hero["stance"] == "dual"), t + "dual flag must match stance")
        check(is_num(w.get("length")) and 0.6 <= w["length"] <= 2.4, t + "length")
        lore = w.get("lore", "")
        check(isinstance(lore, str), t + "lore type")
        want = 3 if hid == "sun_shangxiang" else None
        ns = sentences(lore)
        if want:
            check(ns == 3, t + "lore must have 3 sentences, has %d" % ns)
        else:
            check(1 <= ns <= 2, t + "lore must have 1-2 sentences, has %d" % ns)
        tiers = w.get("tiers", [])
        check(isinstance(tiers, list) and len(tiers) == 4, t + "needs exactly 4 tiers")
        if isinstance(tiers, list) and len(tiers) == 4:
            for i, tr in enumerate(tiers):
                tt = t + "tier %d: " % i
                check(set(tr) == TIER_KEYS, tt + "keys %s" % sorted(set(tr) ^ TIER_KEYS))
                check(tr.get("cost") == [0, 600, 1500, 3200][i] and isinstance(tr.get("cost"), int), tt + "cost")
                check(tr.get("skill") in SKILLS, tt + "skill %r" % tr.get("skill"))
                check(tr.get("element") in ELEMENTS, tt + "element")
                check(is_hex(tr.get("tint")), tt + "tint")
                check(isinstance(tr.get("name"), str) and 1 <= len(words(tr["name"])) <= 4, tt + "name words: %r" % tr.get("name"))
                check(is_num(tr.get("atk")) and 1.0 <= tr["atk"] <= 1.6, tt + "atk")
                check(is_num(tr.get("reach")) and 1.0 <= tr["reach"] <= 1.3, tt + "reach")
                check(is_num(tr.get("speed")) and 1.0 <= tr["speed"] <= 1.15, tt + "speed")
                check(tr.get("glow") == [0.0, 0.1, 0.4, 0.9][i], tt + "glow")
            check(tiers[0]["skill"] == "none", t + "tier 0 skill must be none")
            check(all(tiers[i]["atk"] < tiers[i + 1]["atk"] for i in range(3)), t + "atk must rise")
            check(len({tr["name"] for tr in tiers}) == 4, t + "tier names must differ")
            check(len({tr["tint"] for tr in tiers}) == 4, t + "tints must differ")
            if hid in ("zhao_yun", "guan_yu"):
                check(len(tiers[3]["name"]) >= 34, t + "tier 3 name must be 34+ chars, is %d" % len(tiers[3]["name"]))

    # ---- campaigns
    unlocked_by = {}
    earlier_unlocks = set(STARTERS)
    for order, cid in enumerate(campaign_ids, start=1):
        p = os.path.join(HERE, "campaigns", cid + ".json")
        if not os.path.exists(p):
            continue
        c = load(p)
        t = "campaign %s: " % cid
        check(set(c) == CAMPAIGN_KEYS, t + "keys %s" % sorted(set(c) ^ CAMPAIGN_KEYS))
        check(c.get("id") == cid, t + "id")
        check(c.get("order") == order, t + "order")
        check(c.get("year") == YEARS[cid], t + "year %r" % c.get("year"))
        check(is_cjk(c.get("title_cn")), t + "title_cn must be CJK characters")
        title = c.get("title", "")
        if cid == "red_cliffs":
            check(len(title) == 32, t + "title must be 32 chars, is %d" % len(title))
        else:
            check(14 <= len(title) <= 30, t + "title must be 14-30 chars, is %d" % len(title))
        check(isinstance(c.get("place"), str) and c["place"] != "", t + "place")
        check(c.get("kingdom") in ("shu", "wei", "wu"), t + "kingdom")
        dh = c.get("default_heroes", [])
        check(isinstance(dh, list) and 1 <= len(dh) <= 3 and all(x in hero_ids for x in dh), t + "default_heroes")
        check(all(x in earlier_unlocks for x in dh), t + "default hero is not available at this point: %s" % dh)
        intro = c.get("intro", [])
        check(isinstance(intro, list) and len(intro) == 3, t + "intro needs exactly 3 paragraphs")
        for i, para in enumerate(intro):
            check(120 <= len(para) <= 260, t + "intro paragraph %d must be 120-260 chars, is %d" % (i + 1, len(para)))
        ow, ol = c.get("outro_win", []), c.get("outro_lose", [])
        check(isinstance(ow, list) and 1 <= len(ow) <= 2 and all(isinstance(x, str) and x for x in ow), t + "outro_win")
        check(isinstance(ol, list) and len(ol) == 1 and all(isinstance(x, str) and x for x in ol), t + "outro_lose")
        objs = c.get("objectives", [])
        check(isinstance(objs, list) and len(objs) == 4, t + "needs exactly 4 objectives")
        if isinstance(objs, list) and len(objs) == 4:
            for i, o in enumerate(objs):
                to = t + "objective %d: " % (i + 1)
                check(set(o) == OBJ_KEYS, to + "keys %s" % sorted(set(o) ^ OBJ_KEYS))
                check(o.get("id") == "o%d" % (i + 1), to + "id")
                check(o.get("type") in OBJ_TYPES, to + "type")
                check(isinstance(o.get("main"), bool) and o["main"] == (i < 2), to + "main flag")
                check(isinstance(o.get("text"), str) and o["text"] != "", to + "text")
                check(isinstance(o.get("target"), str), to + "target type")
                check(isinstance(o.get("count"), int) and o["count"] >= 0, to + "count")
                check(isinstance(o.get("time"), int) and o["time"] >= 0, to + "time")
                if o.get("type") == "kos":
                    check(o["count"] > 0, to + "kos needs a count")
                if o.get("type") == "survive":
                    check(o["time"] > 0, to + "survive needs a time")
        rw = c.get("rewards", {})
        check(set(rw) == {"gold", "xp", "unlock_heroes", "unlock_campaigns"}, t + "rewards keys")
        check(isinstance(rw.get("gold"), int) and isinstance(rw.get("xp"), int), t + "gold/xp types")
        uh = rw.get("unlock_heroes", [])
        check(isinstance(uh, list) and len(uh) >= 1, t + "unlock_heroes")
        for x in uh:
            check(x in playable, t + "unlock hero %r is not a playable hero" % x)
            check(x not in STARTERS, t + "unlock hero %r is a starter" % x)
            check(x not in unlocked_by, t + "hero %r unlocked twice (%s and %s)" % (x, unlocked_by.get(x), cid))
            unlocked_by[x] = cid
        nxt = [campaign_ids[order]] if order < len(campaign_ids) else []
        check(rw.get("unlock_campaigns") == nxt, t + "unlock_campaigns should be %s" % nxt)
        earlier_unlocks |= set(uh)
        par = c.get("par", {})
        check(set(par) == {"time", "kos"} and all(isinstance(v, int) and v > 0 for v in par.values()), t + "par")
        mp = c.get("map", {})
        check(set(mp) == {"theme", "size", "seed", "time", "weather", "music"}, t + "map keys")
        check(mp.get("theme") in THEMES, t + "map theme")
        check(isinstance(mp.get("size"), list) and len(mp["size"]) == 2 and all(isinstance(v, int) for v in mp["size"]),
              t + "map size")
        check(isinstance(mp.get("seed"), int), t + "map seed")
        check(mp.get("time") in ("dawn", "noon", "dusk", "night"), t + "map time")
        check(mp.get("weather") in WEATHER, t + "map weather")
        check(mp.get("music") == "battle_%02d" % order, t + "map music")
    check(set(unlocked_by) <= playable - set(STARTERS), "unlock set out of range")
    check(set(unlocked_by) == playable - set(STARTERS), "every non-starter playable hero should be unlocked once; missing %s"
          % sorted((playable - set(STARTERS)) - set(unlocked_by)))

    if errors:
        print("FAILED (%d problems)" % len(errors))
        for e in errors:
            print(" -", e)
        sys.exit(1)
    nh = len(glob.glob(os.path.join(HERE, "heroes", "*.json")))
    nw = len(glob.glob(os.path.join(HERE, "weapons", "*.json")))
    nc = len(glob.glob(os.path.join(HERE, "campaigns", "*.json")))
    print("OK  (index 1, heroes %d, weapons %d, campaigns %d)" % (nh, nw, nc))


def load_plain(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    main()
