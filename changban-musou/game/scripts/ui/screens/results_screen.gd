class_name ResultsScreen
extends UiScreen
## After the battle. Everything plays in a fixed order that depends only on t: title, quote, stat cells that count up, the objective
## checklist, the rank medal, gold, the hero's XP bar with each level reached, and the unlock cards. The first key or click skips to the end,
## the next one presses the focused button. ctx: {cfg, result, summary} (summary = Profile.apply_result output; any key may be missing).
## Emits go("continue") or go("retry").

const STATS := Rect2(96.0, 252.0, 640.0, 232.0)
const OBJ := Rect2(96.0, 500.0, 640.0, 276.0)
const MEDAL_C := Vector2(962.0, 446.0)
const REW := Rect2(1184.0, 252.0, 640.0, 524.0)
const STRIP := Rect2(96.0, 806.0, 1240.0, 184.0)
const BTN_C := Rect2(1380.0, 810.0, 428.0, 88.0)
const BTN_R := Rect2(1380.0, 912.0, 428.0, 72.0)
const CELL_P := 0.24
const OBJ_P := 0.1
const CARD_P := 0.4
const BURST := 0.8
const RANK_WORD := {"S": "Peerless", "A": "Brilliant", "B": "Steady", "C": "Narrow"}

var _cfg: Dictionary = {}
var _res: Dictionary = {}
var _sum: Dictionary = {}
var _camp: Dictionary = {}
var _hero_id := ""
var _hero: Dictionary = {}
var _win := true
var _rank := "C"
var _cells: Array = []
var _objs: Array = []
var _gold := 0
var _xp := 0
var _segs: Array = []
var _cards: Array = []
var _events: Array = []
var _fired: Dictionary = {}
var _t_cell := 0.9
var _t_obj := 2.6
var _t_rank := 3.6
var _t_gold := 4.6
var _t_xp := 5.6
var _t_unl := 6.0
var _t_end := 7.0

func on_open() -> void:
	_cfg = ctx.get("cfg", {})
	_res = ctx.get("result", {})
	_sum = ctx.get("summary", {})
	_win = bool(_res.get("victory", false))
	backdrop = "ink" if _win else "night"
	_camp = GameData.campaign(String(_cfg.get("campaign", "")))
	_hero_id = String(_cfg.get("hero", _sum.get("hero", "")))
	_hero = GameData.hero(_hero_id)
	_rank = String(_res.get("rank", "C"))
	if not ["S", "A", "B", "C"].has(_rank):
		_rank = "C"
	_gold = maxi(0, int(_sum.get("gold", _res.get("gold", 0))))
	_xp = maxi(0, int(_sum.get("xp", _res.get("xp", 0))))
	_make_cells()
	_make_objectives()
	_make_xp()
	_make_cards()
	_make_timeline()
	focus_id = "continue"

# ---------------------------------------------------------------- data

func _make_cells() -> void:
	var par: Dictionary = _camp.get("par", {})
	var tm := float(_res.get("time", 0.0))
	var kos := int(_res.get("kos", 0))
	_cells = [
		{"label": "Time", "kind": "time", "v": tm, "par": ("par " + UiText.time_text(float(par["time"]))) if par.has("time") else "", "good": _win and par.has("time") and tm > 0.0 and tm <= float(par["time"]), "new": bool(_sum.get("new_time", false))},
		{"label": "K.O.", "kind": "int", "v": float(kos), "par": ("par " + UiText.num(int(par["kos"]))) if par.has("kos") else "", "good": _win and par.has("kos") and kos >= int(par["kos"]), "new": bool(_sum.get("new_kos", false))},
		{"label": "Officers defeated", "kind": "int", "v": float(int(_res.get("officers", 0))), "par": "", "good": false, "new": false},
		{"label": "Best chain", "kind": "int", "v": float(int(_res.get("best_chain", 0))), "par": "", "good": false, "new": false},
		{"label": "Damage taken", "kind": "int", "v": float(int(_res.get("damage_taken", 0.0))), "par": "", "good": false, "new": false},
		{"label": "Objectives", "kind": "obj", "v": 0.0, "par": "", "good": false, "new": false},
	]

