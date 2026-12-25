class_name WeaponScreen
extends UiScreen
## Weapon select and armory. ctx = {mode: "select" | "armory", cfg}. Each hero has one weapon with four tiers.
## select: the hero is cfg.hero. Enter on an owned tier equips it and emits go("briefing", {weapon: tier}). Enter on the next tier asks to buy.
## armory: a strip of the unlocked heroes on top (Q and E or a click change the hero). Accept equips or buys, and never leaves the screen.
## The showcase panel shows the real 3D weapon (WeaponView3D) for the tier that has focus. The view script is loaded from its path and built on
## the first need: when it is missing or fails (no mesh yet, no 3D classes, the preview tool), the drawn medallion on its stand stays.

const TOP_Y := 190.0
const MAIN_Y := 270.0
const MAIN_H := 572.0
const TIER_Y := 856.0
const TIER_W := 408.0
const TIER_H := 136.0
const TIER_GAP := 32.0
const VIEW3D_PATH := "res://scripts/ui/weapon_view_3d.gd"
const SHOW := Rect2(96.0, 270.0, 740.0, 572.0)
## The place of the 3D weapon (and of the drawn medallion): inside the left panel, above the lore.
const VIEW := Rect2(116.0, 374.0, 700.0, 224.0)
const DET := Rect2(860.0, 270.0, 964.0, 572.0)
const DX := 888.0
const DW := 908.0
const CHIP := 62.0
const CHIP_PITCH := 70.0
const STAT_NAMES := ["Attack", "Reach", "Speed"]
const STAT_KEYS := ["atk", "reach", "speed"]
## Bars show value - low over (high - low), so that a few percent are still visible.
const STAT_LOW := [0.8, 0.8, 0.8]
const STAT_HIGH := [1.7, 1.45, 1.3]

var mode := "select"
var cfg: Dictionary = {}

var _hero_id := ""
var _hero: Dictionary = {}
var _w: Dictionary = {}
var _tiers: Array = []
var _sel := 0
var _strip_ids: Array[String] = []
var _strip_off := 0
var _strip_vis := 23
var _flash_tier := -1
var _flash_t := 0.0
var _toast := ""
var _toast_t := 0.0
var _deny_t := 0.0
var _buy_tier := -1
## Path of the 3D view script. Tests and previews point it at a missing file to check the fallback.
var view3d_path := VIEW3D_PATH
var _view3d: Control = null
var _mark: Control = null              # over the view: the padlock of a tier that is not owned, and the flash when the tier changes
var _lock: Control = null
var _flash_rect: ColorRect = null
var _view3d_on := false                # the 3D view shows the weapon (else the medallion is drawn)
var _view3d_dead := false              # the view script is missing or broken: no new try until the screen opens again
var _warned_3d := false
var _v_tier := -1
var _v_dim := -1.0
var _v_lock := false
var _v_flash := 0.0

# ---------------------------------------------------------------- life cycle

func on_open() -> void:
	backdrop = "ink"
	_free_view3d()
	_view3d_dead = false
	var c: Variant = ctx.get("cfg", {})
	cfg = c if c is Dictionary else {}
	mode = "armory" if String(ctx.get("mode", "select")) == "armory" else "select"
	_flash_tier = -1
	_flash_t = 0.0
	_toast = ""
	_toast_t = 0.0
	_deny_t = 0.0
	_buy_tier = -1
	_strip_ids = []
	if mode == "armory":
		_strip_ids = Profile.unlocked_heroes()
	var want := String(cfg.get("hero", ""))
	if mode == "armory" and not _strip_ids.has(want):
		want = Profile.last_choice("hero", "")
		if not _strip_ids.has(want):
			want = _strip_ids[0] if _strip_ids.size() > 0 else String(cfg.get("hero", ""))
	if want == "":
		want = Profile.last_choice("hero", "")
	_load_hero(want)
	focus_id = "tier_%d" % _sel if _tiers.size() > 0 else "confirm"

func close() -> void:
	_free_view3d()
	super.close()

func _exit_tree() -> void:
	_free_view3d()

## Loads the hero and its weapon. The tier on show is the equipped one.
func _load_hero(id: String) -> void:
	_hero_id = id
	_hero = GameData.hero(id).duplicate()
	if String(_hero.get("kingdom", "")) == "":
		_hero["kingdom"] = GameData.kingdom_of(id)
	if String(_hero.get("name", "")) == "":
		_hero["name"] = id.replace("_", " ").capitalize()
	_w = GameData.weapon(id)
	if _w.is_empty():
		var wid := String(_hero.get("weapon", ""))
		if wid != "" and wid != id:
			_w = GameData.weapon(wid)
	var tv: Variant = _w.get("tiers", [])
	_tiers = []
	if tv is Array:
		for e in tv:
			if e is Dictionary and _tiers.size() < Profile.TIERS:
				_tiers.append(e)
	_sel = clampi(Profile.weapon_equipped(id), 0, maxi(0, _tiers.size() - 1))
	var idx := _strip_ids.find(id)
	if idx >= 0:
		_strip_off = clampi(idx - int(_strip_vis * 0.5), 0, maxi(0, _strip_ids.size() - _strip_vis))
	_sync_view3d()
	invalidate()

func _td(i: int) -> Dictionary:
	if i >= 0 and i < _tiers.size():
		return _tiers[i]
	return {}

func _say(text: String) -> void:
	_toast = text
	_toast_t = 2.6

func _owned() -> int:
	return Profile.weapon_owned(_hero_id)

func _equipped() -> int:
	return Profile.weapon_equipped(_hero_id)

## "equipped", "owned", "buy" (next tier and enough gold), "poor" (next tier, too little gold), "locked" (further up).
func _state(i: int) -> String:
	var owned := _owned()
	if i <= owned:
		return "equipped" if i == _equipped() else "owned"
	if i == owned + 1:
		return "buy" if Profile.can_buy_next(_hero_id) else "poor"
	return "locked"

func _cost(i: int) -> int:
	return int(_td(i).get("cost", 0))

func _tier_name(i: int) -> String:
	var n := String(_td(i).get("name", ""))
	return n if n != "" else "Tier %s" % WeaponInfo.numeral(i)

func _kind(s: String) -> String:
	return "title" if s != "" and s.unicode_at(0) >= 0x2E80 else "serif"

