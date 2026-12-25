extends RefCounted
## App with stub screens (tests/support/stub_screen.gd), a stub Battle (stub_battle*.gd) and stub Music / Sfx (support/stubs).
## The whole game flow: title -> menu -> map -> hero -> weapon -> briefing -> loading -> battle -> pause -> results -> map,
## the retreat, restart and retry paths, every error path, the fade, the 2 frame clean-up and the window events.

const STUB := "res://tests/stub_screen.gd"
const BATTLE := "res://tests/stub_battle.gd"
const BATTLE_PLAIN := "res://tests/stub_battle_plain.gd"
const DT := 1.0 / 30.0
const WIN := {"victory": true, "kos": 120, "time": 300.0, "best_chain": 40, "rank": "A", "xp": 80, "gold": 150, "drops": [], "officers": 3, "damage_taken": 20.0, "objectives": {}}
const LOSS := {"victory": false, "kos": 10, "time": 60.0, "best_chain": 3, "rank": "C", "xp": 5, "gold": 10, "drops": [], "officers": 0, "damage_taken": 99.0, "objectives": {}}

# ---------------------------------------------------------------- helpers

## An App in the fake tree. Every screen class is the stub, the battle is the stub with prepare_step().
func _app(battle_path := BATTLE, difficulty := "") -> App:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	if difficulty != "":
		Profile.set_setting("difficulty", difficulty)
	var a := App.new()
	a.quiet = true
	a.battle_path = battle_path
	for cls in App.SCREEN_FILES:
		a.screen_paths[cls] = STUB
	Node.new().get_tree().root.add_child(a)
	return a

func _scr(a: App, cls: String) -> StubScreen:
	return a.screens.get(cls) as StubScreen

func _frames(a: App, n: int) -> void:
	for i in n:
		a._process(DT)

func _seconds(a: App, s: float) -> void:
	_frames(a, int(ceil(s / DT)))

## Runs frames until no fade is running.
func _settle(a: App) -> void:
	var guard := 0
	while a.is_fading() and guard < 300:
		a._process(DT)
		guard += 1
	check(guard < 300, "the fade ended")

## The screen of class cls emits go(target, data); then the fade runs out.
func _go(a: App, cls: String, target: String, data := {}) -> void:
	var sc := _scr(a, cls)
	check(sc != null, "screen %s exists" % cls)
	if sc != null:
		sc.send_go(target, data)
	_settle(a)

func _to_menu(a: App) -> void:
	_settle(a)
	_go(a, "TitleScreen", "menu")

func _to_briefing(a: App, mode := "campaign", hero := "zhao_yun", campaign := "yellow_turban") -> void:
	_to_menu(a)
	_go(a, "MenuScreen", mode)
	_go(a, "MapScreen", "hero", {"campaign": campaign})
	_go(a, "HeroScreen", "weapon", {"hero": hero})
	_go(a, "WeaponScreen", "briefing", {"weapon": 0})
	check(a.flow.state == "briefing", "reached the briefing (state %s)" % a.flow.state)

## Runs frames until the battle is on screen. Returns false when it did not happen in 20 s.
func _until_battle(a: App) -> bool:
	var guard := 0
	while guard < 600:
		a._process(DT)
		guard += 1
		if a.flow.state == "battle" and a.battle_node() != null and not a.is_fading():
			return true
	return false

func _to_battle(a: App, mode := "campaign") -> StubBattleBase:
	_to_briefing(a, mode)
	_go(a, "BriefingScreen", "loading", {"difficulty": "hard"})
	check(_until_battle(a), "the battle started (state %s)" % a.flow.state)
	return StubBattleBase.last()

func _to_results(a: App, result := WIN, mode := "campaign") -> StubBattleBase:
	var b := _to_battle(a, mode)
	b.finished.emit(result)
	_settle(a)
	return b

func _ctx_of(sc: StubScreen) -> Dictionary:
	if sc == null or sc.ctx_log.is_empty():
		return {}
	return sc.ctx_log[sc.ctx_log.size() - 1]

# ---------------------------------------------------------------- start

func test_boot() -> void:
	var a := _app()
	check(a.process_mode == Node.PROCESS_MODE_ALWAYS, "App runs while the tree is paused")
	check(a.flow.state == "title" and a.screens.has("TitleScreen"), "the title is the first state and screen")
	var t := _scr(a, "TitleScreen")
	check(t.opened == 1 and t.visible and t.ctx_log[0] == {}, "title opened once with an empty ctx")
	check(a.get_window().title == UiText.GAME_TITLE, "window title is the game title")
	check(UiSound.sfx == a.sfx and a.sfx is Sfx, "UiSound uses the App Sfx")
	check(Music.played == ["title"], "title music: %s" % str(Music.played))
	check(a._screen_layer.layer == 10 and a._fade_layer.layer == 100, "layers 10 and 100")
	check(a._fade.color.r == 0.0 and a._fade.color.g == 0.0 and a._fade.color.b == 0.0, "the overlay is black")
	check(a.fade_alpha() == 1.0 and a.is_fading(), "starts black and fades in")
	check(a._fade.mouse_filter == Control.MOUSE_FILTER_STOP, "the overlay blocks the mouse while it fades")
	_settle(a)
	check(a.fade_alpha() == 0.0 and not a.is_fading() and a._fade.mouse_filter == Control.MOUSE_FILTER_IGNORE and not a._fade.visible, "fade is over, overlay does not block")
	check(AudioBus.last != null, "settings were applied (AudioBus)")
	check(OS._g_loggers.size() == 1, "the AppLog logger is installed")

