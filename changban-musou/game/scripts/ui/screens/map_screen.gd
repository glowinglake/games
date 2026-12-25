class_name MapScreen
extends UiScreen
## Campaign map and free battle map. A parchment map of China (ChinaMap) with one seal for each campaign, the route between them,
## and a details panel for the focused campaign. One Enter (or click) on an open seal goes to the hero screen.
## ctx: {mode: "campaign" | "free"}. Emits go("hero", {campaign, mode}); back = back_requested.

const PANEL := Rect2(1172.0, 200.0, 652.0, 784.0)
const SEAL_R := 21.0
const HIT := 27.0
## Where the Chinese name sits next to its seal: a above, b below, l left, r right.
const SIDE := {"yellow_turban": "r", "hulao_gate": "a", "guandu": "r", "changban": "l", "red_cliffs": "b", "tong_gate": "a", "hefei": "r", "dingjun": "b", "yiling": "b", "wuzhang": "a"}

var _mode := "campaign"
var _ids: Array[String] = []
var _camps: Array = []
var _pos: Array = []
var _geo: Array = []
var _lab: Array = []
var _legs: Array = []
var _sel := 0
var _flash := 0.0

func on_open() -> void:
	backdrop = "ink"
	_mode = String(ctx.get("mode", "campaign"))
	if _mode != "free":
		_mode = "campaign"
	_ids = GameData.campaign_ids()
	_camps = []
	_pos = []
	_geo = []
	for id in _ids:
		var c := GameData.campaign(id)
		_camps.append(c)
		_pos.append(ChinaMap.place(id, c))
		_geo.append(ChinaMap.place(id, c))
	_declutter()
	_make_legs()
	_place_labels()
	_sel = _default_index()
	_flash = 0.0
	focus_id = "c_" + _ids[_sel] if _ids.size() > 0 else ""

func _free() -> bool:
	return _mode == "free"

func _unlocked(i: int) -> bool:
	return Profile.campaign_unlocked(_ids[i])

## Campaign mode: the newest open campaign that is not cleared. Free mode: the last one played.
func _default_index() -> int:
	var n := _ids.size()
	if n == 0:
		return 0
	var last := Profile.last_choice("campaign", _ids[0])
	if not _free():
		for i in range(n - 1, -1, -1):
			if _unlocked(i) and not Profile.campaign_cleared(_ids[i]):
				return i
		last = Profile.last_choice("campaign", _ids[n - 1])
	var k := _ids.find(last)
	if k < 0 or not _unlocked(k):
		k = 0
	return k

## Seals that would touch are pushed apart. A small dot and a thin line then show the true place.
func _declutter() -> void:
	var n := _pos.size()
	var minw := 60.0
	var box := ChinaMap.paper().grow(-36.0)
	for round_i in 80:
		for i in n:
			for j in range(i + 1, n):
				var d: Vector2 = _pos[j] - _pos[i]
				var l := d.length()
				if l < minw:
					var dir := Vector2.RIGHT.rotated(i * 2.1 + j * 0.7) if l < 0.5 else d / l
					var push := (minw - l) * 0.5 + 0.05
					_pos[i] = _pos[i] - dir * push
					_pos[j] = _pos[j] + dir * push
		for i in n:
			var q: Vector2 = _pos[i].lerp(_geo[i], 0.03)
			_pos[i] = Vector2(clampf(q.x, box.position.x, box.end.x), clampf(q.y, box.position.y, box.end.y))

## Chooses the side of the Chinese name of each seal so that it covers no seal and no other name.
func _place_labels() -> void:
	_lab = []
	var taken: Array = []
	var cjk := UiStyle.has_cjk()
	for i in _ids.size():
		var c: Vector2 = _pos[i]
		var s := String(_camps[i].get("title_cn", ""))
		var w := minf(UiStyle.text_w("title", s, 20), 190.0)
		var pref := String(SIDE.get(_ids[i], "b"))
		var order := [pref, "b", "a", "r", "l"]
		var pick := Rect2()
		var pick_side := "b"
		var done := false
		for side in order:
			var r := Rect2()
			if side == "a":
				r = Rect2(c.x - w * 0.5, c.y - SEAL_R - 32.0, w, 24.0)
			elif side == "b":
				r = Rect2(c.x - w * 0.5, c.y + SEAL_R + 6.0, w, 24.0)
			elif side == "l":
				r = Rect2(c.x - SEAL_R - 12.0 - w, c.y - 14.0, w, 24.0)
			else:
				r = Rect2(c.x + SEAL_R + 12.0, c.y - 14.0, w, 24.0)
			var clash := not ChinaMap.paper().grow(-8.0).encloses(r)
			for j in _ids.size():
				if r.grow(5.0).intersects(Rect2(_pos[j].x - SEAL_R, _pos[j].y - SEAL_R, SEAL_R * 2.0, SEAL_R * 2.0)):
					clash = true
			for q in taken:
				var qr: Rect2 = q
				if r.grow(3.0).intersects(qr):
					clash = true
			if not clash:
				pick = r
				pick_side = side
				done = true
				break
		if not done:
			pick = Rect2(c.x - w * 0.5, c.y + SEAL_R + 6.0, w, 24.0)
		taken.append(pick)
		_lab.append([pick_side, pick])
	if not cjk:
		_lab = []

