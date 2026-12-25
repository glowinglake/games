class_name App
extends Node
## The shell of the game: main.tscn -> App. It owns the screens, the fades, the Battle and its clean-up, the pause menu and the window.
## The rules of the flow (which screen follows which, the battle config) are in Flow (flow.gd), which has no nodes and is tested alone.
##
## How App maps ids to screens
## ---------------------------
## 1. Flow.state is one of: title menu campaign free gallery armory howto hero weapon briefing loading battle results settings credits error.
## 2. Flow.screen_for(state) gives the class name of the screen (campaign and free share MapScreen, gallery and hero share HeroScreen,
##    armory and weapon share WeaponScreen, battle has no screen). PauseScreen is an overlay of App on top of the battle, no state.
## 3. screen_paths maps each class name to its script file (scripts/ui/screens/<name>_screen.gd). App loads the file with load() when the
##    screen is needed for the first time, makes ONE instance, adds it to the screen layer, connects `go` and `back_requested` once, and
##    keeps it. A screen is not named in this file as a class on purpose: if a teammate's script is missing or broken, the rest of the game
##    still starts and the player sees the ErrorScreen (or, if that is missing too, a plain text) and never a black window.
## 4. A move is: screen emits go(target, data) -> flow.go(target, data) -> fade out (0.25 s) -> swap (close the old screen, open the screen
##    of the new state with flow.screen_ctx()) -> fade in (0.3 s). While the fade runs, input of the screens is ignored.
## 5. The battle: briefing -> loading (App builds Battle in prepare_step() slices) -> fade -> add_child(battle) -> battle runs.
##    finished(result) -> Profile.apply_result -> results. Pause is a tree pause with PauseScreen on top. The Battle node is PAUSABLE,
##    App and all screens are ALWAYS. After a battle App frees the node, waits 2 frames, and checks the node count (leak hint).
## The battle script is loaded the same way (battle_path), for the same reason.

const FADE_OUT := 0.25
const FADE_IN := 0.3
const LOADING_MIN := 0.8
const LOADING_MAX := 60.0
const RESULTS_MUSIC_DELAY := 6.0
const LEAK_NODES := 40
const WARM_MAX := 6.0
const SCREEN_DIR := "res://scripts/ui/screens/"
const BATTLE_SCRIPT := "res://scripts/battle/battle.gd"
const SCREEN_FILES := {
	"TitleScreen": "title_screen.gd", "MenuScreen": "menu_screen.gd", "MapScreen": "map_screen.gd", "HeroScreen": "hero_screen.gd",
	"WeaponScreen": "weapon_screen.gd", "BriefingScreen": "briefing_screen.gd", "LoadingScreen": "loading_screen.gd",
	"ResultsScreen": "results_screen.gd", "SettingsScreen": "settings_screen.gd", "PauseScreen": "pause_screen.gd",
	"CreditsScreen": "credits_screen.gd", "ErrorScreen": "error_screen.gd", "HowToScreen": "howto_screen.gd",
}

# fade phases
const PH_NONE := 0
const PH_OUT := 1
const PH_IN := 2
# loading stages
const LS_IDLE := 0
const LS_START := 1
const LS_PREP := 2
const LS_HOLD := 3

## class name -> script path. Tests change it.
var screen_paths: Dictionary = {}
var battle_path := BATTLE_SCRIPT
var flow := Flow.new()
var sfx: Node = null
## class name -> the one instance of that screen
var screens: Dictionary = {}
## Microseconds of prepare_step() work per frame while loading.
var prep_budget_us := 10000
## true: no print (tests). The lines of the memory log are kept in mem_log either way.
var quiet := false
var mem_log: Array[String] = []