## The tier name for cards, dialogs and messages: it follows the setting name_lang.
func _tier_label(i: int) -> String:
	return UiText.names(_tier_name(i), String(_td(i).get("name_cn", "")))[0]

func _reason(i: int) -> String:
	var st := _state(i)
	if st == "poor":
		return "Not enough gold. You need %s more." % UiText.num(_cost(i) - Profile.gold())
	if st == "locked":
		return "Buy %s first." % _tier_label(_owned() + 1)
	return ""

# ---------------------------------------------------------------- items and input

func build() -> void:
	items.clear()
	if mode == "armory":
		var n := _strip_ids.size()
		_strip_vis = int((1728.0 - 96.0) / CHIP_PITCH)
		var first := 96.0 + (0.0 if n <= _strip_vis else 48.0)
		if n > _strip_vis:
			_strip_off = clampi(_strip_off, 0, n - _strip_vis)
			var pa := add_item("strip_prev", Rect2(96.0, TOP_Y, 40.0, CHIP + 6.0), _strip_off > 0)
			var pb := add_item("strip_next", Rect2(1784.0, TOP_Y, 40.0, CHIP + 6.0), _strip_off < n - _strip_vis)
			pa.focusable = false
			pb.focusable = false
		else:
			_strip_off = 0
		for k in mini(_strip_vis, n - _strip_off):
			var id := _strip_ids[_strip_off + k]
			add_item("chip_" + id, Rect2(first + k * CHIP_PITCH, TOP_Y + 3.0, CHIP, CHIP), true, id)
	for i in _tiers.size():
		var st := _state(i)
		add_item("tier_%d" % i, Rect2(96.0 + i * (TIER_W + TIER_GAP), TIER_Y, TIER_W, TIER_H), st == "equipped" or st == "owned" or st == "buy", i)
	var act_w := 440.0 if mode == "select" else DW
	var act_enabled := _tiers.size() > 0 and _sel != _equipped() and (_state(_sel) == "owned" or _state(_sel) == "buy")
	if _tiers.size() > 0:
		add_item("act", Rect2(DX, 752.0, act_w, 68.0), act_enabled)
	if mode == "select":
		add_item("confirm", Rect2(DX + DW - 440.0 if _tiers.size() > 0 else 740.0, 752.0, 440.0, 68.0))
	_place_view3d()

func on_focus(id: String) -> void:
	if id.begins_with("tier_"):
		_sel = int(id.substr(5))
		invalidate()

func on_item(id: String, _it: UiItem) -> void:
	# A click on the scroll arrows must not take the focus away from the hero chips.
	if id.begins_with("strip_") and _hero_id != "":
		focus_id = "chip_" + _hero_id
	if id.begins_with("tier_"):
		_accept_tier(int(id.substr(5)), true)
	elif id == "act":
		_accept_tier(_sel, false)
	elif id == "confirm":
		_proceed(_sel if (_tiers.size() > 0 and _sel <= _owned()) else _equipped())
	elif id.begins_with("chip_"):
		var hid := id.substr(5)
		if hid != _hero_id:
			_load_hero(hid)
			UiSound.play("ui_select_hero")
	elif id == "strip_prev":
		_scroll_strip(-3)
	elif id == "strip_next":
		_scroll_strip(3)

func on_disabled(id: String, _it: UiItem) -> void:
	_deny_t = 0.5
	if id.begins_with("tier_"):
		_say(_reason(int(id.substr(5))))
	elif id == "act":
		if _sel == _equipped():
			_say("This weapon is equipped already.")
		else:
			_say(_reason(_sel))

func on_back() -> void:
	_free_view3d()
	super.on_back()

func on_tab(dir: int) -> void:
	if mode != "armory" or _strip_ids.size() < 2:
		return
	var idx := maxi(0, _strip_ids.find(_hero_id))
	_load_hero(_strip_ids[posmod(idx + dir, _strip_ids.size())])
	UiSound.play("ui_tab")
	if not focus_id.begins_with("chip_"):
		return
	focus_id = "chip_" + _hero_id

func on_scroll(dir: int) -> void:
	if mode == "armory" and focus_id.begins_with("chip_"):
		_scroll_strip(dir)
	else:
		move_focus(Vector2i(0, dir))

func _scroll_strip(d: int) -> void:
	var n := _strip_ids.size()
	if n <= _strip_vis:
		return
	_strip_off = clampi(_strip_off + d, 0, n - _strip_vis)
	UiSound.play("ui_scroll")
	invalidate()

func _equip(i: int) -> void:
	if i != _equipped() and Profile.equip_weapon(_hero_id, i):
		Profile.save()
		_flash_tier = i
		_flash_t = 0.5
		UiSound.play("ui_equip")
		invalidate()

func _accept_tier(i: int, from_card: bool) -> void:
	var st := _state(i)
	if st == "equipped" or st == "owned":
		_equip(i)
		if mode == "select" and from_card:
			_proceed(i)
	elif st == "buy":
		_buy_tier = i
		show_modal("buy", "Buy Weapon", "Buy %s for %s gold?" % [_tier_label(i), UiText.num(_cost(i))], "Buy", "Cancel")
	else:
		_deny_t = 0.5
		_say(_reason(i))
		UiSound.play("ui_error")

func on_modal(id: String, yes: bool) -> void:
	if id != "buy" or not yes:
		return
	var i := _buy_tier
	if i == _owned() + 1 and Profile.buy_next_tier(_hero_id):
		Profile.save()
		UiSound.play("ui_buy")
		UiSound.play("ui_upgrade")
		_flash_tier = i
		_flash_t = 0.8
		_sel = i
		_say("You bought %s." % _tier_label(i))
		focus_id = "tier_%d" % i
	else:
		_say("The purchase did not work.")
		UiSound.play("ui_error")
	invalidate()

func _proceed(i: int) -> void:
	if _tiers.size() > 0:
		Profile.equip_weapon(_hero_id, i)
		Profile.save()
	UiSound.play("ui_select_weapon")
	go.emit("briefing", {"weapon": i})

func tick(dt: float) -> void:
	_flash_t = maxf(0.0, _flash_t - dt)
	_toast_t = maxf(0.0, _toast_t - dt)
	_deny_t = maxf(0.0, _deny_t - dt)
	_tick_view3d(dt)