func _make_legs() -> void:
	_legs = []
	for i in range(_ids.size() - 1):
		var a: Vector2 = _pos[i]
		var b: Vector2 = _pos[i + 1]
		var d := b - a
		var bend := d.length() * 0.13 * (1.0 if i % 2 == 0 else -1.0)
		var ctrl := (a + b) * 0.5 + d.normalized().orthogonal() * bend
		var pts := PackedVector2Array()
		for k in 25:
			var u := float(k) / 24.0
			pts.append(a * (1.0 - u) * (1.0 - u) + ctrl * 2.0 * u * (1.0 - u) + b * u * u)
		_legs.append(pts)

# ---------------------------------------------------------------- items and input

func build() -> void:
	for i in _ids.size():
		var p: Vector2 = _pos[i]
		add_item("c_" + _ids[i], Rect2(p.x - HIT, p.y - HIT, HIT * 2.0, HIT * 2.0), _unlocked(i))
	add_item("select", Rect2(PANEL.position.x + 36.0, PANEL.end.y - 98.0, PANEL.size.x - 72.0, 72.0), _ids.size() > 0 and _unlocked(_sel))

func _sync_button() -> void:
	var it := item_by_id("select")
	if it != null:
		it.enabled = _ids.size() > 0 and _unlocked(_sel)

func on_focus(id: String) -> void:
	if id.begins_with("c_"):
		var k := _ids.find(id.substr(2))
		if k >= 0:
			_sel = k
			_sync_button()

func on_item(id: String, _it: UiItem) -> void:
	if id == "select":
		_choose(_sel)
	elif id.begins_with("c_"):
		var k := _ids.find(id.substr(2))
		if k >= 0:
			_choose(k)

func _choose(i: int) -> void:
	if i < 0 or i >= _ids.size() or not _unlocked(i):
		return
	UiSound.play("ui_map_select")
	Profile.set_last("campaign", _ids[i])
	go.emit("hero", {"campaign": _ids[i], "mode": _mode})

func on_disabled(_id: String, _it: UiItem) -> void:
	_flash = 1.4

## Q and E step through the campaigns in order. The focus follows when it is on a seal.
func on_tab(dir: int) -> void:
	var n := _ids.size()
	if n == 0:
		return
	var k := posmod(_sel + dir, n)
	UiSound.play("ui_map_move")
	if focus_id.begins_with("c_"):
		set_focus("c_" + _ids[k], true)
	else:
		_sel = k
		_sync_button()

func tick(dt: float) -> void:
	_flash = maxf(0.0, _flash - dt)

# ---------------------------------------------------------------- drawing

func paint() -> void:
	if _free():
		screen_header("Free Battle", "自由戰", "Fight any battle you have opened, with any hero you have")
	else:
		screen_header("Campaign", "征戰", "Follow the road of the Three Kingdoms, one battle after another")
	_legend()
	ChinaMap.draw(self, t, _avoid(), stage.position)
	ChinaMap.draw_frame(self)
	var r := ChinaMap.paper()
	ChinaMap.draw_compass(self, Vector2(r.position.x + 70.0, r.end.y - 88.0), 36.0)
	ChinaMap.draw_scale(self, r.end.x - 200.0, r.end.y - 52.0)
	ChinaMap.draw_plaque(self, r.position + Vector2(18.0, 18.0))
	_routes()
	_seals()
	_tag()
	_panel()
	var ok_label := "Choose" if _free() else "Select"
	footer([[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), ok_label], [UiNav.glyph("tab"), "Previous / Next battle"], [UiNav.glyph("back"), "Back"]])