var _screen_layer: CanvasLayer = null
var _fade_layer: CanvasLayer = null
var _fade: ColorRect = null
var _plain: Label = null
var _shown: Control = null
var _overlay: Control = null
var _overlay_kind := ""
var _phase := PH_NONE
var _alpha := 0.0
var _in_swap := false
var _battle: Node = null
## true from the moment App made the Battle until it is freed. A freed node may compare equal to null, so this flag tells "gone" from "never made".
var _battle_alive := false
var _ending := false
var _load_stage := LS_IDLE
var _load_t := 0.0
var _load_p := 0.0
var _cleanup_frames := 0
var _cleanup_node: Node = null
var _mem_before: Dictionary = {}
var _leak_warned := false
## Hold the black cover after the Battle was added until its warm-up frames are drawn (Battle.warm_done), at most WARM_MAX seconds.
var _warm_hold := false
var _warm_t := 0.0
## Test options from the command line after "--" (see _parse_test_opts): screen hero campaign difficulty weapon bot immortal shots every seconds.
var test_opts: Dictionary = {}
var _test_t := 0.0
var _test_shot_t := 0.0
var _test_shots := 0
var _music_id := ""
var _music_timer := -1.0
var _result: Dictionary = {}
var _summary: Dictionary = {}
var _map_focus := ""

func _init() -> void:
	for cls in SCREEN_FILES:
		screen_paths[cls] = SCREEN_DIR + String(SCREEN_FILES[cls])

# ---------------------------------------------------------------- start

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	Controls.setup()
	Profile.ensure()
	Controls.load_bindings(Profile.setting("bindings"))
	Profile.apply_settings(get_viewport())
	get_window().title = UiText.GAME_TITLE
	flow.default_difficulty = String(Profile.setting("difficulty"))
	flow.cfg = flow.new_cfg("campaign")
	AppLog.install()
	sfx = Sfx.new()
	add_child(sfx)
	UiSound.sfx = sfx
	Music.shared(get_tree())
	# The volumes again, now that the audio nodes exist.
	_apply_settings()
	_screen_layer = CanvasLayer.new()
	_screen_layer.layer = 10
	add_child(_screen_layer)
	_fade_layer = CanvasLayer.new()
	_fade_layer.layer = 100
	add_child(_fade_layer)
	_fade = ColorRect.new()
	_fade.color = Color(0.0, 0.0, 0.0, 1.0)
	_fade_layer.add_child(_fade)
	_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_parse_test_opts()
	_apply_test_opts()
	# The first screen comes up from black.
	_alpha = 1.0
	_do_swap()
	_phase = PH_IN
	_apply_fade()

func _exit_tree() -> void:
	if _battle != null and is_instance_valid(_battle) and _battle.has_method("drain_prewarm"):
		_battle.call("drain_prewarm")
	AppLog.uninstall()

# ---------------------------------------------------------------- frame

func _process(dt: float) -> void:
	# The clean-up counts first: a Battle that is freed in this frame's swap is checked 2 frames later.
	_tick_cleanup()
	_tick_fade(dt)
	_tick_test(dt)
	_watch_battle()
	_tick_loading(dt)
	_tick_music(dt)

func is_fading() -> bool:
	return _phase != PH_NONE

func fade_alpha() -> float:
	return _alpha

func battle_node() -> Node:
	return _battle if (_battle != null and is_instance_valid(_battle)) else null

# ---------------------------------------------------------------- fade and swap

func _tick_fade(dt: float) -> void:
	if _phase == PH_OUT:
		_alpha = minf(1.0, _alpha + dt / FADE_OUT)
		if _alpha >= 1.0:
			_do_swap()
			_phase = PH_IN
	elif _phase == PH_IN:
		if _warm_hold:
			_warm_t += dt
			var b := battle_node()
			if b == null or bool(b.get("warm_done")) or _warm_t >= WARM_MAX:
				_warm_hold = false
				_log("warm_done in %.2fs (battle_warm=%s)" % [_warm_t, str(b != null and bool(b.get("warm_done")))])
			else:
				_apply_fade()
				return
		_alpha = maxf(0.0, _alpha - dt / FADE_IN)
		if _alpha <= 0.0:
			_phase = PH_NONE
	_apply_fade()

