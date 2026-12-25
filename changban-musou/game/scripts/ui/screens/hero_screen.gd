class_name HeroScreen
extends UiScreen
## Hero select (campaign and free battle) and hero gallery (main menu). ctx = {mode: "select" | "gallery", cfg}.
## All playable heroes show at once in four kingdom columns (Shu, Wei, Wu, Other). The focused hero fills the detail panel: picture or live 3D view,
## stats, weapon, level, bio, and the move list on a second page. select: Accept emits go("weapon", {hero}); gallery: go("armory", {hero}).
## A hero is selectable when it is unlocked or is a default hero of the campaign being played. Locked heroes stay focusable.

const VIEW3D_PATH := "res://scripts/ui/hero_view_3d.gd"
const STAT_KEYS := ["hp", "atk", "def", "speed", "musou"]
const STAT_NAMES := ["HP", "Attack", "Defense", "Speed", "Musou"]
const MOVE_GROUPS := [["L1", "L2", "L3", "L4", "L5", "L6"], ["H1", "H2", "H3", "H4", "H5"], ["JL", "JH", "DA"], ["MU", "MF"]]

const ROSTER_X := 60.0
const COL_W := 180.0
const COL_GAP := 6.0
const TAB_Y := 188.0
const TAB_H := 40.0
const CARD_Y := 236.0
const CARD_GAP := 6.0
const CARD_H_MAX := 70.0
const ROSTER_BOTTOM := 990.0

const DET := Rect2(820.0, 188.0, 1004.0, 802.0)
const FIG := Rect2(844.0, 212.0, 356.0, 480.0)
const TX := 1226.0
const TW := 574.0
const REGION_Y := 412.0

var mode := "select"
var cfg: Dictionary = {}

var _ids: Array[String] = []
var _cols: Array = []
var _col_kingdom: Array[String] = []
var _defaults: Array[String] = []
var _camp_title := ""
var _cur := ""
var _page := "info"
var _view := "pic"
var _best := {}
var _hcache := {}
var _card_h := CARD_H_MAX
## Path of the 3D view script. Tests and previews point it at a missing file to check the fallback.
var view3d_path := VIEW3D_PATH
var _view3d: Control = null
var _warned_3d := false
var _swap_t := 1.0
var _toast := ""
var _toast_t := 0.0
var _deny_t := 0.0

# ---------------------------------------------------------------- life cycle

func on_open() -> void:
	backdrop = "ink"
	var c: Variant = ctx.get("cfg", {})
	cfg = c if c is Dictionary else {}
	mode = "gallery" if String(ctx.get("mode", "select")) == "gallery" else "select"
	_free_view3d()
	_hcache = {}
	_page = "info"
	_view = "pic"
	_toast = ""
	_toast_t = 0.0
	_deny_t = 0.0
	_swap_t = 1.0
	_defaults = []
	_camp_title = ""
	if mode == "select":
		var camp := GameData.campaign(String(cfg.get("campaign", "")))
		_camp_title = String(camp.get("title", ""))
		for d in camp.get("default_heroes", []):
			_defaults.append(String(d))
	_ids = Profile.playable_ids()
	_cols = []
	_col_kingdom = []
	for k in Profile.KINGDOMS:
		var col: Array[String] = []
		for id in _ids:
			if GameData.kingdom_of(id) == String(k):
				col.append(id)
		if col.size() > 0:
			_cols.append(col)
			_col_kingdom.append(String(k))
	_best = {}
	for key in STAT_KEYS:
		var top := 0.0
		for id in _ids:
			top = maxf(top, _stat(_hero(id), String(key)))
		_best[key] = maxf(top, 0.001)
	_cur = _start_hero()
	focus_id = "hero_" + _cur if _cur != "" else ""

func close() -> void:
	_free_view3d()
	super.close()

func _exit_tree() -> void:
	_free_view3d()

## The hero that has focus when the screen opens: the hero of cfg (coming back from the weapon screen), the last choice,
## the first default hero of the campaign, the first unlocked hero, the first hero.
func _start_hero() -> String:
	var want: Array[String] = []
	want.append(String(cfg.get("hero", "")))
	want.append(Profile.last_choice("hero", ""))
	if _defaults.size() > 0:
		want.append(_defaults[0])
	for id in _ids:
		if Profile.hero_unlocked(id):
			want.append(id)
			break
	for id in want:
		if id != "" and _ids.has(id) and (_usable(id) or mode == "gallery"):
			return id
	return _ids[0] if _ids.size() > 0 else ""

# ---------------------------------------------------------------- data helpers

## Hero data with the fields that a half-written file may lack filled in. Cached for this opening.
func _hero(id: String) -> Dictionary:
	if _hcache.has(id):
		return _hcache[id]
	var h := GameData.hero(id).duplicate()
	if String(h.get("kingdom", "")) == "":
		h["kingdom"] = GameData.kingdom_of(id)
	if String(h.get("name", "")) == "":
		h["name"] = id.replace("_", " ").capitalize()
	_hcache[id] = h
	return h