## Key to the seals, top right.
func _legend() -> void:
	var x := UiStyle.STAGE.x - 96.0
	var y := 116.0
	var cjk := UiStyle.has_cjk()
	var legend: Array = [["lock", "Locked", ""], ["medal", "Cleared", ""], ["wu", "Wu", "吳"], ["wei", "Wei", "魏"], ["shu", "Shu", "蜀"]]
	for it in legend:
		var kind := String(it[0])
		var label := String(it[1]) + (("  " + String(it[2])) if (cjk and String(it[2]) != "") else "")
		var w := UiStyle.text_w("ui", label, 20)
		UiStyle.text(self, "ui", Vector2(x, y + 6.0), label, 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT)
		var c := Vector2(x - w - 22.0, y)
		if kind == "lock":
			_seal_disc(c, 13.0, Color(0.40, 0.38, 0.36), "", false)
			_lock_icon(c, 7.0)
		elif kind == "medal":
			UiStyle.medal(self, c, 13.0, "A", 0.0)
		else:
			_seal_disc(c, 13.0, UiStyle.kingdom_color(kind), "", false)
		x -= w + 70.0

## Rectangles that the map must keep free of city names: seals, their names, and the tag.
func _avoid() -> Array:
	var out: Array = []
	for i in _ids.size():
		var p: Vector2 = _pos[i]
		out.append(Rect2(p.x - SEAL_R - 8.0, p.y - SEAL_R - 8.0, SEAL_R * 2.0 + 16.0, SEAL_R * 2.0 + 16.0))
		if i < _lab.size():
			out.append(_lab[i][1])
	if _ids.size() > 0:
		out.append(_tag_rect().grow(6.0))
	return out

func _routes() -> void:
	for i in _legs.size():
		var pts: PackedVector2Array = _legs[i]
		var is_open := _unlocked(i + 1) and _unlocked(i)
		var near := i == _sel or i + 1 == _sel
		var k := ease_in(0.5 + i * 0.05, 0.4)
		var n := int(pts.size() * k)
		if n < 2:
			continue
		if is_open:
			var sub := pts.slice(0, n)
			var a := 1.0 if near else 0.6
			draw_polyline(sub, Color(0, 0, 0, 0.26 * a), 7.0 if near else 5.0)
			draw_polyline(sub, Color(0.42, 0.24, 0.07, a), 4.6 if near else 3.0)
			draw_polyline(sub, Color(0.98, 0.78, 0.42, a), 1.8 if near else 1.1)
		else:
			var j := 0
			var wd := 3.2 if near else 2.4
			while j + 2 < n:
				var dash := pts.slice(j, j + 3)
				draw_polyline(dash, Color(0.93, 0.85, 0.65, 0.40), wd + 2.8)
				draw_polyline(dash, Color(0.22, 0.16, 0.10, 0.85 if near else 0.6), wd)
				j += 4
		if k >= 1.0 and (near or _legs.size() < 6):
			_arrow(pts, is_open)

## An arrow head near the end of a leg, when the leg is long enough to show it.
func _arrow(pts: PackedVector2Array, is_open: bool) -> void:
	var acc := 0.0
	var idx := pts.size() - 1
	while idx > 0 and acc < 46.0:
		acc += pts[idx].distance_to(pts[idx - 1])
		idx -= 1
	var total := 0.0
	for j in range(1, pts.size()):
		total += pts[j].distance_to(pts[j - 1])
	if total < 96.0:
		return
	var p := pts[idx]
	var d := (pts[mini(idx + 1, pts.size() - 1)] - pts[maxi(idx - 1, 0)]).normalized()
	var o := d.orthogonal()
	var tip := p + d * 9.0
	var poly := PackedVector2Array([tip, p - d * 6.0 + o * 7.0, p - d * 2.0, p - d * 6.0 - o * 7.0])
	draw_colored_polygon(poly, Color(0.42, 0.24, 0.07) if is_open else Color(0.22, 0.16, 0.10, 0.85))
	if is_open:
		draw_polyline(PackedVector2Array([poly[1], poly[0], poly[3]]), Color(0.98, 0.78, 0.42), 1.5)