func _apply_fade() -> void:
	if _fade == null:
		return
	_fade.color = Color(0.0, 0.0, 0.0, _alpha)
	_fade.visible = _alpha > 0.001 or _phase != PH_NONE
	_fade.mouse_filter = Control.MOUSE_FILTER_STOP if _phase != PH_NONE else Control.MOUSE_FILTER_IGNORE

## Starts the fade to black. At full black _do_swap() shows what flow.state asks for.
func _request_swap() -> void:
	if _in_swap:
		return
	_phase = PH_OUT

## At full black: leave the old state and show the new one.
func _do_swap() -> void:
	_in_swap = true
	if flow.state == "battle":
		_enter_battle()
	if flow.state != "battle":
		if _battle != null:
			_begin_cleanup()
		_show_state_screen()
		_play_state_music()
		if flow.state == "loading":
			_load_stage = LS_START
			_load_t = 0.0
			_load_p = 0.0
	_in_swap = false

# ---------------------------------------------------------------- screens

## Makes a screen object from a script path. Returns null when the script is missing or has errors.
func _instantiate(path: String) -> Object:
	if path == "" or not ResourceLoader.exists(path):
		return null
	var script := load(path) as GDScript
	if script == null or not script.can_instantiate():
		return null
	return script.new()

## The one instance of a screen class, made on first use. null when the script is missing or is not a Control.
func _screen(cls: String) -> Control:
	if screens.has(cls):
		var cached: Variant = screens[cls]
		if is_instance_valid(cached):
			return cached as Control
		screens.erase(cls)
	var inst := _instantiate(String(screen_paths.get(cls, "")))
	if not (inst is Control):
		if inst is Node:
			(inst as Node).queue_free()
		return null
	var sc := inst as Control
	sc.name = cls
	sc.visible = false
	_screen_layer.add_child(sc)
	if sc.has_signal("go"):
		sc.connect("go", _on_screen_go.bind(sc))
	if sc.has_signal("back_requested"):
		sc.connect("back_requested", _on_screen_back.bind(sc))
	screens[cls] = sc
	return sc

func _open_screen(sc: Control, ctx: Dictionary) -> void:
	sc.visible = true
	if sc.has_method("open"):
		sc.call("open", ctx)

func _close_screen(sc: Control) -> void:
	if sc == null or not is_instance_valid(sc):
		return
	if sc.has_method("close"):
		sc.call("close")
	sc.visible = false

func _close_shown() -> void:
	_close_screen(_shown)
	_shown = null

func _show_state_screen() -> void:
	_close_shown()
	_hide_plain()
	var cls := Flow.screen_for(flow.state)
	if cls == "":
		return
	var sc := _screen(cls)
	if sc == null:
		_screen_missing(cls)
		return
	_shown = sc
	_open_screen(sc, _ctx_for_state())
	if flow.state == "loading":
		_set_progress(0.0, "")

## ctx of the screen of the current state. Flow gives the base, App adds what only App knows.
func _ctx_for_state() -> Dictionary:
	var c := flow.screen_ctx()
	if flow.state == "menu" and Profile.recovered != "":
		c["notice"] = Profile.recovered
		Profile.recovered = ""
	elif flow.state == "campaign" or flow.state == "free":
		if _map_focus != "":
			c["focus"] = _map_focus
			_map_focus = ""
	elif flow.state == "results":
		c = {"cfg": flow.cfg.duplicate(), "result": _result, "summary": _summary}
	return c

