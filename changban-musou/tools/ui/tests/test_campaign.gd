extends RefCounted
## Campaign screens: MapScreen (campaign and free), BriefingScreen, ResultsScreen, and the ChinaMap drawing.
## Focus reach by arrows, locked seals, default focus, geometry inside the stage, difficulty change, results skip logic and sounds.

var log: Array = []
var backs := 0

func _on_go(target: String, data: Dictionary) -> void:
	log.append([target, data])

func _on_back() -> void:
	backs += 1

func _fresh() -> void:
	Profile.path = "user://t_campaign.json"
	Profile.reset_memory()
	UiSound.sfx = null

func _progress(unlocked: int, cleared: int) -> void:
	var ids := GameData.campaign_ids()
	for i in unlocked:
		Profile.unlock_campaign(ids[i])
	for i in cleared:
		(Profile.data()["cleared"] as Array).append(ids[i])

func _key(code: int) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = true
	return e

func _map(mode := "campaign") -> MapScreen:
	var s := MapScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.go.connect(_on_go)
	s.back_requested.connect(_on_back)
	s.open({"mode": mode})
	s.rebuild()
	return s

## Every focus id that arrow keys can reach, starting at the current focus.
func _reach(s: UiScreen) -> Array:
	var seen := {}
	var queue: Array = [s.focus_id]
	seen[s.focus_id] = true
	var dirs := [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]
	while queue.size() > 0:
		var cur: String = queue.pop_front()
		for d in dirs:
			s.focus_id = cur
			s.move_focus(d)
			if not seen.has(s.focus_id):
				seen[s.focus_id] = true
				queue.append(s.focus_id)
	return seen.keys()

# ---------------------------------------------------------------- ChinaMap

func _crosses(a: Vector2, b: Vector2, c: Vector2, d: Vector2) -> bool:
	var d1 := (b - a).cross(c - a)
	var d2 := (b - a).cross(d - a)
	var d3 := (d - c).cross(a - c)
	var d4 := (d - c).cross(b - c)
	return d1 * d2 < 0.0 and d3 * d4 < 0.0

func _self_crossings(poly: PackedVector2Array) -> int:
	var n := poly.size()
	var bad := 0
	for i in n:
		var a := poly[i]
		var b := poly[(i + 1) % n]
		for j in range(i + 2, n):
			if i == 0 and j == n - 1:
				continue
			var c := poly[j]
			var d := poly[(j + 1) % n]
			if maxf(a.x, b.x) < minf(c.x, d.x) or maxf(c.x, d.x) < minf(a.x, b.x) or maxf(a.y, b.y) < minf(c.y, d.y) or maxf(c.y, d.y) < minf(a.y, b.y):
				continue
			if _crosses(a, b, c, d):
				bad += 1
	return bad

func test_china_map_polygons_are_simple() -> void:
	ChinaMap.ensure()
	check(ChinaMap._land.size() > 300, "land polygon has points (%d)" % ChinaMap._land.size())
	check(ChinaMap._sea.size() > 300, "sea polygon has points (%d)" % ChinaMap._sea.size())
	check(_self_crossings(ChinaMap._land) == 0, "land polygon does not cross itself (%d crossings)" % _self_crossings(ChinaMap._land))
	check(_self_crossings(ChinaMap._sea) == 0, "sea polygon does not cross itself (%d)" % _self_crossings(ChinaMap._sea))
	var r := ChinaMap.paper().grow(0.5)
	var outside := 0
	for p in ChinaMap._land:
		if not r.has_point(p):
			outside += 1
	for p in ChinaMap._sea:
		if not r.has_point(p):
			outside += 1
	check(outside == 0, "land and sea stay inside the paper (%d points outside)" % outside)
	for isl in ChinaMap._islands:
		check(_self_crossings(isl) == 0, "an island does not cross itself")

func test_china_map_land_and_sea() -> void:
	ChinaMap.ensure()
	check(ChinaMap.is_land(ChinaMap.project(112.45, 34.65)), "Luoyang is land")
	check(ChinaMap.is_land(ChinaMap.project(104.0, 30.7)), "Chengdu is land")
	check(ChinaMap.is_land(ChinaMap.project(118.5, 36.3)), "Shandong is land")
	check(not ChinaMap.is_land(ChinaMap.project(123.5, 35.0)), "the Yellow Sea is sea")
	check(not ChinaMap.is_land(ChinaMap.project(119.9, 38.6)), "the Bohai Sea is sea")
	check(not ChinaMap.is_land(ChinaMap.project(120.0, 26.0)), "the sea off Fujian is sea")
	for id in GameData.campaign_ids():
		var c := GameData.campaign(id)
		var p := ChinaMap.place(id, c)
		check(ChinaMap.paper().has_point(p), "%s lies on the paper" % id)
		check(ChinaMap.is_land(p), "%s lies on land (%s)" % [id, str(p)])