# ---------------------------------------------------------------- 3D view (built on the first need, freed when the screen leaves)

func _free_view3d() -> void:
	for n in [_view3d, _mark]:
		if n == null or not is_instance_valid(n):
			continue
		var nd := n as Node
		if nd.has_method("free_view"):
			nd.call("free_view")
		if is_instance_valid(nd):
			if nd.get_parent() != null:
				nd.get_parent().remove_child(nd)
			nd.queue_free()
	_view3d = null
	_mark = null
	_lock = null
	_flash_rect = null
	_view3d_on = false
	_v_tier = -1
	_v_dim = -1.0
	_v_lock = false
	_v_flash = 0.0

func _warn_3d(why: String) -> void:
	if not _warned_3d:
		_warned_3d = true
		push_warning("WeaponScreen: the 3D weapon is not available (%s). The drawn medallion stays." % why)

## Creates WeaponView3D from its script path, so that a broken or missing script cannot break this screen.
func _ensure_view3d() -> bool:
	if _view3d != null and is_instance_valid(_view3d):
		return true
	if _view3d_dead:
		return false
	_view3d_dead = true
	if not ResourceLoader.exists(view3d_path):
		_warn_3d("weapon_view_3d.gd is missing")
		return false
	var scr: Variant = load(view3d_path)
	if scr == null:
		_warn_3d("weapon_view_3d.gd did not load")
		return false
	var v: Variant = scr.new()
	if v == null or not (v is Control) or not (v as Object).has_method("show_weapon"):
		_warn_3d("weapon_view_3d.gd has no show_weapon()")
		return false
	_view3d_dead = false
	_view3d = v as Control
	add_child(_view3d)
	_place_view3d()
	return true

## The layer over the view: a dark plaque with a padlock (a tier that is not owned) and a flash. Plain nodes, drawn over the 3D view.
func _ensure_mark() -> void:
	if _mark != null and is_instance_valid(_mark):
		return
	_mark = Control.new()
	_mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_flash_rect = _color_rect(_mark, Color(1.0, 0.9, 0.6, 0.0))
	_lock = Control.new()
	_lock.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_lock.visible = false
	_mark.add_child(_lock)
	_layout_lock()
	add_child(_mark)
	_place_view3d()

func _color_rect(parent: Control, col: Color) -> ColorRect:
	var r := ColorRect.new()
	r.color = col
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(r)
	return r

func _place_view3d() -> void:
	var p := stage.position + VIEW.position
	if _view3d != null and is_instance_valid(_view3d):
		_view3d.position = p
		_view3d.size = VIEW.size
	if _mark != null and is_instance_valid(_mark):
		_mark.position = p
		_mark.size = VIEW.size
		_flash_rect.size = VIEW.size

## Padlock of the plaque: body, shackle (three bars), keyhole. Centered in the view.
func _layout_lock() -> void:
	var c := VIEW.size * 0.5
	var back := _color_rect(_lock, Color(0.03, 0.02, 0.015, 0.62))
	back.position = c + Vector2(-62.0, -66.0)
	back.size = Vector2(124.0, 132.0)
	var bars: Array = [[-22.0, -44.0, 9.0, 40.0], [13.0, -44.0, 9.0, 40.0], [-22.0, -44.0, 44.0, 9.0]]
	for b in bars:
		var sh := _color_rect(_lock, UiStyle.PAPER_DIM)
		sh.position = c + Vector2(float(b[0]), float(b[1]))
		sh.size = Vector2(float(b[2]), float(b[3]))
	var body := _color_rect(_lock, UiStyle.BRONZE_HI)
	body.position = c + Vector2(-34.0, -6.0)
	body.size = Vector2(68.0, 52.0)
	var hole := _color_rect(_lock, UiStyle.INK)
	hole.position = c + Vector2(-5.0, 10.0)
	hole.size = Vector2(10.0, 20.0)

## Shows the weapon of the hero in the 3D view. Returns false when the drawn medallion has to stay.
func _sync_view3d() -> bool:
	_view3d_on = false
	_v_tier = -1
	if _tiers.size() == 0 or _hero_id == "":
		_free_view3d()
		return false
	if not _ensure_view3d():
		return false
	var ok: Variant = _view3d.call("show_weapon", _hero_id, _sel)
	if not bool(ok):
		_warn_3d(String(_view3d.get("last_error")))
		_free_view3d()
		return false
	_ensure_mark()
	_view3d_on = true
	_v_tier = _sel
	_v_dim = -1.0
	return true

## Every frame: the tier that has focus goes to the view (with a short flash), a tier that is not owned is dimmed and gets the padlock,
## and a dialog (drawn by this screen, under the view) hides the view.
func _tick_view3d(dt: float) -> void:
	if not _view3d_on or _view3d == null or not is_instance_valid(_view3d) or _mark == null:
		return
	var tier := clampi(_sel, 0, maxi(_tiers.size() - 1, 0))
	var st := _state(tier)
	var dim := 0.0
	if st == "locked":
		dim = 0.72
	elif st == "buy" or st == "poor":
		dim = 0.45
	var lock := dim > 0.0
	if tier != _v_tier or lock != _v_lock:
		_v_flash = 0.3
	if tier != _v_tier:
		_v_tier = tier
		_view3d.call("set_tier", tier)
	if not is_equal_approx(dim, _v_dim):
		_v_dim = dim
		if _view3d.has_method("set_dim"):
			_view3d.call("set_dim", dim)
	_v_lock = lock
	_v_flash = maxf(0.0, _v_flash - dt)
	var tint := GameData.color(String(_td(tier).get("tint", "#ffffff")))
	_flash_rect.color = Color(tint.r * 0.4 + 0.6, tint.g * 0.4 + 0.6, tint.b * 0.4 + 0.6, 0.36 * _v_flash / 0.3)
	_lock.visible = lock
	var shown := not modal_open()
	_view3d.visible = shown
	_mark.visible = shown

# ---------------------------------------------------------------- painting

