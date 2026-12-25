class_name HudObjectives
extends RefCounted
## Objective tracker under the minimap: up to 4 lines (main objective gold with a diamond, others silver), a check mark for done,
## a red cross for failed, progress label and bar, the time left (red under 30 s) and a chase line with a distance.
## A new objective flashes once.

const MAX_ROWS := 4
const FLASH_TIME := 1.4
const LOW_TIME := 30.0

## Rows now: {"id","text","main","done","failed","progress","label","dist","hint"} (dist = meters of the chase line that has the same text, else -1;
## hint = the place is only known roughly (hint_radius > 0), so the distance shows as "~46 m")
var rows: Array[Dictionary] = []
var time_left := -1.0
var chase := {}
var flash := {}

var _known := {}
var _shown := {}
var _t := 0.0
var _fit_cache := {}

func clear() -> void:
	rows = []
	time_left = -1.0
	chase = {}
	flash = {}
	_known = {}
	_shown = {}

## hs = Director.hud_state(). first = the first feed (objectives that are already there do not flash).
func tick(dt: float, hs: Dictionary, _pp: Vector2, first: bool) -> void:
	_t += dt
	var list: Array = hs.get("objectives", [])
	var now: Array[Dictionary] = []
	for o in list:
		var od: Dictionary = o
		var o_txt := UiText.pick(String(od.get("text", "")), String(od.get("text_cn", "")))
		now.append({"id": String(od.get("id", "")), "text": o_txt, "text_en": String(od.get("text", "")), "main": bool(od.get("main", false)),
			"done": bool(od.get("done", false)), "failed": bool(od.get("failed", false)), "progress": clampf(float(od.get("progress", 0.0)), 0.0, 1.0),
			"label": String(od.get("label", "")), "hint": HudDraw.num(od.get("hint_radius"), 0.0) > 0.0})
	rows = _pick(now)
	for row in rows:
		var id := String(row["id"])
		if not _known.has(id):
			_known[id] = true
			if not first:
				flash[id] = FLASH_TIME
		var cur: float = _shown.get(id, 0.0 if not first else float(row["progress"]))
		_shown[id] = move_toward(cur, float(row["progress"]), dt * 1.5)
	for id in flash.keys():
		flash[id] = float(flash[id]) - dt
		if float(flash[id]) <= 0.0:
			flash.erase(id)
	time_left = float(hs.get("time_left", -1.0))
	var ch: Variant = hs.get("chase")
	chase = ch if ch is Dictionary else {}
	# The chase line repeats the text of an objective: show it once, with the distance on that objective.
	for row in rows:
		row["dist"] = -1.0
	if chase.size() > 0:
		var ct := String(chase.get("text", ""))
		for row in rows:
			if (String(row["text"]) == ct or String(row.get("text_en", "")) == ct) and not bool(row["done"]) and not bool(row["failed"]):
				row["dist"] = float(chase.get("dist", 0.0))
				chase = {}
				break

