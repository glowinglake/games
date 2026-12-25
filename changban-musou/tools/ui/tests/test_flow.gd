extends RefCounted
## Flow: every transition of the table, the Back stack, the cfg merge, validate(), after_results(), retry, invalid moves, music and screen mapping.

func _fresh() -> Flow:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	return Flow.new()

## A flow at the menu.
func _at_menu() -> Flow:
	var f := _fresh()
	check(f.go("menu") == "menu", "title -> menu")
	return f

## A flow that walked to the briefing screen (campaign mode, hero zhao_yun, weapon tier 0).
func _at_briefing(mode := "campaign") -> Flow:
	var f := _at_menu()
	check(f.go(mode) == mode, "menu -> " + mode)
	check(f.go("hero", {"campaign": "yellow_turban"}) == "hero", "map -> hero")
	check(f.go("weapon", {"hero": "zhao_yun"}) == "weapon", "hero -> weapon")
	check(f.go("briefing", {"weapon": 0}) == "briefing", "weapon -> briefing")
	return f

func _at_results(mode := "campaign") -> Flow:
	var f := _at_briefing(mode)
	check(f.go("loading", {"difficulty": "hard"}) == "loading", "briefing -> loading")
	check(f.go("battle") == "battle", "loading -> battle")
	check(f.go("results") == "results", "battle -> results")
	return f

# ---------------------------------------------------------------- transitions

func test_start_state() -> void:
	var f := _fresh()
	check(f.state == "title" and f.history.is_empty(), "starts at the title")
	check(f.cfg["mode"] == "campaign" and f.cfg["campaign"] == "" and f.cfg["hero"] == "" and f.cfg["weapon"] == 0 and f.cfg["difficulty"] == "normal", "empty cfg: %s" % str(f.cfg))
	check(f.back() == "", "no back at the title")

func test_every_state_has_a_table_row() -> void:
	for s in Flow.STATES:
		check(Flow.MOVES.has(s), "MOVES has a row for " + String(s))
		check(Flow.screen_for(s) != "" or s == "battle", "screen_for(%s)" % s)
	for s in Flow.MOVES:
		check(Flow.STATES.has(s), "row %s is a state" % s)

func test_menu_targets() -> void:
	for t in ["campaign", "free", "gallery", "armory", "settings", "credits"]:
		var f := _at_menu()
		check(f.go(t) == t, "menu -> " + t)
		check(f.state == t and f.history == ["menu"], "state %s, history %s" % [f.state, str(f.history)])
		check(f.back() == "menu" and f.state == "menu" and f.history.is_empty(), "back from %s to the menu" % t)
	var q := _at_menu()
	check(q.go("quit") == "quit" and q.state == "menu", "quit is returned and the state stays")

func test_campaign_path_to_the_battle() -> void:
	var f := _at_menu()
	check(f.go("campaign") == "campaign" and f.cfg["mode"] == "campaign", "campaign mode")
	check(f.go("hero", {"campaign": "yellow_turban"}) == "hero" and f.cfg["campaign"] == "yellow_turban", "hero select with the campaign")
	check(f.history == ["menu", "campaign"], "history %s" % str(f.history))
	check(f.go("weapon", {"hero": "zhao_yun"}) == "weapon" and f.cfg["hero"] == "zhao_yun", "weapon select with the hero")
	check(f.go("briefing", {"weapon": 2}) == "briefing" and f.cfg["weapon"] == 2, "briefing with weapon tier 2")
	check(f.go("loading", {"difficulty": "nightmare"}) == "loading" and f.cfg["difficulty"] == "nightmare", "loading with the difficulty")
	check(f.history == ["menu", "campaign", "hero", "weapon", "briefing"], "history %s" % str(f.history))
	check(f.go("battle") == "battle", "loading -> battle")
	check(f.go("results", {}) == "results", "battle -> results")
	check(f.cfg == {"mode": "campaign", "campaign": "yellow_turban", "hero": "zhao_yun", "weapon": 2, "difficulty": "nightmare"}, "final cfg %s" % str(f.cfg))

