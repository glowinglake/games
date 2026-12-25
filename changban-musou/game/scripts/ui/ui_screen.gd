class_name UiScreen
extends Control
## Base of every menu screen. A screen lays out its content in a 1920x1080 "stage" that is centered in the window, so nothing moves
## or overflows on other window shapes (the project scales the stage with canvas_items + expand). It owns a list of UiItem
## (focus cells), moves focus with arrows, WASD, D-pad, stick and mouse, and calls back for accept, back, tabs, and adjust.
##
## A subclass overrides: on_open() (read ctx), build() (fill items, stage coordinates), paint() (draw, stage coordinates),
## on_item(id, item), and optionally on_back(), on_tab(dir), on_adjust(id, dir), on_alt(kind), on_scroll(dir), on_mouse(e, pos), on_modal(id, yes), tick(dt).
## It talks to App with the signals go(target, data) and back_requested.

signal go(target: String, data: Dictionary)
signal back_requested

const NAV_FIRST := 0.38
const NAV_REPEAT := 0.085

var active := false
var ctx: Dictionary = {}
var items: Array[UiItem] = []
var focus_id := ""
## Seconds since the screen opened.
var t := 0.0
## 1920x1080 content area inside the window, in window coordinates.
var stage := Rect2(Vector2.ZERO, UiStyle.STAGE)
## "ink" (animated), "night", "title", "dim" (dark veil over the game), or "none".
var backdrop := "ink"
## true while a subclass reads raw keys (key rebinding). Menu keys are off then.
var capturing := false

var _held := Vector2i.ZERO
var _hold_t := 0.0
var _rep_t := 0.0
var _built_size := Vector2(-1, -1)
var _dirty := true
var _modal: Dictionary = {}
var _modal_items: Array[UiItem] = []
var _modal_prev_focus := ""

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_NONE
	process_mode = Node.PROCESS_MODE_ALWAYS

# ---------------------------------------------------------------- life cycle

func open(c: Dictionary = {}) -> void:
	ctx = c
	t = 0.0
	active = true
	visible = true
	_dirty = true
	_modal = {}
	focus_id = ""
	_held = UiNav.held()
	on_open()
	queue_redraw()

func close() -> void:
	active = false
	visible = false

## Override. Read ctx and set up state. Called by open().
func on_open() -> void:
	pass

## Override. Clear and fill items. Stage coordinates. Called when the window size changes or after invalidate().
func build() -> void:
	pass

## Override. Draw the content in stage coordinates (0..1920, 0..1080).
func paint() -> void:
	pass

## Override. An enabled item was activated by Enter, A, or a click.
func on_item(_id: String, _it: UiItem) -> void:
	pass

## Override. A disabled item was activated (play a hint, show why).
func on_disabled(_id: String, _it: UiItem) -> void:
	pass

## Override. Back key, B, or right click. Default: ask App to go back.
func on_back() -> void:
	back_requested.emit()

## Override. Q/E, LB/RB, Tab. dir is -1 or +1.
func on_tab(_dir: int) -> void:
	pass

## Override. Left/right on the focused item. Return true if it was used (a slider moved), else focus moves sideways.
func on_adjust(_id: String, _dir: int) -> bool:
	return false

## Override. kind is "alt" (F, X) or "alt2" (R, Y).
func on_alt(_kind: String) -> void:
	pass

## Override. Mouse wheel. dir is -1 (up) or +1 (down).
func on_scroll(_dir: int) -> void:
	pass

## Override. Raw mouse events in stage coordinates, first. Return true to stop the default handling (dragging a slider).
func on_mouse(_e: InputEvent, _pos: Vector2) -> bool:
	return false

## Override. A modal dialog closed. id is the id given to show_modal().
func on_modal(_id: String, _yes: bool) -> void:
	pass

## Override. Called every frame while active.
func tick(_dt: float) -> void:
	pass

## Override. The focus moved to another item.
func on_focus(_id: String) -> void:
	pass

func invalidate() -> void:
	_dirty = true

# ---------------------------------------------------------------- frame

func _process(dt: float) -> void:
	if not active:
		return
	t += dt
	if size != _built_size or _dirty:
		rebuild()
	_poll_nav(dt)
	tick(dt)
	queue_redraw()

func rebuild() -> void:
	_built_size = size
	_dirty = false
	var s := UiStyle.STAGE
	stage = Rect2(((size - s) * 0.5).floor(), s)
	items.clear()
	build()
	if not _modal.is_empty():
		_build_modal()
		items = _modal_items
	if item_by_id(focus_id) == null:
		focus_first()

func _draw() -> void:
	if not active or size.x < 8.0:
		return
	if _dirty or size != _built_size:
		rebuild()
	if backdrop != "none":
		UiBackdrop.draw(self, size, t, backdrop)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)
	paint()
	if not _modal.is_empty():
		_paint_modal()
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

