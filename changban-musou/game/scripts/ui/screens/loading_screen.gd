class_name LoadingScreen
extends UiScreen
## Loading: the campaign name, the chosen hero and weapon, a wide bronze progress bar, a status line, and a lore tip that changes every 7 s.
## ctx: {cfg: {campaign, hero, weapon (tier), difficulty, mode}}. App opens it, then calls set_progress(p, text) every frame.
## No input. The bar eases toward the progress, never moves back, and never shows 100 percent before the progress is 1.0.

const TIP_TIME := 7.0
const TIP_FADE := 0.9
const BAR := Rect2(100.0, 936.0, 1700.0, 30.0)
const SKEW := 16.0
const CX_TIP := 984.0
const TIP_W := 800.0

var _title := ""
var _title_cn := ""
var _sub := ""
var _hero_id := ""
var _hero: Dictionary = {}
var _hero_name := ""
var _hero_cn := ""
var _weapon := ""
var _tier := ""
var _diff := ""
var _stars := 1
var _tip0 := 0
var _target := 0.0
var _shown := 0.0
var _status := ""

func on_open() -> void:
	backdrop = "ink"
	var cfg: Dictionary = ctx.get("cfg", {})
	var cid := String(cfg.get("campaign", ""))
	var camp: Dictionary = GameData.campaign(cid) if cid != "" else {}
	var tn := UiText.names(String(camp.get("title", "Loading")), String(camp.get("title_cn", "")))
	_title = tn[0]
	_title_cn = tn[1]
	var yr := UiText.year_text(int(camp.get("year", 0)))
	var place := String(camp.get("place", ""))
	_sub = yr + ("   ·   " if yr != "" and place != "" else "") + place
	_hero_id = String(cfg.get("hero", ""))
	_hero = GameData.hero(_hero_id) if _hero_id != "" else {}
	if _hero.is_empty():
		_hero_name = "Hero"
		_hero_cn = ""
	else:
		var hn := UiText.hero_names(_hero)
		_hero_name = hn[0]
		_hero_cn = hn[1]
	var wp: Dictionary = GameData.weapon(_hero_id) if _hero_id != "" else {}
	var wn := UiText.names(String(wp.get("name", "")), String(wp.get("name_cn", "")))
	_weapon = wn[0]
	var tiers: Array = wp.get("tiers", [])
	var ti := clampi(int(cfg.get("weapon", 0)), 0, maxi(0, tiers.size() - 1))
	_tier = ""
	if tiers.size() > 0:
		_tier = "Tier %d  ·  %s" % [ti + 1, String((tiers[ti] as Dictionary).get("name", ""))]
	var dname := String(cfg.get("difficulty", "normal"))
	_diff = UiText.difficulty_name(dname)
	_stars = UiText.difficulty_stars(dname)
	_tip0 = stable_hash(cid)
	_target = 0.0
	_shown = 0.0
	_status = ""

## Loading cannot be cancelled.
func on_back() -> void:
	pass

## The same text always gives the same number, so a campaign always starts on the same tip.
static func stable_hash(s: String) -> int:
	var h := 17
	for i in s.length():
		h = (h * 31 + s.unicode_at(i)) % 1000003
	return h

# ---------------------------------------------------------------- progress

## App calls this every frame. p is 0..1. The bar never moves back. text replaces the status line when it is not empty.
func set_progress(p: float, text := "") -> void:
	_target = maxf(_target, clampf(p, 0.0, 1.0))
	if text != "":
		_status = text

func tick(dt: float) -> void:
	_shown += (_target - _shown) * (1.0 - exp(-dt * 7.0))
	if _target - _shown < 0.0008:
		_shown = _target

func _done() -> bool:
	return _target >= 1.0 and _shown >= 0.998

## The percent number that is shown: 99 at most until the progress is 1.0 and the bar has arrived.
func percent() -> int:
	if _done():
		return 100
	return mini(99, floori(_shown * 100.0))

## The bar fill that is drawn, 0..1. Below 1.0 until the progress is 1.0.
func bar_value() -> float:
	if _done():
		return 1.0
	return minf(_shown, 0.995)

func target() -> float:
	return _target

func status_text() -> String:
	if _status != "":
		return _status
	if _target >= 1.0:
		return "Ready"
	if _target < 0.3:
		return "Reading the orders"
	if _target < 0.6:
		return "Building the battlefield"
	if _target < 0.9:
		return "Calling the soldiers"
	return "Almost ready"

# ---------------------------------------------------------------- drawing

func paint() -> void:
	_header()
	_hero_card()
	_tip_block()
	_progress()