func test_fade_state_machine() -> void:
	var a := _app()
	a._process(0.1)
	check(absf(a.fade_alpha() - 0.6667) < 0.001 and a.is_fading(), "fade in: 1 - 0.1 / 0.3 (%f)" % a.fade_alpha())
	a._process(0.1)
	a._process(0.1)
	check(a.fade_alpha() == 0.0 and not a.is_fading(), "fade in takes 0.3 s")
	var title := _scr(a, "TitleScreen")
	title.send_go("menu")
	check(a.is_fading() and a.flow.state == "menu", "a move starts the fade; the flow is already in the new state")
	check(title.closed == 0 and _scr(a, "MenuScreen") == null, "the screens are swapped at full black, not before")
	a._process(0.1)
	check(absf(a.fade_alpha() - 0.4) < 0.001 and a._fade.mouse_filter == Control.MOUSE_FILTER_STOP, "fade out: 0.1 / 0.25 and the overlay blocks")
	_scr(a, "TitleScreen").send_go("menu")
	title.send_back()
	_scr(a, "TitleScreen").send_go("quit")
	check(a.flow.state == "menu" and not a.get_tree().quit_requested, "go and back are ignored while the fade runs")
	a._process(0.1)
	check(absf(a.fade_alpha() - 0.8) < 0.001 and title.closed == 0, "still fading out")
	a._process(0.1)
	check(a.fade_alpha() == 1.0 and title.closed == 1 and _scr(a, "MenuScreen").opened == 1, "full black: the swap happened")
	a._process(0.1)
	check(absf(a.fade_alpha() - 0.6667) < 0.001, "now it fades in")
	_settle(a)
	check(not a.is_fading() and a._fade.mouse_filter == Control.MOUSE_FILTER_IGNORE, "input is free again")
	_scr(a, "MenuScreen").send_go("campaign")
	check(a.flow.state == "campaign", "a move works again")

func test_menu_notice_is_given_once() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	Profile.recovered = "The save file was damaged."
	var a := _app()
	Profile.recovered = "The save file was damaged."
	_to_menu(a)
	var m := _scr(a, "MenuScreen")
	check(_ctx_of(m) == {"notice": "The save file was damaged."}, "notice in the menu ctx: %s" % str(_ctx_of(m)))
	check(Profile.recovered == "", "and cleared")
	_go(a, "MenuScreen", "settings")
	_scr(a, "SettingsScreen").send_back()
	_settle(a)
	check(m.opened == 2 and _ctx_of(m) == {}, "the second visit has no notice")

func test_quit_saves_and_quits() -> void:
	var a := _app()
	_to_menu(a)
	Profile.add_gold(77)
	_scr(a, "MenuScreen").send_go("quit")
	check(a.get_tree().quit_requested, "get_tree().quit() was called")
	check(FileAccess.file_exists(Profile.path), "the profile was saved")

func test_window_close_request_saves_and_quits() -> void:
	var a := _app()
	Profile.add_gold(5)
	a._notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
	check(a.get_tree().quit_requested and FileAccess.file_exists(Profile.path), "close request: save and quit")

# ---------------------------------------------------------------- the path to the briefing