## Objective rows: main first, then bonus. done: the result says so; a missing entry counts as done only for a main objective of a won battle.
func _make_objectives() -> void:
	_objs = []
	var got: Dictionary = _res.get("objectives", {})
	var list: Array = _camp.get("objectives", [])
	for pass_i in 2:
		for o in list:
			if typeof(o) != TYPE_DICTIONARY:
				continue
			var od: Dictionary = o
			var main := bool(od.get("main", true))
			if main != (pass_i == 0):
				continue
			var id := String(od.get("id", ""))
			var is_done := bool(got[id]) if got.has(id) else (_win and main)
			var ot := UiText.pick(String(od.get("text", id)), String(od.get("text_cn", "")))
			_objs.append({"text": ot, "main": main, "done": is_done})
	var n_done := 0
	for e in _objs:
		if bool(e["done"]):
			n_done += 1
	(_cells[5] as Dictionary)["v"] = float(n_done)
	(_cells[5] as Dictionary)["total"] = _objs.size()

## The XP bar as segments of one or more levels. Each segment: {from, to, level, up}.
func _make_xp() -> void:
	_segs = []
	var lv_now := Profile.hero_level(_hero_id) if _hero_id != "" else 1
	var lv_from := int(_sum.get("level_from", lv_now))
	var lv_to := int(_sum.get("level_to", lv_from))
	lv_from = clampi(lv_from, 1, Profile.MAX_LEVEL)
	lv_to = clampi(lv_to, lv_from, Profile.MAX_LEVEL)
	var xp_now := Profile.hero_xp(_hero_id) if _hero_id != "" else 0
	var need_to := maxf(1.0, float(Profile.xp_for_next(lv_to)))
	var end_frac := clampf(float(xp_now) / need_to, 0.0, 1.0)
	if lv_to >= Profile.MAX_LEVEL:
		end_frac = 1.0
	var start_frac := end_frac
	if lv_to == lv_from:
		start_frac = clampf((float(xp_now) - float(_xp)) / need_to, 0.0, end_frac)
	else:
		var through := 0.0
		for l in range(lv_from, lv_to):
			through += float(Profile.xp_for_next(l))
		var before := through + float(xp_now) - float(_xp)
		start_frac = clampf(before / maxf(1.0, float(Profile.xp_for_next(lv_from))), 0.0, 1.0)
	for l in range(lv_from, lv_to + 1):
		var a := start_frac if l == lv_from else 0.0
		var b := end_frac if l == lv_to else 1.0
		_segs.append({"from": a, "to": b, "level": l, "up": l < lv_to})

func _make_cards() -> void:
	_cards = []
	for hid in _sum.get("unlocked_heroes", []):
		var hd := GameData.hero(String(hid))
		_cards.append({"kind": "hero", "id": String(hid), "data": hd, "tag": "NEW HERO"})
	for cid in _sum.get("unlocked_campaigns", []):
		_cards.append({"kind": "camp", "id": String(cid), "data": GameData.campaign(String(cid)), "tag": "NEW BATTLE"})
	for tier_rec in _sum.get("tiers", []):
		if typeof(tier_rec) != TYPE_DICTIONARY:
			continue
		var th := String((tier_rec as Dictionary).get("hero", ""))
		_cards.append({"kind": "tier", "id": th, "data": GameData.weapon(th), "tier": int((tier_rec as Dictionary).get("tier", 0)), "tag": "NEW WEAPON"})

# ---------------------------------------------------------------- timeline

func _seg_time(s: Dictionary) -> float:
	return 0.35 + 0.65 * (float(s["to"]) - float(s["from"]))

func _xp_total() -> float:
	var tt := 0.0
	for s in _segs:
		tt += _seg_time(s) + (BURST if bool(s["up"]) else 0.0)
	return tt

func _make_timeline() -> void:
	_events = []
	_fired = {}
	_t_cell = 0.9
	for i in _cells.size():
		var t0 := _t_cell + i * CELL_P
		_events.append([t0, "ui_result_tick"])
		for k in range(1, 4):
			_events.append([t0 + k * 0.09, "ui_result_tick"])
	_t_obj = _t_cell + _cells.size() * CELL_P + 0.3
	for i in _objs.size():
		_events.append([_t_obj + 0.1 + i * OBJ_P, "ui_result_tick"])
	_t_rank = _t_obj + _objs.size() * OBJ_P + 0.4
	_events.append([_t_rank + 0.3, "ui_rank_s" if _rank == "S" and _win else "ui_rank_reveal"])
	_t_gold = _t_rank + 1.0
	if _gold > 0:
		for k in 8:
			_events.append([_t_gold + k * 0.09, "ui_coin"])
	_t_xp = _t_gold + (1.0 if _gold > 0 else 0.2)
	var tx := _t_xp
	for s in _segs:
		tx += _seg_time(s)
		if bool(s["up"]):
			_events.append([tx, "ui_levelup"])
			tx += BURST
	_t_unl = tx + 0.3
	for i in _cards.size():
		_events.append([_t_unl + i * CARD_P, "ui_unlock"])
	_t_end = _t_unl + _cards.size() * CARD_P + 0.6
	if _cards.size() == 0:
		_t_end = tx + 0.5

