class_name Controls
## Input actions, device prompts and rebinding. Static functions only, no nodes, no autoload.
## Each action has three binding slots: 0 keyboard, 1 mouse button, 2 gamepad (button or stick direction).
## A binding is a small Dictionary. DEFAULTS, bindings() and load_bindings() all use this one form:
## {"t":"key","code":int} {"t":"mouse","btn":int} {"t":"pad_btn","btn":int} {"t":"pad_axis","axis":int,"dir":-1|1}

const DEADZONE := 0.2
const MOUSE_LOOK := 0.0032   # radians per pixel, the present feel
const STICK_MIN := 0.5       # smaller stick values are noise
const MOUSE_MIN := 4.0       # smaller mouse moves (pixels) are noise
const PADS := ["xbox", "ps", "switch"]
const PS_WORDS := ["playstation", "dualsense", "dualshock", "ps3", "ps4", "ps5"]
const SWITCH_WORDS := ["nintendo", "switch", "pro controller", "joy-con", "joycon"]

## Default bindings in settings-menu order. Slot 0 key, slot 1 mouse, slot 2 gamepad.
const DEFAULTS: Dictionary = {
	"move_left": [{"t": "key", "code": KEY_A}, null, {"t": "pad_axis", "axis": JOY_AXIS_LEFT_X, "dir": -1}],
	"move_right": [{"t": "key", "code": KEY_D}, null, {"t": "pad_axis", "axis": JOY_AXIS_LEFT_X, "dir": 1}],
	"move_forward": [{"t": "key", "code": KEY_W}, null, {"t": "pad_axis", "axis": JOY_AXIS_LEFT_Y, "dir": -1}],
	"move_back": [{"t": "key", "code": KEY_S}, null, {"t": "pad_axis", "axis": JOY_AXIS_LEFT_Y, "dir": 1}],
	"cam_left": [{"t": "key", "code": KEY_LEFT}, null, {"t": "pad_axis", "axis": JOY_AXIS_RIGHT_X, "dir": -1}],
	"cam_right": [{"t": "key", "code": KEY_RIGHT}, null, {"t": "pad_axis", "axis": JOY_AXIS_RIGHT_X, "dir": 1}],
	"cam_up": [{"t": "key", "code": KEY_UP}, null, {"t": "pad_axis", "axis": JOY_AXIS_RIGHT_Y, "dir": -1}],
	"cam_down": [{"t": "key", "code": KEY_DOWN}, null, {"t": "pad_axis", "axis": JOY_AXIS_RIGHT_Y, "dir": 1}],
	"light": [{"t": "key", "code": KEY_J}, {"t": "mouse", "btn": MOUSE_BUTTON_LEFT}, {"t": "pad_btn", "btn": JOY_BUTTON_X}],
	"heavy": [{"t": "key", "code": KEY_K}, {"t": "mouse", "btn": MOUSE_BUTTON_RIGHT}, {"t": "pad_btn", "btn": JOY_BUTTON_Y}],
	"musou": [{"t": "key", "code": KEY_L}, null, {"t": "pad_btn", "btn": JOY_BUTTON_B}],
	"jump": [{"t": "key", "code": KEY_SPACE}, null, {"t": "pad_btn", "btn": JOY_BUTTON_A}],
	"guard": [{"t": "key", "code": KEY_APOSTROPHE}, null, {"t": "pad_btn", "btn": JOY_BUTTON_LEFT_SHOULDER}],
	"dodge": [{"t": "key", "code": KEY_SHIFT}, null, {"t": "pad_btn", "btn": JOY_BUTTON_RIGHT_SHOULDER}],
	"face": [{"t": "key", "code": KEY_P}, null, {"t": "pad_btn", "btn": JOY_BUTTON_RIGHT_STICK}],
	"lock": [{"t": "key", "code": KEY_TAB}, null, {"t": "pad_btn", "btn": JOY_BUTTON_LEFT_STICK}],
	"mount": [{"t": "key", "code": KEY_C}, null, {"t": "pad_btn", "btn": JOY_BUTTON_DPAD_UP}],
	"pause": [{"t": "key", "code": KEY_ESCAPE}, null, {"t": "pad_btn", "btn": JOY_BUTTON_START}],
}

