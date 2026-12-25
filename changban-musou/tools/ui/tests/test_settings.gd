extends RefCounted
## SettingsScreen and PauseScreen: reachability, values, toggles, tabs, key capture, swap, reset, back, and the pause targets.

const LAST_ROWS := {
	"audio": ["master_volume", "music_volume", "sfx_volume", "voice_volume", "ambience_volume"],
	"video": ["window_mode", "res_scale", "fps_cap", "vsync", "show_fps", "color_style", "color_vibrance", "color_contrast", "color_brightness"],
	"game": ["name_lang", "unlock_all", "difficulty", "damage_numbers", "tutorial_hints", "tutorial_reset", "reset_progress"],
	"access": ["colorblind", "tutorial_hints"],
}

func _open(tab := 0, overlay := false) -> SettingsScreen:
	var s := SettingsScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.open({"tab": tab, "overlay": overlay})
	s.rebuild()
	return s

func _key(code: int, pressed := true) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	return e

func _mouse(btn: int, pos := Vector2.ZERO, pressed := true) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = btn
	e.pressed = pressed
	e.position = pos
	return e

func _pad(btn: int) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = btn
	e.pressed = true
	return e

func _near(a: float, b: float) -> bool:
	return absf(a - b) < 0.0005

func _saved() -> Dictionary:
	var f := FileAccess.open("user://profile_test.json", FileAccess.READ)
	if f == null:
		return {}
	var txt := f.get_as_text()
	f.close()
	var j := JSON.new()
	if j.parse(txt) != OK:
		return {}
	return j.data

func _focusable_ids(s: UiScreen) -> Array:
	var out := []
	for it in s.items:
		if it.focusable:
			out.append(it.id)
	return out

## Every focusable id that arrow keys reach from the first item.
func _reach(s: UiScreen) -> Array:
	var seen := {}
	var todo := [s.focus_id]
	while not todo.is_empty():
		var id: String = todo.pop_back()
		if seen.has(id):
			continue
		seen[id] = true
		for d in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			s.focus_id = id
			s.move_focus(d)
			if not seen.has(s.focus_id):
				todo.append(s.focus_id)
	return seen.keys()

func _answer(s: UiScreen, yes: bool) -> void:
	s.rebuild()
	s.activate(s.item_by_id("modal_yes" if yes else "modal_no"))
	s.rebuild()

func _bind_key(s: SettingsScreen, action: String, code: int) -> void:
	s.set_focus("bind:%s:0" % action, true)
	s.activate(s.focused())
	s._input(_key(code))

# ---------------------------------------------------------------- opening, tabs, reachability

func test_open_tabs_backdrop_and_items() -> void:
	var s := _open(0, false)
	check(s.backdrop == "ink" and s.tab == 0, "plain settings use the ink backdrop")
	check(s.focus_id == "master_volume", "focus starts on the first row (%s)" % s.focus_id)
	var o := _open(1, true)
	check(o.backdrop == "dim" and o.tab == 1, "overlay settings use the dim backdrop (%s)" % o.backdrop)
	var tabs := 0
	for it in s.items:
		if it.group == "tab":
			tabs += 1
			check(not it.focusable, "tabs are clicked, not focused: %s" % it.id)
	check(tabs == 5, "five tabs")
	s.open({})
	s.rebuild()
	check(s.tab == 0 and not s.capturing, "re-open resets the state")

func test_every_row_reachable_by_arrows() -> void:
	for t in LAST_ROWS:
		var tab := ["audio", "video", "controls", "game", "access"].find(t)
		var s := _open(tab)
		var want: Array = LAST_ROWS[t]
		var got := []
		for it in s.items:
			if it.group == "row":
				got.append(it.id)
		check(got == want, "%s rows in order: %s" % [t, str(got)])
		# Down from the first row visits all rows in order, and one more wraps.
		var order := [s.focus_id]
		for i in want.size() - 1:
			s.move_focus(Vector2i(0, 1))
			order.append(s.focus_id)
		check(order == want, "%s: arrows down walk the list: %s" % [t, str(order)])
		s.move_focus(Vector2i(0, 1))
		check(s.focus_id == want[0], "%s: down from the last row wraps" % t)
		var reach := _reach(s)
		check(reach.size() == _focusable_ids(s).size(), "%s: all %d items reachable (%d)" % [t, _focusable_ids(s).size(), reach.size()])

func test_controls_tab_reaches_rows_and_all_cells() -> void:
	var s := _open(2)
	var n_act := Controls.actions().size()
	var cells := 0
	for it in s.items:
		if it.group == "bind":
			cells += 1
	check(cells == n_act * 3 and n_act >= 16, "a cell for every slot of every action (%d cells, %d actions)" % [cells, n_act])
	var reach := _reach(s)
	check(reach.size() == _focusable_ids(s).size(), "all %d items are reachable (%d)" % [_focusable_ids(s).size(), reach.size()])
	# With the real keys (left / right adjust a slider): down to the button, then right enters the table.
	s.set_focus("cam_sens_x", true)
	for i in 6:
		s._nav(Vector2i(0, 1))
	check(s.focus_id == "reset_controls", "down x6 from the first row reaches the reset button (%s)" % s.focus_id)
	s._nav(Vector2i(1, 0))
	check(s.focused().group == "bind", "right from the button enters the key table (%s)" % s.focus_id)
	var first := s.focus_id
	s._nav(Vector2i(1, 0))
	check(s.focus_id != first and s.focused().group == "bind", "right moves along the row to the next slot")
	s._nav(Vector2i(0, 1))
	check(s.focused().group == "bind", "down moves to the next action")