func _stat(h: Dictionary, key: String) -> float:
	var defaults := {"hp": 100.0, "atk": 1.0, "def": 1.0, "speed": 6.6, "musou": 1.0}
	var st: Variant = h.get("stats", {})
	if st is Dictionary and (st as Dictionary).has(key):
		return float((st as Dictionary)[key])
	return float(defaults[key])

## Level scale applies to HP, Attack and Defense (Fighter.setup); Speed and Musou stay.
func _stat_scale(key: String, level: int) -> float:
	if key == "hp" or key == "atk" or key == "def":
		return Profile.level_scale(level)
	return 1.0

func _stat_text(key: String, v: float, level: int) -> String:
	var s := v * _stat_scale(key, level)
	if key == "hp":
		return UiText.num(int(roundf(s)))
	if key == "speed":
		return "%.1f" % s
	return str(int(roundf(s * 100.0)))

func _weapon_of(id: String, h: Dictionary) -> Dictionary:
	var w := GameData.weapon(id)
	if w.is_empty():
		var wid := String(h.get("weapon", ""))
		if wid != "" and wid != id:
			w = GameData.weapon(wid)
	return w

func _usable(id: String) -> bool:
	if Profile.hero_unlocked(id):
		return true
	return mode == "select" and _defaults.has(id)

## Item enabled: select mode accepts usable heroes. Gallery accepts unlocked heroes (the armory lists only those).
func _enabled(id: String) -> bool:
	if mode == "gallery":
		return Profile.hero_unlocked(id)
	return _usable(id)

## A locked hero in select mode shows only a silhouette, the name, and how to unlock it.
func _hidden(id: String) -> bool:
	return mode == "select" and not _usable(id)

func _unlock_text(id: String) -> String:
	for cid in GameData.campaign_ids():
		var c := GameData.campaign(cid)
		var rw: Variant = c.get("rewards", {})
		if rw is Dictionary:
			var lst: Array = (rw as Dictionary).get("unlock_heroes", [])
			if lst.has(id):
				return "Unlocked by: " + String(c.get("title", cid))
	return "Clear more campaigns"

func _name_kind(s: String) -> String:
	return "title" if s != "" and s.unicode_at(0) >= 0x2E80 else "serif"

func _sync_cur() -> void:
	if focus_id.begins_with("hero_"):
		var id := focus_id.substr(5)
		if id != _cur:
			_cur = id
			_swap_t = 0.0
			_sync_view3d()

func _say(text: String) -> void:
	_toast = text
	_toast_t = 2.4

# ---------------------------------------------------------------- 3D view (built only on demand, freed when off)

func _free_view3d() -> void:
	if _view3d != null:
		if is_instance_valid(_view3d):
			if _view3d.get_parent() != null:
				_view3d.get_parent().remove_child(_view3d)
			_view3d.queue_free()
		_view3d = null

func _warn_3d(why: String) -> void:
	if not _warned_3d:
		_warned_3d = true
		push_warning("HeroScreen: 3D view is not available (%s). The picture stays." % why)

## Creates HeroView3D from its script path, so that a broken or missing script cannot break this screen.
func _ensure_view3d() -> bool:
	if _view3d != null and is_instance_valid(_view3d):
		return true
	if not ResourceLoader.exists(view3d_path):
		_warn_3d("hero_view_3d.gd is missing")
		return false
	var scr: Variant = load(view3d_path)
	if scr == null:
		_warn_3d("hero_view_3d.gd did not load")
		return false
	var v: Variant = scr.new()
	if v == null or not (v is Control) or not (v as Object).has_method("show_hero"):
		_warn_3d("hero_view_3d.gd has no show_hero()")
		return false
	_view3d = v as Control
	add_child(_view3d)
	_place_view3d()
	return true

func _place_view3d() -> void:
	if _view3d != null and is_instance_valid(_view3d):
		_view3d.position = stage.position + FIG.position + Vector2(2.0, 2.0)
		_view3d.size = FIG.size - Vector2(4.0, 4.0)

## Keeps the 3D view in step with the focused hero. Returns false when the view had to fall back to the picture.
func _sync_view3d() -> bool:
	if _view != "3d":
		return true
	if _hidden(_cur) or _cur == "":
		_free_view3d()
		return true
	if not _ensure_view3d():
		_view = "pic"
		_say("The 3D view is not available.")
		return false
	var ok: Variant = _view3d.call("show_hero", _cur, Profile.weapon_equipped(_cur))
	if not bool(ok):
		_warn_3d(String(_view3d.get("last_error")))
		_free_view3d()
		_view = "pic"
		_say("The 3D view is not available.")
		return false
	return true

func _set_view(v: String) -> void:
	if v == _view:
		return
	if v == "3d":
		if _hidden(_cur):
			_say("Unlock this hero to see the 3D view.")
			UiSound.play("ui_error")
			return
		_view = "3d"
		if not _sync_view3d():
			UiSound.play("ui_error")
			return
	else:
		_view = "pic"
		_free_view3d()
	UiSound.play("ui_page")

