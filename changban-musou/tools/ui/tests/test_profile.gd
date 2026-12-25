extends RefCounted
## Profile: defaults, save / load, recovery, versions, levels, unlocks, weapons, gold.

func _fresh() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()

func _reload() -> void:
	Profile._d = {}
	Profile._loaded = false
	Profile.load_profile()

func _write(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(text)
	f.close()

func test_defaults() -> void:
	_fresh()
	check(Profile.gold() == 0, "gold starts at 0")
	check(Profile.setting("difficulty") == "normal", "default difficulty")
	check(Profile.setting("shake") == 1.0, "default shake")
	check(Profile.setting("name_lang") == "cn", "default name_lang")
	check(Profile.setting("no_such_setting") == null, "unknown setting is null")
	check(Profile.starters().size() == 6, "6 starters")
	check(Profile.unlocked_heroes() == Profile.starters(), "only the starters are unlocked")
	check(Profile.campaign_unlocked("yellow_turban"), "first campaign is unlocked")
	check(not Profile.campaign_unlocked("hulao_gate"), "second campaign is locked")
	check(Profile.hero_level("zhao_yun") == 1 and Profile.hero_xp("zhao_yun") == 0, "level 1, 0 xp")
	check(Profile.weapon_owned("zhao_yun") == 0 and Profile.weapon_equipped("zhao_yun") == 0, "tier 0 owned")
	check(Profile.playable_ids().size() == 36, "36 playable heroes (%d)" % Profile.playable_ids().size())
	check(Profile.level_scale(1) == 1.0, "level scale 1")
	check(absf(Profile.level_scale(30) - 1.58) < 0.001, "level scale 30 is 1.58")

func test_save_load_round_trip() -> void:
	_fresh()
	Profile.add_gold(1234)
	Profile.set_setting("shake", 0.5)
	Profile.set_setting("difficulty", "hard")
	Profile.add_xp("zhao_yun", 300)
	var lv := Profile.hero_level("zhao_yun")
	Profile.set_last("hero", "guan_yu")
	check(lv > 1, "300 xp gives a level (%d)" % lv)
	check(Profile.save(), "save works")
	check(FileAccess.file_exists(Profile.path), "file exists")
	_reload()
	check(Profile.recovered == "", "nothing recovered")
	check(Profile.gold() == 1234, "gold survives")
	check(Profile.setting("shake") == 0.5, "shake survives")
	check(Profile.setting("difficulty") == "hard", "difficulty survives")
	check(Profile.hero_level("zhao_yun") == lv, "level survives")
	check(Profile.last_choice("hero", "x") == "guan_yu", "last choice survives")
	check(Profile.unlocked_heroes().size() == 6, "unlocks survive")

func test_corrupted_file_without_backup() -> void:
	_fresh()
	_write(Profile.path, "{ this is not json")
	_reload()
	check(Profile.recovered != "", "recovered text is set")
	check(Profile.gold() == 0, "new profile has no gold")
	check(Profile.starters().size() == 6 and Profile.unlocked_heroes().size() == 6, "new profile has the starters")
	check(FileAccess.file_exists(Profile.path + ".corrupt"), "broken file is kept as .corrupt")
	check(FileAccess.file_exists(Profile.path), "a fresh profile was saved")

func test_corrupted_file_backup_restored() -> void:
	_fresh()
	Profile.add_gold(500)
	check(Profile.save(), "first save")
	Profile.add_gold(1)
	check(Profile.save(), "second save")
	check(FileAccess.file_exists(Profile.path + ".bak"), "backup exists")
	_write(Profile.path, "garbage")
	_reload()
	check(Profile.recovered.contains("backup"), "backup restored: %s" % Profile.recovered)
	check(Profile.gold() == 500, "gold from the backup (%d)" % Profile.gold())

func test_wrong_shape_file_is_replaced() -> void:
	_fresh()
	_write(Profile.path, "[1, 2, 3]")
	_reload()
	check(Profile.recovered != "", "an array file is not a profile")
	_write(Profile.path, "{\"gold\": 5}")
	_reload()
	check(Profile.recovered != "", "a file without version is not a profile")

func test_unknown_version_keys_kept() -> void:
	_fresh()
	_write(Profile.path, "{\"version\": 99, \"gold\": 5, \"future_key\": {\"a\": [1, 2]}, \"settings\": {\"shake\": 0.25, \"alien\": true}}")
	_reload()
	check(Profile.recovered == "", "a newer file is not an error")
	check(Profile.gold() == 5, "known keys are read")
	check(Profile.data().has("future_key"), "unknown key kept in memory")
	check(Profile.setting("shake") == 0.25, "known setting read")
	check(int(Profile.data()["version"]) == Profile.VERSION, "version is normalized")
	check(Profile.save(), "save")
	var txt := FileAccess.get_file_as_string(Profile.path)
	check(txt.contains("future_key"), "unknown key is written back")

func test_bad_types_are_repaired() -> void:
	_fresh()
	_write(Profile.path, "{\"version\": 1, \"gold\": -50, \"heroes\": {\"zhao_yun\": {\"level\": 999, \"xp\": -4, \"owned\": 9, \"equipped\": 8}, \"bad\": 3}, \"unlocked_heroes\": \"oops\", \"settings\": {\"shake\": 9, \"difficulty\": \"insane\", \"vsync\": 4, \"fps_cap\": 77}}")
	_reload()
	check(Profile.gold() == 0, "negative gold becomes 0")
	check(Profile.hero_level("zhao_yun") == Profile.MAX_LEVEL, "level clamped")
	check(Profile.hero_xp("zhao_yun") == 0, "negative xp clamped")
	check(Profile.weapon_owned("zhao_yun") == 3, "owned clamped")
	check(Profile.weapon_equipped("zhao_yun") == 3, "equipped clamped")
	check(not Profile.data()["heroes"].has("bad"), "bad hero record dropped")
	check(Profile.unlocked_heroes().size() == 6, "bad unlock list replaced")
	check(Profile.setting("shake") == 1.0, "shake clamped")
	check(Profile.setting("difficulty") == "normal", "difficulty repaired")
	check(Profile.setting("vsync") == true, "bool setting with a number keeps the default")
	check(Profile.setting("fps_cap") == 0, "fps cap repaired")

func test_settings_are_clamped() -> void:
	_fresh()
	Profile.set_setting("music_volume", 4.0)
	check(Profile.volume("music") == 1.0, "volume clamped to 1")
	Profile.set_setting("cam_sens_x", 0.0)
	check(Profile.setting("cam_sens_x") == 0.3, "sensitivity clamped to 0.3")
	Profile.set_setting("window_mode", "weird")
	check(Profile.setting("window_mode") == "windowed", "window mode repaired")
	Profile.set_setting("colorblind", true)
	check(Profile.colorblind() and Profile.team_color(1).r > 0.9 and Profile.team_color(1).b < 0.2, "color blind enemy color is orange")

func test_level_up_over_several_levels() -> void:
	_fresh()
	var need := Profile.xp_for_next(1) + Profile.xp_for_next(2) + Profile.xp_for_next(3)
	var gained := Profile.add_xp("zhao_yun", need + 10)
	check(gained == [2, 3, 4], "levels reached %s" % str(gained))
	check(Profile.hero_level("zhao_yun") == 4, "level 4")
	check(Profile.hero_xp("zhao_yun") == 10, "10 xp left (%d)" % Profile.hero_xp("zhao_yun"))
	check(Profile.add_xp("zhao_yun", 0).is_empty(), "0 xp does nothing")
	check(Profile.add_xp("zhao_yun", -20).is_empty(), "negative xp does nothing")
	check(Profile.hero_xp("zhao_yun") == 10, "xp unchanged")
	var more := Profile.add_xp("zhao_yun", 1000000)
	check(Profile.hero_level("zhao_yun") == Profile.MAX_LEVEL, "capped at max level")
	check(Profile.hero_xp("zhao_yun") == 0, "no xp stored at max level")
	check(more.size() == Profile.MAX_LEVEL - 4, "26 more levels (%d)" % more.size())
	check(Profile.add_xp("zhao_yun", 500).is_empty(), "max level takes no xp")
	check(Profile.hero_level("guan_yu") == 1, "other heroes are untouched")

func test_starters_and_unlock_order() -> void:
	_fresh()
	var s := Profile.starters()
	check(s == ["zhao_yun", "zhang_fei", "cao_cao", "zhang_liao", "sun_ce", "sun_shangxiang"] as Array[String], "starters %s" % str(s))
	check(Profile.hero_unlocked("zhao_yun") and not Profile.hero_unlocked("guan_yu"), "locked / unlocked")
	check(Profile.unlock_hero("guan_yu"), "unlock returns true the first time")
	check(not Profile.unlock_hero("guan_yu"), "and false the second time")
	check(not Profile.unlock_hero(""), "empty id")
	check(Profile.unlocked_heroes().size() == 7, "7 unlocked")

func test_campaign_win_unlocks_next_and_three_heroes() -> void:
	_fresh()
	var cfg := {"hero": "zhao_yun", "campaign": "yellow_turban", "mode": "campaign", "weapon": 0, "difficulty": "normal"}
	var result := {"victory": true, "kos": 120, "time": 300.0, "rank": "A", "xp": 80, "gold": 150, "best_chain": 40}
	var before := Profile.unlocked_heroes().size()
	var out := Profile.apply_result(cfg, result)
	check(out["first_clear"] == true, "first clear")
	check(Profile.campaign_cleared("yellow_turban") and Profile.cleared_count() == 1, "cleared")
	check(Profile.campaign_unlocked("hulao_gate"), "next campaign unlocked")
	check((out["unlocked_campaigns"] as Array).has("hulao_gate"), "summary lists the campaign")
	var dup := int(out["bonus_gold"]) / Profile.DUPLICATE_UNLOCK_GOLD
	check(Profile.unlocked_heroes().size() >= before + 3 - dup, "3 heroes, minus those that were open already (%d -> %d, dup %d)" % [before, Profile.unlocked_heroes().size(), dup])
	check((out["unlocked_heroes"] as Array).size() >= 3 - dup, "summary lists the heroes")
	check(Profile.gold() == 150 + int(out["bonus_gold"]) and out["gold"] == 150 + int(out["bonus_gold"]), "gold added (plus 400 for each hero that was open already)")
	check(int(out["bonus_gold"]) % Profile.DUPLICATE_UNLOCK_GOLD == 0, "bonus is a multiple of the duplicate price")
	check(out["xp"] == 80 and out["level_to"] >= 1, "xp added")
	check(Profile.best("yellow_turban")["rank"] == "A", "best rank stored")
	var again := Profile.apply_result(cfg, result)
	check(again["first_clear"] == false and (again["unlocked_campaigns"] as Array).is_empty(), "second win unlocks nothing new")
	var better := Profile.apply_result(cfg, {"victory": true, "kos": 10, "time": 250.0, "rank": "S", "xp": 0, "gold": 0})
	check(better["new_rank"] == true and better["new_time"] == true, "better rank and time are flagged")
	check(Profile.best("yellow_turban")["rank"] == "S", "rank upgraded")
	check(Profile.best("yellow_turban")["kos"] == 120, "kos keeps the maximum")
	_reload()
	check(Profile.campaign_cleared("yellow_turban"), "result was saved")

func test_defeat_and_free_battle_unlock_nothing() -> void:
	_fresh()
	var cfg := {"hero": "zhao_yun", "campaign": "yellow_turban", "mode": "campaign"}
	var out := Profile.apply_result(cfg, {"victory": false, "kos": 5, "time": 40.0, "rank": "C", "xp": 10, "gold": 20})
	check(Profile.cleared_count() == 0 and not Profile.campaign_unlocked("hulao_gate"), "defeat clears nothing")
	check(Profile.gold() == 20, "defeat still pays")
	check(Profile.best("yellow_turban").is_empty(), "no best record for a defeat")
	cfg["mode"] = "free"
	Profile.apply_result(cfg, {"victory": true, "kos": 5, "time": 40.0, "rank": "B", "xp": 0, "gold": 0})
	check(Profile.cleared_count() == 0, "free battle does not clear a campaign")
	check(Profile.best("yellow_turban", true)["rank"] == "B", "free battle has its own best record")
	check(Profile.best("yellow_turban").is_empty(), "campaign best untouched")

func test_drops_tier_and_gold() -> void:
	_fresh()
	var cfg := {"hero": "zhao_yun", "campaign": "yellow_turban", "mode": "campaign"}
	var out := Profile.apply_result(cfg, {"victory": true, "rank": "B", "gold": 10, "xp": 0, "drops": [{"type": "gold", "n": 40}, {"type": "tier", "hero": "guan_yu", "tier": 2}, "junk", {"type": "xp", "n": 25}]})
	check(Profile.gold() == 50 + int(out["bonus_gold"]), "gold from drops (%d)" % Profile.gold())
	check(out["xp"] == 25, "xp from drops")
	check(Profile.weapon_owned("guan_yu") == 2, "tier drop owned")
	check((out["tiers"] as Array).size() == 1, "tier listed")

func test_weapon_buy_and_equip() -> void:
	_fresh()
	# Prices come from the data (real files or fixtures), so the test reads them and never assumes numbers.
	var c1 := Profile.tier_cost("zhao_yun", 1)
	var c2 := Profile.tier_cost("zhao_yun", 2)
	var c3 := Profile.tier_cost("zhao_yun", 3)
	check(Profile.tier_cost("zhao_yun", 0) == 0 and c1 > 0 and c2 > 100 and c3 > 0, "costs from data (%d / %d / %d)" % [c1, c2, c3])
	check(Profile.tier_cost("zhao_yun", 7) == 0 and Profile.tier_cost("nobody", 1) == 0, "no data: 0")
	check(not Profile.can_buy_next("zhao_yun"), "cannot afford tier 1")
	check(not Profile.buy_next_tier("zhao_yun"), "buy fails without gold")
	check(Profile.weapon_owned("zhao_yun") == 0 and Profile.gold() == 0, "nothing changed")
	Profile.add_gold(c1 + 100)
	check(Profile.can_buy_next("zhao_yun"), "now affordable")
	check(Profile.buy_next_tier("zhao_yun"), "buy tier 1")
	check(Profile.weapon_owned("zhao_yun") == 1 and Profile.weapon_equipped("zhao_yun") == 1, "owned and equipped")
	check(Profile.gold() == 100, "gold spent (%d)" % Profile.gold())
	check(Profile.equip_weapon("zhao_yun", 0) and Profile.weapon_equipped("zhao_yun") == 0, "equip the old tier")
	check(not Profile.equip_weapon("zhao_yun", 2), "cannot equip an unowned tier")
	check(not Profile.equip_weapon("zhao_yun", -1), "bad tier")
	check(not Profile.buy_next_tier("zhao_yun"), "tier 2 costs more than the 100 gold that is left")
	Profile.add_gold(c2 + c3)
	check(Profile.buy_next_tier("zhao_yun") and Profile.buy_next_tier("zhao_yun"), "tiers 2 and 3")
	check(Profile.weapon_owned("zhao_yun") == 3, "all four tiers")
	check(not Profile.can_buy_next("zhao_yun") and not Profile.buy_next_tier("zhao_yun"), "no tier 4")
	check(Profile.gold() == 100, "gold after three buys (%d)" % Profile.gold())

func test_hero_selectable() -> void:
	_fresh()
	var cid := "yellow_turban"
	var defaults: Array = GameData.campaign(cid).get("default_heroes", [])
	check(defaults.size() > 0, "the first campaign has a default hero")
	var locked := ""
	for id in Profile.playable_ids():
		if not Profile.hero_unlocked(id) and not defaults.has(id):
			locked = id
			break
	check(locked != "", "some hero is locked at the start")
	check(Profile.hero_selectable("zhao_yun") and Profile.hero_selectable("zhao_yun", cid), "a starter is always selectable")
	check(not Profile.hero_selectable(locked) and not Profile.hero_selectable(locked, cid), "a locked hero is not selectable")
	check(not Profile.hero_selectable("") and not Profile.hero_selectable("", cid), "no id: no")
	for d in defaults:
		var did := String(d)
		check(Profile.hero_selectable(did, cid), "default hero %s is selectable in its campaign" % did)
		if not Profile.hero_unlocked(did):
			check(not Profile.hero_selectable(did), "... but not without the campaign")
			var other: Array = GameData.campaign("hulao_gate").get("default_heroes", [])
			if not other.has(did):
				check(not Profile.hero_selectable(did, "hulao_gate"), "... and not in another campaign")
	check(not Profile.hero_selectable(locked, "no_such_campaign"), "unknown campaign: no extra heroes")
	Profile.unlock_hero(locked)
	check(Profile.hero_selectable(locked), "unlocked now")

func test_gold_cannot_go_negative() -> void:
	_fresh()
	Profile.add_gold(-100)
	check(Profile.gold() == 0, "add_gold clamps at 0")
	check(not Profile.spend_gold(10), "cannot spend what is not there")
	check(Profile.gold() == 0, "unchanged")
	Profile.add_gold(50)
	check(not Profile.spend_gold(-5), "negative spend is refused")
	check(Profile.spend_gold(50) and Profile.gold() == 0, "spend everything")
	check(Profile.spend_gold(0), "spending 0 is fine")
	Profile.add_gold(30)
	Profile.add_gold(-100)
	check(Profile.gold() == 0, "big negative add clamps")

func test_seen_and_last() -> void:
	_fresh()
	check(not Profile.seen("tip_a"), "not seen")
	Profile.mark_seen("tip_a")
	check(Profile.seen("tip_a") and not Profile.seen("tip_b"), "seen flag")
	check(Profile.last_choice("hero", "zhao_yun") == "zhao_yun", "fallback")
	Profile.set_last("hero", "cao_cao")
	check(Profile.last_choice("hero", "zhao_yun") == "cao_cao", "stored")

func test_reset_progress_keeps_settings() -> void:
	_fresh()
	Profile.set_setting("shake", 0.4)
	Profile.add_gold(99)
	Profile.unlock_hero("guan_yu")
	Profile.reset_progress()
	check(Profile.gold() == 0 and not Profile.hero_unlocked("guan_yu"), "progress gone")
	check(Profile.setting("shake") == 0.4, "settings kept")
	check(Profile.hero_unlocked("zhao_yun"), "starters are back")