func test_pane_switch_key() -> void:
	var s := _open(2)
	s.on_alt("alt2")
	check(s.focused().group == "bind", "R jumps to the key table (%s)" % s.focus_id)
	s.on_alt("alt2")
	check(s.focused().group == "row", "R jumps back to the option rows (%s)" % s.focus_id)
	var a := _open(0)
	a.on_alt("alt2")
	check(a.focus_id == "master_volume", "R does nothing outside the Controls tab")

func test_tab_keys_wrap_and_save() -> void:
	var s := _open(0)
	s.active = true
	s.on_adjust("master_volume", -1)
	s._input(_key(KEY_E))
	check(s.tab == 1 and s.focus_id == "window_mode", "E: next tab (%d, %s)" % [s.tab, s.focus_id])
	check(_near(float(_saved()["settings"]["master_volume"]), 0.85), "changing the tab saved the profile")
	s._input(_key(KEY_Q))
	check(s.tab == 0, "Q: previous tab")
	s._input(_key(KEY_Q))
	check(s.tab == 4, "Q on the first tab wraps to the last")
	s._input(_key(KEY_E))
	check(s.tab == 0, "E on the last tab wraps to the first")
	var pad := InputEventJoypadButton.new()
	pad.button_index = JOY_BUTTON_RIGHT_SHOULDER
	pad.pressed = true
	s._input(pad)
	check(s.tab == 1, "RB: next tab")
	pad.button_index = JOY_BUTTON_LEFT_SHOULDER
	s._input(pad)
	check(s.tab == 0, "LB: previous tab")

func test_tab_remembers_focus_and_click_switches() -> void:
	var s := _open(0)
	s.set_focus("voice_volume", true)
	s.on_tab(1)
	s.on_tab(-1)
	check(s.focus_id == "voice_volume", "going back to a tab restores its focus (%s)" % s.focus_id)
	s.active = true
	var b := _mouse(MOUSE_BUTTON_LEFT, Vector2(s._tab_rect(3).get_center()))
	s._gui_input(b)
	check(s.tab == 3 and s.focus_id == "name_lang", "a click on a tab opens it and focuses its first row (%d, %s)" % [s.tab, s.focus_id])

# ---------------------------------------------------------------- values

func test_slider_adjust_changes_applies_and_clamps() -> void:
	var s := _open(0)
	check(s.on_adjust("master_volume", 1), "a slider uses left / right")
	check(_near(Profile.volume("master"), 0.95), "master +5 percent (%f)" % Profile.volume("master"))
	check(AudioBus.last != null and _near(float(AudioBus.last["master_volume"]), 0.95), "the change was applied through AudioBus")
	s.on_adjust("master_volume", 1)
	check(_near(Profile.volume("master"), 1.0), "master clamps at 100")
	check(s.on_adjust("master_volume", 1) and _near(Profile.volume("master"), 1.0), "a slider at its end stays and keeps the focus")
	for i in 25:
		s.on_adjust("music_volume", -1)
	check(_near(Profile.volume("music"), 0.0), "music clamps at 0 (%f)" % Profile.volume("music"))
	s.on_adjust("ambience_volume", -1)
	check(_near(Profile.volume("ambience"), 0.75), "ambience 80 -> 75")
	var c := _open(2)
	for i in 10:
		c.on_adjust("cam_sens_x", -1)
	check(_near(float(Profile.setting("cam_sens_x")), 0.3), "camera speed clamps at 30 percent (%f)" % float(Profile.setting("cam_sens_x")))
	for i in 30:
		c.on_adjust("cam_sens_y", 1)
	check(_near(float(Profile.setting("cam_sens_y")), 2.0), "camera speed clamps at 200 percent")
	c.on_adjust("shake", -1)
	check(_near(float(Profile.setting("shake")), 0.95), "shake steps by 5")
	for i in 30:
		c.on_adjust("hitstop", -1)
	check(_near(float(Profile.setting("hitstop")), 0.0), "hit stop can go to 0")

func test_slider_snaps_an_off_grid_value() -> void:
	Profile.set_setting("music_volume", 0.67)
	var s := _open(0)
	s.on_adjust("music_volume", 1)
	check(_near(Profile.volume("music"), 0.70), "67 percent + 1 step snaps up to 70 (%f)" % Profile.volume("music"))
	Profile.set_setting("music_volume", 0.67)
	s.on_adjust("music_volume", -1)
	check(_near(Profile.volume("music"), 0.65), "67 percent - 1 step snaps down to 65 (%f)" % Profile.volume("music"))