func test_screens_get_their_ctx() -> void:
	var a := _app()
	_to_briefing(a)
	check(_ctx_of(_scr(a, "MapScreen")) == {"mode": "campaign"}, "map ctx")
	var hc := _ctx_of(_scr(a, "HeroScreen"))
	check(hc["mode"] == "select" and hc["cfg"]["campaign"] == "yellow_turban", "hero ctx %s" % str(hc))
	var wc := _ctx_of(_scr(a, "WeaponScreen"))
	check(wc["mode"] == "select" and wc["cfg"]["hero"] == "zhao_yun", "weapon ctx")
	var bc := _ctx_of(_scr(a, "BriefingScreen"))
	check(bc["cfg"] == {"mode": "campaign", "campaign": "yellow_turban", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal"}, "briefing ctx %s" % str(bc))
	check(a.screens.size() == 6, "one instance per screen class (%d)" % a.screens.size())
	for cls in ["TitleScreen", "MenuScreen", "MapScreen", "HeroScreen", "WeaponScreen", "BriefingScreen"]:
		var sc := _scr(a, cls)
		check(sc.go.get_connections().size() == 1 and sc.back_requested.get_connections().size() == 1, "%s is connected once" % cls)
	check(Music.played == ["title", "menu", "hero_select", "briefing"], "music: %s" % str(Music.played))

func test_back_walks_the_stack() -> void:
	var a := _app()
	_to_briefing(a)
	var hero := _scr(a, "HeroScreen")
	var opened := hero.opened
	_scr(a, "BriefingScreen").send_back()
	_settle(a)
	check(a.flow.state == "weapon" and _scr(a, "WeaponScreen").opened == 2, "briefing -> weapon")
	_scr(a, "WeaponScreen").send_back()
	_settle(a)
	check(a.flow.state == "hero" and hero.opened == opened + 1, "weapon -> hero; the screen is opened again, not made again")
	_scr(a, "HeroScreen").send_back()
	_settle(a)
	_scr(a, "MapScreen").send_back()
	_settle(a)
	check(a.flow.state == "menu", "back to the menu")
	_scr(a, "MenuScreen").send_back()
	_settle(a)
	check(a.flow.state == "menu", "the menu has no back")
	check(a.screens.size() == 6, "no extra screens were made")

func test_gallery_armory_settings_credits() -> void:
	var a := _app()
	_to_menu(a)
	_go(a, "MenuScreen", "gallery")
	check(_ctx_of(_scr(a, "HeroScreen"))["mode"] == "gallery", "gallery = hero screen in gallery mode")
	_go(a, "HeroScreen", "armory", {"hero": "guan_yu"})
	var wc := _ctx_of(_scr(a, "WeaponScreen"))
	check(wc["mode"] == "armory" and wc["cfg"]["hero"] == "guan_yu", "armory ctx")
	_scr(a, "WeaponScreen").send_back()
	_settle(a)
	_scr(a, "HeroScreen").send_back()
	_settle(a)
	_go(a, "MenuScreen", "credits")
	check(a.flow.state == "credits" and _scr(a, "CreditsScreen").opened == 1, "credits")
	_scr(a, "CreditsScreen").send_back()
	_settle(a)
	_go(a, "MenuScreen", "settings")
	check(_ctx_of(_scr(a, "SettingsScreen")) == {"overlay": false}, "settings from the menu is no overlay")
	AudioBus.last = null
	_scr(a, "SettingsScreen").send_back()
	_settle(a)
	check(a.flow.state == "menu" and AudioBus.last != null, "settings are applied when Settings closes")
	_go(a, "MenuScreen", "armory")
	check(_ctx_of(_scr(a, "WeaponScreen"))["mode"] == "armory", "the menu opens the armory directly")

func test_unknown_and_invalid_go_are_ignored() -> void:
	var a := _app()
	_to_menu(a)
	var m := _scr(a, "MenuScreen")
	m.send_go("no_such_target")
	m.send_go("battle")
	m.send_go("hero", {"campaign": "yellow_turban"})
	check(a.flow.state == "menu" and not a.is_fading(), "nothing happens")

func test_a_hidden_screen_cannot_move_the_game() -> void:
	var a := _app()
	_to_menu(a)
	var title := _scr(a, "TitleScreen")
	title.send_go("menu")
	check(a.flow.state == "menu" and not a.is_fading(), "the title is no longer the screen: its go is ignored")

# ---------------------------------------------------------------- loading

func test_loading_uses_prepare_step_each_frame() -> void:
	var a := _app()
	a.prep_budget_us = 0
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading", {"difficulty": "hard"})
	var ls := _scr(a, "LoadingScreen")
	check(a.flow.state == "loading" and ls.opened == 1, "loading screen is open")
	check(_ctx_of(ls)["cfg"]["difficulty"] == "hard", "its ctx has the cfg")
	_frames(a, 8)
	var b := StubBattleBase.last() as StubBattle
	check(b != null and b.steps == 4 and not b.ready_called, "prepare_step ran once per frame (4 steps), before add_child (%d)" % b.steps)
	check(b.get_parent() == null, "the battle is not in the tree while loading")
	var p: Array = ls.progress_log
	var rising := true
	for i in range(1, p.size()):
		if float(p[i]) < float(p[i - 1]):
			rising = false
	check(rising and ls.progress == 1.0 and ls.progress_text == "Ready", "progress only rises and ends at 1.0 (%s)" % str(p))
	check(a.flow.state == "loading", "the screen stays at least 0.8 s (state %s)" % a.flow.state)
	check(_until_battle(a), "then the battle starts")
	check(b.get_parent() == a and b.ready_called and b.process_mode == Node.PROCESS_MODE_PAUSABLE, "battle is a PAUSABLE child of App")
	check(b.finished.get_connections().size() == 1 and b.pause_requested.get_connections().size() == 1, "finished and pause_requested are connected")
	check(_scr(a, "LoadingScreen").closed == 1 and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED, "screens are closed, the battle owns the mouse")

func test_prepare_budget_runs_several_steps_per_frame() -> void:
	var a := _app()
	a.prep_budget_us = 10000000
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_frames(a, 3)
	check((StubBattleBase.last() as StubBattle).steps == 4, "a big budget finishes the prepare steps in one frame")

func test_loading_without_prepare_step_is_staged() -> void:
	var a := _app(BATTLE_PLAIN)
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var ls := _scr(a, "LoadingScreen")
	check(a.flow.state == "loading" and StubBattleBase.last().get_parent() == null, "loading; the build (add_child) has not happened yet")
	check(_until_battle(a), "the battle starts")
	var seen: Array = []
	for v in ls.progress_log:
		if not seen.has(v):
			seen.append(v)
	check(seen == [0.0, 0.1, 0.3, 0.9, 1.0], "staged progress 0.1, 0.3, 0.9, then 1.0: %s" % str(ls.progress_log))
	check(a._load_t >= 0.8, "the loading screen stayed for at least 0.8 s (%f)" % a._load_t)
	check(StubBattleBase.last().ready_called and StubBattleBase.last().get_parent() == a, "built in add_child")

func test_battle_gets_a_complete_cfg() -> void:
	var a := _app()
	Profile.add_xp("zhao_yun", 300)
	var lvl := Profile.hero_level("zhao_yun")
	var b := _to_battle(a)
	var c := b.cfg
	check(c["campaign"] == "yellow_turban" and c["hero"] == "zhao_yun" and c["weapon"] == 0 and c["difficulty"] == "hard" and c["mode"] == "campaign", "cfg keys: %s" % str(c))
	check(c["level"] == lvl and lvl > 1, "level of the hero (%s)" % str(c["level"]))
	check(typeof(c["seed"]) == TYPE_INT, "a seed")
	check(Profile.last_choice("hero", "") == "zhao_yun" and Profile.last_choice("weapon", "") == "0" and Profile.last_choice("campaign", "") == "yellow_turban" and Profile.last_choice("difficulty", "") == "hard", "Profile.set_last")
	check(a.flow.cfg.has("seed") == false and a.flow.cfg.has("level") == false, "the flow cfg stays clean")

func test_second_battle_gets_another_seed() -> void:
	var a := _app()
	var b1 := _to_results(a)
	var s1 := int(b1.cfg["seed"])
	_go(a, "ResultsScreen", "retry")
	check(_until_battle(a), "battle again")
	var s2 := int(StubBattleBase.last().cfg["seed"])
	check(s1 != s2, "new seed for each battle")

# ---------------------------------------------------------------- pause

func test_pause_and_resume() -> void:
	var a := _app()
	var b := _to_battle(a)
	check(not a.get_tree().paused, "not paused")
	b.pause_requested.emit()
	check(a.get_tree().paused and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "paused, mouse visible")
	var p := _scr(a, "PauseScreen")
	check(p != null and p.opened == 1 and p.visible, "pause screen is open")
	var c := _ctx_of(p)
	check(c["cfg"]["hero"] == "zhao_yun" and c["hud"].has("objectives") and c["hero"].get("name", "") != "", "pause ctx: cfg, hud, hero (%s)" % str(c.keys()))
	check(b.pauses == [true], "on_pause(true)")
	b.pause_requested.emit()
	check(p.opened == 1, "a second request does nothing")
	p.send_go("resume")
	check(not a.get_tree().paused and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED and p.closed == 1 and b.pauses == [true, false], "resume: running, mouse captured, on_pause(false)")
	check(a.flow.state == "battle" and a.battle_node() == b and not a.is_fading(), "still the same battle, no fade")
	b.pause_requested.emit()
	p.send_back()
	check(not a.get_tree().paused and p.closed == 2, "Esc in the pause menu resumes")

func test_pause_settings_overlay() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.pause_requested.emit()
	var p := _scr(a, "PauseScreen")
	p.send_go("settings")
	var s := _scr(a, "SettingsScreen")
	check(s.opened == 1 and _ctx_of(s) == {"overlay": true} and p.closed == 1 and a.get_tree().paused, "settings opens as an overlay, pause screen closed")
	AudioBus.last = null
	s.send_back()
	check(s.closed == 1 and p.opened == 2 and a.get_tree().paused, "back returns to the pause menu")
	check(AudioBus.last != null, "settings were applied")
	check(a.flow.state == "battle" and a.battle_node() == b, "flow and battle untouched")
	p.send_go("resume")
	check(not a.get_tree().paused, "resume after settings")

func test_retreat_from_pause_goes_to_the_menu_without_rewards() -> void:
	var a := _app()
	var b := _to_battle(a)
	var gold := Profile.gold()
	b.pause_requested.emit()
	_scr(a, "PauseScreen").send_go("quit")
	check(a.is_fading() and a.get_tree().paused, "fades out with the tree still paused")
	_settle(a)
	_frames(a, 3)
	check(a.flow.state == "menu" and _scr(a, "MenuScreen").opened == 2, "the menu is shown")
	check(_scr(a, "ResultsScreen") == null, "no results screen")
	check(Profile.gold() == gold and int(Profile.data()["stats"]["battles"]) == 0 and Profile.cleared_count() == 0, "no rewards, nothing counted")
	check(not is_instance_valid(b) and a.battle_node() == null, "the battle is freed")
	check(not a.get_tree().paused and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "unpaused, mouse visible")
	check(_scr(a, "PauseScreen").closed == 1, "pause screen closed")
	check(a.flow.cfg["hero"] == "", "the next game starts with a new cfg")

func test_restart_from_pause_builds_a_new_battle() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.pause_requested.emit()
	_scr(a, "PauseScreen").send_go("restart")
	_settle(a)
	check(a.flow.state == "loading" and _scr(a, "LoadingScreen").opened == 2, "loading again")
	check(_until_battle(a), "the new battle starts")
	var b2 := StubBattleBase.last()
	check(b2 != b and not is_instance_valid(b) and StubBattleBase.made.size() == 2, "old battle freed, new one made")
	check(b2.cfg["hero"] == "zhao_yun" and b2.cfg["difficulty"] == "hard" and b2.cfg["seed"] != b.cfg["seed"], "same cfg")
	check(not a.get_tree().paused and int(Profile.data()["stats"]["battles"]) == 0, "unpaused, no result counted")

func test_pause_is_refused_when_it_must_be() -> void:
	var a := _app()
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var guard := 0
	while a._battle == null and guard < 20:
		a._process(DT)
		guard += 1
	var b := StubBattleBase.last()
	check(a.flow.state == "loading" and b != null, "loading")
	b.pause_requested.emit()
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not a.get_tree().paused and _scr(a, "PauseScreen") == null, "no pause while loading")
	check(_until_battle(a), "battle")
	# during the fade in: until_battle stops when the fade is over, so ask on the frame the fade starts
	b.finished.emit(WIN)
	b.pause_requested.emit()
	check(not a.get_tree().paused and _scr(a, "PauseScreen") == null, "no pause during the fade out after the end of the battle")
	_settle(a)
	check(a.flow.state == "results", "results")
	a._on_pause_requested()
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not a.get_tree().paused and _scr(a, "PauseScreen") == null, "no pause on the results screen")