## The script of a screen is missing or broken: show the error screen, or a plain text when that is the one that is missing.
func _screen_missing(cls: String) -> void:
	var path := String(screen_paths.get(cls, ""))
	push_warning("App: screen %s could not be loaded (%s)" % [cls, path])
	if cls == "ErrorScreen":
		_show_plain("Something went wrong.\nThe error screen is missing.\nScreen: %s" % flow.state)
		return
	flow.go("error", {"title": "Screen missing", "message": "A screen of the game could not be loaded.", "detail": "%s\n%s" % [cls, path]})
	_show_state_screen()
	_play_state_music()

func _show_plain(text: String) -> void:
	if _plain == null:
		_plain = Label.new()
		_screen_layer.add_child(_plain)
		_plain.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_plain.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_plain.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_plain.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_plain.add_theme_font_size_override("font_size", 32)
	_plain.text = text + "\n\nPress any key."
	_plain.visible = true

func _hide_plain() -> void:
	if _plain != null:
		_plain.visible = false

func _set_progress(p: float, text: String) -> void:
	if _shown != null and is_instance_valid(_shown) and _shown.has_method("set_progress"):
		_shown.call("set_progress", p, text)

# ---------------------------------------------------------------- signals of the screens

func _on_screen_go(target: String, data: Dictionary, sender: Control) -> void:
	if _phase != PH_NONE:
		return
	if _overlay_kind != "":
		if sender == _overlay:
			_overlay_go(target)
		return
	if sender != _shown:
		return
	var was := flow.state
	var res := flow.go(target, data)
	if res == "":
		return
	if res == "quit":
		_quit()
		return
	if was == "results":
		_after_results_move(res)
	if res == "loading":
		var msg := flow.validate()
		if msg != "":
			_fail(msg, _detail("The battle config is not valid."))
			return
	_request_swap()

func _on_screen_back(sender: Control) -> void:
	if _phase != PH_NONE:
		return
	if _overlay_kind != "":
		if sender == _overlay:
			_overlay_back()
		return
	if sender != _shown:
		return
	if flow.state == "error":
		# Esc on the error screen does what its button does
		if flow.go("menu") != "":
			_request_swap()
		return
	var was := flow.state
	if flow.back() == "":
		return
	if was == "settings":
		_apply_settings()
	_request_swap()

## Leaving the results: the map looks at the campaign that was just unlocked, and the old result is dropped.
func _after_results_move(res: String) -> void:
	if res == "campaign":
		var unlocked: Array = _summary.get("unlocked_campaigns", [])
		_map_focus = String(unlocked[0]) if unlocked.size() > 0 else String(flow.cfg.get("campaign", ""))
	_result = {}
	_summary = {}

func _apply_settings() -> void:
	Profile.apply_settings(get_viewport())

func _quit() -> void:
	Profile.save()
	get_tree().quit()

func _cfg_detail() -> String:
	return "campaign: %s, hero: %s" % [String(flow.cfg.get("campaign", "")), String(flow.cfg.get("hero", ""))]

## Detail text of the error screen: what happened, which battle, and the first errors of the engine log (AppLog).
func _detail(what: String) -> String:
	var parts: Array[String] = [what, _cfg_detail()]
	var log_text := AppLog.text()
	if log_text != "":
		parts.append(log_text)
	return "\n".join(parts)

# ---------------------------------------------------------------- music

func _play_music(id: String) -> void:
	if id == "" or id == _music_id:
		return
	_music_id = id
	var m := Music.shared(get_tree())
	if m != null:
		m.play_track(id)

## Music of the new state. The battle plays its own track. At the results, victory or defeat plays first (see _on_finished and _tick_music).
func _play_state_music() -> void:
	if flow.state == "results":
		return
	_music_timer = -1.0
	if flow.state == "battle":
		return
	_play_music(Flow.music_for(flow.state))

func _tick_music(dt: float) -> void:
	if _music_timer < 0.0:
		return
	_music_timer -= dt
	if _music_timer <= 0.0:
		_music_timer = -1.0
		if flow.state == "results":
			_play_music(Flow.music_for("results"))

# ---------------------------------------------------------------- loading the battle