## Gamepad button names by JoyButton index: [xbox, ps, switch]. A plain String is the same on all pads.
## The labels follow the physical position: xbox X/Y/A/B = ps Square/Triangle/Cross/Circle = switch Y/X/B/A.
const BUTTONS: Dictionary = {
	0: ["A", "Cross", "B"], 1: ["B", "Circle", "A"], 2: ["X", "Square", "Y"], 3: ["Y", "Triangle", "X"],
	4: ["View", "Share", "Minus"], 5: ["Guide", "PS", "Home"], 6: ["Menu", "Options", "Plus"],
	7: "L3", 8: "R3", 9: ["LB", "L1", "L"], 10: ["RB", "R1", "R"],
	11: "D-Pad Up", 12: "D-Pad Down", 13: "D-Pad Left", 14: "D-Pad Right",
	15: ["Share", "Mute", "Capture"], 16: "Paddle 1", 17: "Paddle 2", 18: "Paddle 3", 19: "Paddle 4", 20: "Touchpad",
}
const TRIGGERS := [["LT", "L2", "ZL"], ["RT", "R2", "ZR"]]
const MOUSE_NAMES: Dictionary = {
	1: "LMB", 2: "RMB", 3: "MMB", 4: "Wheel Up", 5: "Wheel Down", 6: "Wheel Left", 7: "Wheel Right", 8: "Mouse 4", 9: "Mouse 5",
}
const KEY_NAMES: Dictionary = {KEY_ESCAPE: "Esc", KEY_APOSTROPHE: "'"}

static var _is_setup: bool = false
static var _device: String = "kbm"

## Radians per mouse pixel. The camera code and the settings use this one number.
static func mouse_look_scale() -> float:
	return MOUSE_LOOK

## All action names, in settings-menu order.
static func actions() -> Array[String]:
	var out: Array[String] = []
	for k in DEFAULTS:
		out.append(str(k))
	return out

## Registers every action with its default events. Safe to call many times.
static func setup() -> void:
	if _is_setup:
		return
	_is_setup = true
	for a in actions():
		if InputMap.has_action(a):
			InputMap.action_set_deadzone(a, DEADZONE)
		else:
			InputMap.add_action(a, DEADZONE)
	reset()

## Restores the defaults of one action, or of all actions when action is empty.
static func reset(action := "") -> void:
	setup()
	for a in actions():
		if action == "" or action == a:
			_fill(a, DEFAULTS[a])

## Move input: x right, y forward, length at most 1.
static func move_vector() -> Vector2:
	setup()
	return Input.get_vector("move_left", "move_right", "move_back", "move_forward")

## Camera stick and arrow input: x right, y down, length at most 1.
static func look_vector() -> Vector2:
	setup()
	return Input.get_vector("cam_left", "cam_right", "cam_up", "cam_down")

## True while the action is held down.
static func held(action: String) -> bool:
	setup()
	return InputMap.has_action(action) and Input.is_action_pressed(action)

## True when the event matches the action. Echo events never match.
static func is_action(e: InputEvent, action: String) -> bool:
	setup()
	return not e.is_echo() and InputMap.has_action(action) and e.is_action(action)

## The device that was used last: kbm, xbox, ps or switch.
static func device() -> String:
	return _device

## Updates the last used device from an input event. Small stick and mouse noise is ignored.
static func note_event(e: InputEvent) -> void:
	if _noise(e):
		return
	if e is InputEventMouseMotion or ((e is InputEventKey or e is InputEventMouseButton) and e.is_pressed()):
		_device = "kbm"
	elif e is InputEventJoypadMotion or (e is InputEventJoypadButton and e.is_pressed()):
		_device = _pad_kind(e.device)

## Short label for the action on the active device, for example "J / LMB", "X", "Square".
static func prompt(action: String) -> String:
	return _labels(action, [0, 1] if _device == "kbm" else [2], false)

## Labels of all binding classes (keyboard, mouse, gamepad) joined with " / ", for the help screen.
static func prompt_all(action: String) -> String:
	return _labels(action, [0, 1, 2], false)

## Label of one slot, with the stick direction, for the settings menu. "-" when empty.
static func slot_label(action: String, slot: int) -> String:
	return _labels(action, [slot], true)

## Label of one event, for example while the settings menu waits for a key.
static func event_label(e: InputEvent, full := true) -> String:
	var k := e as InputEventKey
	if k != null:
		return _key_text(_key_code(k))
	var m := e as InputEventMouseButton
	if m != null:
		return str(MOUSE_NAMES.get(int(m.button_index), "Mouse %d" % int(m.button_index)))
	return _pad_text(e, full)

## Puts the event into the slot of its class (the slot argument is a hint, the class wins). False if not allowed.
@warning_ignore("unused_parameter")
static func rebind(action: String, event: InputEvent, slot := -1) -> bool:
	setup()
	if not DEFAULTS.has(action) or event == null or not _allowed(action, event):
		return false
	var e := _make(_spec(event))
	_set_slot(action, _slot_of(e), e)
	return true

