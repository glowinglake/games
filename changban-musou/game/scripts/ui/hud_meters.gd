class_name HudMeters
extends RefCounted
## Two thin meters of the battle: the morale bar at the top center (ally blue to the left, enemy red to the right)
## and the base capture bar that shows while the player stands inside the radius of a base. A base that is being built
## (hud_state bases[].build between 0 and 1) shows the same strip as a build bar.

const MORALE_W := 560.0
const CAP_W := 420.0

var morale_ally := 1.0
var morale_enemy := 1.0
var has_morale := false
## Base the player stands in now (a copy of the hud_state entry) or {}.
var base := {}
## 0..1, slides the capture bar in and out.
var cap_show := 0.0

var _shown_a := 1.0
var _shown_e := 1.0
var _cap_v := 0.0
var _build_v := 0.0
var _last := {}

func clear() -> void:
	has_morale = false
	base = {}
	cap_show = 0.0
	_last = {}

## The base that contains pp, or {}. When bases overlap the one whose center is nearest wins.
static func base_at(bases: Array, pp: Vector2) -> Dictionary:
	var best := {}
	var best_d := 1.0e9
	for b in bases:
		var bd: Dictionary = b
		var pos: Variant = bd.get("pos")
		if not (pos is Vector2):
			continue
		var d := pp.distance_to(pos as Vector2)
		if d <= float(bd.get("radius", 8.0)) and d < best_d:
			best = bd
			best_d = d
	return best

func tick(dt: float, hs: Dictionary, pp: Vector2) -> void:
	has_morale = hs.has("morale_ally") and hs.has("morale_enemy")
	if has_morale:
		morale_ally = clampf(float(hs["morale_ally"]), 0.0, 1.0)
		morale_enemy = clampf(float(hs["morale_enemy"]), 0.0, 1.0)
		_shown_a = lerpf(_shown_a, morale_ally, 1.0 - exp(-4.0 * dt))
		_shown_e = lerpf(_shown_e, morale_enemy, 1.0 - exp(-4.0 * dt))
	var bl: Array = hs.get("bases", [])
	base = base_at(bl, pp)
	if base.size() > 0:
		_last = base
		_cap_v = lerpf(_cap_v, clampf(float(base.get("capture", 0.0)), 0.0, 1.0), 1.0 - exp(-8.0 * dt))
		_build_v = lerpf(_build_v, clampf(HudDraw.num(base.get("build"), 0.0), 0.0, 1.0), 1.0 - exp(-8.0 * dt))
		cap_show = minf(1.0, cap_show + dt * 5.0)
	else:
		cap_show = maxf(0.0, cap_show - dt * 4.0)