func _tick_loading(dt: float) -> void:
	if _load_stage == LS_IDLE or flow.state != "loading" or _phase == PH_OUT or _cleanup_frames > 0:
		return
	if _load_stage != LS_START:
		_load_t += dt
		if _load_t > LOADING_MAX:
			_fail("The battle could not be started.", _detail("Loading took more than %d seconds." % int(LOADING_MAX)))
			return
	if _load_stage == LS_START:
		_load_start()
	elif _load_stage == LS_PREP:
		_load_prepare()
	elif _load_stage == LS_HOLD:
		if _load_t >= LOADING_MIN:
			_load_finish()

func _load_start() -> void:
	AppLog.begin()
	_mem_before = _mem_snapshot()
	_log_mem("before the battle", _mem_before)
	var msg := flow.validate()
	if msg != "":
		_fail(msg, _detail("The battle config is not valid."))
		return
	_log("loading %s" % _cfg_detail())
	var cfg := flow.cfg.duplicate()
	var hero := String(cfg["hero"])
	cfg["level"] = Profile.hero_level(hero)
	cfg["seed"] = randi()
	Profile.set_last("hero", hero)
	Profile.set_last("weapon", str(int(cfg["weapon"])))
	Profile.set_last("campaign", String(cfg["campaign"]))
	Profile.set_last("difficulty", String(cfg["difficulty"]))
	var inst := _instantiate(battle_path)
	if not (inst is Node):
		_fail("The battle could not be started.", _detail("The battle script is missing or has errors: %s" % battle_path))
		return
	_battle = inst as Node
	_battle_alive = true
	# App is ALWAYS, so the Battle must say PAUSABLE itself, else the tree pause would not stop it.
	_battle.process_mode = Node.PROCESS_MODE_PAUSABLE
	if _battle.has_method("setup"):
		_battle.call("setup", cfg)
	_load_p = 0.1
	_load_stage = LS_PREP
	_set_progress(_load_p, "Reading the map data")

## Without prepare_step() the whole build happens in add_child(), so the bar is only staged: 0.1 data, 0.3 setup, 0.9 build.
func _load_prepare() -> void:
	if _battle == null or not is_instance_valid(_battle):
		return
	if _battle.has_method("prepare_step"):
		var t0 := Time.get_ticks_usec()
		var p := _load_p
		while true:
			p = clampf(float(_battle.call("prepare_step")), 0.0, 1.0)
			if p >= 1.0 or Time.get_ticks_usec() - t0 >= prep_budget_us or not is_instance_valid(_battle):
				break
		_load_p = maxf(_load_p, p)
		if _load_p >= 1.0:
			_load_stage = LS_HOLD
	else:
		_load_p = maxf(_load_p, 0.1 if _load_t < 0.25 else (0.3 if _load_t < 0.5 else 0.9))
		if _load_t >= LOADING_MIN:
			_load_p = 1.0
			_load_stage = LS_HOLD
	_set_progress(_load_p, _load_text(_load_p))

func _load_text(p: float) -> String:
	if p >= 1.0:
		return "Ready"
	if p < 0.25:
		return "Reading the map data"
	if p < 0.6:
		return "Building the world"
	return "Placing the troops"

func _load_finish() -> void:
	if _battle == null or not is_instance_valid(_battle):
		return
	if _battle.has_method("prepare_step") and _battle.get("player") == null:
		_fail("The battle could not be started.", _detail("The hero could not be placed."))
		return
	_set_progress(1.0, "Ready")
	_log("prepared in %.2fs" % _load_t)
	_load_stage = LS_IDLE
	if flow.go("battle") == "":
		_fail("The battle could not be started.", _detail("Flow refused the move to the battle."))
		return
	_request_swap()