# ---------------------------------------------------------------- items and input

func build() -> void:
	items.clear()
	var rows := 1
	for c in _cols:
		rows = maxi(rows, (c as Array).size())
	_card_h = minf(CARD_H_MAX, (ROSTER_BOTTOM - CARD_Y - CARD_GAP * (rows - 1)) / rows)
	for col_i in _cols.size():
		var col: Array = _cols[col_i]
		var x := ROSTER_X + col_i * (COL_W + COL_GAP)
		var tab := add_item("tab_%d" % col_i, Rect2(x, TAB_Y, COL_W, TAB_H))
		tab.focusable = false
		for row_i in col.size():
			var id := String(col[row_i])
			add_item("hero_" + id, Rect2(x, CARD_Y + row_i * (_card_h + CARD_GAP), COL_W, _card_h), _enabled(id), id)
	var pi := add_item("page_info", Rect2(TX, 362.0, 120.0, 34.0))
	var pm := add_item("page_moves", Rect2(TX + 130.0, 362.0, 130.0, 34.0))
	var vp := add_item("view_pic", Rect2(FIG.position.x, 706.0, 172.0, 36.0))
	var v3 := add_item("view_3d", Rect2(FIG.end.x - 172.0, 706.0, 172.0, 36.0))
	for it in [pi, pm, vp, v3]:
		(it as UiItem).focusable = false
	_place_view3d()

func on_focus(_id: String) -> void:
	_sync_cur()

func on_item(id: String, _it: UiItem) -> void:
	# A click on a pill or a header must not take the focus away from the hero card.
	if not id.begins_with("hero_") and _cur != "":
		focus_id = "hero_" + _cur
	if id.begins_with("hero_"):
		var hid := id.substr(5)
		UiSound.play("ui_select_hero")
		if mode == "gallery":
			go.emit("armory", {"hero": hid})
		else:
			go.emit("weapon", {"hero": hid})
	elif id == "page_info" or id == "page_moves":
		if not _hidden(_cur):
			_set_page("info" if id == "page_info" else "moves")
	elif id == "view_pic":
		_set_view("pic")
	elif id == "view_3d":
		_set_view("3d")
	elif id.begins_with("tab_"):
		_jump_to_column(int(id.substr(4)), 0)

func on_disabled(id: String, _it: UiItem) -> void:
	if id.begins_with("hero_"):
		var hid := id.substr(5)
		_deny_t = 0.6
		if mode == "gallery":
			_say("Unlock this hero first. " + _unlock_text(hid))
		else:
			_say(_unlock_text(hid))

func on_tab(dir: int) -> void:
	if _cols.size() == 0:
		return
	var col_i := _column_of(_cur)
	var row_i := maxi(0, (_cols[col_i] as Array).find(_cur))
	_jump_to_column(posmod(col_i + dir, _cols.size()), row_i)
	UiSound.play("ui_tab")

func on_alt(kind: String) -> void:
	if kind == "alt":
		if _hidden(_cur):
			UiSound.play("ui_error")
			return
		_set_page("moves" if _page == "info" else "info")
	else:
		_set_view("pic" if _view == "3d" else "3d")

func on_scroll(dir: int) -> void:
	move_focus(Vector2i(0, dir))

func _set_page(p: String) -> void:
	if p != _page:
		_page = p
		UiSound.play("ui_page")

func _column_of(id: String) -> int:
	for col_i in _cols.size():
		if (_cols[col_i] as Array).has(id):
			return col_i
	return 0

func _jump_to_column(col_i: int, row_i: int) -> void:
	if col_i < 0 or col_i >= _cols.size():
		return
	var col: Array = _cols[col_i]
	if col.size() == 0:
		return
	set_focus("hero_" + String(col[mini(row_i, col.size() - 1)]), true)

func tick(dt: float) -> void:
	_sync_cur()
	_swap_t += dt
	_toast_t = maxf(0.0, _toast_t - dt)
	_deny_t = maxf(0.0, _deny_t - dt)

# ---------------------------------------------------------------- painting

func paint() -> void:
	_sync_cur()
	if mode == "gallery":
		screen_header("Heroes", "群英", "Browse every hero. Accept opens the armory of that hero.")
	else:
		var sub := "Free battle: choose the hero you play."
		if _camp_title != "":
			sub = "%s: choose the hero you play." % _camp_title
		screen_header("Choose Your Hero", "選將", sub)
	_paint_tabs()
	_paint_roster()
	_paint_detail()
	_paint_footer()
	_paint_toast()