func _skip() -> void:
	t = _t_end
	for i in _events.size():
		_fired[i] = true

func tick(_dt: float) -> void:
	for i in _events.size():
		if not _fired.has(i) and t >= float((_events[i] as Array)[0]):
			_fired[i] = true
			UiSound.play(String((_events[i] as Array)[1]))

## First press of any key, mouse button, or pad button only skips the show.
func _input(e: InputEvent) -> void:
	if active and t < _t_end and _is_press(e):
		UiNav.note_event(e)
		get_viewport().set_input_as_handled()
		_skip()
		return
	super._input(e)

func on_mouse(e: InputEvent, _pos: Vector2) -> bool:
	if t < _t_end and e is InputEventMouseButton and (e as InputEventMouseButton).pressed:
		_skip()
		return true
	return false

static func _is_press(e: InputEvent) -> bool:
	if e is InputEventKey:
		return (e as InputEventKey).pressed and not (e as InputEventKey).echo
	if e is InputEventMouseButton:
		return (e as InputEventMouseButton).pressed
	if e is InputEventJoypadButton:
		return (e as InputEventJoypadButton).pressed
	return false

func done() -> bool:
	return t >= _t_end

func _k(t0: float, dur: float) -> float:
	var k := clampf((t - t0) / maxf(0.01, dur), 0.0, 1.0)
	return 1.0 - pow(1.0 - k, 3.0)

# ---------------------------------------------------------------- items and input

func build() -> void:
	add_item("continue", BTN_C, true)
	add_item("retry", BTN_R, true)

func on_item(id: String, _it: UiItem) -> void:
	if t < _t_end:
		_skip()
		return
	UiSound.play("ui_confirm")
	if id == "retry":
		go.emit("retry", {})
	else:
		go.emit("continue", {})

func on_back() -> void:
	if t < _t_end:
		_skip()

# ---------------------------------------------------------------- drawing

func paint() -> void:
	var shake := Vector2.ZERO
	var st := t - (_t_rank + 0.3)
	if st > 0.0 and st < 0.4:
		shake = Vector2(sin(st * 90.0), cos(st * 70.0)) * 7.0 * (1.0 - st / 0.4)
	draw_set_transform(stage.position + shake, 0.0, Vector2.ONE)
	_title()
	_quote()
	_stats()
	_objectives()
	_medal()
	_rewards()
	_strip()
	_buttons()
	_hints()

func _accent() -> Color:
	return UiStyle.GOLD if _win else Color(0.95, 0.32, 0.24)

## A tapered brush stroke of light behind the title.
func _brush(c: Vector2, w: float, h: float, col: Color) -> void:
	var c0 := Color(col.r, col.g, col.b, 0.0)
	var pts := PackedVector2Array([c + Vector2(-w * 0.5, 0.0), c + Vector2(-w * 0.25, -h * 0.5), c + Vector2(w * 0.25, -h * 0.5), c + Vector2(w * 0.5, 0.0), c + Vector2(w * 0.25, h * 0.5), c + Vector2(-w * 0.25, h * 0.5)])
	draw_polygon(pts, PackedColorArray([c0, col, col, c0, col, col]))

func _title() -> void:
	var k := _k(0.0, 0.5)
	var col := _accent()
	var c := Vector2(960.0, 128.0)
	var word := "VICTORY" if _win else "DEFEAT"
	var cn := "勝利" if _win else "敗北"
	var pulse := 0.5 + 0.5 * sin(t * 2.2)
	_brush(c + Vector2(0.0, 8.0), 1500.0 * k, 86.0, Color(col.r, col.g, col.b, 0.10 + 0.04 * pulse))
	_brush(c + Vector2(0.0, 6.0), 1100.0 * k, 54.0, Color(col.r, col.g, col.b, 0.16 + 0.05 * pulse))
	UiStyle.glow(self, c + Vector2(0.0, 4.0), 360.0 * k, Color(col.r, col.g, col.b, 0.13 + 0.04 * pulse), 8)
	var sc := lerpf(1.7, 1.0, k)
	draw_set_transform(stage.position + c - c * sc, 0.0, Vector2(sc, sc))
	var fs := 112
	var w1 := UiStyle.text_w("serif", word, fs)
	var cjk := UiStyle.has_cjk()
	var w2 := UiStyle.text_w("title", cn, 96) if cjk else 0.0
	var x0 := c.x - (w1 + (40.0 + w2 if cjk else 0.0)) * 0.5
	var a := clampf(k * 1.5, 0.0, 1.0)
	UiStyle.text(self, "serif", Vector2(x0, c.y + 34.0), word, fs, UiStyle.with_a(col, a), UiStyle.HALIGN_LEFT, -1.0, 8, 4, Color(0.25, 0.1, 0.04) if _win else Color(0.25, 0.04, 0.03))
	if cjk:
		UiStyle.text(self, "title", Vector2(x0 + w1 + 40.0, c.y + 26.0), cn, 96, UiStyle.with_a(UiStyle.PAPER, 0.9 * a), UiStyle.HALIGN_LEFT, -1.0, 6)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)