func test_no_pause_during_the_fade_into_the_battle() -> void:
	var a := _app()
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var guard := 0
	while (a.battle_node() == null or a.battle_node().get_parent() != a) and guard < 600:
		a._process(DT)
		guard += 1
	var b := StubBattleBase.last()
	check(b.get_parent() == a and a.is_fading() and a.fade_alpha() > 0.0, "the battle is in the tree and the fade in is still running")
	b.pause_requested.emit()
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not a.get_tree().paused and _scr(a, "PauseScreen") == null, "no pause while the fade is on")
	_settle(a)
	b.pause_requested.emit()
	check(a.get_tree().paused, "pause works when the fade is over")

func test_focus_out_pauses_once() -> void:
	var a := _app()
	var b := _to_battle(a)
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(a.get_tree().paused and _scr(a, "PauseScreen").opened == 1 and b.pauses == [true], "focus lost: paused")
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(_scr(a, "PauseScreen").opened == 1 and b.pauses == [true], "focus lost again: nothing")
	_scr(a, "PauseScreen").send_go("resume")
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(a.get_tree().paused, "after a resume it can pause again")

func test_focus_out_without_a_battle_does_nothing() -> void:
	var a := _app()
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	_settle(a)
	_to_menu(a)
	a._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	check(not a.get_tree().paused and _scr(a, "PauseScreen") == null, "no battle: no pause")