## Morale bar, centered on cx, top edge at y.
func draw_morale(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	if not has_morale:
		return
	var h := 10.0
	var x0 := cx - MORALE_W * 0.5
	var ally := Profile.team_color(0)
	var enemy := Profile.team_color(1)
	var cy := y + 11.0
	ci.draw_rect(Rect2(x0 - 3.0, cy - h * 0.5 - 3.0, MORALE_W + 6.0, h + 6.0), Color(0, 0, 0, 0.55))
	ci.draw_rect(Rect2(x0 - 3.0, cy - h * 0.5 - 3.0, MORALE_W + 6.0, h + 6.0), UiStyle.with_a(UiStyle.BRONZE_MID, 0.9), false, 1.5)
	var half := MORALE_W * 0.5
	var wa := half * _shown_a
	var we := half * _shown_e
	UiStyle.quad(ci, cx - wa, cy - h * 0.5, wa, h, 0.0, ally.lightened(0.25), ally.darkened(0.35))
	UiStyle.quad(ci, cx, cy - h * 0.5, we, h, 0.0, enemy.lightened(0.2), enemy.darkened(0.4))
	ci.draw_rect(Rect2(x0, cy - h * 0.5, MORALE_W, h * 0.4), Color(1, 1, 1, 0.1))
	for i in range(1, 10):
		var tx := x0 + MORALE_W * i / 10.0
		ci.draw_line(Vector2(tx, cy - h * 0.5), Vector2(tx, cy + h * 0.5), Color(0, 0, 0, 0.35), 1.0)
	UiStyle.diamond(ci, Vector2(cx, cy), 8.5, Color(0, 0, 0, 0.9))
	UiStyle.diamond(ci, Vector2(cx, cy), 6.5, UiStyle.GOLD)
	var rout_a := morale_ally < 0.25
	var rout_e := morale_enemy < 0.25
	var pu := 0.5 + 0.5 * sin(t * 8.0)
	var want_cn := UiText.want_cn()
	UiStyle.text(ci, "ui_bold", Vector2(x0 - 16.0, cy + 6.0), "我軍" if want_cn else "ALLY", 18, Color(ally.r, ally.g, ally.b, 0.6 + 0.4 * pu) if rout_a else ally.lightened(0.3), UiStyle.HALIGN_RIGHT, 80.0, 3)
	UiStyle.text(ci, "ui_bold", Vector2(x0 + MORALE_W + 16.0, cy + 6.0), "敵軍" if want_cn else "ENEMY", 18, Color(enemy.r, enemy.g, enemy.b, 0.6 + 0.4 * pu) if rout_e else enemy.lightened(0.25), UiStyle.HALIGN_LEFT, 90.0, 3)

## True when the base is a build site that is under construction (build strictly between 0 and 1).
static func is_building(b: Dictionary) -> bool:
	var v := HudDraw.num(b.get("build"), 0.0)
	return v > 0.0005 and v < 0.9995

## Capture strip, centered on cx, top edge at y. About 52 px high, so that it can sit at the very bottom, below the middle of the screen.
func draw_capture(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	if cap_show <= 0.01 or _last.size() == 0:
		return
	var a := cap_show
	var ease_k := 1.0 - pow(1.0 - a, 3.0)
	var oy := (1.0 - ease_k) * 30.0
	var b := _last
	if is_building(b):
		_draw_build(ci, b, cx, y, t, a, oy)
		return
	var ally := Profile.team_color(0)
	var enemy := Profile.team_color(1)
	var own := String(b.get("owner", "neutral"))
	var contested := bool(b.get("contested", false))
	var held := own == "ally" and _cap_v >= 0.99
	var x := cx - CAP_W * 0.5
	var by := y + 31.0 + oy
	var h := 15.0
	var pu := 0.5 + 0.5 * sin(t * 9.0)
	var want_cn := UiText.want_cn()
	var state := ("已佔領" if want_cn else "SECURED") if held else (("爭奪中" if want_cn else "CONTESTED") if contested else (("奪取中" if want_cn else "CAPTURING") if _cap_v > 0.01 else ("據點" if want_cn else "BASE")))
	var scol := Color(1.0, 0.72 + 0.2 * pu, 0.3, a) if contested else UiStyle.with_a(UiStyle.PAPER_DIM, a)
	if held:
		scol = UiStyle.with_a(UiStyle.JADE, a)
	var bname := UiText.pick(String(b.get("name", "Base")), String(b.get("name_cn", "")))
	var pct := "%d%%" % int(round(_cap_v * 100.0))
	var pw := UiStyle.text_w("ui_bold", pct, 20)
	UiStyle.text(ci, "serif", Vector2(x, y + 22.0 + oy), bname, 26, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, CAP_W - 220.0, 4)
	UiStyle.text(ci, "ui_bold", Vector2(x + CAP_W, y + 21.0 + oy), pct, 20, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_RIGHT, 80.0, 3)
	UiStyle.text(ci, "ui_bold", Vector2(x + CAP_W - pw - 14.0, y + 21.0 + oy), state, 18, scol, UiStyle.HALIGN_RIGHT, 140.0, 3)
	var r := Rect2(x, by, CAP_W, h)
	if contested:
		for i in 3:
			var e := 2.0 + i * 3.0 + pu * 2.0
			ci.draw_rect(r.grow(e), Color(1.0, 0.65, 0.2, (0.2 - i * 0.055) * a), false, 2.0)
	ci.draw_rect(r.grow(3.0), Color(0, 0, 0, 0.6 * a))
	var wa := CAP_W * _cap_v
	UiStyle.quad(ci, x + wa, by, CAP_W - wa, h, 0.0, UiStyle.with_a(enemy.lightened(0.15), a), UiStyle.with_a(enemy.darkened(0.45), a))
	UiStyle.quad(ci, x, by, wa, h, 0.0, UiStyle.with_a(ally.lightened(0.3), a), UiStyle.with_a(ally.darkened(0.35), a))
	ci.draw_rect(Rect2(x, by, CAP_W, h * 0.42), Color(1, 1, 1, 0.12 * a))
	if wa > 2.0 and wa < CAP_W - 2.0:
		ci.draw_line(Vector2(x + wa, by - 3.0), Vector2(x + wa, by + h + 3.0), Color(1.0, 0.95, 0.8, a), 2.5)
		UiStyle.diamond(ci, Vector2(x + wa, by + h * 0.5), 5.5, Color(1.0, 0.9, 0.55, a))
	ci.draw_rect(r.grow(3.0), UiStyle.with_a(UiStyle.BRONZE_HI, 0.95 * a), false, 1.6)

## The build bar: same place and size as the capture bar. One gold-to-jade fill with plank marks and a moving work stripe.
func _draw_build(ci: CanvasItem, b: Dictionary, cx: float, y: float, t: float, a: float, oy: float) -> void:
	var x := cx - CAP_W * 0.5
	var by := y + 31.0 + oy
	var h := 15.0
	var v := _build_v
	var bname := UiText.pick(String(b.get("name", "Base")), String(b.get("name_cn", "")))
	var pct := "%d%%" % int(round(v * 100.0))
	var pw := UiStyle.text_w("ui_bold", pct, 20)
	UiStyle.text(ci, "serif", Vector2(x, y + 22.0 + oy), bname, 26, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, CAP_W - 220.0, 4)
	UiStyle.text(ci, "ui_bold", Vector2(x + CAP_W, y + 21.0 + oy), pct, 20, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_RIGHT, 80.0, 3)
	UiStyle.text(ci, "ui_bold", Vector2(x + CAP_W - pw - 14.0, y + 21.0 + oy), "架設中" if UiText.want_cn() else "BUILDING", 18, UiStyle.with_a(UiStyle.JADE, a), UiStyle.HALIGN_RIGHT, 140.0, 3)
	var r := Rect2(x, by, CAP_W, h)
	ci.draw_rect(r.grow(3.0), Color(0, 0, 0, 0.6 * a))
	var wa := CAP_W * v
	UiStyle.quad(ci, x, by, wa, h, 0.0, Color(1.0, 0.84, 0.4, a), Color(0.84, 0.46, 0.12, a))
	ci.draw_rect(Rect2(x, by, CAP_W, h * 0.42), Color(1, 1, 1, 0.12 * a))
	for i in range(1, 10):
		var tx := x + CAP_W * i / 10.0
		ci.draw_line(Vector2(tx, by), Vector2(tx, by + h), Color(0, 0, 0, 0.4 * a), 1.0)
	var sx := fmod(t * 40.0, 24.0)
	var xs := sx
	while xs < wa - 2.0:
		var x0 := x + xs
		var x1 := minf(x0 + 9.0, x + wa)
		ci.draw_colored_polygon(PackedVector2Array([Vector2(x0 + 5.0, by), Vector2(x1 + 5.0, by), Vector2(x1, by + h), Vector2(x0, by + h)]), Color(1, 1, 1, 0.1 * a))
		xs += 24.0
	if wa > 2.0:
		ci.draw_line(Vector2(x + wa, by - 3.0), Vector2(x + wa, by + h + 3.0), Color(1.0, 0.95, 0.8, a), 2.5)
		UiStyle.diamond(ci, Vector2(x + wa, by + h * 0.5), 5.5, Color(1.0, 0.9, 0.55, a))
	ci.draw_rect(r.grow(3.0), UiStyle.with_a(UiStyle.BRONZE_HI, 0.95 * a), false, 1.6)
