class_name SettingsScreen
extends UiScreen
## Settings: five tabs (Audio, Video, Controls, Game, Access). Every row is a UiItem. Left / right change a value (on_adjust), Enter or a click
## toggles or cycles it, a slider also follows the mouse. Each change is stored with Profile.set_setting and applied at once with
## Profile.apply_settings. Profile.save() runs when the tab changes and when the screen closes.
## The key table lists every action of Controls.actions() with its key, mouse, and gamepad binding. Enter on a cell starts capture mode.
## ctx: {overlay: bool}. overlay = opened from the pause menu, so the game shows through a dark veil. Emits back_requested.

const TABS: Array[String] = ["audio", "video", "controls", "game", "access"]
const TAB_EN: Array[String] = ["Audio", "Video", "Controls", "Game", "Access"]
const TAB_CN: Array[String] = ["音效", "畫面", "操作", "遊戲", "輔助"]
const SLOT_EN: Array[String] = ["Keyboard", "Mouse", "Gamepad"]
const SLOT_CN: Array[String] = ["鍵盤", "滑鼠", "手把"]

const ACTION_NAMES := {
	"move_left": "Move left", "move_right": "Move right", "move_forward": "Move forward", "move_back": "Move back",
	"cam_left": "Camera left", "cam_right": "Camera right", "cam_up": "Camera up", "cam_down": "Camera down",
	"light": "Light attack", "heavy": "Heavy attack", "musou": "Musou (hold)", "jump": "Jump", "guard": "Guard (hold)",
	"dodge": "Dodge", "face": "Face forward", "lock": "Lock on", "mount": "Mount / Dismount", "pause": "Pause",
}

# Layout, stage coordinates.
const TAB_Y := 196.0
const TAB_W := 246.0
const TAB_H := 54.0
const TAB_X := 150.0
const LIST_X := 96.0
const LIST_W := 1140.0
const ROW_H := 88.0
const ROW_PITCH := 106.0
const TOP_Y := 292.0
const HINT_RECT := Rect2(1290.0, 292.0, 534.0, 360.0)
# Controls tab: option rows on the left, key table on the right.
const CR_W := 600.0
const CR_H := 56.0
const CR_PITCH := 66.0
const T_X := 736.0
const T_Y := 292.0
const T_W := 1088.0
const T_HEAD := 44.0
const COL_X: Array[float] = [20.0, 262.0, 514.0, 716.0]
const COL_W: Array[float] = [236.0, 240.0, 190.0, 352.0]
const CAPTURE_STICK := 0.7

var tab := 0
var overlay := false

var _defs: Dictionary = {}
var _rows: Array[Dictionary] = []
## Everything that is drawn and clickable in the current tab: {id, rect, group, data}. Painting uses this list, so the screen stays
## visible while a modal dialog replaces the items.
var _plan: Array[Dictionary] = []
var _trow := 36.0
var _drag_id := ""
var _hover_tab := -1
var _last_focus: Dictionary = {}
var _notice := ""
var _notice_t := 0.0
var _notice_col := UiStyle.PAPER
var _cap_action := ""
var _cap_slot := 0
var _cap_msg := ""
var _cap_block := 0.0
var _pend: Dictionary = {}
var _flash_id := ""
var _flash_at := -10.0
var _pal_std: Array[Color] = []
var _pal_cb: Array[Color] = []

# ---------------------------------------------------------------- open, rows, tabs

func on_open() -> void:
	overlay = bool(ctx.get("overlay", false))
	backdrop = "dim" if overlay else "ink"
	tab = clampi(int(ctx.get("tab", 0)), 0, TABS.size() - 1)
	_defs = _make_defs()
	_last_focus = {}
	_drag_id = ""
	_hover_tab = -1
	_notice = ""
	_notice_t = 0.0
	_cap_action = ""
	_cap_msg = ""
	_cap_block = 0.0
	_pend = {}
	_flash_id = ""
	capturing = false
	_refresh_palettes()

func _slider_row(key: String, label: String, lo: int, hi: int, step: int, help: String) -> Dictionary:
	return {"id": key, "kind": "slider", "key": key, "label": label, "lo": lo, "hi": hi, "step": step, "help": help}

func _toggle_row(key: String, label: String, help: String) -> Dictionary:
	return {"id": key, "kind": "toggle", "key": key, "label": label, "help": help}

func _choice_row(key: String, label: String, values: Array, names: Array, help: String, note := "") -> Dictionary:
	return {"id": key, "kind": "choice", "key": key, "label": label, "values": values, "names": names, "help": help, "note": note}

func _action_row(id: String, label: String, help: String, danger := false) -> Dictionary:
	return {"id": id, "kind": "action", "key": "", "label": label, "help": help, "danger": danger}

