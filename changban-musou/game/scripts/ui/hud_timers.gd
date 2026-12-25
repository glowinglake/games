class_name HudTimers
extends RefCounted
## Small rows under the objective tracker, in its look: "<base> falls in 0:25" (red, pulsing), the countdown lines of the Director
## (clock icon, red under 20 s) and the fire counter "Burning 3/8" with a thin bar.
## Reads hud_state() keys bases[].lost_left (-1 = none), timers [{id, text, left}] and fire_nodes [{id, group, state, pos, radius}].

const LOW := 20.0
const MAX_LOST := 2
const MAX_TIMERS := 3
const ROW_H := 36.0
const FIRE_H := 46.0

## Rows now: {"kind": "lost" | "timer" | "fire", "text", "time" (text), "left" (seconds), "lit", "total", "h"}
var rows: Array[Dictionary] = []
## 0..1, fades the block in when the first row appears.
var show := 0.0

func clear() -> void:
	rows = []
	show = 0.0

## Counts of the fire nodes: {"total", "lit"} (lit = burning or burnt; the burn objective counts the same).
static func fire_counts(nodes: Variant) -> Dictionary:
	var total := 0
	var lit := 0
	if nodes is Array:
		for n in (nodes as Array):
			if not (n is Dictionary):
				continue
			total += 1
			var st := String((n as Dictionary).get("state", "idle"))
			if st == "burning" or st == "burnt" or st == "sunk":
				lit += 1
	return {"total": total, "lit": lit}

func tick(dt: float, hs: Dictionary) -> void:
	var lost: Array[Dictionary] = []
	var bl: Variant = hs.get("bases")
	if bl is Array:
		for b in (bl as Array):
			if not (b is Dictionary):
				continue
			var bd: Dictionary = b
			var left := HudDraw.num(bd.get("lost_left"), -1.0)
			if left >= 0.0:
				var bnm := UiText.pick(String(bd.get("name", "Base")), String(bd.get("name_cn", "")))
				var fmt := "%s 即將失守" if UiText.want_cn() else "%s falls in"
				lost.append({"kind": "lost", "text": fmt % bnm, "time": UiText.time_text(left), "left": left, "lit": 0, "total": 0, "h": ROW_H})
	HudMarks.sort_by(lost, "left")
	var timers: Array[Dictionary] = []
	var tl: Variant = hs.get("timers")
	if tl is Array:
		for e in (tl as Array):
			if not (e is Dictionary):
				continue
			var ed: Dictionary = e
			var left2 := HudDraw.num(ed.get("left"), -1.0)
			var txt2 := UiText.pick(String(ed.get("text", "")).strip_edges(), String(ed.get("text_cn", "")).strip_edges())
			if left2 >= 0.0:
				var top_left := HudDraw.num(hs.get("time_left"), -1.0)
				if txt2 == "" and top_left >= 0.0 and absf(left2 - top_left) < 2.0:
					continue
				if txt2 == "":
					txt2 = "限時" if UiText.want_cn() else "Time Limit"
				timers.append({"kind": "timer", "text": txt2, "time": UiText.time_text(left2), "left": left2, "lit": 0, "total": 0, "h": ROW_H})
	HudMarks.sort_by(timers, "left")
	rows = []
	for r in lost:
		if rows.size() < MAX_LOST:
			rows.append(r)
	var n_timers := 0
	for r in timers:
		if n_timers < MAX_TIMERS:
			rows.append(r)
			n_timers += 1
	var fc := fire_counts(hs.get("fire_nodes"))
	if int(fc["total"]) > 0:
		rows.append({"kind": "fire", "text": "Burning", "time": "%d/%d" % [int(fc["lit"]), int(fc["total"])], "left": -1.0, "lit": int(fc["lit"]), "total": int(fc["total"]), "h": FIRE_H})
	show = move_toward(show, 1.0 if rows.size() > 0 else 0.0, dt * 4.0)

func active() -> bool:
	return rows.size() > 0 and show > 0.01

## Height of the block (rows and padding), 0 when there is none.
func height() -> float:
	if rows.size() == 0:
		return 0.0
	var h := 12.0
	for r in rows:
		h += float(r["h"])
	return h

## Draws the block with its top left corner at (x, y), width w. Returns the y below it.
func draw(ci: CanvasItem, x: float, y: float, w: float, t: float) -> float:
	if not active():
		return y
	var a := show
	var h := height()
	HudDraw.soft_panel(ci, Rect2(x - 12.0, y - 6.0, w + 30.0, h + 6.0), 0.64 * a)
	var cy := y + 2.0
	for r in rows:
		var rh := float(r["h"])
		var kind := String(r["kind"])
		if kind == "lost":
			_draw_lost(ci, r, x, cy, w, rh, t, a)
		elif kind == "timer":
			_draw_timer(ci, r, x, cy, w, rh, t, a)
		else:
			_draw_fire(ci, r, x, cy, w, rh, t, a)
		cy += rh
	return y + h

