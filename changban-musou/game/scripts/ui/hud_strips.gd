class_name HudStrips
extends RefCounted
## Wide thin strips at the top center, under the morale bar: the stealth alarm meter (an eye-shaped gauge whose color goes from calm
## to alarm, with a DISGUISED tag) and the duel title strip ("A vs B" and the seconds left). They push the boss bar and the dialogue
## panel down by height(). Reads hud_state() keys alert {on, disguised, value 0..100, stage 0..3} and duel {a, b, left}.

const ALERT_H := 38.0
const DUEL_H := 52.0
const EYE_W := 330.0
const EYE_HALF := 13.0
const EYE_STEPS := 28
const DUEL_W := 740.0
const STAGES := ["QUIET", "SUSPICIOUS", "ALARM", "EXPOSED"]
const STAGES_CN := ["潛行", "警戒", "發現", "暴露"]
## Stage limits of the default stealth rule (stages [30, 60, 100]); the Director sends the stage itself.
const TICKS := [0.3, 0.6]

## {} or {"disguised": bool, "value": 0..100, "stage": 0..3}
var alert := {}
var a_show := 0.0
## {} or {"left": seconds, "a": [en, cn], "b": [en, cn]}
var duel := {}
var d_show := 0.0

var _val := 0.0
var _duel_key := ""
var _names_a := PackedStringArray(["", ""])
var _names_b := PackedStringArray(["", ""])

func clear() -> void:
	alert = {}
	a_show = 0.0
	duel = {}
	d_show = 0.0
	_val = 0.0
	_duel_key = ""

## Stage 0..3 of an alert value when the Director sends none.
static func stage_of(value: float) -> int:
	if value < 30.0:
		return 0
	if value < 60.0:
		return 1
	if value < 100.0:
		return 2
	return 3

## Gauge color: calm teal, yellow, orange, alarm red. k = 0..1.
static func alert_col(k: float) -> Color:
	var stops := [Color(0.3, 0.82, 0.8), Color(1.0, 0.86, 0.36), Color(1.0, 0.54, 0.18), Color(0.95, 0.18, 0.12)]
	var x := clampf(k, 0.0, 1.0) * 3.0
	var i := mini(int(x), 2)
	return (stops[i] as Color).lerp(stops[i + 1], x - i)

func tick(dt: float, hs: Dictionary, battle: Battle) -> void:
	var av: Variant = hs.get("alert")
	if av is Dictionary and (av as Dictionary).size() > 0 and bool((av as Dictionary).get("on", true)):
		var ad: Dictionary = av
		var v := clampf(HudDraw.num(ad.get("value"), 0.0), 0.0, 100.0)
		var first := alert.size() == 0
		alert = {"disguised": bool(ad.get("disguised", false)), "value": v, "stage": clampi(int(HudDraw.num(ad.get("stage"), -1.0)) if ad.has("stage") else stage_of(v), 0, 3)}
		_val = v if first and a_show <= 0.0 else lerpf(_val, v, 1.0 - exp(-6.0 * dt))
		a_show = minf(1.0, a_show + dt * 3.0)
	else:
		a_show = maxf(0.0, a_show - dt * 3.0)
		if a_show <= 0.0:
			alert = {}
	var dv: Variant = hs.get("duel")
	if dv is Dictionary and (dv as Dictionary).size() > 0:
		var dd: Dictionary = dv
		var a := String(dd.get("a", ""))
		var b := String(dd.get("b", ""))
		var key := a + "|" + b
		if key != _duel_key:
			_duel_key = key
			_names_a = resolve_name(battle, a)
			_names_b = resolve_name(battle, b)
		duel = {"left": HudDraw.num(dd.get("left"), -1.0)}
		d_show = minf(1.0, d_show + dt * 3.0)
	else:
		d_show = maxf(0.0, d_show - dt * 3.0)
		if d_show <= 0.0:
			duel = {}
			_duel_key = ""

## Display names [en, cn] for a duel side: an officer id of the battle, "player" (the chosen hero), a hero id, or plain text.
static func resolve_name(battle: Battle, s: String) -> PackedStringArray:
	if battle != null and s != "":
		if s == "player" and is_instance_valid(battle.player):
			return HudDraw.fighter_names(battle.player)
		for f in battle.fighters:
			if is_instance_valid(f) and f.officer_id == s:
				return HudDraw.fighter_names(f)
	return HudDraw.speaker_names({"name": s, "hero": ""})

## Height the strips take under the morale bar (eased, so that the boss bar slides).
func height() -> float:
	return ALERT_H * (1.0 - pow(1.0 - a_show, 3.0)) + DUEL_H * (1.0 - pow(1.0 - d_show, 3.0))

