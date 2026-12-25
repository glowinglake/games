class_name BriefingScreen
extends UiScreen
## War council before the battle: a top-down plan of the field, the objectives, the story in pages, your hero, the enemy officers,
## the difficulty (four cards) and the Start button. ctx: {cfg}. Emits go("loading", {difficulty}); back = back_requested.

const SCHEM := Rect2(96.0, 196.0, 600.0, 576.0)
const OBJ := Rect2(728.0, 196.0, 560.0, 392.0)
const STORY := Rect2(728.0, 604.0, 560.0, 168.0)
const HERO := Rect2(1320.0, 196.0, 504.0, 268.0)
const FOES := Rect2(1320.0, 480.0, 504.0, 292.0)
const DIFF := Rect2(96.0, 806.0, 1180.0, 176.0)
const START := Rect2(1320.0, 836.0, 488.0, 116.0)
const CARD_W := 286.0
const CARD_GAP := 12.0
const DIFF_CN := {"easy": "平易", "normal": "常規", "hard": "艱難", "nightmare": "夢魘"}
const THEME_GROUND := {
	"plains": Color(0.36, 0.44, 0.24), "fortress": Color(0.44, 0.41, 0.35), "river_night": Color(0.26, 0.33, 0.36), "forest_fire": Color(0.30, 0.34, 0.18),
	"mountain": Color(0.43, 0.37, 0.29), "snow": Color(0.70, 0.74, 0.78), "castle_town": Color(0.47, 0.42, 0.33), "marsh": Color(0.33, 0.40, 0.25),
	"canyon": Color(0.50, 0.35, 0.24), "autumn_plateau": Color(0.53, 0.44, 0.26),
}

var _cfg: Dictionary = {}
var _camp: Dictionary = {}
var _hero_id := ""
var _page := 0
var _diff := "normal"
var _objs: Array = []
var _foes: Array = []
var _field := Rect2()
var _fscale := 1.0
var _msize := Vector2(240.0, 200.0)
## Objectives that did not fit the list at the smallest text size (0 for every campaign now).
var _more_objs := 0

func on_open() -> void:
	backdrop = "ink"
	_cfg = ctx.get("cfg", {})
	_camp = GameData.campaign(String(_cfg.get("campaign", "")))
	_hero_id = String(_cfg.get("hero", ""))
	_page = 0
	var want := String(_cfg.get("difficulty", Profile.last_choice("difficulty", String(Profile.setting("difficulty")))))
	_diff = want if Profile.DIFFICULTIES.has(want) else "normal"
	_make_objectives()
	_make_foes()
	var m: Dictionary = _camp.get("map", {})
	var sz: Array = m.get("size", [240, 200])
	_msize = Vector2(maxf(40.0, float(sz[0])), maxf(40.0, float(sz[1])))
	var inner := Rect2(SCHEM.position.x + 18.0, SCHEM.position.y + 56.0, SCHEM.size.x - 36.0, SCHEM.size.y - 56.0 - 62.0)
	_fscale = minf(inner.size.x / _msize.x, inner.size.y / _msize.y)
	var fs := _msize * _fscale
	_field = Rect2(inner.position + (inner.size - fs) * 0.5, fs)
	focus_id = "start"

## Main objectives first, then the optional ones. Each entry: {text, main, o}.
func _make_objectives() -> void:
	_objs = []
	var list: Array = _camp.get("objectives", [])
	var hd := GameData.hero(_hero_id)
	for o in list:
		if typeof(o) == TYPE_DICTIONARY and bool((o as Dictionary).get("main", true)):
			var od := o as Dictionary
			var ot := UiText.pick(Director.fill_text(String(od.get("text", "")), hd), Director.fill_text_cn(String(od.get("text_cn", "")), hd))
			_objs.append({"text": ot, "main": true, "o": od})
	for o in list:
		if typeof(o) == TYPE_DICTIONARY and not bool((o as Dictionary).get("main", true)):
			var od2 := o as Dictionary
			var ot2 := UiText.pick(Director.fill_text(String(od2.get("text", "")), hd), Director.fill_text_cn(String(od2.get("text_cn", "")), hd))
			_objs.append({"text": ot2, "main": false, "o": od2})

## Enemy officers: bosses first, then the rest in file order.
func _make_foes() -> void:
	_foes = []
	var bosses: Array = []
	var rest: Array = []
	for o in _camp.get("officers", []):
		if typeof(o) != TYPE_DICTIONARY:
			continue
		var od: Dictionary = o
		if String(od.get("team", "")) != "enemy":
			continue
		var hid := str(od.get("hero", "")) if od.get("hero", null) != null else ""
		var hd := GameData.hero(hid) if hid != "" else {}
		var gen: Dictionary = od.get("generic", {})
		var en := String(hd.get("name", ""))
		var cn := String(hd.get("name_cn", ""))
		if en == "":
			en = String(gen.get("name", String(od.get("id", "Officer"))))
			var cut := _cjk_start(en)
			if cut > 0:
				cn = en.substr(cut).strip_edges()
				en = en.substr(0, cut).strip_edges()
			elif en == String(od.get("id", "")):
				en = en.replace("_", " ").capitalize()
		var kingdom := String(hd.get("kingdom", "other"))
		var rec := {"id": hid if hid != "" else String(od.get("id", "")), "en": en, "cn": cn, "hero": hd, "kingdom": kingdom, "boss": bool(od.get("boss", false)), "oid": String(od.get("id", ""))}
		if bool(rec["boss"]):
			bosses.append(rec)
		else:
			rest.append(rec)
	_foes.append_array(bosses)
	_foes.append_array(rest)