func _seals() -> void:
	var cjk := UiStyle.has_cjk()
	for i in _ids.size():
		var g: Vector2 = _geo[i]
		var p: Vector2 = _pos[i]
		if g.distance_to(p) > 9.0:
			var dir := (g - p).normalized()
			draw_line(p + dir * SEAL_R, g, Color(0.14, 0.08, 0.04, 0.75), 1.6)
			draw_circle(g, 4.0, Color(0.14, 0.08, 0.04, 0.9))
			draw_circle(g, 1.8, Color(0.93, 0.85, 0.65))
	var order: Array = []
	for i in _ids.size():
		if i != _sel:
			order.append(i)
	order.append(_sel)
	for i in order:
		var k := ease_in(0.15 + i * 0.06, 0.35)
		if k <= 0.0:
			continue
		var c: Vector2 = _pos[i]
		var cd: Dictionary = _camps[i]
		var id := _ids[i]
		var is_open := _unlocked(i)
		var kc := UiStyle.kingdom_color(String(cd.get("kingdom", "")))
		var focus: bool = i == _sel
		var rr := SEAL_R * (0.4 + 0.6 * k)
		if focus:
			_focus_ring(c, rr)
		if not is_open:
			_seal_disc(c, rr, Color(0.42, 0.40, 0.38), str(int(cd.get("order", i + 1))), true)
			_lock_icon(c + Vector2(rr * 0.78, rr * 0.78), rr * 0.36)
		else:
			_seal_disc(c, rr, kc, str(int(cd.get("order", i + 1))), false)
			var best := Profile.best(id, _free())
			var rank := String(best.get("rank", ""))
			if rank != "" and (_free() or Profile.campaign_cleared(id)):
				UiStyle.medal(self, c + Vector2(rr * 0.82, rr * 0.82), 12.0 * k, rank, t)
			elif not _free() and Profile.campaign_cleared(id):
				_check(c + Vector2(rr * 0.8, rr * 0.8))
		if cjk and not focus and k >= 1.0:
			_name_label(i, c, is_open)

func _seal_disc(c: Vector2, r: float, col: Color, num: String, dim: bool) -> void:
	draw_circle(c + Vector2(2.0, 4.0), r + 3.0, Color(0, 0, 0, 0.38))
	draw_circle(c, r + 3.0, Color(0.14, 0.07, 0.03))
	draw_arc(c, r + 1.5, 0.0, TAU, 40, UiStyle.BRONZE_HI if not dim else Color(0.55, 0.50, 0.44), 2.6, true)
	draw_circle(c, r, col.darkened(0.3))
	draw_circle(c + Vector2(-r * 0.12, -r * 0.16), r * 0.78, col)
	draw_circle(c + Vector2(-r * 0.3, -r * 0.4), r * 0.34, Color(1, 1, 1, 0.14 if not dim else 0.07))
	draw_arc(c, r * 0.8, 0.0, TAU, 36, Color(1.0, 0.92, 0.75, 0.35 if not dim else 0.15), 1.2, true)
	if num != "":
		UiStyle.text(self, "serif", Vector2(c.x, c.y + r * 0.36), num, int(r * 1.05), Color(0.99, 0.94, 0.82, 1.0 if not dim else 0.55), UiStyle.HALIGN_CENTER, r * 1.5, 2)

func _lock_icon(c: Vector2, s: float) -> void:
	draw_circle(c, s * 1.6, Color(0.06, 0.04, 0.03, 0.85))
	draw_arc(c + Vector2(0, -s * 0.15), s * 0.6, PI, TAU, 14, UiStyle.PAPER, maxf(1.5, s * 0.28), true)
	draw_rect(Rect2(c.x - s * 0.85, c.y - s * 0.15, s * 1.7, s * 1.2), UiStyle.PAPER)
	draw_rect(Rect2(c.x - s * 0.13, c.y + s * 0.25, s * 0.26, s * 0.45), Color(0.1, 0.07, 0.05))

func _check(c: Vector2) -> void:
	draw_circle(c, 11.0, Color(0.1, 0.06, 0.03))
	draw_circle(c, 9.0, UiStyle.GOLD)
	draw_polyline(PackedVector2Array([c + Vector2(-4.5, 0.5), c + Vector2(-1.2, 4.0), c + Vector2(5.0, -3.5)]), Color(0.3, 0.12, 0.04), 2.4)

func _focus_ring(c: Vector2, r: float) -> void:
	var pulse := 0.5 + 0.5 * sin(t * 5.0)
	UiStyle.glow(self, c, r * 3.2, Color(1.0, 0.78, 0.3, 0.30), 7)
	draw_arc(c, r + 8.0 + pulse * 3.0, 0.0, TAU, 56, Color(1.0, 0.86, 0.45, 0.9), 3.0, true)
	draw_arc(c, r + 14.0 + pulse * 4.0, 0.0, TAU, 56, Color(1.0, 0.72, 0.25, 0.4 - pulse * 0.2), 2.0, true)
	for q in 4:
		var a := q * PI * 0.5 + PI * 0.25
		UiStyle.diamond(self, c + Vector2(cos(a), sin(a)) * (r + 8.0 + pulse * 3.0), 3.6, UiStyle.GOLD)