func test_choice_adjust_and_enter_cycle() -> void:
	var s := _open(1)
	check(s.on_adjust("window_mode", 1) and Profile.setting("window_mode") == "borderless", "right: borderless")
	s.activate(s.item_by_id("window_mode"))
	check(Profile.setting("window_mode") == "fullscreen", "Enter cycles on")
	s.activate(s.item_by_id("window_mode"))
	check(Profile.setting("window_mode") == "windowed", "Enter wraps around")
	s.on_adjust("window_mode", -1)
	check(Profile.setting("window_mode") == "fullscreen", "left wraps back")
	check(_near(float(Profile.setting("res_scale")), 0.67), "render scale starts at 67")
	s.on_adjust("res_scale", 1)
	check(_near(float(Profile.setting("res_scale")), 0.75), "67 -> 75")
	s.on_adjust("res_scale", 1)
	s.on_adjust("res_scale", 1)
	check(_near(float(Profile.setting("res_scale")), 1.0), "... -> 100")
	s.on_adjust("res_scale", 1)
	check(_near(float(Profile.setting("res_scale")), 0.5), "100 wraps to 50")
	s.on_adjust("res_scale", -1)
	check(_near(float(Profile.setting("res_scale")), 1.0), "50 wraps back to 100")
	s.on_adjust("res_scale", -1)
	check(_near(float(Profile.setting("res_scale")), 0.85), "100 -> 85")
	s.on_adjust("fps_cap", 1)
	check(int(Profile.setting("fps_cap")) == 30 and Engine.max_fps == 30, "frame limit 30 is applied (%d)" % Engine.max_fps)
	s.on_adjust("fps_cap", -1)
	check(int(Profile.setting("fps_cap")) == 0 and Engine.max_fps == 0, "left from 30 goes to Off")
	var g := _open(3)
	check(g.on_adjust("difficulty", 1) and Profile.setting("difficulty") == "hard", "default difficulty: normal -> hard")
	g.on_adjust("difficulty", 1)
	check(Profile.setting("difficulty") == "nightmare", "hard -> nightmare")
	g.on_adjust("name_lang", 1)
	check(Profile.setting("name_lang") == "both", "names: Chinese -> both")
	g.on_adjust("name_lang", 1)
	check(Profile.setting("name_lang") == "en", "both -> English")

func test_toggles_by_enter_and_click() -> void:
	var s := _open(1)
	check(not s.on_adjust("vsync", 1), "left / right on a toggle does not use the key (focus may move)")
	s.activate(s.item_by_id("vsync"))
	check(Profile.setting("vsync") == false, "Enter turns VSync off")
	s.activate(s.item_by_id("vsync"))
	check(Profile.setting("vsync") == true, "and on again")
	s.activate(s.item_by_id("show_fps"))
	check(Profile.setting("show_fps") == true, "Show FPS on")
	s.active = true
	var r := s.item_by_id("vsync").rect
	s._gui_input(_mouse(MOUSE_BUTTON_LEFT, r.get_center()))
	check(Profile.setting("vsync") == false and s.focus_id == "vsync", "a click toggles and focuses")
	var c := _open(2)
	c.activate(c.item_by_id("invert_x"))
	c.activate(c.item_by_id("invert_y"))
	check(Profile.setting("invert_x") == true and Profile.setting("invert_y") == true, "invert X and Y")
	var g := _open(3)
	g.activate(g.item_by_id("damage_numbers"))
	g.activate(g.item_by_id("tutorial_hints"))
	check(Profile.setting("damage_numbers") == true and Profile.setting("tutorial_hints") == false, "damage numbers on, tutorial hints off")

func test_alt_resets_a_row_to_its_default() -> void:
	var s := _open(0)
	Profile.set_setting("master_volume", 0.2)
	s.set_focus("master_volume", true)
	s.on_alt("alt")
	check(_near(Profile.volume("master"), 0.9), "F puts a slider back to its default (%f)" % Profile.volume("master"))
	var v := _open(1)
	v.on_adjust("window_mode", 1)
	v.set_focus("window_mode", true)
	v.on_alt("alt")
	check(Profile.setting("window_mode") == "windowed", "F puts a choice back to its default")

func test_sounds() -> void:
	var log := SettingsSfxLog.new()
	UiSound.sfx = log
	var s := _open(0)
	log.keys.clear()
	s.on_adjust("master_volume", -1)
	check(log.count("ui_slider") == 1, "a slider step plays ui_slider (%s)" % str(log.keys))
	s.on_adjust("sfx_volume", -1)
	check(log.count("ui_confirm") == 1, "the effects slider plays the sample ui_confirm (%s)" % str(log.keys))
	for i in 25:
		s.on_adjust("voice_volume", 1)
	var n := log.count("ui_slider")
	s.on_adjust("voice_volume", 1)
	check(log.count("ui_slider") == n, "no sound when the slider is already at its end")
	var v := _open(1)
	log.keys.clear()
	v.activate(v.item_by_id("vsync"))
	v.activate(v.item_by_id("vsync"))
	check(log.keys == ["ui_toggle_off", "ui_toggle_on"], "toggle sounds (%s)" % str(log.keys))
	v.on_tab(1)
	check(log.count("ui_tab") == 1, "ui_tab on a tab change")
	UiSound.sfx = null