func _draw_lost(ci: CanvasItem, r: Dictionary, x: float, y: float, w: float, rh: float, t: float, a: float) -> void:
	var pu := 0.5 + 0.5 * sin(t * 8.0)
	var red := Color(1.0, 0.36 + 0.2 * pu, 0.28 + 0.1 * pu, a)
	UiStyle.quad(ci, x - 10.0, y + 3.0, w + 20.0, rh - 6.0, 0.0, Color(0.75, 0.08, 0.05, (0.18 + 0.2 * pu) * a), Color(0.75, 0.08, 0.05, 0.02 * a))
	HudIcons.warn(ci, Vector2(x + 9.0, y + rh * 0.5 - 1.0), 8.0, Color(1.0, 0.45 + 0.25 * pu, 0.2, a))
	var tw := w - 28.0 - 70.0
	UiStyle.text(ci, "ui", Vector2(x + 28.0, y + rh * 0.5 + 7.0), String(r["text"]), 20, Color(1.0, 0.9, 0.86, a), UiStyle.HALIGN_LEFT, tw, 3)
	UiStyle.text(ci, "serif", Vector2(x + w - 2.0, y + rh * 0.5 + 9.0), String(r["time"]), 28, red, UiStyle.HALIGN_RIGHT, 80.0, 4)

func _draw_timer(ci: CanvasItem, r: Dictionary, x: float, y: float, w: float, rh: float, t: float, a: float) -> void:
	var low := float(r["left"]) <= LOW
	var pu := 0.5 + 0.5 * sin(t * 8.0)
	var col := Color(1.0, 0.36 + 0.22 * pu, 0.28 + 0.1 * pu, a) if low else UiStyle.with_a(UiStyle.PAPER, a)
	HudIcons.clock(ci, Vector2(x + 9.0, y + rh * 0.5), 10.0, col)
	var tw := w - 28.0 - 78.0
	UiStyle.text(ci, "ui", Vector2(x + 28.0, y + rh * 0.5 + 7.0), String(r["text"]), 20, Color(0.93, 0.9, 0.84, a) if not low else Color(1.0, 0.82, 0.78, a), UiStyle.HALIGN_LEFT, tw, 3)
	UiStyle.text(ci, "serif", Vector2(x + w - 2.0, y + rh * 0.5 + 9.0), String(r["time"]), 28, col, UiStyle.HALIGN_RIGHT, 80.0, 4)

func _draw_fire(ci: CanvasItem, r: Dictionary, x: float, y: float, w: float, rh: float, t: float, a: float) -> void:
	var lit := int(r["lit"])
	var total := maxi(1, int(r["total"]))
	var fl := 0.5 + 0.5 * sin(t * 11.0)
	HudIcons.flame(ci, Vector2(x + 9.0, y + 17.0), 9.0, Color(1.0, 0.45 + 0.2 * fl, 0.1, a), t * 1.7)
	UiStyle.text(ci, "ui", Vector2(x + 28.0, y + 24.0), "燃燒" if UiText.want_cn() else "Burning", 20, Color(0.97, 0.88, 0.72, a), UiStyle.HALIGN_LEFT, 120.0, 3)
	UiStyle.text(ci, "serif", Vector2(x + w - 2.0, y + 26.0), String(r["time"]), 28, Color(1.0, 0.7 + 0.1 * fl, 0.32, a), UiStyle.HALIGN_RIGHT, 80.0, 4)
	var bx := x + 28.0
	var bw := w - 30.0
	var by := y + rh - 12.0
	ci.draw_rect(Rect2(bx, by, bw, 5.0), Color(0, 0, 0, 0.6 * a))
	UiStyle.quad(ci, bx, by, bw * float(lit) / total, 5.0, 0.0, Color(1.0, 0.75, 0.3, a), Color(0.9, 0.35, 0.1, a))
	for i in range(1, mini(total, 24)):
		var tx := bx + bw * i / total
		ci.draw_line(Vector2(tx, by), Vector2(tx, by + 5.0), Color(0, 0, 0, 0.55 * a), 1.0)
	ci.draw_rect(Rect2(bx, by, bw, 5.0), UiStyle.with_a(UiStyle.BRONZE_MID, 0.8 * a), false, 1.0)