func _make_defs() -> Dictionary:
	var d := {}
	var audio: Array[Dictionary] = []
	audio.append(_slider_row("master_volume", "Master", 0, 100, 5, "Sets how loud the whole game is."))
	audio.append(_slider_row("music_volume", "Music", 0, 100, 5, "Sets the volume of the music in menus and battles."))
	audio.append(_slider_row("sfx_volume", "Effects", 0, 100, 5, "Sets the volume of weapons, hits, and steps. Each step plays a sample."))
	audio.append(_slider_row("voice_volume", "Voice", 0, 100, 5, "Sets the volume of battle cries and spoken lines."))
	audio.append(_slider_row("ambience_volume", "Ambience", 0, 100, 5, "Sets the volume of wind, fire, and the crowd."))
	d["audio"] = audio
	var video: Array[Dictionary] = []
	video.append(_choice_row("window_mode", "Window mode", ["windowed", "borderless", "fullscreen"], ["Windowed", "Borderless", "Fullscreen"],
		"Windowed keeps a normal window. Borderless and Fullscreen fill the screen."))
	video.append(_choice_row("res_scale", "Render scale", [0.5, 0.6, 0.67, 0.75, 0.85, 1.0], ["50%", "60%", "67%", "75%", "85%", "100%"],
		"Draws the 3D world at a smaller size. The menus stay sharp. Lower is faster.", "Lower is faster"))
	video.append(_choice_row("fps_cap", "Frame limit", [0, 30, 60, 90, 120, 144], ["Off", "30 FPS", "60 FPS", "90 FPS", "120 FPS", "144 FPS"],
		"Stops the game from drawing more frames than this. Off sets no limit."))
	video.append(_toggle_row("vsync", "VSync", "Waits for the screen to refresh. It stops tearing, but it can add a small delay."))
	video.append(_toggle_row("show_fps", "Show FPS", "Shows the frame rate in the corner of the battle screen."))
	video.append(_choice_row("color_style", "Color style", ["vivid", "balanced", "classic"], ["Vivid 鮮明", "Balanced 均衡", "Classic 柔和"],
		"Sets the battlefield color mood. Vivid clears grey haze for bolder, richer colors."))
	video.append(_slider_row("color_vibrance", "Color vibrance", 70, 150, 5, "Adjusts overall color saturation in battle. Higher values look richer."))
	video.append(_slider_row("color_contrast", "Contrast", 80, 130, 5, "Adjusts light-to-dark contrast in battle."))
	video.append(_slider_row("color_brightness", "Brightness", 80, 130, 5, "Adjusts overall brightness in battle."))
	d["video"] = video
	var ctrl: Array[Dictionary] = []
	ctrl.append(_slider_row("cam_sens_x", "Camera speed X", 30, 200, 10, "How fast the camera turns left and right."))
	ctrl.append(_slider_row("cam_sens_y", "Camera speed Y", 30, 200, 10, "How fast the camera tilts up and down."))
	ctrl.append(_toggle_row("invert_x", "Invert camera X", "Reverses the left and right turn of the camera."))
	ctrl.append(_toggle_row("invert_y", "Invert camera Y", "Reverses the up and down tilt of the camera."))
	ctrl.append(_slider_row("shake", "Screen shake", 0, 100, 5, "How much the screen shakes on strong hits. 0 turns it off."))
	ctrl.append(_slider_row("hitstop", "Hit stop", 0, 100, 5, "The short freeze when a strong hit lands. 0 turns it off."))
	ctrl.append(_action_row("reset_controls", "Reset all controls", "Puts every key, mouse button, and gamepad button back to its default."))
	d["controls"] = ctrl
	var diffs: Array = []
	var diff_names: Array = []
	for k in Profile.DIFFICULTIES:
		diffs.append(String(k))
		diff_names.append(UiText.difficulty_name(String(k)))
	var game: Array[Dictionary] = []
	game.append(_choice_row("name_lang", "Language / 語言", ["cn", "both", "en"], ["中文", "中英雙語", "English"],
		"Controls the language of dialogue, stories, objectives, milestones, and names."))
	game.append(_toggle_row("unlock_all", "Unlock all heroes and campaigns", "Opens every hero and every campaign. Your progress is kept. Turn it off to lock them again."))
	var dr := _choice_row("difficulty", "Default difficulty", diffs, diff_names, "The difficulty that a new battle starts with. You can change it in the briefing.")
	dr["stars"] = true
	game.append(dr)
	game.append(_toggle_row("damage_numbers", "Damage numbers", "Shows the damage of each hit above the enemy."))
	game.append(_toggle_row("tutorial_hints", "Tutorial hints", "Shows short tips on the screen during battle."))
	game.append(_action_row("tutorial_reset", "Show tutorial again", "Makes all tutorial hints appear again, as if you had never seen them."))
	game.append(_action_row("reset_progress", "Reset all progress", "Erases heroes, levels, weapons, gold, and unlocks. Your settings stay.", true))
	d["game"] = game
	var access: Array[Dictionary] = []
	access.append(_toggle_row("colorblind", "Color blind team colors", "Allies turn blue and enemies turn orange. Markers show the team by shape too."))
	access.append(_toggle_row("tutorial_hints", "Tutorial hints", "Shows short tips on the screen during battle."))
	d["access"] = access
	return d

## Team colors of both modes, read through Profile.team_color. The setting is put back at once.
func _refresh_palettes() -> void:
	var cur := Profile.colorblind()
	Profile.set_setting("colorblind", false)
	_pal_std = [Profile.team_color(0), Profile.team_color(1)]
	Profile.set_setting("colorblind", true)
	_pal_cb = [Profile.team_color(0), Profile.team_color(1)]
	Profile.set_setting("colorblind", cur)

func _tab_rect(i: int) -> Rect2:
	return Rect2(TAB_X + i * (TAB_W + 12.0), TAB_Y, TAB_W, TAB_H)

func _add(id: String, rect: Rect2, group: String, data: Variant = null, focusable := true) -> void:
	var it := add_item(id, rect, true, data)
	it.group = group
	it.focusable = focusable
	_plan.append({"id": id, "rect": rect, "group": group, "data": data})

func build() -> void:
	_plan = []
	for i in TABS.size():
		_add("tab_%d" % i, _tab_rect(i), "tab", i, false)
	_rows = []
	for r in _defs[TABS[tab]]:
		_rows.append(r)
	if tab == 2:
		_build_controls()
		return
	# Seven rows need a smaller step; nine rows (Video tab) also shrink row height so nothing overlaps the footer.
	var rh := ROW_H if _rows.size() <= 7 else 66.0
	var pitch := minf(ROW_PITCH, (970.0 - TOP_Y - rh) / maxf(1.0, float(_rows.size() - 1)))
	for i in _rows.size():
		_add(String(_rows[i]["id"]), Rect2(LIST_X, TOP_Y + i * pitch, LIST_W, rh), "row", _rows[i])

func _build_controls() -> void:
	for i in _rows.size():
		_add(String(_rows[i]["id"]), Rect2(LIST_X, TOP_Y + i * CR_PITCH, CR_W, CR_H), "row", _rows[i])
	var acts := Controls.actions()
	_trow = minf(36.0, 620.0 / maxf(1.0, float(acts.size())))
	for i in acts.size():
		for s in 3:
			_add("bind:%s:%d" % [acts[i], s], _cell_rect(i, s), "bind", {"action": acts[i], "slot": s})

func _cell_rect(i: int, s: int) -> Rect2:
	return Rect2(T_X + COL_X[s + 1], T_Y + 12.0 + T_HEAD + i * _trow + 3.0, COL_W[s + 1], _trow - 6.0)

func _table_rect() -> Rect2:
	return Rect2(T_X, T_Y, T_W, 12.0 + T_HEAD + Controls.actions().size() * _trow + 12.0)

func _focus_now() -> String:
	return _modal_prev_focus if modal_open() else focus_id

func _row_by_id(id: String) -> Dictionary:
	for r in _rows:
		if String(r["id"]) == id:
			return r
	return {}

func _action_label(a: String) -> String:
	if ACTION_NAMES.has(a):
		return String(ACTION_NAMES[a])
	return a.replace("_", " ").capitalize()

func _cn(s: String) -> String:
	return s if UiStyle.has_cjk() else ""

func _set_tab(n: int) -> void:
	var n2 := posmod(n, TABS.size())
	if n2 == tab:
		return
	var f := focused()
	if f != null and f.group != "tab":
		_last_focus[tab] = focus_id
	Profile.save()
	tab = n2
	_drag_id = ""
	_notice = ""
	focus_id = String(_last_focus.get(tab, ""))
	UiSound.play("ui_tab")
	rebuild()

func on_tab(dir: int) -> void:
	_set_tab(tab + dir)

# ---------------------------------------------------------------- values

func _pct(r: Dictionary) -> int:
	return int(roundf(float(Profile.setting(String(r["key"]))) * 100.0))

func _apply() -> void:
	Profile.apply_settings(get_viewport())

func _sound_for(r: Dictionary) -> void:
	UiSound.play("ui_confirm" if String(r["key"]) == "sfx_volume" else "ui_slider")

## Sets a slider to p percent (snapped to its range). Returns true if the value changed.
func _set_pct(r: Dictionary, p: int) -> bool:
	var np := clampi(p, int(r["lo"]), int(r["hi"]))
	if np == _pct(r):
		return false
	Profile.set_setting(String(r["key"]), float(np) / 100.0)
	_apply()
	_sound_for(r)
	return true