func paint() -> void:
	var nm := UiText.hero_names(_hero)
	if mode == "armory":
		var sub := "Weapons of %s" % nm[0]
		if nm[1] != "":
			sub += "  " + nm[1]
		screen_header("Armory", "兵器庫", sub + "  ·  Lv %d" % Profile.hero_level(_hero_id))
		_paint_strip()
	else:
		screen_header("Choose Your Weapon", "選兵", "Pick the tier of weapon that you take into battle.")
		_paint_hero_plate(nm)
		_paint_owned_plate()
	_paint_gold()
	if _tiers.size() == 0:
		_paint_empty()
	else:
		_paint_showcase()
		_paint_detail()
		for i in _tiers.size():
			if "tier_%d" % i != focus_id:
				_paint_tier_card(i)
		if focus_id.begins_with("tier_"):
			_paint_tier_card(int(focus_id.substr(5)))
		_paint_buttons()
	_paint_footer()
	_paint_toast()

func _paint_footer() -> void:
	var enter := "Select"
	if mode == "armory":
		enter = "Equip"
	if _tiers.size() > 0 and focus_id.begins_with("tier_") and _state(_sel) == "buy":
		enter = "Buy"
	var l: Array = [[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), enter], [UiNav.glyph("back"), "Back"]]
	if mode == "armory":
		l.append([UiNav.glyph("tab"), "Hero"])
	footer(l)

func _paint_toast() -> void:
	if _toast_t <= 0.0 or _toast == "":
		return
	var a := clampf(_toast_t / 0.4, 0.0, 1.0)
	var w := minf(UiStyle.text_w("ui", _toast, 22) + 48.0, 760.0)
	var r := Rect2(UiStyle.STAGE.x - 96.0 - w, 1004.0, w, 40.0)
	draw_rect(r, Color(0.05, 0.03, 0.02, 0.94 * a))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI, a), false, 1.5)
	UiStyle.text(self, "ui", Vector2(r.get_center().x, r.position.y + 28.0), _toast, 22, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_CENTER, w - 32.0)

func _paint_gold() -> void:
	var r := Rect2(1494.0, 58.0, 300.0, 56.0)
	UiStyle.plate(self, r, 10.0, 2.0)
	var c := Vector2(r.position.x + 36.0, r.get_center().y)
	draw_circle(c + Vector2(1.0, 3.0), 18.0, Color(0, 0, 0, 0.5))
	draw_circle(c, 18.0, Color(0.55, 0.34, 0.08))
	draw_circle(c, 16.0, UiStyle.GOLD)
	draw_circle(c + Vector2(0.0, -3.0), 11.0, Color(1.0, 0.95, 0.7, 0.55))
	draw_rect(Rect2(c.x - 5.0, c.y - 5.0, 10.0, 10.0), Color(0.5, 0.3, 0.06))
	UiStyle.text(self, "ui", Vector2(r.position.x + 64.0, r.get_center().y + 6.0), "Gold", 20, UiStyle.PAPER_DIM)
	UiStyle.text(self, "serif", Vector2(r.end.x - 20.0, r.get_center().y + 11.0), UiText.num(Profile.gold()), 34, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 190.0, 3)

func _paint_hero_plate(nm: PackedStringArray) -> void:
	var kc := UiStyle.kingdom_color(String(_hero.get("kingdom", "")))
	var r := Rect2(96.0, TOP_Y, 660.0, 66.0)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(kc.r * 0.22, kc.g * 0.2, kc.b * 0.2, 0.92), Color(0.04, 0.03, 0.025, 0.95))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.8), false, 1.5)
	var pr := Rect2(r.position.x + 4.0, r.position.y + 4.0, 58.0, 58.0)
	UiPortrait.draw(self, pr, _hero_id, _hero, false, t)
	var tx := pr.end.x + 16.0
	var kind := "title" if nm[0] != "" and nm[0].unicode_at(0) >= 0x2E80 else "serif"
	UiStyle.text(self, kind, Vector2(tx, r.position.y + 32.0), nm[0], 30, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 330.0, 3)
	if nm[1] != "":
		UiStyle.text(self, "title", Vector2(tx, r.position.y + 58.0), nm[1], 22, UiStyle.with_a(UiStyle.PAPER, 0.85), UiStyle.HALIGN_LEFT, 200.0)
	UiStyle.text(self, "ui_bold", Vector2(r.end.x - 20.0, r.position.y + 30.0), "Lv %d" % Profile.hero_level(_hero_id), 26, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 100.0)
	UiStyle.text(self, "ui", Vector2(r.end.x - 20.0, r.position.y + 56.0), UiText.kingdom_line(String(_hero.get("kingdom", ""))), 20, kc.lightened(0.3), UiStyle.HALIGN_RIGHT, 110.0)

func _paint_owned_plate() -> void:
	var r := Rect2(780.0, TOP_Y, 1044.0, 66.0)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(0.09, 0.065, 0.055, 0.92), Color(0.04, 0.03, 0.025, 0.95))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.8), false, 1.5)
	var owned := _owned()
	UiStyle.text(self, "serif", Vector2(r.position.x + 22.0, r.position.y + 42.0), "Tiers owned", 24, UiStyle.PAPER_DIM)
	for i in Profile.TIERS:
		var c := Vector2(r.position.x + 214.0 + i * 36.0, r.get_center().y)
		if i <= owned:
			UiStyle.diamond(self, c, 12.0, UiStyle.GOLD)
			UiStyle.diamond(self, c, 6.0, Color(1, 1, 0.9, 0.75))
		else:
			UiStyle.diamond(self, c, 12.0, Color(0.14, 0.1, 0.07))
			draw_polyline(PackedVector2Array([c + Vector2(0, -12), c + Vector2(12, 0), c + Vector2(0, 12), c + Vector2(-12, 0), c + Vector2(0, -12)]), UiStyle.BRONZE_MID, 1.2)
	if _tiers.size() > 0:
		UiStyle.text(self, "ui", Vector2(r.end.x - 22.0, r.position.y + 42.0), "Equipped: " + _tier_label(_equipped()), 24, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, r.size.x - 420.0)