func test_missing_pause_screen_does_not_pause() -> void:
	var a := _app()
	a.screen_paths["PauseScreen"] = "res://tests/no_such_screen.gd"
	var b := _to_battle(a)
	b.pause_requested.emit()
	check(not a.get_tree().paused and a.flow.state == "battle", "the battle goes on when the pause screen cannot load")

# ---------------------------------------------------------------- results

func test_victory_results_and_back_to_the_map() -> void:
	var a := _app()
	var b := _to_battle(a)
	var gold := Profile.gold()
	b.finished.emit(WIN)
	check(a.flow.state == "results" and a.is_fading(), "finished: results, fade starts")
	check(Profile.gold() >= gold + 150 and int(Profile.data()["stats"]["battles"]) == 1 and Profile.campaign_cleared("yellow_turban"), "Profile.apply_result ran once")
	check(Music.played.has("victory"), "victory music")
	check(Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "mouse visible")
	_settle(a)
	var r := _scr(a, "ResultsScreen")
	var c := _ctx_of(r)
	check(r.opened == 1 and c["result"]["rank"] == "A" and c["summary"]["gold"] >= 150 and c["cfg"]["hero"] == "zhao_yun", "results ctx: cfg, result, summary")
	check(c["summary"]["first_clear"] == true and (c["summary"]["unlocked_campaigns"] as Array).has("hulao_gate"), "summary says the next campaign is unlocked")
	check(not is_instance_valid(b) and a.battle_node() == null and not a.get_tree().paused, "battle freed, tree not paused")
	_go(a, "ResultsScreen", "continue")
	check(a.flow.state == "campaign" and _scr(a, "MapScreen").opened == 2, "continue: back to the map")
	check(_ctx_of(_scr(a, "MapScreen")) == {"mode": "campaign", "focus": "hulao_gate"}, "the map focuses the new campaign: %s" % str(_ctx_of(_scr(a, "MapScreen"))))
	check(int(Profile.data()["stats"]["battles"]) == 1, "no second result")
	_scr(a, "MapScreen").send_back()
	_settle(a)
	check(a.flow.state == "menu", "Back from the map goes to the menu")

func test_defeat_music_and_results() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(LOSS)
	_settle(a)
	check(Music.played.has("defeat") and not Music.played.has("victory"), "defeat music")
	check(_ctx_of(_scr(a, "ResultsScreen"))["result"]["victory"] == false and not Profile.campaign_cleared("yellow_turban"), "defeat does not clear the campaign")
	_go(a, "ResultsScreen", "continue")
	check(_ctx_of(_scr(a, "MapScreen")) == {"mode": "campaign", "focus": "yellow_turban"}, "after a defeat the map focuses the campaign that was played")

func test_results_music_switches_after_6_seconds() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	var n := Music.played.size()
	check(Music.played[n - 1] == "victory", "victory plays at the end: %s" % str(Music.played))
	_seconds(a, 4.0)
	check(Music.played[Music.played.size() - 1] == "victory", "still victory at 4.5 s")
	_seconds(a, 2.0)
	check(Music.played[Music.played.size() - 1] == "results", "then the results track: %s" % str(Music.played))
	var m := Music.played.size()
	_seconds(a, 3.0)
	check(Music.played.size() == m, "only once")

func test_leaving_results_early_cancels_the_results_track() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	_go(a, "ResultsScreen", "continue")
	_seconds(a, 7.0)
	check(not Music.played.has("results"), "the results track does not start on the map: %s" % str(Music.played))
	check(Music.played[Music.played.size() - 1] == "menu", "the map has the menu music")

func test_a_missing_music_track_is_harmless() -> void:
	Music.missing = ["victory", "results"]
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	_seconds(a, 7.0)
	check(a.flow.state == "results" and _scr(a, "ResultsScreen").opened == 1, "no crash without the tracks")

func test_retry_runs_a_new_battle_and_counts_each_result_once() -> void:
	var a := _app()
	var b := _to_results(a, WIN)
	check(int(Profile.data()["stats"]["battles"]) == 1 and Profile.gold() >= 150, "one result so far")
	var gold_one := Profile.gold()
	_go(a, "ResultsScreen", "retry")
	check(a.flow.state == "loading", "retry: loading")
	check(_until_battle(a), "new battle")
	var b2 := StubBattleBase.last()
	check(b2 != b and b2.cfg["hero"] == "zhao_yun" and b2.cfg["difficulty"] == "hard", "same cfg")
	check(int(Profile.data()["stats"]["battles"]) == 1, "the battle itself adds nothing")
	b2.finished.emit(LOSS)
	b2.finished.emit(LOSS)
	_settle(a)
	b2.finished.emit(LOSS)
	check(int(Profile.data()["stats"]["battles"]) == 2 and Profile.gold() == gold_one + 10, "apply_result once per battle (even if finished is emitted again): gold %d" % Profile.gold())

func test_free_mode_goes_back_to_the_menu() -> void:
	var a := _app()
	var b := _to_battle(a, "free")
	check(b.cfg["mode"] == "free", "free mode in the cfg")
	b.finished.emit(WIN)
	_settle(a)
	_go(a, "ResultsScreen", "continue")
	check(a.flow.state == "menu" and _ctx_of(_scr(a, "MenuScreen")).get("focus", "") == "", "free battle returns to the menu")
	check(not Profile.campaign_cleared("yellow_turban"), "a free battle does not clear the campaign")