func _header() -> void:
	var k := ease_in(0.0, 0.7)
	var up := _title.to_upper()
	UiStyle.text(self, "serif", Vector2(96.0 - (1.0 - k) * 50.0, 124.0), up, 76, UiStyle.with_a(UiStyle.GOLD, k), UiStyle.HALIGN_LEFT, 1728.0, 7, 3, Color(0.35, 0.18, 0.06, k))
	var x := 98.0
	if _title_cn != "":
		var cn_w := minf(UiStyle.text_w("title", _title_cn, 46), 560.0)
		UiStyle.text(self, "title", Vector2(x, 180.0), _title_cn, 46, UiStyle.with_a(UiStyle.PAPER, 0.85 * k), UiStyle.HALIGN_LEFT, 560.0, 4)
		x += cn_w + 30.0
		if _sub != "":
			UiStyle.diamond(self, Vector2(x, 168.0), 5.0, UiStyle.with_a(UiStyle.BRONZE_HI, k))
			x += 28.0
	UiStyle.text(self, "ui", Vector2(x, 178.0), _sub, 28, UiStyle.with_a(UiStyle.PAPER_DIM, k), UiStyle.HALIGN_LEFT, UiStyle.STAGE.x - 96.0 - x)
	UiStyle.rule(self, 96.0, UiStyle.STAGE.x - 96.0, 210.0, UiStyle.BRONZE_HI, 2.0)
	UiStyle.diamond(self, Vector2(UiStyle.STAGE.x - 96.0, 210.0), 5.0, UiStyle.GOLD)

func _hero_card() -> void:
	var k := ease_in(0.15, 0.6)
	var card := Rect2(96.0 - (1.0 - k) * 40.0, 252.0, 400.0, 572.0)
	UiStyle.panel(self, card, "", UiStyle.BRONZE_MID, 0.86)
	var cx := card.get_center().x
	var pr := Rect2(cx - 150.0, card.position.y + 24.0, 300.0, 300.0)
	UiPortrait.draw(self, pr, _hero_id, _hero, false, t)
	draw_rect(pr.grow(3.0), UiStyle.BRONZE_HI, false, 2.0)
	var y := pr.end.y + 52.0
	UiStyle.text(self, "serif", Vector2(cx, y), _hero_name, 38, UiStyle.GOLD, UiStyle.HALIGN_CENTER, card.size.x - 48.0, 5, 2, Color(0.35, 0.18, 0.06))
	if _hero_cn != "":
		UiStyle.text(self, "title", Vector2(cx, y + 42.0), _hero_cn, 34, UiStyle.with_a(UiStyle.PAPER, 0.85), UiStyle.HALIGN_CENTER, card.size.x - 48.0, 3)
	var dy := y + (62.0 if _hero_cn != "" else 20.0)
	UiStyle.divider(self, card.position.x + 36.0, card.end.x - 36.0, dy)
	var wy := dy + 40.0
	if _weapon != "":
		UiStyle.text(self, "serif", Vector2(cx, wy), _weapon, 26, UiStyle.PAPER, UiStyle.HALIGN_CENTER, card.size.x - 48.0)
		wy += 34.0
	if _tier != "":
		UiStyle.text(self, "ui", Vector2(cx, wy), _tier, 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, card.size.x - 48.0)
		wy += 34.0
	var dw := UiStyle.text_w("ui", _diff, 22)
	var sw := UiStyle.stars_w(4, 7.0)
	var gx := cx - (dw + 16.0 + sw) * 0.5
	UiStyle.text(self, "ui", Vector2(gx, wy), _diff, 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 200.0)
	UiStyle.stars(self, gx + dw + 16.0, wy - 7.0, _stars, 4, 7.0)

## The tip that is shown now. A new one every 7 s, starting from a number that depends on the campaign.
func current_tip() -> String:
	return UiText.tip(_tip0 + int(t / TIP_TIME))

func _tip_block() -> void:
	var n := int(t / TIP_TIME)
	var k := clampf(fmod(t, TIP_TIME) / TIP_FADE, 0.0, 1.0)
	var a0 := ease_in(0.4, 0.8)
	UiStyle.text(self, "serif", Vector2(CX_TIP, 372.0), "TIP", 30, UiStyle.with_a(UiStyle.GOLD, a0), UiStyle.HALIGN_CENTER, 200.0, 4, 2, Color(0.35, 0.18, 0.06, a0))
	UiStyle.rule(self, CX_TIP - 330.0, CX_TIP - 50.0, 360.0, UiStyle.with_a(UiStyle.BRONZE_HI, 0.8 * a0), 1.4)
	UiStyle.rule(self, CX_TIP + 50.0, CX_TIP + 330.0, 360.0, UiStyle.with_a(UiStyle.BRONZE_HI, 0.8 * a0), 1.4)
	# Cross-fade: the old tip fades out and drifts up in the first half, the new one fades in and settles in the second half.
	# (Two texts at the same place at the same time would be unreadable.)
	if n > 0 and k < 0.5:
		var o := clampf(k * 2.0, 0.0, 1.0)
		_tip_text(UiText.tip(_tip0 + n - 1), 1.0 - o, -14.0 * o)
	elif n > 0:
		var i := clampf(k * 2.0 - 1.0, 0.0, 1.0)
		_tip_text(current_tip(), i, 14.0 * (1.0 - i))
	else:
		var f := clampf(k, 0.0, 1.0)
		_tip_text(current_tip(), f * a0, 14.0 * (1.0 - f))
	UiStyle.divider(self, CX_TIP - 330.0, CX_TIP + 330.0, 712.0, UiStyle.with_a(UiStyle.BRONZE_MID, a0))