## The action that already uses an equal event, or "" when none does.
static func conflicts(event: InputEvent) -> String:
	setup()
	var want := _sig(event)
	if want == "" or _noise(event):
		return ""
	for a in actions():
		for e in InputMap.action_get_events(a):
			if _sig(e) == want:
				return a
	return ""

## All bindings as a JSON-safe Dictionary: {action: [key, mouse, pad]}, null for an empty slot.
static func bindings() -> Dictionary:
	setup()
	var out := {}
	for a in actions():
		var slots: Array = [null, null, null]
		for e in InputMap.action_get_events(a):
			var s := _slot_of(e)
			if s >= 0 and slots[s] == null:
				slots[s] = _spec(e)
		out[a] = slots
	return out

## Restores bindings() output. Unknown actions and bad entries are skipped. JSON numbers are floats.
static func load_bindings(d: Dictionary) -> void:
	setup()
	for k in d:
		var action := str(k)
		if DEFAULTS.has(action) and d[k] is Array:
			var slots: Array = d[k]
			for i in mini(slots.size(), 3):
				_load_slot(action, i, slots[i])

## Sets one slot from a binding entry. null empties the slot. A bad entry leaves the slot as it is.
static func _load_slot(action: String, slot: int, spec: Variant) -> void:
	if spec == null:
		_set_slot(action, slot, null)
		return
	var e := _make(spec)
	if e != null and _slot_of(e) == slot and _allowed(action, e):
		_set_slot(action, slot, e)

## Replaces all events of an action with the events built from a list of binding entries.
static func _fill(action: String, specs: Array) -> void:
	InputMap.action_erase_events(action)
	for s in specs:
		var e := _make(s)
		if e != null:
			InputMap.action_add_event(action, e)

## Replaces the event of one slot. e may be null to empty the slot.
static func _set_slot(action: String, slot: int, e: InputEvent) -> void:
	var keep: Array[InputEvent] = []
	for old in InputMap.action_get_events(action):
		if _slot_of(old) != slot:
			keep.append(old)
	InputMap.action_erase_events(action)
	for old in keep:
		InputMap.action_add_event(action, old)
	if e != null:
		InputMap.action_add_event(action, e)

## Slot of an event class: 0 key, 1 mouse button, 2 gamepad, -1 other.
static func _slot_of(e: InputEvent) -> int:
	if e is InputEventKey:
		return 0
	if e is InputEventMouseButton:
		return 1
	if e is InputEventJoypadButton or e is InputEventJoypadMotion:
		return 2
	return -1

## True if the event may be bound to the action.
static func _allowed(action: String, e: InputEvent) -> bool:
	if _noise(e) or _make(_spec(e)) == null:
		return false
	var k := e as InputEventKey
	if k != null:
		return action == "pause" or _key_code(k) != KEY_ESCAPE
	var m := e as InputEventMouseButton
	if m != null:
		return not action.begins_with("move_")
	return true

## True for stick values and mouse moves that are too small to count.
static func _noise(e: InputEvent) -> bool:
	var j := e as InputEventJoypadMotion
	if j != null:
		return absf(j.axis_value) < STICK_MIN
	var m := e as InputEventMouseMotion
	return m != null and m.relative.length() < MOUSE_MIN

## The binding entry of an event, or null for event classes that cannot be bound.
static func _spec(e: InputEvent) -> Variant:
	var k := e as InputEventKey
	if k != null:
		return {"t": "key", "code": _key_code(k)}
	var m := e as InputEventMouseButton
	if m != null:
		return {"t": "mouse", "btn": int(m.button_index)}
	var b := e as InputEventJoypadButton
	if b != null:
		return {"t": "pad_btn", "btn": int(b.button_index)}
	var j := e as InputEventJoypadMotion
	if j != null:
		return {"t": "pad_axis", "axis": int(j.axis), "dir": _dir(j.axis_value)}
	return null

## A string that is equal for equal bindings. Empty for events that cannot be bound.
static func _sig(e: InputEvent) -> String:
	var s: Variant = _spec(e)
	return "" if s == null else str(s)

## Builds a fresh event from a binding entry. Returns null for a bad entry.
static func _make(spec: Variant) -> InputEvent:
	if not (spec is Dictionary):
		return null
	var d: Dictionary = spec
	match str(d.get("t", "")):
		"key":
			var c := _int(d.get("code"), 0)
			return _key(c) if c > 0 and c < KEY_UNKNOWN else null
		"mouse":
			var b := _int(d.get("btn"), 0)
			return _mouse(b) if b >= 1 and b <= 9 else null
		"pad_btn":
			var p := _int(d.get("btn"), -1)
			return _pad_btn(p) if p >= 0 and p < 128 else null
		"pad_axis":
			var x := _int(d.get("axis"), -1)
			var s := _int(d.get("dir"), 0)
			return _pad_axis(x, s) if x >= 0 and x < 10 and absi(s) == 1 else null
	return null