static func _cjk_start(s: String) -> int:
	for i in s.length():
		if s.unicode_at(i) >= 0x2E80:
			return i
	return -1

# ---------------------------------------------------------------- items and input

func build() -> void:
	add_item("story", STORY, true)
	add_item("difficulty", DIFF, true)
	add_item("start", START, true)

func on_item(id: String, _it: UiItem) -> void:
	if id == "start":
		UiSound.play("ui_start_battle")
		Profile.set_last("difficulty", _diff)
		go.emit("loading", {"difficulty": _diff})
	elif id == "difficulty":
		set_focus("start")
	elif id == "story":
		_turn(1)

func _pages() -> int:
	return maxi(1, (_camp.get("intro", []) as Array).size())

func _turn(dir: int) -> void:
	var k := clampi(_page + dir, 0, _pages() - 1)
	if k != _page:
		_page = k
		UiSound.play("ui_page")

func on_tab(dir: int) -> void:
	_turn(dir)

func on_adjust(id: String, dir: int) -> bool:
	if id == "story":
		_turn(dir)
		return true
	if id == "difficulty":
		var i := Profile.DIFFICULTIES.find(_diff)
		var k := clampi(i + dir, 0, Profile.DIFFICULTIES.size() - 1)
		if k != i:
			_diff = Profile.DIFFICULTIES[k]
			UiSound.play("ui_slider")
		return true
	return false

func _card_rect(i: int) -> Rect2:
	return Rect2(DIFF.position.x + i * (CARD_W + CARD_GAP), DIFF.position.y, CARD_W, DIFF.size.y)

func on_mouse(e: InputEvent, pos: Vector2) -> bool:
	if e is InputEventMouseButton and (e as InputEventMouseButton).pressed and (e as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		for i in 4:
			if _card_rect(i).has_point(pos):
				var d: String = Profile.DIFFICULTIES[i]
				if d != _diff:
					_diff = d
					UiSound.play("ui_slider")
				set_focus("difficulty", true)
				return true
		var dots := _dot_rects()
		for i in dots.size():
			if (dots[i] as Rect2).has_point(pos):
				if i != _page:
					_page = i
					UiSound.play("ui_page")
				set_focus("story", true)
				return true
	return false

func on_scroll(dir: int) -> void:
	_turn(dir)

# ---------------------------------------------------------------- drawing

func paint() -> void:
	var names := UiText.names(String(_camp.get("title", "Battle")), String(_camp.get("title_cn", "")))
	var sub := names[0] + (("  " + names[1]) if names[1] != "" else "")
	var yr := UiText.year_text(int(_camp.get("year", 0)))
	if yr != "":
		sub += "    " + yr
	screen_header("Briefing", "軍議", sub)
	_schematic()
	_objectives()
	_story()
	_hero_card()
	_foe_list()
	_difficulty()
	_start_button()
	footer([[UiNav.glyph("move"), "Move"], [UiNav.glyph("adjust"), "Change"], [UiNav.glyph("tab"), "Story page"], [UiNav.glyph("ok"), "Confirm"], [UiNav.glyph("back"), "Back"]])

func _mp(x: float, z: float) -> Vector2:
	return _field.position + Vector2((x + _msize.x * 0.5) * _fscale, (z + _msize.y * 0.5) * _fscale)

func _pt(a: Variant) -> Vector2:
	var arr: Array = a
	return _mp(float(arr[0]), float(arr[1]))

func _ground() -> Color:
	var m: Dictionary = _camp.get("map", {})
	var c: Color = THEME_GROUND.get(String(m.get("theme", "plains")), Color(0.40, 0.42, 0.30))
	var tm := String(m.get("time", "day"))
	if tm == "night":
		c = c.darkened(0.45)
	elif tm == "dusk" or tm == "dawn":
		c = c.darkened(0.15)
	return c

func _schematic() -> void:
	UiStyle.panel(self, SCHEM, "Battlefield", UiStyle.BRONZE_MID, 0.9)
	if _camp.is_empty():
		UiStyle.text(self, "ui", SCHEM.get_center(), "No battlefield data", 24, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER)
		return
	var m: Dictionary = _camp.get("map", {})
	var g := _ground()
	var f := _field
	draw_rect(f, g)
	UiStyle.quad(self, f.position.x, f.position.y, f.size.x, f.size.y, 0.0, Color(1, 1, 1, 0.07), Color(0, 0, 0, 0.18))
	# Grid every 40 m.
	var gx: float = -floor(_msize.x * 0.5 / 40.0) * 40.0
	while gx <= _msize.x * 0.5:
		var p := _mp(gx, 0.0)
		draw_line(Vector2(p.x, f.position.y), Vector2(p.x, f.end.y), Color(1, 1, 1, 0.07), 1.0)
		gx += 40.0
	var gz: float = -floor(_msize.y * 0.5 / 40.0) * 40.0
	while gz <= _msize.y * 0.5:
		var q := _mp(0.0, gz)
		draw_line(Vector2(f.position.x, q.y), Vector2(f.end.x, q.y), Color(1, 1, 1, 0.07), 1.0)
		gz += 40.0
	_terrain(m)
	_waters(m)
	_walls(m)
	_bases()
	_goals()
	_officers()
	_start_mark()
	draw_rect(f, UiStyle.BRONZE_MID, false, 1.5)
	_legend()
	_caption(m)
	# North mark and scale.
	UiStyle.text(self, "serif", Vector2(f.end.x - 18.0, f.position.y + 26.0), "N", 22, UiStyle.PAPER, UiStyle.HALIGN_CENTER, -1.0, 2)
	draw_polyline(PackedVector2Array([Vector2(f.end.x - 18.0, f.position.y + 52.0), Vector2(f.end.x - 18.0, f.position.y + 34.0)]), UiStyle.PAPER, 2.0)
	var bar := 50.0 * _fscale
	draw_line(Vector2(f.position.x + 10.0, f.end.y - 12.0), Vector2(f.position.x + 10.0 + bar, f.end.y - 12.0), UiStyle.PAPER, 3.0)
	UiStyle.text(self, "ui", Vector2(f.position.x + 18.0 + bar, f.end.y - 6.0), "50 m", 18, UiStyle.PAPER, UiStyle.HALIGN_LEFT, -1.0, 2)

## Theme, time of day, and weather in one small tag at the top left of the field.
func _caption(m: Dictionary) -> void:
	var parts := PackedStringArray()
	parts.append(String(m.get("theme", "plains")).replace("_", " ").capitalize())
	var tm := String(m.get("time", ""))
	if tm != "":
		parts.append(tm.capitalize())
	var wx := String(m.get("weather", "clear"))
	if wx != "" and wx != "clear":
		parts.append(wx.capitalize())
	var s := "  |  ".join(parts)
	var w := minf(UiStyle.text_w("ui", s, 18) + 20.0, _field.size.x - 60.0)
	var r := Rect2(_field.position.x + 8.0, _field.position.y + 8.0, w, 28.0)
	draw_rect(r, Color(0.04, 0.03, 0.02, 0.72))
	draw_rect(r, Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.8), false, 1.0)
	UiStyle.text(self, "ui", Vector2(r.position.x + 10.0, r.position.y + 21.0), s, 18, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w - 16.0)