func _step_slider(r: Dictionary, dir: int) -> void:
	var lo := int(r["lo"])
	var st := int(r["step"])
	var g := float(_pct(r) - lo) / float(st)
	var n := (floori(g + 0.001) + 1) if dir > 0 else (ceili(g - 0.001) - 1)
	_set_pct(r, lo + n * st)

func _choice_index(r: Dictionary) -> int:
	var vals: Array = r["values"]
	var cur: Variant = Profile.setting(String(r["key"]))
	var best := 0
	var best_d := 1.0e9
	for i in vals.size():
		var v: Variant = vals[i]
		var dd := 1.0e9
		if typeof(v) == TYPE_STRING:
			dd = 0.0 if str(v) == str(cur) else 1.0e9
		else:
			dd = absf(float(v) - float(cur))
		if dd < best_d:
			best_d = dd
			best = i
	return best

func _step_choice(r: Dictionary, dir: int) -> void:
	var vals: Array = r["values"]
	var i := posmod(_choice_index(r) + dir, vals.size())
	Profile.set_setting(String(r["key"]), vals[i])
	_apply()
	UiSound.play("ui_click")

func _toggle(r: Dictionary) -> void:
	var key := String(r["key"])
	var on := not bool(Profile.setting(key))
	Profile.set_setting(key, on)
	_apply()
	if key == "unlock_all":
		Profile.save()
		_say("All 36 heroes and 10 campaigns unlocked." if on else "Unlock all off — normal progress restored.", UiStyle.GOOD if on else UiStyle.PAPER)
	UiSound.play("ui_toggle_on" if on else "ui_toggle_off")

## Text of a value for a row, for example "90%", "On", "Fullscreen".
func _display(r: Dictionary, v: Variant) -> String:
	var kind := String(r["kind"])
	if kind == "slider":
		return "%d%%" % int(roundf(float(v) * 100.0))
	if kind == "toggle":
		return "On" if bool(v) else "Off"
	if kind == "choice":
		var vals: Array = r["values"]
		var names: Array = r["names"]
		var best := 0
		var best_d := 1.0e9
		for i in vals.size():
			var dd := 1.0e9
			if typeof(vals[i]) == TYPE_STRING:
				dd = 0.0 if str(vals[i]) == str(v) else 1.0e9
			else:
				dd = absf(float(vals[i]) - float(v))
			if dd < best_d:
				best_d = dd
				best = i
		return String(names[best])
	return ""

func _say(text: String, col := UiStyle.PAPER) -> void:
	_notice = text
	_notice_t = 3.5
	_notice_col = col

# ---------------------------------------------------------------- input: rows

func on_adjust(id: String, dir: int) -> bool:
	var it := item_by_id(id)
	if it == null or it.group != "row":
		return false
	var r: Dictionary = it.data
	var kind := String(r["kind"])
	if kind == "slider":
		_step_slider(r, dir)
		return true
	if kind == "choice":
		_step_choice(r, dir)
		return true
	return false

func on_item(id: String, it: UiItem) -> void:
	if it.group == "tab":
		_set_tab(int(it.data))
		return
	if it.group == "bind":
		var b: Dictionary = it.data
		_begin_capture(String(b["action"]), int(b["slot"]))
		return
	var r: Dictionary = it.data
	var kind := String(r["kind"])
	if kind == "toggle":
		_toggle(r)
	elif kind == "choice":
		_step_choice(r, 1)
	elif kind == "action":
		_run_action(id)

func _run_action(id: String) -> void:
	UiSound.play("ui_click")
	if id == "reset_controls":
		show_modal("reset_controls", "Reset all controls?", "Every key, mouse button, and gamepad button goes back to its default.", "Reset", "Keep")
	elif id == "tutorial_reset":
		var seen: Dictionary = Profile.data()["seen"]
		for k in seen.keys():
			if String(k).begins_with("tutorial_"):
				seen.erase(k)
		UiSound.play("ui_notify")
		_say("Tutorial hints will show again.", UiStyle.GOOD)
	elif id == "reset_progress":
		show_modal("reset1", "Reset all progress?", "Heroes, levels, weapons, gold, and unlocks will be erased. Your settings stay.", "Continue", "Keep it")

func on_modal(id: String, yes: bool) -> void:
	if id == "swap":
		if yes:
			_do_swap()
		_pend = {}
	elif id == "reset_controls" and yes:
		Controls.reset()
		Profile.set_setting("bindings", Controls.bindings())
		UiSound.play("ui_equip")
		_say("All controls are back to default.", UiStyle.GOOD)
	elif id == "reset1" and yes:
		show_modal("reset2", "Erase everything?", "This cannot be undone. All progress is lost.", "Erase", "Cancel")
	elif id == "reset2" and yes:
		Profile.reset_progress()
		UiSound.play("ui_warning")
		_say("All progress was erased.", UiStyle.WARN)

func on_alt(kind: String) -> void:
	var f := focused()
	if kind == "alt2":
		if tab == 2:
			_switch_pane(f)
		return
	if f == null:
		return
	if f.group == "bind":
		var b: Dictionary = f.data
		_reset_action(String(b["action"]))
	elif f.group == "row":
		var r: Dictionary = f.data
		if String(r["kind"]) != "action":
			var dv: Variant = Profile.default_settings().get(String(r["key"]))
			Profile.set_setting(String(r["key"]), dv)
			_apply()
			UiSound.play("ui_click")
			_say("%s is back to %s." % [String(r["label"]), _display(r, dv)])

## Moves focus between the option rows and the key table (Controls tab).
func _switch_pane(f: UiItem) -> void:
	var to_table := f == null or f.group == "row"
	for it in items:
		if to_table and it.group == "bind" and it.id == "bind:%s:0" % Controls.actions()[0]:
			set_focus(it.id)
			return
		if not to_table and it.group == "row":
			set_focus(it.id)
			return

# ---------------------------------------------------------------- input: mouse

func tick(dt: float) -> void:
	if _notice_t > 0.0:
		_notice_t -= dt
		if _notice_t <= 0.0:
			_notice = ""
	if _cap_block > 0.0:
		_cap_block -= dt

func _row_item_at(pos: Vector2) -> UiItem:
	var it := item_at(pos)
	if it != null and it.group == "row":
		return it
	return null

func on_mouse(e: InputEvent, pos: Vector2) -> bool:
	if e is InputEventMouseMotion:
		if _drag_id != "":
			_drag_to(pos.x)
			return true
		_hover_tab = -1
		for i in TABS.size():
			if _tab_rect(i).has_point(pos):
				_hover_tab = i
		return false
	if e is InputEventMouseButton:
		var mb := e as InputEventMouseButton
		if mb.button_index != MOUSE_BUTTON_LEFT:
			return false
		if not mb.pressed:
			if _drag_id != "":
				_drag_id = ""
				return true
			return false
		var it := _row_item_at(pos)
		if it == null:
			return false
		var r: Dictionary = it.data
		var kind := String(r["kind"])
		if kind == "slider" and _track_rect(it.rect).grow_individual(18.0, 22.0, 18.0, 22.0).has_point(pos):
			_drag_id = it.id
			set_focus(it.id, true)
			_drag_to(pos.x)
			return true
		if kind == "choice":
			var zone := _choice_rect(it.rect)
			if Rect2(zone.position.x, zone.position.y, 60.0, zone.size.y).has_point(pos):
				set_focus(it.id, true)
				_step_choice(r, -1)
				return true
	return false