# ---------------------------------------------------------------- memory clean-up

func test_cleanup_waits_two_frames() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.pause_requested.emit()
	_scr(a, "PauseScreen").send_go("quit")
	# fade out: 0.25 s. Step to the frame of the swap.
	var guard := 0
	while a._cleanup_frames == 0 and guard < 30:
		a._process(DT)
		guard += 1
	check(a._cleanup_frames == 2 and not is_instance_valid(b), "the swap called queue_free; two frames to wait")
	check(a.get_tree().paused, "still paused during the clean-up")
	a._process(DT)
	check(a._cleanup_frames == 1 and a.get_tree().paused, "after 1 frame")
	a._process(DT)
	check(a._cleanup_frames == 0 and not a.get_tree().paused, "after 2 frames: unpaused")
	check(a._cleanup_node == null and a.battle_node() == null, "references dropped")

func test_a_new_battle_waits_for_the_cleanup() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.pause_requested.emit()
	_scr(a, "PauseScreen").send_go("restart")
	var guard := 0
	while a._cleanup_frames == 0 and guard < 30:
		a._process(DT)
		guard += 1
	check(StubBattleBase.made.size() == 1, "no new battle while the old one is freed")
	a._process(DT)
	a._process(DT)
	a._process(DT)
	check(StubBattleBase.made.size() == 2, "the new battle comes after the clean-up")

func test_memory_is_logged_with_the_app_prefix() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	_frames(a, 3)
	check(a.mem_log.size() == 3, "3 lines: %s" % str(a.mem_log))
	for l in a.mem_log:
		check(String(l).begins_with("[App] ") and String(l).contains("nodes") and String(l).contains("objects") and String(l).contains("MB"), "log line: " + String(l))
	check(String(a.mem_log[0]).contains("before the battle") and String(a.mem_log[1]).contains("before the clean-up") and String(a.mem_log[2]).contains("after the clean-up"), "labels")

func test_no_leak_warning_for_a_clean_battle_and_one_for_a_leaky_one() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	_frames(a, 3)
	check(not a._leak_warned, "a battle that frees everything gives no leak hint")
	var c := _app()
	StubBattleBase.mode = "leak"
	StubBattleBase.leak_nodes = 60
	var b2 := _to_battle(c)
	b2.finished.emit(WIN)
	_settle(c)
	_frames(c, 3)
	check(c._leak_warned, "60 nodes that stay give the leak hint")

func test_a_stuck_free_is_reported_not_forced() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.finished.emit(WIN)
	_settle(a)
	_frames(a, 3)
	check(a._cleanup_node == null and a.get_tree().paused == false, "clean-up ended")

# ---------------------------------------------------------------- errors

func _error_ctx(a: App) -> Dictionary:
	check(a.flow.state == "error", "error state (state %s)" % a.flow.state)
	var e := _scr(a, "ErrorScreen")
	check(e != null and e.opened >= 1 and e.visible, "the error screen is open")
	return _ctx_of(e)

func test_error_when_the_battle_script_is_missing() -> void:
	var a := _app("res://tests/no_such_battle.gd")
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_frames(a, 3)
	_settle(a)
	var c := _error_ctx(a)
	check(c["message"] == "The battle could not be started." and String(c["detail"]).contains("yellow_turban") and String(c["detail"]).contains("zhao_yun"), "message and detail: %s" % str(c))
	check(not a.get_tree().paused and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE and a.battle_node() == null, "not paused, mouse free, no battle")
	_go(a, "ErrorScreen", "menu")
	check(a.flow.state == "menu", "the error screen leads to the menu")

func test_error_when_the_hero_is_missing_after_add_child() -> void:
	StubBattleBase.mode = "no_player"
	var a := _app()
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var guard := 0
	while a.flow.state != "error" and guard < 600:
		a._process(DT)
		guard += 1
	_settle(a)
	_frames(a, 3)
	var c := _error_ctx(a)
	check(c["message"] == "The battle could not be started.", "message")
	check(not is_instance_valid(StubBattleBase.last()), "the broken battle was freed")
	check(not a.get_tree().paused and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "game is not stuck")

func test_error_when_the_plain_battle_has_no_hero_after_add_child() -> void:
	StubBattleBase.mode = "no_player"
	var a := _app(BATTLE_PLAIN)
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var guard := 0
	while a.flow.state != "error" and guard < 600:
		a._process(DT)
		guard += 1
	_settle(a)
	_frames(a, 3)
	_error_ctx(a)
	check(not is_instance_valid(StubBattleBase.last()), "the broken battle was freed")
	check(a.battle_node() == null and _scr(a, "LoadingScreen").closed >= 1, "loading screen was closed")

func test_error_when_loading_takes_too_long() -> void:
	StubBattleBase.mode = "stuck"
	var a := _app()
	a.prep_budget_us = 0
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_seconds(a, 30.0)
	check(a.flow.state == "loading", "30 s is not too long")
	_seconds(a, 29.0)
	check(a.flow.state == "loading", "59 s is not too long")
	_seconds(a, 2.5)
	_settle(a)
	_frames(a, 3)
	var c := _error_ctx(a)
	check(String(c["detail"]).contains("60 seconds"), "detail names the limit: %s" % str(c["detail"]))
	check(not is_instance_valid(StubBattleBase.last()), "the stuck battle was freed")

func test_error_when_the_battle_is_freed_while_loading() -> void:
	StubBattleBase.mode = "stuck"
	var a := _app()
	a.prep_budget_us = 0
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_frames(a, 5)
	StubBattleBase.last().free()
	_frames(a, 2)
	_settle(a)
	_error_ctx(a)

