class_name HudDraw
extends RefCounted
## Small drawing helpers of the HUD: lacquer bars, chevrons, pies, plates, key caps. Static, no state.
## Every function takes the CanvasItem that is inside its _draw(). Text always goes through UiStyle.

const SHADOW := Color(0.0, 0.0, 0.0, 0.5)

## Lacquer fill of a slanted bar: gradient, sheen on the upper half, dark lower rim, moving glint, ragged brush end.
static func fill_bar(ci: CanvasItem, x: float, y: float, w: float, h: float, sk: float, v: float, top: Color, bot: Color, t: float, glint := true) -> void:
	var fw := w * clampf(v, 0.0, 1.0)
	if fw < 1.0:
		return
	UiStyle.quad(ci, x, y, fw, h, sk, top, bot)
	UiStyle.quad(ci, x, y, fw, h * 0.45, sk * 0.55, Color(1, 1, 1, 0.26), Color(1, 1, 1, 0.04))
	UiStyle.quad(ci, x, y + h * 0.85, fw, h * 0.15, 0.0, Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.3))
	if glint:
		var gx := fmod(t * 0.5, 2.0) * w * 1.3 - w * 0.15
		var g0 := clampf(gx, 0.0, fw)
		var g1 := clampf(gx + 26.0, 0.0, fw)
		if g1 > g0:
			ci.draw_polygon(PackedVector2Array([Vector2(x + g0 + sk, y), Vector2(x + g1 + sk, y), Vector2(x + g1, y + h), Vector2(x + g0, y + h)]),
				PackedColorArray([Color(1, 1, 1, 0.28), Color(1, 1, 1, 0.28), Color(1, 1, 1, 0.05), Color(1, 1, 1, 0.05)]))
	var tip := x + fw
	var col := top.lerp(bot, 0.35)
	for i in 5:
		var yy := y + h * (0.1 + i * 0.2)
		var ln := 3.0 + 6.0 * absf(sin(i * 2.3 + 1.0)) * minf(fw / 40.0, 1.0)
		var off := sk * (1.0 - float(i + 0.5) / 5.0)
		ci.draw_colored_polygon(PackedVector2Array([Vector2(tip + off, yy - 2.0), Vector2(tip + off + ln, yy + 1.0), Vector2(tip + off, yy + h * 0.2)]), Color(col.r, col.g, col.b, 0.85))

## Top and bottom color of a health fill. Green above half, yellow, then a red pulse under a quarter.
static func hp_cols(v: float, t: float) -> Array:
	if v > 0.5:
		return [Color(0.62, 1.0, 0.6), Color(0.1, 0.62, 0.28)]
	if v > 0.25:
		var k := (v - 0.25) / 0.25
		return [Color(1.0, 0.85, 0.35).lerp(Color(0.62, 1.0, 0.6), k), Color(0.82, 0.45, 0.08).lerp(Color(0.1, 0.62, 0.28), k)]
	var p := 0.5 + 0.5 * sin(t * 9.0)
	return [Color(1.0, 0.5, 0.3).lerp(Color(1.0, 0.8, 0.6), p * 0.4), Color(0.75, 0.1, 0.06).lerp(Color(1.0, 0.25, 0.1), p * 0.5)]

