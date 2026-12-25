class_name UiNav
extends RefCounted
## Keyboard and gamepad helpers for menus. Menus use arrows, WASD, D-pad, and the left stick to move, Enter, Space, and A to accept,
## Esc and B to go back, Q and E (or Tab, PageUp, PageDown, LB and RB) to change tabs.

## true when the last input came from a gamepad. Footer hints show gamepad names then.
static var pad_mode := false

static func note_event(e: InputEvent) -> void:
	if e is InputEventJoypadButton:
		pad_mode = true
	elif e is InputEventJoypadMotion:
		if absf((e as InputEventJoypadMotion).axis_value) > 0.5:
			pad_mode = true
	elif e is InputEventKey or e is InputEventMouseButton:
		pad_mode = false

## The direction that is held now: x -1 left, +1 right; y -1 up, +1 down.
static func held() -> Vector2i:
	var x := 0
	var y := 0
	if Input.is_action_pressed("ui_left") or Input.is_physical_key_pressed(KEY_A):
		x -= 1
	if Input.is_action_pressed("ui_right") or Input.is_physical_key_pressed(KEY_D):
		x += 1
	if Input.is_action_pressed("ui_up") or Input.is_physical_key_pressed(KEY_W):
		y -= 1
	if Input.is_action_pressed("ui_down") or Input.is_physical_key_pressed(KEY_S):
		y += 1
	return Vector2i(x, y)

## -1 for the previous tab, +1 for the next tab, 0 if the event is not a tab key.
static func tab_dir(e: InputEvent) -> int:
	if e is InputEventKey and e.pressed and not e.echo:
		var k := (e as InputEventKey).physical_keycode
		if k == KEY_Q or k == KEY_PAGEUP:
			return -1
		if k == KEY_E or k == KEY_PAGEDOWN:
			return 1
		if k == KEY_TAB:
			return -1 if (e as InputEventKey).shift_pressed else 1
	elif e is InputEventJoypadButton and e.pressed:
		var b := (e as InputEventJoypadButton).button_index
		if b == JOY_BUTTON_LEFT_SHOULDER:
			return -1
		if b == JOY_BUTTON_RIGHT_SHOULDER:
			return 1
	return 0

## "alt" (X or F), "alt2" (Y or R), or "" for the event.
static func alt_kind(e: InputEvent) -> String:
	if e is InputEventKey and e.pressed and not e.echo:
		var k := (e as InputEventKey).physical_keycode
		if k == KEY_F:
			return "alt"
		if k == KEY_R:
			return "alt2"
	elif e is InputEventJoypadButton and e.pressed:
		var b := (e as InputEventJoypadButton).button_index
		if b == JOY_BUTTON_X:
			return "alt"
		if b == JOY_BUTTON_Y:
			return "alt2"
	return ""

## Label for a hint key cap. name: ok, back, tab, alt, alt2, move, adjust.
static func glyph(name: String) -> String:
	if pad_mode:
		if name == "ok":
			return "A"
		if name == "back":
			return "B"
		if name == "tab":
			return "LB RB"
		if name == "alt":
			return "X"
		if name == "alt2":
			return "Y"
		if name == "adjust":
			return "◄ ►"
		return "D-pad"
	if name == "ok":
		return "Enter"
	if name == "back":
		return "Esc"
	if name == "tab":
		return "Q E"
	if name == "alt":
		return "F"
	if name == "alt2":
		return "R"
	if name == "adjust":
		return "◄ ►"
	return "↑ ↓"