func _terrain(m: Dictionary) -> void:
	var f := _field
	for tf in m.get("terrain", []):
		if typeof(tf) != TYPE_DICTIONARY:
			continue
		var td: Dictionary = tf
		var kind := String(td.get("type", ""))
		if kind != "ridge" and kind != "cliffs":
			continue
		var side := String(td.get("side", "n"))
		var band := minf(52.0, 14.0 + float(td.get("height", 30.0)) * 0.3)
		var c0 := Color(0.08, 0.06, 0.05, 0.62)
		var c1 := Color(0.08, 0.06, 0.05, 0.0)
		var pts := PackedVector2Array()
		var cols := PackedColorArray()
		if side == "n":
			pts = PackedVector2Array([f.position, Vector2(f.end.x, f.position.y), Vector2(f.end.x, f.position.y + band), Vector2(f.position.x, f.position.y + band)])
			cols = PackedColorArray([c0, c0, c1, c1])
		elif side == "s":
			pts = PackedVector2Array([Vector2(f.position.x, f.end.y - band), Vector2(f.end.x, f.end.y - band), f.end, Vector2(f.position.x, f.end.y)])
			cols = PackedColorArray([c1, c1, c0, c0])
		elif side == "w":
			pts = PackedVector2Array([f.position, Vector2(f.position.x + band, f.position.y), Vector2(f.position.x + band, f.end.y), Vector2(f.position.x, f.end.y)])
			cols = PackedColorArray([c0, c1, c1, c0])
		else:
			pts = PackedVector2Array([Vector2(f.end.x - band, f.position.y), Vector2(f.end.x, f.position.y), f.end, Vector2(f.end.x - band, f.end.y)])
			cols = PackedColorArray([c1, c0, c0, c1])
		draw_polygon(pts, cols)

func _waters(m: Dictionary) -> void:
	var wc := Color(0.26, 0.50, 0.66)
	var halo := Color(0.50, 0.68, 0.78)
	for w in m.get("water", []):
		if typeof(w) != TYPE_DICTIONARY:
			continue
		var wd: Dictionary = w
		if wd.has("poly"):
			var poly := PackedVector2Array()
			for p in wd["poly"]:
				poly.append(_pt(p))
			var cut := ChinaMap.cut_poly(poly, _field)
			if cut.size() > 2:
				draw_colored_polygon(cut, wc)
				cut.append(cut[0])
				draw_polyline(cut, Color(0.8, 0.92, 1.0, 0.5), 1.5)
		elif wd.has("path"):
			var line := PackedVector2Array()
			for p in wd["path"]:
				line.append(_pt(p))
			if line.size() > 1:
				var wpx := maxf(3.0, float(wd.get("width", 6.0)) * _fscale)
				_band(line, wpx + 4.0, halo)
				_band(line, wpx, wc)