## Chinese name next to its seal, dark ink with a light edge so it reads on the paper.
func _name_label(i: int, _c: Vector2, is_open: bool) -> void:
	if i >= _lab.size():
		return
	var cd: Dictionary = _camps[i]
	var s := String(cd.get("title_cn", ""))
	if s == "":
		return
	var side := String(_lab[i][0])
	var r: Rect2 = _lab[i][1]
	var p := Vector2(r.get_center().x, r.end.y - 5.0)
	var al := UiStyle.HALIGN_CENTER
	if side == "l":
		p = Vector2(r.end.x, r.end.y - 5.0)
		al = UiStyle.HALIGN_RIGHT
	elif side == "r":
		p = Vector2(r.position.x, r.end.y - 5.0)
		al = UiStyle.HALIGN_LEFT
	var halo := Color(0.93, 0.85, 0.65, 0.8 if is_open else 0.5)
	for o in [Vector2(-1.6, 0), Vector2(1.6, 0), Vector2(0, -1.6), Vector2(0, 1.6), Vector2(1.2, 1.2), Vector2(-1.2, -1.2)]:
		UiStyle.text(self, "title", p + o, s, 20, halo, al, 190.0)
	UiStyle.text(self, "title", p, s, 20, Color(0.14, 0.07, 0.03, 1.0 if is_open else 0.6), al, 190.0)

## The name tag of the focused seal: its size and place. It takes the side that hides no other seal.
func _tag_rect() -> Rect2:
	var cd: Dictionary = _camps[_sel]
	var c: Vector2 = _pos[_sel]
	var names := UiText.names(String(cd.get("title", "?")), String(cd.get("title_cn", "")))
	var line2 := _tag_line2(cd, names)
	var w := clampf(maxf(UiStyle.text_w("serif", names[0], 24), UiStyle.text_w("title" if names[1] != "" else "ui", line2, 20)) + 44.0, 220.0, 500.0)
	var h := 66.0
	var paper := ChinaMap.paper().grow(-10.0)
	var best := Rect2()
	var best_hits := 99
	for rad in [SEAL_R + 22.0, 80.0, 130.0, 190.0]:
		var rr: float = rad
		var offs := [Vector2(rr, -h * 0.5), Vector2(-rr - w, -h * 0.5), Vector2(-w * 0.5, -rr - h), Vector2(-w * 0.5, rr),
			Vector2(rr * 0.7, -rr * 0.7 - h), Vector2(-rr * 0.7 - w, -rr * 0.7 - h), Vector2(rr * 0.7, rr * 0.7), Vector2(-rr * 0.7 - w, rr * 0.7)]
		for o in offs:
			var r := Rect2(c + o, Vector2(w, h))
			if not paper.encloses(r):
				continue
			var hits := 0
			for j in _ids.size():
				var p: Vector2 = _pos[j]
				if j != _sel and r.grow(4.0).intersects(Rect2(p.x - SEAL_R, p.y - SEAL_R, SEAL_R * 2.0, SEAL_R * 2.0)):
					hits += 3
				if j != _sel and j < _lab.size():
					var lr: Rect2 = _lab[j][1]
					if r.grow(2.0).intersects(lr):
						hits += 1
			if hits < best_hits:
				best_hits = hits
				best = r
			if hits == 0:
				return r
	if best_hits < 99:
		return best
	best = Rect2(c + Vector2(SEAL_R + 22.0, -h * 0.5), Vector2(w, h))
	best.position.x = clampf(best.position.x, paper.position.x, paper.end.x - w)
	best.position.y = clampf(best.position.y, paper.position.y, paper.end.y - h)
	return best

func _tag_line2(cd: Dictionary, names: PackedStringArray) -> String:
	var line2 := UiText.year_text(int(cd.get("year", 0)))
	if names[1] != "":
		line2 += "   " + names[1]
	return line2

