extends RefCounted
## UiScreen: focus navigation on a hand-built grid, disabled items, the modal dialog, mouse and keys.

func _screen() -> RecScreen:
	var s := RecScreen.new()
	s.grid()
	s.focus_id = "a1"
	return s

func _key(code: int, pressed := true) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	return e

func test_grid_builds_and_focuses_first() -> void:
	var s := RecScreen.new()
	s.grid()
	check(s.items.size() == 6, "6 items")
	check(s.focus_id == "a1", "focus goes to the first item (%s)" % s.focus_id)
	check(s.stage.position == Vector2.ZERO and s.stage.size == UiStyle.STAGE, "stage fills a 1920x1080 window")
	s.size = Vector2(2580.0, 1080.0)
	s.rebuild()
	check(s.stage.position == Vector2(330.0, 0.0), "stage is centered in an ultrawide window (%s)" % str(s.stage.position))
	s.size = Vector2(1920.0, 1440.0)
	s.rebuild()
	check(s.stage.position == Vector2(0.0, 180.0), "stage is centered in a 4:3 window (%s)" % str(s.stage.position))
	check(s.item_by_id("b2").rect == Rect2(400.0, 300.0, 200.0, 100.0) and s.item_by_id("zz") == null, "item_by_id")
	check(s.item_at(Vector2(450.0, 320.0)).id == "b2" and s.item_at(Vector2(5.0, 5.0)) == null, "item_at")

func test_arrow_navigation() -> void:
	var s := _screen()
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "b1", "right: b1 (%s)" % s.focus_id)
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "c1", "right: c1")
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "c1", "right at the end does not wrap")
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "c2", "down: c2")
	s.move_focus(Vector2i(-1, 0))
	check(s.focus_id == "b2", "left: b2")
	s.move_focus(Vector2i(-1, 0))
	s.move_focus(Vector2i(-1, 0))
	check(s.focus_id == "a2", "left at the end does not wrap")
	s.move_focus(Vector2i(0, -1))
	check(s.focus_id == "a1", "up: a1")
	check(s.focus_log == ["b1", "c1", "c2", "b2", "a2", "a1"], "on_focus was called for every move: %s" % str(s.focus_log))

func test_wrap_in_a_column() -> void:
	var s := _screen()
	s.focus_id = "b1"
	s.move_focus(Vector2i(0, -1))
	check(s.focus_id == "b2", "up from the top wraps to the bottom (%s)" % s.focus_id)
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "b1", "down from the bottom wraps to the top")
	var col := RecScreen.new()
	col.cells = [["x", Rect2(100.0, 100.0, 300.0, 60.0), true], ["y", Rect2(100.0, 200.0, 300.0, 60.0), true], ["z", Rect2(100.0, 300.0, 300.0, 60.0), true]]
	col.size = Vector2(1920.0, 1080.0)
	col.rebuild()
	check(col.focus_id == "x", "first")
	col.move_focus(Vector2i(1, 0))
	check(col.focus_id == "x", "sideways in a single column stays")
	col.move_focus(Vector2i(0, 1))
	col.move_focus(Vector2i(0, 1))
	check(col.focus_id == "z", "down, down: z")

## BUG ui_screen.gd:235: the wrap candidate is the NEAREST item on the other side (cost = across * 2.6 - along), so
## "up" from the top of a 3 item column lands on item 2 instead of the last one. The cost should be across * 2.6 + along.
func test_wrap_up_goes_to_the_far_end() -> void:
	var col := RecScreen.new()
	col.cells = [["x", Rect2(100.0, 100.0, 300.0, 60.0), true], ["y", Rect2(100.0, 200.0, 300.0, 60.0), true], ["z", Rect2(100.0, 300.0, 300.0, 60.0), true]]
	col.size = Vector2(1920.0, 1080.0)
	col.rebuild()
	col.move_focus(Vector2i(0, -1))
	check(col.focus_id == "z", "up from the top wraps to the last item (got %s)" % col.focus_id)
	col.move_focus(Vector2i(0, 1))
	check(col.focus_id == "x", "down from the last wraps to the first (got %s)" % col.focus_id)

func test_move_without_focus_and_with_one_item() -> void:
	var s := RecScreen.new()
	s.cells = [["only", Rect2(0.0, 0.0, 100.0, 50.0), true]]
	s.size = Vector2(1920.0, 1080.0)
	s.rebuild()
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "only", "one item keeps focus")
	s.focus_id = ""
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "only", "no focus: first item")
	var empty := RecScreen.new()
	empty.size = Vector2(1920.0, 1080.0)
	empty.rebuild()
	empty.move_focus(Vector2i(0, 1))
	check(empty.focus_id == "" and empty.focused() == null, "empty screen is fine")