# ---------------------------------------------------------------- MapScreen

func test_map_default_focus() -> void:
	_fresh()
	var s := _map()
	check(s.focus_id == "c_yellow_turban", "fresh game starts on the first battle (%s)" % s.focus_id)
	_fresh()
	_progress(5, 4)
	s = _map()
	check(s.focus_id == "c_red_cliffs", "mid game: the newest open battle that is not cleared (%s)" % s.focus_id)
	_fresh()
	_progress(10, 10)
	s = _map()
	check(s.focus_id == "c_wuzhang", "all cleared: the last battle (%s)" % s.focus_id)
	_fresh()
	_progress(10, 10)
	Profile.set_last("campaign", "guandu")
	s = _map()
	check(s.focus_id == "c_guandu", "all cleared: the last one played (%s)" % s.focus_id)
	_fresh()
	_progress(6, 6)
	Profile.set_last("campaign", "hulao_gate")
	s = _map("free")
	check(s.focus_id == "c_hulao_gate", "free mode: the last choice (%s)" % s.focus_id)
	_fresh()
	Profile.set_last("campaign", "wuzhang")
	s = _map("free")
	check(s.focus_id == "c_yellow_turban", "free mode: a locked last choice falls back to the first (%s)" % s.focus_id)

func test_map_every_item_is_reachable_by_arrows() -> void:
	_fresh()
	_progress(10, 3)
	var s := _map()
	var seen := _reach(s)
	check(seen.size() == 11, "10 seals and the button are reachable (%d: %s)" % [seen.size(), str(seen)])
	check(seen.has("select"), "the Select button is reachable")
	for id in GameData.campaign_ids():
		check(seen.has("c_" + id), "seal %s is reachable" % id)
	s.focus_id = "select"
	s.move_focus(Vector2i(-1, 0))
	check(s.focus_id.begins_with("c_"), "left from the button returns to a seal (%s)" % s.focus_id)
	# The same with only one battle open: locked seals are still focusable.
	_fresh()
	s = _map()
	check(_reach(s).size() == 11, "locked seals can be focused too")

func test_map_locked_seals_do_not_activate() -> void:
	_fresh()
	_progress(5, 4)
	log = []
	var s := _map()
	s.set_focus("c_tong_gate", true)
	check(s.focus_id == "c_tong_gate", "a locked seal takes the focus")
	var btn := s.item_by_id("select")
	check(not btn.enabled, "the Select button is disabled for a locked battle")
	s.activate(s.focused())
	check(log.is_empty(), "a locked seal does not go on")
	check(s._flash > 0.0, "the lock message flashes")
	s.activate(btn)
	check(log.is_empty(), "the disabled Select button does nothing")
	s.set_focus("c_changban", true)
	check(s.item_by_id("select").enabled, "the button is enabled again for an open battle")
	s._input(_key(KEY_ENTER))
	check(log.size() == 1 and log[0][0] == "hero" and log[0][1]["campaign"] == "changban", "Enter on an open seal goes to the hero screen: %s" % str(log))
	check(log[0][1]["mode"] == "campaign", "the mode goes with it")

func test_map_one_enter_is_enough_and_the_button_works() -> void:
	_fresh()
	_progress(3, 2)
	log = []
	var s := _map()
	check(s.focus_id == "c_guandu", "default focus is the newest open battle")
	s._input(_key(KEY_ENTER))
	check(log == [["hero", {"campaign": "guandu", "mode": "campaign"}]], "one Enter: %s" % str(log))
	log = []
	s.focus_id = "select"
	s._input(_key(KEY_ENTER))
	check(log.size() == 1 and log[0][1]["campaign"] == "guandu", "the Select button emits the selected battle: %s" % str(log))
	check(Profile.last_choice("campaign", "") == "guandu", "the choice is remembered")
	log = []
	var fs := _map("free")
	fs.set_focus("c_hulao_gate", true)
	fs._input(_key(KEY_ENTER))
	check(log == [["hero", {"campaign": "hulao_gate", "mode": "free"}]], "free mode: %s" % str(log))
	var esc := _key(KEY_ESCAPE)
	fs._input(esc)
	check(backs == 1, "Esc goes back")

