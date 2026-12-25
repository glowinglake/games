class_name HudAllies
extends RefCounted
## The small blocks about your side: the carry plate (a child that you carry: name and health bar under the player bars, pulses under
## 30 percent), the reserve counter next to the morale bar ("800 men" with a thin bar) and the buffs (a signal flag with a timer ring,
## small chips for the others, next to the status icons). Reads hud_state() keys carry, reserve, buffs. Every key may be missing.

const CARRY_W := 310.0
const CARRY_H := 46.0
const CARRY_LOW := 0.3
const RESERVE_W := 178.0
const RESERVE_H := 36.0
const MAX_BUFFS := 4

## {} or {"name", "f" (0..1)}
var carry := {}
var c_show := 0.0
## {} or {"n", "max"}
var reserve := {}
var r_show := 0.0
## Buffs now: {"name": display name, "left": seconds, "flag": bool, "frac": 0..1 (0 when there is no timer), "timed": bool}
var buffs: Array[Dictionary] = []

var _t := 0.0
var _c_id := ""
var _c_hp := 1.0
var _c_lag := 1.0
var _r_n := 0.0
var _r_id := false
var _bmax := {}

func clear() -> void:
	carry = {}
	c_show = 0.0
	reserve = {}
	r_show = 0.0
	buffs = []
	_c_id = ""
	_r_id = false
	_bmax = {}

func tick(dt: float, hs: Dictionary) -> void:
	_t += dt
	_tick_carry(dt, hs.get("carry"))
	_tick_reserve(dt, hs.get("reserve"))
	_tick_buffs(hs.get("buffs"))

func _tick_carry(dt: float, v: Variant) -> void:
	if v is Dictionary and (v as Dictionary).size() > 0:
		var cd: Dictionary = v
		var mx := maxf(HudDraw.num(cd.get("hp_max"), 1.0), 1.0)
		var f := clampf(HudDraw.num(cd.get("hp"), mx) / mx, 0.0, 1.0)
		var id := String(cd.get("id", "carry"))
		if id != _c_id:
			_c_id = id
			_c_hp = f
			_c_lag = f
		var cname := UiText.pick(String(cd.get("name", "")), String(cd.get("name_cn", "劉禪" if id == "liu_shan" else "")))
		carry = {"name": cname, "f": f}
		_c_hp = lerpf(_c_hp, f, 1.0 - exp(-9.0 * dt))
		_c_lag = maxf(_c_hp, lerpf(_c_lag, _c_hp, 1.0 - exp(-2.5 * dt)))
		c_show = minf(1.0, c_show + dt * 4.0)
	else:
		c_show = maxf(0.0, c_show - dt * 4.0)
		if c_show <= 0.0:
			carry = {}
			_c_id = ""

func _tick_reserve(dt: float, v: Variant) -> void:
	if v is Dictionary and (v as Dictionary).size() > 0:
		var rd: Dictionary = v
		var n := maxf(0.0, HudDraw.num(rd.get("n"), 0.0))
		var mx := maxf(HudDraw.num(rd.get("max"), n), 1.0)
		reserve = {"n": n, "max": mx}
		if not _r_id:
			_r_id = true
			_r_n = n
		_r_n = move_toward(_r_n, n, maxf(40.0, absf(n - _r_n) * 4.0) * dt)
		r_show = minf(1.0, r_show + dt * 4.0)
	else:
		r_show = maxf(0.0, r_show - dt * 4.0)
		if r_show <= 0.0:
			reserve = {}
			_r_id = false