func _paint_footer() -> void:
	var hid := _hidden(_cur)
	var l: Array = [[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Select" if mode == "select" else "Armory"]]
	if not hid:
		l.append([UiNav.glyph("alt"), "Moves" if _page == "info" else "Info"])
		l.append([UiNav.glyph("alt2"), "3D view" if _view == "pic" else "Picture"])
	l.append([UiNav.glyph("back"), "Back"])
	l.append([UiNav.glyph("tab"), "Tabs"])
	footer(l)

func _paint_toast() -> void:
	if _toast_t <= 0.0 or _toast == "":
		return
	var a := clampf(_toast_t / 0.4, 0.0, 1.0)
	var w := minf(UiStyle.text_w("ui", _toast, 22) + 48.0, 700.0)
	var r := Rect2(UiStyle.STAGE.x - 96.0 - w, 1004.0, w, 40.0)
	draw_rect(r, Color(0.05, 0.03, 0.02, 0.94 * a))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI, a), false, 1.5)
	UiStyle.text(self, "ui", Vector2(r.get_center().x, r.position.y + 28.0), _toast, 22, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_CENTER, w - 32.0)

func _paint_tabs() -> void:
	var cur_col := _column_of(_cur)
	for col_i in _cols.size():
		var it := item_by_id("tab_%d" % col_i)
		if it == null:
			continue
		var k := _col_kingdom[col_i]
		var kc := UiStyle.kingdom_color(k)
		var r := it.rect
		var on := col_i == cur_col
		UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, Color(kc.r * 0.5, kc.g * 0.5, kc.b * 0.5, 0.95) if on else Color(0.11, 0.08, 0.07, 0.9), Color(0.05, 0.035, 0.03, 0.95))
		draw_rect(r, UiStyle.BRONZE_HI if on else UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), false, 1.5)
		if on:
			draw_rect(Rect2(r.position.x, r.end.y - 4.0, r.size.x, 4.0), kc)
		var open_n := 0
		for id in _cols[col_i]:
			if _enabled(String(id)):
				open_n += 1
		var tc := UiStyle.PAPER if on else UiStyle.PAPER_DIM
		UiStyle.text(self, "serif", Vector2(r.position.x + 8.0, r.position.y + 27.0), UiStyle.kingdom_name(k).to_upper(), 18, tc, UiStyle.HALIGN_LEFT, 80.0, 2 if on else 0)
		if UiStyle.has_cjk():
			UiStyle.text(self, "title", Vector2(r.position.x + 90.0, r.position.y + 28.0), UiStyle.kingdom_cn(k), 22, UiStyle.with_a(kc.lightened(0.35), 0.95 if on else 0.7))
		UiStyle.text(self, "ui", Vector2(r.end.x - 8.0, r.position.y + 26.0), "%d/%d" % [open_n, (_cols[col_i] as Array).size()], 17, UiStyle.PAPER_DIM if on else UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 48.0)

func _paint_roster() -> void:
	var focused_it: UiItem = null
	for it in items:
		if not String(it.id).begins_with("hero_"):
			continue
		if it.id == focus_id:
			focused_it = it
			continue
		_paint_card(it, false)
	if focused_it != null:
		_paint_card(focused_it, true)

func _paint_card(it: UiItem, foc: bool) -> void:
	var id := String(it.data)
	var h := _hero(id)
	var r := it.rect
	var kc := UiStyle.kingdom_color(String(h.get("kingdom", "")))
	var locked := not _enabled(id)
	var star := mode == "select" and _defaults.has(id)
	draw_rect(Rect2(r.position + Vector2(3.0, 5.0), r.size), Color(0, 0, 0, 0.38))
	var top := Color(kc.r * 0.34, kc.g * 0.34, kc.b * 0.34, 0.96) if foc else Color(kc.r * 0.16, kc.g * 0.15, kc.b * 0.15, 0.94)
	if locked:
		top = Color(0.07, 0.055, 0.05, 0.94)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, top, Color(0.035, 0.026, 0.022, 0.96))
	draw_rect(r, UiStyle.BRONZE_HI if foc else UiStyle.with_a(UiStyle.BRONZE_MID, 0.75), false, 1.5)
	var pr := Rect2(r.position.x + 4.0, r.position.y + 4.0, r.size.y - 8.0, r.size.y - 8.0)
	UiPortrait.draw(self, pr, id, h, locked, t)
	if star:
		_star(pr.position + Vector2(11.0, 11.0), 10.0, UiStyle.GOLD)
	var tx := pr.end.x + 8.0
	var tw := r.end.x - tx - 6.0
	var nm := UiText.hero_names(h)
	var name_col := UiStyle.PAPER_FAINT if locked else (UiStyle.PAPER if foc else Color(0.9, 0.86, 0.77))
	UiStyle.text(self, _name_kind(nm[0]), Vector2(tx, r.position.y + r.size.y * 0.44), nm[0], 19, name_col, UiStyle.HALIGN_LEFT, tw)
	var line2 := r.position.y + r.size.y * 0.82
	if locked:
		UiStyle.text(self, "ui", Vector2(r.end.x - 6.0, line2 - 2.0), "Locked", 16, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 52.0)
	else:
		var lv := "Lv %d" % Profile.hero_level(id)
		UiStyle.text(self, "ui_bold", Vector2(r.end.x - 6.0, line2 - 2.0), lv, 16, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 48.0)
	if nm[1] != "":
		UiStyle.text(self, "title", Vector2(tx, line2), nm[1], 16, UiStyle.with_a(UiStyle.PAPER_DIM, 0.55 if locked else 0.9), UiStyle.HALIGN_LEFT, maxf(tw - 50.0, 24.0))
	if foc:
		UiStyle.focus_box(self, r, t)