func _drag_to(x: float) -> void:
	var it := item_by_id(_drag_id)
	if it == null:
		_drag_id = ""
		return
	var r: Dictionary = it.data
	var trect := _track_rect(it.rect)
	var k := clampf((x - trect.position.x) / trect.size.x, 0.0, 1.0)
	var lo := int(r["lo"])
	var hi := int(r["hi"])
	var st := int(r["step"])
	var p := lo + int(roundf(k * float(hi - lo) / float(st))) * st
	_set_pct(r, p)

# ---------------------------------------------------------------- key capture

func _begin_capture(action: String, slot: int) -> void:
	_cap_action = action
	_cap_slot = slot
	_cap_msg = ""
	_cap_block = 0.0
	capturing = true
	UiSound.play("ui_click")

func _end_capture() -> void:
	capturing = false
	_cap_action = ""
	_cap_msg = ""
	# Keys that are still down must not move the menu focus.
	_held = UiNav.held()

func _input(e: InputEvent) -> void:
	if not active:
		return
	if capturing:
		_capture_input(e)
		return
	super._input(e)

func _gui_input(e: InputEvent) -> void:
	if capturing:
		accept_event()
		return
	super._gui_input(e)

func _capture_input(e: InputEvent) -> void:
	var take := false
	if e is InputEventKey:
		var k := e as InputEventKey
		if not k.pressed or k.echo:
			return
		get_viewport().set_input_as_handled()
		var code := int(k.physical_keycode) if int(k.physical_keycode) != 0 else int(k.keycode)
		if code == KEY_ESCAPE:
			_end_capture()
			UiSound.play("ui_back")
			return
		take = code > 0
	elif e is InputEventMouseButton:
		var m := e as InputEventMouseButton
		if not m.pressed:
			return
		get_viewport().set_input_as_handled()
		# A click only counts in the mouse column, so that a click that cancels does not bind the left button.
		take = _cap_slot == 1
	elif e is InputEventJoypadButton:
		var b := e as InputEventJoypadButton
		if not b.pressed:
			return
		get_viewport().set_input_as_handled()
		take = true
	elif e is InputEventJoypadMotion:
		var j := e as InputEventJoypadMotion
		if absf(j.axis_value) < CAPTURE_STICK:
			return
		get_viewport().set_input_as_handled()
		take = true
	if take and _cap_block <= 0.0:
		_try_bind(e)

## The slot of an event class: 0 key, 1 mouse, 2 gamepad.
func _class_slot(e: InputEvent) -> int:
	if e is InputEventKey:
		return 0
	if e is InputEventMouseButton:
		return 1
	return 2

func _try_bind(e: InputEvent) -> void:
	var cls := _class_slot(e)
	var other := Controls.conflicts(e)
	if other == _cap_action:
		_end_capture()
		_say("That input is already set for this action.")
		return
	if other != "":
		_pend = {"action": _cap_action, "other": other, "event": e, "slot": cls}
		var oname := _action_label(other)
		_end_capture()
		show_modal("swap", "Already used", "Already used by %s. Swap?" % oname, "Swap", "Cancel")
		return
	if not Controls.rebind(_cap_action, e, cls):
		_fail_bind(_cap_action)
		return
	_bound(_cap_action, cls)

func _fail_bind(action: String) -> void:
	_cap_msg = "That input cannot be used for %s." % _action_label(action)
	_cap_block = 0.4
	UiSound.play("ui_error")

func _bound(action: String, slot: int) -> void:
	Profile.set_setting("bindings", Controls.bindings())
	_flash_id = "bind:%s:%d" % [action, slot]
	_flash_at = t
	_end_capture()
	UiSound.play("ui_equip")
	_say("%s is now %s." % [_action_label(action), Controls.slot_label(action, slot)], UiStyle.GOOD)

## The swap: the action takes the input, and the other action takes the old input of this action (or nothing).
func _do_swap() -> void:
	var action := String(_pend["action"])
	var other := String(_pend["other"])
	var e: InputEvent = _pend["event"]
	var cls := int(_pend["slot"])
	var snap := Controls.bindings()
	var old: Variant = (snap[action] as Array)[cls]
	if not Controls.rebind(action, e, cls):
		_fail_bind(action)
		_say("That input cannot be used for %s." % _action_label(action), UiStyle.BAD)
		return
	var after := Controls.bindings()
	var theirs: Array = after[other]
	theirs[cls] = old
	var one := {}
	one[other] = theirs
	Controls.load_bindings(one)
	if str((Controls.bindings()[other] as Array)[cls]) != str(old):
		Controls.load_bindings(snap)
		UiSound.play("ui_error")
		_say("%s cannot take the old input. Nothing changed." % _action_label(other), UiStyle.BAD)
		return
	_bound(action, cls)

## Restores the default of one action. An action that holds a default input of this action loses it.
func _reset_action(action: String) -> void:
	Controls.reset(action)
	var b := Controls.bindings()
	var mine: Array = b[action]
	var lost := ""
	for a in Controls.actions():
		if a == action:
			continue
		var theirs: Array = b[a]
		for s in 3:
			if mine[s] != null and str(theirs[s]) == str(mine[s]):
				theirs[s] = null
				lost = _action_label(a)
	if lost != "":
		Controls.load_bindings(b)
	Profile.set_setting("bindings", Controls.bindings())
	UiSound.play("ui_equip")
	_say("%s is back to default." % _action_label(action) + ((" %s lost an input." % lost) if lost != "" else ""), UiStyle.GOOD)

# ---------------------------------------------------------------- back

func on_back() -> void:
	Profile.save()
	back_requested.emit()

# ---------------------------------------------------------------- painting

func paint() -> void:
	screen_header("Settings", "設定", "Changes apply at once. They are saved when you leave.")
	_paint_tabs()
	var fid := _focus_now()
	if tab == 2:
		_paint_controls(fid)
	else:
		_paint_list(fid)
	_paint_notice()
	if capturing:
		_paint_capture(fid)
		footer([["Esc", "Cancel"]])
	else:
		_paint_footer(fid)

func _paint_footer(fid: String) -> void:
	var l: Array = [[UiNav.glyph("move"), "Move"], [UiNav.glyph("adjust"), "Change"], [UiNav.glyph("ok"), "Select"], [UiNav.glyph("tab"), "Tabs"]]
	var f := item_by_id(fid)
	l.append([UiNav.glyph("alt"), "Reset key" if (f != null and f.group == "bind") else "Default"])
	if tab == 2:
		l.append([UiNav.glyph("alt2"), "Options / keys"])
	l.append([UiNav.glyph("back"), "Back"])
	footer(l)

