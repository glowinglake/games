extends RefCounted
## UiNav: held directions, tab / alt keys, glyph labels.

func _key(code: int) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.keycode = code
	e.pressed = true
	return e

func _pad(button: int) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = button
	e.pressed = true
	return e

func test_held() -> void:
	Input.test_clear()
	check(UiNav.held() == Vector2i.ZERO, "nothing held")
	Input.test_set_key(KEY_A, true)
	check(UiNav.held() == Vector2i(-1, 0), "A is left")
	Input.test_set_key(KEY_W, true)
	check(UiNav.held() == Vector2i(-1, -1), "A + W")
	Input.test_set_key(KEY_D, true)
	check(UiNav.held() == Vector2i(0, -1), "left and right cancel")
	Input.test_clear()
	Input.test_set_action("ui_down", true)
	check(UiNav.held() == Vector2i(0, 1), "ui_down action")
	Input.test_clear()
	Input.test_set_key(KEY_RIGHT, true)
	check(UiNav.held() == Vector2i(1, 0), "arrow keys go through the ui_right action")
	Input.test_clear()

func test_tab_dir() -> void:
	check(UiNav.tab_dir(_key(KEY_Q)) == -1 and UiNav.tab_dir(_key(KEY_PAGEUP)) == -1, "previous")
	check(UiNav.tab_dir(_key(KEY_E)) == 1 and UiNav.tab_dir(_key(KEY_PAGEDOWN)) == 1, "next")
	check(UiNav.tab_dir(_key(KEY_TAB)) == 1, "Tab is next")
	var st := _key(KEY_TAB)
	st.shift_pressed = true
	check(UiNav.tab_dir(st) == -1, "Shift+Tab is previous")
	check(UiNav.tab_dir(_pad(JOY_BUTTON_LEFT_SHOULDER)) == -1 and UiNav.tab_dir(_pad(JOY_BUTTON_RIGHT_SHOULDER)) == 1, "shoulder buttons")
	check(UiNav.tab_dir(_key(KEY_X)) == 0 and UiNav.tab_dir(_pad(JOY_BUTTON_A)) == 0, "other keys")
	var echo := _key(KEY_E)
	echo.echo = true
	check(UiNav.tab_dir(echo) == 0, "echo is ignored")
	var rel := _key(KEY_E)
	rel.pressed = false
	check(UiNav.tab_dir(rel) == 0, "release is ignored")

func test_alt_kind() -> void:
	check(UiNav.alt_kind(_key(KEY_F)) == "alt" and UiNav.alt_kind(_key(KEY_R)) == "alt2", "keys")
	check(UiNav.alt_kind(_pad(JOY_BUTTON_X)) == "alt" and UiNav.alt_kind(_pad(JOY_BUTTON_Y)) == "alt2", "buttons")
	check(UiNav.alt_kind(_key(KEY_G)) == "", "none")

func test_glyphs_and_pad_mode() -> void:
	UiNav.pad_mode = false
	check(UiNav.glyph("ok") == "Enter" and UiNav.glyph("back") == "Esc" and UiNav.glyph("tab") == "Q E", "keyboard")
	check(UiNav.glyph("move") == "↑ ↓" and UiNav.glyph("adjust") == "◄ ►", "move and adjust")
	UiNav.note_event(_pad(JOY_BUTTON_A))
	check(UiNav.pad_mode, "a pad button switches to pad mode")
	check(UiNav.glyph("ok") == "A" and UiNav.glyph("back") == "B" and UiNav.glyph("tab") == "LB RB" and UiNav.glyph("alt") == "X" and UiNav.glyph("move") == "D-pad", "pad labels")
	UiNav.note_event(_key(KEY_A))
	check(not UiNav.pad_mode, "a key switches back")
	var m := InputEventJoypadMotion.new()
	m.axis_value = 0.2
	UiNav.note_event(m)
	check(not UiNav.pad_mode, "a small stick movement is ignored")
	m.axis_value = -0.9
	UiNav.note_event(m)
	check(UiNav.pad_mode, "a big stick movement counts")
	UiNav.pad_mode = false