func _quote() -> void:
	var k := _k(0.6, 0.5)
	if k <= 0.0:
		return
	var outro: Array = _camp.get("outro_win" if _win else "outro_lose", [])
	var outro_cn: Array = _camp.get("outro_win_cn" if _win else "outro_lose_cn", [])
	if outro.size() > 0:
		# The story of the ending: one line at a time, each for 4.2 s, with a short fade between them.
		var u := maxf(0.0, t - 0.6) / 4.2
		var idx := int(u) % outro.size()
		var f := u - floorf(u)
		var fa := minf(1.0, f / 0.1) * minf(1.0, (1.0 - f) / 0.1)
		var en_o := Director.fill_text(String(outro[idx]), _hero)
		var cn_o := Director.fill_text_cn(String(outro_cn[idx]), _hero) if idx < outro_cn.size() else ""
		var story := UiText.pick(en_o, cn_o)
		UiStyle.para(self, "ui", Rect2(200.0, 196.0, 1520.0, 44.0), story, 26, UiStyle.with_a(UiStyle.PAPER, 0.92 * k * fa), 1.3, 1, UiStyle.HALIGN_CENTER, 20)
		return
	var q_en := String(_hero.get("quote_win" if _win else "quote_defeat", ""))
	var q_cn := String(_hero.get("quote_win_cn" if _win else "quote_defeat_cn", ""))
	var q := UiText.pick(q_en if q_en != "" else ("Victory is ours." if _win else "We will return."), q_cn)
	var hn := UiText.hero_names(_hero)[0] if not _hero.is_empty() else ""
	var line := "\"" + q + "\""
	if hn != "":
		line += "   " + hn
	UiStyle.para(self, "ui", Rect2(260.0, 196.0, 1400.0, 40.0), line, 26, UiStyle.with_a(UiStyle.PAPER, 0.9 * k), 1.3, 1, UiStyle.HALIGN_CENTER, 20)