## A thick line cut to the field: one quad for each segment, one disc for each joint.
func _band(line: PackedVector2Array, wpx: float, col: Color) -> void:
	var h := wpx * 0.5
	for i in range(line.size() - 1):
		var a := line[i]
		var b := line[i + 1]
		if a.distance_to(b) < 0.01:
			continue
		var n := (b - a).normalized().orthogonal() * h
		var q := ChinaMap.cut_poly(PackedVector2Array([a + n, b + n, b - n, a - n]), _field)
		if q.size() > 2:
			draw_colored_polygon(q, col)
		if i > 0:
			var oct := PackedVector2Array()
			for k in 10:
				oct.append(a + Vector2(cos(k * TAU / 10.0), sin(k * TAU / 10.0)) * h)
			var oc := ChinaMap.cut_poly(oct, _field)
			if oc.size() > 2:
				draw_colored_polygon(oc, col)

func _walls(m: Dictionary) -> void:
	for w in m.get("walls", []):
		if typeof(w) != TYPE_DICTIONARY:
			continue
		var wd: Dictionary = w
		var line := PackedVector2Array()
		for p in wd.get("path", []):
			line.append(_pt(p))
		if line.size() < 2:
			continue
		var wpx := clampf(float(wd.get("thick", 2.0)) * _fscale * 1.2, 2.5, 8.0)
		for piece in ChinaMap.cut_line(line, _field):
			draw_polyline(piece, Color(0.05, 0.04, 0.03, 0.8), wpx + 2.0)
			draw_polyline(piece, Color(0.80, 0.74, 0.62), wpx)
		for gt in wd.get("gates", []):
			if typeof(gt) == TYPE_DICTIONARY:
				var at := clampf(float((gt as Dictionary).get("at", 0.5)), 0.0, 1.0)
				var gp := _along(line, at)
				if _field.has_point(gp):
					draw_circle(gp, wpx * 0.9 + 1.5, Color(0.95, 0.72, 0.28))

static func _along(line: PackedVector2Array, at: float) -> Vector2:
	var total := 0.0
	for i in range(1, line.size()):
		total += line[i].distance_to(line[i - 1])
	var want := total * at
	var acc := 0.0
	for i in range(1, line.size()):
		var d := line[i].distance_to(line[i - 1])
		if acc + d >= want and d > 0.0:
			return line[i - 1].lerp(line[i], (want - acc) / d)
		acc += d
	return line[line.size() - 1]

func _owner_color(o: String) -> Color:
	if o == "player" or o == "ally":
		return Profile.team_color(0)
	if o == "enemy":
		return Profile.team_color(1)
	return Color(0.78, 0.74, 0.62)

func _bases() -> void:
	for b in _camp.get("bases", []):
		if typeof(b) != TYPE_DICTIONARY:
			continue
		var bd: Dictionary = b
		var pa: Array = bd.get("pos", [0, 0])
		if pa.size() < 2:
			continue
		var p := _pt(pa)
		var r := maxf(7.0, float(bd.get("radius", 8.0)) * _fscale)
		var col := _owner_color(String(bd.get("owner", "neutral")))
		draw_circle(p, r, Color(col.r, col.g, col.b, 0.28))
		draw_arc(p, r, 0.0, TAU, 32, col, 2.4, true)
		var sq := 4.5
		draw_rect(Rect2(p.x - sq, p.y - sq, sq * 2.0, sq * 2.0), col)
		draw_rect(Rect2(p.x - sq, p.y - sq, sq * 2.0, sq * 2.0), Color(0.05, 0.03, 0.02, 0.9), false, 1.2)

## Finds the position of an id among bases, officers, areas, and landmarks. Returns false in ok[0] when not found.
func _find(id: String) -> Variant:
	for b in _camp.get("bases", []):
		if typeof(b) == TYPE_DICTIONARY and String((b as Dictionary).get("id", "")) == id:
			return _pt((b as Dictionary).get("pos", [0, 0]))
	for o in _camp.get("officers", []):
		if typeof(o) == TYPE_DICTIONARY and (String((o as Dictionary).get("id", "")) == id or str((o as Dictionary).get("hero", "")) == id):
			return _pt((o as Dictionary).get("pos", [0, 0]))
	var m: Dictionary = _camp.get("map", {})
	for key in ["areas", "landmarks"]:
		for a in m.get(key, []):
			if typeof(a) == TYPE_DICTIONARY and String((a as Dictionary).get("id", "")) == id:
				return _pt((a as Dictionary).get("pos", [0, 0]))
	return null

func _targets(o: Dictionary) -> Array:
	var out: Array = []
	var keys := ["target", "to"]
	for key in keys:
		var tg: Variant = o.get(key, null)
		if tg == null:
			continue
		if tg is String:
			var p: Variant = _find(String(tg))
			if p != null:
				out.append(p)
		elif tg is Array:
			var arr: Array = tg
			if arr.size() >= 2 and (typeof(arr[0]) == TYPE_FLOAT or typeof(arr[0]) == TYPE_INT):
				out.append(_pt(arr))
			else:
				for e in arr:
					if e is String:
						var p2: Variant = _find(String(e))
						if p2 != null:
							out.append(p2)
	return out

func _goals() -> void:
	for i in _objs.size():
		var od: Dictionary = _objs[i]["o"]
		var main := bool(_objs[i]["main"])
		for p in _targets(od):
			var c: Vector2 = p
			var col := UiStyle.GOLD if main else Color(0.82, 0.86, 0.92)
			draw_arc(c, 13.0, 0.0, TAU, 28, Color(0.05, 0.03, 0.02, 0.8), 5.0, true)
			draw_arc(c, 13.0, 0.0, TAU, 28, col, 2.6, true)
			draw_circle(c, 11.0, Color(0.1, 0.06, 0.03, 0.82))
			UiStyle.text(self, "serif", Vector2(c.x, c.y + 7.0), str(i + 1), 19, col, UiStyle.HALIGN_CENTER)