func _tab_keys() -> PackedStringArray:
	if UiNav.pad_mode:
		return PackedStringArray(["LB", "RB"])
	return PackedStringArray(["Q", "E"])

func _paint_tabs() -> void:
	var keys := _tab_keys()
	UiStyle.keycap(self, 96.0, TAB_Y + 36.0, keys[0], 20)
	for i in TABS.size():
		var r := _tab_rect(i)
		var on := i == tab
		var hot := i == _hover_tab and not on
		UiStyle.plate(self, r, 10.0, 2.0, 1.0 if on else (0.55 if hot else 0.25))
		if on:
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 10.0, Color(0.55, 0.16, 0.08, 0.95), Color(0.2, 0.05, 0.03, 0.95))
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y * 0.45, 5.0, Color(1, 0.9, 0.7, 0.16), Color(1, 0.9, 0.7, 0.02))
		elif hot:
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 10.0, Color(0.5, 0.3, 0.12, 0.18), Color(0.5, 0.3, 0.12, 0.38))
		else:
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 10.0, Color(0.16, 0.1, 0.06, 0.45), Color(0.08, 0.05, 0.03, 0.55))
		var col := UiStyle.PAPER if on else (UiStyle.PAPER if hot else UiStyle.PAPER_DIM)
		var cn := _cn(TAB_CN[i])
		var nw := UiStyle.text_w("serif", TAB_EN[i], 26)
		var cw := UiStyle.text_w("title", cn, 22) if cn != "" else 0.0
		var total := nw + (cw + 12.0 if cn != "" else 0.0)
		var x0 := r.get_center().x - total * 0.5 + 5.0
		UiStyle.text(self, "serif", Vector2(x0, r.get_center().y + 9.0), TAB_EN[i], 26, col, UiStyle.HALIGN_LEFT, r.size.x - 20.0, 3 if on else 0)
		if cn != "":
			UiStyle.text(self, "title", Vector2(x0 + nw + 12.0, r.get_center().y + 8.0), cn, 22, UiStyle.with_a(UiStyle.GOLD if on else UiStyle.PAPER_FAINT, 0.9))
		if on:
			UiStyle.diamond(self, Vector2(r.get_center().x + 5.0, r.end.y + 12.0), 5.0, UiStyle.GOLD)
	UiStyle.keycap(self, _tab_rect(TABS.size() - 1).end.x + 22.0, TAB_Y + 36.0, keys[1], 20)

func _paint_notice() -> void:
	if _notice == "":
		return
	var a := clampf(_notice_t / 0.5, 0.0, 1.0)
	UiStyle.text(self, "ui", Vector2(UiStyle.STAGE.x - 96.0, TAB_Y + 36.0), _notice, 24, UiStyle.with_a(_notice_col, a), UiStyle.HALIGN_RIGHT, 380.0)

func _paint_list(fid: String) -> void:
	var help_row: Dictionary = {}
	for p in _plan:
		if String(p["group"]) != "row":
			continue
		var row: Dictionary = p["data"]
		var foc := String(p["id"]) == fid
		_paint_row(p["rect"], row, foc, false)
		if foc:
			help_row = row
	if help_row.is_empty() and not _rows.is_empty():
		help_row = _rows[0]
	_paint_hint(HINT_RECT, help_row)
	if tab == 4:
		_paint_access()

func _paint_controls(fid: String) -> void:
	var help_row: Dictionary = {}
	var help_action := ""
	for p in _plan:
		if String(p["group"]) != "row":
			continue
		var row: Dictionary = p["data"]
		var foc := String(p["id"]) == fid
		_paint_row(p["rect"], row, foc, true)
		if foc:
			help_row = row
	var f := item_by_id(fid)
	if f != null and f.group == "bind":
		help_action = String((f.data as Dictionary)["action"])
	_paint_table(fid)
	var last_row_end := TOP_Y + (_rows.size() - 1) * CR_PITCH + CR_H
	var hr := Rect2(LIST_X, last_row_end + 36.0, CR_W, 986.0 - (last_row_end + 36.0))
	if help_action != "":
		var h := {"label": _action_label(help_action), "help": "Press Enter to change this input. Press F to restore the default of this action.", "kind": "bind", "key": ""}
		_paint_hint(hr, h)
	else:
		if help_row.is_empty():
			help_row = _rows[0]
		_paint_hint(hr, help_row)

# ---- one row

func _label_rect(r: Rect2) -> Rect2:
	return Rect2(r.position.x + 50.0, r.position.y, 270.0, r.size.y)

func _track_rect(r: Rect2) -> Rect2:
	var tw := clampf(r.size.x - 400.0, 160.0, 560.0)
	var x1 := r.end.x - 44.0 - 84.0 - 14.0
	return Rect2(x1 - tw, r.get_center().y - 6.0, tw, 12.0)

func _choice_rect(r: Rect2) -> Rect2:
	return Rect2(r.end.x - 44.0 - 440.0, r.get_center().y - 24.0, 440.0, 48.0)

func _toggle_rect(r: Rect2) -> Rect2:
	return Rect2(r.end.x - 44.0 - 88.0, r.get_center().y - 19.0, 88.0, 38.0)

func _paint_row(r: Rect2, row: Dictionary, foc: bool, compact: bool) -> void:
	var kind := String(row["kind"])
	var danger := bool(row.get("danger", false))
	var st := "focus" if foc else "normal"
	UiStyle.button(self, r, "", st, t, "", 26, UiStyle.VERMILION if danger else UiStyle.BRONZE_MID)
	if danger and not foc:
		UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, minf(14.0, r.size.y * 0.2), Color(0.7, 0.1, 0.05, 0.0), Color(0.7, 0.1, 0.05, 0.28))
	var cy := r.get_center().y
	var fs := 22 if compact else 28
	var lab_col := UiStyle.PAPER if foc else UiStyle.PAPER_DIM
	if danger:
		lab_col = Color(1.0, 0.62, 0.52) if foc else Color(0.92, 0.5, 0.42)
	var lx := r.position.x + 50.0
	var note := String(row.get("note", ""))
	var lab_w := 200.0 if compact else (380.0 if kind == "slider" else (560.0 if kind == "choice" else 800.0))
	if note != "":
		UiStyle.text(self, "serif", Vector2(lx, cy + 2.0), String(row["label"]), fs, lab_col, UiStyle.HALIGN_LEFT, lab_w, 3 if foc else 0)
		UiStyle.text(self, "ui", Vector2(lx, cy + 30.0), note, 20, UiStyle.PAPER_FAINT if not foc else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, lab_w)
	else:
		UiStyle.text(self, "serif", Vector2(lx, cy + fs * 0.34), String(row["label"]), fs, lab_col, UiStyle.HALIGN_LEFT, lab_w, 3 if foc else 0)
	if kind == "slider":
		_paint_slider(r, row, foc, compact)
	elif kind == "toggle":
		_paint_toggle(r, bool(Profile.setting(String(row["key"]))), foc)
	elif kind == "choice":
		_paint_choice(r, row, foc)
	elif kind == "action":
		var rx := r.end.x - 60.0
		if danger:
			UiStyle.seal(self, Vector2(rx - 6.0, cy), 34.0, "!", UiStyle.SEAL)
		else:
			UiStyle.diamond(self, Vector2(rx, cy), 7.0, UiStyle.GOLD if foc else UiStyle.BRONZE_MID)
			UiStyle.diamond(self, Vector2(rx, cy), 3.0, Color(1.0, 0.95, 0.8, 0.8))