# ---------------------------------------------------------------- mouse

func test_slider_mouse_drag() -> void:
	var s := _open(0)
	s.active = true
	var it := s.item_by_id("master_volume")
	var tr := s._track_rect(it.rect)
	var y := tr.get_center().y
	var mid := _mouse(MOUSE_BUTTON_LEFT, Vector2(tr.position.x + tr.size.x * 0.5, y))
	check(s.on_mouse(mid, mid.position), "a press on the track is taken")
	check(_near(Profile.volume("master"), 0.5), "press in the middle: 50 percent (%f)" % Profile.volume("master"))
	var mv := InputEventMouseMotion.new()
	mv.position = Vector2(tr.position.x + tr.size.x * 0.25, y + 30.0)
	check(s.on_mouse(mv, mv.position), "motion while dragging is taken")
	check(_near(Profile.volume("master"), 0.25), "drag to a quarter (%f)" % Profile.volume("master"))
	mv.position = Vector2(tr.position.x - 200.0, y)
	s.on_mouse(mv, mv.position)
	check(_near(Profile.volume("master"), 0.0), "drag past the left end clamps to 0")
	mv.position = Vector2(tr.end.x + 300.0, y)
	s.on_mouse(mv, mv.position)
	check(_near(Profile.volume("master"), 1.0), "drag past the right end clamps to 100")
	var up := _mouse(MOUSE_BUTTON_LEFT, mv.position, false)
	check(s.on_mouse(up, up.position), "release ends the drag")
	mv.position = Vector2(tr.position.x + 10.0, y)
	check(not s.on_mouse(mv, mv.position) and _near(Profile.volume("master"), 1.0), "motion after the release does nothing")
	check(s.focus_id == "master_volume", "the dragged slider has the focus")
	var off := _mouse(MOUSE_BUTTON_LEFT, Vector2(300.0, 20.0))
	check(not s.on_mouse(off, off.position), "a press outside any row is not taken")

func test_choice_arrow_click() -> void:
	var s := _open(1)
	s.active = true
	var it := s.item_by_id("fps_cap")
	var z := s._choice_rect(it.rect)
	s._gui_input(_mouse(MOUSE_BUTTON_LEFT, Vector2(z.position.x + 20.0, z.get_center().y)))
	check(int(Profile.setting("fps_cap")) == 144, "left arrow: previous (Off wraps to 144)")
	s._gui_input(_mouse(MOUSE_BUTTON_LEFT, Vector2(z.end.x - 20.0, z.get_center().y)))
	check(int(Profile.setting("fps_cap")) == 0, "right arrow: next")
	s._gui_input(_mouse(MOUSE_BUTTON_LEFT, Vector2(z.get_center().x, z.get_center().y)))
	check(int(Profile.setting("fps_cap")) == 30, "a click on the value cycles forward")

# ---------------------------------------------------------------- back and save

func test_back_saves_and_emits() -> void:
	var s := _open(0)
	var got := []
	s.back_requested.connect(func(): got.append(1))
	s.on_adjust("voice_volume", -1)
	s.on_back()
	check(got == [1], "back_requested was emitted")
	check(_near(float(_saved()["settings"]["voice_volume"]), 0.85), "the profile was saved before back_requested")
	var t := _open(2)
	t.activate(t.item_by_id("invert_x"))
	s.active = true
	t.active = true
	t.back_requested.connect(func(): got.append(2))
	t._input(_key(KEY_ESCAPE))
	check(got == [1, 2] and _saved()["settings"]["invert_x"] == true, "Esc goes back and saves")

# ---------------------------------------------------------------- key capture

func test_capture_starts_and_blocks_the_menu() -> void:
	var s := _open(2)
	s.active = true
	s.set_focus("bind:heavy:0", true)
	s.activate(s.focused())
	check(s.capturing and s._cap_action == "heavy" and s._cap_slot == 0, "Enter on a cell starts capture mode")
	Input.test_set_key(KEY_S, true)
	s._poll_nav(0.016)
	check(s.focus_id == "bind:heavy:0", "no menu navigation while capturing")
	s._input(_key(KEY_E))
	check(s.tab == 2, "tab keys do not change the tab while capturing")
	Input.test_clear()

func test_capture_stores_a_key_binding() -> void:
	var s := _open(2)
	s.active = true
	_bind_key(s, "heavy", KEY_H)
	check(not s.capturing, "capture ends after a binding")
	check(Controls.slot_label("heavy", 0) == "H", "heavy is now H (%s)" % Controls.slot_label("heavy", 0))
	check(Controls.slot_label("light", 0) == "J", "light is unchanged")
	var b: Dictionary = Profile.setting("bindings")
	check(b.has("heavy") and int(b["heavy"][0]["code"]) == KEY_H, "the binding is stored in the profile settings")
	check(s.focus_id == "bind:heavy:0", "focus stays on the cell")
	check(s._notice != "", "a notice tells what happened")