func _officers() -> void:
	for o in _camp.get("officers", []):
		if typeof(o) != TYPE_DICTIONARY:
			continue
		var od: Dictionary = o
		var pa: Array = od.get("pos", [])
		if pa.size() < 2:
			continue
		var p := _pt(pa)
		var team := String(od.get("team", "enemy"))
		var col := Profile.team_color(1 if team == "enemy" else 0)
		var boss := bool(od.get("boss", false))
		var r := 8.0 if not boss else 11.0
		var hid := str(od.get("hero", "")) if od.get("hero", null) != null else ""
		draw_circle(p + Vector2(1.5, 2.5), r + 1.0, Color(0, 0, 0, 0.45))
		if hid != "" and UiPortrait.has_art(hid):
			var rc := Rect2(p.x - r, p.y - r, r * 2.0, r * 2.0)
			UiPortrait.draw(self, rc, hid, GameData.hero(hid))
			draw_rect(rc, col, false, 2.0)
		else:
			draw_circle(p, r, col.darkened(0.25))
			draw_circle(p + Vector2(-r * 0.15, -r * 0.2), r * 0.7, col)
			draw_arc(p, r, 0.0, TAU, 18, Color(1, 0.95, 0.85, 0.85), 1.4, true)
		if boss:
			UiStyle.diamond(self, p + Vector2(0.0, -r - 6.0), 5.0, UiStyle.GOLD)

func _start_mark() -> void:
	var sp: Dictionary = _camp.get("start", {})
	var pa: Array = sp.get("pos", [])
	if pa.size() < 2:
		return
	var p := _pt(pa)
	var yaw := deg_to_rad(float(sp.get("yaw", 0.0)))
	var d := Vector2(sin(yaw), cos(yaw))
	var o := d.orthogonal()
	var pulse := 0.5 + 0.5 * sin(t * 4.0)
	draw_arc(p, 15.0 + pulse * 3.0, 0.0, TAU, 32, Color(1, 0.9, 0.5, 0.55), 2.0, true)
	var tri := PackedVector2Array([p + d * 13.0, p - d * 8.0 + o * 9.0, p - d * 3.0, p - d * 8.0 - o * 9.0])
	draw_colored_polygon(tri, UiStyle.PAPER)
	draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[3], tri[0]]), Color(0.1, 0.06, 0.03), 1.8)

func _legend() -> void:
	var y := SCHEM.end.y - 34.0
	var x := SCHEM.position.x + 24.0
	var legend: Array = [["base", Profile.team_color(0), "Allied"], ["base", Profile.team_color(1), "Enemy"], ["base", Color(0.78, 0.74, 0.62), "Neutral"], ["start", UiStyle.PAPER, "Start"], ["goal", UiStyle.GOLD, "Goal"], ["boss", Profile.team_color(1), "Boss"]]
	var step := (SCHEM.size.x - 48.0) / legend.size()
	for i in legend.size():
		var kind := String(legend[i][0])
		var col: Color = legend[i][1]
		var c := Vector2(x + i * step + 10.0, y)
		if kind == "base":
			draw_circle(c, 8.0, Color(col.r, col.g, col.b, 0.3))
			draw_arc(c, 8.0, 0.0, TAU, 20, col, 2.0, true)
			draw_rect(Rect2(c.x - 3.5, c.y - 3.5, 7.0, 7.0), col)
		elif kind == "start":
			draw_colored_polygon(PackedVector2Array([c + Vector2(0, -9), c + Vector2(8, 7), c + Vector2(0, 3), c + Vector2(-8, 7)]), col)
		elif kind == "goal":
			draw_arc(c, 9.0, 0.0, TAU, 20, col, 2.4, true)
			UiStyle.text(self, "serif", Vector2(c.x, c.y + 6.0), "1", 16, col, UiStyle.HALIGN_CENTER)
		else:
			draw_circle(c, 7.0, col.darkened(0.2))
			UiStyle.diamond(self, c + Vector2(0, -12), 4.0, UiStyle.GOLD)
		UiStyle.text(self, "ui", Vector2(c.x + 16.0, c.y + 6.0), String(legend[i][2]), 18, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, step - 30.0)

