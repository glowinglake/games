class_name HudBars
extends RefCounted
## The player block at the bottom left: hero seal, names, health bar with a lag trail and a low-health pulse,
## musou bar with the FULL glow and key prompt, status badges with clock sweeps, and the level plate.

const BAR_W := 540.0
const MUSOU_W := 400.0
const MAX_ICONS := 12
## Left edge of the bars, from the left edge of the block (the seal is on the left of it).
const BX_OFF := 130.0

var en := "HERO"
var cn := ""
var glyph := "?"
var level := 1
## Status badges now: {"id", "frac"} (frac = time left 0..1, -1 = until removed).
var icons: Array[Dictionary] = []

var _hp := 1.0
var _gauge := 0.0
var _alive := true
var _lag := 1.0
var _t := 0.0
var _full_t := 0.0
var _cast_t := 0.0
var _gprev := 0.0
var _st_max := {}

func reset() -> void:
	_lag = 1.0
	_hp = 1.0
	_gauge = 0.0
	_full_t = 0.0
	_cast_t = 0.0
	_gprev = 0.0
	_st_max = {}
	icons = []

## Names, seal glyph and level from the hero data of the player.
func set_hero(data: Dictionary, lvl: int) -> void:
	en = String(data.get("name", ""))
	cn = String(data.get("name_cn", ""))
	if en == "":
		en = "Hero"
	level = maxi(1, lvl)
	if cn != "" and UiStyle.has_cjk():
		glyph = cn.substr(0, 1)
	else:
		glyph = en.substr(0, 1).to_upper()

func tick(dt: float, hp: float, gauge: float, alive: bool) -> void:
	_t += dt
	_hp = hp
	_gauge = gauge
	_alive = alive
	_lag = lerpf(_lag, hp, 1.0 - exp(-4.0 * dt))
	if hp > _lag:
		_lag = hp
	_full_t = _full_t + dt if gauge >= 1.0 else 0.0
	# The bar only drains while musou is cast, so a falling bar means a cast is running.
	if gauge < _gprev - 0.0002:
		_cast_t = 0.3
	else:
		_cast_t = maxf(0.0, _cast_t - dt)
	_gprev = gauge

## st: Fighter.statuses (id -> seconds left, 0 = until removed). Keeps the largest time seen as the full sweep.
func set_statuses(st: Dictionary) -> void:
	var now: Array[Dictionary] = []
	var keep := {}
	for k in st:
		var id := String(k)
		var secs := float(st[k])
		if now.size() >= MAX_ICONS:
			break
		var frac := -1.0
		if secs > 0.0:
			var mx: float = _st_max.get(id, 0.0)
			if secs > mx:
				mx = secs
			_st_max[id] = mx
			frac = clampf(secs / maxf(mx, 0.01), 0.0, 1.0)
		else:
			_st_max.erase(id)
		keep[id] = true
		now.append({"id": id, "frac": frac})
	for k in _st_max.keys():
		if not keep.has(k):
			_st_max.erase(k)
	icons = now

## o = bottom left corner of the block. key = label of the musou key. icons_dx moves the status icons to the right (room for the
## carry plate). Returns the x where the status row ends (the Hud puts the buff chips there).
func draw(ci: CanvasItem, o: Vector2, key: String, icons_dx := 0.0) -> float:
	var sk := 16.0
	var bx := o.x + BX_OFF
	var ec := Vector2(o.x + 58.0, o.y - 82.0)
	_draw_names(ci, bx, o.y - 138.0)
	_draw_health(ci, Rect2(bx, o.y - 122.0, BAR_W, 28.0), sk)
	_draw_musou(ci, Rect2(bx - 6.0, o.y - 78.0, MUSOU_W, 14.0), sk, key)
	for i in icons.size():
		var ic := icons[i]
		HudStatus.draw(ci, String(ic["id"]), Vector2(bx + icons_dx + 19.0 + i * 44.0, o.y - 22.0), 19.0, float(ic["frac"]), _t)
	_draw_seal(ci, ec)
	return bx + icons_dx + icons.size() * 44.0

func _draw_names(ci: CanvasItem, x: float, y: float) -> void:
	var cjk := UiStyle.has_cjk() and cn != ""
	if cjk:
		var w := minf(UiStyle.text_w("title", cn, 42), 260.0)
		UiStyle.text(ci, "title", Vector2(x + 4.0, y), cn, 42, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 260.0, 6, 2)
		UiStyle.text(ci, "serif", Vector2(x + 18.0 + w, y - 4.0), en.to_upper(), 20, Color(0.9, 0.82, 0.66, 0.92), UiStyle.HALIGN_LEFT, BAR_W - w - 40.0, 4)
	else:
		UiStyle.text(ci, "serif", Vector2(x + 4.0, y), en.to_upper(), 40, UiStyle.GOLD, UiStyle.HALIGN_LEFT, BAR_W - 20.0, 6, 2)