## The Battle must stay alive from loading until the end. A freed node means a crash inside it.
func _watch_battle() -> void:
	if not _battle_alive or is_instance_valid(_battle):
		return
	_battle_alive = false
	_battle = null
	if _cleanup_frames > 0:
		return
	if flow.state == "loading" and _load_stage != LS_IDLE:
		_load_stage = LS_IDLE
		_fail("The battle could not be started.", _detail("The battle was freed while it loaded."))
	elif flow.state == "battle" and not _ending:
		_fail("The battle stopped.", _detail("The battle was freed while it ran."))

## At full black, the state is "battle": put the Battle in the tree. When that fails the flow is in the error state afterwards.
func _enter_battle() -> void:
	if _battle == null or not is_instance_valid(_battle):
		_set_error("The battle could not be started.", _detail("The battle is gone."))
		return
	_close_shown()
	if _battle.has_signal("finished"):
		_battle.connect("finished", _on_finished)
	if _battle.has_signal("pause_requested"):
		_battle.connect("pause_requested", _on_pause_requested)
	add_child(_battle)
	if not is_instance_valid(_battle) or _battle.get("player") == null:
		_set_error("The battle could not be started.", _detail("The hero could not be placed."))
		return
	AppLog.end()
	var warm: Variant = _battle.get("warm_done")
	_warm_hold = warm != null and not bool(warm)
	_warm_t = 0.0
	_log("entered battle (warm_hold=%s)" % str(_warm_hold))
	_ending = false
	_music_id = ""
	_music_timer = -1.0

# ---------------------------------------------------------------- errors

## Puts the flow into the error state (the screen comes with the next swap).
func _set_error(message: String, detail := "") -> void:
	_load_stage = LS_IDLE
	_log("error: %s | %s" % [message, detail.replace("\n", " / ")])
	flow.go("error", {"title": "Battle error", "message": message, "detail": detail})

## Shows the error screen after a fade. Safe to call from every state.
func _fail(message: String, detail := "") -> void:
	if _battle != null and is_instance_valid(_battle) and _battle.is_inside_tree():
		get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_close_overlay()
	_set_error(message, detail)
	_request_swap()

# ---------------------------------------------------------------- pause

func _can_pause() -> bool:
	return flow.state == "battle" and _battle != null and is_instance_valid(_battle) and _phase == PH_NONE and not _ending \
		and _overlay_kind == "" and not get_tree().paused

func _on_pause_requested() -> void:
	if not _can_pause():
		return
	var sc := _screen("PauseScreen")
	if sc == null:
		push_warning("App: the pause screen could not be loaded; the battle goes on.")
		return
	get_tree().paused = true
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if _battle.has_method("on_pause"):
		_battle.call("on_pause", true)
	_open_pause_screen(sc)

func _open_pause_screen(sc: Control) -> void:
	var hud := {}
	var dir: Variant = _battle.get("director")
	if dir != null and (dir as Object).has_method("hud_state"):
		var state: Variant = (dir as Object).call("hud_state")
		if typeof(state) == TYPE_DICTIONARY:
			hud = state
	var hero := GameData.hero(String(flow.cfg.get("hero", "")))
	_overlay = sc
	_overlay_kind = "pause"
	_open_screen(sc, {"cfg": flow.cfg.duplicate(), "hud": hud, "hero": hero})

func _close_overlay() -> void:
	_close_screen(_overlay)
	_overlay = null
	_overlay_kind = ""

func _overlay_go(target: String) -> void:
	if _overlay_kind != "pause":
		return
	if target == "resume":
		_resume()
	elif target == "restart":
		_leave_battle("loading")
	elif target == "quit":
		_leave_battle("menu")
	elif target == "settings":
		_open_settings_overlay()

func _overlay_back() -> void:
	if _overlay_kind == "pause":
		_resume()
	elif _overlay_kind == "settings":
		_close_settings_overlay()

func _resume() -> void:
	_close_overlay()
	get_tree().paused = false
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if _battle != null and is_instance_valid(_battle) and _battle.has_method("on_pause"):
		_battle.call("on_pause", false)