func _objectives() -> void:
	UiStyle.panel(self, OBJ, "Objectives" + ("  目標" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	var x := OBJ.position.x + 24.0
	var w := OBJ.size.x - 48.0
	var top := OBJ.position.y + 36.0
	var avail := OBJ.size.y - 36.0 - 14.0
	# Pick the largest text fs at which every objective fits. The gap between rows then takes up the spare room.
	var fs := 21
	var lead := 1.2
	var lines_h := 0.0
	while true:
		lines_h = 0.0
		for e in _objs:
			lines_h += mini(UiStyle.wrap_text("ui", String(e["text"]), fs, w - 40.0).size(), 2) * roundf(fs * lead)
		if lines_h + _objs.size() * 3.0 <= avail or fs <= 18:
			break
		fs -= 1
	if _objs.size() == 0:
		UiStyle.text(self, "ui", Vector2(x, top + 30.0), "Defeat the enemy.", 22, UiStyle.PAPER_DIM)
		return
	var pad := clampf((avail - lines_h - (8.0 if _has_optional() else 0.0)) / _objs.size(), 3.0, 9.0)
	var y := top
	var shown := 0
	var opt_gap := false
	for i in _objs.size():
		var e: Dictionary = _objs[i]
		var main := bool(e["main"])
		var lines := mini(UiStyle.wrap_text("ui", String(e["text"]), fs, w - 40.0).size(), 2)
		var rh := lines * roundf(fs * lead) + pad
		if y + rh > OBJ.end.y - 12.0:
			break
		if not main and not opt_gap:
			opt_gap = true
			UiStyle.rule(self, x, x + w, y + 2.0, UiStyle.BRONZE_MID, 1.0)
			y += 8.0
		var c := Vector2(x + 14.0, y + roundf(fs * lead) * 0.5 + 2.0)
		var col := UiStyle.GOLD if main else Color(0.78, 0.82, 0.88)
		draw_circle(c, 12.0, Color(0.12, 0.07, 0.04))
		draw_arc(c, 12.0, 0.0, TAU, 24, col, 2.0, true)
		UiStyle.text(self, "serif", Vector2(c.x, c.y + 6.0), str(i + 1), 18, col, UiStyle.HALIGN_CENTER)
		UiStyle.para(self, "ui", Rect2(x + 38.0, y, w - 38.0, lines * roundf(fs * lead) + 2.0), String(e["text"]), fs, UiStyle.PAPER if main else UiStyle.PAPER_DIM, lead, 2, UiStyle.HALIGN_LEFT, 18)
		y += rh
		shown += 1
	_more_objs = _objs.size() - shown
	if shown < _objs.size():
		UiStyle.text(self, "ui", Vector2(OBJ.end.x - 24.0, OBJ.end.y - 10.0), "+%d more" % (_objs.size() - shown), 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT)
	if not _has_optional():
		return
	UiStyle.text(self, "ui", Vector2(OBJ.end.x - 24.0, OBJ.position.y + 24.0), "Grey: optional", 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT)

func _has_optional() -> bool:
	for e in _objs:
		if not bool(e["main"]):
			return true
	return false

func _dot_rects() -> Array:
	var n := _pages()
	var out: Array = []
	var x0 := STORY.get_center().x - (n - 1) * 15.0
	for i in n:
		out.append(Rect2(x0 + i * 30.0 - 14.0, STORY.end.y - 38.0, 28.0, 28.0))
	return out

func _story() -> void:
	var it := item_by_id("story")
	var focus := it != null and is_focus(it)
	UiStyle.panel(self, STORY, "Story" + ("  軍情" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_HI if focus else UiStyle.BRONZE_MID, 0.9)
	var intro: Array = _camp.get("intro", [])
	var intro_cn: Array = _camp.get("intro_cn", [])
	var n := _pages()
	var hd := GameData.hero(_hero_id)
	var pi := clampi(_page, 0, maxi(0, intro.size() - 1))
	var en_s := Director.fill_text(String(intro[pi]), hd) if intro.size() > 0 else "The generals wait for your orders."
	var cn_s := Director.fill_text_cn(String(intro_cn[pi]), hd) if pi < intro_cn.size() else "諸將待命，靜候出征。"
	var pr := UiText.prose(en_s, cn_s)
	var text := String(pr[0]) + (("\n" + String(pr[1])) if String(pr[1]) != "" else "")
	var pfs := 20 if String(pr[1]) != "" else 22
	UiStyle.para(self, "ui", Rect2(STORY.position.x + 26.0, STORY.position.y + 28.0, STORY.size.x - 52.0, STORY.size.y - 72.0), text, pfs, UiStyle.PAPER, 1.28, 0, UiStyle.HALIGN_LEFT, 16)
	var dots := _dot_rects()
	for i in n:
		var c: Vector2 = (dots[i] as Rect2).get_center()
		if i == _page:
			UiStyle.diamond(self, c, 8.0, UiStyle.GOLD)
		else:
			UiStyle.diamond(self, c, 6.0, Color(0.25, 0.18, 0.12))
			draw_polyline(PackedVector2Array([c + Vector2(0, -6), c + Vector2(6, 0), c + Vector2(0, 6), c + Vector2(-6, 0), c + Vector2(0, -6)]), UiStyle.BRONZE_MID, 1.2)
	UiStyle.text(self, "ui", Vector2(STORY.end.x - 24.0, STORY.end.y - 16.0), "%d / %d" % [_page + 1, n], 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT)
	if n > 1:
		var c1 := Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, 0.9 if _page > 0 else 0.25)
		var c2 := Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, 0.9 if _page < n - 1 else 0.25)
		var my := STORY.end.y - 24.0
		draw_colored_polygon(PackedVector2Array([Vector2(STORY.position.x + 26.0, my), Vector2(STORY.position.x + 40.0, my - 8.0), Vector2(STORY.position.x + 40.0, my + 8.0)]), c1)
		draw_colored_polygon(PackedVector2Array([Vector2(STORY.position.x + 72.0, my), Vector2(STORY.position.x + 58.0, my - 8.0), Vector2(STORY.position.x + 58.0, my + 8.0)]), c2)
	if focus:
		UiStyle.focus_box(self, STORY, t)

func _hero_card() -> void:
	UiStyle.panel(self, HERO, "Your Hero" + ("  主將" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	var hd := GameData.hero(_hero_id)
	if _hero_id == "" or hd.is_empty():
		UiStyle.text(self, "ui", HERO.get_center(), "No hero chosen", 24, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER)
		return
	var pr := Rect2(HERO.position.x + 24.0, HERO.position.y + 34.0, 150.0, 150.0)
	UiPortrait.draw(self, pr, _hero_id, hd)
	draw_rect(pr, UiStyle.BRONZE_HI, false, 2.0)
	var x := pr.end.x + 22.0
	var w := HERO.end.x - 20.0 - x
	var hn := UiText.hero_names(hd)
	UiStyle.text(self, "serif", Vector2(x, HERO.position.y + 70.0), hn[0], 30, UiStyle.GOLD, UiStyle.HALIGN_LEFT, w, 3, 2, Color(0.3, 0.15, 0.05))
	if hn[1] != "":
		UiStyle.text(self, "title", Vector2(x, HERO.position.y + 104.0), hn[1], 28, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w)
	UiStyle.text(self, "ui_bold", Vector2(x, HERO.position.y + 138.0), "Level %d" % Profile.hero_level(_hero_id), 22, UiStyle.JADE)
	UiStyle.text(self, "ui", Vector2(x + 120.0, HERO.position.y + 138.0), UiText.kingdom_line(String(hd.get("kingdom", ""))), 21, UiStyle.kingdom_color(String(hd.get("kingdom", ""))).lightened(0.25), UiStyle.HALIGN_LEFT, w - 120.0)
	# Weapon: tier name on one line, tier stars and element on the next.
	var wd := GameData.weapon(String(hd.get("weapon", _hero_id)))
	var tiers: Array = wd.get("tiers", [])
	var tier := clampi(int(_cfg.get("weapon", 0)), 0, maxi(0, tiers.size() - 1))
	var wy := pr.end.y + 14.0
	var lx := HERO.position.x + 24.0
	UiStyle.text(self, "serif", Vector2(lx, wy + 20.0), "Weapon", 20, UiStyle.BRONZE_HI)
	if tiers.size() > 0:
		var td: Dictionary = tiers[tier]
		UiStyle.text(self, "ui", Vector2(lx + 104.0, wy + 20.0), UiText.pick(String(td.get("name", "?")), String(td.get("name_cn", ""))), 22, UiStyle.PAPER, UiStyle.HALIGN_LEFT, HERO.end.x - 24.0 - (lx + 104.0))
		UiStyle.text(self, "ui", Vector2(lx, wy + 54.0), "Tier %d of %d" % [tier + 1, tiers.size()], 20, UiStyle.PAPER_DIM)
		UiStyle.stars(self, lx + 104.0, wy + 47.0, tier + 1, 4, 8.0)
		var el := String(td.get("element", "none"))
		if el != "none" and el != "":
			var ew := UiStyle.text_w("ui_bold", el.capitalize(), 18) + 22.0
			var er := Rect2(HERO.end.x - 24.0 - ew, wy + 36.0, ew, 26.0)
			var ec := _element_color(el)
			draw_rect(er, Color(ec.r * 0.3, ec.g * 0.3, ec.b * 0.3, 0.9))
			draw_rect(er, ec, false, 1.5)
			UiStyle.text(self, "ui_bold", Vector2(er.get_center().x, er.position.y + 19.0), el.capitalize(), 18, ec.lightened(0.3), UiStyle.HALIGN_CENTER)
	else:
		UiStyle.text(self, "ui", Vector2(lx + 104.0, wy + 20.0), "Tier %d" % (tier + 1), 22, UiStyle.PAPER_DIM)

static func _element_color(el: String) -> Color:
	if el == "fire":
		return Color(1.0, 0.45, 0.2)
	if el == "ice":
		return Color(0.55, 0.85, 1.0)
	if el == "lightning":
		return Color(1.0, 0.9, 0.3)
	if el == "wind":
		return Color(0.6, 1.0, 0.8)
	if el == "water":
		return Color(0.3, 0.6, 1.0)
	if el == "poison":
		return Color(0.65, 0.9, 0.3)
	if el == "light":
		return Color(1.0, 0.95, 0.7)
	if el == "dark":
		return Color(0.7, 0.5, 0.95)
	return Color(0.8, 0.8, 0.8)

func _foe_list() -> void:
	UiStyle.panel(self, FOES, "Enemy Officers" + ("  敵將" if UiStyle.has_cjk() else ""), UiStyle.BRONZE_MID, 0.9)
	if _foes.size() == 0:
		UiStyle.text(self, "ui", FOES.get_center(), "No named officers on the field", 22, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, 440.0)
		return
	var cw := (FOES.size.x - 56.0) * 0.5
	var shown := mini(_foes.size(), 6)
	for i in shown:
		var rec: Dictionary = _foes[i]
		var col := i % 2
		var row := floori(i / 2.0)
		var x := FOES.position.x + 24.0 + col * (cw + 8.0)
		var y := FOES.position.y + 38.0 + row * 84.0
		var pr := Rect2(x, y, 70.0, 70.0)
		var hd: Dictionary = rec["hero"]
		var pdata := hd if not hd.is_empty() else {"name": String(rec["en"]), "name_cn": String(rec["cn"]), "kingdom": "other"}
		UiPortrait.draw(self, pr, String(rec["id"]), pdata)
		draw_rect(pr, UiStyle.GOLD if bool(rec["boss"]) else Profile.team_color(1), false, 2.0)
		var nn := UiText.names(String(rec["en"]), String(rec["cn"]))
		var tx := pr.end.x + 10.0
		var tw := cw - 80.0
		UiStyle.para(self, "ui", Rect2(tx, y, tw, 52.0), nn[0], 20, UiStyle.PAPER, 1.15, 2, UiStyle.HALIGN_LEFT, 18)
		if nn[1] != "":
			UiStyle.text(self, "title", Vector2(tx, y + 66.0), nn[1], 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, tw)
		if bool(rec["boss"]):
			var bw := 54.0
			var br := Rect2(pr.end.x - bw + 4.0, pr.position.y - 4.0, bw, 22.0)
			draw_rect(br, Color(0.45, 0.1, 0.06, 0.95))
			draw_rect(br, UiStyle.GOLD, false, 1.5)
			UiStyle.text(self, "ui_bold", Vector2(br.get_center().x, br.position.y + 17.0), "BOSS", 18, UiStyle.GOLD, UiStyle.HALIGN_CENTER)
	if _foes.size() > shown:
		UiStyle.text(self, "ui", Vector2(FOES.end.x - 24.0, FOES.end.y - 12.0), "+%d more" % (_foes.size() - shown), 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT)

func _difficulty() -> void:
	var it := item_by_id("difficulty")
	var focus := it != null and is_focus(it)
	UiStyle.text(self, "serif", Vector2(DIFF.position.x, DIFF.position.y - 12.0), "Difficulty" + ("  難度" if UiStyle.has_cjk() else ""), 22, UiStyle.BRONZE_HI)
	UiStyle.text(self, "ui", Vector2(DIFF.end.x, DIFF.position.y - 12.0), "New to the game? Choose Easy or Normal.", 20, UiStyle.with_a(UiStyle.GOLD, 0.85), UiStyle.HALIGN_RIGHT, 700.0)
	for i in 4:
		var d: String = Profile.DIFFICULTIES[i]
		var r := _card_rect(i)
		var sel := d == _diff
		var accent := UiStyle.BRONZE_HI if sel else UiStyle.BRONZE_MID
		draw_rect(Rect2(r.position + Vector2(4, 6), r.size), Color(0, 0, 0, 0.3))
		draw_rect(r, Color(0.2, 0.07, 0.05, 0.96) if sel else Color(UiStyle.INK.r, UiStyle.INK.g, UiStyle.INK.b, 0.9))
		if sel:
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y * 0.5, 0.0, Color(1.0, 0.75, 0.35, 0.16), Color(1.0, 0.75, 0.35, 0.0))
		draw_rect(r, accent, false, 2.5 if sel else 1.2)
		UiStyle.text(self, "serif", Vector2(r.position.x + 20.0, r.position.y + 42.0), UiText.difficulty_name(d), 28, UiStyle.GOLD if sel else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, r.size.x - 120.0, 2 if sel else 0)
		if UiStyle.has_cjk():
			UiStyle.text(self, "title", Vector2(r.end.x - 20.0, r.position.y + 40.0), String(DIFF_CN.get(d, "")), 26, UiStyle.with_a(UiStyle.PAPER, 0.8 if sel else 0.5), UiStyle.HALIGN_RIGHT, 90.0)
		UiStyle.stars(self, r.position.x + 20.0, r.position.y + 70.0, UiText.difficulty_stars(d), 4, 9.0, UiStyle.GOLD if sel else Color(0.7, 0.6, 0.4))
		UiStyle.para(self, "ui", Rect2(r.position.x + 20.0, r.position.y + 92.0, r.size.x - 40.0, 70.0), UiText.pick(UiText.difficulty_desc(d), UiText.difficulty_desc_cn(d)), 20, UiStyle.PAPER if sel else UiStyle.PAPER_DIM, 1.3, 3, UiStyle.HALIGN_LEFT, 18)
		if sel:
			UiStyle.diamond(self, Vector2(r.end.x - 22.0, r.end.y - 22.0), 7.0, UiStyle.GOLD)
	if focus:
		var sel_i := Profile.DIFFICULTIES.find(_diff)
		UiStyle.focus_box(self, _card_rect(maxi(0, sel_i)), t)

func _start_button() -> void:
	var it := item_by_id("start")
	if it == null:
		return
	draw_button(it, "Start Battle", "出陣", 38)
	if not Profile.seen("howto_seen"):
		_howto_hint()

## Until How to Play was opened once: one line above the Start button.
func _howto_hint() -> void:
	var r := Rect2(START.position.x, START.position.y - 58.0, START.size.x + 16.0, 48.0)
	draw_rect(r, Color(1.0, 0.9, 0.7, 0.05))
	draw_rect(Rect2(r.position, Vector2(4.0, r.size.y)), UiStyle.with_a(UiStyle.BRONZE_HI, 0.9))
	UiStyle.para(self, "ui", Rect2(r.position.x + 18.0, r.position.y + 2.0, r.size.x - 26.0, r.size.y - 4.0), "First time? Read How to Play in the main menu. Easy is a good start.", 20, UiStyle.PAPER, 1.25, 2)