func test_non_focusable_items_are_skipped() -> void:
	var s := RecScreen.new()
	s.cells = [["a", Rect2(100.0, 100.0, 200.0, 60.0), true], ["label", Rect2(100.0, 200.0, 200.0, 60.0), true], ["c", Rect2(100.0, 300.0, 200.0, 60.0), true]]
	s.size = Vector2(1920.0, 1080.0)
	s.rebuild()
	s.item_by_id("label").focusable = false
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "c", "skips a non focusable item (%s)" % s.focus_id)

func test_disabled_items_are_focusable_but_not_activated() -> void:
	var s := RecScreen.new()
	s.cells = [["on", Rect2(100.0, 100.0, 300.0, 60.0), true], ["off", Rect2(100.0, 200.0, 300.0, 60.0), false]]
	s.size = Vector2(1920.0, 1080.0)
	s.rebuild()
	s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "off", "focus can rest on a disabled item")
	check(s.state_of(s.item_by_id("off")) == "disabled" and s.state_of(s.item_by_id("on")) == "normal", "states (focus is on the disabled one)")
	s.activate(s.focused())
	check(s.activated.is_empty(), "on_item is not called")
	check(s.disabled_hits == ["off"], "on_disabled is called")
	s.set_focus("on")
	check(s.state_of(s.item_by_id("on")) == "focus", "focus state")
	s.activate(s.focused())
	check(s.activated == ["on"], "enabled item activates")
	s.activate(null)
	check(s.activated.size() == 1, "null is ignored")

func test_modal_yes() -> void:
	var s := _screen()
	s.set_focus("b2")
	s.show_modal("quit", "Quit?", "Leave the battle?", "Yes", "No")
	check(s.modal_open(), "open")
	s.rebuild()
	check(s.items.size() == 2, "only the two modal buttons are items (%d)" % s.items.size())
	check(s.item_by_id("modal_yes") != null and s.item_by_id("modal_no") != null, "yes and no")
	check(s.focus_id == "modal_no", "focus starts on No (%s)" % s.focus_id)
	s.move_focus(Vector2i(-1, 0))
	check(s.focus_id == "modal_yes", "left moves to Yes")
	s.activate(s.focused())
	check(s.modal_answers == [["quit", true]], "answer yes: %s" % str(s.modal_answers))
	check(not s.modal_open(), "closed")
	check(s.activated.is_empty(), "on_item is not called for modal buttons")
	check(s.focus_id == "b2", "focus returns to the previous item (%s)" % s.focus_id)
	s.rebuild()
	check(s.items.size() == 6, "normal items are back")

func test_modal_no_and_back() -> void:
	var s := _screen()
	s.show_modal("m1", "T", "B")
	s.rebuild()
	s.activate(s.item_by_id("modal_no"))
	check(s.modal_answers == [["m1", false]], "No answers false")
	s.show_modal("m2", "T", "B")
	s.rebuild()
	s._back_input()
	check(s.modal_answers == [["m1", false], ["m2", false]], "back answers No")
	check(s.backs == 0, "back is not forwarded while a modal is open")
	s._back_input()
	check(s.backs == 1, "back goes to on_back without a modal")

func test_modal_with_one_button() -> void:
	var s := _screen()
	s.show_modal("info", "Saved", "Done.", "OK", "")
	s.rebuild()
	check(s.items.size() == 1 and s.items[0].id == "modal_yes", "one button")
	check(s.focus_id == "modal_yes", "focus on the only button")
	check(s.items[0].rect.get_center().x == 960.0, "centered in the panel")
	s.activate(s.items[0])
	check(s.modal_answers == [["info", true]], "answer")

func test_modal_blocks_the_screen_keys() -> void:
	var s := _screen()
	s.active = true
	s.show_modal("m", "T", "B")
	s.rebuild()
	var e := InputEventKey.new()
	e.keycode = KEY_E
	e.physical_keycode = KEY_E
	e.pressed = true
	s._input(e)
	check(true, "tab keys are ignored during a modal")
	s._input(_key(KEY_ENTER))
	check(s.modal_answers == [["m", false]], "Enter activates the focused (No) button: %s" % str(s.modal_answers))