## The narrowest width that keeps the same number of lines, so that the last line is not a single word.
func _balanced_w(s: String, fs: int, w: float) -> float:
	var n := UiStyle.wrap_text("ui", s, fs, w).size()
	var bw := w
	while bw > w * 0.6 and UiStyle.wrap_text("ui", s, fs, bw - 24.0).size() == n:
		bw -= 24.0
	return bw

func _tip_text(s: String, a: float, dy: float) -> void:
	if a <= 0.01:
		return
	var w := _balanced_w(s, 40, TIP_W)
	var ph := minf(UiStyle.para_h("ui", s, 40, w, 1.5), 240.0)
	UiStyle.para(self, "ui", Rect2(CX_TIP - w * 0.5, 410.0 + (240.0 - ph) * 0.5 + dy, w, ph), s, 40, UiStyle.with_a(UiStyle.PAPER, a), 1.5, 4, UiStyle.HALIGN_CENTER)

func _progress() -> void:
	var a := ease_in(0.5, 0.6)
	_spinner(Vector2(138.0, 886.0), 28.0, a)
	UiStyle.text(self, "ui", Vector2(200.0, 900.0), status_text(), 28, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_LEFT, 1250.0)
	UiStyle.text(self, "serif", Vector2(UiStyle.STAGE.x - 96.0, 906.0), "%d%%" % percent(), 66, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_RIGHT, 260.0, 6, 3, Color(0.35, 0.18, 0.06, a))
	UiStyle.plate(self, BAR, SKEW, 5.0, 0.0)
	var v := bar_value()
	_fill_bar(BAR.position.x, BAR.position.y, BAR.size.x, BAR.size.y, SKEW, v)
	for i in range(1, 10):
		var tx := BAR.position.x + BAR.size.x * i / 10.0
		draw_line(Vector2(tx + SKEW, BAR.position.y), Vector2(tx, BAR.end.y), Color(0, 0, 0, 0.35), 1.0)
	if _done():
		var pu := 0.5 + 0.5 * sin(t * 8.0)
		UiStyle.quad(self, BAR.position.x, BAR.position.y, BAR.size.x, BAR.size.y, SKEW, Color(1.0, 0.95, 0.7, 0.18 * pu), Color(1.0, 0.8, 0.4, 0.05 * pu))

## The bronze fill with a lacquer sheen, a moving glint, and the ragged brush end of the HUD bars.
func _fill_bar(x: float, y: float, w: float, h: float, sk: float, v: float) -> void:
	var fw := w * clampf(v, 0.0, 1.0)
	if fw < 1.0:
		return
	var top := Color(1.0, 0.88, 0.52)
	var bot := Color(0.78, 0.46, 0.14)
	UiStyle.quad(self, x, y, fw, h, sk, top, bot)
	UiStyle.quad(self, x, y, fw, h * 0.45, sk * 0.55, Color(1, 1, 1, 0.26), Color(1, 1, 1, 0.04))
	UiStyle.quad(self, x, y + h * 0.85, fw, h * 0.15, 0.0, Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.3))
	var gx := fmod(t * 520.0, w * 1.5) - 120.0
	var g0 := clampf(gx, 0.0, fw)
	var g1 := clampf(gx + 70.0, 0.0, fw)
	if g1 - g0 > 1.0:
		var wh := Color(1, 1, 1, 0.34)
		var wl := Color(1, 1, 1, 0.06)
		draw_polygon(PackedVector2Array([Vector2(x + g0 + sk, y), Vector2(x + g1 + sk, y), Vector2(x + g1, y + h), Vector2(x + g0, y + h)]), PackedColorArray([wh, wh, wl, wl]))
	var tip := x + fw
	var col := top.lerp(bot, 0.35)
	for i in 5:
		var yy := y + h * (0.1 + i * 0.2)
		var ln := 3.0 + 7.0 * absf(sin(i * 2.3 + 1.0)) * minf(fw / 40.0, 1.0)
		var off := sk * (1.0 - float(i + 0.5) / 5.0)
		draw_colored_polygon(PackedVector2Array([Vector2(tip + off, yy - 2.0), Vector2(tip + off + ln, yy + 1.0), Vector2(tip + off, yy + h * 0.2)]), Color(col.r, col.g, col.b, 0.85))

## An ink-brush arc that turns around a small red seal: the game is alive.
func _spinner(c: Vector2, r: float, a: float) -> void:
	var ring := r + 14.0
	draw_arc(c, ring, 0.0, TAU, 48, Color(1.0, 0.7, 0.35, 0.22 * a), 3.0, true)
	UiStyle.seal(self, c, r * 1.1, "戰" if UiStyle.has_cjk() else "W", UiStyle.with_a(UiStyle.SEAL, a))
	var a0 := t * 3.8
	for i in 20:
		var k := float(i) / 20.0
		var s0 := a0 - k * 3.2
		draw_arc(c, ring, s0 - 0.19, s0, 4, Color(1.0, 0.62 + 0.3 * (1.0 - k), 0.3, (1.0 - k * 0.85) * a), 9.0 - 7.0 * k, true)