func _star(c: Vector2, r: float, col: Color) -> void:
	var pts := PackedVector2Array()
	var under := PackedVector2Array()
	for i in 10:
		var a := -PI * 0.5 + i * PI / 5.0
		var k := 1.0 if i % 2 == 0 else 0.45
		pts.append(c + Vector2(cos(a), sin(a)) * r * k)
		under.append(c + Vector2(cos(a), sin(a)) * (r * k + 1.8))
	draw_colored_polygon(under, Color(0.05, 0.03, 0.02, 0.85))
	draw_colored_polygon(pts, col)

func _paint_detail() -> void:
	var id := _cur
	if id == "":
		UiStyle.panel(self, DET)
		UiStyle.text(self, "serif", DET.get_center(), "No heroes found", 36, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER)
		return
	var h := _hero(id)
	var kc := UiStyle.kingdom_color(String(h.get("kingdom", "")))
	var hid := _hidden(id)
	UiStyle.panel(self, DET, "", UiStyle.BRONZE_MID.lerp(kc, 0.4), 0.92)
	_paint_figure(id, h, kc, hid)
	_paint_below_figure(id, h, kc, hid)
	_paint_name_block(h, kc)
	if hid:
		_paint_locked_region(id, kc)
		return
	_paint_page_pills(id)
	if _page == "moves":
		_paint_moves(h)
	else:
		_paint_info(id, h)

# -------- figure frame

func _paint_figure(id: String, h: Dictionary, kc: Color, hid: bool) -> void:
	var f := FIG
	UiStyle.quad(self, f.position.x, f.position.y, f.size.x, f.size.y, 0.0, Color(kc.r * 0.34, kc.g * 0.34, kc.b * 0.34), Color(0.03, 0.02, 0.02))
	UiStyle.glow(self, f.get_center() + Vector2(0.0, -70.0), 240.0, Color(kc.r, kc.g, kc.b, 0.20), 6)
	if UiStyle.has_cjk():
		UiStyle.text(self, "title", Vector2(f.get_center().x, f.end.y - 20.0), UiStyle.kingdom_cn(String(h.get("kingdom", ""))), 330, Color(1, 1, 1, 0.045), UiStyle.HALIGN_CENTER)
	var full: Texture2D = null
	if not hid:
		full = UiPortrait.texture(id, "_full")
	var card: Texture2D = UiPortrait.texture(id)
	var in_3d := _view == "3d" and _view3d != null and not hid
	if in_3d:
		pass
	elif full != null:
		var ts := full.get_size()
		var k := minf(f.size.x / ts.x, f.size.y / ts.y)
		var sz := ts * k
		draw_texture_rect(full, Rect2(f.get_center().x - sz.x * 0.5, f.end.y - sz.y, sz.x, sz.y), false)
	elif card != null and not hid:
		var cs := card.get_size()
		var want := f.size.x / f.size.y
		var sw := minf(cs.x, cs.y * want)
		draw_texture_rect_region(card, f, Rect2((cs.x - sw) * 0.5, 0.0, sw, sw / want))
	else:
		var s := f.size.x
		UiPortrait.draw(self, Rect2(f.position.x, f.end.y - s, s, s), id, h, hid, t)
	# A flash when the focus moves to another hero.
	var k2 := clampf(_swap_t / 0.22, 0.0, 1.0)
	if k2 < 1.0:
		draw_rect(f, Color(1.0, 0.9, 0.7, 0.28 * (1.0 - k2)))
	draw_rect(f, UiStyle.BRONZE_MID.lerp(kc, 0.3), false, 2.0)
	draw_rect(f.grow(-5.0), Color(UiStyle.BRONZE_HI.r, UiStyle.BRONZE_HI.g, UiStyle.BRONZE_HI.b, 0.35), false, 1.0)
	UiStyle.seal(self, f.position + Vector2(44.0, 44.0), 60.0, UiStyle.kingdom_cn(String(h.get("kingdom", ""))) if UiStyle.has_cjk() else UiStyle.kingdom_name(String(h.get("kingdom", ""))).substr(0, 1), kc.darkened(0.42))
	if mode == "select" and _defaults.has(id):
		_star(Vector2(f.end.x - 38.0, f.position.y + 38.0), 22.0, UiStyle.GOLD)
	elif not hid and not Profile.hero_unlocked(id):
		var lr := Rect2(f.end.x - 150.0, f.position.y + 14.0, 136.0, 38.0)
		draw_rect(lr, Color(0.04, 0.025, 0.02, 0.92))
		draw_rect(lr, UiStyle.BRONZE_HI, false, 1.5)
		_padlock(Vector2(lr.position.x + 24.0, lr.get_center().y + 1.0), 22.0, UiStyle.PAPER_DIM)
		UiStyle.text(self, "ui_bold", Vector2(lr.position.x + 46.0, lr.position.y + 27.0), "LOCKED", 20, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 82.0)