func test_capture_other_classes_and_noise() -> void:
	var s := _open(2)
	s.active = true
	s.set_focus("bind:jump:2", true)
	s.activate(s.focused())
	var weak := InputEventJoypadMotion.new()
	weak.axis = JOY_AXIS_LEFT_X
	weak.axis_value = 0.3
	s._input(weak)
	var mm := InputEventMouseMotion.new()
	mm.relative = Vector2(20.0, 0.0)
	s._input(mm)
	s._input(_key(KEY_H, false))
	var echo := _key(KEY_H)
	echo.echo = true
	s._input(echo)
	s._input(_mouse(MOUSE_BUTTON_LEFT, Vector2(100.0, 100.0)))
	check(s.capturing, "stick noise, mouse motion, key release, key repeat, and a click outside the mouse column are ignored")
	s._input(_pad(JOY_BUTTON_DPAD_UP))
	check(not s.capturing and Controls.slot_label("jump", 2) == "D-Pad Up", "a gamepad button binds to the pad slot (%s)" % Controls.slot_label("jump", 2))
	check(Controls.slot_label("jump", 0) == "Space", "the key slot of jump is untouched")
	s.set_focus("bind:cam_up:2", true)
	s.activate(s.focused())
	var strong := InputEventJoypadMotion.new()
	strong.axis = JOY_AXIS_TRIGGER_RIGHT
	strong.axis_value = 1.0
	s._input(strong)
	check(not s.capturing and Controls.slot_label("cam_up", 2) == "RT", "a trigger (axis) binds (%s)" % Controls.slot_label("cam_up", 2))
	s.set_focus("bind:jump:1", true)
	s.activate(s.focused())
	s._input(_mouse(MOUSE_BUTTON_MIDDLE, Vector2(5.0, 5.0)))
	check(not s.capturing and Controls.slot_label("jump", 1) == "MMB", "a click binds in the mouse column (%s)" % Controls.slot_label("jump", 1))

func test_capture_escape_cancels() -> void:
	var s := _open(2)
	s.active = true
	var got := []
	s.back_requested.connect(func(): got.append(1))
	s.set_focus("bind:heavy:0", true)
	s.activate(s.focused())
	s._input(_key(KEY_ESCAPE))
	check(not s.capturing and got.is_empty(), "Esc cancels the capture and does not leave the screen")
	check(Controls.slot_label("heavy", 0) == "K", "nothing changed")
	s._input(_key(KEY_ESCAPE))
	check(got == [1], "a second Esc goes back")

func test_capture_rejected_input_keeps_waiting() -> void:
	var s := _open(2)
	s.active = true
	s.set_focus("bind:move_left:1", true)
	s.activate(s.focused())
	s._cap_block = 0.0
	s._input(_mouse(MOUSE_BUTTON_MIDDLE, Vector2(5.0, 5.0)))
	check(s.capturing, "the engine refuses a mouse button for a move action: capture goes on")
	check(s._cap_msg.contains("cannot be used"), "and a message says why (%s)" % s._cap_msg)
	check(Controls.slot_label("move_left", 1) == "-", "the slot is still empty")
	s._cap_block = 0.0
	s._input(_mouse(MOUSE_BUTTON_MIDDLE, Vector2(5.0, 5.0)))
	s.tick(0.5)
	check(s._cap_block <= 0.0, "the flood guard counts down")

func test_same_binding_is_not_a_conflict() -> void:
	var s := _open(2)
	s.active = true
	_bind_key(s, "light", KEY_J)
	check(not s.capturing and not s.modal_open() and Controls.slot_label("light", 0) == "J", "pressing the key that the action already has changes nothing")

func test_conflict_asks_and_swaps() -> void:
	var s := _open(2)
	s.active = true
	_bind_key(s, "heavy", KEY_J)
	check(s.modal_open() and not s.capturing, "J is used by light: a question opens")
	check(String(s._modal["body"]) == "Already used by Light attack. Swap?", "the question names the other action (%s)" % String(s._modal["body"]))
	check(Controls.slot_label("heavy", 0) == "K" and Controls.slot_label("light", 0) == "J", "nothing changes before the answer")
	_answer(s, true)
	check(Controls.slot_label("heavy", 0) == "J" and Controls.slot_label("light", 0) == "K", "swapped: heavy J, light K (%s, %s)" % [Controls.slot_label("heavy", 0), Controls.slot_label("light", 0)])
	check(Controls.conflicts(_key(KEY_J)) == "heavy", "no input is used twice")
	var b: Dictionary = Profile.setting("bindings")
	check(int(b["light"][0]["code"]) == KEY_K and int(b["heavy"][0]["code"]) == KEY_J, "the swap is stored in the profile")

func test_conflict_cancel_changes_nothing() -> void:
	var s := _open(2)
	s.active = true
	_bind_key(s, "heavy", KEY_J)
	_answer(s, false)
	check(Controls.slot_label("heavy", 0) == "K" and Controls.slot_label("light", 0) == "J", "Cancel keeps both bindings")
	check(not s.capturing and not s.modal_open(), "and ends the capture")