## A chevron (V shape) with its tip at distance sz from c in the direction ang (radians, 0 = up, clockwise).
static func chevron(ci: CanvasItem, c: Vector2, ang: float, sz: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for p in [Vector2(0.0, -1.0), Vector2(0.95, 0.62), Vector2(0.0, 0.14), Vector2(-0.95, 0.62)]:
		pts.append(c + (p * sz).rotated(ang))
	var big := PackedVector2Array()
	for p in [Vector2(0.0, -1.32), Vector2(1.3, 0.78), Vector2(0.0, 0.0), Vector2(-1.3, 0.78)]:
		big.append(c + (p * sz).rotated(ang))
	UiStyle.glow(ci, c, sz * 2.4, Color(col.r, col.g, col.b, col.a * 0.2), 4)
	ci.draw_colored_polygon(big, Color(0.02, 0.01, 0.01, col.a * 0.7))
	ci.draw_colored_polygon(pts, col)

## Filled pie from angle a0 to a1 (radians, 0 = up, clockwise).
static func pie(ci: CanvasItem, c: Vector2, r: float, a0: float, a1: float, col: Color) -> void:
	if absf(a1 - a0) < 0.001:
		return
	var n := maxi(3, int(absf(a1 - a0) / TAU * 40.0) + 2)
	var pts := PackedVector2Array()
	pts.append(c)
	for i in n + 1:
		var a := lerpf(a0, a1, float(i) / n)
		pts.append(c + Vector2(sin(a), -cos(a)) * r)
	ci.draw_colored_polygon(pts, col)

## Ring arc from a0 to a1 (radians, 0 = up, clockwise). Godot draws arcs from the +x axis, so the angles are shifted.
static func ring(ci: CanvasItem, c: Vector2, r: float, a0: float, a1: float, col: Color, width: float) -> void:
	if absf(a1 - a0) < 0.001:
		return
	ci.draw_arc(c, r, a0 - PI * 0.5, a1 - PI * 0.5, maxi(6, int(absf(a1 - a0) / TAU * 48.0) + 2), col, width, true)

## Point on an ellipse around c. ang 0 = up, clockwise.
static func on_ellipse(c: Vector2, rx: float, ry: float, ang: float) -> Vector2:
	return c + Vector2(sin(ang) * rx, -cos(ang) * ry)

## Small lacquer plate with a bronze rim (toasts, tags). a scales every alpha.
static func plate(ci: CanvasItem, r: Rect2, accent: Color, a := 1.0, sk := 8.0) -> void:
	var x := r.position.x
	var y := r.position.y
	var w := r.size.x
	var h := r.size.y
	ci.draw_polygon(PackedVector2Array([Vector2(x + sk + 3, y + 5), Vector2(x + w + sk + 3, y + 5), Vector2(x + w + 3, y + h + 5), Vector2(x + 3, y + h + 5)]),
		PackedColorArray([Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.42 * a), Color(0, 0, 0, 0.42 * a)]))
	UiStyle.quad(ci, x - 1.5, y - 1.5, w + 3.0, h + 3.0, sk, Color(UiStyle.BRONZE_HI.r, UiStyle.BRONZE_HI.g, UiStyle.BRONZE_HI.b, a * 0.9), Color(UiStyle.BRONZE_LO.r, UiStyle.BRONZE_LO.g, UiStyle.BRONZE_LO.b, a))
	UiStyle.quad(ci, x, y, w, h, sk, Color(0.07, 0.05, 0.045, 0.94 * a), Color(0.03, 0.022, 0.02, 0.94 * a))
	UiStyle.quad(ci, x, y, w, h * 0.5, sk * 0.5, Color(1, 0.92, 0.75, 0.07 * a), Color(1, 0.92, 0.75, 0.0))
	UiStyle.quad(ci, x, y, 5.0, h, 0.0, UiStyle.with_a(accent, a), UiStyle.with_a(accent.darkened(0.45), a))

## A soft dark band behind text, solid for most of its width and clear at the far end, so text reads over a bright sky.
static func fade_band(ci: CanvasItem, r: Rect2, a: float, from_left := true) -> void:
	var c0 := Color(0.02, 0.015, 0.012, a)
	var c1 := Color(0.02, 0.015, 0.012, 0.0)
	var x0 := r.position.x
	var x1 := r.end.x
	var y0 := r.position.y
	var y1 := r.end.y
	var xm := x0 + (x1 - x0) * 0.7 if from_left else x1 - (x1 - x0) * 0.7
	if from_left:
		ci.draw_rect(Rect2(x0, y0, xm - x0, y1 - y0), c0)
		ci.draw_polygon(PackedVector2Array([Vector2(xm, y0), Vector2(x1, y0), Vector2(x1, y1), Vector2(xm, y1)]), PackedColorArray([c0, c1, c1, c0]))
	else:
		ci.draw_rect(Rect2(xm, y0, x1 - xm, y1 - y0), c0)
		ci.draw_polygon(PackedVector2Array([Vector2(x0, y0), Vector2(xm, y0), Vector2(xm, y1), Vector2(x0, y1)]), PackedColorArray([c1, c0, c0, c1]))

## Dark panel for text over the game: soft edges, solid for most of the width, with a thin gold rule at the near edge.
static func soft_panel(ci: CanvasItem, r: Rect2, a: float) -> void:
	for i in 4:
		fade_band(ci, r.grow((i + 1) * 3.0), a * 0.08)
	fade_band(ci, r, a)
	var x := r.position.x
	var g := UiStyle.BRONZE_HI
	var mid := r.position.y + r.size.y * 0.5
	UiStyle.quad(ci, x, r.position.y, 3.0, r.size.y * 0.5, 0.0, Color(g.r, g.g, g.b, 0.0), Color(g.r, g.g, g.b, 0.9))
	UiStyle.quad(ci, x, mid, 3.0, r.size.y * 0.5, 0.0, Color(g.r, g.g, g.b, 0.9), Color(g.r, g.g, g.b, 0.0))

## Font size at which s fits max_lines lines of width w (shrinks from size down to 18).
static func para_size(kind: String, s: String, size: int, w: float, max_lines: int) -> int:
	var sz := size
	while sz > UiStyle.MIN_TEXT and UiStyle.wrap_text(kind, s, sz, w).size() > max_lines:
		sz -= 1
	return sz