func _tag() -> void:
	if _ids.size() == 0 or ease_in(0.15 + _sel * 0.06, 0.35) < 1.0:
		return
	var cd: Dictionary = _camps[_sel]
	var names := UiText.names(String(cd.get("title", "?")), String(cd.get("title_cn", "")))
	var line2 := _tag_line2(cd, names)
	var best := _tag_rect()
	var w := best.size.x
	var sc: Vector2 = _pos[_sel]
	var near := Vector2(clampf(sc.x, best.position.x, best.end.x), clampf(sc.y, best.position.y, best.end.y))
	if near.distance_to(sc) > SEAL_R + 30.0:
		draw_line(sc + (near - sc).normalized() * (SEAL_R + 12.0), near, Color(0.1, 0.05, 0.02, 0.85), 4.0)
		draw_line(sc + (near - sc).normalized() * (SEAL_R + 12.0), near, UiStyle.GOLD, 1.8)
	draw_rect(Rect2(best.position + Vector2(4, 6), best.size), Color(0, 0, 0, 0.35))
	draw_rect(best, Color(UiStyle.INK.r, UiStyle.INK.g, UiStyle.INK.b, 0.93))
	draw_rect(best, UiStyle.BRONZE_HI, false, 2.0)
	draw_rect(best.grow(-5.0), Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.5), false, 1.0)
	var is_open := _unlocked(_sel)
	UiStyle.text(self, "serif", Vector2(best.position.x + 20.0, best.position.y + 30.0), names[0], 24, UiStyle.GOLD if is_open else UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, w - 40.0)
	UiStyle.text(self, "title" if names[1] != "" else "ui", Vector2(best.position.x + 20.0, best.position.y + 55.0), line2, 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, w - 40.0)

# ---------------------------------------------------------------- details panel

func _panel() -> void:
	UiStyle.panel(self, PANEL, "", UiStyle.BRONZE_MID, 0.97)
	if _ids.size() == 0:
		UiStyle.text(self, "serif", PANEL.get_center(), "No campaigns found", 28, UiStyle.PAPER_DIM, UiStyle.HALIGN_CENTER, 520.0)
		return
	var cd: Dictionary = _camps[_sel]
	var id := _ids[_sel]
	var is_open := _unlocked(_sel)
	var x := PANEL.position.x + 32.0
	var w := PANEL.size.x - 64.0
	var y := PANEL.position.y + 28.0
	var kingdom := String(cd.get("kingdom", ""))
	var kc := UiStyle.kingdom_color(kingdom)
	# Title block: seal, English title (two lines at most), Chinese title, year and place.
	UiStyle.seal(self, Vector2(x + 34.0, y + 36.0), 68.0, UiStyle.kingdom_cn(kingdom), kc.darkened(0.35))
	var tx := x + 90.0
	var names := UiText.names(String(cd.get("title", "Unknown battle")), String(cd.get("title_cn", "")))
	var tl := UiStyle.para(self, "serif", Rect2(tx, y - 6.0, w - 90.0, 76.0), names[0], 31, UiStyle.GOLD if is_open else UiStyle.PAPER_DIM, 1.2, 2)
	var ty := y - 6.0 + tl * 37.0
	if names[1] != "":
		UiStyle.text(self, "title", Vector2(tx, ty + 27.0), names[1], 29, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w - 90.0, 2)
		ty += 38.0
	var yr := int(cd.get("year", 0))
	var place := UiText.pick(UiText.year_text(yr), UiText.year_text_cn(yr))
	var pl := UiText.pick(String(cd.get("place", "")), String(cd.get("place_cn", "")))
	if pl != "":
		place += ("  |  " if place != "" else "") + pl
	var py := maxf(ty + 8.0, y + 84.0)
	var pn := UiStyle.para(self, "ui", Rect2(x, py, w, 56.0), place, 21, UiStyle.PAPER_DIM, 1.3, 2)
	y = py + pn * 28.0 + 8.0
	# Heights of the blocks below, then the free space is shared out as gaps.
	var story := UiText.pick("No story is written for this battle yet.", "此戰役尚無背景故事。")
	var intro: Array = cd.get("intro", [])
	var intro_cn: Array = cd.get("intro_cn", [])
	if intro.size() > 0:
		var dh: Array = cd.get("default_heroes", [])
		var hd := GameData.hero(String(dh[0])) if dh.size() > 0 else {}
		var en_s := Director.fill_text(String(intro[0]), hd)
		var cn_s := Director.fill_text_cn(String(intro_cn[0]), hd) if intro_cn.size() > 0 else ""
		story = UiText.pick(en_s, cn_s)
	var story_n := clampi(UiStyle.wrap_text("ui", story, 22, w).size(), 1, 5)
	var story_h := story_n * 29.0 + 6.0
	var rew_h := _rewards(x, 0.0, w, cd, false)
	var hero_h := 64.0 if (cd.get("default_heroes", []) as Array).size() > 0 else 0.0
	var diff_h := 40.0
	var best_h := 104.0
	var bottom := PANEL.end.y - 114.0
	var used := diff_h + best_h + story_h + rew_h + hero_h
	var gap := clampf((bottom - y - used) / 5.0, 8.0, 30.0)
	y += gap * 0.6
	# Difficulty and kingdom.
	UiStyle.divider(self, x, x + w, y - gap * 0.5)
	UiStyle.text(self, "serif", Vector2(x, y + 22.0), "Difficulty", 22, UiStyle.PAPER_DIM)
	var order := int(cd.get("order", _sel + 1))
	UiStyle.stars(self, x + 134.0, y + 14.0, clampi(int(ceil(order / 2.0)), 1, 5), 5, 9.0)
	UiStyle.text(self, "ui", Vector2(x + w, y + 22.0), UiText.kingdom_line(kingdom), 22, kc.lightened(0.25), UiStyle.HALIGN_RIGHT, 200.0)
	y += diff_h + gap
	# Best result, or why the campaign is locked.
	var box := Rect2(x, y, w, best_h)
	if is_open:
		_best_block(box, id)
	else:
		_lock_block(box)
	y += best_h + gap
	# Story, rewards, recommended heroes.
	UiStyle.para(self, "ui", Rect2(x, y, w, story_h), story, 22, UiStyle.PAPER, 1.34, 5, UiStyle.HALIGN_LEFT, 19)
	y += story_h + gap
	_rewards(x, y, w, cd, true)
	y += rew_h + gap
	_heroes(x, y, w, cd)
	var btn := item_by_id("select")
	if btn != null:
		draw_button(btn, "Choose" if _free() else "Select", "選定" if _free() else "選擇", 32)
	if _flash > 0.0 and not is_open:
		var a := clampf(_flash / 0.4, 0.0, 1.0)
		draw_rect(box, Color(0.8, 0.15, 0.1, 0.25 * a), false, 3.0)