## Restart (target "loading") or retreat (target "menu") from the pause menu. The tree stays paused until the Battle is freed.
func _leave_battle(target: String) -> void:
	_close_overlay()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if flow.go(target) == "":
		_resume()
		return
	_request_swap()

func _open_settings_overlay() -> void:
	var sc := _screen("SettingsScreen")
	if sc == null:
		return
	_close_overlay()
	_overlay = sc
	_overlay_kind = "settings"
	_open_screen(sc, {"overlay": true})

func _close_settings_overlay() -> void:
	_close_overlay()
	_apply_settings()
	var pause := _screen("PauseScreen")
	if pause == null:
		_resume()
		return
	_open_pause_screen(pause)

# ---------------------------------------------------------------- results

func _on_finished(result: Dictionary) -> void:
	if flow.state != "battle" or _ending or _battle == null:
		return
	_ending = true
	_close_overlay()
	get_tree().paused = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_result = result.duplicate(true)
	_summary = Profile.apply_result(flow.cfg, _result)
	_music_id = ""
	_play_music("victory" if bool(_result.get("victory", false)) else "defeat")
	_music_timer = RESULTS_MUSIC_DELAY
	flow.go("results")
	_request_swap()

# ---------------------------------------------------------------- freeing the battle

## queue_free now, then wait 2 frames (see _tick_cleanup) before anything new is built.
func _begin_cleanup() -> void:
	var b := _battle
	_battle = null
	_battle_alive = false
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if b == null or not is_instance_valid(b):
		get_tree().paused = false
		return
	if b.is_connected("finished", _on_finished):
		b.disconnect("finished", _on_finished)
	if b.is_connected("pause_requested", _on_pause_requested):
		b.disconnect("pause_requested", _on_pause_requested)
	_log_mem("before the clean-up", _mem_snapshot())
	_cleanup_node = b
	_cleanup_frames = 2
	b.queue_free()

func _tick_cleanup() -> void:
	if _cleanup_frames <= 0:
		return
	_cleanup_frames -= 1
	if _cleanup_frames > 0:
		return
	if _cleanup_node != null and is_instance_valid(_cleanup_node):
		push_warning("App: the battle node is still alive 2 frames after queue_free().")
	_cleanup_node = null
	get_tree().paused = false
	AppLog.clear()
	var after := _mem_snapshot()
	_log_mem("after the clean-up", after)
	var extra := int(after["nodes"]) - int(_mem_before.get("nodes", int(after["nodes"])))
	if extra > LEAK_NODES and not _leak_warned:
		_leak_warned = true
		push_warning("App: %d more nodes than before the battle. Something of the battle may not be freed." % extra)

func _mem_snapshot() -> Dictionary:
	return {
		"objects": int(Performance.get_monitor(Performance.OBJECT_COUNT)),
		"nodes": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"static": int(Performance.get_monitor(Performance.MEMORY_STATIC)),
	}

func _log(msg: String) -> void:
	if OS.is_debug_build() and not quiet:
		print("[App] " + msg)

func _log_mem(label: String, m: Dictionary) -> void:
	var line := "[App] %s: %d objects, %d nodes, %.1f MB static memory" % [label, int(m["objects"]), int(m["nodes"]), float(m["static"]) / 1048576.0]
	mem_log.append(line)
	if mem_log.size() > 20:
		mem_log.remove_at(0)
	if OS.is_debug_build() and not quiet:
		print(line)

# ---------------------------------------------------------------- test options