func test_swap_that_the_engine_refuses_is_undone() -> void:
	var s := _open(2)
	s.active = true
	# Pause may hold Esc, but light may not: swapping pause (Esc) with musou (L) must fail as a whole.
	_bind_key(s, "pause", KEY_L)
	check(s.modal_open(), "L is used by musou")
	_answer(s, true)
	check(Controls.slot_label("pause", 0) == "Esc" and Controls.slot_label("musou", 0) == "L", "nothing changed (%s, %s)" % [Controls.slot_label("pause", 0), Controls.slot_label("musou", 0)])
	check(s._notice.contains("Nothing changed"), "a notice says so (%s)" % s._notice)

func test_swap_with_an_empty_slot_takes_the_input() -> void:
	var s := _open(2)
	s.active = true
	s.set_focus("bind:jump:1", true)
	s.activate(s.focused())
	s._input(_mouse(MOUSE_BUTTON_LEFT, Vector2(5.0, 5.0)))
	check(s.modal_open(), "LMB is used by light")
	_answer(s, true)
	check(Controls.slot_label("jump", 1) == "LMB" and Controls.slot_label("light", 1) == "-", "jump takes LMB, light has no mouse button now")

func test_reset_one_action_and_all() -> void:
	var s := _open(2)
	s.active = true
	_bind_key(s, "light", KEY_H)
	check(Controls.slot_label("light", 0) == "H", "light is H")
	s.set_focus("bind:light:0", true)
	s.on_alt("alt")
	check(Controls.slot_label("light", 0) == "J", "F restores the default of the focused action")
	check(int((Profile.setting("bindings") as Dictionary)["light"][0]["code"]) == KEY_J, "and stores it")
	# Reset gives J back to light, so an action that holds J loses it.
	_bind_key(s, "heavy", KEY_J)
	_answer(s, true)
	s.set_focus("bind:light:0", true)
	s.on_alt("alt")
	check(Controls.slot_label("light", 0) == "J" and Controls.slot_label("heavy", 0) == "-", "an action that held the default input of the reset one loses it (%s, %s)" % [Controls.slot_label("light", 0), Controls.slot_label("heavy", 0)])
	_bind_key(s, "jump", KEY_H)
	s.set_focus("reset_controls", true)
	s.activate(s.focused())
	check(s.modal_open(), "Reset all controls asks first")
	_answer(s, true)
	check(Controls.slot_label("jump", 0) == "Space" and Controls.slot_label("heavy", 0) == "K", "all controls are back to default")
	var b: Dictionary = Profile.setting("bindings")
	check(int(b["jump"][0]["code"]) == KEY_SPACE, "the profile has the defaults")
	s.set_focus("reset_controls", true)
	s.activate(s.focused())
	_answer(s, false)
	check(not s.modal_open(), "Keep answers no")

# ---------------------------------------------------------------- game tab

func test_show_tutorial_again_clears_the_seen_flags() -> void:
	Profile.mark_seen("tutorial_move")
	Profile.mark_seen("tutorial_musou")
	Profile.mark_seen("intro_done")
	var s := _open(3)
	s.activate(s.item_by_id("tutorial_reset"))
	check(not Profile.seen("tutorial_move") and not Profile.seen("tutorial_musou"), "tutorial flags are cleared")
	check(Profile.seen("intro_done"), "other flags stay")
	check(s._notice != "", "a notice confirms")

func test_reset_progress_needs_two_different_answers() -> void:
	Profile.add_gold(500)
	Profile.set_setting("master_volume", 0.3)
	var s := _open(3)
	s.set_focus("reset_progress", true)
	s.activate(s.focused())
	check(s.modal_open() and String(s._modal["id"]) == "reset1", "first question")
	var q1 := String(s._modal["title"])
	_answer(s, false)
	check(Profile.gold() == 500 and not s.modal_open(), "No keeps the progress")
	s.activate(s.focused())
	_answer(s, true)
	check(s.modal_open() and String(s._modal["id"]) == "reset2", "Yes opens a second question")
	check(String(s._modal["title"]) != q1 and String(s._modal["body"]) != "", "the second question is a different one (%s / %s)" % [q1, String(s._modal["title"])])
	check(Profile.gold() == 500, "nothing erased yet")
	_answer(s, false)
	check(Profile.gold() == 500, "No on the second question keeps the progress")
	s.activate(s.focused())
	_answer(s, true)
	_answer(s, true)
	check(Profile.gold() == 0, "two yes answers erase the progress")
	check(_near(Profile.volume("master"), 0.3), "settings stay")
	check(_saved()["gold"] == 0, "and the erased profile was saved")