func _pill(r: Rect2, col: Color) -> void:
	var h := r.size.y
	draw_circle(Vector2(r.position.x + h * 0.5, r.get_center().y), h * 0.5, col)
	draw_circle(Vector2(r.end.x - h * 0.5, r.get_center().y), h * 0.5, col)
	draw_rect(Rect2(r.position.x + h * 0.5, r.position.y, r.size.x - h, h), col)

func _paint_slider(r: Rect2, row: Dictionary, foc: bool, compact: bool) -> void:
	var trect := _track_rect(r)
	var lo := float(row["lo"])
	var hi := float(row["hi"])
	var p := float(_pct(row))
	var frac := clampf((p - lo) / (hi - lo), 0.0, 1.0)
	var cy := trect.get_center().y
	_pill(trect.grow(3.0), UiStyle.BRONZE_LO)
	_pill(trect.grow(1.0), Color(0.02, 0.013, 0.01))
	var fw := maxf(trect.size.y, trect.size.x * frac)
	if frac > 0.0:
		var fr := Rect2(trect.position.x, trect.position.y, fw, trect.size.y)
		_pill(fr, UiStyle.BRONZE_MID.lerp(UiStyle.BRONZE_HI, 0.25 + 0.5 * frac))
		draw_line(Vector2(fr.position.x + 5.0, fr.position.y + 2.5), Vector2(fr.end.x - 5.0, fr.position.y + 2.5), Color(1, 0.95, 0.75, 0.55), 1.5)
	var kc := Vector2(trect.position.x + trect.size.x * frac, cy)
	if foc:
		UiStyle.glow(self, kc, 34.0, Color(1.0, 0.7, 0.25, 0.55), 6)
	draw_circle(kc + Vector2(1.0, 3.0), 18.0, Color(0, 0, 0, 0.55))
	draw_circle(kc, 17.0, UiStyle.BRONZE_HI)
	draw_circle(kc, 14.0, Color(0.22, 0.07, 0.05))
	draw_circle(kc, 11.5, Color(0.6, 0.12, 0.07) if foc else Color(0.45, 0.09, 0.06))
	draw_circle(kc + Vector2(-3.5, -4.0), 5.0, Color(1.0, 0.75, 0.65, 0.3))
	var vs := 24 if compact else 28
	var txt := "%d%%" % int(p)
	UiStyle.text(self, "ui_bold", Vector2(r.end.x - 44.0, r.get_center().y + vs * 0.34), txt, vs, UiStyle.GOLD if foc else UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 84.0)

func _paint_toggle(r: Rect2, on: bool, foc: bool) -> void:
	var tg := _toggle_rect(r)
	var cy := tg.get_center().y
	_pill(tg.grow(3.0), UiStyle.BRONZE_HI if foc else UiStyle.BRONZE_MID)
	_pill(tg, Color(0.9, 0.62, 0.2) if on else Color(0.06, 0.04, 0.035))
	if on:
		_pill(Rect2(tg.position.x + 3.0, tg.position.y + 3.0, tg.size.x - 6.0, tg.size.y * 0.42), Color(1.0, 0.92, 0.6, 0.35))
	var kx := tg.end.x - tg.size.y * 0.5 if on else tg.position.x + tg.size.y * 0.5
	var kc := Vector2(kx, cy)
	draw_circle(kc + Vector2(1.0, 3.0), tg.size.y * 0.5, Color(0, 0, 0, 0.5))
	draw_circle(kc, tg.size.y * 0.5 - 1.0, UiStyle.BRONZE_HI)
	draw_circle(kc, tg.size.y * 0.5 - 4.0, Color(0.55, 0.11, 0.07) if on else Color(0.3, 0.2, 0.12))
	draw_circle(kc + Vector2(-3.0, -4.0), 4.5, Color(1.0, 0.8, 0.7, 0.28))
	var txt := "On" if on else "Off"
	UiStyle.text(self, "ui_bold", Vector2(tg.position.x - 22.0, cy + 9.0), txt, 26, (UiStyle.GOLD if on else UiStyle.PAPER_FAINT) if not foc else (UiStyle.GOLD if on else UiStyle.PAPER_DIM), UiStyle.HALIGN_RIGHT, 80.0)

func _paint_choice(r: Rect2, row: Dictionary, foc: bool) -> void:
	var z := _choice_rect(r)
	var cy := z.get_center().y
	var col := UiStyle.GOLD if foc else UiStyle.BRONZE_MID
	var ay := 11.0
	draw_colored_polygon(PackedVector2Array([Vector2(z.position.x + 8.0, cy), Vector2(z.position.x + 28.0, cy - ay), Vector2(z.position.x + 28.0, cy + ay)]), col)
	draw_colored_polygon(PackedVector2Array([Vector2(z.end.x - 8.0, cy), Vector2(z.end.x - 28.0, cy - ay), Vector2(z.end.x - 28.0, cy + ay)]), col)
	var vals: Array = row["values"]
	var names: Array = row["names"]
	var i := _choice_index(row)
	var txt := String(names[i])
	var vcol := UiStyle.GOLD if foc else UiStyle.PAPER
	if bool(row.get("stars", false)):
		var sw := UiStyle.stars_w(4, 8.0)
		var tw := minf(UiStyle.text_w("ui_bold", txt, 28), 190.0)
		var x0 := z.get_center().x - (tw + 22.0 + sw) * 0.5
		UiStyle.text(self, "ui_bold", Vector2(x0, cy + 10.0), txt, 28, vcol, UiStyle.HALIGN_LEFT, 190.0)
		UiStyle.stars(self, x0 + tw + 22.0, cy, i + 1, 4, 8.0)
	else:
		UiStyle.text(self, "ui_bold", Vector2(z.get_center().x, cy + 10.0), txt, 28, vcol, UiStyle.HALIGN_CENTER, z.size.x - 90.0)
	# small dots: the position in the list
	var n := vals.size()
	if n > 1 and n <= 8:
		var dx := 14.0
		var x0d := z.get_center().x - (n - 1) * dx * 0.5
		for k in n:
			var dcol := UiStyle.GOLD if k == i else UiStyle.with_a(UiStyle.PAPER_FAINT, 0.55)
			draw_circle(Vector2(x0d + k * dx, cy + 27.0), 2.6 if k == i else 2.0, dcol)

# ---- hint panel