# ---------------------------------------------------------------- items and focus

func add_item(id: String, rect: Rect2, enabled := true, data: Variant = null) -> UiItem:
	var it := UiItem.new(id, rect, enabled, data)
	items.append(it)
	return it

func item_by_id(id: String) -> UiItem:
	for it in items:
		if it.id == id:
			return it
	return null

func item_at(p: Vector2) -> UiItem:
	for i in range(items.size() - 1, -1, -1):
		if items[i].rect.has_point(p):
			return items[i]
	return null

func focused() -> UiItem:
	return item_by_id(focus_id)

func is_focus(it: UiItem) -> bool:
	return it.id == focus_id

func focus_first() -> void:
	for it in items:
		if it.focusable:
			focus_id = it.id
			return
	focus_id = ""

func set_focus(id: String, silent := false) -> void:
	if id == focus_id:
		return
	focus_id = id
	if not silent:
		UiSound.play("ui_hover")
	on_focus(id)

## "normal", "focus", or "disabled", for UiStyle.button().
func state_of(it: UiItem) -> String:
	if not it.enabled:
		return "disabled"
	return "focus" if it.id == focus_id else "normal"

## Draws a menu button for an item and returns nothing. label_cn goes to the right end.
func draw_button(it: UiItem, label: String, label_cn := "", size_px := 30) -> void:
	UiStyle.button(self, it.rect, label, state_of(it), t, label_cn, size_px)
	if not it.enabled and it.id == focus_id:
		UiStyle.focus_box(self, it.rect, t, UiStyle.PAPER_FAINT)

## Move focus to the nearest focusable item in direction d (one of the four unit vectors). Wraps around in a column.
func move_focus(d: Vector2i) -> void:
	var cur := focused()
	if cur == null:
		focus_first()
		return
	var c := cur.rect.get_center()
	var best: UiItem = null
	var best_s := INF
	var wrap_best: UiItem = null
	var wrap_s := INF
	for it in items:
		if it == cur or not it.focusable:
			continue
		var v := it.rect.get_center() - c
		var along := v.x * d.x + v.y * d.y
		var across := absf(v.x * d.y) + absf(v.y * d.x)
		if along > 1.0:
			var s := along + across * 2.6
			if s < best_s:
				best_s = s
				best = it
		elif along < -1.0:
			var s2 := across * 2.6 + along
			if s2 < wrap_s:
				wrap_s = s2
				wrap_best = it
	if best != null:
		set_focus(best.id)
	elif wrap_best != null and d.y != 0:
		set_focus(wrap_best.id)

func activate(it: UiItem) -> void:
	if it == null:
		return
	if _activate_modal(it):
		return
	if it.enabled:
		on_item(it.id, it)
	else:
		UiSound.play("ui_error")
		on_disabled(it.id, it)

# ---------------------------------------------------------------- input

func _poll_nav(dt: float) -> void:
	if capturing:
		return
	var d := UiNav.held()
	if d == Vector2i.ZERO:
		_held = Vector2i.ZERO
		return
	if d != _held:
		_held = d
		_hold_t = 0.0
		_rep_t = 0.0
		_nav(d)
		return
	_hold_t += dt
	if _hold_t >= NAV_FIRST:
		_rep_t += dt
		while _rep_t >= NAV_REPEAT:
			_rep_t -= NAV_REPEAT
			_nav(d)

func _nav(d: Vector2i) -> void:
	# A diagonal press (stick) is split into the stronger axis, x first.
	var a := d
	if a.x != 0 and a.y != 0:
		a = Vector2i(a.x, 0)
	if a.x != 0 and _modal.is_empty() and on_adjust(focus_id, a.x):
		return
	move_focus(a)

func _input(e: InputEvent) -> void:
	if not active or capturing:
		return
	UiNav.note_event(e)
	if e.is_action_pressed("ui_accept") and not e.is_echo():
		get_viewport().set_input_as_handled()
		activate(focused())
		return
	if e.is_action_pressed("ui_cancel") and not e.is_echo():
		get_viewport().set_input_as_handled()
		_back_input()
		return
	if not _modal.is_empty():
		return
	var td := UiNav.tab_dir(e)
	if td != 0:
		get_viewport().set_input_as_handled()
		on_tab(td)
		return
	var ak := UiNav.alt_kind(e)
	if ak != "":
		get_viewport().set_input_as_handled()
		on_alt(ak)

func _back_input() -> void:
	if not _modal.is_empty():
		_close_modal(false)
		return
	UiSound.play("ui_back")
	on_back()