func test_free_path() -> void:
	var f := _at_briefing("free")
	check(f.cfg["mode"] == "free", "free mode in cfg")
	check(f.history == ["menu", "free", "hero", "weapon"], "history %s" % str(f.history))
	check(f.go("loading", {"difficulty": "easy"}) == "loading" and f.go("battle") == "battle" and f.go("results") == "results", "to the results")
	check(f.after_results() == "menu" and f.history.is_empty(), "free mode: results -> menu")

func test_gallery_and_armory() -> void:
	var f := _at_menu()
	check(f.go("gallery") == "gallery", "menu -> gallery")
	check(f.go("armory", {"hero": "guan_yu"}) == "armory" and f.cfg["hero"] == "guan_yu", "gallery -> armory for a hero")
	check(f.history == ["menu", "gallery"], "history %s" % str(f.history))
	check(f.go("weapon") == "" and f.go("menu") == "" and f.go("briefing") == "", "armory has no other way out")
	check(f.back() == "gallery" and f.back() == "menu" and f.back() == "", "back, back, and no more")
	var g := _at_menu()
	check(g.go("armory") == "armory" and g.history == ["menu"], "the menu opens the armory directly")
	check(g.back() == "menu", "back to the menu")

func test_settings_and_credits_have_only_back() -> void:
	for s in ["settings", "credits"]:
		var f := _at_menu()
		f.go(s)
		for t in ["menu", "campaign", "hero", "battle", "loading"]:
			check(f.go(t) == "", "%s has no move to %s" % [s, t])
		check(f.back() == "menu", "back from " + String(s))

# ---------------------------------------------------------------- back stack

func test_back_stack() -> void:
	var f := _at_briefing()
	check(f.back() == "weapon" and f.back() == "hero" and f.back() == "campaign" and f.back() == "menu", "back walks the whole path")
	check(f.back() == "", "the menu has no back")
	check(f.cfg["campaign"] == "yellow_turban" and f.cfg["hero"] == "zhao_yun", "cfg is kept while going back")
	f.go("campaign")
	check(f.cfg["campaign"] == "" and f.cfg["hero"] == "", "a new map starts a new cfg")

func test_back_only_where_the_screen_has_one() -> void:
	var f := _at_results()
	check(f.back() == "" and f.state == "results", "no back from the results")
	var l := _at_briefing()
	l.go("loading")
	check(l.back() == "" and l.state == "loading", "no back while loading")
	l.go("battle")
	check(l.back() == "" and l.state == "battle", "no back in the battle")

func test_back_after_hero_change() -> void:
	var f := _at_briefing()
	f.back()
	check(f.go("briefing", {"weapon": 1}) == "briefing" and f.history == ["menu", "campaign", "hero", "weapon"], "history does not grow when going back and forth: %s" % str(f.history))

# ---------------------------------------------------------------- invalid moves

func test_invalid_moves_change_nothing() -> void:
	var f := _fresh()
	for t in ["campaign", "hero", "battle", "results", "loading", "quit", "continue", "retry", "settings"]:
		check(f.go(t) == "", "title cannot go to " + String(t))
	check(f.state == "title", "state unchanged")
	f.go("menu")
	for t in ["hero", "weapon", "briefing", "loading", "battle", "results", "continue", "retry", "menu"]:
		check(f.go(t, {"hero": "zhao_yun", "campaign": "yellow_turban"}) == "", "menu cannot go to " + String(t))
	check(f.state == "menu" and f.cfg["hero"] == "" and f.cfg["campaign"] == "", "state and cfg unchanged: %s" % str(f.cfg))
	var b := _at_briefing()
	check(b.go("battle") == "" and b.go("results") == "" and b.go("hero") == "" and b.go("weapon") == "", "briefing only goes to loading")
	check(b.state == "briefing", "still at the briefing")

func test_unknown_target_is_ignored() -> void:
	var f := _at_menu()
	check(f.go("no_such_screen") == "" and f.go("") == "" and f.go("pause", {"x": 1}) == "", "unknown targets return empty")
	check(f.state == "menu" and f.history.is_empty(), "nothing changed")
	check(f.reset_to("nowhere") == "" and f.state == "menu", "unknown state in reset_to")