func test_unlock_all_switch() -> void:
	var s := _open(3)
	check(Profile.setting("unlock_all") == false, "off by default")
	var locked := ""
	for id in Profile.playable_ids():
		if not Profile.hero_unlocked(id):
			locked = id
	check(locked != "", "a locked hero exists to test with")
	s.activate(s.item_by_id("unlock_all"))
	check(Profile.setting("unlock_all") == true, "Enter turns the switch on")
	check(locked == "" or Profile.hero_unlocked(locked), "all heroes are open now (%s)" % locked)
	var cids := GameData.campaign_ids()
	check(cids.is_empty() or Profile.campaign_unlocked(cids[cids.size() - 1]), "all campaigns are open now")
	s.activate(s.item_by_id("unlock_all"))
	check(locked == "" or not Profile.hero_unlocked(locked), "off again: the hero is locked again")
	var item := s.item_by_id("unlock_all")
	check(item.rect.end.y <= 986.0 and s.item_by_id("reset_progress").rect.end.y <= 986.0, "the seventh row stays above the footer")

# ---------------------------------------------------------------- access tab

func test_access_palettes_and_colorblind_toggle() -> void:
	var s := _open(4)
	check(not Profile.colorblind(), "opening the tab does not change the setting")
	check(s._pal_std.size() == 2 and s._pal_cb.size() == 2, "both palettes were read")
	check(s._pal_std[0] != s._pal_cb[0] and s._pal_std[1] != s._pal_cb[1], "the two modes differ")
	check(s._pal_cb[1] == Color(1.0, 0.62, 0.1), "color blind enemy color is Profile.team_color(1)")
	s.activate(s.item_by_id("colorblind"))
	check(Profile.colorblind() and Profile.team_color(0) == s._pal_cb[0], "the toggle switches the mode")
	s.open({"tab": 4})
	s.rebuild()
	check(Profile.colorblind() and s._pal_std[0] == Color(0.35, 0.72, 1.0), "re-opening with color blind on still shows the standard colors (%s)" % str(s._pal_std[0]))
	var rows := []
	for it in s.items:
		if it.group == "row":
			rows.append(it.id)
	check(rows == ["colorblind", "tutorial_hints"], "access rows: color blind and tutorial hints")

# ---------------------------------------------------------------- drawing

func test_every_tab_draws_and_nothing_leaves_the_stage() -> void:
	for tab in 5:
		var s := _open(tab, tab % 2 == 0)
		s._draw()
		check(s.test_call_count() > 100, "tab %d draws (%d calls)" % [tab, s.test_call_count()])
		for it in s.items:
			var r := it.rect
			check(r.position.x >= 0.0 and r.position.y >= 0.0 and r.end.x <= 1920.0 and r.end.y <= 1080.0, "tab %d item %s is on the stage" % [tab, it.id])
	var c := _open(2)
	c.set_focus("bind:heavy:0", true)
	c.activate(c.focused())
	c._draw()
	var texts := c.test_texts()
	check(texts.has("Press a key or button..."), "the capture box is drawn")
	var m := _open(2)
	m.show_modal("swap", "Already used", "Already used by Light attack. Swap?", "Swap", "Cancel")
	m.rebuild()
	m._draw()
	check(m.test_texts().has("Swap") and m.test_texts().has("Camera speed X"), "the rows stay visible behind a modal")

func test_ultrawide_and_narrow_windows() -> void:
	for sz in [Vector2(2580.0, 1080.0), Vector2(1920.0, 1440.0), Vector2(1280.0, 720.0)]:
		var s := SettingsScreen.new()
		s.size = sz
		s.open({"tab": 2})
		s.rebuild()
		s._draw()
		check(s.stage.size == UiStyle.STAGE and s.test_call_count() > 100, "draws in %s" % str(sz))

# ---------------------------------------------------------------- pause screen

func _pause(ctx := {}) -> PauseScreen:
	var s := PauseScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.open(ctx)
	s.rebuild()
	return s

func _pause_ctx() -> Dictionary:
	return {
		"cfg": {"mode": "campaign", "campaign": "changban", "hero": "zhao_yun", "weapon": 0, "difficulty": "hard", "level": 7},
		"hero": GameData.hero("zhao_yun"),
		"hud": {"objectives": [
			{"id": "b", "text": "Side task", "main": false, "done": false, "progress": 0.5, "label": "1/2"},
			{"id": "a", "text": "Main task", "main": true, "done": true, "progress": 1.0, "label": ""}], "time_left": 125.0},
	}

func test_pause_buttons_and_default_focus() -> void:
	var s := _pause(_pause_ctx())
	check(s.backdrop == "dim", "pause uses the dim backdrop")
	check(s.focus_id == "resume", "Resume has the focus")
	var ids := []
	for it in s.items:
		ids.append(it.id)
	check(ids == ["resume", "restart", "settings", "quit"], "four buttons in order (%s)" % str(ids))
	var order := [s.focus_id]
	for i in 3:
		s.move_focus(Vector2i(0, 1))
		order.append(s.focus_id)
	check(order == ids, "arrows reach every button (%s)" % str(order))
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "resume", "down from the last wraps")