## Number of lines that para() draws.
static func para_lines(kind: String, s: String, size: int, w: float, max_lines: int) -> int:
	var sz := para_size(kind, s, size, w, max_lines)
	return mini(UiStyle.wrap_text(kind, s, sz, w).size(), max_lines)

## The lines that para() would draw: {"size": font size, "lines": PackedStringArray}. The last line ends with "…" when the text is cut.
static func para_fit(kind: String, s: String, size: int, w: float, max_lines: int) -> Dictionary:
	var sz := para_size(kind, s, size, w, max_lines)
	var all := UiStyle.wrap_text(kind, s, sz, w)
	var lines := PackedStringArray()
	for i in mini(all.size(), max_lines):
		var line := String(all[i])
		if i == max_lines - 1 and all.size() > max_lines:
			line = UiStyle.ellipsize(kind, line + " …", sz, w)
		lines.append(line)
	return {"size": sz, "lines": lines}

## Wrapped text with an outline, at most max_lines lines. Shrinks to 18, then ends with "...". (x, y) = top left. Returns the lines drawn.
static func para(ci: CanvasItem, kind: String, x: float, y: float, w: float, s: String, size: int, col: Color, lead := 1.3, max_lines := 2, outline := 3) -> int:
	var sz := para_size(kind, s, size, w, max_lines)
	var lines := UiStyle.wrap_text(kind, s, sz, w)
	var lh := roundf(sz * lead)
	var n := mini(lines.size(), max_lines)
	var f := UiStyle.font(kind)
	var base := y + (lh - f.get_height(sz)) * 0.5 + f.get_ascent(sz)
	for i in n:
		var line := String(lines[i])
		if i == n - 1 and lines.size() > n:
			line = UiStyle.ellipsize(kind, line + " …", sz, w)
		UiStyle.text(ci, kind, Vector2(x, base + i * lh), line, sz, col, UiStyle.HALIGN_LEFT, w, outline)
	return n

## Key caps in a row (labels). x is the left edge, y the baseline. Returns the end x.
static func caps(ci: CanvasItem, x: float, y: float, labels: Array, size := 20, a := 1.0) -> float:
	var cx := x
	for k in labels:
		var s := String(k)
		var tw := UiStyle.text_w("ui_bold", s, size)
		var w := minf(maxf(size * 1.75, tw + 20.0), 150.0)
		var r := Rect2(cx, y - size - 6.0, w, size + 14.0)
		ci.draw_rect(Rect2(r.position + Vector2(0, 3), r.size), Color(0.45, 0.3, 0.13, a))
		ci.draw_rect(r, Color(0.14, 0.105, 0.08, 0.98 * a))
		ci.draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI, a), false, 1.2)
		UiStyle.text(ci, "ui_bold", Vector2(cx + w * 0.5, y), s, size, Color(0.98, 0.93, 0.8, a), UiStyle.HALIGN_CENTER, w - 10.0)
		cx += w + 6.0
	return cx - 6.0

## Width of caps() without drawing.
static func caps_w(labels: Array, size := 20) -> float:
	var total := 0.0
	for k in labels:
		var tw := UiStyle.text_w("ui_bold", String(k), size)
		total += minf(maxf(size * 1.75, tw + 20.0), 150.0) + 6.0
	return maxf(0.0, total - 6.0)

## Compact key caps for small panels (the controls list). x = left edge, y = baseline. Returns the end x.
static func caps_mini(ci: CanvasItem, x: float, y: float, labels: Array, size := 13, a := 1.0) -> float:
	var cx := x
	for k in labels:
		var s := String(k)
		var w := mini_cap_w(s, size)
		var r := Rect2(cx, y - size - 3.0, w, size + 7.0)
		ci.draw_rect(Rect2(r.position + Vector2(0, 2), r.size), Color(0.45, 0.3, 0.13, a))
		ci.draw_rect(r, Color(0.14, 0.105, 0.08, 0.98 * a))
		ci.draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI, a), false, 1.0)
		UiStyle.text(ci, "ui_bold", Vector2(cx + w * 0.5, y), s, size, Color(0.98, 0.93, 0.8, a), UiStyle.HALIGN_CENTER, w - 4.0)
		cx += w + 3.0
	return cx - 3.0

## Width of one compact cap.
static func mini_cap_w(label: String, size := 13) -> float:
	return minf(maxf(size * 1.55, UiStyle.text_w("ui_bold", label, size) + 10.0), 100.0)

## Width of caps_mini() without drawing.
static func caps_mini_w(labels: Array, size := 13) -> float:
	var total := 0.0
	for k in labels:
		total += mini_cap_w(String(k), size) + 3.0
	return maxf(0.0, total - 3.0)

## A number from a Variant (hud_state values may be int, float or missing). def when it is not a number.
static func num(v: Variant, def := 0.0) -> float:
	if v is float or v is int:
		return float(v)
	return def