func _paint_strip() -> void:
	var n := _strip_ids.size()
	for it in items:
		var id := String(it.id)
		if id == "strip_prev" or id == "strip_next":
			var on := it.enabled
			var left := id == "strip_prev"
			var cx := it.rect.get_center().x
			var cy := it.rect.get_center().y
			var d := -1.0 if left else 1.0
			var col := UiStyle.GOLD if on else UiStyle.PAPER_FAINT
			if on and focus_id == id:
				col = Color.WHITE
			draw_colored_polygon(PackedVector2Array([Vector2(cx - 8.0 * d, cy - 14.0), Vector2(cx + 8.0 * d, cy), Vector2(cx - 8.0 * d, cy + 14.0)]), col)
	var foc_it: UiItem = null
	for it in items:
		if not String(it.id).begins_with("chip_"):
			continue
		var id := String(it.data)
		var chosen := id == _hero_id
		var h := GameData.hero(id)
		var r := it.rect
		draw_rect(Rect2(r.position + Vector2(2.0, 4.0), r.size), Color(0, 0, 0, 0.4))
		UiPortrait.draw(self, r, id, h, false, t)
		draw_rect(r, UiStyle.GOLD if chosen else UiStyle.with_a(UiStyle.BRONZE_MID, 0.8), false, 3.0 if chosen else 1.5)
		if chosen:
			UiStyle.diamond(self, Vector2(r.get_center().x, r.end.y + 7.0), 5.0, UiStyle.GOLD)
		if it.id == focus_id:
			foc_it = it
	if foc_it != null:
		UiStyle.focus_box(self, foc_it.rect, t)
	if n == 0:
		UiStyle.text(self, "ui", Vector2(96.0, TOP_Y + 40.0), "No hero is unlocked yet.", 24, UiStyle.PAPER_FAINT)

# -------- showcase: name, emblem, lore

func _paint_showcase() -> void:
	var tint := GameData.color(String(_td(_sel).get("tint", "#c8d0dc")))
	UiStyle.panel(self, SHOW, "", UiStyle.BRONZE_MID.lerp(tint, 0.3), 0.92)
	if _view3d_on:
		_paint_view_stage(VIEW, _sel)
	else:
		_paint_emblem(VIEW, _sel)
	var wn := UiText.names(String(_w.get("name", "Weapon")), String(_w.get("name_cn", "")))
	var x := SHOW.position.x + 28.0
	var w := SHOW.size.x - 56.0
	var kind := "title" if wn[0] != "" and wn[0].unicode_at(0) >= 0x2E80 else "serif"
	UiStyle.text(self, kind, Vector2(x, SHOW.position.y + 56.0), wn[0], 46, UiStyle.GOLD, UiStyle.HALIGN_LEFT, w, 5, 2, Color(0.35, 0.18, 0.06))
	if wn[1] != "":
		UiStyle.text(self, "title", Vector2(x, SHOW.position.y + 98.0), wn[1], 36, UiStyle.with_a(UiStyle.PAPER, 0.88), UiStyle.HALIGN_LEFT, w * 0.5, 3)
	UiStyle.text(self, "ui", Vector2(x + w, SHOW.position.y + 96.0), _type_line(), 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT, w * 0.55)
	UiStyle.divider(self, x, x + w, SHOW.position.y + 338.0, UiStyle.BRONZE_MID)
	var lore := UiText.pick(String(_w.get("lore", "")), String(_w.get("lore_cn", "")))
	if lore == "":
		UiStyle.text(self, "ui", Vector2(x, SHOW.position.y + 376.0), UiText.pick("No story is told of this weapon.", "此兵器尚無典故記載。"), 22, UiStyle.PAPER_FAINT)
	else:
		UiStyle.para(self, "ui", Rect2(x, SHOW.position.y + 350.0, w, SHOW.size.y - 362.0), lore, 22, UiStyle.PAPER, 1.38)

func _type_line() -> String:
	var ty := String(_w.get("type", "")).replace("_", " ")
	var grip := String(_w.get("grip", ""))
	var g := {"one": "one hand", "two": "two hands", "dual": "paired", "bow": "ranged", "fist": "bare hands", "fan": "fan", "staff": "staff"}
	var g_cn := {"one": "單手", "two": "雙手", "dual": "雙持", "bow": "遠程", "fist": "拳擊", "fan": "扇", "staff": "長柄"}
	var parts: Array[String] = []
	if ty != "" and not UiText.want_cn():
		parts.append(ty.capitalize())
	if g.has(grip):
		parts.append(UiText.pick(String(g[grip]), String(g_cn.get(grip, g[grip]))))
	return "  ·  ".join(parts)

func _ellipse(c: Vector2, rx: float, ry: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for i in 40:
		var a := TAU * i / 40.0
		pts.append(c + Vector2(cos(a) * rx, sin(a) * ry))
	draw_colored_polygon(pts, col)

## What lies behind the transparent 3D view: a dark inset in a bronze frame with a soft glow in the tint of the tier and the tier numeral.
func _paint_view_stage(r: Rect2, tier: int) -> void:
	var td := _td(tier)
	var tint := GameData.color(String(td.get("tint", "#c8d0dc")))
	var glow := clampf(float(td.get("glow", 0.0)), 0.0, 1.0)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(0.05, 0.035, 0.03, 0.7), Color(tint.r * 0.1, tint.g * 0.09, tint.b * 0.08, 0.85))
	for k in 5:
		_ellipse(r.get_center() + Vector2(0.0, 14.0), 330.0 - k * 56.0, 100.0 - k * 17.0, Color(tint.r, tint.g, tint.b, 0.02 + 0.03 * glow))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.6), false, 1.5)
	UiStyle.text(self, "serif", Vector2(r.position.x + 18.0, r.end.y - 14.0), WeaponInfo.numeral(tier), 24, UiStyle.with_a(UiStyle.GOLD, 0.9), UiStyle.HALIGN_LEFT, 60.0)