func _stats() -> void:
	UiStyle.panel(self, STATS, "Battle Record" + ("  戰績" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	var cw := (STATS.size.x - 64.0) * 0.5
	for i in _cells.size():
		var c: Dictionary = _cells[i]
		var t0 := _t_cell + i * CELL_P
		var k := _k(t0, 0.35)
		if t < t0:
			continue
		var col := i % 2
		var row := floori(i / 2.0)
		var x := STATS.position.x + 28.0 + col * (cw + 8.0)
		var y := STATS.position.y + 40.0 + row * 62.0
		var a := clampf((t - t0) / 0.15, 0.0, 1.0)
		if row > 0 and col == 0:
			UiStyle.rule(self, STATS.position.x + 24.0, STATS.end.x - 24.0, y - 6.0, UiStyle.with_a(UiStyle.BRONZE_MID, 0.6 * a), 1.0)
		UiStyle.text(self, "serif", Vector2(x, y + 18.0), String(c["label"]), 19, UiStyle.with_a(UiStyle.BRONZE_HI, a), UiStyle.HALIGN_LEFT, cw - 100.0)
		var v := float(c["v"]) * k
		var s := ""
		var kind := String(c["kind"])
		if kind == "time":
			s = UiText.time_text(v)
		elif kind == "obj":
			s = "%d / %d" % [int(float(c["v"])), int(c.get("total", 0))]
		else:
			s = UiText.num(int(round(v)))
		var vcol := UiStyle.PAPER
		if k >= 1.0 and bool(c["good"]):
			vcol = UiStyle.GOOD
		UiStyle.text(self, "ui_bold", Vector2(x, y + 50.0), s, 32, UiStyle.with_a(vcol, a), UiStyle.HALIGN_LEFT, cw - 120.0)
		if String(c["par"]) != "":
			UiStyle.text(self, "ui", Vector2(x + cw, y + 50.0), String(c["par"]), 18, UiStyle.with_a(UiStyle.PAPER_FAINT, a), UiStyle.HALIGN_RIGHT, 110.0)
		if bool(c["new"]) and k >= 1.0:
			_pill(Vector2(x + cw, y + 0.0), "NEW BEST", true)

## A small gold tag. p is the right edge, top. Returns nothing.
func _pill(p: Vector2, s: String, right: bool) -> void:
	var w := UiStyle.text_w("ui_bold", s, 18) + 22.0
	var r := Rect2(p.x - (w if right else 0.0), p.y, w, 24.0)
	draw_rect(r, Color(0.45, 0.28, 0.06, 0.95))
	draw_rect(r, UiStyle.GOLD, false, 1.5)
	UiStyle.text(self, "ui_bold", Vector2(r.get_center().x, r.position.y + 18.0), s, 18, UiStyle.GOLD, UiStyle.HALIGN_CENTER)

func _objectives() -> void:
	UiStyle.panel(self, OBJ, "Objectives" + ("  目標" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	if t < _t_obj:
		return
	if _objs.size() == 0:
		UiStyle.text(self, "ui", Vector2(OBJ.position.x + 28.0, OBJ.position.y + 70.0), "Defeat the enemy.", 22, UiStyle.PAPER_DIM)
		return
	var x := OBJ.position.x + 26.0
	var w := OBJ.size.x - 52.0
	var fs := 21
	var pitch := 26.0
	while fs > 18 and _objs.size() * (fs + 6.0) > OBJ.size.y - 56.0:
		fs -= 1
	pitch = minf(32.0, (OBJ.size.y - 54.0) / maxf(1.0, _objs.size()))
	for i in _objs.size():
		var t0 := _t_obj + 0.1 + i * OBJ_P
		if t < t0:
			break
		var a := clampf((t - t0) / 0.2, 0.0, 1.0)
		var e: Dictionary = _objs[i]
		var y := OBJ.position.y + 40.0 + i * pitch
		var ok := bool(e["done"])
		var c := Vector2(x + 12.0, y + pitch * 0.5 - 1.0)
		var col := UiStyle.GOOD if ok else UiStyle.BAD
		draw_circle(c, 10.0, Color(0.06, 0.04, 0.03, a))
		draw_arc(c, 10.0, 0.0, TAU, 20, UiStyle.with_a(col, a), 2.0, true)
		if ok:
			draw_polyline(PackedVector2Array([c + Vector2(-4.5, 0.5), c + Vector2(-1.5, 3.5), c + Vector2(5.0, -3.5)]), UiStyle.with_a(col, a), 2.6)
		else:
			draw_line(c + Vector2(-4, -4), c + Vector2(4, 4), UiStyle.with_a(col, a), 2.4)
			draw_line(c + Vector2(4, -4), c + Vector2(-4, 4), UiStyle.with_a(col, a), 2.4)
		var tcol := UiStyle.PAPER if bool(e["main"]) else UiStyle.PAPER_DIM
		if not ok:
			tcol = UiStyle.PAPER_FAINT
		var label := String(e["text"]) + ("" if bool(e["main"]) else "  (bonus)")
		UiStyle.text(self, "ui", Vector2(x + 34.0, y + pitch * 0.5 + 6.0), label, fs, UiStyle.with_a(tcol, a), UiStyle.HALIGN_LEFT, w - 34.0)

func _medal() -> void:
	var c := MEDAL_C
	var k := _k(_t_rank, 0.35)
	if t >= _t_rank - 0.2:
		UiStyle.text(self, "serif", Vector2(c.x, c.y - 150.0), "RANK" if _win else "RESULT", 24, UiStyle.with_a(UiStyle.BRONZE_HI, clampf((t - _t_rank + 0.2) / 0.3, 0.0, 1.0)), UiStyle.HALIGN_CENTER, -1.0, 3)
	if t < _t_rank:
		draw_arc(c, 118.0, 0.0, TAU, 64, Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.35), 2.0, true)
		return
	var r := 118.0 * (1.0 + 2.2 * (1.0 - k))
	var hit := t - (_t_rank + 0.3)
	if hit > 0.0 and hit < 0.7:
		var q := hit / 0.7
		draw_arc(c, 118.0 + 260.0 * q, 0.0, TAU, 64, Color(_accent().r, _accent().g, _accent().b, 0.55 * (1.0 - q)), 6.0 * (1.0 - q) + 1.0, true)
		draw_arc(c, 118.0 + 150.0 * q, 0.0, TAU, 64, Color(1.0, 0.95, 0.8, 0.45 * (1.0 - q)), 3.0, true)
	if _win:
		UiStyle.medal(self, c, r, _rank, t)
		var word := String(RANK_WORD.get(_rank, ""))
		UiStyle.text(self, "serif", Vector2(c.x, c.y + 176.0), word, 34, UiStyle.with_a(UiStyle.rank_color(_rank), k), UiStyle.HALIGN_CENTER, 320.0, 4, 2, Color(0.25, 0.12, 0.04))
		var py := c.y + 196.0
		if bool(_sum.get("first_clear", false)) and k >= 1.0:
			_pill(Vector2(c.x - 6.0, py), "FIRST CLEAR", true)
		if bool(_sum.get("new_rank", false)) and k >= 1.0:
			_pill(Vector2(c.x + 6.0, py), "NEW BEST RANK", false)
	else:
		UiStyle.seal(self, c, 200.0 * (r / 118.0) * 0.8, "敗" if UiStyle.has_cjk() else "X", Color(0.40, 0.06, 0.04))
		UiStyle.text(self, "serif", Vector2(c.x, c.y + 176.0), "Defeated", 34, UiStyle.with_a(Color(0.95, 0.5, 0.42), k), UiStyle.HALIGN_CENTER, 320.0, 4, 2, Color(0.25, 0.04, 0.03))

func _rewards() -> void:
	UiStyle.panel(self, REW, "Rewards" + ("  獎賞" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	var x := REW.position.x + 32.0
	var w := REW.size.x - 64.0
	# Gold.
	var gk := _k(_t_gold, 0.8)
	var gy := REW.position.y + 50.0
	if t >= _t_gold - 0.1:
		var cc := Vector2(x + 36.0, gy + 40.0)
		draw_circle(cc + Vector2(2, 3), 34.0, Color(0, 0, 0, 0.4))
		draw_circle(cc, 34.0, Color(0.18, 0.1, 0.03))
		draw_circle(cc, 31.0, UiStyle.GOLD)
		draw_circle(cc, 22.0, Color(0.80, 0.56, 0.18))
		draw_circle(cc, 18.5, Color(0.96, 0.78, 0.38))
		draw_rect(Rect2(cc.x - 5.0, cc.y - 10.0, 10.0, 20.0), Color(0.55, 0.36, 0.1))
		UiStyle.text(self, "ui_bold", Vector2(x + 90.0, gy + 62.0), "+" + UiText.num(int(round(float(_gold) * gk))), 64, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 290.0, 3)
		UiStyle.text(self, "ui", Vector2(x + w, gy + 26.0), "Gold in the purse", 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 250.0)
		UiStyle.text(self, "ui_bold", Vector2(x + w, gy + 62.0), UiText.num(Profile.gold()), 32, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 250.0)
	if t < _t_gold - 0.1:
		return
	UiStyle.divider(self, x, x + w, gy + 104.0)
	_xp_block(x, gy + 128.0, w)
	_tier_rows(x, REW.end.y - 100.0, w)

## The hero line: portrait, name, level, and the XP bar that fills level after level.
func _xp_block(x: float, y: float, w: float) -> void:
	if _hero.is_empty():
		UiStyle.text(self, "ui", Vector2(x, y + 40.0), "No hero in this battle.", 22, UiStyle.PAPER_DIM)
		return
	var pr := Rect2(x, y, 132.0, 132.0)
	UiPortrait.draw(self, pr, _hero_id, _hero)
	draw_rect(pr, UiStyle.BRONZE_HI, false, 2.0)
	var bx := x + 156.0
	var bw := w - 156.0
	var hn := UiText.hero_names(_hero)
	UiStyle.text(self, "serif", Vector2(bx, y + 30.0), hn[0], 30, UiStyle.GOLD, UiStyle.HALIGN_LEFT, bw - 20.0, 2)
	if hn[1] != "":
		UiStyle.text(self, "title", Vector2(bx + minf(UiStyle.text_w("serif", hn[0], 30), bw - 20.0) + 14.0, y + 28.0), hn[1], 26, UiStyle.PAPER_DIM)
	# Where is the bar at local time tx?
	var tx := t - _t_xp
	var level := int(_segs[0]["level"]) if _segs.size() > 0 else Profile.hero_level(_hero_id)
	var frac := 0.0
	var burst := -1.0
	var burst_level := 0
	if _segs.size() > 0:
		frac = float(_segs[0]["from"])
	if tx >= 0.0:
		var acc := 0.0
		for sg in _segs:
			var d := _seg_time(sg)
			level = int(sg["level"])
			if tx < acc + d:
				frac = lerpf(float(sg["from"]), float(sg["to"]), (tx - acc) / d)
				break
			frac = float(sg["to"])
			acc += d
			if bool(sg["up"]):
				if tx < acc + BURST:
					burst = (tx - acc) / BURST
					burst_level = level + 1
					level += 1
					frac = 1.0 if burst < 0.35 else 0.0
					break
				level += 1
				frac = 0.0
				acc += BURST
	var maxed := level >= Profile.MAX_LEVEL
	var br := Rect2(bx, y + 78.0, bw - 4.0, 26.0)
	UiStyle.bar(self, br, 1.0 if maxed else frac, Color(0.55, 0.95, 0.65), Color(0.15, 0.55, 0.3))
	UiStyle.text(self, "ui_bold", Vector2(bx, y + 68.0), "Lv %d" % level, 26, UiStyle.JADE, UiStyle.HALIGN_LEFT, 120.0)
	UiStyle.text(self, "ui", Vector2(bx + bw - 4.0, y + 68.0), ("+" + UiText.num(_xp) + " XP") if not maxed else "MAX LEVEL", 22, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 200.0)
	var need := Profile.xp_for_next(level)
	if not maxed and need > 0:
		UiStyle.text(self, "ui", Vector2(bx + bw - 4.0, y + 132.0), "%s / %s to the next level" % [UiText.num(int(round(frac * need))), UiText.num(need)], 19, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, bw)
	var lv_from := int(_sum.get("level_from", level))
	var lv_to := int(_sum.get("level_to", level))
	if lv_to > lv_from and t >= _t_xp:
		UiStyle.text(self, "ui", Vector2(bx, y + 132.0), "Level %d  >  %d" % [lv_from, lv_to], 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 200.0)
	if burst >= 0.0:
		_level_burst(Vector2(bx + bw * 0.4, y + 196.0), burst, burst_level)

## "LEVEL UP" with rays and the new level number. k runs 0..1.
func _level_burst(c: Vector2, k: float, lv: int) -> void:
	var a := 1.0 - maxf(0.0, (k - 0.7) / 0.3)
	for i in 14:
		var ang := i * TAU / 14.0 + k * 0.6
		var r0 := 34.0 + 20.0 * k
		var r1 := 70.0 + 120.0 * k
		draw_line(c + Vector2(cos(ang), sin(ang)) * r0, c + Vector2(cos(ang), sin(ang)) * r1, Color(1.0, 0.88, 0.45, 0.55 * a), 4.0 * (1.0 - k) + 1.0)
	UiStyle.glow(self, c, 120.0 * (0.5 + k), Color(1.0, 0.8, 0.3, 0.30 * a), 6)
	var sc := lerpf(1.5, 1.0, minf(1.0, k * 4.0))
	draw_set_transform(stage.position + c - c * sc, 0.0, Vector2(sc, sc))
	UiStyle.text(self, "serif", Vector2(c.x - 46.0, c.y + 10.0), "LEVEL UP", 42, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_CENTER, -1.0, 5, 3, Color(0.3, 0.14, 0.04))
	UiStyle.text(self, "serif", Vector2(c.x + 110.0, c.y + 14.0), str(lv), 54, UiStyle.with_a(Color(1.0, 0.97, 0.8), a), UiStyle.HALIGN_CENTER, -1.0, 5, 3, Color(0.3, 0.14, 0.04))
	draw_set_transform(stage.position, 0.0, Vector2.ONE)

func _tier_rows(x: float, y: float, w: float) -> void:
	var tiers: Array = _sum.get("tiers", [])
	var base := _t_unl
	for i in tiers.size():
		if i >= 2:
			break
		var td: Dictionary = tiers[i]
		var th := String(td.get("hero", ""))
		var wd := GameData.weapon(th)
		var tiers_w: Array = wd.get("tiers", [])
		var ti := clampi(int(td.get("tier", 0)), 0, maxi(0, tiers_w.size() - 1))
		var nm := String((tiers_w[ti] as Dictionary).get("name", "Weapon")) if tiers_w.size() > 0 else "Weapon"
		var k := _k(base + i * CARD_P, 0.4)
		if k <= 0.0:
			continue
		var yy := y + i * 38.0
		UiStyle.text(self, "serif", Vector2(x, yy + 22.0), "Weapon found", 19, UiStyle.with_a(UiStyle.BRONZE_HI, k))
		UiStyle.text(self, "ui", Vector2(x + 170.0, yy + 22.0), nm, 22, UiStyle.with_a(UiStyle.PAPER, k), UiStyle.HALIGN_LEFT, w - 170.0)

func _strip() -> void:
	if _cards.size() == 0:
		var tip_i := int(_camp.get("order", 0)) + (3 if _win else 0)
		UiStyle.panel(self, STRIP, "Tip", UiStyle.BRONZE_MID, 0.8)
		UiStyle.para(self, "ui", Rect2(STRIP.position.x + 30.0, STRIP.position.y + 34.0, STRIP.size.x - 60.0, STRIP.size.y - 50.0), UiText.tip(tip_i), 24, UiStyle.PAPER_DIM, 1.4, 3, UiStyle.HALIGN_LEFT, 20)
		return
	UiStyle.panel(self, STRIP, "Unlocked" + ("  解鎖" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_HI, 0.9)
	var n := _cards.size()
	var cw := minf(300.0, (STRIP.size.x - 48.0 - (n - 1) * 12.0) / n)
	for i in n:
		var k := _k(_t_unl + i * CARD_P, 0.4)
		if k <= 0.0:
			continue
		var r := Rect2(STRIP.position.x + 24.0 + i * (cw + 12.0), STRIP.position.y + 30.0, cw, STRIP.size.y - 46.0)
		var c := r.get_center()
		var sc := lerpf(0.6, 1.0, k)
		draw_set_transform(stage.position + c - c * sc, 0.0, Vector2(sc, sc))
		_card(r, _cards[i], k)
		draw_set_transform(stage.position, 0.0, Vector2.ONE)

func _card(r: Rect2, cd: Dictionary, k: float) -> void:
	draw_rect(r, Color(0.16, 0.08, 0.05, 0.95 * k))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI, k), false, 2.0)
	UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y * 0.5, 0.0, Color(1, 0.85, 0.5, 0.14 * k), Color(1, 0.85, 0.5, 0.0))
	var kind := String(cd["kind"])
	var side := r.size.y - 50.0
	var pr := Rect2(r.position.x + 10.0, r.position.y + 38.0, side, side)
	var tx := pr.end.x + 12.0
	var tw := r.end.x - tx - 10.0
	var data: Dictionary = cd["data"]
	var nm := ""
	var cn := ""
	if kind == "hero":
		UiPortrait.draw(self, pr, String(cd["id"]), data)
		var hn := UiText.hero_names(data)
		nm = hn[0]
		cn = hn[1]
	elif kind == "camp":
		UiStyle.seal(self, pr.get_center(), side * 0.8, UiStyle.kingdom_cn(String(data.get("kingdom", ""))), UiStyle.kingdom_color(String(data.get("kingdom", ""))).darkened(0.35))
		var cnn := UiText.names(String(data.get("title", String(cd["id"]))), String(data.get("title_cn", "")))
		nm = cnn[0]
		cn = cnn[1]
	else:
		var tiers: Array = data.get("tiers", [])
		var ti := clampi(int(cd.get("tier", 0)), 0, maxi(0, tiers.size() - 1))
		UiStyle.seal(self, pr.get_center(), side * 0.8, "器" if UiStyle.has_cjk() else "W", Color(0.35, 0.22, 0.06))
		nm = String((tiers[ti] as Dictionary).get("name", "Weapon")) if tiers.size() > 0 else "Weapon"
		cn = UiText.hero_names(GameData.hero(String(cd["id"])))[0]
	var tag := String(cd["tag"])
	UiStyle.text(self, "ui_bold", Vector2(r.position.x + 12.0, r.position.y + 27.0), tag, 18, UiStyle.with_a(UiStyle.GOLD, k), UiStyle.HALIGN_LEFT, r.size.x - 24.0)
	UiStyle.para(self, "serif", Rect2(tx, pr.position.y - 2.0, tw, 56.0), nm, 22, UiStyle.with_a(UiStyle.PAPER, k), 1.12, 2, UiStyle.HALIGN_LEFT, 18)
	if cn != "":
		UiStyle.text(self, "title", Vector2(tx, pr.end.y - 4.0), cn, 22, UiStyle.with_a(UiStyle.PAPER_DIM, k), UiStyle.HALIGN_LEFT, tw)

func _buttons() -> void:
	var k := _k(_t_end - 0.4, 0.4)
	var c := item_by_id("continue")
	var r := item_by_id("retry")
	var a := 0.35 + 0.65 * k
	if c != null:
		draw_button(c, "Continue", "繼續", 34)
	if r != null:
		draw_button(r, "Retry", "再戰", 30)
	if k < 1.0:
		draw_rect(Rect2(BTN_C.position - Vector2(24, 12), Vector2(BTN_C.size.x + 48.0, BTN_R.end.y - BTN_C.position.y + 36.0)), Color(0.02, 0.012, 0.01, 0.55 * (1.0 - a)))

func _hints() -> void:
	if t < _t_end:
		var p := 0.5 + 0.5 * sin(t * 5.0)
		UiStyle.text(self, "ui", Vector2(96.0, 1036.0), "Press any key to skip", 22, UiStyle.with_a(UiStyle.PAPER_DIM, 0.5 + 0.5 * p), UiStyle.HALIGN_LEFT)
	else:
		footer([[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Press"]])