## At most 4 rows: active main objectives first, then active others, then finished main, then finished others.
static func _pick(all: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for rank in 4:
		for o in all:
			if out.size() < MAX_ROWS and _rank(o) == rank:
				out.append(o)
	return out

static func _rank(o: Dictionary) -> int:
	var fin := bool(o["done"]) or bool(o["failed"])
	return (2 if fin else 0) + (0 if bool(o["main"]) else 1)

## Wrapped lines of a row text, cached (wrapping measures every word, so it must not run every frame).
func _fit(text: String, w: float) -> Dictionary:
	var key := "%s|%d" % [text, int(w)]
	if not _fit_cache.has(key):
		if _fit_cache.size() > 48:
			_fit_cache = {}
		_fit_cache[key] = HudDraw.para_fit("ui", text, 22, w, 2)
	return _fit_cache[key]

func _lines(text: String, w: float) -> int:
	return (_fit(text, w)["lines"] as PackedStringArray).size()

## Panel height without drawing (for layout and tests).
func height(w: float) -> float:
	var h := 44.0
	for row in rows:
		h += _row_h(row, w)
	if time_left >= 0.0:
		h += 40.0
	if chase.size() > 0:
		h += 34.0
	return h

func _row_h(row: Dictionary, w: float) -> float:
	var n := _lines(String(row["text"]), w - 108.0)
	if float(row["dist"]) >= 0.0 and String(row["label"]) != "":
		n = maxi(n, 2)
	var h := 8.0 + n * 28.0
	if _has_bar(row):
		h += 10.0
	return h

func _has_bar(row: Dictionary) -> bool:
	return not bool(row["done"]) and not bool(row["failed"]) and (String(row["label"]) != "" or (float(row["progress"]) > 0.0 and float(row["progress"]) < 1.0))

## Draws the tracker with its top left corner at (x, y). Returns the y below it.
func draw(ci: CanvasItem, x: float, y: float, w: float, t: float) -> float:
	if rows.size() == 0 and time_left < 0.0 and chase.size() == 0:
		return y
	var h := height(w)
	HudDraw.soft_panel(ci, Rect2(x - 12.0, y - 6.0, w + 30.0, h + 10.0), 0.64)
	var cn := UiStyle.has_cjk()
	UiStyle.diamond(ci, Vector2(x + 8.0, y + 16.0), 5.0, UiStyle.BRONZE_HI)
	UiStyle.text(ci, "serif", Vector2(x + 24.0, y + 24.0), "OBJECTIVES", 20, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 180.0, 3)
	if cn:
		UiStyle.text(ci, "title", Vector2(x + 24.0 + 160.0, y + 24.0), "目標", 20, UiStyle.with_a(UiStyle.PAPER, 0.75), UiStyle.HALIGN_LEFT, 80.0, 3)
	UiStyle.rule(ci, x, x + w, y + 36.0, UiStyle.BRONZE_MID, 1.2)
	var cy := y + 44.0
	for row in rows:
		var rh := _row_h(row, w)
		_draw_row(ci, row, x, cy, w, rh, t)
		cy += rh
	if time_left >= 0.0:
		_draw_time(ci, x, cy, w, t)
		cy += 40.0
	if chase.size() > 0:
		_draw_chase(ci, x, cy, w, t)
		cy += 34.0
	return cy

func _draw_row(ci: CanvasItem, row: Dictionary, x: float, y: float, w: float, rh: float, _tt: float) -> void:
	var id := String(row["id"])
	var done := bool(row["done"])
	var failed := bool(row["failed"])
	var main := bool(row["main"])
	var fl := float(flash.get(id, 0.0)) / FLASH_TIME
	if fl > 0.0:
		var k := fl
		var pulse := 0.5 + 0.5 * cos((1.0 - k) * TAU * 1.5)
		var a := 0.55 * k * (0.35 + 0.65 * pulse)
		HudDraw.fade_band(ci, Rect2(x - 10.0, y, w + 20.0, rh), a)
		UiStyle.quad(ci, x - 10.0, y, w + 20.0, rh, 0.0, Color(1.0, 0.85, 0.45, a * 0.7), Color(1.0, 0.7, 0.3, a * 0.2))
	var col := UiStyle.GOLD if main else UiStyle.PAPER_DIM
	if done:
		col = Color(0.62, 0.78, 0.62, 0.8)
	if failed:
		col = Color(1.0, 0.45, 0.38)
	var by := y + 18.0
	if failed:
		ci.draw_line(Vector2(x + 2.0, by - 6.0), Vector2(x + 14.0, by + 6.0), Color(0.95, 0.25, 0.2), 3.0, true)
		ci.draw_line(Vector2(x + 14.0, by - 6.0), Vector2(x + 2.0, by + 6.0), Color(0.95, 0.25, 0.2), 3.0, true)
	elif done:
		ci.draw_polyline(PackedVector2Array([Vector2(x + 1.0, by), Vector2(x + 6.0, by + 6.0), Vector2(x + 15.0, by - 7.0)]), Color(0.5, 0.95, 0.55), 3.2, true)
	elif main:
		UiStyle.diamond(ci, Vector2(x + 8.0, by), 7.0, Color(0, 0, 0, 0.8))
		UiStyle.diamond(ci, Vector2(x + 8.0, by), 5.5, UiStyle.GOLD)
	else:
		ci.draw_circle(Vector2(x + 8.0, by), 5.0, Color(0, 0, 0, 0.8))
		ci.draw_circle(Vector2(x + 8.0, by), 3.6, Color(0.78, 0.8, 0.84))
	var tw := w - 108.0
	var fit := _fit(String(row["text"]), tw)
	var sz := int(fit["size"])
	var lh := roundf(sz * 1.27)
	var lines: PackedStringArray = fit["lines"]
	var f := UiStyle.font("ui")
	var base := y + 2.0 + (lh - f.get_height(sz)) * 0.5 + f.get_ascent(sz)
	for i in lines.size():
		UiStyle.text(ci, "ui", Vector2(x + 28.0, base + i * lh), String(lines[i]), sz, col, UiStyle.HALIGN_LEFT, tw + 4.0, 3)
		if done or failed:
			var lw := minf(UiStyle.text_w("ui", String(lines[i]), sz), tw)
			ci.draw_line(Vector2(x + 28.0, base + i * lh - sz * 0.3), Vector2(x + 28.0 + lw, base + i * lh - sz * 0.3), UiStyle.with_a(col, 0.8), 2.0)
	var label := String(row["label"])
	var dist := float(row["dist"])
	if label != "" and not done and not failed:
		UiStyle.text(ci, "ui_bold", Vector2(x + w - 4.0, y + 24.0), label, 20, UiStyle.with_a(col, 0.95), UiStyle.HALIGN_RIGHT, 80.0, 3)
	if dist >= 0.0 and not done and not failed:
		var dy := y + 24.0 + (lh if label != "" else 0.0)
		HudDraw.chevron(ci, Vector2(x + w - 74.0, dy - 7.0), PI * 0.5, 6.0, Color(1.0, 0.66, 0.3))
		UiStyle.text(ci, "ui_bold", Vector2(x + w - 4.0, dy), ("~%d m" if bool(row["hint"]) else "%d m") % int(round(dist)), 20, Color(1.0, 0.66, 0.3), UiStyle.HALIGN_RIGHT, 70.0, 3)
	if _has_bar(row):
		var by2 := y + rh - 9.0
		var v := float(_shown.get(id, row["progress"]))
		ci.draw_rect(Rect2(x + 28.0, by2, w - 36.0, 5.0), Color(0, 0, 0, 0.6))
		UiStyle.quad(ci, x + 28.0, by2, (w - 36.0) * v, 5.0, 0.0, Color(1.0, 0.86, 0.45) if main else Color(0.8, 0.84, 0.9), Color(0.85, 0.55, 0.2) if main else Color(0.5, 0.55, 0.65))
		ci.draw_rect(Rect2(x + 28.0, by2, w - 36.0, 5.0), Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.8), false, 1.0)