func _best_block(box: Rect2, id: String) -> void:
	var best := Profile.best(id, _free())
	draw_rect(box, Color(1, 0.9, 0.7, 0.05))
	draw_rect(box, Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.7), false, 1.2)
	UiStyle.text(self, "serif", Vector2(box.position.x + 14.0, box.position.y + 22.0), "Best in Free Battle" if _free() else "Best Result", 19, UiStyle.BRONZE_HI)
	if best.is_empty():
		UiStyle.para(self, "ui", Rect2(box.position.x + 14.0, box.position.y + 34.0, box.size.x - 28.0, 60.0), "No record yet. Win this battle to set one.", 22, UiStyle.PAPER_DIM, 1.3, 2)
		return
	var cy := box.position.y + 66.0
	UiStyle.medal(self, Vector2(box.position.x + 56.0, cy), 34.0, String(best.get("rank", "C")), t)
	var tx := box.position.x + 112.0
	UiStyle.text(self, "ui", Vector2(tx, cy - 14.0), "Time  " + UiText.time_text(float(best.get("time", 0.0))), 22, UiStyle.PAPER)
	UiStyle.text(self, "ui", Vector2(tx + 168.0, cy - 14.0), "K.O.  " + UiText.num(int(best.get("kos", 0))), 22, UiStyle.PAPER)
	var hid := String(best.get("hero", ""))
	var hd := GameData.hero(hid)
	var pr := Rect2(tx, cy - 2.0, 40.0, 40.0)
	if hid != "":
		UiPortrait.draw(self, pr, hid, hd)
		draw_rect(pr, UiStyle.BRONZE_MID, false, 1.5)
	var hn := UiText.hero_names(hd)
	var diff := String(best.get("difficulty", ""))
	var who := hn[0] if hid != "" else ""
	UiStyle.text(self, "ui", Vector2(tx + 50.0, cy + 18.0), who, 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 150.0)
	if diff != "":
		UiStyle.text(self, "ui", Vector2(box.end.x - 14.0, cy + 18.0), UiText.difficulty_name(diff), 20, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 110.0)

func _lock_block(box: Rect2) -> void:
	draw_rect(box, Color(0.5, 0.1, 0.06, 0.12))
	draw_rect(box, Color(UiStyle.BAD.r, UiStyle.BAD.g, UiStyle.BAD.b, 0.55), false, 1.2)
	_seal_disc(Vector2(box.position.x + 48.0, box.get_center().y), 24.0, Color(0.42, 0.40, 0.38), "", true)
	_lock_icon(Vector2(box.position.x + 48.0, box.get_center().y), 11.0)
	var prev := ""
	if _sel > 0:
		var pd: Dictionary = _camps[_sel - 1]
		prev = String(pd.get("title", ""))
	var msg := "Clear \"%s\" to unlock this battle." % prev if prev != "" else "This battle is locked."
	var ln := clampi(UiStyle.wrap_text("ui", msg, 22, box.size.x - 100.0).size(), 1, 3)
	UiStyle.para(self, "ui", Rect2(box.position.x + 88.0, box.get_center().y - ln * 14.5, box.size.x - 100.0, ln * 29.0), msg, 22, UiStyle.PAPER, 1.3, 3)

