#!/usr/bin/env python3
"""Writes bad_cases.json: deliberately broken variants of the good tree, each with the diagnostic it must produce.

Each case: {"name", "ops": [...], "expect": [{"code", "severity", "file", "path" | "path_prefix", "contains"?}], "opts": {...}}
Operations on a copy of good/ (paths are JSON paths as in diagnostics, e.g. moves.L1.hits[0].dmg):
  {"file", "set", "value"}   {"file", "set", "from_file", "from_path"}   {"file", "del"}   {"file", "append", "value"}
  {"file", "copy", "to"}     {"delete_file"}   {"write_file", "text"}   {"copy_file", "to"}
Run: python3 tools/check/tests/data_fixtures/make_bad.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SHU = "game/data/heroes/fx_shu.json"
WEI = "game/data/heroes/fx_wei.json"
WU = "game/data/heroes/fx_wu.json"
WSHU = "game/data/weapons/fx_shu.json"
WWU = "game/data/weapons/fx_wu.json"
CA = "game/data/campaigns/fx_camp_a.json"
CB = "game/data/campaigns/fx_camp_b.json"
IDX = "game/data/index.json"

cases = []


def case(name, ops, *expect, **opts):
    cases.append({"name": name, "ops": ops, "expect": list(expect), "opts": opts})


def CLEAN(file):
    return {"clean": file}


def E(code, file, path=None, prefix=None, sev="error", contains=None):
    d = {"code": code, "severity": sev, "file": file}
    if path is not None:
        d["path"] = path
    if prefix is not None:
        d["path_prefix"] = prefix
    if contains:
        d["contains"] = contains
    return d


def W(code, file, path=None, prefix=None, contains=None):
    return E(code, file, path, prefix, "warning", contains)


def S(f, path, value):
    return {"file": f, "set": path, "value": value}


def D(f, path):
    return {"file": f, "del": path}


# ------------------------------------------------------------------ hero schema
case("hero_missing_L5", [D(SHU, "moves.L5")], E("missing", "fx_shu.json", "moves", contains="L5"))
case("hero_missing_MF", [D(SHU, "moves.MF")], E("missing", "fx_shu.json", "moves", contains="MF"))
case("hero_id_mismatch", [S(SHU, "id", "other_id")], E("id", "fx_shu.json", "id"))
case("hero_bad_kingdom", [S(SHU, "kingdom", "han")], E("unknown-value", "fx_shu.json", "kingdom"))
case("hero_kingdom_vs_index", [S(SHU, "kingdom", "wei")], E("kingdom", "fx_shu.json", "kingdom"))
case("hero_bad_gender", [S(SHU, "gender", "x")], E("unknown-value", "fx_shu.json", "gender"))
case("hero_hp_range", [S(SHU, "stats.hp", 1000)], E("range", "fx_shu.json", "stats.hp"))
case("hero_speed_soft", [S(SHU, "stats.speed", 9.5)], W("range", "fx_shu.json", "stats.speed"))
case("hero_palette_color", [S(SHU, "palette.main", "red")], E("type", "fx_shu.json", "palette.main"))
case("hero_boss_stats_wide_ok", [S(SHU, "kingdom", "other"), S(SHU, "stats.hp", 450), S(SHU, "stats.speed", 4.4)], E("kingdom", "fx_shu.json", "kingdom"), {"absent": {"code": "range", "severity": "error", "file": "fx_shu.json", "path": "stats.hp"}}, {"absent": {"code": "range", "severity": "error", "file": "fx_shu.json", "path": "stats.speed"}})
case("hero_playable_hp_hard", [S(SHU, "stats.hp", 450)], E("range", "fx_shu.json", "stats.hp"))
case("hero_weapon_spin_ok", [S(SHU, "moves.L1.keys[1].pose.sword", [540, 0, 0])], {"clean": "fx_shu.json"})
case("hero_weapon_spin_too_big", [S(SHU, "moves.L1.keys[1].pose.sword", [9000, 0, 0])], E("range", "fx_shu.json", "moves.L1.keys[1].pose.sword"))
case("hit_negative_knock_ok", [S(SHU, "moves.L1.hits[0].knock", -6)], {"clean": "fx_shu.json"})
case("hero_missing_quote", [D(SHU, "quote_win")], E("missing", "fx_shu.json", "", contains="quote_win"))
case("hero_unknown_key", [S(SHU, "foo", 1)], W("unknown-key", "fx_shu.json", "foo"))
case("hero_bad_stance", [S(SHU, "stance", "sword")], E("unknown-value", "fx_shu.json", "stance"))
case("hero_bad_element", [S(SHU, "element", "plasma")], E("unknown-value", "fx_shu.json", "element"))
case("hero_bad_flavor", [S(SHU, "musou_flavor", "gold")], E("unknown-value", "fx_shu.json", "musou_flavor"))
case("hero_height_range", [S(SHU, "height", 3.0)], E("range", "fx_shu.json", "height"))
case("hero_difficulty_type", [S(SHU, "difficulty", 1.5)], E("type", "fx_shu.json", "difficulty"))
case("hero_bio_short", [S(SHU, "bio", "One sentence only.")], W("text", "fx_shu.json", "bio"))
case("hero_guard_joint_typo", [S(SHU, "guard_pose.ua_rr", [0, 0, 0])], E("unknown-joint", "fx_shu.json", "guard_pose.ua_rr"))
case("hero_pose_radians", [S(SHU, "moves.L1.keys[1].pose.spine", [1000, 0, 0])], E("range", "fx_shu.json", "moves.L1.keys[1].pose.spine"))
case("hero_pose_vec", [S(SHU, "moves.L1.keys[1].pose.spine", [1, 2])], E("type", "fx_shu.json", "moves.L1.keys[1].pose.spine"))
case("hero_ik_aim_zero", [S(SHU, "moves.L1.keys[1].ik", {"aim": [0, 0, 0]})], E("range", "fx_shu.json", "moves.L1.keys[1].ik.aim"))
case("hero_ik_unknown", [S(SHU, "moves.L1.keys[1].ik", {"grip_x": [0, 0, 0]})], E("unknown-joint", "fx_shu.json", "moves.L1.keys[1].ik.grip_x"))
case("hero_pose_ik_aim_zero", [S(SHU, "moves.L1.keys[1].pose.aim", [0, 0, 0])], E("range", "fx_shu.json", "moves.L1.keys[1].pose.aim"))
case("hero_pose_ik_ok", [S(SHU, "moves.L1.keys[1].pose.grip_r", [0.2, 1.0, 0.3]), S(SHU, "moves.L1.keys[1].pose.reach", 0.5), S(SHU, "guard_pose.aim", [0, 0, 1])], {"clean": "fx_shu.json"})
case("hero_guard_ik_typo", [S(SHU, "guard_pose.grip_rr", [0, 1, 0])], E("unknown-joint", "fx_shu.json", "guard_pose.grip_rr"))
case("weapon_missing_keys", [{"write_file": WWU, "text": "{\"id\": \"fx_wu\"}"}], E("missing", "fx_wu.json", "", contains="tiers"))
case("camp_missing_keys", [{"write_file": CB, "text": "{\"id\": \"fx_camp_b\"}"}], E("missing", "fx_camp_b.json", "", contains="objectives"))
case("hero_appearance_empty", [S(SHU, "appearance", {})], W("appearance-empty", "fx_shu.json", "appearance"))
case("hero_texture_missing", [S(SHU, "appearance.materials.plate.tex", "char/tex/nope.png")], W("asset", "fx_shu.json", "appearance.materials.plate.tex"))
case("hero_res_missing_strict", [S(SHU, "appearance.face.map", "res://assets/heroes/nope.png")], E("asset", "fx_shu.json", "appearance.face.map"), strict_assets=True)
# ------------------------------------------------------------------ moves
case("move_dur_negative", [S(SHU, "moves.L1.dur", -1)], E("range", "fx_shu.json", "moves.L1.dur"))
case("move_hit_after_end", [S(SHU, "moves.L1.hits[0].t", 5)], E("range", "fx_shu.json", "moves.L1.hits[0].t"))
case("move_hit_shape", [S(SHU, "moves.L1.hits[0].shape", "cone")], E("unknown-value", "fx_shu.json", "moves.L1.hits[0].shape"))
case("move_shape_field", [S(SHU, "moves.L1.hits[0].shape", "line")], E("missing", "fx_shu.json", "moves.L1.hits[0].width"))
case("move_light_dmg_far", [S(SHU, "moves.L1.hits[0].dmg", 60)], E("balance", "fx_shu.json", "moves.L1.hits[0].dmg"))
case("move_light_dmg_soft", [S(SHU, "moves.L1.hits[0].dmg", 18)], W("balance", "fx_shu.json", "moves.L1.hits[0].dmg"))
case("move_heavy_low", [S(SHU, "moves.H1.hits[0].dmg", 2)], E("balance", "fx_shu.json", "moves.H1.hits"))
case("move_mu_hit_high", [S(SHU, "moves.MU.hits[2].dmg", 40)], E("balance", "fx_shu.json", "moves.MU.hits[2].dmg"))
case("move_l1_timing_soft", [S(SHU, "moves.L1.hits[0].t", 0.30)], W("timing", "fx_shu.json", "moves.L1.hits[0].t"))
case("move_l1_timing_hard", [S(SHU, "moves.L1.hits[0].t", 0.40)], E("timing", "fx_shu.json", "moves.L1.hits[0].t"))
case("move_heavy_windup", [S(SHU, "moves.H4.hits[0].t", 0.12)], W("timing", "fx_shu.json", "moves.H4.hits[0].t"))
case("move_keys_unsorted", [S(SHU, "moves.L1.keys[2].t", 0.01)], E("order", "fx_shu.json", "moves.L1.keys[2].t"))
case("move_keys_few", [D(SHU, "moves.L1.keys[3]"), D(SHU, "moves.L1.keys[2]")], W("few-keys", "fx_shu.json", "moves.L1.keys"))
case("move_missing_fx", [D(SHU, "moves.L1.fx")], W("missing-default", "fx_shu.json", "moves.L1", contains="fx"))
case("hit_missing_knock", [D(SHU, "moves.L1.hits[0].knock")], W("missing-default", "fx_shu.json", "moves.L1.hits[0]", contains="knock"))
case("hit_break_large_ok", [S(SHU, "moves.H5.hits[0].break", 60)], {"clean": "fx_shu.json"})
case("proj_speed_zero_ok", [S(SHU, "moves.L1.projectiles", [{"t": 0.1, "kind": "orb", "speed": 0, "life": 1.5, "radius": 0.4, "count": 1, "dmg": 12}])], {"clean": "fx_shu.json"})
case("move_light_ref_missing", [S(SHU, "moves.L1.light", "L9")], E("combo-ref", "fx_shu.json", "moves.L1.light"))
case("move_unreachable", [{"file": SHU, "copy": "moves.H5", "to": "moves.H6"}], E("combo-unreachable", "fx_shu.json", "moves.H6"))
case("move_cancel_after_dur", [S(SHU, "moves.L2.cancel", 0.5)], E("timing", "fx_shu.json", "moves.L2.cancel"))
case("move_heavy_ref_convention", [S(SHU, "moves.L1.heavy", "H3")], W("combo-convention", "fx_shu.json", "moves.L1.heavy"))
case("move_no_recovery", [S(SHU, "moves.L2.hits[0].t", 0.46)], W("no-recovery", "fx_shu.json", "moves.L2.hits"))
CH_OK = [{"file": SHU, "copy": "moves.H1", "to": "moves.H1_1"}, {"file": SHU, "copy": "moves.H1", "to": "moves.H1_2"},
         S(SHU, "moves.H1.charge", {"t": 0.30, "stages": [0.5, 1.1], "moves": ["H1_1", "H1_2"], "walk": 2.0, "armor_stage": 2, "fx": [{"stage": 1, "type": "crescent_flat"}, {"stage": 2, "type": "crescent_flat"}]})]
case("charge_ok", CH_OK, {"clean": "fx_shu.json"})
case("charge_move_missing", CH_OK + [S(SHU, "moves.H1.charge.moves", ["H1_1", "H1_9"])], E("combo-ref", "fx_shu.json", "moves.H1.charge.moves[1]"))
case("charge_too_few_moves", CH_OK + [S(SHU, "moves.H1.charge.moves", ["H1_1"])], E("range", "fx_shu.json", "moves.H1.charge.moves"))
case("charge_fx_stage", CH_OK + [S(SHU, "moves.H1.charge.fx[1].stage", 5)], E("range", "fx_shu.json", "moves.H1.charge.fx[1].stage"))
case("charge_t_range", CH_OK + [S(SHU, "moves.H1.charge.t", 9)], E("range", "fx_shu.json", "moves.H1.charge.t"))
case("charge_unreachable_without_ref", [{"file": SHU, "copy": "moves.H1", "to": "moves.H1_1"}], E("combo-unreachable", "fx_shu.json", "moves.H1_1"))
case("guard_counter_ok", [S(SHU, "guard_counter", {"move": "H1", "from": 0.14, "dmg": 0.8, "cooldown": 1.5})], {"clean": "fx_shu.json"})
case("guard_counter_move", [S(SHU, "guard_counter", {"move": "HX", "from": 0.14, "dmg": 0.8, "cooldown": 1.5})], E("combo-ref", "fx_shu.json", "guard_counter.move"))
case("guard_counter_from", [S(SHU, "guard_counter", {"move": "H1", "from": 3.0, "dmg": 0.8, "cooldown": 1.5})], E("range", "fx_shu.json", "guard_counter.from"))
case("freeze_ok", [S(SHU, "moves.MF.freeze", [{"t": 0.6, "dur": 0.35, "fx": [{"t": 0, "type": "crescent_flat"}]}])], {"clean": "fx_shu.json"})
case("freeze_t_range", [S(SHU, "moves.MF.freeze", [{"t": 9, "dur": 0.35}])], E("range", "fx_shu.json", "moves.MF.freeze[0].t"))
case("hit_delay_mark_ok", [S(SHU, "moves.L1.hits[0].delay", 1.2), S(SHU, "moves.L1.hits[0].mark", True), S(SHU, "moves.L1.hits[0].trigger_marks", 6)], {"clean": "fx_shu.json"})
case("proj_explode_ok", [S(SHU, "moves.L1.projectiles", [{"t": 0.1, "kind": "orb", "speed": 8, "life": 2, "radius": 0.5, "count": 1, "dmg": 12, "explode": 2.0, "fuse": 1.0}])], {"clean": "fx_shu.json"})
case("campaign_enemy_kingdom_ok", [S(CA, "enemy_kingdom", "wu")], {"clean": "fx_camp_a.json"})
case("lose_until_ok", [{"file": CA, "append": "lose", "value": {"type": "base_lost", "target": "south_camp", "until": "o1"}}], {"clean": "fx_camp_a.json"})
case("lose_until_unknown", [{"file": CA, "append": "lose", "value": {"type": "base_lost", "target": "south_camp", "until": "zz"}}], E("ref", "fx_camp_a.json", "lose[4].until"))
case("move_armor_type", [S(SHU, "moves.L1.armor", "yes")], E("type", "fx_shu.json", "moves.L1.armor"))
case("move_unknown_key", [S(SHU, "moves.L1.speed_up", 1.2)], W("unknown-key", "fx_shu.json", "moves.L1.speed_up"))
case("move_extra_id", [{"file": SHU, "copy": "moves.L1", "to": "moves.XX"}], W("unknown-move", "fx_shu.json", "moves.XX"))
case("mu_loop_missing", [D(SHU, "moves.MU.loop")], E("missing", "fx_shu.json", "moves.MU.loop"))
case("mu_spin_mismatch", [S(SHU, "moves.MU.keys[3].spin", 1000)], E("loop-spin", "fx_shu.json", "moves.MU.keys"))
case("mu_no_hits_in_loop", [S(SHU, "moves.MU.loop", [1.85, 1.95])], E("loop-hits", "fx_shu.json", "moves.MU.hits"))
case("mu_loop_beyond_dur", [S(SHU, "moves.MU.loop", [0.8, 5.0])], E("range", "fx_shu.json", "moves.MU.loop"))
case("mf_has_loop", [S(SHU, "moves.MF.loop", [0.1, 0.5])], E("type", "fx_shu.json", "moves.MF.loop"))
case("mf_dmg_low", [S(SHU, "moves.MF.hits[0].dmg", 20)], E("balance", "fx_shu.json", "moves.MF.hits"))
case("mf_dmg_soft", [S(SHU, "moves.MF.hits[0].dmg", 100)], W("balance", "fx_shu.json", "moves.MF.hits"))
case("mf_sound_missing", [S(SHU, "moves.MF.sfx", [{"t": 0.1, "key": "swing_lblade_heavy"}])], W("finisher-sound", "fx_shu.json", "moves.MF.sfx"))
# ------------------------------------------------------------------ fx, sfx, projectiles
case("fx_trail_style", [S(SHU, "moves.L1.fx[0].style", "laser")], W("unknown-value", "fx_shu.json", "moves.L1.fx[0].style"))
case("fx_unknown_type", [{"file": SHU, "append": "moves.L1.fx", "value": {"t": 0.1, "type": "explode_everything"}}], W("unknown-value", "fx_shu.json", "moves.L1.fx[1].type"))
case("fx_color_bad", [{"file": SHU, "append": "moves.L1.fx", "value": {"t": 0.1, "type": "crescent_flat", "color": "#12345"}}], E("color", "fx_shu.json", "moves.L1.fx[1].color"))
case("fx_anchor_bad", [{"file": SHU, "append": "moves.L1.fx", "value": {"t": 0.1, "type": "crescent_flat", "at": "elbow"}}], W("unknown-value", "fx_shu.json", "moves.L1.fx[1].at"))
case("fx_time_negative", [{"file": SHU, "append": "moves.L1.fx", "value": {"t": -1, "type": "crescent_flat"}}], E("range", "fx_shu.json", "moves.L1.fx[1].t"))
case("sfx_voice_gender", [S(SHU, "moves.H1.sfx[1].key", "vox_f_grunt_heavy")], E("gender", "fx_shu.json", "moves.H1.sfx[1].key"))
case("sfx_unknown_key", [S(SHU, "moves.L1.sfx[0].key", "swing_banana")], W("unknown-value", "fx_shu.json", "moves.L1.sfx[0].key"))
case("sfx_hit_sound", [S(SHU, "moves.L1.sfx[0].key", "hit_flesh_light")], W("hit-sound", "fx_shu.json", "moves.L1.sfx[0].key"))
case("sfx_db_range", [S(SHU, "moves.L1.sfx[0].db", 80)], E("range", "fx_shu.json", "moves.L1.sfx[0].db"))
case("proj_bad_kind", [S(SHU, "moves.L1.projectiles", [{"t": 0.1, "kind": "laser", "speed": 24, "life": 0.8, "radius": 0.6, "count": 1, "dmg": 14}])], W("unknown-value", "fx_shu.json", "moves.L1.projectiles[0].kind"))
case("proj_missing_speed", [S(SHU, "moves.L1.projectiles", [{"t": 0.1, "kind": "arrow", "life": 0.8, "radius": 0.6, "count": 1, "dmg": 14}])], E("missing", "fx_shu.json", "moves.L1.projectiles[0].speed"))
# ------------------------------------------------------------------ weapons
case("hero_mesh_missing", [{"delete_file": "game/assets/heroes/fx_shu.bin"}, {"delete_file": "game/assets/heroes/fx_shu.json"}], W("asset", "fx_shu.json"))
case("hero_portrait_missing", [{"delete_file": "game/assets/ui/portraits/fx_wei.png"}], E("asset", "fx_wei.json"), strict_assets=True)
case("weapon_missing_file", [{"delete_file": WSHU}], E("missing-file", "fx_shu.json", "weapon"))
case("weapon_tiers_count", [D(WSHU, "tiers[3]")], E("tiers", "fx_shu.json", "tiers"))
case("weapon_atk_order", [S(WSHU, "tiers[2].atk", 1.0)], E("tiers", "fx_shu.json", "tiers[2].atk"))
case("weapon_bad_skill", [S(WSHU, "tiers[1].skill", "laser")], E("unknown-skill", "fx_shu.json", "tiers[1].skill"))
case("weapon_cost_order", [S(WSHU, "tiers[2].cost", 100)], E("tiers", "fx_shu.json", "tiers[2].cost"))
case("weapon_reach_down", [S(WSHU, "tiers[3].reach", 0.9)], E("tiers", "fx_shu.json", "tiers[3].reach"))
case("weapon_hero_mismatch", [S(WSHU, "hero", "fx_wei")], E("weapon-hero", "fx_shu.json", "hero"))
case("weapon_dual_flag", [S(WWU, "dual", False)], E("consistency", "fx_wu.json", "dual"))
case("weapon_tint", [S(WSHU, "tiers[0].tint", "blue")], E("type", "fx_shu.json", "tiers[0].tint"))
case("weapon_bad_grip", [S(WSHU, "grip", "claw")], E("unknown-value", "fx_shu.json", "grip"))
case("weapon_stance_grip", [S(WSHU, "grip", "bow"), S(WSHU, "dual", False)], W("stance-grip", "fx_shu.json", "stance"))
case("weapon_mesh_missing", [{"delete_file": "game/assets/weapons/fx_shu.bin"}], W("asset", "fx_shu.json"))
case("weapon_mesh_missing_strict", [{"delete_file": "game/assets/weapons/fx_shu.bin"}], E("asset", "fx_shu.json"), strict_assets=True)
case("weapon_left_mesh_missing", [{"delete_file": "game/assets/weapons/fx_wu_l.bin"}], W("asset", "fx_wu.json"))
# ------------------------------------------------------------------ index
case("index_duplicate_hero", [{"file": IDX, "append": "heroes.shu", "value": "fx_shu"}], E("duplicate", "index.json", "heroes.shu[1]"))
case("index_missing_hero_file", [{"delete_file": WU}], E("missing-file", "index.json", "heroes"))
case("index_hero_not_listed", [{"copy_file": SHU, "to": "game/data/heroes/fx_extra.json"}, S("game/data/heroes/fx_extra.json", "id", "fx_extra")], E("not-in-index", "fx_extra.json"))
case("index_count", [D(IDX, "heroes.wu[0]")], E("count", "index.json", "heroes.wu"))
case("index_unknown_key", [S(IDX, "extra", 1)], W("unknown-key", "index.json", "extra"))
case("index_missing_campaigns", [D(IDX, "campaigns")], E("missing", "index.json", "", contains="campaigns"))
case("index_missing_campaign_file", [{"delete_file": CB}], E("missing-file", "index.json", "campaigns"))
case("index_bad_id", [S(IDX, "heroes.other", ["Bad-Id"])], E("type", "index.json", "heroes.other[0]"))
# ------------------------------------------------------------------ json level
case("json_syntax", [{"write_file": SHU, "text": "{\"id\": \"fx_shu\",,}"}], E("json", "fx_shu.json"))
case("json_duplicate_key", [{"write_file": "game/data/weapons/fx_wu.json", "text": "{\"id\": \"fx_wu\", \"id\": \"fx_wu\"}"}], E("duplicate-key", "fx_wu.json"))
case("json_nan", [{"write_file": CB, "text": "{\"order\": NaN}"}], E("json", "fx_camp_b.json"))
case("json_not_object", [{"write_file": WWU, "text": "[1, 2]"}], E("type", "fx_wu.json"))
# ------------------------------------------------------------------ uniqueness
case("dup_keys", [{"file": WEI, "set": "moves.L1.keys", "from_file": SHU, "from_path": "moves.L1.keys"}], E("dup-keys", "fx_wei.json", "moves.L1.keys"), E("dup-keys", "fx_shu.json", "moves.L1.keys"))
case("dup_form", [{"file": WEI, "set": "moves.%s.keys" % m, "from_file": SHU, "from_path": "moves.%s.keys" % m} for m in ("L1", "L2", "L3", "H1")], E("dup-form", "fx_wei.json", "moves"))
case("dup_appearance", [{"file": WEI, "set": "appearance", "from_file": SHU, "from_path": "appearance"}], E("dup-appearance", "fx_wei.json", "appearance"))
case("dup_mf_fx", [{"file": WEI, "set": "moves.MF.fx", "from_file": SHU, "from_path": "moves.MF.fx"}], E("dup-fx", "fx_wei.json", "moves.MF.fx"))
case("dup_name", [S(WEI, "name", "Fixture Shu")], E("dup-text", "fx_wei.json", "name"))
case("dup_palette", [{"file": WEI, "set": "palette.main", "from_file": SHU, "from_path": "palette.main"}, {"file": WEI, "set": "palette.accent", "from_file": SHU, "from_path": "palette.accent"}], W("dup-palette", "fx_wei.json", "palette"))
# ------------------------------------------------------------------ campaigns
case("camp_order_mismatch", [S(CA, "order", 2)], E("order", "fx_camp_a.json", "order"))
case("camp_unknown_hero", [S(CA, "default_heroes", ["nobody"])], E("unknown-hero", "fx_camp_a.json", "default_heroes[0]"))
case("camp_empty_heroes", [S(CA, "default_heroes", [])], E("empty", "fx_camp_a.json", "default_heroes"))
case("camp_bad_theme", [S(CA, "map.theme", "volcano")], W("unknown-value", "fx_camp_a.json", "map.theme"))
case("camp_size_small", [S(CA, "map.size", [30, 30])], E("range", "fx_camp_a.json", prefix="map.size"))
case("camp_sky_missing", [S(CA, "map.sky", "volcano")], E("unknown-value", "fx_camp_a.json", "map.sky"))
case("camp_music_unknown", [S(CA, "map.music", "battle_99")], W("unknown-value", "fx_camp_a.json", "map.music"))
case("camp_weather_unknown", [S(CA, "map.weather", "hail")], W("unknown-value", "fx_camp_a.json", "map.weather"))
case("camp_unknown_key", [S(CA, "foo", 1)], W("unknown-key", "fx_camp_a.json", "foo"))
case("camp_start_in_wall", [S(CA, "start.pos", [30, 10])], E("blocked", "fx_camp_a.json", "start.pos"))
case("camp_start_outside", [S(CA, "start.pos", [500, 0])], E("bounds", "fx_camp_a.json", "start.pos"))
case("camp_start_in_water", [S(CA, "start.pos", [30, -40])], E("blocked", "fx_camp_a.json", "start.pos"))
case("camp_start_type", [S(CA, "start.pos", [0])], E("type", "fx_camp_a.json", "start.pos"))
case("camp_base_unreachable", [{"file": CA, "append": "map.walls", "value": {"path": [[70, 50], [90, 50], [90, 70], [70, 70], [70, 50]], "style": "rammed"}}, S(CA, "bases[1].pos", [80, 60])],
     E("unreachable", "fx_camp_a.json", "bases[1].pos"))
case("camp_base_behind_river", [{"file": CA, "set": "map.landmarks[0].type", "value": "hall"}], E("unreachable", "fx_camp_a.json"))
case("camp_gate_never_opens", [D(CA, "events[1]")], E("unreachable", "fx_camp_a.json", "bases[1].pos"))
case("camp_base_radius", [S(CA, "bases[0].radius", 100)], E("range", "fx_camp_a.json", "bases[0].radius"))
case("camp_base_dup", [S(CA, "bases[1].id", "south_camp")], E("duplicate", "fx_camp_a.json", "bases[1].id"))
case("camp_officer_hero", [S(CA, "officers[0].hero", "ghost")], E("unknown-hero", "fx_camp_a.json", "officers[0].hero"))
case("camp_officer_ai", [S(CA, "officers[0].ai", "berserker")], E("unknown-value", "fx_camp_a.json", "officers[0].ai"))
case("camp_officer_pos_wall", [S(CA, "officers[1].pos", [-20, 10])], E("blocked", "fx_camp_a.json", "officers[1].pos"))
case("camp_officer_dup", [S(CA, "officers[1].id", "boss_a")], E("duplicate", "fx_camp_a.json", "officers[1].id"))
case("camp_officer_no_generic", [D(CA, "officers[1].generic")], E("missing", "fx_camp_a.json", "officers[1].generic"))
case("camp_officer_line_long", [S(CA, "officers[0].lines.taunt", "x" * 120)], W("text", "fx_camp_a.json", "officers[0].lines.taunt"))
case("camp_event_never_spawns", [D(CA, "events[2].do[0]")], E("unreachable", "fx_camp_a.json", prefix="events[4]"))
case("camp_event_cycle", [{"file": CA, "append": "events", "value": {"id": "x1", "when": {"type": "objective", "id": "p_a"}, "do": [{"type": "objective_add", "objective": {"id": "p_b", "text": "B", "type": "kos", "count": 5, "main": False}}]}},
                          {"file": CA, "append": "events", "value": {"id": "x2", "when": {"type": "objective", "id": "p_b"}, "do": [{"type": "objective_add", "objective": {"id": "p_a", "text": "A", "type": "kos", "count": 5, "main": False}}]}}],
     W("never", "fx_camp_a.json", "events[8].when"), W("never", "fx_camp_a.json", "events[9].when"))
case("camp_event_self_trigger", [{"file": CA, "append": "events", "value": {"id": "x1", "when": {"type": "objective", "id": "o1"}, "do": [{"type": "objective_add", "objective": {"id": "o1", "text": "Again", "type": "kos", "count": 5, "main": False}}]}}],
     W("cycle", "fx_camp_a.json", "events[8].when"))
case("unlock_hero_unobtainable", [S(CB, "default_heroes", ["fx_wei"]), S(CB, "rewards.unlock_heroes", [])], W("unobtainable", "index.json", "heroes.wu[0]"))
case("unlock_campaign_unobtainable", [S(CA, "rewards.unlock_campaigns", [])], W("unobtainable", "index.json", "campaigns[1]"))
case("brief_hero_gender", [S(SHU, "gender", "f")], E("brief", "fx_shu.json", "gender"))
case("brief_hero_element", [S(SHU, "element", "fire")], W("brief", "fx_shu.json", "element"))
case("brief_hero_stats", [S(SHU, "stats.hp", 150)], W("brief", "fx_shu.json", "stats.hp"))
case("brief_hero_height", [S(SHU, "height", 1.1)], W("brief", "fx_shu.json", "height"))
case("brief_campaign_year", [S(CA, "year", 210)], W("brief", "fx_camp_a.json", "year"))
case("brief_campaign_theme", [S(CA, "map.theme", "fortress")], W("brief", "fx_camp_a.json", "map.theme"), W("dup-theme", "fx_camp_b.json", "map.theme"))
case("brief_unlock_heroes", [S(CB, "rewards.unlock_heroes", [])], W("brief", "fx_camp_b.json", "rewards.unlock_heroes"))
case("dup_theme", [S(CB, "map.theme", "plains")], W("dup-theme", "fx_camp_b.json", "map.theme"))
DIRECTOR = "func _do(a: Dictionary) -> void:\n\tvar t: String = str(a.get(\"type\", \"\"))\n\tif t == \"say\":\n\t\tpass\n\telif t == \"message\":\n\t\tvar x = a.get(\"text\", \"\")\n\t\tvar y = a.get(\"kind\", \"info\")\n\telif t == \"morale\":\n\t\tpass\n"
case("camp_action_unread_param", [{"write_file": "game/scripts/battle/director.gd", "text": DIRECTOR}, S(CA, "events[0].do[1].delay", 5)], W("unread-param", "fx_camp_a.json", "events[0].do[1].delay"))
case("camp_action_read_param_ok", [{"write_file": "game/scripts/battle/director.gd", "text": DIRECTOR}], {"clean": "fx_camp_b.json"})
case("camp_officer_extra_key", [S(CA, "officers[0].hp_floor", 0.2), S(CA, "officers[2].hp_floor", 0.3)], W("unknown-key", "fx_camp_a.json", "officers[0].hp_floor", contains="2 places"))
case("camp_objective_extra_key", [S(CA, "objectives[0].dest", "north_camp")], W("unknown-key", "fx_camp_a.json", "objectives[0].dest"))
case("camp_when_unread_param", [{"write_file": "game/scripts/battle/director.gd", "text": DIRECTOR}, S(CA, "events[0].when.cond", "x")], W("unread-param", "fx_camp_a.json", "events[0].when.cond"))
case("camp_obj_after_missing", [S(CA, "objectives[1].after", ["zz"])], E("ref", "fx_camp_a.json", "objectives[1].after"))
case("camp_obj_cycle", [S(CA, "objectives[0].after", ["o2"])], E("cycle", "fx_camp_a.json", "objectives"))
case("camp_obj_unknown_type", [S(CA, "objectives[3].type", "collect")], E("unknown-value", "fx_camp_a.json", "objectives[3].type"))
case("camp_obj_capture_target", [S(CA, "objectives[0].target", "nowhere")], E("ref", "fx_camp_a.json", "objectives[0].target"))
case("camp_obj_defeat_target", [S(CA, "objectives[1].target", "nobody")], E("ref", "fx_camp_a.json", "objectives[1].target"))
case("camp_obj_survive_time", [D(CA, "objectives[4].time")], E("missing", "fx_camp_a.json", "objectives[4].time"))
case("camp_obj_unwinnable", [S(CA, "objectives[4].main", True), S(CA, "objectives[4].time", 1000)], E("unwinnable", "fx_camp_a.json", "objectives"))
case("camp_obj_kos_count", [D(CA, "objectives[3].count")], E("missing", "fx_camp_a.json", "objectives[3].count"))
case("camp_obj_protect_enemy", [S(CA, "objectives[2].target", "boss_a")], E("ref", "fx_camp_a.json", "objectives[2].target"))
case("camp_obj_duplicate", [S(CA, "objectives[1].id", "o1")], E("duplicate", "fx_camp_a.json", "objectives[1].id"))
case("camp_obj_no_main", [S(CA, "objectives[0].main", False), S(CA, "objectives[1].main", False), S(CA, "objectives[2].main", False)], E("no-main", "fx_camp_a.json", "objectives"))
case("camp_obj_reach_target", [S(CB, "objectives[1].target", "nowhere")], E("ref", "fx_camp_b.json", "objectives[1].target"))
case("camp_lose_unknown", [S(CA, "lose[2].target", "nobody")], E("ref", "fx_camp_a.json", "lose[2].target"))
case("camp_lose_type", [S(CA, "lose[1].type", "hunger")], E("unknown-value", "fx_camp_a.json", "lose[1].type"))
case("camp_timer_before_par", [S(CA, "lose[1].time", 300)], W("timing", "fx_camp_a.json", "lose[1].time"))
case("camp_event_when_type", [S(CA, "events[1].when.type", "later")], E("unknown-value", "fx_camp_a.json", "events[1].when.type"))
case("camp_event_obj_ref", [S(CA, "events[7].when.id", "o9")], E("ref", "fx_camp_a.json", "events[7].when.id"))
case("camp_event_dup_id", [S(CA, "events[1].id", "e_start")], E("duplicate", "fx_camp_a.json", "events[1].id"))
case("camp_event_hp_ratio", [S(CA, "events[5].when.ratio", 2)], E("range", "fx_camp_a.json", "events[5].when.ratio"))
case("camp_event_late", [S(CA, "events[1].when.t", 5000)], W("never", "fx_camp_a.json", "events[1].when.t"))
case("camp_event_area", [S(CA, "events[4].when.area", "nowhere")], E("ref", "fx_camp_a.json", "events[4].when.area"))
case("camp_event_officer_dead", [S(CA, "events[2].when.id", "nobody")], E("ref", "fx_camp_a.json", "events[2].when.id"))
case("camp_action_gate_unknown", [S(CA, "events[1].do[0].id", "gate_x")], E("ref", "fx_camp_a.json", "events[1].do[0]"))
case("camp_action_unknown_type", [S(CA, "events[0].do[1].type", "explode")], E("unknown-value", "fx_camp_a.json", "events[0].do[1].type"))
case("camp_action_wave_count", [S(CA, "events[3].do[0].count", 500)], E("range", "fx_camp_a.json", "events[3].do[0].count"))
case("camp_action_say_speaker", [S(CA, "events[0].do[0].speaker", "ghost")], W("ref", "fx_camp_a.json", "events[0].do[0].speaker"))
case("camp_action_say_long", [S(CA, "events[0].do[0].text", "y" * 100)], W("text", "fx_camp_a.json", "events[0].do[0].text"))
case("camp_action_weather", [S(CA, "events[2].do[1].weather", "hail")], W("unknown-value", "fx_camp_a.json", "events[2].do[1].weather"))
case("camp_action_music", [S(CA, "events[2].do[2].track", "nope")], W("unknown-value", "fx_camp_a.json", "events[2].do[2].track"))
case("camp_action_wave_pos", [S(CA, "events[3].do[0].pos", [30, 10])], W("blocked", "fx_camp_a.json", "events[3].do[0].pos"))
case("camp_action_ally_order", [S(CA, "events[7].do[0].id", "boss_a")], E("ref", "fx_camp_a.json", "events[7].do[0].id"))
case("camp_action_timer", [S(CA, "events[7].do[1].time", 0)], W("missing", "fx_camp_a.json", "events[7].do[1].time"))
case("camp_action_morale_delta", [D(CA, "events[3].do[1].delta")], W("missing", "fx_camp_a.json", "events[3].do[1].delta"))
case("camp_action_objective_add", [S(CA, "events[4].do[2].objective.after", ["zz"])], E("ref", "fx_camp_a.json", prefix="events[4].do[2]"))
case("camp_mix_sum", [S(CA, "soldiers.mix.spear", 0.7)], E("mix-sum", "fx_camp_a.json", "soldiers.mix"))
case("camp_soldiers_many", [S(CA, "soldiers.enemy", 900)], E("range", "fx_camp_a.json", "soldiers.enemy"))
case("camp_text_long", [S(CA, "intro[0]", "z" * 300)], E("text", "fx_camp_a.json", "intro[0]"))
case("camp_text_warn", [S(CA, "outro_win[0]", "w" * 100)], W("text", "fx_camp_a.json", "outro_win[0]"))
case("camp_intro_empty", [S(CA, "intro", [])], E("text", "fx_camp_a.json", "intro"))
case("camp_reward_unknown", [S(CA, "rewards.unlock_heroes", ["ghost"])], E("ref", "fx_camp_a.json", "rewards.unlock_heroes[0]"))
case("camp_reward_self", [S(CA, "rewards.unlock_campaigns", ["fx_camp_a"])], E("ref", "fx_camp_a.json", "rewards.unlock_campaigns[0]"))
case("camp_par_negative", [S(CA, "par.time", -5)], E("range", "fx_camp_a.json", "par.time"))
case("camp_par_kos_high", [S(CA, "par.kos", 900)], W("balance", "fx_camp_a.json", "par.kos"))
case("camp_gate_at_range", [S(CA, "map.walls[0].gates[0].at", 1.5)], E("range", "fx_camp_a.json", "map.walls[0].gates[0].at"))
case("camp_wall_path", [S(CA, "map.walls[0].path", [[0, 0]])], E("missing", "fx_camp_a.json", "map.walls[0].path"))
case("camp_wall_style", [S(CA, "map.walls[0].style", "glass")], W("unknown-value", "fx_camp_a.json", "map.walls[0].style"))
case("camp_gate_dup", [{"file": CA, "append": "map.walls", "value": {"path": [[-60, 20], [60, 20]], "gates": [{"id": "gate_n", "at": 0.5, "kind": "small"}]}}], E("duplicate", "fx_camp_a.json", prefix="map.walls[1]"))
case("camp_river_width", [D(CA, "map.water[0].width")], E("missing", "fx_camp_a.json", "map.water[0].width"))
case("camp_landmark_type", [S(CA, "map.landmarks[1].type", "castle_of_doom")], W("unknown-value", "fx_camp_a.json", "map.landmarks[1].type"))
case("camp_scatter_count", [{"file": CA, "append": "map.props", "value": {"type": "scatter", "kind": "pine", "in": {"rect": [-10, -10, 10, 10]}}}], E("missing", "fx_camp_a.json", "map.props[1].count"))
case("camp_scatter_area", [{"file": CA, "append": "map.props", "value": {"type": "scatter", "kind": "pine", "count": 5, "in": {"rect": [1, 2, 3]}}}], E("type", "fx_camp_a.json", "map.props[1].in.rect"))
case("camp_scatter_avoid", [{"file": CA, "append": "map.props", "value": {"type": "scatter", "kind": "pine", "count": 5, "in": {"circle": [0, 0, 5]}, "avoid": ["rivers"]}}], W("unknown-value", "fx_camp_a.json", "map.props[1].avoid"))
case("camp_not_in_index", [{"copy_file": CB, "to": "game/data/campaigns/fx_camp_c.json"}, S("game/data/campaigns/fx_camp_c.json", "id", "fx_camp_c")], E("not-in-index", "fx_camp_c.json"))
case("camp_id_mismatch", [S(CB, "id", "other")], E("id", "fx_camp_b.json", "id"))
case("camp_year_range", [S(CB, "year", 20)], E("range", "fx_camp_b.json", "year"))
case("camp_bases_empty_goal", [S(CB, "objectives[0].target", "pass_gate"), S(CB, "bases[0].owner", "player")], W("trivial", "fx_camp_b.json", "objectives[0].target"))

with open(os.path.join(HERE, "bad_cases.json"), "w", encoding="utf-8") as f:
    json.dump(cases, f, indent=1)
print(len(cases), "cases")