func _draw_health(ci: CanvasItem, r: Rect2, sk: float) -> void:
	var hot := 0.0
	if _alive and _hp < Hud.LOW_HP and _hp > 0.0:
		var sev := clampf((Hud.LOW_HP - _hp) / Hud.LOW_HP, 0.0, 1.0)
		var pu := 0.5 + 0.5 * sin(_t * (6.0 + 5.0 * sev))
		hot = 0.45 * pu
		for i in 3:
			var e := 3.0 + i * 3.0 + pu * 3.0
			var ga := (0.17 - i * 0.045) * (0.4 + 0.6 * sev) * (0.5 + 0.5 * pu)
			UiStyle.quad(ci, r.position.x - e, r.position.y - e, r.size.x + e * 2.0, r.size.y + e * 2.0, sk, Color(1.0, 0.2, 0.12, ga), Color(1.0, 0.12, 0.08, ga))
	UiStyle.plate(ci, r, sk, 5.0, hot)
	if _lag > _hp:
		UiStyle.quad(ci, r.position.x + r.size.x * _hp, r.position.y, r.size.x * (_lag - _hp), r.size.y, sk, Color(1.0, 0.92, 0.8, 0.95), Color(0.85, 0.45, 0.3, 0.9))
	var c := HudDraw.hp_cols(_hp, _t)
	HudDraw.fill_bar(ci, r.position.x, r.position.y, r.size.x, r.size.y, sk, _hp, c[0], c[1], _t)
	for i in range(1, 10):
		var tx := r.position.x + r.size.x * i / 10.0
		ci.draw_line(Vector2(tx + sk, r.position.y), Vector2(tx, r.end.y), Color(0, 0, 0, 0.35), 1.0)

func _draw_musou(ci: CanvasItem, r: Rect2, sk: float, key: String) -> void:
	var full := _gauge >= 1.0
	var hot := full or _cast_t > 0.0
	var pu := 0.5 + 0.5 * sin(_t * 8.0)
	if hot:
		for i in 4:
			var e := 3.0 + i * 3.0 + pu * 3.0
			UiStyle.quad(ci, r.position.x - e, r.position.y - e, r.size.x + e * 2.0, r.size.y + e * 2.0, sk, Color(1.0, 0.7, 0.2, 0.16 - i * 0.035), Color(1.0, 0.5, 0.1, 0.16 - i * 0.035))
	UiStyle.plate(ci, r, sk, 4.0, 0.0)
	var gt := Color(1.0, 0.86, 0.4)
	var gb := Color(0.95, 0.42, 0.08)
	if hot:
		gt = gt.lerp(Color(1, 1, 0.9), pu * 0.6)
		gb = gb.lerp(Color(1, 0.75, 0.3), pu * 0.6)
	HudDraw.fill_bar(ci, r.position.x, r.position.y, r.size.x, r.size.y, sk, _gauge, gt, gb, _t)
	if full:
		var q := 0.65 + 0.35 * sin(_full_t * 8.0)
		var cjk := UiStyle.has_cjk()
		var kind := "title" if cjk else "serif"
		var word := "無雙" if cjk else "MUSOU"
		var tx := r.end.x + 34.0
		var ww := minf(UiStyle.text_w(kind, word, 32), 130.0)
		UiStyle.text(ci, kind, Vector2(tx, r.end.y + 6.0), word, 32, Color(1.0, 0.82, 0.35, q), UiStyle.HALIGN_LEFT, 130.0, 5, 1)
		var hx := tx + ww + 18.0
		UiStyle.text(ci, "ui_bold", Vector2(hx, r.end.y + 1.0), "HOLD", 18, Color(1.0, 0.92, 0.7, q), UiStyle.HALIGN_LEFT, 70.0, 3)
		HudDraw.caps(ci, hx + UiStyle.text_w("ui_bold", "HOLD", 18) + 12.0, r.end.y + 3.0, [key], 18, q)

func _draw_seal(ci: CanvasItem, ec: Vector2) -> void:
	ci.draw_circle(ec + Vector2(3, 5), 58.0, Color(0, 0, 0, 0.45))
	ci.draw_circle(ec, 56.0, UiStyle.BRONZE_LO)
	ci.draw_arc(ec, 53.0, 0.0, TAU, 56, UiStyle.BRONZE_HI, 5.0, true)
	ci.draw_arc(ec, 47.0, 0.0, TAU, 56, UiStyle.BRONZE_MID, 2.0, true)
	ci.draw_circle(ec, 44.0, Color(0.05, 0.03, 0.025))
	ci.draw_circle(ec, 40.0, Color(0.1, 0.06, 0.05))
	ci.draw_arc(ec, 56.5, PI * 1.1, PI * 1.7, 20, Color(1, 0.96, 0.8, 0.5), 1.5, true)
	for i in 8:
		var a := i * TAU / 8.0 + PI / 8.0
		UiStyle.diamond(ci, ec + Vector2(cos(a), sin(a)) * 50.5, 2.6, UiStyle.GOLD)
	UiStyle.seal(ci, ec, 54.0, glyph)
	# Level plate on the lower right of the medallion.
	var lc := ec + Vector2(42.0, 42.0)
	ci.draw_circle(lc + Vector2(1.5, 2.5), 19.0, Color(0, 0, 0, 0.5))
	ci.draw_circle(lc, 19.0, UiStyle.BRONZE_MID)
	ci.draw_circle(lc, 16.5, Color(0.07, 0.045, 0.04))
	ci.draw_arc(lc, 17.5, 0.0, TAU, 28, UiStyle.BRONZE_HI, 2.0, true)
	UiStyle.text(ci, "ui_bold", Vector2(lc.x, lc.y + 7.0), str(level), 20, UiStyle.PAPER, UiStyle.HALIGN_CENTER, 28.0)