func _draw_time(ci: CanvasItem, x: float, y: float, w: float, t: float) -> void:
	var low := time_left <= LOW_TIME
	var pu := 0.5 + 0.5 * sin(t * 8.0)
	var col := Color(1.0, 0.36 + 0.22 * pu, 0.28 + 0.1 * pu) if low else UiStyle.PAPER
	var c := Vector2(x + 9.0, y + 20.0)
	ci.draw_circle(c, 10.0, Color(0, 0, 0, 0.8))
	ci.draw_arc(c, 8.0, 0.0, TAU, 24, col, 2.0, true)
	ci.draw_line(c, c + Vector2(0, -5.5), col, 2.0, true)
	ci.draw_line(c, c + Vector2(4.0, 2.0), col, 2.0, true)
	UiStyle.text(ci, "serif", Vector2(x + 28.0, y + 29.0), UiText.time_text(time_left), 28, col, UiStyle.HALIGN_LEFT, 120.0, 4)
	UiStyle.text(ci, "ui", Vector2(x + w - 4.0, y + 28.0), "剩餘時間" if UiText.want_cn() else "TIME LEFT", 18, UiStyle.with_a(col, 0.8), UiStyle.HALIGN_RIGHT, 120.0, 3)

func _draw_chase(ci: CanvasItem, x: float, y: float, w: float, t: float) -> void:
	var col := Color(1.0, 0.66, 0.3)
	var p := 0.5 + 0.5 * sin(t * 5.0)
	HudDraw.chevron(ci, Vector2(x + 9.0, y + 16.0), PI * 0.5, 7.0 + p * 1.5, col)
	var d := int(round(float(chase.get("dist", 0.0))))
	var ctxt := UiText.pick(String(chase.get("text", "")), String(chase.get("text_cn", "")))
	UiStyle.text(ci, "ui", Vector2(x + 28.0, y + 23.0), ctxt, 22, col, UiStyle.HALIGN_LEFT, w - 110.0, 3)
	UiStyle.text(ci, "ui_bold", Vector2(x + w - 4.0, y + 23.0), "%d m" % d, 20, col, UiStyle.HALIGN_RIGHT, 90.0, 3)