func test_moves_need_their_cfg() -> void:
	var f := _at_menu()
	f.go("campaign")
	check(f.go("hero") == "" and f.go("hero", {"campaign": ""}) == "", "no campaign: no hero select")
	f.go("hero", {"campaign": "yellow_turban"})
	check(f.go("weapon") == "" and f.go("weapon", {"hero": ""}) == "", "no hero: no weapon select")
	f.go("weapon", {"hero": "zhao_yun"})
	check(f.go("briefing", {"weapon": 4}) == "" and f.go("briefing", {"weapon": -1}) == "", "weapon tier must be 0..3")
	check(f.state == "weapon", "still at the weapon screen")
	f.go("briefing", {"weapon": 3})
	check(f.go("loading", {"difficulty": "impossible"}) == "" and f.state == "briefing", "unknown difficulty is refused")
	check(f.cfg["difficulty"] == "normal", "cfg difficulty unchanged")

# ---------------------------------------------------------------- cfg merge

func test_cfg_merge_takes_only_known_keys_with_the_right_type() -> void:
	var f := _at_menu()
	f.go("campaign")
	f.go("hero", {"campaign": "yellow_turban", "junk": 5, "level": 9})
	check(not f.cfg.has("junk") and not f.cfg.has("level") and f.cfg.size() == 5, "unknown keys are dropped: %s" % str(f.cfg))
	f.go("weapon", {"hero": "zhao_yun"})
	f.go("briefing", {"weapon": 1.0})
	check(f.cfg["weapon"] == 1 and typeof(f.cfg["weapon"]) == TYPE_INT, "float tier becomes int")
	f.go("loading", {"difficulty": "hard", "hero": 7})
	check(f.cfg["difficulty"] == "hard" and f.cfg["hero"] == "zhao_yun", "a wrong type is ignored")

func test_the_map_cannot_change_the_mode() -> void:
	# MapScreen sends go("hero", {campaign, mode}). The mode of the state wins.
	var f := _at_menu()
	f.go("free")
	check(f.go("hero", {"campaign": "yellow_turban", "mode": "campaign"}) == "hero" and f.cfg["mode"] == "free", "free map stays free: %s" % str(f.cfg))
	var g := _at_menu()
	g.go("campaign")
	check(g.go("hero", {"campaign": "yellow_turban", "mode": "free"}) == "hero" and g.cfg["mode"] == "campaign", "campaign map stays campaign")
	var h := _at_menu()
	h.go("campaign")
	check(h.go("hero", {"campaign": "yellow_turban", "mode": "bogus"}) == "hero" and h.cfg["mode"] == "campaign", "a bad mode is dropped")

func test_screens_get_a_copy_of_cfg() -> void:
	var f := _at_briefing()
	var ctx := f.screen_ctx()
	(ctx["cfg"] as Dictionary)["hero"] = "changed"
	check(f.cfg["hero"] == "zhao_yun", "changing the ctx does not change the flow cfg")

func test_default_difficulty_goes_into_a_new_cfg() -> void:
	var f := _fresh()
	f.default_difficulty = "hard"
	f.go("menu")
	f.go("free")
	check(f.cfg["difficulty"] == "hard" and f.cfg["mode"] == "free", "new cfg uses the default difficulty: %s" % str(f.cfg))

# ---------------------------------------------------------------- results, retry, retreat

func test_after_results_campaign() -> void:
	var f := _at_results("campaign")
	check(f.after_results() == "campaign" and f.state == "campaign", "campaign mode: back to the map")
	check(f.history == ["menu"] and f.back() == "menu", "Back from the map goes to the menu")

func test_after_results_free() -> void:
	var f := _at_results("free")
	check(f.after_results(false) == "menu" and f.state == "menu" and f.history.is_empty(), "free mode: back to the menu")

func test_retry_keeps_cfg() -> void:
	var f := _at_results()
	var before := f.cfg.duplicate()
	check(f.after_results(true) == "loading" and f.state == "loading", "retry: loading again")
	check(f.cfg == before, "same cfg")
	check(f.go("battle") == "battle" and f.go("results") == "results", "and again to the results")
	check(f.go("retry") == "loading", "go('retry') does the same")
	f.go("battle")
	f.go("results")
	check(f.go("continue") == "campaign", "go('continue') does after_results")