func test_map_mouse_hover_and_click() -> void:
	_fresh()
	_progress(4, 3)
	log = []
	var s := _map()
	var p: Vector2 = s._pos[1]
	var m := InputEventMouseMotion.new()
	m.position = p + s.stage.position
	s._gui_input(m)
	check(s.focus_id == "c_hulao_gate", "hover focuses the seal under the mouse (%s)" % s.focus_id)
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_LEFT
	b.pressed = true
	b.position = p + s.stage.position
	s._gui_input(b)
	check(log.size() == 1 and log[0][1]["campaign"] == "hulao_gate", "a click on an open seal goes on: %s" % str(log))
	log = []
	b.position = s._pos[6] + s.stage.position
	s._gui_input(b)
	check(log.is_empty(), "a click on a locked seal does nothing")

func test_map_q_and_e_step_in_order() -> void:
	_fresh()
	_progress(10, 10)
	var s := _map()
	s.set_focus("c_yellow_turban", true)
	s.on_tab(1)
	check(s.focus_id == "c_hulao_gate", "E: next battle (%s)" % s.focus_id)
	s.on_tab(1)
	check(s.focus_id == "c_guandu", "E again (%s)" % s.focus_id)
	s.on_tab(-1)
	s.on_tab(-1)
	check(s.focus_id == "c_yellow_turban", "Q twice goes back (%s)" % s.focus_id)
	s.on_tab(-1)
	check(s.focus_id == "c_wuzhang", "Q on the first wraps to the last (%s)" % s.focus_id)
	s.on_tab(1)
	check(s.focus_id == "c_yellow_turban", "E on the last wraps to the first")
	s.focus_id = "select"
	s.on_tab(1)
	check(s.focus_id == "select" and s._sel == 1, "with the focus on the button, E changes the battle only (%s, %d)" % [s.focus_id, s._sel])

func test_map_geometry_stays_in_the_stage() -> void:
	_fresh()
	_progress(10, 10)
	for size in [Vector2(1920.0, 1080.0), Vector2(2580.0, 1080.0), Vector2(1920.0, 1440.0), Vector2(1280.0, 720.0)]:
		var s := _map()
		s.size = size
		s.rebuild()
		var st := Rect2(Vector2.ZERO, UiStyle.STAGE)
		for it in s.items:
			check(st.encloses(it.rect), "%s inside the stage at %s" % [it.id, str(size)])
	var s2 := _map()
	var paper := ChinaMap.paper()
	for i in s2._ids.size():
		check(paper.grow(-20.0).has_point(s2._pos[i]), "seal %d inside the paper" % i)
		if i < s2._lab.size():
			check(paper.encloses(s2._lab[i][1]), "name %d inside the paper" % i)
		for j in range(i + 1, s2._ids.size()):
			check((s2._pos[i] as Vector2).distance_to(s2._pos[j]) >= 2.0 * MapScreen.SEAL_R + 6.0, "seals %d and %d do not touch" % [i, j])
	for i in s2._ids.size():
		s2.set_focus("c_" + s2._ids[i], true)
		check(paper.encloses(s2._tag_rect()), "the name tag of seal %d is inside the paper" % i)
		for j in s2._ids.size():
			var pj: Vector2 = s2._pos[j]
			if j != i:
				check(not s2._tag_rect().intersects(Rect2(pj.x - MapScreen.SEAL_R, pj.y - MapScreen.SEAL_R, MapScreen.SEAL_R * 2.0, MapScreen.SEAL_R * 2.0)), "the tag of seal %d hides no other seal (%d)" % [i, j])
	check(MapScreen.PANEL.end.x <= 1824.0 and MapScreen.PANEL.end.y <= 1000.0, "the panel is inside the margins")

func test_map_draws_in_every_state() -> void:
	for mode in ["campaign", "free"]:
		for prog in [[1, 0], [5, 4], [10, 10]]:
			_fresh()
			_progress(prog[0], prog[1])
			var s := _map(mode)
			for i in s._ids.size():
				s.set_focus("c_" + s._ids[i], true)
				s.t = 3.0
				s._draw()
			s.t = 0.05
			s._draw()
			check(s.test_call_count() > 1000, "the map draws many calls (%d)" % s.test_call_count())