func _gui_input(e: InputEvent) -> void:
	if not active:
		return
	var p := Vector2.ZERO
	if e is InputEventMouse:
		p = (e as InputEventMouse).position - stage.position
		if _modal.is_empty() and on_mouse(e, p):
			accept_event()
			return
	if e is InputEventMouseMotion:
		var it := item_at(p)
		if it != null and it.focusable:
			set_focus(it.id)
	elif e is InputEventMouseButton and (e as InputEventMouseButton).pressed:
		var mb := e as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			var it2 := item_at(p)
			if it2 != null:
				set_focus(it2.id, true)
				activate(it2)
		elif mb.button_index == MOUSE_BUTTON_RIGHT:
			_back_input()
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and _modal.is_empty():
			on_scroll(-1)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and _modal.is_empty():
			on_scroll(1)
	accept_event()

# ---------------------------------------------------------------- modal dialog

## Opens a yes / no dialog on top of the screen. The answer arrives in on_modal(id, yes). Back and a click on "No" answer no.
func show_modal(id: String, title: String, body: String, yes := "Yes", no := "No") -> void:
	_modal = {"id": id, "title": title, "body": body, "yes": yes, "no": no}
	_modal_prev_focus = focus_id
	_dirty = true
	UiSound.play("ui_page")

func modal_open() -> bool:
	return not _modal.is_empty()

func _build_modal() -> void:
	_modal_items = []
	var panel := Rect2(560.0, 360.0, 800.0, 360.0)
	var yes_r := Rect2(panel.position.x + 60.0, panel.end.y - 112.0, 320.0, 64.0)
	var no_r := Rect2(panel.end.x - 380.0, panel.end.y - 112.0, 320.0, 64.0)
	var no_it := UiItem.new("modal_no", no_r)
	var yes_it := UiItem.new("modal_yes", yes_r)
	if String(_modal.get("no", "")) == "":
		yes_it.rect = Rect2(panel.get_center().x - 160.0, yes_r.position.y, 320.0, 64.0)
		_modal_items.append(yes_it)
	else:
		_modal_items.append(yes_it)
		_modal_items.append(no_it)
	focus_id = "modal_no" if _modal_items.size() == 2 else "modal_yes"

func _paint_modal() -> void:
	draw_rect(Rect2(-stage.position, size), Color(0, 0, 0, 0.62))
	var panel := Rect2(560.0, 360.0, 800.0, 360.0)
	UiStyle.panel(self, panel, "", UiStyle.BRONZE_HI, 0.97)
	UiStyle.text(self, "serif", Vector2(panel.get_center().x, panel.position.y + 70.0), String(_modal["title"]).to_upper(), 40, UiStyle.GOLD, UiStyle.HALIGN_CENTER, panel.size.x - 80.0, 5, 2, Color(0.3, 0.15, 0.05))
	UiStyle.divider(self, panel.position.x + 60.0, panel.end.x - 60.0, panel.position.y + 96.0)
	UiStyle.para(self, "ui", Rect2(panel.position.x + 60.0, panel.position.y + 116.0, panel.size.x - 120.0, 120.0), String(_modal["body"]), 26, UiStyle.PAPER, 1.4, 4, UiStyle.HALIGN_CENTER)
	for it in _modal_items:
		var yes := it.id == "modal_yes"
		UiStyle.button(self, it.rect, String(_modal["yes"] if yes else _modal["no"]), "focus" if it.id == focus_id else "normal", t, "", 28)

func _close_modal(yes: bool) -> void:
	var id := String(_modal.get("id", ""))
	_modal = {}
	_dirty = true
	focus_id = _modal_prev_focus
	UiSound.play("ui_confirm" if yes else "ui_back")
	on_modal(id, yes)

# Modal buttons come through the normal item path.
func _activate_modal(it: UiItem) -> bool:
	if _modal.is_empty():
		return false
	_close_modal(it.id == "modal_yes")
	return true

# ---------------------------------------------------------------- shared painting

## Footer line of key hints at the bottom of the stage. list: [[key label, action label], ...]. Use UiNav.glyph() for the key labels.
func footer(list: Array) -> void:
	UiStyle.hints(self, 96.0, 1036.0, list)

## Common hints: move, select, back.
func footer_basic(extra: Array = []) -> void:
	var l: Array = [[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Select"], [UiNav.glyph("back"), "Back"]]
	l.append_array(extra)
	footer(l)

## Header plus the footer rule. Call first in paint().
func screen_header(title: String, title_cn := "", sub := "") -> void:
	UiStyle.header(self, title, title_cn, sub)

## Progress 0..1 of an entrance animation that starts after delay seconds.
func ease_in(delay := 0.0, dur := 0.35) -> float:
	var k := clampf((t - delay) / dur, 0.0, 1.0)
	return 1.0 - pow(1.0 - k, 3.0)
