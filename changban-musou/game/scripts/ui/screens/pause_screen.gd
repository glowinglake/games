class_name PauseScreen
extends UiScreen
## Pause menu over the battle. Left: Resume, Restart, Settings, Quit to Menu. Center: the move list of the hero. Right: battle info,
## objectives, and time left. ctx: {cfg: Dictionary, hud: Director.hud_state(), hero: Dictionary}. Every key may be missing.
## Emits go("resume"), go("restart"), go("settings"), go("quit"). Restart and Quit ask first. Back = resume.

const BTN_X := 96.0
const BTN_W := 400.0
const BTN_H := 84.0
const BTN_Y := 250.0
const BTN_PITCH := 104.0
const MOVES := Rect2(536.0, 250.0, 820.0, 736.0)
const INFO := Rect2(1396.0, 250.0, 428.0, 190.0)
const OBJ := Rect2(1396.0, 470.0, 428.0, 516.0)

const IDS: Array[String] = ["resume", "restart", "settings", "quit"]
const LABELS: Array[String] = ["Resume", "Restart", "Settings", "Quit to Menu"]
const LABELS_CN: Array[String] = ["繼續", "重來", "設定", "回主選單"]

const GROUPS: Array[Dictionary] = [
	{"name": "Light", "cn": "輕擊", "col": 0, "ids": ["L1", "L2", "L3", "L4", "L5", "L6"]},
	{"name": "Air and dodge", "cn": "空中與閃避", "col": 0, "ids": ["JL", "JH", "DA"]},
	{"name": "Heavy", "cn": "重擊", "col": 1, "ids": ["H1", "H2", "H3", "H4", "H5", "H6"]},
	{"name": "Musou", "cn": "無雙", "col": 1, "ids": ["MU", "MF"]},
]

var cfg: Dictionary = {}
var hud: Dictionary = {}
var hero: Dictionary = {}

var _objs: Array[Dictionary] = []

func on_open() -> void:
	backdrop = "dim"
	cfg = _ctx_dict("cfg")
	hud = _ctx_dict("hud")
	hero = _ctx_dict("hero")
	if ctx.get("hero") is String:
		hero = GameData.hero(String(ctx["hero"]))
	_objs = _objectives()
	UiSound.play("ui_pause")

## A dictionary of ctx, or an empty one when the key is missing or has another type.
func _ctx_dict(key: String) -> Dictionary:
	var v: Variant = ctx.get(key, {})
	if v is Dictionary:
		return v
	return {}

func build() -> void:
	for i in IDS.size():
		add_item(IDS[i], Rect2(BTN_X, BTN_Y + i * BTN_PITCH, BTN_W, BTN_H))

func on_item(id: String, _it: UiItem) -> void:
	if id == "resume":
		_resume()
	elif id == "restart":
		show_modal("restart", "Restart the battle?", "Your progress in this battle is lost.", "Restart", "Stay")
	elif id == "settings":
		UiSound.play("ui_confirm")
		go.emit("settings", {})
	elif id == "quit":
		show_modal("quit", "Leave the battle?", "Your progress in this battle is lost.", "Leave", "Stay")

func on_modal(id: String, yes: bool) -> void:
	if not yes:
		return
	if id == "restart":
		go.emit("restart", {})
	elif id == "quit":
		go.emit("quit", {})

func on_back() -> void:
	_resume()

func _resume() -> void:
	UiSound.play("ui_resume")
	go.emit("resume", {})

# ---------------------------------------------------------------- data

## Objectives from the hud, main objectives first. A missing or wrong key gives an empty list.
func _objectives() -> Array[Dictionary]:
	var main: Array[Dictionary] = []
	var side: Array[Dictionary] = []
	var raw: Variant = hud.get("objectives", [])
	if raw is Array:
		for o in raw:
			if o is Dictionary:
				var d: Dictionary = o
				if bool(d.get("main", true)):
					main.append(d)
				else:
					side.append(d)
	main.append_array(side)
	return main

func _time_left() -> float:
	var v: Variant = hud.get("time_left", -1.0)
	return float(v) if (v is float or v is int) else -1.0

func _focus_now() -> String:
	return _modal_prev_focus if modal_open() else focus_id

## A small number from the campaign id and the hero id, so that the tip stays the same while the menu is open.
func _tip_index() -> int:
	var s := "%s%s" % [String(cfg.get("campaign", "")), String(hero.get("id", ""))]
	var n := 7
	for i in s.length():
		n = (n * 31 + s.unicode_at(i)) % 10007
	return n

# ---------------------------------------------------------------- painting