func test_pause_emits_the_right_targets() -> void:
	var s := _pause(_pause_ctx())
	var got := []
	s.go.connect(func(target, _data): got.append(target))
	s.activate(s.item_by_id("resume"))
	check(got == ["resume"], "Resume: go(resume) (%s)" % str(got))
	s.activate(s.item_by_id("settings"))
	check(got == ["resume", "settings"], "Settings: go(settings), no question")
	check(not s.modal_open(), "no modal for settings")

func test_pause_restart_and_quit_ask_first() -> void:
	var s := _pause(_pause_ctx())
	var got := []
	s.go.connect(func(target, _data): got.append(target))
	s.set_focus("restart", true)
	s.activate(s.focused())
	check(s.modal_open() and got.is_empty(), "Restart asks first")
	check(String(s._modal["body"]) == "Your progress in this battle is lost." and String(s._modal["no"]) == "Stay", "restart text")
	_answer(s, false)
	check(got.is_empty() and s.focus_id == "restart", "Stay: nothing emitted, focus returns (%s)" % s.focus_id)
	s.activate(s.focused())
	_answer(s, true)
	check(got == ["restart"], "Yes: go(restart) (%s)" % str(got))
	s.set_focus("quit", true)
	s.activate(s.focused())
	check(s.modal_open() and String(s._modal["title"]) == "Leave the battle?" and String(s._modal["yes"]) == "Leave", "Quit asks 'Leave the battle?'")
	_answer(s, false)
	check(got == ["restart"], "Stay on quit emits nothing")
	s.activate(s.focused())
	_answer(s, true)
	check(got == ["restart", "quit"], "Leave: go(quit) (%s)" % str(got))

func test_pause_back_key_resumes() -> void:
	var s := _pause(_pause_ctx())
	s.active = true
	var got := []
	s.go.connect(func(target, _data): got.append(target))
	s._input(_key(KEY_ESCAPE))
	check(got == ["resume"], "Esc resumes (%s)" % str(got))
	var pad := InputEventJoypadButton.new()
	pad.button_index = JOY_BUTTON_B
	pad.pressed = true
	s._input(pad)
	check(got == ["resume", "resume"], "B resumes")
	s.set_focus("quit", true)
	s.activate(s.focused())
	s.rebuild()
	s._input(_key(KEY_ESCAPE))
	check(got == ["resume", "resume"] and not s.modal_open(), "Esc inside a question answers No and does not resume")
	s.active = true
	s._gui_input(_mouse(MOUSE_BUTTON_RIGHT, Vector2(900.0, 500.0)))
	check(got == ["resume", "resume", "resume"], "right click resumes")

func test_pause_with_missing_data_does_not_crash() -> void:
	var datas: Array = [{}, {"cfg": {}, "hud": {}, "hero": {}}, {"cfg": 5, "hud": "x", "hero": null},
		{"hud": {"objectives": [{}, 3, {"text": "no keys"}], "time_left": "soon"}, "hero": {"moves": {"L1": {}, "H1": 4}}},
		{"cfg": {"campaign": "no_such_campaign", "difficulty": "legendary", "level": "x"}, "hero": "no_such_hero"}]
	for d in datas:
		var s := _pause(d)
		s._draw()
		check(s.test_call_count() > 60, "draws with %s (%d calls)" % [str(d).substr(0, 50), s.test_call_count()])
		check(s.items.size() == 4, "four buttons")

func test_pause_shows_what_the_hud_says() -> void:
	var s := _pause(_pause_ctx())
	s._draw()
	var texts := s.test_texts()
	check(texts.has("Main task") and texts.has("Side task"), "objective texts")
	check(texts.has("1/2") and texts.has("2:05"), "progress label and time left (%s)" % str(texts.filter(func(x): return x.contains(":"))))
	check(s._objs[0]["id"] == "a" and s._objs[1]["id"] == "b", "main objectives come first")
	check(texts.has("Dawn Cut") and texts.has("Dragon Pierces Cloud") and texts.has("Sky-Dragon Descent"), "moves of the hero are listed")
	check(texts.has("Light") or texts.has("LIGHT"), "groups")
	var e := _pause({"cfg": {"campaign": "changban", "difficulty": "easy"}, "hero": GameData.hero("zhao_yun"), "hud": {"objectives": [], "time_left": -1.0}})
	e._draw()
	check(not e.test_texts().has("Time left"), "no time row when time_left is negative")
	check(e.test_texts().has("No objectives yet."), "empty objectives text")
	var h := _pause({"hero": {"moves": {"L1": {"name": "Only move"}, "MF": {"name": "Finisher"}}}})
	h._draw()
	check(h.test_texts().has("Only move") and h.test_texts().has("Finisher"), "only the moves that exist are listed")
	check(not h.test_texts().has("H1"), "no row for a missing move")

func test_pause_keys_follow_the_bindings() -> void:
	var keys := UiText.move_keys("H3")
	check(keys == "J J K", "H3 with default keys: %s" % keys)
	var s := _open(2)
	s.active = true
	_bind_key(s, "heavy", KEY_H)
	check(UiText.move_keys("H3") == "J J H", "H3 after rebinding heavy: %s" % UiText.move_keys("H3"))