func _tick_buffs(v: Variant) -> void:
	var now: Array[Dictionary] = []
	var keep := {}
	if v is Array:
		for e in (v as Array):
			if not (e is Dictionary) or now.size() >= MAX_BUFFS:
				continue
			var bd: Dictionary = e
			var nm := String(bd.get("name", ""))
			if nm == "":
				continue
			var left := HudDraw.num(bd.get("left"), 0.0)
			var frac := 0.0
			if left > 0.0:
				var mx: float = _bmax.get(nm, 0.0)
				mx = maxf(mx, left)
				_bmax[nm] = mx
				frac = clampf(left / maxf(mx, 0.01), 0.0, 1.0)
			keep[nm] = true
			var shown := HudDraw.pretty_id(nm) if HudDraw.looks_like_id(nm) else nm
			now.append({"name": shown, "left": left, "flag": bool(bd.get("flag", false)), "frac": frac, "timed": left > 0.0})
	for k in _bmax.keys():
		if not keep.has(k):
			_bmax.erase(k)
	# flags first, then chips
	var ordered: Array[Dictionary] = []
	for b in now:
		if bool(b["flag"]):
			ordered.append(b)
	for b in now:
		if not bool(b["flag"]):
			ordered.append(b)
	buffs = ordered

## Width that the carry plate takes at the left of the status row (0 when it is not shown): the Hud moves the status icons by it.
func carry_shift() -> float:
	if c_show <= 0.01:
		return 0.0
	return (CARRY_W + 16.0) * (1.0 - pow(1.0 - c_show, 3.0))

# ---------------------------------------------------------------- carry

## The carry plate with its top left corner at (x, y).
func draw_carry(ci: CanvasItem, x: float, y: float, t: float) -> void:
	if c_show <= 0.01 or carry.size() == 0:
		return
	var a := c_show
	var e := 1.0 - pow(1.0 - a, 3.0)
	var px := x - (1.0 - e) * 36.0
	var f := _c_hp
	var low := f < CARRY_LOW
	var sev := clampf((CARRY_LOW - f) / CARRY_LOW, 0.0, 1.0)
	var pu := 0.5 + 0.5 * sin(t * (6.0 + 6.0 * sev)) if low else 0.0
	var r := Rect2(px, y, CARRY_W, CARRY_H)
	var rose := Color(1.0, 0.55, 0.62)
	var accent := Color(1.0, 0.3, 0.25).lerp(rose, 1.0 - pu) if low else rose
	if low:
		for i in 3:
			var g := 3.0 + i * 3.0 + pu * 3.0
			UiStyle.quad(ci, r.position.x - g, r.position.y - g, r.size.x + g * 2.0, r.size.y + g * 2.0, 8.0, Color(1.0, 0.2, 0.12, (0.18 - i * 0.05) * (0.4 + 0.6 * pu) * a), Color(1.0, 0.12, 0.08, (0.18 - i * 0.05) * (0.4 + 0.6 * pu) * a))
	HudDraw.plate(ci, r, accent, a, 8.0)
	var mc := Vector2(px + 32.0, y + CARRY_H * 0.5)
	ci.draw_circle(mc + Vector2(1.5, 2.5), 19.0, Color(0, 0, 0, 0.5 * a))
	ci.draw_circle(mc, 19.0, UiStyle.with_a(UiStyle.BRONZE_MID, a))
	ci.draw_circle(mc, 16.5, Color(0.1, 0.045, 0.05, a))
	ci.draw_arc(mc, 17.8, 0.0, TAU, 28, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.8, true)
	var beat := pow(0.5 + 0.5 * sin(t * (9.0 if low else 2.4)), 6.0)
	var hc := Color(1.0, 0.3, 0.3, a) if low else Color(1.0, 0.5, 0.58, a)
	HudIcons.heart(ci, mc + Vector2(0, 0.5), 11.5, hc, beat)
	var nm := String(carry["name"])
	UiStyle.text(ci, "serif", Vector2(px + 60.0, y + 22.0), nm if nm != "" else "Carried", 21, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, CARRY_W - 60.0 - 70.0, 3)
	var pct := "%d%%" % int(round(_c_hp * 100.0))
	UiStyle.text(ci, "ui_bold", Vector2(px + CARRY_W - 14.0, y + 22.0), pct, 18, Color(1.0, 0.6 + 0.2 * (1.0 - pu), 0.55, a) if low else UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_RIGHT, 56.0, 3)
	var br := Rect2(px + 60.0, y + 29.0, CARRY_W - 60.0 - 22.0, 9.0)
	var sk := 5.0
	ci.draw_rect(Rect2(br.position.x - 2.0, br.position.y - 2.0, br.size.x + sk + 4.0, br.size.y + 4.0), Color(0, 0, 0, 0.7 * a))
	if _c_lag > _c_hp:
		UiStyle.quad(ci, br.position.x + br.size.x * _c_hp, br.position.y, br.size.x * (_c_lag - _c_hp), br.size.y, sk, Color(1.0, 0.92, 0.8, 0.9 * a), Color(0.85, 0.45, 0.3, 0.85 * a))
	var top := Color(1.0, 0.86, 0.55)
	var bot := Color(0.86, 0.48, 0.2)
	if low:
		top = Color(1.0, 0.5, 0.35).lerp(Color(1.0, 0.85, 0.7), pu * 0.4)
		bot = Color(0.75, 0.1, 0.06)
	HudDraw.fill_bar(ci, br.position.x, br.position.y, br.size.x, br.size.y, sk, _c_hp, UiStyle.with_a(top, a), UiStyle.with_a(bot, a), t, false)
	ci.draw_rect(Rect2(br.position.x - 2.0, br.position.y - 2.0, br.size.x + sk + 4.0, br.size.y + 4.0), UiStyle.with_a(UiStyle.BRONZE_HI, 0.9 * a), false, 1.2)