func _padlock(c: Vector2, s: float, col: Color) -> void:
	draw_arc(Vector2(c.x, c.y - s * 0.12), s * 0.3, PI, TAU, 20, col, maxf(2.0, s * 0.1), true)
	draw_line(Vector2(c.x - s * 0.3, c.y - s * 0.12), Vector2(c.x - s * 0.3, c.y + s * 0.05), col, maxf(2.0, s * 0.1))
	draw_line(Vector2(c.x + s * 0.3, c.y - s * 0.12), Vector2(c.x + s * 0.3, c.y + s * 0.05), col, maxf(2.0, s * 0.1))
	draw_rect(Rect2(c.x - s * 0.42, c.y - s * 0.02, s * 0.84, s * 0.62), col)
	draw_rect(Rect2(c.x - s * 0.05, c.y + s * 0.17, s * 0.1, s * 0.24), Color(0.06, 0.04, 0.03))

func _pill(r: Rect2, label: String, on: bool) -> void:
	var top := Color(0.55, 0.30, 0.12, 0.98) if on else Color(0.09, 0.065, 0.055, 0.95)
	var bot := Color(0.28, 0.13, 0.06, 0.98) if on else Color(0.04, 0.03, 0.026, 0.95)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, top, bot)
	if on:
		UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y * 0.45, 0.0, Color(1, 0.9, 0.7, 0.16), Color(1, 0.9, 0.7, 0.02))
	draw_rect(r, UiStyle.BRONZE_HI if on else UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), false, 1.5)
	UiStyle.text(self, "serif", Vector2(r.get_center().x, r.position.y + r.size.y * 0.5 + 8.0), label, 22, UiStyle.GOLD if on else UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, r.size.x - 20.0)

# -------- rows under the figure

func _paint_below_figure(id: String, h: Dictionary, kc: Color, hid: bool) -> void:
	var x := FIG.position.x
	var x1 := FIG.end.x
	if not hid:
		_pill(item_by_id("view_pic").rect, "Picture", _view == "pic")
		_pill(item_by_id("view_3d").rect, "3D view", _view == "3d")
	# Skill (difficulty) and kingdom.
	UiStyle.text(self, "serif", Vector2(x, 786.0), "Skill", 24, UiStyle.PAPER_DIM)
	var diff := clampi(int(h.get("difficulty", 1)), 1, 5)
	UiStyle.stars(self, x + 66.0, 777.0, diff, 5, 9.0)
	UiStyle.text(self, "ui_bold", Vector2(x1, 786.0), UiText.kingdom_line(String(h.get("kingdom", ""))), 24, kc.lightened(0.3), UiStyle.HALIGN_RIGHT, 140.0)
	UiStyle.divider(self, x, x1, 806.0, UiStyle.BRONZE_MID)
	# Weapon.
	var w := _weapon_of(id, h)
	var tiers: Array = w.get("tiers", [])
	var eq := Profile.weapon_equipped(id)
	var td: Dictionary = {}
	if eq < tiers.size() and tiers[eq] is Dictionary:
		td = tiers[eq]
	var el := WeaponInfo.tier_element(h, td)
	var dc := Vector2(x + 28.0, 856.0)
	if hid:
		WeaponInfo.disc(self, dc, 24.0, UiStyle.PAPER_FAINT, "?", true)
		UiStyle.text(self, "serif", Vector2(x + 68.0, 856.0), "Weapon unknown", 26, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, x1 - x - 70.0)
	elif w.is_empty():
		WeaponInfo.disc(self, dc, 24.0, UiStyle.PAPER_FAINT, "", true)
		UiStyle.text(self, "serif", Vector2(x + 68.0, 856.0), "No weapon data", 26, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, x1 - x - 70.0)
	else:
		WeaponInfo.disc(self, dc, 24.0, WeaponInfo.element_color(el), WeaponInfo.glyph(el, false), el == "none")
		var wn := UiText.names(String(w.get("name", "?")), String(w.get("name_cn", "")))
		UiStyle.text(self, _name_kind(wn[0]), Vector2(x + 68.0, 846.0), wn[0], 26, UiStyle.PAPER, UiStyle.HALIGN_LEFT, x1 - x - 70.0)
		var sub := WeaponInfo.element_name(el) if el != "none" else "No element"
		sub = "%s  ·  Tier %s" % [sub, WeaponInfo.numeral(eq)]
		UiStyle.text(self, "ui", Vector2(x + 68.0, 876.0), sub, 21, WeaponInfo.element_color(el).lerp(UiStyle.PAPER, 0.4) if el != "none" else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, x1 - x - 70.0)
	# Level and experience.
	if mode == "gallery" and not Profile.hero_unlocked(id):
		_padlock(Vector2(x + 28.0, 930.0), 44.0, UiStyle.PAPER_DIM)
		UiStyle.para(self, "ui", Rect2(x + 70.0, 900.0, x1 - x - 70.0, 74.0), _unlock_text(id), 22, UiStyle.WARN, 1.3, 3)
		return
	if hid:
		UiStyle.text(self, "serif", Vector2(x, 940.0), "Lv ?", 40, UiStyle.PAPER_FAINT)
		UiStyle.bar(self, Rect2(x + 110.0, 924.0, x1 - x - 110.0, 16.0), 0.0, UiStyle.GOLD, UiStyle.BRONZE_MID)
		return
	var lv := Profile.hero_level(id)
	UiStyle.text(self, "serif", Vector2(x, 946.0), "Lv %d" % lv, 42, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 110.0, 3, 2, Color(0.3, 0.15, 0.05))
	var bx := x + 120.0
	var bw := x1 - bx
	if lv >= Profile.MAX_LEVEL:
		UiStyle.text(self, "ui", Vector2(bx, 921.0), "Experience", 20, UiStyle.PAPER_DIM)
		UiStyle.text(self, "ui_bold", Vector2(x1, 921.0), "MAX", 20, UiStyle.GOLD, UiStyle.HALIGN_RIGHT)
		UiStyle.bar(self, Rect2(bx, 932.0, bw, 16.0), 1.0, UiStyle.GOLD, UiStyle.BRONZE_MID)
	else:
		var need := Profile.xp_for_next(lv)
		var xp := Profile.hero_xp(id)
		UiStyle.text(self, "ui", Vector2(bx, 921.0), "Experience", 20, UiStyle.PAPER_DIM)
		UiStyle.text(self, "ui_bold", Vector2(x1, 921.0), "%s / %s" % [UiText.num(xp), UiText.num(need)], 20, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, bw - 110.0)
		UiStyle.bar(self, Rect2(bx, 932.0, bw, 16.0), float(xp) / maxf(1.0, float(need)), Color(0.55, 0.85, 1.0), Color(0.15, 0.4, 0.75))