## Options after "--" on the command line, for tests and screenshots (docs/ARCHITECTURE.md section 11):
##   --screen=<title|menu|campaign|free|gallery|armory|howto|hero|weapon|briefing|loading|battle|settings|credits>   start on that screen
##   --hero=<id> --campaign=<id> --difficulty=<d> --weapon=<tier>      the battle config (a screen option unlocks everything in memory)
##   --bot [--immortal]   the battle plays itself          --shots=<folder> [--every=<s>]   save a picture now and then
##   --seconds=<n>        quit after n real seconds (a last picture is saved first)
func _parse_test_opts() -> void:
	test_opts = {}
	for a in OS.get_cmdline_user_args():
		var p := String(a).trim_prefix("--").split("=", true, 1)
		if p.size() > 0 and p[0] != "":
			test_opts[p[0]] = p[1] if p.size() > 1 else "1"

func _apply_test_opts() -> void:
	if test_opts.is_empty():
		return
	var scr := String(test_opts.get("screen", ""))
	if scr == "":
		return
	if OS.has_environment("CHANGBAN_TEST"):
		Profile.set_setting("unlock_all", true)
	var cfg := flow.cfg
	cfg["mode"] = "free" if scr == "free" else "campaign"
	if test_opts.has("campaign"):
		cfg["campaign"] = String(test_opts["campaign"])
	elif String(cfg.get("campaign", "")) == "" and GameData.campaign_ids().size() > 0:
		cfg["campaign"] = GameData.campaign_ids()[0]
	if test_opts.has("hero"):
		cfg["hero"] = String(test_opts["hero"])
	elif String(cfg.get("hero", "")) == "":
		var camp := GameData.campaign(String(cfg["campaign"]))
		var defaults: Array = camp.get("default_heroes", [])
		cfg["hero"] = String(defaults[0]) if defaults.size() > 0 else String(Profile.starters()[0] if Profile.starters().size() > 0 else "")
	if test_opts.has("difficulty"):
		cfg["difficulty"] = String(test_opts["difficulty"])
	if test_opts.has("weapon"):
		cfg["weapon"] = int(test_opts["weapon"])
	if test_opts.has("bot"):
		cfg["bot"] = true
	if test_opts.has("immortal"):
		cfg["immortal"] = true
	if scr == "battle":
		scr = "loading"
	if Flow.STATES.has(scr) and scr != "results" and scr != "error":
		flow.reset_to(scr)
	else:
		push_warning("App: --screen=%s is not a screen that can start the game." % scr)

func _tick_test(dt: float) -> void:
	if test_opts.is_empty():
		return
	_test_t += dt
	var folder := String(test_opts.get("shots", ""))
	if folder != "" and DisplayServer.get_name() != "headless":
		_test_shot_t += dt
		if _test_shot_t >= float(test_opts.get("every", "3")):
			_test_shot_t = 0.0
			_save_shot(folder)
	if test_opts.has("seconds") and _test_t >= float(test_opts["seconds"]):
		if folder != "" and DisplayServer.get_name() != "headless":
			_save_shot(folder)
		print("[App] test run over after %.1f s, state %s" % [_test_t, flow.state])
		Profile.save()
		get_tree().quit()

func _save_shot(folder: String) -> void:
	DirAccess.make_dir_recursive_absolute(folder)
	var img := get_viewport().get_texture().get_image()
	if img != null:
		img.save_jpg("%s/app_%03d_%s.jpg" % [folder, _test_shots, flow.state], 0.9)
		_test_shots += 1

# ---------------------------------------------------------------- input and window

func _input(e: InputEvent) -> void:
	Controls.note_event(e)
	UiNav.note_event(e)
	if _plain != null and _plain.visible and _is_press(e):
		get_viewport().set_input_as_handled()
		_hide_plain()
		flow.reset_to("menu")
		_request_swap()

func _is_press(e: InputEvent) -> bool:
	if e is InputEventKey:
		return (e as InputEventKey).pressed and not (e as InputEventKey).echo
	if e is InputEventMouseButton:
		return (e as InputEventMouseButton).pressed
	if e is InputEventJoypadButton:
		return (e as InputEventJoypadButton).pressed
	return false

func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		Profile.save()
		get_tree().quit()
	elif what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_on_pause_requested()