## A display stand with a medallion on it. Higher tiers have more rings, more jewels and a stronger light, in the tint of the tier.
func _paint_emblem(r: Rect2, tier: int) -> void:
	var td := _td(tier)
	var tint := GameData.color(String(td.get("tint", "#c8d0dc")))
	var glow := clampf(float(td.get("glow", 0.0)), 0.0, 1.0)
	var cx := r.get_center().x
	var py := r.end.y - 34.0
	var rad := 62.0
	var mc := Vector2(cx, py - 106.0)
	# light behind the medallion and on the stand
	UiStyle.glow(self, mc, 240.0, Color(tint.r, tint.g, tint.b, 0.08 + 0.26 * glow), 9)
	# the stand: a wide drum and a small one on it
	_ellipse(Vector2(cx, py + 26.0), 262.0, 26.0, Color(0, 0, 0, 0.5))
	UiStyle.quad(self, cx - 232.0, py, 464.0, 18.0, 0.0, UiStyle.BRONZE_MID, UiStyle.BRONZE_LO)
	_ellipse(Vector2(cx, py + 18.0), 232.0, 25.0, UiStyle.BRONZE_LO)
	_ellipse(Vector2(cx, py), 232.0, 25.0, UiStyle.BRONZE_HI.lerp(UiStyle.BRONZE_MID, 0.45))
	_ellipse(Vector2(cx, py + 1.5), 222.0, 21.0, Color(0.07, 0.035, 0.03))
	_ellipse(Vector2(cx, py + 1.5), 190.0, 15.0, Color(tint.r, tint.g, tint.b, 0.08 + 0.3 * glow))
	UiStyle.quad(self, cx - 120.0, py - 14.0, 240.0, 14.0, 0.0, UiStyle.BRONZE_MID, UiStyle.BRONZE_LO)
	_ellipse(Vector2(cx, py - 14.0), 120.0, 13.0, UiStyle.BRONZE_HI.lerp(UiStyle.BRONZE_MID, 0.3))
	_ellipse(Vector2(cx, py - 13.0), 112.0, 10.0, Color(0.08, 0.04, 0.035))
	_ellipse(Vector2(cx, py - 13.0), 90.0, 7.0, Color(tint.r, tint.g, tint.b, 0.2 + 0.5 * glow))
	# rays when the weapon glows
	if glow > 0.05:
		for k in 16:
			var a := TAU * k / 16.0 + t * 0.12
			var p0 := mc + Vector2(cos(a), sin(a)) * (rad + 40.0)
			var p1 := mc + Vector2(cos(a), sin(a)) * (rad + 44.0 + 26.0 * glow * (0.6 + 0.4 * sin(t * 2.0 + k)))
			draw_line(p0, p1, Color(tint.r, tint.g, tint.b, 0.4 * glow), 3.0)
	# rings: one more for each tier
	var rings := tier + 1
	for i in rings:
		var rr := rad + 13.0 + i * 9.0
		for s in 3:
			var a0 := t * (0.3 + 0.08 * i) * (1.0 if i % 2 == 0 else -1.0) + s * TAU / 3.0 + i
			draw_arc(mc, rr, a0, a0 + 1.9, 28, Color(tint.r, tint.g, tint.b, 0.55 + 0.1 * i), 3.5 if i % 2 == 0 else 2.5, true)
	# the medallion
	draw_circle(mc + Vector2(2.0, 5.0), rad + 6.0, Color(0, 0, 0, 0.5))
	draw_circle(mc, rad + 6.0, UiStyle.BRONZE_LO)
	draw_arc(mc, rad + 3.0, 0.0, TAU, 56, UiStyle.BRONZE_HI, 3.0, true)
	draw_circle(mc, rad, Color(0.08, 0.04, 0.035))
	UiStyle.glow(self, mc, rad, Color(tint.r, tint.g, tint.b, 0.22 + 0.2 * glow), 6)
	draw_arc(mc, rad - 7.0, 0.0, TAU, 56, Color(tint.r, tint.g, tint.b, 0.6), 1.5, true)
	var cn := String(td.get("name_cn", ""))
	if cn == "":
		cn = String(_w.get("name_cn", ""))
	var light := tint.lerp(Color(1, 0.96, 0.85), 0.55)
	if cn != "" and UiStyle.has_cjk():
		if cn.length() <= 2:
			UiStyle.text(self, "title", Vector2(mc.x, mc.y + 8.0), cn, 54, light, UiStyle.HALIGN_CENTER, rad * 1.7, 2)
		elif cn.length() == 3:
			UiStyle.text(self, "title", Vector2(mc.x, mc.y + 4.0), cn, 36, light, UiStyle.HALIGN_CENTER, rad * 1.8, 2)
		else:
			var half := int((cn.length() + 1) * 0.5)
			UiStyle.text(self, "title", Vector2(mc.x, mc.y - 5.0), cn.substr(0, half), 32, light, UiStyle.HALIGN_CENTER, rad * 1.8, 2)
			UiStyle.text(self, "title", Vector2(mc.x, mc.y + 27.0), cn.substr(half), 32, light, UiStyle.HALIGN_CENTER, rad * 1.8, 2)
	else:
		UiStyle.text(self, "serif", Vector2(mc.x, mc.y + 14.0), String(_w.get("name", "?")).substr(0, 1), 52, light, UiStyle.HALIGN_CENTER, rad, 2)
	UiStyle.text(self, "serif", Vector2(mc.x, mc.y + rad - 12.0), WeaponInfo.numeral(tier), 20, UiStyle.with_a(UiStyle.GOLD, 0.95), UiStyle.HALIGN_CENTER, 56.0)
	# jewels on the outer ring: two more for each tier
	var n := 2 + tier * 2
	var jr := rad + 13.0 + (rings - 1) * 9.0
	for k in n:
		var a2 := -PI * 0.5 + TAU * k / n + t * 0.1
		var jc := mc + Vector2(cos(a2), sin(a2)) * jr
		UiStyle.diamond(self, jc + Vector2(1.0, 2.0), 9.0, Color(0, 0, 0, 0.5))
		UiStyle.diamond(self, jc, 9.0, tint.darkened(0.3))
		UiStyle.diamond(self, jc, 6.0, tint.lerp(Color.WHITE, 0.35))
		UiStyle.diamond(self, jc + Vector2(0.0, -1.5), 2.5, Color(1, 1, 1, 0.9))

# -------- detail panel