func test_map_missing_campaign_data_does_not_crash() -> void:
	_fresh()
	var s := MapScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.open({"mode": "campaign"})
	s.rebuild()
	s.t = 3.0
	s._draw()
	check(s.items.size() == 11, "items: %d" % s.items.size())
	var c := ChinaMap.place("no_such_campaign", {})
	check(ChinaMap.paper().has_point(c), "an unknown campaign still gets a place on the map")
	var g := ChinaMap.place("x", {"geo": [110.0, 30.0]})
	check(g == ChinaMap.project(110.0, 30.0), "geo in the campaign data wins")

func test_map_titles_fit_the_panel() -> void:
	for id in GameData.campaign_ids():
		var c := GameData.campaign(id)
		var lines := UiStyle.wrap_text("serif", String(c.get("title", "")), 31, MapScreen.PANEL.size.x - 64.0 - 90.0)
		check(lines.size() <= 2, "%s: the title needs at most 2 lines (%d)" % [id, lines.size()])
		var place := UiStyle.wrap_text("ui", String(c.get("place", "")), 21, MapScreen.PANEL.size.x - 64.0)
		check(place.size() <= 2, "%s: the place needs at most 2 lines (%d)" % [id, place.size()])

# ---------------------------------------------------------------- BriefingScreen

func _brief(cid: String, hero: String, extra := {}) -> BriefingScreen:
	var s := BriefingScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.go.connect(_on_go)
	s.back_requested.connect(_on_back)
	var cfg := {"mode": "campaign", "campaign": cid, "hero": hero, "weapon": 1}
	cfg.merge(extra, true)
	s.open({"cfg": cfg})
	s.rebuild()
	return s

func test_briefing_difficulty_default_and_change() -> void:
	_fresh()
	var s := _brief("guandu", "cao_cao")
	check(s._diff == "normal", "default difficulty from the settings (%s)" % s._diff)
	_fresh()
	Profile.set_setting("difficulty", "hard")
	s = _brief("guandu", "cao_cao")
	check(s._diff == "hard", "setting difficulty is the default (%s)" % s._diff)
	Profile.set_last("difficulty", "easy")
	s = _brief("guandu", "cao_cao")
	check(s._diff == "easy", "the last choice wins (%s)" % s._diff)
	s.focus_id = "difficulty"
	s._nav(Vector2i(1, 0))
	check(s._diff == "normal" and s.focus_id == "difficulty", "Right: normal, the focus stays (%s, %s)" % [s._diff, s.focus_id])
	s._nav(Vector2i(1, 0))
	s._nav(Vector2i(1, 0))
	check(s._diff == "nightmare", "Right, Right: nightmare (%s)" % s._diff)
	s._nav(Vector2i(1, 0))
	check(s._diff == "nightmare" and s.focus_id == "difficulty", "Right at the end stays")
	s._nav(Vector2i(-1, 0))
	check(s._diff == "hard", "Left: hard")
	check(UiText.difficulty_stars("hard") == 3, "three stars for hard")

func test_briefing_start_sends_the_difficulty() -> void:
	_fresh()
	log = []
	var s := _brief("hulao_gate", "guan_yu")
	check(s.focus_id == "start", "the Start button has the focus first (%s)" % s.focus_id)
	s.set_focus("difficulty", true)
	s._nav(Vector2i(1, 0))
	check(s._diff == "hard", "hard chosen")
	s.set_focus("start", true)
	s._input(_key(KEY_ENTER))
	check(log == [["loading", {"difficulty": "hard"}]], "Start: %s" % str(log))
	check(Profile.last_choice("difficulty", "") == "hard", "the choice is remembered")
	s._input(_key(KEY_ESCAPE))
	check(backs == 1, "Esc goes back")

func test_briefing_cards_by_mouse() -> void:
	_fresh()
	var s := _brief("hulao_gate", "guan_yu")
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_LEFT
	b.pressed = true
	b.position = s._card_rect(3).get_center() + s.stage.position
	s._gui_input(b)
	check(s._diff == "nightmare" and s.focus_id == "difficulty", "a click on the last card chooses nightmare (%s, %s)" % [s._diff, s.focus_id])
	b.position = s._card_rect(0).get_center() + s.stage.position
	s._gui_input(b)
	check(s._diff == "easy", "a click on the first card chooses easy")