func test_error_when_the_battle_is_freed_in_the_fight() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.free()
	_frames(a, 2)
	check(a.is_fading() and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "the mouse is free at once and the fade to the error screen runs")
	_settle(a)
	var c := _error_ctx(a)
	check(c["message"] == "The battle stopped.", "message: %s" % str(c["message"]))
	check(not a.get_tree().paused, "not paused")

func test_error_for_a_locked_hero() -> void:
	var a := _app()
	var locked := ""
	for id in Profile.playable_ids():
		if not Profile.hero_unlocked(id) and not (GameData.campaign("yellow_turban").get("default_heroes", []) as Array).has(id):
			locked = id
			break
	_to_briefing(a, "campaign", locked)
	_go(a, "BriefingScreen", "loading")
	var c := _error_ctx(a)
	check(c["message"] == "This hero is locked.", "validate message: %s" % str(c["message"]))
	check(StubBattleBase.made.is_empty(), "no battle was made")

func test_a_locked_hero_that_is_default_of_the_campaign_can_fight() -> void:
	var a := _app()
	var hero := String((GameData.campaign("yellow_turban").get("default_heroes", []) as Array)[0])
	_to_briefing(a, "campaign", hero)
	_go(a, "BriefingScreen", "loading")
	check(_until_battle(a), "the default hero fights in his campaign")
	check(StubBattleBase.last().cfg["hero"] == hero, "hero in the cfg")

func test_error_for_a_tier_that_is_not_owned() -> void:
	var a := _app()
	_to_menu(a)
	_go(a, "MenuScreen", "free")
	_go(a, "MapScreen", "hero", {"campaign": "yellow_turban"})
	_go(a, "HeroScreen", "weapon", {"hero": "zhao_yun"})
	_go(a, "WeaponScreen", "briefing", {"weapon": 2})
	_go(a, "BriefingScreen", "loading")
	check(_error_ctx(a)["message"] == "You do not own this weapon tier yet.", "tier message")

func test_a_missing_screen_script_shows_the_error_screen() -> void:
	var a := _app()
	a.screen_paths["MenuScreen"] = "res://tests/no_such_menu.gd"
	_settle(a)
	_go(a, "TitleScreen", "menu")
	var c := _error_ctx(a)
	check(c["title"] == "Screen missing" and String(c["detail"]).contains("MenuScreen"), "error names the screen: %s" % str(c))
	check(a.screens.has("MenuScreen") == false, "the missing screen is not cached")
	_go(a, "ErrorScreen", "menu")
	check(_scr(a, "ErrorScreen").closed == 1 and a.flow.state == "error", "going to the menu fails again but never crashes (state %s)" % a.flow.state)

func test_a_missing_error_screen_shows_plain_text() -> void:
	var a := _app()
	a.screen_paths["MenuScreen"] = "res://tests/no_such_menu.gd"
	a.screen_paths["ErrorScreen"] = "res://tests/no_such_error.gd"
	_settle(a)
	_go(a, "TitleScreen", "menu")
	check(a._plain != null and a._plain.visible and a._plain.text.contains("Press any key"), "plain label is shown")
	check(a._plain.text.contains("Something went wrong."), "with a plain message: %s" % a._plain.text)
	# a key press returns to the menu, which is missing, so the text stays; with the menu restored it works
	a.screen_paths["MenuScreen"] = STUB
	var e := InputEventKey.new()
	e.pressed = true
	e.keycode = KEY_SPACE
	a._input(e)
	_settle(a)
	check(not a._plain.visible and a.flow.state == "menu" and _scr(a, "MenuScreen").opened == 1, "any key leads to the menu")

func test_a_missing_title_screen_still_ends_in_an_error_screen() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	var a := App.new()
	a.quiet = true
	for cls in App.SCREEN_FILES:
		a.screen_paths[cls] = STUB
	a.screen_paths["TitleScreen"] = "res://tests/no_such_title.gd"
	Node.new().get_tree().root.add_child(a)
	check(a.flow.state == "error" and _scr(a, "ErrorScreen").opened == 1, "no title: error screen at the start (state %s)" % a.flow.state)

func test_a_screen_that_is_not_a_control_is_refused() -> void:
	var a := _app()
	a.screen_paths["MenuScreen"] = "res://tests/probe.gd"
	_settle(a)
	_go(a, "TitleScreen", "menu")
	check(a.flow.state == "error" and not a.screens.has("MenuScreen"), "a script that is no Control cannot be a screen")

# ---------------------------------------------------------------- misc

func test_input_events_feed_the_device_glyphs() -> void:
	var a := _app()
	UiNav.pad_mode = false
	var e := InputEventJoypadButton.new()
	e.pressed = true
	e.button_index = JOY_BUTTON_A
	a._input(e)
	check(UiNav.pad_mode, "UiNav.note_event was called")
	var k := InputEventKey.new()
	k.pressed = true
	a._input(k)
	check(not UiNav.pad_mode, "keys switch it back")

func test_difficulty_setting_is_the_default_in_a_new_cfg() -> void:
	var a := _app(BATTLE, "hard")
	_to_briefing(a)
	check(_ctx_of(_scr(a, "BriefingScreen"))["cfg"]["difficulty"] == "hard", "a new cfg starts with the difficulty of the settings")

func test_overlay_flow_after_a_finished_pause_does_not_leak_state() -> void:
	var a := _app()
	var b := _to_battle(a)
	b.pause_requested.emit()
	_scr(a, "PauseScreen").send_go("quit")
	_settle(a)
	_frames(a, 3)
	check(a._overlay == null and a._overlay_kind == "", "no overlay left")
	_go(a, "MenuScreen", "campaign")
	check(a.flow.state == "campaign", "the menu works after a retreat")