func _paint_detail() -> void:
	var td := _td(_sel)
	var tint := GameData.color(String(td.get("tint", "#c8d0dc")))
	UiStyle.panel(self, DET, "", UiStyle.BRONZE_MID.lerp(tint, 0.3), 0.92)
	var y0 := DET.position.y
	var st := _state(_sel)
	# state chip
	var chip_txt := "LOCKED"
	var chip_col := UiStyle.PAPER_FAINT
	if st == "equipped":
		chip_txt = "EQUIPPED"
		chip_col = UiStyle.JADE
	elif st == "owned":
		chip_txt = "OWNED"
		chip_col = UiStyle.PAPER
	elif st == "buy" or st == "poor":
		chip_txt = "%s GOLD" % UiText.num(_cost(_sel))
		chip_col = UiStyle.GOLD if st == "buy" else UiStyle.BAD
	var cw := UiStyle.text_w("ui_bold", chip_txt, 24) + 44.0
	var cr := Rect2(DX + DW - cw, y0 + 28.0, cw, 42.0)
	draw_rect(cr, Color(0.04, 0.025, 0.02, 0.95))
	draw_rect(cr, chip_col, false, 1.5)
	UiStyle.text(self, "ui_bold", Vector2(cr.get_center().x, cr.position.y + 29.0), chip_txt, 24, chip_col, UiStyle.HALIGN_CENTER, cr.size.x - 10.0)
	var tn := UiText.names(_tier_name(_sel), String(td.get("name_cn", "")))
	UiStyle.text(self, _kind(tn[0]), Vector2(DX, y0 + 62.0), tn[0], 40, UiStyle.GOLD, UiStyle.HALIGN_LEFT, DW - cw - 24.0, 4, 2, Color(0.35, 0.18, 0.06))
	var sub := "Tier %s of %s" % [WeaponInfo.numeral(_sel), WeaponInfo.numeral(_tiers.size() - 1)]
	UiStyle.text(self, "ui", Vector2(DX, y0 + 100.0), sub, 22, UiStyle.PAPER_DIM)
	if tn[1] != "":
		UiStyle.text(self, "title", Vector2(DX + 160.0, y0 + 100.0), tn[1], 26, UiStyle.with_a(UiStyle.PAPER, 0.8), UiStyle.HALIGN_LEFT, 300.0)
	UiStyle.rule(self, DX, DX + DW, y0 + 118.0, UiStyle.BRONZE_MID, 1.2)
	# comparison with the equipped tier
	var eq := _td(_equipped())
	for i in 3:
		var key := String(STAT_KEYS[i])
		var lo: float = STAT_LOW[i]
		var hi: float = STAT_HIGH[i]
		var now := float(td.get(key, 1.0))
		var ref := float(eq.get(key, 1.0))
		var ry := y0 + 138.0 + i * 48.0
		UiStyle.text(self, "serif", Vector2(DX, ry + 28.0), String(STAT_NAMES[i]), 26, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 130.0)
		UiStyle.compare_bar(self, Rect2(DX + 150.0, ry + 8.0, 430.0, 20.0), ref - lo, now - lo, hi - lo)
		UiStyle.text(self, "serif", Vector2(DX + 700.0, ry + 30.0), "x%.2f" % now, 30, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 100.0)
		var d := now - ref
		if _sel != _equipped() and absf(d) >= 0.0005:
			UiStyle.text(self, "ui_bold", Vector2(DX + DW, ry + 29.0), "%+.2f" % d, 24, UiStyle.GOOD if d > 0.0 else UiStyle.BAD, UiStyle.HALIGN_RIGHT, 150.0)
		elif _sel == _equipped():
			UiStyle.text(self, "ui", Vector2(DX + DW, ry + 29.0), "equipped", 20, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 150.0)
	UiStyle.rule(self, DX, DX + DW, y0 + 290.0, UiStyle.BRONZE_MID, 1.2)
	# element and skill
	var el := WeaponInfo.tier_element(_hero, td)
	var skill := String(td.get("skill", "none"))
	_effect_row(Vector2(DX, y0 + 308.0), "Element", WeaponInfo.element_name(el) if el != "none" else "None", WeaponInfo.element_text(el), WeaponInfo.element_color(el), WeaponInfo.glyph(el, false), el == "none")
	var sk := WeaponInfo.skill_text(skill)
	_effect_row(Vector2(DX, y0 + 376.0), "Skill", sk[0], sk[1], WeaponInfo.skill_color(skill), WeaponInfo.glyph(skill, true), skill == "none")

func _effect_row(p: Vector2, label: String, name_txt: String, effect: String, col: Color, glyph_text: String, dim: bool) -> void:
	WeaponInfo.disc(self, p + Vector2(26.0, 28.0), 24.0, col, glyph_text, dim)
	UiStyle.text(self, "ui", Vector2(p.x + 70.0, p.y + 20.0), label.to_upper(), 18, UiStyle.PAPER_FAINT)
	UiStyle.text(self, "serif", Vector2(p.x + 70.0, p.y + 48.0), name_txt, 26, UiStyle.PAPER if not dim else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 220.0)
	UiStyle.text(self, "ui", Vector2(p.x + 300.0, p.y + 46.0), effect, 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, DW - 300.0)

func _paint_buttons() -> void:
	var act := item_by_id("act")
	if act != null:
		var st := _state(_sel)
		var label := "Equip"
		if st == "equipped":
			label = "Equipped"
		elif st == "buy" or st == "poor":
			label = "Buy for %s gold" % UiText.num(_cost(_sel))
		elif st == "locked":
			label = "Locked"
		draw_button(act, label, "裝備" if st == "owned" else "", 28)
	var conf := item_by_id("confirm")
	if conf != null:
		draw_button(conf, "Confirm", "出陣", 30)

# -------- tier cards