func test_briefing_story_pages() -> void:
	_fresh()
	var s := _brief("guandu", "cao_cao")
	var n := s._pages()
	check(n >= 3, "several pages (%d)" % n)
	check(s._page == 0, "the first page shows at once")
	s.on_tab(1)
	check(s._page == 1, "E: page 2")
	s.on_tab(-1)
	s.on_tab(-1)
	check(s._page == 0, "Q stops at the first page")
	for i in n + 2:
		s.on_tab(1)
	check(s._page == n - 1, "E stops at the last page (%d)" % s._page)
	s.set_focus("story", true)
	s._nav(Vector2i(-1, 0))
	check(s._page == n - 2 and s.focus_id == "story", "Left on the story turns back")
	s._nav(Vector2i(1, 0))
	check(s._page == n - 1, "Right on the story turns forward")

func test_briefing_items_reachable_and_inside_stage() -> void:
	_fresh()
	var s := _brief("wuzhang", "zhuge_liang")
	var seen := _reach(s)
	check(seen.size() == 3, "story, difficulty and start are reachable (%s)" % str(seen))
	var st := Rect2(Vector2.ZERO, UiStyle.STAGE)
	for it in s.items:
		check(st.encloses(it.rect), "%s inside the stage" % it.id)
	for r in [BriefingScreen.SCHEM, BriefingScreen.OBJ, BriefingScreen.STORY, BriefingScreen.HERO, BriefingScreen.FOES, BriefingScreen.DIFF, BriefingScreen.START]:
		check(st.grow(-60.0).encloses(r), "panel %s is inside the margins" % str(r))
	check(BriefingScreen.START.end.x + 14.0 <= 1824.0, "the slanted button stays inside the right margin")

func test_briefing_draws_every_campaign_and_shows_all_objectives() -> void:
	for id in GameData.campaign_ids():
		_fresh()
		var s := _brief(id, "zhao_yun")
		s.t = 3.0
		s._draw()
		check(s._more_objs == 0, "%s: all %d objectives fit the list" % [id, s._objs.size()])
		check(s._foes.size() >= 0 and s.test_call_count() > 200, "%s draws" % id)
	_fresh()
	var e := BriefingScreen.new()
	e.size = Vector2(1920.0, 1080.0)
	e.open({"cfg": {}})
	e.rebuild()
	e.t = 1.0
	e._draw()
	check(e._objs.size() == 0 and e._foes.size() == 0, "an empty cfg opens without errors")

func test_briefing_names_split() -> void:
	check(BriefingScreen._cjk_start("Sima Shi 司馬師") == 9, "the Chinese part of a name starts at 9")
	check(BriefingScreen._cjk_start("Zhang Fei") == -1, "no Chinese part")

# ---------------------------------------------------------------- ResultsScreen

func _result_s() -> Dictionary:
	return {"victory": true, "kos": 412, "time": 487.0, "damage_taken": 1240.0, "best_chain": 132, "officers": 6, "objectives": {"o1": true, "o2": true, "o3": true, "o4": false}, "rank": "S", "xp": 420, "gold": 900}

func _summary_s() -> Dictionary:
	return {"hero": "zhao_yun", "gold": 900, "xp": 420, "level_from": 4, "level_to": 6, "levels": [5, 6], "unlocked_heroes": ["zhuge_liang", "huang_yueying", "huang_zhong"], "unlocked_campaigns": ["red_cliffs"], "first_clear": true, "new_rank": true, "new_time": true, "new_kos": true, "drops": [], "tiers": [{"hero": "zhao_yun", "tier": 3}]}

func _results(result: Dictionary, summary: Dictionary, hero := "zhao_yun", cid := "changban") -> ResultsScreen:
	var h := Profile._hero_rec(hero)
	h["level"] = 6
	h["xp"] = 115
	var s := ResultsScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.go.connect(_on_go)
	s.back_requested.connect(_on_back)
	s.open({"cfg": {"mode": "campaign", "campaign": cid, "hero": hero, "weapon": 2, "difficulty": "hard"}, "result": result, "summary": summary})
	s.rebuild()
	return s