# -------- name block, pills, info page, moves page

func _paint_name_block(h: Dictionary, kc: Color) -> void:
	var nm := UiText.hero_names(h)
	UiStyle.text(self, _name_kind(nm[0]), Vector2(TX, 262.0), nm[0], 54, UiStyle.GOLD, UiStyle.HALIGN_LEFT, TW, 5, 2, Color(0.35, 0.18, 0.06))
	var cn_w := 0.0
	if nm[1] != "":
		cn_w = minf(UiStyle.text_w("title", nm[1], 42), 280.0)
		UiStyle.text(self, "title", Vector2(TX, 308.0), nm[1], 42, UiStyle.with_a(UiStyle.PAPER, 0.88), UiStyle.HALIGN_LEFT, 280.0, 3)
	var cour := String(h.get("courtesy", ""))
	var cour_cn := String(h.get("courtesy_cn", ""))
	if cour != "" or cour_cn != "":
		var left := TX + cn_w + (24.0 if cn_w > 0.0 else 0.0)
		var cour_txt := UiText.pick("Courtesy name: " + cour, "字 " + (cour_cn if cour_cn != "" else cour))
		UiStyle.text(self, "ui", Vector2(TX + TW, 304.0), cour_txt, 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT, TX + TW - left)
	var ttl := UiText.pick(String(h.get("title", "")), String(h.get("title_cn", "")))
	if ttl != "":
		UiStyle.text(self, "serif", Vector2(TX, 348.0), ttl, 27, kc.lightened(0.55), UiStyle.HALIGN_LEFT, TW)

func _paint_page_pills(id: String) -> void:
	_pill(item_by_id("page_info").rect, "Info", _page == "info")
	_pill(item_by_id("page_moves").rect, "Moves", _page == "moves")
	var note := ""
	if mode == "select" and _defaults.has(id):
		note = UiText.pick("Hero of this campaign", "本戰役主將") if Profile.hero_unlocked(id) else UiText.pick("Lent for this campaign", "本戰役借用武將")
	if note != "":
		var nw := UiStyle.text_w("ui_bold", note, 21)
		_star(Vector2(TX + TW - minf(nw, 330.0) - 22.0, 380.0), 9.0, UiStyle.GOLD)
		UiStyle.text(self, "ui_bold", Vector2(TX + TW, 387.0), note, 21, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 330.0)
	UiStyle.rule(self, TX, TX + TW, 408.0, UiStyle.BRONZE_MID, 1.2)