## Splits "J / LMB" (Controls.prompt) into separate cap labels.
static func cap_list(prompt: String) -> Array:
	var out: Array = []
	for p in prompt.split("/"):
		var s := p.strip_edges()
		if s != "" and s != "-":
			out.append(s)
	return out

## A name in two languages on one line (baseline y): English in serif, Chinese in the brush font. Both shrink to fit max_w.
## center = true: x is the center of the pair, else its left edge. Follows the setting name_lang through UiText.names().
static func name_pair(ci: CanvasItem, x: float, y: float, en: String, cn: String, size: int, col: Color, max_w: float, outline := 3, center := true) -> void:
	var names := UiText.names(en, cn)
	var a := String(names[0])
	var b := String(names[1])
	var al := UiStyle.HALIGN_CENTER if center else UiStyle.HALIGN_LEFT
	if b == "":
		UiStyle.text(ci, "title" if (a == cn and cn != "") else "serif", Vector2(x, y), a, size, col, al, max_w, outline)
		return
	var sz_en := size
	var sz_cn := int(size * 1.08)
	var w_en := UiStyle.text_w("serif", a, sz_en)
	var w_cn := UiStyle.text_w("title", b, sz_cn)
	var gap := 10.0
	var total := w_en + w_cn + gap
	if total > max_w:
		var k := max_w / total
		sz_en = maxi(UiStyle.MIN_TEXT, int(sz_en * k))
		sz_cn = maxi(UiStyle.MIN_TEXT, int(sz_cn * k))
		w_en = UiStyle.text_w("serif", a, sz_en)
		w_cn = UiStyle.text_w("title", b, sz_cn)
		total = minf(w_en + w_cn + gap, max_w)
	# Over the width at the smallest size: the Chinese name keeps its width (up to 40 percent), the English name takes the rest.
	var cn_w := minf(w_cn, max_w * 0.4) if total > max_w - 0.5 else w_cn
	var en_w := minf(w_en, max_w - cn_w - gap) if total > max_w - 0.5 else w_en
	total = minf(en_w + cn_w + gap, max_w)
	var x0 := x - total * 0.5 if center else x
	UiStyle.text(ci, "serif", Vector2(x0, y), a, sz_en, col, UiStyle.HALIGN_LEFT, en_w, outline)
	UiStyle.text(ci, "title", Vector2(x0 + en_w + gap, y), b, sz_cn, UiStyle.with_a(col, 0.92), UiStyle.HALIGN_LEFT, cn_w, outline)

## Width that name_pair() uses (for plates around a name).
static func name_pair_w(en: String, cn: String, size: int, max_w: float) -> float:
	var names := UiText.names(en, cn)
	var a := String(names[0])
	var b := String(names[1])
	if b == "":
		return minf(UiStyle.text_w("title" if (a == cn and cn != "") else "serif", a, size), max_w)
	return minf(UiStyle.text_w("serif", a, size) + UiStyle.text_w("title", b, int(size * 1.08)) + 10.0, max_w)

## [English, Chinese] names of an officer. A generic officer (data.generic) has its own names: the Chinese name of the template hero
## does not belong to it, so it shows its own name_cn or none.
static func fighter_names(f: Fighter) -> PackedStringArray:
	var en := String(f.data.get("name", ""))
	var cn := String(f.data.get("name_cn", ""))
	var g: Variant = f.data.get("generic")
	if g is Dictionary and not (g as Dictionary).is_empty():
		var gd: Dictionary = g
		en = String(gd.get("name", en))
		cn = String(gd.get("name_cn", ""))
	if en == "":
		en = f.display_name
	return PackedStringArray([en, cn])

## "zhang_liao" or "zhang" look like ids, "Zhang Liao" does not.
static func looks_like_id(s: String) -> bool:
	return s != "" and s.find(" ") == -1 and (s.find("_") != -1 or s == s.to_lower())

## "zhang_liao" -> "Zhang Liao".
static func pretty_id(s: String) -> String:
	var words := PackedStringArray()
	for w in s.split("_"):
		words.append(String(w).capitalize())
	return " ".join(words)

## [English, Chinese] of a dialogue speaker {"name", "name_cn", "hero"}. A raw id as the name is replaced by the name of the hero.
static func speaker_names(sp: Dictionary) -> PackedStringArray:
	var en := String(sp.get("name", ""))
	var cn := String(sp.get("name_cn", ""))
	var hero := String(sp.get("hero", ""))
	if en == "" or looks_like_id(en):
		var key := hero if hero != "" else en
		if key != "" and GameData.hero_ids().has(key):
			var hd := GameData.hero(key)
			en = String(hd.get("name", en))
			if cn == "":
				cn = String(hd.get("name_cn", ""))
		elif en != "":
			en = pretty_id(en)
	return PackedStringArray([en, cn])