# ---------------------------------------------------------------- reserve

## The reserve counter; its right edge is at right_x and it is centered on the morale bar line cy.
func draw_reserve(ci: CanvasItem, right_x: float, cy: float, t: float) -> void:
	if r_show <= 0.01 or reserve.size() == 0:
		return
	var a := r_show
	var mx := float(reserve["max"])
	var n := _r_n
	var f := clampf(n / mx, 0.0, 1.0)
	var low := f < 0.25
	var pu := 0.5 + 0.5 * sin(t * 8.0) if low else 0.0
	var ally := Profile.team_color(0)
	var r := Rect2(right_x - RESERVE_W + (1.0 - a) * 24.0, cy - RESERVE_H * 0.5, RESERVE_W, RESERVE_H)
	HudDraw.plate(ci, r, Color(1.0, 0.3, 0.25) if low else ally, a, 6.0)
	HudIcons.helmet(ci, Vector2(r.position.x + 27.0, r.position.y + 15.0), 10.0, Color(0.82, 0.86, 0.92, a).lerp(Color(1.0, 0.45, 0.4, a), pu))
	var col := Color(1.0, 0.45 + 0.25 * (1.0 - pu), 0.38, a) if low else UiStyle.with_a(UiStyle.PAPER, a)
	var num := str(int(round(n)))
	var nw := UiStyle.text_w("serif", num, 26)
	UiStyle.text(ci, "serif", Vector2(r.position.x + 48.0, r.position.y + 24.0), num, 26, col, UiStyle.HALIGN_LEFT, 80.0, 3)
	UiStyle.text(ci, "ui", Vector2(r.position.x + 48.0 + minf(nw, 80.0) + 8.0, r.position.y + 24.0), "men", 18, UiStyle.with_a(UiStyle.PAPER_DIM, a), UiStyle.HALIGN_LEFT, 50.0, 2)
	var bx := r.position.x + 16.0
	var by := r.end.y - 8.0
	var bw := RESERVE_W - 32.0
	ci.draw_rect(Rect2(bx, by, bw, 3.0), Color(0, 0, 0, 0.7 * a))
	UiStyle.quad(ci, bx, by, bw * f, 3.0, 0.0, UiStyle.with_a(ally.lightened(0.3), a), UiStyle.with_a(ally.darkened(0.2), a))

# ---------------------------------------------------------------- buffs