## y = top of the first strip (just under the morale bar).
func draw(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	var cy := y
	if a_show > 0.01 and alert.size() > 0:
		_draw_alert(ci, cx, cy, t)
		cy += ALERT_H * (1.0 - pow(1.0 - a_show, 3.0))
	if d_show > 0.01 and duel.size() > 0:
		_draw_duel(ci, cx, cy, t)

# ---------------------------------------------------------------- alert eye

func _eye(cx: float, cy: float, hh: float, u0: float, u1: float, n: int, up: PackedVector2Array, lo: PackedVector2Array) -> void:
	for i in n + 1:
		var u := lerpf(u0, u1, float(i) / n)
		var h := hh * pow(maxf(0.0, 1.0 - u * u), 0.8)
		up.append(Vector2(cx + u * EYE_W * 0.5, cy - h))
		lo.append(Vector2(cx + u * EYE_W * 0.5, cy + h))

func _draw_alert(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	var ease_k := 1.0 - pow(1.0 - a_show, 3.0)
	var a := clampf(a_show * 1.4, 0.0, 1.0)
	var v := clampf(_val / 100.0, 0.0, 1.0)
	var stage := int(alert["stage"])
	var cy := y + 17.0 - (1.0 - ease_k) * 10.0
	var open := lerpf(0.72, 1.0, smoothstep(0.0, 0.5, v))
	var hh := EYE_HALF * open
	var up := PackedVector2Array()
	var lo := PackedVector2Array()
	_eye(cx, cy, hh, -1.0, 1.0, EYE_STEPS, up, lo)
	var ring := PackedVector2Array()
	for p in up:
		ring.append(p)
	for i in range(EYE_STEPS, -1, -1):
		ring.append(lo[i])
	var hot := stage >= 2
	var pu := 0.5 + 0.5 * sin(t * (11.0 if stage >= 3 else 7.0))
	if hot:
		for i in 3:
			var g := 3.0 + i * 3.0 + pu * 3.0
			var gc := alert_col(v)
			ci.draw_rect(Rect2(cx - EYE_W * 0.5 - g, cy - hh - g, EYE_W + g * 2.0, hh * 2.0 + g * 2.0), Color(gc.r, gc.g, gc.b, (0.1 - i * 0.03) * (0.4 + 0.6 * pu) * a), false, 2.0)
	ci.draw_colored_polygon(ring, Color(0.02, 0.015, 0.015, 0.82 * a))
	if v > 0.004:
		var n := maxi(2, int(EYE_STEPS * v) + 2)
		var fu := PackedVector2Array()
		var fl := PackedVector2Array()
		_eye(cx, cy, hh, -1.0, -1.0 + 2.0 * v, n, fu, fl)
		var poly := PackedVector2Array()
		var cols := PackedColorArray()
		for i in n + 1:
			var k := float(i) / n * v
			var c0 := alert_col(k)
			poly.append(fu[i])
			cols.append(Color(minf(c0.r + 0.2, 1.0), minf(c0.g + 0.2, 1.0), minf(c0.b + 0.2, 1.0), 0.95 * a))
		for i in range(n, -1, -1):
			var k2 := float(i) / n * v
			var c1 := alert_col(k2)
			poly.append(fl[i])
			cols.append(Color(c1.r * 0.62, c1.g * 0.55, c1.b * 0.5, 0.95 * a))
		ci.draw_polygon(poly, cols)
	for tk in TICKS:
		var u: float = float(tk) * 2.0 - 1.0
		var h := hh * pow(maxf(0.0, 1.0 - u * u), 0.8)
		var tx := cx + u * EYE_W * 0.5
		ci.draw_line(Vector2(tx, cy - h + 2.0), Vector2(tx, cy + h - 2.0), Color(0, 0, 0, 0.55 * a), 1.6)
	ring.append(ring[0])
	ci.draw_polyline(ring, Color(0.02, 0.012, 0.01, 0.9 * a), 5.0, true)
	ci.draw_polyline(ring, UiStyle.with_a(UiStyle.BRONZE_MID, a), 2.6, true)
	ci.draw_polyline(up, UiStyle.with_a(UiStyle.BRONZE_HI, 0.9 * a), 1.4, true)
	for sg in [-1.0, 1.0]:
		var ex := cx + float(sg) * (EYE_W * 0.5 + 9.0)
		UiStyle.diamond(ci, Vector2(ex, cy), 6.0, Color(0, 0, 0, 0.8 * a))
		UiStyle.diamond(ci, Vector2(ex, cy), 4.2, UiStyle.with_a(UiStyle.BRONZE_HI, a))
	var col := alert_col(v)
	var ic := Vector2(cx, cy)
	if hot:
		UiStyle.glow(ci, ic, 22.0, Color(col.r, col.g, col.b, 0.45 * pu * a), 5)
	ci.draw_circle(ic, 10.5, Color(0, 0, 0, 0.85 * a))
	ci.draw_circle(ic, 9.0, UiStyle.with_a(UiStyle.BRONZE_HI, a))
	ci.draw_circle(ic, 7.2, Color(col.r, col.g, col.b, a))
	var pw := lerpf(2.6, 1.4, v)
	ci.draw_colored_polygon(PackedVector2Array([ic + Vector2(0, -6.5), ic + Vector2(pw, 0), ic + Vector2(0, 6.5), ic + Vector2(-pw, 0)]), Color(0.02, 0.01, 0.01, 0.95 * a))
	ci.draw_circle(ic + Vector2(-2.6, -2.8), 1.6, Color(1, 1, 1, 0.7 * a))
	var want_cn := UiText.want_cn()
	var sc := alert_col(float(stage) / 3.0)
	var st_lbl := String(STAGES_CN[stage]) if want_cn else String(STAGES[stage])
	UiStyle.text(ci, "ui_bold", Vector2(cx + EYE_W * 0.5 + 24.0, cy + 6.0), st_lbl, 18, Color(sc.r, sc.g, sc.b, a) if stage < 3 else Color(1.0, 0.3 + 0.2 * pu, 0.22, a), UiStyle.HALIGN_LEFT, 130.0, 3)
	if bool(alert["disguised"]):
		var disg_lbl := "偽裝中" if want_cn else "DISGUISED"
		var tw := minf(UiStyle.text_w("ui_bold", disg_lbl, 18), 120.0)
		var r := Rect2(cx - EYE_W * 0.5 - 24.0 - tw - 30.0, cy - 13.0, tw + 30.0, 26.0)
		HudDraw.plate(ci, r, UiStyle.JADE, a, 6.0)
		UiStyle.diamond(ci, Vector2(r.position.x + 17.0, cy), 4.0, UiStyle.with_a(UiStyle.JADE, a))
		UiStyle.text(ci, "ui_bold", Vector2(r.position.x + 28.0, cy + 6.0), disg_lbl, 18, UiStyle.with_a(UiStyle.JADE, a), UiStyle.HALIGN_LEFT, tw + 2.0, 2)

# ---------------------------------------------------------------- duel strip

func _draw_duel(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	var ease_k := 1.0 - pow(1.0 - d_show, 3.0)
	var a := clampf(d_show * 1.4, 0.0, 1.0)
	var oy := (1.0 - ease_k) * -14.0
	var h := 42.0
	var x0 := cx - DUEL_W * 0.5
	var r := Rect2(x0, y + 5.0 + oy, DUEL_W, h)
	var dark := Color(0.03, 0.02, 0.015, 0.78 * a)
	var clear_col := Color(0, 0, 0, 0)
	ci.draw_polygon(PackedVector2Array([Vector2(x0 - 40.0, r.position.y), Vector2(x0 + 40.0, r.position.y), Vector2(x0 + 40.0, r.end.y), Vector2(x0 - 40.0, r.end.y)]), PackedColorArray([clear_col, dark, dark, clear_col]))
	ci.draw_rect(Rect2(x0 + 40.0, r.position.y, DUEL_W - 80.0, h), dark)
	ci.draw_polygon(PackedVector2Array([Vector2(r.end.x - 40.0, r.position.y), Vector2(r.end.x + 40.0, r.position.y), Vector2(r.end.x + 40.0, r.end.y), Vector2(r.end.x - 40.0, r.end.y)]), PackedColorArray([dark, clear_col, clear_col, dark]))
	UiStyle.rule(ci, x0 - 30.0, r.end.x + 30.0, r.position.y, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.6)
	UiStyle.rule(ci, x0 - 30.0, r.end.x + 30.0, r.end.y, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.6)
	var my := r.position.y + h * 0.5
	var base := my + 9.0
	HudIcons.swords(ci, Vector2(cx, my), 15.0, Color(0.92, 0.94, 0.98, a))
	var side_w := DUEL_W * 0.5 - 44.0 - 110.0
	var an := String(_names_a[0])
	var wa := HudDraw.name_pair_w(an, String(_names_a[1]), 26, side_w)
	HudDraw.name_pair(ci, cx - 40.0 - wa * 0.5, base, an, String(_names_a[1]), 26, Color(0.86, 0.94, 1.0, a), side_w, 4)
	var bn := String(_names_b[0])
	var wb := HudDraw.name_pair_w(bn, String(_names_b[1]), 26, side_w)
	HudDraw.name_pair(ci, cx + 40.0 + wb * 0.5, base, bn, String(_names_b[1]), 26, Color(1.0, 0.84, 0.8, a), side_w, 4)
	var tag := "單挑" if UiText.want_cn() else "DUEL"
	UiStyle.text(ci, "serif", Vector2(x0 + 16.0, base - 2.0), tag, 19, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, 80.0, 3)
	var left := float(duel["left"])
	if left >= 0.0:
		var low := left <= 10.0
		var pu := 0.5 + 0.5 * sin(t * 9.0)
		var col := Color(1.0, 0.36 + 0.22 * pu, 0.28 + 0.1 * pu, a) if low else UiStyle.with_a(UiStyle.PAPER, a)
		HudIcons.clock(ci, Vector2(r.end.x - 92.0, my), 9.0, col)
		UiStyle.text(ci, "serif", Vector2(r.end.x - 14.0, base), UiText.time_text(left), 26, col, UiStyle.HALIGN_RIGHT, 70.0, 4)