## Draws the reward rows (draw = true) or only measures them. Returns the height.
func _rewards(x: float, y: float, w: float, cd: Dictionary, do_draw: bool) -> float:
	var rw: Dictionary = cd.get("rewards", {})
	if do_draw:
		UiStyle.text(self, "serif", Vector2(x, y + 18.0), "Rewards", 20, UiStyle.BRONZE_HI)
		var gx := x + 124.0
		draw_circle(Vector2(gx + 8.0, y + 11.0), 9.0, Color(0.14, 0.08, 0.03))
		draw_circle(Vector2(gx + 8.0, y + 11.0), 7.5, UiStyle.GOLD)
		draw_circle(Vector2(gx + 8.0, y + 11.0), 4.0, Color(0.78, 0.55, 0.18))
		UiStyle.text(self, "ui", Vector2(gx + 24.0, y + 19.0), UiText.num(int(rw.get("gold", 0))), 22, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 110.0)
		UiStyle.text(self, "ui_bold", Vector2(gx + 170.0, y + 19.0), "XP", 19, UiStyle.JADE)
		UiStyle.text(self, "ui", Vector2(gx + 206.0, y + 19.0), UiText.num(int(rw.get("xp", 0))), 22, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 110.0)
	var yy := y + 32.0
	if _free():
		if do_draw:
			UiStyle.para(self, "ui", Rect2(x, yy + 2.0, w, 30.0), "Free battles do not unlock heroes or battles.", 20, UiStyle.PAPER_FAINT, 1.3, 1)
		yy += 32.0
	else:
		var hs := PackedStringArray()
		for hid in rw.get("unlock_heroes", []):
			hs.append(UiText.hero_names(GameData.hero(String(hid)))[0])
		if hs.size() > 0:
			var joined := ", ".join(hs)
			var ln := mini(UiStyle.wrap_text("ui", joined, 21, w - 124.0).size(), 2)
			if do_draw:
				UiStyle.text(self, "serif", Vector2(x, yy + 18.0), "Unlocks", 20, UiStyle.BRONZE_HI)
				UiStyle.para(self, "ui", Rect2(x + 124.0, yy, w - 124.0, ln * 28.0 + 4.0), joined, 21, UiStyle.PAPER, 1.3, 2)
			yy += ln * 28.0 + 4.0
		for cid in rw.get("unlock_campaigns", []):
			if do_draw:
				var nd := GameData.campaign(String(cid))
				var nn := UiText.names(String(nd.get("title", String(cid))), String(nd.get("title_cn", "")))
				UiStyle.text(self, "serif", Vector2(x, yy + 18.0), "Opens", 20, UiStyle.BRONZE_HI)
				UiStyle.text(self, "ui", Vector2(x + 124.0, yy + 18.0), nn[0] + (("  " + nn[1]) if nn[1] != "" else ""), 21, UiStyle.PAPER, UiStyle.HALIGN_LEFT, w - 124.0)
			yy += 30.0
	return yy - y

func _heroes(x: float, y: float, _w: float, cd: Dictionary) -> void:
	var list: Array = cd.get("default_heroes", [])
	if list.size() == 0:
		return
	UiStyle.text(self, "serif", Vector2(x, y + 22.0), "Heroes", 20, UiStyle.BRONZE_HI)
	var px := x + 124.0
	var nm := PackedStringArray()
	for i in mini(list.size(), 4):
		var hid := String(list[i])
		var hd := GameData.hero(hid)
		var r := Rect2(px + i * 64.0, y, 56.0, 56.0)
		UiPortrait.draw(self, r, hid, hd)
		draw_rect(r, UiStyle.BRONZE_MID, false, 1.5)
		nm.append(UiText.hero_names(hd)[0])
	var nx := px + mini(list.size(), 4) * 64.0 + 8.0
	UiStyle.para(self, "ui", Rect2(nx, y + 4.0, PANEL.end.x - 32.0 - nx, 52.0), ", ".join(nm), 20, UiStyle.PAPER_DIM, 1.25, 2)