func _paint_hint(rect: Rect2, row: Dictionary) -> void:
	UiStyle.panel(self, rect, "Help", UiStyle.BRONZE_MID, 0.9)
	if row.is_empty():
		return
	var x := rect.position.x + 28.0
	var w := rect.size.x - 56.0
	UiStyle.text(self, "serif", Vector2(x, rect.position.y + 66.0), String(row["label"]), 30, UiStyle.GOLD, UiStyle.HALIGN_LEFT, w, 3, 2, Color(0.3, 0.15, 0.05))
	UiStyle.divider(self, x, rect.end.x - 28.0, rect.position.y + 88.0)
	var key := String(row.get("key", ""))
	var has_def := key != "" and String(row["kind"]) != "action" and String(row["kind"]) != "bind"
	var body_h := rect.size.y - 104.0 - (56.0 if has_def else 14.0)
	UiStyle.para(self, "ui", Rect2(x, rect.position.y + 104.0, w, body_h), String(row["help"]), 25, UiStyle.PAPER, 1.4)
	if has_def:
		var dv: Variant = Profile.default_settings().get(key)
		var y := rect.end.y - 30.0
		UiStyle.text(self, "ui", Vector2(x, y), "Default", 22, UiStyle.PAPER_FAINT)
		UiStyle.text(self, "ui_bold", Vector2(rect.end.x - 28.0, y), _display(row, dv), 24, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT, w - 100.0)
		UiStyle.rule(self, x, rect.end.x - 28.0, y - 28.0, UiStyle.BRONZE_MID, 1.0)

# ---- key table

func _paint_table(fid: String) -> void:
	var trect := _table_rect()
	UiStyle.panel(self, trect, "Key bindings", UiStyle.BRONZE_MID, 0.9)
	var hy := T_Y + 12.0 + T_HEAD * 0.5 + 8.0
	UiStyle.text(self, "ui_bold", Vector2(T_X + COL_X[0] + 6.0, hy), "ACTION", 20, UiStyle.PAPER_FAINT)
	for s in 3:
		var cn := _cn(SLOT_CN[s])
		var label := SLOT_EN[s].to_upper()
		var cx := T_X + COL_X[s + 1] + COL_W[s + 1] * 0.5
		var lw := UiStyle.text_w("ui_bold", label, 20)
		var cw := UiStyle.text_w("title", cn, 20) if cn != "" else 0.0
		var x0 := cx - (lw + (cw + 10.0 if cn != "" else 0.0)) * 0.5
		UiStyle.text(self, "ui_bold", Vector2(x0, hy), label, 20, UiStyle.PAPER_FAINT)
		if cn != "":
			UiStyle.text(self, "title", Vector2(x0 + lw + 10.0, hy - 1.0), cn, 20, UiStyle.with_a(UiStyle.BRONZE_HI, 0.7))
	UiStyle.rule(self, T_X + 14.0, T_X + T_W - 14.0, T_Y + 12.0 + T_HEAD - 2.0, UiStyle.BRONZE_HI, 1.2)
	var acts := Controls.actions()
	var fa := ""
	var fi := item_by_id(fid)
	if fi != null and fi.group == "bind":
		fa = String((fi.data as Dictionary)["action"])
	for i in acts.size():
		_paint_table_row(i, String(acts[i]), fa, fid, false)

## One action of the table: stripe, name, and the three cells. listen = this row is being rebound (capture mode).
func _paint_table_row(i: int, a: String, fa: String, fid: String, listen: bool) -> void:
	var ry := T_Y + 12.0 + T_HEAD + i * _trow
	var rr := Rect2(T_X + 10.0, ry + 1.0, T_W - 20.0, _trow - 2.0)
	if a == fa:
		UiStyle.quad(self, rr.position.x, rr.position.y, rr.size.x, rr.size.y, 0.0, Color(0.7, 0.35, 0.12, 0.16), Color(0.7, 0.35, 0.12, 0.08))
	elif i % 2 == 0:
		draw_rect(rr, Color(1, 0.9, 0.7, 0.035))
	var lcol := UiStyle.GOLD if a == fa else UiStyle.PAPER
	UiStyle.text(self, "ui", Vector2(T_X + COL_X[0] + 6.0, ry + _trow * 0.5 + 8.0), _action_label(a), 22, lcol, UiStyle.HALIGN_LEFT, COL_W[0] - 10.0)
	for s in 3:
		_paint_cell(a, s, _cell_rect(i, s), "bind:%s:%d" % [a, s] == fid, listen and s == _cap_slot)

func _nice_label(lab: String) -> String:
	if lab == "'":
		return "Apostrophe '"
	return lab

func _paint_cell(a: String, s: int, r: Rect2, foc: bool, listen: bool) -> void:
	var lab := _nice_label(Controls.slot_label(a, s))
	var empty := lab == "-"
	var flash := 0.0
	if "bind:%s:%d" % [a, s] == _flash_id:
		flash = clampf(1.0 - (t - _flash_at) / 1.4, 0.0, 1.0)
	var live := foc and not capturing
	var pulse := 0.5 + 0.5 * sin(t * 5.0)
	if live:
		for k in 2:
			var e := 2.0 + k * 3.0 + (0.5 + 0.5 * sin(t * 6.0)) * 1.5
			draw_rect(r.grow(e), Color(1.0, 0.72, 0.25, 0.16 - k * 0.06), false, 2.0)
		UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(0.55, 0.16, 0.08, 0.95), Color(0.22, 0.06, 0.035, 0.95))
		draw_rect(r, UiStyle.GOLD, false, 2.0)
	elif listen:
		UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(0.55, 0.16, 0.08, 0.95), Color(0.22, 0.06, 0.035, 0.95))
		draw_rect(r.grow(2.0 + pulse * 2.0), Color(1.0, 0.72, 0.25, 0.5), false, 2.0)
		draw_rect(r, UiStyle.GOLD, false, 2.0)
	else:
		draw_rect(r, Color(0.01, 0.008, 0.008, 0.62))
		draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.5), false, 1.0)
	if flash > 0.0:
		draw_rect(r, Color(0.55, 0.95, 0.55, 0.32 * flash))
		draw_rect(r.grow(2.0), Color(0.55, 0.95, 0.55, 0.8 * flash), false, 2.0)
	var col := UiStyle.PAPER_FAINT if empty else (UiStyle.PAPER if (live or listen) else UiStyle.GOLD.lerp(UiStyle.PAPER, 0.35))
	var sz := 22 if _trow >= 34.0 else 20
	if listen:
		lab = "..."
		col = UiStyle.with_a(UiStyle.GOLD, 0.6 + 0.4 * pulse)
		empty = false
	UiStyle.text(self, "ui_bold", Vector2(r.get_center().x, r.get_center().y + sz * 0.34), "-" if empty else lab, sz, col, UiStyle.HALIGN_CENTER, r.size.x - 16.0)