func _paint_info(id: String, h: Dictionary) -> void:
	var lv := Profile.hero_level(id)
	var y := REGION_Y + 6.0
	for i in STAT_KEYS.size():
		var key := String(STAT_KEYS[i])
		var v := _stat(h, key)
		var ry := y + i * 42.0
		UiStyle.text(self, "serif", Vector2(TX, ry + 24.0), String(STAT_NAMES[i]), 24, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 120.0)
		var fill := v / float(_best[key])
		var top := Color(0.95, 0.35, 0.25)
		var bot := Color(0.55, 0.10, 0.08)
		if key == "atk":
			top = Color(1.0, 0.65, 0.25)
			bot = Color(0.65, 0.3, 0.08)
		elif key == "def":
			top = Color(0.55, 0.75, 0.95)
			bot = Color(0.2, 0.35, 0.6)
		elif key == "speed":
			top = Color(0.6, 0.92, 0.6)
			bot = Color(0.2, 0.5, 0.25)
		elif key == "musou":
			top = Color(0.75, 0.55, 1.0)
			bot = Color(0.35, 0.2, 0.65)
		UiStyle.bar(self, Rect2(TX + 132.0, ry + 8.0, 322.0, 16.0), fill, top, bot)
		UiStyle.text(self, "serif", Vector2(TX + TW, ry + 26.0), _stat_text(key, v, lv), 28, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 110.0)
	var cap := "At level %d: HP, Attack and Defense x%.2f." % [lv, Profile.level_scale(lv)]
	UiStyle.text(self, "ui", Vector2(TX, y + 5 * 42.0 + 18.0), cap, 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, TW)
	var bio := UiText.pick(String(h.get("bio", "")), String(h.get("bio_cn", "")))
	var by := y + 5 * 42.0 + 44.0
	if bio == "":
		UiStyle.text(self, "ui", Vector2(TX, by + 28.0), UiText.pick("No biography yet.", "尚無列傳。"), 24, UiStyle.PAPER_FAINT)
	else:
		UiStyle.para(self, "ui", Rect2(TX, by, TW, 968.0 - by), bio, 24, UiStyle.PAPER, 1.4)

func _paint_moves(h: Dictionary) -> void:
	var moves: Variant = h.get("moves", {})
	var md: Dictionary = moves if moves is Dictionary else {}
	var y := REGION_Y + 2.0
	var n := 0
	for g in MOVE_GROUPS:
		var any := false
		for mid in g:
			if not md.has(String(mid)):
				continue
			if any == false and n > 0:
				y += 10.0
			any = true
			_move_row(String(mid), md[String(mid)], y)
			y += 34.0
			n += 1
	if n == 0:
		UiStyle.text(self, "ui", Vector2(TX, REGION_Y + 40.0), "The moves of this hero are not recorded yet.", 24, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, TW)

func _move_row(mid: String, mv: Variant, y: float) -> void:
	var nm := mid
	if mv is Dictionary and String((mv as Dictionary).get("name", "")) != "":
		nm = String((mv as Dictionary)["name"])
	var chip := Rect2(TX, y + 2.0, 48.0, 28.0)
	var special := mid == "MU" or mid == "MF"
	UiStyle.quad(self, chip.position.x, chip.position.y, chip.size.x, chip.size.y, 0.0, Color(0.5, 0.17, 0.09) if special else Color(0.22, 0.14, 0.08), Color(0.12, 0.07, 0.04))
	draw_rect(chip, UiStyle.BRONZE_HI if special else UiStyle.BRONZE_MID, false, 1.2)
	UiStyle.text(self, "ui_bold", Vector2(chip.get_center().x, y + 23.0), mid, 19, UiStyle.GOLD if special else UiStyle.PAPER, UiStyle.HALIGN_CENTER, 42.0)
	UiStyle.text(self, "serif", Vector2(TX + 62.0, y + 25.0), nm, 22, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 290.0)
	UiStyle.text(self, "ui", Vector2(TX + TW, y + 25.0), UiText.move_keys(mid), 21, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT, 230.0)

func _paint_locked_region(id: String, kc: Color) -> void:
	var c := Vector2(TX + TW * 0.5, 560.0)
	UiStyle.glow(self, c, 210.0, Color(kc.r, kc.g, kc.b, 0.14), 6)
	var pulse := _deny_t / 0.6
	if pulse > 0.0:
		draw_rect(Rect2(TX, 420.0, TW, 540.0), Color(UiStyle.BAD.r, UiStyle.BAD.g, UiStyle.BAD.b, 0.22 * pulse))
	_padlock(c + Vector2(0.0, -30.0), 120.0, UiStyle.PAPER_DIM)
	UiStyle.text(self, "serif", Vector2(c.x, c.y + 104.0), "LOCKED", 44, UiStyle.PAPER, UiStyle.HALIGN_CENTER, TW - 40.0, 4, 2, Color(0.25, 0.12, 0.04))
	UiStyle.para(self, "ui", Rect2(TX + 20.0, c.y + 128.0, TW - 40.0, 70.0), _unlock_text(id), 28, UiStyle.GOLD, 1.35, 2, UiStyle.HALIGN_CENTER)
	UiStyle.para(self, "ui", Rect2(TX + 20.0, c.y + 206.0, TW - 40.0, 100.0), UiText.pick("The stats, the story and the moves of this hero stay hidden until you unlock the hero.", "解鎖此武將後即可查看能力、生平與招式。"), 22, UiStyle.PAPER_DIM, 1.4, 3, UiStyle.HALIGN_CENTER)