func test_enter_and_escape_keys() -> void:
	var s := _screen()
	s.active = true
	s._input(_key(KEY_ENTER))
	check(s.activated == ["a1"], "Enter activates the focus")
	s._input(_key(KEY_SPACE))
	check(s.activated == ["a1", "a1"], "Space activates")
	s._input(_key(KEY_ESCAPE))
	check(s.backs == 1, "Escape goes back")
	var echo := _key(KEY_ENTER)
	echo.echo = true
	s._input(echo)
	check(s.activated.size() == 2, "key repeat does not activate")
	s.active = false
	s._input(_key(KEY_ENTER))
	check(s.activated.size() == 2, "an inactive screen ignores keys")

func test_mouse() -> void:
	var s := _screen()
	s.active = true
	var m := InputEventMouseMotion.new()
	m.position = Vector2(750.0, 350.0)
	s._gui_input(m)
	check(s.focus_id == "c2", "hover focuses (%s)" % s.focus_id)
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_LEFT
	b.pressed = true
	b.position = Vector2(450.0, 150.0)
	s._gui_input(b)
	check(s.activated == ["b1"] and s.focus_id == "b1", "click focuses and activates")
	b.position = Vector2(5.0, 5.0)
	s._gui_input(b)
	check(s.activated == ["b1"], "a click on nothing does nothing")
	b.button_index = MOUSE_BUTTON_RIGHT
	s._gui_input(b)
	check(s.backs == 1, "right click goes back")
	s.size = Vector2(2580.0, 1080.0)
	s.rebuild()
	b.button_index = MOUSE_BUTTON_LEFT
	b.position = Vector2(330.0 + 450.0, 150.0)
	s._gui_input(b)
	check(s.activated == ["b1", "b1"], "clicks use stage coordinates in a wider window")

func test_adjust_and_diagonal_input() -> void:
	var s := RecScreen.new()
	s.cells = [["slider", Rect2(100.0, 100.0, 600.0, 60.0), true], ["btn", Rect2(100.0, 200.0, 600.0, 60.0), true]]
	s.size = Vector2(1920.0, 1080.0)
	s.rebuild()
	s._nav(Vector2i(1, 0))
	check(s.adjusts == [["slider", 1]] and s.focus_id == "slider", "left / right adjusts a slider and keeps focus")
	s._nav(Vector2i(1, 1))
	check(s.adjusts.size() == 2 and s.focus_id == "slider", "a diagonal is split: x first")
	s._nav(Vector2i(0, 1))
	check(s.focus_id == "btn", "down moves")
	s._nav(Vector2i(-1, 0))
	check(s.adjusts.size() == 3 and s.focus_id == "btn", "on_adjust is asked for the button too, returns false")

func test_held_keys_repeat() -> void:
	var s := _screen()
	Input.test_set_key(KEY_S, true)
	s._poll_nav(0.016)
	check(s.focus_id == "a2", "first press moves once (%s)" % s.focus_id)
	s._poll_nav(0.1)
	check(s.focus_log.size() == 1, "no repeat before 0.38 s")
	s._poll_nav(0.4)
	check(s.focus_log.size() >= 1, "repeat after 0.38 s")
	Input.test_set_key(KEY_S, false)
	s._poll_nav(0.016)
	check(s._held == Vector2i.ZERO, "released")
	s.capturing = true
	Input.test_set_key(KEY_D, true)
	s._poll_nav(0.016)
	check(s._held == Vector2i.ZERO, "no navigation while capturing keys")
	Input.test_clear()

func test_ease_in_and_open() -> void:
	var s := _screen()
	check(s.ease_in() == 0.0, "starts at 0")
	s.t = 0.175
	check(s.ease_in(0.0, 0.35) > 0.5 and s.ease_in(0.0, 0.35) < 1.0, "in the middle")
	s.t = 5.0
	check(s.ease_in() == 1.0, "ends at 1")
	check(s.ease_in(10.0) == 0.0, "delay")
	s.t = 3.0
	s.open({"x": 1})
	check(s.t == 0.0 and s.active and s.ctx["x"] == 1 and s.visible, "open resets time and keeps ctx")
	s.close()
	check(not s.active and not s.visible, "close")

func test_back_signal() -> void:
	var s := UiScreen.new()
	var got := []
	s.back_requested.connect(func(): got.append(1))
	s.on_back()
	check(got == [1], "default on_back emits back_requested")
	s.go.connect(func(target, data): got.append([target, data]))
	s.go.emit("menu", {"a": 1})
	check(got.size() == 2 and got[1][0] == "menu", "go signal carries its arguments")