func test_results_skip_then_press() -> void:
	_fresh()
	log = []
	var s := _results(_result_s(), _summary_s())
	check(s.t == 0.0 and not s.done(), "the show starts at t = 0")
	check(s.focus_id == "continue", "Continue is the default button")
	s._input(_key(KEY_ENTER))
	check(s.done() and s.t == s._t_end, "the first press skips to the end (t = %.2f)" % s.t)
	check(log.is_empty(), "the first press does not activate a button")
	s._input(_key(KEY_ENTER))
	check(log == [["continue", {}]], "the second press activates the focused button: %s" % str(log))

func test_results_any_key_click_and_retry() -> void:
	_fresh()
	log = []
	var s := _results(_result_s(), _summary_s())
	s._input(_key(KEY_A))
	check(s.done(), "any key skips")
	s.set_focus("retry", true)
	s._input(_key(KEY_SPACE))
	check(log == [["retry", {}]], "Retry: %s" % str(log))
	log = []
	s = _results(_result_s(), _summary_s())
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_LEFT
	b.pressed = true
	b.position = Vector2(5.0, 5.0)
	s._gui_input(b)
	check(s.done() and log.is_empty(), "a click skips and does nothing else")
	b.position = ResultsScreen.BTN_C.get_center()
	s._gui_input(b)
	check(log == [["continue", {}]], "a click on Continue after the show: %s" % str(log))
	s = _results(_result_s(), _summary_s())
	s._input(_key(KEY_ESCAPE))
	check(s.done() and backs == 0, "Esc during the show only skips")
	var echo := _key(KEY_ENTER)
	echo.echo = true
	s = _results(_result_s(), _summary_s())
	s._input(echo)
	check(not s.done(), "a key repeat does not skip")

func test_results_both_buttons_in_win_and_defeat() -> void:
	_fresh()
	var s := _results(_result_s(), _summary_s())
	check(s.item_by_id("continue") != null and s.item_by_id("retry") != null, "Continue and Retry in a victory")
	check(s.backdrop == "ink", "victory uses the ink backdrop")
	var d := _result_s()
	d["victory"] = false
	s = _results(d, {})
	check(s.item_by_id("continue") != null and s.item_by_id("retry") != null, "Continue and Retry in a defeat")
	check(s.backdrop == "night", "defeat uses the night backdrop")
	var st := Rect2(Vector2.ZERO, UiStyle.STAGE)
	for it in s.items:
		check(st.grow(-40.0).encloses(it.rect), "%s inside the stage" % it.id)
	s.set_focus("retry", true)
	s.move_focus(Vector2i(0, -1))
	check(s.focus_id == "continue", "up from Retry is Continue (%s)" % s.focus_id)

func test_results_timeline_and_xp_segments() -> void:
	_fresh()
	var s := _results(_result_s(), _summary_s())
	check(s._t_cell < s._t_obj and s._t_obj < s._t_rank and s._t_rank < s._t_gold and s._t_gold < s._t_xp and s._t_xp < s._t_unl and s._t_unl < s._t_end, "the steps come in order: %s" % str([s._t_cell, s._t_obj, s._t_rank, s._t_gold, s._t_xp, s._t_unl, s._t_end]))
	check(s._t_end < 20.0, "the whole show is short enough to watch (%.1f s)" % s._t_end)
	check(s._segs.size() == 3, "levels 4, 5, 6 make three bar segments (%d)" % s._segs.size())
	check(bool(s._segs[0]["up"]) and bool(s._segs[1]["up"]) and not bool(s._segs[2]["up"]), "two level ups")
	for sg in s._segs:
		check(float(sg["from"]) >= 0.0 and float(sg["to"]) <= 1.0 and float(sg["from"]) <= float(sg["to"]), "segment is inside the bar: %s" % str(sg))
	check(s._cards.size() == 5, "3 heroes, 1 battle, 1 weapon (%d)" % s._cards.size())
	var c := _results({"victory": true, "rank": "B"}, {"level_from": 5, "level_to": 5, "xp": 50, "gold": 10})
	check(c._segs.size() == 1 and not bool(c._segs[0]["up"]), "no level up: one segment")
	check(c._t_end < s._t_end, "a short show without unlocks")

