class_name HudBoss
extends RefCounted
## Boss bar at the top center, below the morale bar: a wide bronze bar, the name in both languages, a segmented health bar with a
## damage trail and a red seal. It slides in when a boss is near (or locked) and slides out after the defeat.

const NEAR := 70.0
const SEGMENTS := 10
const BAR_W := 760.0
const LINGER := 1.4

## Snapshot of the boss now: {} or {"en","cn","hp","lag","glyph","dead"}
var info := {}
## 0..1, how far the bar has slid in.
var slide := 0.0

var _id := 0
var _gone_t := 0.0
var _lag := 1.0

func clear() -> void:
	info = {}
	slide = 0.0
	_id = 0
	_gone_t = 0.0

## 0..1, eased: how far the bar is on the screen (0 when there is none).
func shown() -> float:
	if info.size() == 0:
		return 0.0
	return 1.0 - pow(1.0 - slide, 3.0)

## The live boss that the bar shows: the nearest within 70 m, or the lock target when it is a boss. null when there is none.
static func pick(battle: Battle, pf: Fighter) -> Fighter:
	var best: Fighter = null
	var best_d := 1.0e9
	var lt: Fighter = battle.lock_target
	for f in battle.fighters:
		if not is_instance_valid(f) or not f.boss or not f.alive() or f == pf:
			continue
		var d := 0.0
		if is_instance_valid(pf):
			d = Vector2(f.global_position.x, f.global_position.z).distance_to(Vector2(pf.global_position.x, pf.global_position.z))
		if (d <= NEAR or f == lt) and d < best_d:
			best = f
			best_d = d
	return best

func tick(dt: float, battle: Battle, pf: Fighter) -> void:
	var b := pick(battle, pf)
	if b != null:
		var id := b.get_instance_id()
		var hp := clampf(b.hp / maxf(b.hp_max, 1.0), 0.0, 1.0)
		if id != _id:
			_id = id
			_lag = hp
		_lag = maxf(hp, lerpf(_lag, hp, 1.0 - exp(-3.0 * dt)))
		var nm := HudDraw.fighter_names(b)
		var en := String(nm[0]) if String(nm[0]) != "" else "Boss"
		var cn := String(nm[1])
		var glyph := cn.substr(0, 1) if (cn != "" and UiStyle.has_cjk()) else en.substr(0, 1).to_upper()
		info = {"en": en, "cn": cn, "hp": hp, "lag": _lag, "glyph": glyph, "dead": false}
		_gone_t = 0.0
		slide = minf(1.0, slide + dt * 2.2)
		return
	if info.size() == 0:
		slide = maxf(0.0, slide - dt * 2.0)
		return
	# The boss is gone (defeated, or out of range): drain the bar, linger a moment, then slide out.
	var was_dead := _id != 0 and not _still_alive(battle)
	if was_dead:
		info["dead"] = true
		info["hp"] = 0.0
	_lag = maxf(0.0, lerpf(_lag, float(info["hp"]), 1.0 - exp(-3.0 * dt)))
	info["lag"] = _lag
	_gone_t += dt
	var wait := LINGER if was_dead else 0.2
	if _gone_t > wait:
		slide = maxf(0.0, slide - dt * 2.0)
		if slide <= 0.0:
			info = {}
			_id = 0

func _still_alive(battle: Battle) -> bool:
	for f in battle.fighters:
		if is_instance_valid(f) and f.get_instance_id() == _id:
			return f.alive()
	return false

## cx = center x, y = top of the plate. The plate is about 100 px high.
func draw(ci: CanvasItem, cx: float, y: float, t: float) -> void:
	if info.size() == 0 or slide <= 0.01:
		return
	var k := 1.0 - pow(1.0 - slide, 3.0)
	var oy := (1.0 - k) * -120.0
	var a := clampf(slide * 1.5, 0.0, 1.0)
	var x := cx - BAR_W * 0.5
	var by := y + 52.0 + oy
	var h := 24.0
	var sk := 12.0
	var hp := float(info["hp"])
	var lg := float(info["lag"])
	var dead := bool(info["dead"])
	var name_y := y + 38.0 + oy
	HudDraw.name_pair(ci, cx, name_y, String(info["en"]), String(info["cn"]), 28, Color(1.0, 0.9, 0.7, a) if not dead else Color(0.7, 0.66, 0.6, a), BAR_W - 120.0, 5)
	# bar
	var r := Rect2(x, by, BAR_W, h)
	UiStyle.plate(ci, r, sk, 5.0, 0.0)
	if lg > hp:
		UiStyle.quad(ci, x + BAR_W * hp, by, BAR_W * (lg - hp), h, sk, Color(1.0, 0.92, 0.8, 0.95), Color(0.85, 0.45, 0.3, 0.9))
	var top := Color(1.0, 0.5, 0.3)
	var bot := Color(0.62, 0.07, 0.05)
	if hp < 0.25:
		var p := 0.5 + 0.5 * sin(t * 9.0)
		top = top.lerp(Color(1.0, 0.85, 0.6), p * 0.35)
	HudDraw.fill_bar(ci, x, by, BAR_W, h, sk, hp, top, bot, t)
	for i in range(1, SEGMENTS):
		var tx := x + BAR_W * i / float(SEGMENTS)
		ci.draw_line(Vector2(tx + sk, by - 1.0), Vector2(tx, by + h + 1.0), Color(0.03, 0.02, 0.015, 0.9), 3.0)
		ci.draw_line(Vector2(tx + sk + 1.5, by), Vector2(tx + 1.5, by + h), Color(1.0, 0.85, 0.6, 0.18), 1.0)
	# seal at the left end, ornament at the right end
	var sc := Vector2(x - 34.0, by + h * 0.5)
	ci.draw_circle(sc + Vector2(2, 3), 30.0, Color(0, 0, 0, 0.5))
	ci.draw_circle(sc, 29.0, UiStyle.BRONZE_LO)
	ci.draw_arc(sc, 27.0, 0.0, TAU, 40, UiStyle.BRONZE_HI, 4.0, true)
	ci.draw_circle(sc, 22.0, Color(0.06, 0.035, 0.03))
	UiStyle.seal(ci, sc, 32.0, String(info["glyph"]))
	UiStyle.diamond(ci, Vector2(x + BAR_W + sk + 22.0, by + h * 0.5), 9.0, Color(0, 0, 0, 0.7))
	UiStyle.diamond(ci, Vector2(x + BAR_W + sk + 22.0, by + h * 0.5), 7.0, UiStyle.BRONZE_HI)
	UiStyle.diamond(ci, Vector2(x + BAR_W + sk + 22.0, by + h * 0.5), 3.0, Color(0.5, 0.08, 0.05))