func _paint_tier_card(i: int) -> void:
	var it := item_by_id("tier_%d" % i)
	if it == null:
		return
	var r := it.rect
	var td := _td(i)
	var st := _state(i)
	var foc := focus_id == it.id
	var sel := i == _sel
	var tint := GameData.color(String(td.get("tint", "#c8d0dc")))
	var dim := st == "locked" or st == "poor"
	draw_rect(Rect2(r.position + Vector2(3.0, 5.0), r.size), Color(0, 0, 0, 0.4))
	var top := Color(tint.r * 0.26, tint.g * 0.24, tint.b * 0.22, 0.96) if (foc or sel) else Color(tint.r * 0.12, tint.g * 0.11, tint.b * 0.10, 0.94)
	if st == "locked":
		top = Color(0.07, 0.055, 0.05, 0.94)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, top, Color(0.035, 0.026, 0.022, 0.96))
	var border := UiStyle.BRONZE_HI if (foc or sel) else UiStyle.with_a(UiStyle.BRONZE_MID, 0.75)
	if st == "equipped":
		border = UiStyle.JADE if not foc else UiStyle.GOLD
	draw_rect(r, border, false, 2.0 if st == "equipped" else 1.5)
	# numeral badge and name
	var bc := Vector2(r.position.x + 34.0, r.position.y + 40.0)
	draw_circle(bc + Vector2(1.0, 3.0), 22.0, Color(0, 0, 0, 0.5))
	draw_circle(bc, 22.0, UiStyle.BRONZE_LO)
	draw_arc(bc, 21.0, 0.0, TAU, 32, UiStyle.BRONZE_HI if not dim else UiStyle.BRONZE_MID, 2.0, true)
	draw_circle(bc, 18.0, Color(tint.r * 0.5, tint.g * 0.45, tint.b * 0.4) if not dim else Color(0.1, 0.08, 0.07))
	UiStyle.text(self, "serif", Vector2(bc.x, bc.y + 8.0), WeaponInfo.numeral(i), 22, UiStyle.PAPER if not dim else UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, 36.0)
	var tn := _tier_label(i)
	var name_w := r.size.x - 68.0 - 92.0
	var name_col := UiStyle.PAPER if not dim else UiStyle.PAPER_DIM
	if UiStyle.text_w(_kind(tn), tn, 25) <= name_w:
		UiStyle.text(self, _kind(tn), Vector2(r.position.x + 68.0, r.position.y + 42.0), tn, 25, name_col, UiStyle.HALIGN_LEFT, name_w)
	else:
		UiStyle.para(self, _kind(tn), Rect2(r.position.x + 68.0, r.position.y + 14.0, name_w, 56.0), tn, 22, name_col, 1.12, 2)
	# jewels of the tier in the top right corner
	for k in i + 1:
		var jc := Vector2(r.end.x - 20.0 - (i - k) * 17.0, r.position.y + 24.0)
		UiStyle.diamond(self, jc, 6.0, tint.darkened(0.2) if not dim else Color(0.2, 0.17, 0.14))
		UiStyle.diamond(self, jc, 3.0, tint.lerp(Color.WHITE, 0.4) if not dim else Color(0.35, 0.3, 0.26))
	# state line
	var sx := r.position.x + 68.0
	var sy := r.position.y + 90.0
	if st == "equipped":
		UiStyle.text(self, "ui_bold", Vector2(sx, sy), "EQUIPPED", 20, UiStyle.JADE)
	elif st == "owned":
		UiStyle.text(self, "ui_bold", Vector2(sx, sy), "OWNED", 20, UiStyle.PAPER)
	elif st == "buy" or st == "poor":
		draw_circle(Vector2(sx + 9.0, sy - 7.0), 9.0, UiStyle.GOLD if st == "buy" else Color(0.55, 0.3, 0.25))
		draw_circle(Vector2(sx + 9.0, sy - 7.0), 4.0, Color(0.5, 0.3, 0.06))
		UiStyle.text(self, "ui_bold", Vector2(sx + 26.0, sy), "%s gold" % UiText.num(_cost(i)), 20, UiStyle.GOLD if st == "buy" else UiStyle.BAD)
		if st == "poor":
			UiStyle.text(self, "ui", Vector2(r.end.x - 16.0, sy), "need %s more" % UiText.num(_cost(i) - Profile.gold()), 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 160.0)
	else:
		_padlock_mini(Vector2(sx + 8.0, sy - 8.0), 18.0)
		UiStyle.text(self, "ui", Vector2(sx + 26.0, sy), "Buy %s first" % WeaponInfo.numeral(_owned() + 1), 20, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, r.size.x - 120.0)
	# element and skill discs
	var el := WeaponInfo.tier_element(_hero, td)
	var skill := String(td.get("skill", "none"))
	var dy := r.position.y + 114.0
	var dd := dim and st == "locked"
	WeaponInfo.disc(self, Vector2(sx + 6.0, dy), 15.0, WeaponInfo.element_color(el), WeaponInfo.glyph(el, false), el == "none" or dd)
	UiStyle.text(self, "ui", Vector2(sx + 30.0, dy + 6.0), WeaponInfo.element_name(el) if el != "none" else "No element", 19, UiStyle.PAPER_DIM if not dd else UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, 110.0)
	var sk := WeaponInfo.skill_text(skill)
	WeaponInfo.disc(self, Vector2(sx + 176.0, dy), 15.0, WeaponInfo.skill_color(skill), WeaponInfo.glyph(skill, true), skill == "none" or dd)
	UiStyle.text(self, "ui", Vector2(sx + 200.0, dy + 6.0), sk[0], 19, UiStyle.PAPER_DIM if not dd else UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, r.end.x - sx - 214.0)
	# short flash after a buy or an equip
	if _flash_tier == i and _flash_t > 0.0:
		var k := _flash_t / 0.8
		draw_rect(r, Color(1.0, 0.9, 0.55, 0.4 * clampf(k, 0.0, 1.0)))
		UiStyle.glow(self, r.get_center(), r.size.x * 0.6 * (1.4 - k * 0.5), Color(1.0, 0.85, 0.4, 0.28 * clampf(k, 0.0, 1.0)), 5)
	if _deny_t > 0.0 and foc and (st == "locked" or st == "poor"):
		draw_rect(r, Color(UiStyle.BAD.r, UiStyle.BAD.g, UiStyle.BAD.b, 0.28 * (_deny_t / 0.5)))
	if foc:
		UiStyle.focus_box(self, r, t)

func _padlock_mini(c: Vector2, s: float) -> void:
	var col := UiStyle.PAPER_FAINT
	draw_arc(Vector2(c.x, c.y - s * 0.12), s * 0.28, PI, TAU, 14, col, 2.0, true)
	draw_rect(Rect2(c.x - s * 0.4, c.y - s * 0.02, s * 0.8, s * 0.58), col)

func _paint_empty() -> void:
	UiStyle.panel(self, Rect2(96.0, MAIN_Y, 1728.0, MAIN_H), "", UiStyle.BRONZE_MID, 0.92)
	UiStyle.text(self, "serif", Vector2(960.0, 520.0), "No weapon data", 56, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, 900.0, 4)
	UiStyle.text(self, "ui", Vector2(960.0, 580.0), "This hero has no weapon in the data files yet. The base weapon is used in battle.", 26, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, 1300.0)
	var conf := item_by_id("confirm")
	if conf != null:
		draw_button(conf, "Confirm", "出陣", 30)