func _paint_capture(fid: String) -> void:
	var trect := _table_rect()
	draw_rect(Rect2(LIST_X - 12.0, TOP_Y - 14.0, CR_W + 24.0, 700.0), Color(0.0, 0.0, 0.0, 0.5))
	draw_rect(trect, Color(0.0, 0.0, 0.0, 0.72))
	var acts := Controls.actions()
	var idx := maxi(0, acts.find(_cap_action))
	# The row that is being changed stays visible. The box goes to the other half of the table.
	_paint_table_row(idx, _cap_action, _cap_action, fid, true)
	var row_y := T_Y + 12.0 + T_HEAD + idx * _trow
	var c := trect.get_center()
	var by := trect.position.y + trect.size.y * 0.7 if row_y < c.y else trect.position.y + trect.size.y * 0.3
	var b := Rect2(c.x - 360.0, by - 130.0, 720.0, 260.0)
	var pulse := 0.5 + 0.5 * sin(t * 5.0)
	for i in 3:
		draw_rect(b.grow(4.0 + i * 5.0 + pulse * 3.0), Color(1.0, 0.72, 0.25, 0.2 - i * 0.06), false, 3.0)
	UiStyle.panel(self, b, "", UiStyle.BRONZE_HI, 0.98)
	draw_rect(b.grow(-14.0), Color(1.0, 0.8, 0.4, 0.1 + 0.2 * pulse), false, 2.0)
	UiStyle.text(self, "serif", Vector2(c.x, b.position.y + 78.0), "Press a key or button...", 40, UiStyle.with_a(UiStyle.GOLD, 0.75 + 0.25 * pulse), UiStyle.HALIGN_CENTER, b.size.x - 60.0, 4, 2, Color(0.3, 0.15, 0.05))
	UiStyle.divider(self, b.position.x + 60.0, b.end.x - 60.0, b.position.y + 104.0)
	var sub := "%s  -  %s" % [_action_label(_cap_action), SLOT_EN[_cap_slot]]
	UiStyle.text(self, "ui_bold", Vector2(c.x, b.position.y + 148.0), sub, 28, UiStyle.PAPER, UiStyle.HALIGN_CENTER, b.size.x - 60.0)
	var hint := "Click a mouse button, or press a key or gamepad button. Esc cancels." if _cap_slot == 1 else "Press a key or a gamepad button. Esc cancels."
	UiStyle.text(self, "ui", Vector2(c.x, b.position.y + 188.0), hint, 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, b.size.x - 40.0)
	if _cap_msg != "":
		UiStyle.text(self, "ui_bold", Vector2(c.x, b.end.y - 26.0), _cap_msg, 22, UiStyle.BAD, UiStyle.HALIGN_CENTER, b.size.x - 40.0)

# ---- access preview

func _paint_access() -> void:
	var p := Rect2(LIST_X, TOP_Y + 2 * ROW_PITCH + 18.0, LIST_W, 330.0)
	UiStyle.panel(self, p, "Team colors", UiStyle.BRONZE_MID, 0.9)
	var cb := Profile.colorblind()
	var cw := (p.size.x - 3.0 * 28.0) * 0.5
	for k in 2:
		var card := Rect2(p.position.x + 28.0 + k * (cw + 28.0), p.position.y + 40.0, cw, 190.0)
		var in_use := (k == 1) == cb
		var pal: Array[Color] = _pal_cb if k == 1 else _pal_std
		_paint_card(card, k == 1, pal, in_use)
	UiStyle.text(self, "ui", Vector2(p.get_center().x, p.end.y - 34.0), "Allies are circles, enemies are diamonds.", 26, UiStyle.PAPER, UiStyle.HALIGN_CENTER, p.size.x - 80.0)

func _paint_card(card: Rect2, is_cb: bool, pal: Array[Color], in_use: bool) -> void:
	UiStyle.quad(self, card.position.x, card.position.y, card.size.x, card.size.y, 0.0, Color(0.03, 0.022, 0.02, 0.95), Color(0.075, 0.05, 0.04, 0.95))
	draw_rect(card, UiStyle.GOLD if in_use else UiStyle.with_a(UiStyle.BRONZE_MID, 0.6), false, 2.5 if in_use else 1.0)
	var title := "Color blind colors" if is_cb else "Default colors"
	UiStyle.text(self, "serif", Vector2(card.position.x + 22.0, card.position.y + 36.0), title, 24, UiStyle.GOLD if in_use else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, card.size.x - 150.0)
	if in_use:
		var tag := Rect2(card.end.x - 112.0, card.position.y + 12.0, 94.0, 32.0)
		draw_rect(tag, UiStyle.SEAL)
		draw_rect(tag.grow(-3.0), Color(1.0, 0.6, 0.4, 0.5), false, 1.0)
		UiStyle.text(self, "ui_bold", Vector2(tag.get_center().x, tag.get_center().y + 7.0), "IN USE", 18, Color(0.98, 0.9, 0.78), UiStyle.HALIGN_CENTER, tag.size.x - 8.0)
	var cy := card.position.y + 118.0
	var ally := Vector2(card.position.x + card.size.x * 0.27, cy)
	var foe := Vector2(card.position.x + card.size.x * 0.73, cy)
	# Two small followers behind each marker, so that the card reads like a battle line.
	for j in 2:
		_marker_circle(ally + Vector2(-58.0 - j * 4.0, (j * 2 - 1) * 30.0), 15.0, pal[0], 0.7)
		_marker_diamond(foe + Vector2(58.0 + j * 4.0, (j * 2 - 1) * 30.0), 19.0, pal[1], 0.7)
	_marker_circle(ally, 30.0, pal[0], 1.0)
	_marker_diamond(foe, 38.0, pal[1], 1.0)
	UiStyle.text(self, "ui_bold", Vector2(ally.x, card.end.y - 14.0), "Ally", 22, UiStyle.PAPER, UiStyle.HALIGN_CENTER)
	UiStyle.text(self, "ui_bold", Vector2(foe.x, card.end.y - 14.0), "Enemy", 22, UiStyle.PAPER, UiStyle.HALIGN_CENTER)
	UiStyle.text(self, "ui", Vector2(card.get_center().x, cy + 8.0), "vs", 22, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER)

func _marker_circle(c: Vector2, r: float, col: Color, a: float) -> void:
	UiStyle.glow(self, c, r * 2.0, Color(col.r, col.g, col.b, 0.35 * a), 5)
	draw_circle(c, r + 2.5, Color(0.02, 0.012, 0.01, a))
	draw_circle(c, r, Color(col.r, col.g, col.b, a))
	draw_circle(c + Vector2(-r * 0.25, -r * 0.3), r * 0.42, Color(1, 1, 1, 0.22 * a))
	draw_arc(c, r, 0.0, TAU, 40, Color(1, 1, 1, 0.55 * a), 1.5, true)

func _marker_diamond(c: Vector2, r: float, col: Color, a: float) -> void:
	UiStyle.glow(self, c, r * 1.7, Color(col.r, col.g, col.b, 0.35 * a), 5)
	UiStyle.diamond(self, c, r + 3.5, Color(0.02, 0.012, 0.01, a))
	UiStyle.diamond(self, c, r, Color(col.r, col.g, col.b, a))
	UiStyle.diamond(self, c + Vector2(-r * 0.12, -r * 0.2), r * 0.45, Color(1, 1, 1, 0.2 * a))
	draw_polyline(PackedVector2Array([c + Vector2(0, -r), c + Vector2(r, 0), c + Vector2(0, r), c + Vector2(-r, 0), c + Vector2(0, -r)]), Color(1, 1, 1, 0.55 * a), 1.5, true)