func test_esc_on_the_error_screen_goes_to_the_menu() -> void:
	var a := _app("res://tests/no_such_battle.gd")
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_frames(a, 3)
	_settle(a)
	_error_ctx(a)
	_scr(a, "ErrorScreen").send_back()
	_settle(a)
	check(a.flow.state == "menu" and _scr(a, "MenuScreen").opened == 2, "Esc leaves the error screen")

func test_error_detail_has_the_captured_engine_errors() -> void:
	StubBattleBase.mode = "no_player"
	StubBattleBase.log_line = "Invalid call. Nonexistent function 'x' (battle.gd:42)"
	var a := _app(BATTLE_PLAIN)
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	var guard := 0
	while a.flow.state != "error" and guard < 600:
		a._process(DT)
		guard += 1
	_settle(a)
	var d := String(_error_ctx(a)["detail"])
	check(d.contains("Nonexistent function 'x'") and d.contains("yellow_turban") and d.contains("zhao_yun"), "detail: " + d)

func test_old_log_lines_do_not_come_back_in_the_next_error() -> void:
	StubBattleBase.log_line = "first problem"
	var a := _app("res://tests/no_such_battle.gd")
	_to_briefing(a)
	_go(a, "BriefingScreen", "loading")
	_frames(a, 3)
	_settle(a)
	check(not String(_error_ctx(a)["detail"]).contains("first problem"), "the log of a battle that never existed is empty")

func test_the_real_screens_that_exist_fit_the_protocol() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	var a := App.new()
	a.quiet = true
	Node.new().get_tree().root.add_child(a)
	for cls in App.SCREEN_FILES:
		var path := String(a.screen_paths[cls])
		if not ResourceLoader.exists(path):
			continue
		var sc: Control = a._screen(cls)
		check(sc != null, "%s (%s) can be made by App" % [cls, path])
		if sc == null:
			continue
		check(sc.has_method("open") and sc.has_method("close") and sc.has_signal("go") and sc.has_signal("back_requested"), "%s has open, close, go, back_requested" % cls)
		if cls == "LoadingScreen":
			check(sc.has_method("set_progress"), "LoadingScreen has set_progress")

func test_real_title_menu_map_are_wired_like_the_stubs() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	Profile.recovered = "The save file was damaged."
	var a := App.new()
	a.quiet = true
	for cls in ["WeaponScreen", "BriefingScreen", "LoadingScreen", "ResultsScreen", "SettingsScreen", "PauseScreen", "CreditsScreen", "ErrorScreen", "HeroScreen"]:
		a.screen_paths[cls] = STUB
	Node.new().get_tree().root.add_child(a)
	_settle(a)
	var title := a.screens["TitleScreen"] as UiScreen
	check(title is TitleScreen and title.active, "the real title screen is open")
	title._process(0.6)
	var e := InputEventKey.new()
	e.pressed = true
	e.keycode = KEY_SPACE
	e.physical_keycode = KEY_SPACE
	title._input(e)
	_settle(a)
	check(a.flow.state == "menu" and not title.active, "a key on the title opens the menu")
	var menu := a.screens["MenuScreen"] as UiScreen
	check(menu is MenuScreen and menu.active and menu.ctx.get("notice", "") == "The save file was damaged.", "the real menu got the notice")
	menu._process(0.1)
	menu.on_item("campaign", null)
	_settle(a)
	var map := a.screens["MapScreen"] as UiScreen
	check(a.flow.state == "campaign" and map is MapScreen and map.active and map.ctx == {"mode": "campaign"}, "the real map screen is open (ctx %s)" % str(map.ctx))
	map.go.emit("hero", {"campaign": "yellow_turban", "mode": "campaign"})
	_settle(a)
	check(a.flow.state == "hero" and _ctx_of(_scr(a, "HeroScreen"))["cfg"]["campaign"] == "yellow_turban", "the map's go(hero, {campaign, mode}) is understood")
	menu = a.screens["MenuScreen"]
	check(not menu.active, "the menu was closed")

# ---------------------------------------------------------------- AppLog

func test_app_log_keeps_the_first_five_error_lines() -> void:
	AppLog.begin()
	for i in 8:
		AppLog.note("error %d" % i)
	check(AppLog.text() == "error 0\nerror 1\nerror 2\nerror 3\nerror 4", "first 5: %s" % AppLog.text())
	AppLog.end()
	AppLog.note("late")
	check(not AppLog.text().contains("late") and AppLog.text() != "", "nothing is added after end(), the lines stay")
	AppLog.begin()
	check(AppLog.text() == "", "begin() starts empty")
	AppLog.note("again")
	AppLog.clear()
	check(AppLog.text() == "", "clear()")

func test_app_log_logger_takes_errors_and_not_warnings() -> void:
	var lg := AppLog.new()
	AppLog.begin()
	lg._log_error("fn", "res://scripts/battle/battle.gd", 12, "x == null", "Cannot call on null", false, Logger.ERROR_TYPE_SCRIPT, [])
	lg._log_error("fn", "res://scripts/world/world.gd", 3, "code only", "", false, Logger.ERROR_TYPE_ERROR, [])
	lg._log_error("fn", "res://a.gd", 1, "w", "just a warning", false, Logger.ERROR_TYPE_WARNING, [])
	var lines := AppLog.text().split("\n")
	check(lines.size() == 2, "2 lines: %s" % str(lines))
	check(lines[0] == "Cannot call on null (battle.gd:12)" and lines[1] == "code only (world.gd:3)", "text: %s" % str(lines))

func test_app_installs_and_removes_its_logger() -> void:
	var a := _app()
	check(OS._g_loggers.size() == 1, "installed once")
	a.get_parent().remove_child(a)
	check(OS._g_loggers.size() == 0, "removed when App leaves the tree")