func test_results_sounds_play_in_order() -> void:
	_fresh()
	var sfx := CampaignRecSfx.new()
	UiSound.sfx = sfx
	var s := _results(_result_s(), _summary_s())
	var guard := 0
	while s.t < s._t_end + 0.2 and guard < 2000:
		s._process(1.0 / 30.0)
		guard += 1
	check(sfx.count("ui_result_tick") >= 6, "stat ticks (%d)" % sfx.count("ui_result_tick"))
	check(sfx.count("ui_rank_s") == 1 and sfx.count("ui_rank_reveal") == 0, "the S rank has its own sound")
	check(sfx.count("ui_levelup") == 2, "one level up sound for each level (%d)" % sfx.count("ui_levelup"))
	check(sfx.count("ui_unlock") == 5, "one sound for each unlock card (%d)" % sfx.count("ui_unlock"))
	check(sfx.count("ui_coin") > 0, "coins")
	var i_rank: int = sfx.keys.find("ui_rank_s")
	var i_lv: int = sfx.keys.find("ui_levelup")
	var i_unl: int = sfx.keys.find("ui_unlock")
	check(i_rank >= 0 and i_rank < i_lv and i_lv < i_unl, "rank, then level up, then unlocks")
	# A skip plays nothing more.
	sfx.keys = []
	s = _results(_result_s(), _summary_s())
	s._input(_key(KEY_ENTER))
	s._process(1.0 / 30.0)
	check(sfx.keys.is_empty(), "a skip is silent (%s)" % str(sfx.keys))
	var d := _results({"victory": true, "rank": "A"}, {})
	while d.t < d._t_end:
		d._process(0.1)
	check(sfx.count("ui_rank_reveal") == 1, "ranks other than S use ui_rank_reveal")
	UiSound.sfx = null

func test_results_missing_keys_do_not_crash() -> void:
	_fresh()
	var cases: Array = [
		[{}, {}],
		[{"victory": true}, {}],
		[{"victory": false}, {}],
		[{"victory": true, "rank": "Z", "objectives": {"x": true}}, {"level_from": 3}],
		[{"victory": true, "rank": "S"}, {"unlocked_heroes": ["nobody"], "unlocked_campaigns": ["nowhere"], "tiers": [{"hero": "nobody"}]}],
	]
	for cs in cases:
		var s := ResultsScreen.new()
		s.size = Vector2(1920.0, 1080.0)
		s.open({"cfg": {}, "result": cs[0], "summary": cs[1]})
		s.rebuild()
		for tt in [0.0, 0.4, 1.3, 2.5, 3.9, 4.3, 5.2, 6.6, 7.4, 9.0, 12.0, 30.0]:
			s.t = tt
			s._draw()
		check(s.test_call_count() > 50, "case %s draws" % str(cs[0]))
	var e := ResultsScreen.new()
	e.size = Vector2(1920.0, 1080.0)
	e.open({})
	e.rebuild()
	e._draw()
	check(e._cards.size() == 0 and e._segs.size() >= 0, "an empty ctx opens")

func test_results_draws_the_whole_show() -> void:
	_fresh()
	for win in [true, false]:
		var r := _result_s()
		r["victory"] = win
		var s := _results(r, _summary_s())
		var tt := 0.0
		while tt < s._t_end + 1.0:
			s.t = tt
			s._draw()
			tt += 0.37
		check(s.test_call_count() > 200, "victory=%s draws" % str(win))

## In a wide window the stage is moved to the middle. The map must keep that offset after its own transform changes.
func test_map_keeps_the_stage_offset_in_a_wide_window() -> void:
	_fresh()
	_progress(5, 4)
	var s := _map()
	s.size = Vector2(2580.0, 1080.0)
	s.rebuild()
	s.t = 3.0
	s._draw()
	check(s.stage.position.x == 330.0, "the stage is centered (%s)" % str(s.stage.position))
	var bad := 0
	var rects := 0
	for c in s._g_calls:
		if c[0] == "rect" and c[1][0] == 1.0 and c[1][3] == 1.0:
			rects += 1
			if absf(c[1][4] - 330.0) > 0.01:
				bad += 1
	check(rects > 50 and bad == 0, "every unscaled rect is drawn with the stage offset (%d of %d are not)" % [bad, rects])
	var bad2 := 0
	var in_stage := false
	for c in s._g_calls:
		if c[1][4] == 330.0:
			in_stage = true
		if in_stage and (c[0] == "circle" or c[0] == "polyline") and c[1][0] == 1.0 and c[1][3] == 1.0 and absf(c[1][4] - 330.0) > 0.01:
			bad2 += 1
	check(bad2 == 0, "circles and lines too (%d wrong)" % bad2)