func test_after_results_only_from_results() -> void:
	var f := _at_briefing()
	check(f.after_results() == "" and f.after_results(true) == "" and f.state == "briefing", "not at the results: nothing happens")
	check(f.go("continue") == "" and f.go("retry") == "", "go(continue) and go(retry) only work at the results")

func test_battle_exits() -> void:
	var f := _at_briefing()
	f.go("loading")
	f.go("battle")
	check(f.go("loading") == "loading" and f.cfg["hero"] == "zhao_yun", "restart: loading with the same cfg")
	f.go("battle")
	check(f.go("menu") == "menu" and f.history.is_empty(), "retreat: menu, no results")
	check(f.cfg["hero"] == "" and f.cfg["campaign"] == "", "retreat starts a new cfg")
	check(f.go("campaign") == "campaign", "and the player can start again")

func test_error_from_anywhere() -> void:
	for s in ["title", "menu", "loading", "battle", "results"]:
		var f := _fresh()
		if s != "title":
			f.go("menu")
		if s == "loading" or s == "battle" or s == "results":
			f = _at_briefing()
			f.go("loading")
		if s == "battle" or s == "results":
			f.go("battle")
		if s == "results":
			f.go("results")
		check(f.state == s, "test setup reached " + String(s))
		check(f.go("error", {"title": "Oops", "message": "It broke.", "detail": "campaign x"}) == "error" and f.state == "error", "error from " + String(s))
		check(f.error_info == {"title": "Oops", "message": "It broke.", "detail": "campaign x"}, "error text kept")
		check(f.screen_ctx() == f.error_info, "error ctx")
		check(f.back() == "" and f.go("hero") == "", "the error screen only leads to the menu")
		check(f.go("menu") == "menu" and f.history.is_empty(), "error -> menu")
	var g := _at_menu()
	g.go("error")
	check(g.error_info["message"] != "" and g.error_info["title"] != "", "default error text")

func test_reset_to() -> void:
	var f := _at_briefing()
	check(f.reset_to("menu") == "menu" and f.history.is_empty() and f.cfg["hero"] == "", "reset to the menu clears history and cfg")
	check(f.reset_to("title") == "title" and f.state == "title", "reset to the title")
	var g := _at_briefing()
	check(g.reset_to("campaign") == "campaign" and g.history.is_empty() and g.cfg["hero"] == "zhao_yun", "reset to another state keeps cfg")

# ---------------------------------------------------------------- validate

func test_validate_ok_and_each_message() -> void:
	var f := _at_briefing()
	check(f.validate() == "", "a good cfg is valid: " + f.validate())
	var msgs := {}
	f.cfg["campaign"] = "no_such_campaign"
	msgs["campaign"] = f.validate()
	f.cfg["campaign"] = ""
	check(f.validate() == msgs["campaign"], "empty campaign gives the same message")
	f.cfg["campaign"] = "hulao_gate"
	msgs["locked_map"] = f.validate()
	f.cfg["campaign"] = "yellow_turban"
	f.cfg["hero"] = "no_such_hero"
	msgs["hero"] = f.validate()
	var locked := ""
	for id in Profile.playable_ids():
		if not Profile.hero_unlocked(id) and not (GameData.campaign("yellow_turban").get("default_heroes", []) as Array).has(id):
			locked = id
			break
	f.cfg["hero"] = locked
	msgs["locked_hero"] = f.validate()
	f.cfg["hero"] = "zhao_yun"
	f.cfg["weapon"] = 1
	msgs["tier"] = f.validate()
	f.cfg["weapon"] = 0
	f.cfg["difficulty"] = "godlike"
	msgs["difficulty"] = f.validate()
	f.cfg["difficulty"] = "normal"
	check(f.validate() == "", "valid again")
	var seen := {}
	for k in msgs:
		var m := String(msgs[k])
		check(m != "", "%s: has a message" % k)
		check(m.length() <= 60 and m.ends_with("."), "%s: short plain message '%s'" % [k, m])
		check(not seen.has(m), "%s: own message" % k)
		seen[m] = true
	check(locked != "", "the test found a locked hero")