## The buffs in the status row. x = where the row goes on, cy = center line of the status icons, max_right = the right limit.
func draw_buffs(ci: CanvasItem, x: float, cy: float, t: float, max_right: float) -> void:
	var cx := x
	var hidden := 0
	for b in buffs:
		var w := _buff_w(b)
		if cx + w > max_right:
			hidden += 1
			continue
		if bool(b["flag"]):
			_draw_flag(ci, b, cx, cy, t)
		else:
			_draw_chip(ci, b, cx, cy)
		cx += w + 10.0
	if hidden > 0:
		UiStyle.text(ci, "ui_bold", Vector2(cx, cy + 6.0), "+%d" % hidden, 18, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 40.0, 3)

func _buff_w(b: Dictionary) -> float:
	var nm := String(b["name"])
	if bool(b["flag"]):
		return 50.0 + minf(UiStyle.text_w("serif", nm, 21), 150.0) + 6.0
	var w := 28.0 + minf(UiStyle.text_w("ui", nm, 18), 130.0) + 12.0
	if bool(b["timed"]):
		w += 8.0 + UiStyle.text_w("ui_bold", UiText.time_text(float(b["left"])), 18)
	return w

func _draw_flag(ci: CanvasItem, b: Dictionary, x: float, cy: float, t: float) -> void:
	var c := Vector2(x + 22.0, cy)
	var frac := float(b["frac"])
	var timed := bool(b["timed"])
	var low := timed and frac < 0.2
	var pu := 0.5 + 0.5 * sin(t * 12.0) if low else 0.0
	ci.draw_circle(c + Vector2(2, 3), 23.5, Color(0, 0, 0, 0.5))
	ci.draw_circle(c, 22.5, UiStyle.BRONZE_LO)
	ci.draw_circle(c, 20.5, Color(0.1, 0.055, 0.04))
	ci.draw_circle(c + Vector2(0, -6.0), 13.0, Color(1.0, 0.8, 0.3, 0.08))
	HudIcons.banner(ci, c + Vector2(1.0, 0.0), 12.0, Color(0.9, 0.18, 0.14).lerp(Color(1.0, 0.5, 0.3), pu), t)
	if timed:
		HudDraw.pie(ci, c, 19.5, frac * TAU, TAU, Color(0, 0, 0, 0.5))
		HudDraw.ring(ci, c, 20.0, 0.0, frac * TAU, Color(1.0, 0.86, 0.45).lerp(Color(1.0, 0.5, 0.4), pu), 3.5)
	else:
		ci.draw_arc(c, 20.0, 0.0, TAU, 32, UiStyle.BRONZE_HI, 3.0, true)
	if low:
		ci.draw_arc(c, 25.0, 0.0, TAU, 32, Color(1.0, 0.9, 0.7, 0.25 + 0.4 * pu), 2.0, true)
	var tx := x + 50.0
	UiStyle.text(ci, "serif", Vector2(tx, cy - 2.0), String(b["name"]), 21, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 150.0, 3)
	if timed:
		UiStyle.text(ci, "ui_bold", Vector2(tx, cy + 19.0), UiText.time_text(float(b["left"])), 18, Color(1.0, 0.7, 0.6) if low else UiStyle.PAPER, UiStyle.HALIGN_LEFT, 70.0, 3)

func _draw_chip(ci: CanvasItem, b: Dictionary, x: float, cy: float) -> void:
	var w := _buff_w(b)
	var r := Rect2(x, cy - 15.0, w, 30.0)
	var col := Color(0.62, 0.9, 1.0)
	HudDraw.plate(ci, r, col, 1.0, 5.0)
	ci.draw_circle(Vector2(x + 18.0, cy), 4.2, Color(0, 0, 0, 0.8))
	ci.draw_circle(Vector2(x + 18.0, cy), 3.0, col)
	UiStyle.text(ci, "ui", Vector2(x + 28.0, cy + 6.0), String(b["name"]), 18, Color(0.95, 0.92, 0.86), UiStyle.HALIGN_LEFT, 130.0, 2)
	if bool(b["timed"]):
		UiStyle.text(ci, "ui_bold", Vector2(x + w - 10.0, cy + 6.0), UiText.time_text(float(b["left"])), 18, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 70.0, 2)