## Reads a JSON number (int or float) as int. Anything else gives the fallback.
static func _int(v: Variant, fallback: int) -> int:
	return int(v) if (v is int or v is float) else fallback

## Keyboard event for a physical key code, for all devices.
static func _key(code: int) -> InputEventKey:
	var e := InputEventKey.new()
	e.physical_keycode = code as Key
	e.device = -1
	return e

## Mouse button event, for all devices.
static func _mouse(btn: int) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = btn as MouseButton
	e.device = -1
	return e

## Gamepad button event, for all devices.
static func _pad_btn(btn: int) -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = btn as JoyButton
	e.device = -1
	return e

## Gamepad stick or trigger event for one direction (dir is -1 or 1), for all devices.
static func _pad_axis(axis: int, dir: int) -> InputEventJoypadMotion:
	var e := InputEventJoypadMotion.new()
	e.axis = axis as JoyAxis
	e.axis_value = float(dir)
	e.device = -1
	return e

## Physical key code of a key event. Falls back to the layout key code.
static func _key_code(k: InputEventKey) -> int:
	var c := int(k.physical_keycode)
	return c if c != 0 else int(k.keycode)

## Sign of an axis value as -1 or 1.
static func _dir(v: float) -> int:
	return -1 if v < 0.0 else 1

## Device kind from the joypad name: ps, switch or xbox.
static func _pad_kind(dev_id: int) -> String:
	var n := Input.get_joy_name(dev_id).to_lower()
	for w in PS_WORDS:
		if n.contains(str(w)):
			return "ps"
	for w in SWITCH_WORDS:
		if n.contains(str(w)):
			return "switch"
	return "ps" if n.begins_with("ps") else "xbox"

## Labels of the given slots joined with " / ". "-" when the action is unknown or has none.
static func _labels(action: String, slots: Array, full: bool) -> String:
	setup()
	var parts := PackedStringArray()
	if InputMap.has_action(action):
		for s in slots:
			for e in InputMap.action_get_events(action):
				if _slot_of(e) == int(s):
					parts.append(event_label(e, full))
					break
	return " / ".join(parts) if not parts.is_empty() else "-"

## Text of a key. Uses the active keyboard layout and a few short names.
static func _key_text(code: int) -> String:
	var k := 0
	if DisplayServer.get_name() != "headless":         # the headless display server has no keyboard layout
		k = DisplayServer.keyboard_get_keycode_from_physical(code as Key)
	if k == 0:
		k = code
	if KEY_NAMES.has(k):
		return str(KEY_NAMES[k])
	var s := OS.get_keycode_string(k as Key)
	return s if s != "" else "Key %d" % code

## Text of a gamepad event for the active pad type (xbox names when the last device was kbm).
static func _pad_text(e: InputEvent, full: bool) -> String:
	var kind := _device if _device != "kbm" else "xbox"
	var b := e as InputEventJoypadButton
	if b != null:
		return _btn_text(int(b.button_index), kind)
	var j := e as InputEventJoypadMotion
	if j != null:
		return _axis_text(int(j.axis), _dir(j.axis_value), full, kind)
	return ""

## Name of a gamepad button on one pad type.
static func _btn_text(btn: int, kind: String) -> String:
	var v: Variant = BUTTONS.get(btn, "Button %d" % btn)
	if v is Array:
		var names: Array = v
		return str(names[maxi(PADS.find(kind), 0)])
	return str(v)

## Name of a stick direction or trigger. Without full, a stick is only "Left Stick" or "Right Stick".
static func _axis_text(axis: int, dir: int, full: bool, kind: String) -> String:
	if axis == JOY_AXIS_TRIGGER_LEFT or axis == JOY_AXIS_TRIGGER_RIGHT:
		var t: Array = TRIGGERS[axis - JOY_AXIS_TRIGGER_LEFT]
		return str(t[maxi(PADS.find(kind), 0)])
	if axis > JOY_AXIS_RIGHT_Y:
		return "Axis %d" % axis
	var stick := "Left Stick" if axis < JOY_AXIS_RIGHT_X else "Right Stick"
	if not full:
		return stick
	if axis % 2 == 0:
		return stick + (" Left" if dir < 0 else " Right")
	return stick + (" Up" if dir < 0 else " Down")