func test_validate_default_hero_is_selectable_in_its_campaign() -> void:
	var f := _fresh()
	var defaults: Array = GameData.campaign("yellow_turban").get("default_heroes", [])
	var hid := String(defaults[0])
	f.cfg = {"mode": "campaign", "campaign": "yellow_turban", "hero": hid, "weapon": 0, "difficulty": "normal"}
	check(f.validate() == "", "a default hero can fight in his campaign (unlocked: %s): %s" % [str(Profile.hero_unlocked(hid)), f.validate()])

func test_validate_tier_follows_the_profile() -> void:
	var f := _fresh()
	f.cfg = {"mode": "free", "campaign": "yellow_turban", "hero": "zhao_yun", "weapon": 2, "difficulty": "normal"}
	check(f.validate() != "", "tier 2 is not owned")
	Profile.add_gold(100000)
	Profile.buy_next_tier("zhao_yun")
	Profile.buy_next_tier("zhao_yun")
	check(f.validate() == "", "tier 2 is owned after two buys: " + f.validate())
	f.cfg["weapon"] = 3
	check(f.validate() != "", "tier 3 is not owned")
	f.cfg["weapon"] = 9
	check(f.validate() != "", "tier 9 does not exist")

# ---------------------------------------------------------------- music and screens

func test_music_for() -> void:
	var want := {"title": "title", "menu": "menu", "campaign": "menu", "free": "menu", "settings": "menu", "credits": "menu", "howto": "menu",
		"hero": "hero_select", "weapon": "hero_select", "armory": "hero_select", "gallery": "hero_select",
		"briefing": "briefing", "loading": "briefing", "results": "results", "battle": "", "error": "menu"}
	for s in Flow.STATES:
		check(want.has(s), "the test knows state " + String(s))
		check(Flow.music_for(s) == want[s], "music_for(%s) = %s" % [s, Flow.music_for(s)])
	check(Flow.music_for("nowhere") == "", "unknown state: no track")

func test_screen_for() -> void:
	var want := {"title": "TitleScreen", "menu": "MenuScreen", "campaign": "MapScreen", "free": "MapScreen", "gallery": "HeroScreen", "hero": "HeroScreen",
		"armory": "WeaponScreen", "weapon": "WeaponScreen", "briefing": "BriefingScreen", "loading": "LoadingScreen", "results": "ResultsScreen",
		"settings": "SettingsScreen", "credits": "CreditsScreen", "error": "ErrorScreen", "battle": ""}
	for s in want:
		check(Flow.screen_for(s) == want[s], "screen_for(%s) = %s" % [s, Flow.screen_for(s)])

func test_screen_ctx_follows_the_protocol() -> void:
	var f := _at_menu()
	check(f.screen_ctx() == {}, "menu ctx is empty")
	f.go("campaign")
	check(f.screen_ctx() == {"mode": "campaign"}, "map ctx (campaign)")
	f.go("hero", {"campaign": "yellow_turban"})
	check(f.screen_ctx()["mode"] == "select" and f.screen_ctx()["cfg"]["campaign"] == "yellow_turban", "hero ctx")
	f.go("weapon", {"hero": "zhao_yun"})
	check(f.screen_ctx()["mode"] == "select" and f.screen_ctx()["cfg"]["hero"] == "zhao_yun", "weapon ctx")
	f.go("briefing", {"weapon": 1})
	check(f.screen_ctx()["cfg"]["weapon"] == 1, "briefing ctx")
	f.reset_to("menu")
	f.go("free")
	check(f.screen_ctx() == {"mode": "free"}, "map ctx (free)")
	f.reset_to("menu")
	f.go("gallery")
	check(f.screen_ctx()["mode"] == "gallery", "gallery ctx")
	f.go("armory", {"hero": "guan_yu"})
	check(f.screen_ctx()["mode"] == "armory" and f.screen_ctx()["cfg"]["hero"] == "guan_yu", "armory ctx")
	f.reset_to("menu")
	f.go("settings")
	check(f.screen_ctx() == {"overlay": false}, "settings ctx")