func paint() -> void:
	var camp := _campaign()
	var title := _campaign_title(camp)
	screen_header("Paused", "暫停", title[0] if title[0] != "" else "")
	var fid := _focus_now()
	for i in IDS.size():
		var r := Rect2(BTN_X, BTN_Y + i * BTN_PITCH, BTN_W, BTN_H)
		var cn := LABELS_CN[i] if UiStyle.has_cjk() else ""
		UiStyle.button(self, r, LABELS[i], "focus" if IDS[i] == fid else "normal", t, cn, 32)
	_paint_tip()
	_paint_moves()
	_paint_info(camp, title)
	_paint_objectives()
	footer([[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Select"], [UiNav.glyph("back"), "Resume"]])

func _campaign() -> Dictionary:
	var id := String(cfg.get("campaign", ""))
	if id == "":
		return {}
	return GameData.campaign(id)

## [title text, chinese title] of the battle. Free battle and unknown campaigns have a plain fallback.
func _campaign_title(camp: Dictionary) -> PackedStringArray:
	if camp.is_empty():
		var id := String(cfg.get("campaign", ""))
		if id == "":
			return PackedStringArray(["", ""])
		return PackedStringArray([id.replace("_", " ").capitalize(), ""])
	var n := UiText.names(String(camp.get("title", "?")), String(camp.get("title_cn", "")))
	var cn := n[1] if n.size() > 1 else ""
	return PackedStringArray([n[0], cn])

func _paint_tip() -> void:
	var tip := UiText.tip(_tip_index())
	var h := minf(UiStyle.para_h("ui", tip, 22, BTN_W - 48.0, 1.4) + 62.0, 986.0 - (BTN_Y + 4 * BTN_PITCH + 24.0))
	if h < 110.0:
		return
	var r := Rect2(BTN_X, 986.0 - h, BTN_W, h)
	UiStyle.panel(self, r, "Tip", UiStyle.BRONZE_MID, 0.8)
	UiStyle.para(self, "ui", Rect2(r.position.x + 24.0, r.position.y + 32.0, r.size.x - 48.0, r.size.y - 44.0), tip, 22, UiStyle.PAPER_DIM, 1.4)

# ---- moves

func _move_ids() -> Dictionary:
	var out := {}
	var mv: Variant = hero.get("moves", {})
	if mv is Dictionary:
		out = mv
	return out

func _paint_moves() -> void:
	var p := MOVES
	UiStyle.panel(self, p, "Moves", UiStyle.BRONZE_MID, 0.9)
	var strip := Rect2(p.position.x + 28.0, p.position.y + 26.0, p.size.x - 56.0, 118.0)
	_paint_hero_strip(strip)
	UiStyle.rule(self, p.position.x + 28.0, p.end.x - 28.0, strip.end.y + 12.0, UiStyle.BRONZE_HI, 1.2)
	var moves := _move_ids()
	var top := strip.end.y + 24.0
	var bottom := p.end.y - 24.0
	var gap := 28.0
	var cw := (p.size.x - 56.0 - gap) * 0.5
	# Collect the groups per column, then pick the row pitch that fits the longer column.
	var cols: Array = [[], []]
	var need: Array[float] = [0.0, 0.0]
	var rows_total: Array[int] = [0, 0]
	for g in GROUPS:
		var ids: Array[String] = []
		for id in g["ids"]:
			if moves.has(id) and moves[id] is Dictionary:
				ids.append(String(id))
		if ids.is_empty():
			continue
		var c := int(g["col"])
		(cols[c] as Array).append({"name": g["name"], "cn": g["cn"], "ids": ids})
		rows_total[c] += ids.size()
		need[c] += 42.0 + (16.0 if rows_total[c] > ids.size() else 0.0)
	if rows_total[0] + rows_total[1] == 0:
		UiStyle.text(self, "ui", Vector2(p.get_center().x, (top + bottom) * 0.5), "No move list for this hero.", 26, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, p.size.x - 80.0)
		return
	var pitch := 58.0
	for c in 2:
		if rows_total[c] > 0:
			pitch = minf(pitch, (bottom - top - need[c]) / float(rows_total[c]))
	pitch = clampf(pitch, 44.0, 58.0)
	for c in 2:
		var x := p.position.x + 28.0 + c * (cw + gap)
		var y := top
		var first := true
		for g in (cols[c] as Array):
			if not first:
				y += 16.0
			first = false
			_paint_group_header(Vector2(x, y), cw, String(g["name"]), String(g["cn"]))
			y += 42.0
			for id in (g["ids"] as Array):
				_paint_move(Rect2(x, y, cw, pitch), String(id), moves[id] as Dictionary)
				y += pitch

func _paint_hero_strip(r: Rect2) -> void:
	var hid := String(hero.get("id", ""))
	var pr := Rect2(r.position.x, r.position.y, r.size.y, r.size.y)
	UiPortrait.draw(self, pr, hid, hero)
	draw_rect(pr, UiStyle.BRONZE_HI, false, 2.0)
	var x := pr.end.x + 26.0
	var w := r.end.x - x - (108.0 if int(cfg.get("level", 0)) > 0 else 0.0)
	if hero.is_empty():
		UiStyle.text(self, "serif", Vector2(x, r.position.y + 58.0), "No hero", 36, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, w)
		return
	var nm := UiText.hero_names(hero)
	UiStyle.text(self, "serif", Vector2(x, r.position.y + 44.0), nm[0], 40, UiStyle.GOLD, UiStyle.HALIGN_LEFT, w - 8.0, 4, 2, Color(0.3, 0.15, 0.05))
	var line2 := ""
	if nm.size() > 1 and nm[1] != "":
		var nw := minf(UiStyle.text_w("serif", nm[0], 40), w - 8.0)
		UiStyle.text(self, "title", Vector2(x + nw + 18.0, r.position.y + 42.0), nm[1], 34, UiStyle.with_a(UiStyle.PAPER, 0.85), UiStyle.HALIGN_LEFT, maxf(60.0, w - nw - 30.0), 3)
	var title := String(hero.get("title", ""))
	var courtesy := String(hero.get("courtesy", ""))
	if courtesy != "":
		line2 = courtesy if title == "" else "%s  -  %s" % [courtesy, title]
	else:
		line2 = title
	UiStyle.text(self, "ui", Vector2(x, r.position.y + 82.0), line2, 23, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, w)
	var lv := int(cfg.get("level", 0))
	if lv > 0:
		var b := Rect2(r.end.x - 92.0, r.position.y + 14.0, 92.0, 88.0)
		draw_rect(b, Color(0.02, 0.014, 0.012, 0.95))
		draw_rect(b, UiStyle.with_a(UiStyle.BRONZE_MID, 0.9), false, 1.5)
		UiStyle.text(self, "ui_bold", Vector2(b.get_center().x, b.position.y + 26.0), "LEVEL", 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, b.size.x - 8.0)
		UiStyle.text(self, "serif", Vector2(b.get_center().x, b.position.y + 72.0), str(lv), 46, UiStyle.GOLD, UiStyle.HALIGN_CENTER, b.size.x - 10.0, 3)
	var kg := String(hero.get("kingdom", ""))
	if kg != "":
		UiStyle.text(self, "ui_bold", Vector2(x, r.position.y + 118.0), UiText.kingdom_line(kg), 24, UiStyle.kingdom_color(kg), UiStyle.HALIGN_LEFT, w)

func _paint_group_header(p: Vector2, w: float, label: String, cn: String) -> void:
	UiStyle.text(self, "serif", Vector2(p.x + 2.0, p.y + 22.0), label.to_upper(), 24, UiStyle.GOLD, UiStyle.HALIGN_LEFT, w * 0.7, 2)
	var c := _cn_text(cn)
	if c != "":
		var nw := minf(UiStyle.text_w("serif", label.to_upper(), 24), w * 0.7)
		UiStyle.text(self, "title", Vector2(p.x + nw + 16.0, p.y + 21.0), c, 22, UiStyle.with_a(UiStyle.PAPER_DIM, 0.8), UiStyle.HALIGN_LEFT, w - nw - 20.0)
	UiStyle.rule(self, p.x, p.x + w, p.y + 31.0, UiStyle.BRONZE_MID, 1.0)

func _cn_text(s: String) -> String:
	return s if UiStyle.has_cjk() else ""

func _paint_move(r: Rect2, id: String, mv: Dictionary) -> void:
	var tag := Rect2(r.position.x, r.position.y + (r.size.y - 36.0) * 0.5, 52.0, 36.0)
	draw_rect(tag, Color(0.02, 0.014, 0.012, 0.95))
	draw_rect(tag, UiStyle.with_a(UiStyle.BRONZE_MID, 0.9), false, 1.5)
	UiStyle.text(self, "ui_bold", Vector2(tag.get_center().x, tag.get_center().y + 7.0), id, 20, UiStyle.GOLD, UiStyle.HALIGN_CENTER, tag.size.x - 6.0)
	var x := tag.end.x + 16.0
	var w := r.end.x - x
	var mname := String(mv.get("name", ""))
	var keys := UiText.move_keys(id)
	if mname == "":
		mname = id
	var two := r.size.y >= 50.0
	if two:
		UiStyle.text(self, "ui", Vector2(x, r.position.y + r.size.y * 0.5 - 4.0), mname, 23, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w)
		UiStyle.text(self, "ui_bold", Vector2(x, r.position.y + r.size.y * 0.5 + 21.0), keys, 20, UiStyle.with_a(UiStyle.GOLD, 0.9), UiStyle.HALIGN_LEFT, w)
	else:
		UiStyle.text(self, "ui", Vector2(x, r.position.y + r.size.y * 0.5 - 2.0), mname, 22, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w)
		UiStyle.text(self, "ui_bold", Vector2(x, r.position.y + r.size.y * 0.5 + 18.0), keys, 19, UiStyle.with_a(UiStyle.GOLD, 0.9), UiStyle.HALIGN_LEFT, w)

# ---- info and objectives

func _paint_info(camp: Dictionary, title: PackedStringArray) -> void:
	var p := INFO
	UiStyle.panel(self, p, "Battle", UiStyle.BRONZE_MID, 0.9)
	var x := p.position.x + 28.0
	var w := p.size.x - 56.0
	var y := p.position.y + 40.0
	var bname := title[0]
	if bname == "":
		bname = "Free battle" if String(cfg.get("mode", "")) == "free" else "Battle"
	var used := UiStyle.para(self, "serif", Rect2(x, y, w, 68.0), bname, 26, UiStyle.GOLD, 1.3, 2)
	y += maxf(1.0, float(used)) * 35.0 + 2.0
	if title[1] != "":
		UiStyle.text(self, "title", Vector2(x, y + 22.0), title[1], 26, UiStyle.with_a(UiStyle.PAPER, 0.8), UiStyle.HALIGN_LEFT, w)
		y += 34.0
	var sub := ""
	var yr := UiText.year_text(int(camp.get("year", 0)))
	var place := String(camp.get("place", ""))
	if yr != "" and place != "":
		sub = "%s  -  %s" % [yr, place]
	else:
		sub = yr if yr != "" else place
	if sub != "" and y < p.end.y - 72.0:
		UiStyle.text(self, "ui", Vector2(x, y + 20.0), sub, 21, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, w)
	var d := String(cfg.get("difficulty", "normal"))
	var dy := p.end.y - 26.0
	UiStyle.text(self, "ui", Vector2(x, dy), "Difficulty", 22, UiStyle.PAPER_FAINT)
	var sw := UiStyle.stars_w(4, 8.0)
	UiStyle.stars(self, p.end.x - 28.0 - sw, dy - 8.0, UiText.difficulty_stars(d), 4, 8.0)
	UiStyle.text(self, "ui_bold", Vector2(p.end.x - 28.0 - sw - 14.0, dy), UiText.difficulty_name(d), 24, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 160.0)

func _paint_objectives() -> void:
	var p := OBJ
	UiStyle.panel(self, p, "Objectives", UiStyle.BRONZE_MID, 0.9)
	var tl := _time_left()
	var foot := 78.0 if tl >= 0.0 else 16.0
	var x := p.position.x + 28.0
	var w := p.size.x - 56.0
	var top := p.position.y + 34.0
	var avail := p.size.y - 34.0 - foot - 6.0
	if _objs.is_empty():
		UiStyle.text(self, "ui", Vector2(p.get_center().x, top + 60.0), "No objectives yet.", 24, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, w)
	else:
		var fs := 24
		var total := _objs_height(fs, w - 44.0)
		while total > avail and fs > 20:
			fs -= 2
			total = _objs_height(fs, w - 44.0)
		var y := top
		var shown := 0
		for o in _objs:
			var h := _obj_height(o, fs, w - 44.0)
			# Keep room for the "+n more" line unless this is the last objective.
			var reserve := 30.0 if shown < _objs.size() - 1 else 0.0
			if y + h + reserve > top + avail:
				break
			_paint_objective(Vector2(x, y), w, o, fs)
			y += h
			shown += 1
		if shown < _objs.size():
			UiStyle.text(self, "ui", Vector2(x + 44.0, y + 24.0), "+%d more" % (_objs.size() - shown), 22, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, w - 44.0)
	if tl >= 0.0:
		var y0 := p.end.y - foot + 4.0
		UiStyle.rule(self, x, x + w, y0, UiStyle.BRONZE_MID, 1.0)
		UiStyle.text(self, "serif", Vector2(x, y0 + 46.0), "Time left", 26, UiStyle.PAPER_DIM)
		var low := tl < 60.0
		var col := UiStyle.BAD if low else UiStyle.GOLD
		if low:
			col = UiStyle.with_a(col, 0.8 + 0.2 * sin(t * 6.0))
		UiStyle.text(self, "serif", Vector2(x + w, y0 + 50.0), UiText.time_text(tl), 40, col, UiStyle.HALIGN_RIGHT, w * 0.6, 3)

func _obj_has_bar(o: Dictionary) -> bool:
	if bool(o.get("done", false)):
		return false
	var pr := 0.0
	var pv: Variant = o.get("progress", 0.0)
	if pv is float or pv is int:
		pr = float(pv)
	return String(o.get("label", "")) != "" or pr > 0.0

func _obj_height(o: Dictionary, fs: int, w: float) -> float:
	var txt := UiText.pick(Director.fill_text(String(o.get("text", "")), hero), Director.fill_text_cn(String(o.get("text_cn", "")), hero))
	var lines := mini(3, UiStyle.wrap_text("ui", txt, fs, w).size())
	return maxf(1.0, float(lines)) * roundf(fs * 1.3) + (24.0 if _obj_has_bar(o) else 0.0) + 14.0

func _objs_height(fs: int, w: float) -> float:
	var h := 0.0
	for o in _objs:
		h += _obj_height(o, fs, w)
	return h

func _paint_objective(p: Vector2, w: float, o: Dictionary, fs: int) -> void:
	var done := bool(o.get("done", false))
	var failed := bool(o.get("failed", false))
	var main := bool(o.get("main", true))
	var c := Vector2(p.x + 13.0, p.y + fs * 0.5 + 6.0)
	_mark(c, done, failed, main)
	var col := UiStyle.GOOD if done else (UiStyle.BAD if failed else (UiStyle.PAPER if main else UiStyle.PAPER_DIM))
	var tw := w - 44.0
	var lh := roundf(fs * 1.3)
	var txt := UiText.pick(Director.fill_text(String(o.get("text", "")), hero), Director.fill_text_cn(String(o.get("text_cn", "")), hero))
	var n := UiStyle.para(self, "ui", Rect2(p.x + 44.0, p.y, tw, lh * 3.0), txt, fs, col, 1.3, 3, UiStyle.HALIGN_LEFT, 18)
	var y := p.y + maxf(1.0, float(n)) * lh + 4.0
	if _obj_has_bar(o):
		var lab := String(o.get("label", ""))
		var lw := 0.0
		if lab != "":
			lw = minf(UiStyle.text_w("ui_bold", lab, 20) + 12.0, 140.0)
			UiStyle.text(self, "ui_bold", Vector2(p.x + w, y + 14.0), lab, 20, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 140.0)
		var pv: Variant = o.get("progress", 0.0)
		var pr := float(pv) if (pv is float or pv is int) else 0.0
		UiStyle.bar(self, Rect2(p.x + 44.0, y + 4.0, tw - lw - 8.0, 11.0), pr, Color(0.95, 0.8, 0.45), Color(0.7, 0.45, 0.15))

## Mark in front of an objective: a green check when done, a red cross when failed, a gold diamond (main) or a small ring (extra).
func _mark(c: Vector2, done: bool, failed: bool, main: bool) -> void:
	if done:
		draw_circle(c, 12.0, Color(0.1, 0.35, 0.18))
		draw_arc(c, 12.0, 0.0, TAU, 28, UiStyle.GOOD, 2.0, true)
		draw_polyline(PackedVector2Array([c + Vector2(-5.5, 0.5), c + Vector2(-1.5, 4.5), c + Vector2(6.0, -4.5)]), Color(0.85, 1.0, 0.85), 3.0, true)
	elif failed:
		draw_circle(c, 12.0, Color(0.4, 0.08, 0.05))
		draw_arc(c, 12.0, 0.0, TAU, 28, UiStyle.BAD, 2.0, true)
		draw_line(c + Vector2(-5.0, -5.0), c + Vector2(5.0, 5.0), Color(1.0, 0.8, 0.75), 3.0, true)
		draw_line(c + Vector2(5.0, -5.0), c + Vector2(-5.0, 5.0), Color(1.0, 0.8, 0.75), 3.0, true)
	elif main:
		UiStyle.diamond(self, c, 10.0, UiStyle.BRONZE_HI)
		UiStyle.diamond(self, c, 5.5, Color(0.25, 0.1, 0.05))
	else:
		draw_arc(c, 8.0, 0.0, TAU, 24, UiStyle.PAPER_FAINT, 2.0, true)
