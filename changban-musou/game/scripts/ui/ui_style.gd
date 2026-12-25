class_name UiStyle
extends RefCounted
## The look of every menu screen and of the HUD: colors, fonts, text fitting, and bronze / lacquer / ink drawing helpers.
## Every draw function takes the CanvasItem that is inside its _draw(). Text that is given a max width can never overflow:
## it shrinks first, then ends with "…". Draw ALL text through text() or para(), never through draw_string() directly.

const BRONZE_HI := Color(0.96, 0.78, 0.42)
const BRONZE_MID := Color(0.62, 0.40, 0.16)
const BRONZE_LO := Color(0.22, 0.12, 0.05)
const GOLD := Color(1.0, 0.86, 0.5)
const PAPER := Color(0.96, 0.92, 0.82)
const PAPER_DIM := Color(0.76, 0.70, 0.60)
const PAPER_FAINT := Color(0.56, 0.51, 0.44)
const INK := Color(0.035, 0.026, 0.022)
const INK_SOFT := Color(0.075, 0.055, 0.045)
const LACQUER := Color(0.13, 0.05, 0.04)
const VERMILION := Color(0.78, 0.17, 0.10)
const SEAL := Color(0.62, 0.08, 0.05)
const JADE := Color(0.50, 0.88, 0.66)
const WARN := Color(1.0, 0.62, 0.25)
const BAD := Color(0.95, 0.30, 0.22)
const GOOD := Color(0.55, 0.92, 0.55)
const WEI := Color(0.31, 0.50, 0.82)
const SHU := Color(0.27, 0.70, 0.45)
const WU := Color(0.84, 0.30, 0.24)
const OTHER := Color(0.66, 0.60, 0.52)

const HALIGN_LEFT := HORIZONTAL_ALIGNMENT_LEFT
const HALIGN_CENTER := HORIZONTAL_ALIGNMENT_CENTER
const HALIGN_RIGHT := HORIZONTAL_ALIGNMENT_RIGHT

## The design stage. Every screen lays out its content in a 1920x1080 area that is centered in the window.
const STAGE := Vector2(1920.0, 1080.0)
const MIN_TEXT := 18

static var _fonts := {}
## Previews and tests set log_fit = true and read fit_log: one line each time text was shrunk or cut.
static var log_fit := false
static var fit_log: Array[String] = []

# ---------------------------------------------------------------- fonts

static func _sys(names: Array, weight: int) -> Font:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(names)
	f.font_weight = weight
	f.allow_system_fallback = true
	f.antialiasing = TextServer.FONT_ANTIALIASING_GRAY
	return f

## kind: "title" (brush style Chinese serif), "serif" (Latin display), "ui" (clean sans), "ui_bold".
static func font(kind: String) -> Font:
	if _fonts.has(kind):
		return _fonts[kind]
	var f: Font
	if kind == "title":
		f = _sys(["Kaiti SC", "STKaiti", "Kaiti TC", "Songti SC", "STSong", "Hiragino Mincho ProN", "PingFang SC", "Noto Serif CJK SC"], 700)
	elif kind == "serif":
		f = _sys(["Baskerville", "Didot", "Hoefler Text", "Palatino", "Georgia", "Times New Roman"], 700)
	elif kind == "ui_bold":
		f = _sys(["Optima", "Avenir Next", "Helvetica Neue", "Arial"], 700)
	else:
		f = _sys(["Optima", "Avenir Next", "Helvetica Neue", "Arial"], 500)
	_fonts[kind] = f
	return f

## True if the system has a Chinese font. If not, screens show English only.
static func has_cjk() -> bool:
	var f := font("title")
	return f.has_char(0x8D99) and f.has_char(0x6557)

static func text_w(kind: String, s: String, size: int) -> float:
	return font(kind).get_string_size(s, HALIGN_LEFT, -1, size).x

static func ascent(kind: String, size: int) -> float:
	return font(kind).get_ascent(size)

static func line_h(kind: String, size: int) -> float:
	return font(kind).get_height(size)

# ---------------------------------------------------------------- text fitting

## Largest font size <= size (and >= min_size) at which s fits in max_w. Returns min_size if none fits.
static func fit_size(kind: String, s: String, size: int, max_w: float, min_size := 0) -> int:
	var lo := min_size if min_size > 0 else maxi(MIN_TEXT, int(size * 0.7))
	lo = mini(lo, size)
	var sz := size
	var f := font(kind)
	while sz > lo and f.get_string_size(s, HALIGN_LEFT, -1, sz).x > max_w:
		sz -= 1
	return sz

## s, cut with "…" so that it fits max_w at this size.
static func ellipsize(kind: String, s: String, size: int, max_w: float) -> String:
	var f := font(kind)
	if f.get_string_size(s, HALIGN_LEFT, -1, size).x <= max_w:
		return s
	var t := s
	while t.length() > 1:
		t = t.substr(0, t.length() - 1)
		var c := t.strip_edges(false, true) + "…"
		if f.get_string_size(c, HALIGN_LEFT, -1, size).x <= max_w:
			return c
	return "…"

## Draws one line of text. p.y is the baseline. p.x is the left edge, the center, or the right edge, depending on align.
## max_w > 0 keeps the text inside that width (shrink to 70 percent, then cut with "…").
static func text(ci: CanvasItem, kind: String, p: Vector2, s: String, size: int, col: Color, align := HALIGN_LEFT, max_w := -1.0, outline := 0, depth := 0, depth_col := Color(0.25, 0.13, 0.04)) -> void:
	if s == "" or size <= 0:
		return
	var f := font(kind)
	var sz := maxi(size, 1)
	var t := s
	if max_w > 0.0:
		sz = maxi(fit_size(kind, s, sz, max_w), 1)
		if f.get_string_size(s, HALIGN_LEFT, -1, sz).x > max_w:
			t = ellipsize(kind, s, sz, max_w)
		if log_fit and (sz != size or t != s):
			fit_log.append("%s | %d->%d | w=%d | %s" % ["cut" if t != s else "shrunk", size, sz, int(max_w), s])
	var x := p.x
	if align != HALIGN_LEFT:
		var tw := f.get_string_size(t, HALIGN_LEFT, -1, sz).x
		x -= tw if align == HALIGN_RIGHT else tw * 0.5
	var q := Vector2(x, p.y)
	for i in range(depth, 0, -1):
		ci.draw_string(f, q + Vector2(i * 0.8, i), t, HALIGN_LEFT, -1.0, sz, Color(depth_col.r, depth_col.g, depth_col.b, col.a))
	if outline > 0:
		ci.draw_string_outline(f, q, t, HALIGN_LEFT, -1.0, sz, outline, Color(0.02, 0.012, 0.01, col.a * 0.9))
	ci.draw_string(f, q, t, HALIGN_LEFT, -1.0, sz, col)

## Splits s into lines that fit max_w. Latin text breaks at spaces, Chinese text between any two characters. "\n" forces a break.
static func wrap_text(kind: String, s: String, size: int, max_w: float) -> PackedStringArray:
	var f := font(kind)
	var out := PackedStringArray()
	for para_text in s.split("\n"):
		var line := ""
		for tok in _tokens(para_text):
			var cand := line + tok
			if line != "" and f.get_string_size(cand.strip_edges(false, true), HALIGN_LEFT, -1, size).x > max_w:
				out.append(line.strip_edges(false, true))
				line = tok
			else:
				line = cand
		out.append(line.strip_edges(false, true))
	return out

static func _tokens(s: String) -> PackedStringArray:
	var out := PackedStringArray()
	var cur := ""
	for i in s.length():
		var c := s.unicode_at(i)
		if c >= 0x2E80:
			if cur != "":
				out.append(cur)
				cur = ""
			out.append(s[i])
		elif c == 32:
			cur += " "
			out.append(cur)
			cur = ""
		else:
			cur += s[i]
	if cur != "":
		out.append(cur)
	return out

## Height in pixels that para() needs for this text without shrinking. Use it to size panels.
static func para_h(kind: String, s: String, size: int, width: float, lead := 1.4) -> float:
	return UiStyle.wrap_text(kind, s, size, width).size() * roundf(size * lead)

## Draws wrapped text in a box, top aligned. If the text is too long for the box, the size shrinks (down to min_size), then the last line ends with "…".
## align: HALIGN_LEFT or HALIGN_CENTER. Returns the number of lines drawn.
static func para(ci: CanvasItem, kind: String, r: Rect2, s: String, size: int, col: Color, lead := 1.4, max_lines := 0, align := HALIGN_LEFT, min_size := 18) -> int:
	if s == "" or r.size.x < 8.0 or r.size.y < 8.0:
		return 0
	var sz := size
	var lines: PackedStringArray = UiStyle.wrap_text(kind, s, sz, r.size.x)
	var lh := roundf(sz * lead)
	var cap := maxi(1, int(r.size.y / lh))
	if max_lines > 0:
		cap = mini(cap, max_lines)
	while lines.size() > cap and sz > min_size:
		sz -= 1
		lines = UiStyle.wrap_text(kind, s, sz, r.size.x)
		lh = roundf(sz * lead)
		cap = maxi(1, int(r.size.y / lh))
		if max_lines > 0:
			cap = mini(cap, max_lines)
	var n := mini(lines.size(), cap)
	if log_fit and (sz != size or lines.size() > n):
		fit_log.append("%s | %d->%d | box=%dx%d | %s" % ["cut" if lines.size() > n else "shrunk", size, sz, int(r.size.x), int(r.size.y), s.substr(0, 60)])
	var f := font(kind)
	var asc := f.get_ascent(sz)
	var first := r.position.y + (lh - f.get_height(sz)) * 0.5 + asc
	for i in n:
		var t: String = lines[i]
		if i == n - 1 and lines.size() > n:
			t = ellipsize(kind, t + " …", sz, r.size.x)
			if not t.ends_with("…"):
				t = ellipsize(kind, t, sz, r.size.x - 4.0)
		var x := r.position.x
		if align == HALIGN_CENTER:
			x += r.size.x * 0.5
		text(ci, kind, Vector2(x, first + i * lh), t, sz, col, align, r.size.x)
	return n

# ---------------------------------------------------------------- small shapes

static func quad(ci: CanvasItem, x: float, y: float, w: float, h: float, sk: float, top: Color, bot: Color) -> void:
	if w < 1.0 or h < 1.0:
		return
	ci.draw_polygon(PackedVector2Array([Vector2(x + sk, y), Vector2(x + w + sk, y), Vector2(x + w, y + h), Vector2(x, y + h)]), PackedColorArray([top, top, bot, bot]))

static func quad3(ci: CanvasItem, x: float, y: float, w: float, h: float, sk: float, c0: Color, c1: Color, c2: Color) -> void:
	var m := y + h * 0.45
	var xm := x + sk * 0.55
	ci.draw_polygon(PackedVector2Array([Vector2(x + sk, y), Vector2(x + w + sk, y), Vector2(xm + w, m), Vector2(xm, m)]), PackedColorArray([c0, c0, c1, c1]))
	ci.draw_polygon(PackedVector2Array([Vector2(xm, m), Vector2(xm + w, m), Vector2(x + w, y + h), Vector2(x, y + h)]), PackedColorArray([c1, c1, c2, c2]))

static func diamond(ci: CanvasItem, c: Vector2, r: float, col: Color) -> void:
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0, -r), c + Vector2(r, 0), c + Vector2(0, r), c + Vector2(-r, 0)]), col)

static func with_a(c: Color, a: float) -> Color:
	return Color(c.r, c.g, c.b, c.a * a)

## Soft round light made of stacked translucent circles.
static func glow(ci: CanvasItem, c: Vector2, radius: float, col: Color, steps := 7) -> void:
	for i in steps:
		var k := float(i + 1) / steps
		ci.draw_circle(c, radius * (1.0 - k * 0.85), Color(col.r, col.g, col.b, col.a / steps * (0.6 + k)))

## A line that is thin at both ends and bright in the middle.
static func rule(ci: CanvasItem, x0: float, x1: float, y: float, col: Color, thick := 1.5) -> void:
	var m := (x0 + x1) * 0.5
	var c0 := Color(col.r, col.g, col.b, 0.0)
	ci.draw_polygon(PackedVector2Array([Vector2(x0, y), Vector2(m, y - thick), Vector2(x1, y), Vector2(x1, y + 0.5), Vector2(m, y + thick), Vector2(x0, y + 0.5)]),
		PackedColorArray([c0, col, c0, c0, col, c0]))

## Thin ornamental line with a small diamond in the middle.
static func divider(ci: CanvasItem, x0: float, x1: float, y: float, col := BRONZE_MID) -> void:
	var m := (x0 + x1) * 0.5
	rule(ci, x0, m - 14.0, y, col, 1.0)
	rule(ci, m + 14.0, x1, y, col, 1.0)
	diamond(ci, Vector2(m, y), 4.0, BRONZE_HI)

static func _brackets(ci: CanvasItem, r: Rect2, n: float, col: Color) -> void:
	var p := r.position
	var e := r.end
	for c in [[p, Vector2(1, 1)], [Vector2(e.x, p.y), Vector2(-1, 1)], [Vector2(p.x, e.y), Vector2(1, -1)], [e, Vector2(-1, -1)]]:
		var o: Vector2 = c[0]
		var d: Vector2 = c[1]
		ci.draw_line(o + d * -1.0, o + Vector2(d.x * n, -d.y * 1.0), col, 2.0)
		ci.draw_line(o + d * -1.0, o + Vector2(-d.x * 1.0, d.y * n), col, 2.0)

## Bronze rim, dark groove, lacquer inside, slanted right and left sides. The shape of the HUD bars.
static func plate(ci: CanvasItem, r: Rect2, sk: float, thick: float, hot := 0.0) -> void:
	var x := r.position.x
	var y := r.position.y
	var w := r.size.x
	var h := r.size.y
	var t := thick
	ci.draw_polygon(PackedVector2Array([Vector2(x + sk - t + 3, y - t + 5), Vector2(x + w + sk + t + 3, y - t + 5), Vector2(x + w + t + 3, y + h + t + 5), Vector2(x - t + 3, y + h + t + 5)]),
		PackedColorArray([Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.5), Color(0, 0, 0, 0.5)]))
	var hi := BRONZE_HI.lerp(Color(1.0, 0.95, 0.7), hot)
	var mid := BRONZE_MID.lerp(BRONZE_HI, hot * 0.6)
	quad3(ci, x - t, y - t, w + t * 2.0, h + t * 2.0, sk, hi, mid, BRONZE_LO)
	quad(ci, x - t * 0.45, y - t * 0.45, w + t * 0.9, h + t * 0.9, sk, Color(0.09, 0.05, 0.03), Color(0.2, 0.11, 0.05))
	quad(ci, x, y, w, h, sk, Color(0.015, 0.012, 0.012), Color(0.07, 0.04, 0.035))
	ci.draw_line(Vector2(x - t + sk + 2, y - t + 1), Vector2(x + w + t + sk - 2, y - t + 1), Color(1, 0.95, 0.75, 0.55), 1.0)

## A square-cornered lacquer panel with a bronze border and gold corner brackets. title draws a small tab on the top edge.
static func panel(ci: CanvasItem, r: Rect2, title := "", accent := BRONZE_MID, a := 0.88) -> void:
	ci.draw_rect(Rect2(r.position + Vector2(5, 8), r.size), Color(0, 0, 0, 0.32))
	ci.draw_rect(r, Color(INK.r, INK.g, INK.b, a))
	quad(ci, r.position.x, r.position.y, r.size.x, minf(r.size.y, 120.0), 0.0, Color(1, 0.9, 0.7, 0.05), Color(1, 0.9, 0.7, 0.0))
	ci.draw_rect(r, accent, false, 1.5)
	ci.draw_rect(r.grow(-6.0), Color(accent.r, accent.g, accent.b, 0.25), false, 1.0)
	_brackets(ci, r.grow(-1.0), 16.0, BRONZE_HI)
	if title != "":
		var tw := text_w("serif", title, 22)
		var tab_r := Rect2(r.position.x + 22.0, r.position.y - 17.0, minf(tw + 36.0, r.size.x - 44.0), 34.0)
		ci.draw_rect(tab_r, INK)
		ci.draw_rect(tab_r, accent, false, 1.5)
		text(ci, "serif", Vector2(tab_r.position.x + 18.0, tab_r.position.y + 24.0), title, 22, GOLD, HALIGN_LEFT, tab_r.size.x - 28.0)

## A menu button. st: "normal", "focus", "down", "disabled". sub is a small label at the right end (for example the Chinese name).
static func button(ci: CanvasItem, r: Rect2, label: String, st: String, t: float, sub := "", size := 30, accent := BRONZE_MID) -> void:
	var sk := minf(14.0, r.size.y * 0.2)
	var focus := st == "focus" or st == "down"
	var dis := st == "disabled"
	var pulse := 0.5 + 0.5 * sin(t * 6.0)
	if focus:
		for i in 3:
			var e := 3.0 + i * 4.0 + pulse * 2.0
			quad(ci, r.position.x - e, r.position.y - e, r.size.x + e * 2.0, r.size.y + e * 2.0, sk, Color(1.0, 0.72, 0.25, 0.13 - i * 0.035), Color(1.0, 0.5, 0.12, 0.13 - i * 0.035))
	plate(ci, r, sk, 3.0 if focus else 2.0, 1.0 if focus else 0.0)
	if focus:
		var top := Color(0.55, 0.16, 0.08, 0.95) if st == "focus" else Color(0.35, 0.09, 0.05, 0.95)
		quad(ci, r.position.x, r.position.y, r.size.x, r.size.y, sk, top, Color(0.2, 0.05, 0.03, 0.95))
		quad(ci, r.position.x, r.position.y, r.size.x, r.size.y * 0.45, sk * 0.55, Color(1, 0.9, 0.7, 0.16), Color(1, 0.9, 0.7, 0.02))
		diamond(ci, Vector2(r.position.x + sk * 0.5 + 18.0, r.get_center().y), 6.0 + pulse * 1.5, GOLD)
	elif not dis:
		quad(ci, r.position.x, r.position.y, r.size.x, r.size.y, sk, Color(accent.r * 0.35, accent.g * 0.2, accent.b * 0.15, 0.0), Color(accent.r * 0.35, accent.g * 0.2, accent.b * 0.15, 0.35))
	var col := PAPER if focus else (PAPER_FAINT if dis else PAPER_DIM)
	var tx := r.position.x + sk * 0.5 + (42.0 if focus else 30.0)
	var sub_w := 0.0
	if sub != "":
		sub_w = minf(text_w("title", sub, int(size * 0.8)) + 12.0, r.size.x * 0.34)
		text(ci, "title", Vector2(r.end.x - sk * 0.5 - 22.0, r.get_center().y + size * 0.3), sub, int(size * 0.8), with_a(GOLD if focus else PAPER_FAINT, 0.9), HALIGN_RIGHT, sub_w)
	text(ci, "serif", Vector2(tx, r.get_center().y + size * 0.34), label, size, col, HALIGN_LEFT, r.end.x - tx - sub_w - 30.0, 3 if focus else 0)

## Focus mark for cells that are not buttons (portraits, tiles): glowing gold corners and an outer halo.
static func focus_box(ci: CanvasItem, r: Rect2, t: float, col := GOLD) -> void:
	var pulse := 0.5 + 0.5 * sin(t * 6.0)
	for i in 3:
		ci.draw_rect(r.grow(3.0 + i * 3.0 + pulse * 2.0), Color(1.0, 0.72, 0.25, 0.16 - i * 0.045), false, 2.0)
	ci.draw_rect(r.grow(2.0), col, false, 2.5)
	_brackets(ci, r.grow(5.0), 18.0, Color(1, 0.97, 0.8))

## A flat bar with a lacquer track. v is 0..1.
static func bar(ci: CanvasItem, r: Rect2, v: float, top: Color, bot: Color, track := Color(0, 0, 0, 0.55)) -> void:
	ci.draw_rect(r.grow(2.0), BRONZE_LO)
	ci.draw_rect(r, track)
	var fw := r.size.x * clampf(v, 0.0, 1.0)
	if fw >= 1.0:
		quad(ci, r.position.x, r.position.y, fw, r.size.y, 0.0, top, bot)
		quad(ci, r.position.x, r.position.y, fw, r.size.y * 0.45, 0.0, Color(1, 1, 1, 0.26), Color(1, 1, 1, 0.04))
	ci.draw_rect(r.grow(2.0), BRONZE_MID, false, 1.0)

## A comparison bar: the new value is drawn over the old one. Green when better, red when worse.
static func compare_bar(ci: CanvasItem, r: Rect2, now: float, other: float, max_v: float) -> void:
	var a := clampf(now / max_v, 0.0, 1.0)
	var b := clampf(other / max_v, 0.0, 1.0)
	ci.draw_rect(r.grow(2.0), BRONZE_LO)
	ci.draw_rect(r, Color(0, 0, 0, 0.55))
	quad(ci, r.position.x, r.position.y, r.size.x * a, r.size.y, 0.0, Color(0.95, 0.8, 0.45), Color(0.7, 0.45, 0.15))
	if absf(a - b) > 0.002:
		var x0 := r.position.x + r.size.x * minf(a, b)
		var w := r.size.x * absf(a - b)
		var good := b > a
		var c0 := Color(0.6, 1.0, 0.6, 0.95) if good else Color(1.0, 0.45, 0.35, 0.95)
		var c1 := Color(0.2, 0.7, 0.3, 0.95) if good else Color(0.7, 0.15, 0.1, 0.95)
		if good:
			quad(ci, x0, r.position.y, w, r.size.y, 0.0, c0, c1)
		else:
			quad(ci, x0, r.position.y, w, r.size.y, 0.0, Color(1.0, 0.5, 0.4, 0.55), Color(0.7, 0.15, 0.1, 0.55))
	ci.draw_rect(r.grow(2.0), BRONZE_MID, false, 1.0)

## n of max filled stars (diamonds). x is the left edge, y the center line.
static func stars(ci: CanvasItem, x: float, y: float, n: int, max_n: int, size := 9.0, col := GOLD) -> void:
	for i in max_n:
		var c := Vector2(x + size + i * size * 2.6, y)
		if i < n:
			diamond(ci, c, size, col)
			diamond(ci, c, size * 0.5, Color(1, 1, 0.9, 0.7))
		else:
			diamond(ci, c, size, Color(0.15, 0.1, 0.07))
			ci.draw_polyline(PackedVector2Array([c + Vector2(0, -size), c + Vector2(size, 0), c + Vector2(0, size), c + Vector2(-size, 0), c + Vector2(0, -size)]), BRONZE_LO.lerp(BRONZE_MID, 0.6), 1.2)

static func stars_w(n: int, size := 9.0) -> float:
	return n * size * 2.6

## A red seal with one character, the signature of the game.
static func seal(ci: CanvasItem, c: Vector2, s: float, glyph: String, col := SEAL) -> void:
	var r := Rect2(c - Vector2(s, s) * 0.5, Vector2(s, s))
	ci.draw_rect(Rect2(r.position + Vector2(2, 3), r.size), Color(0, 0, 0, 0.4))
	ci.draw_rect(r, col)
	ci.draw_rect(r.grow(-s * 0.07), Color(1.0, 0.6, 0.4, 0.5), false, maxf(1.0, s * 0.03))
	text(ci, "title", Vector2(c.x, c.y + s * 0.3), glyph, int(s * 0.68), Color(0.98, 0.9, 0.78), HALIGN_CENTER, s * 0.8)

## Round rank medal. rank: "S", "A", "B", "C".
static func medal(ci: CanvasItem, c: Vector2, r: float, rank: String, t := 0.0) -> void:
	var col := rank_color(rank)
	ci.draw_circle(c + Vector2(3, 5), r + 2.0, Color(0, 0, 0, 0.45))
	ci.draw_circle(c, r, BRONZE_LO)
	ci.draw_arc(c, r * 0.94, 0.0, TAU, 48, BRONZE_HI, maxf(2.0, r * 0.09), true)
	ci.draw_arc(c, r * 0.80, 0.0, TAU, 48, BRONZE_MID, maxf(1.0, r * 0.03), true)
	ci.draw_circle(c, r * 0.76, Color(0.06, 0.035, 0.03))
	if rank == "S":
		glow(ci, c, r * 1.5, Color(1.0, 0.8, 0.3, 0.16 + 0.05 * sin(t * 4.0)), 5)
	text(ci, "serif", Vector2(c.x, c.y + r * 0.34), rank, int(r * 1.05), col, HALIGN_CENTER, r * 1.2, int(r * 0.08))

static func rank_color(rank: String) -> Color:
	if rank == "S":
		return Color(1.0, 0.84, 0.35)
	if rank == "A":
		return Color(0.95, 0.62, 0.30)
	if rank == "B":
		return Color(0.72, 0.86, 0.95)
	return Color(0.72, 0.68, 0.62)

static func rank_value(rank: String) -> int:
	return int({"S": 4, "A": 3, "B": 2, "C": 1}.get(rank, 0))

## Full-width title ribbon at the top of a screen: big English words, Chinese words to the right, a rule under them.
static func header(ci: CanvasItem, title: String, title_cn := "", sub := "") -> void:
	var x := 96.0
	text(ci, "serif", Vector2(x, 112.0), title.to_upper(), 58, GOLD, HALIGN_LEFT, 900.0, 7, 3, Color(0.35, 0.18, 0.06))
	var tw := minf(text_w("serif", title.to_upper(), 58), 900.0)
	if title_cn != "" and has_cjk():
		text(ci, "title", Vector2(x + tw + 28.0, 108.0), title_cn, 44, with_a(PAPER, 0.8), HALIGN_LEFT, 360.0, 4)
	if sub != "":
		text(ci, "ui", Vector2(x + 2.0, 152.0), sub, 24, PAPER_DIM, HALIGN_LEFT, 1500.0)
	rule(ci, x, STAGE.x - x, 170.0, BRONZE_HI, 2.0)
	diamond(ci, Vector2(STAGE.x - x, 170.0), 5.0, GOLD)

## Key cap with a label inside (for the footer and the controls panel). x is the left edge, y the baseline. Returns the width.
static func keycap(ci: CanvasItem, x: float, y: float, label: String, size := 20) -> float:
	var tw := text_w("ui_bold", label, size)
	var w := maxf(size * 1.7, tw + 22.0)
	var r := Rect2(x, y - size - 6.0, w, size + 14.0)
	ci.draw_rect(Rect2(r.position + Vector2(0, 3), r.size), Color(0.45, 0.3, 0.13))
	ci.draw_rect(r, Color(0.14, 0.105, 0.08, 0.98))
	ci.draw_rect(r, BRONZE_HI, false, 1.2)
	text(ci, "ui_bold", Vector2(x + w * 0.5, y), label, size, Color(0.98, 0.93, 0.8), HALIGN_CENTER, w - 8.0)
	return w

## Footer hints, left to right. hints: [[key label, action label], ...]. y is the baseline. Returns the end x.
static func hints(ci: CanvasItem, x: float, y: float, list: Array, size := 20) -> float:
	var cx := x
	for h in list:
		var kw := keycap(ci, cx, y, String(h[0]), size)
		cx += kw + 10.0
		var tw := text_w("ui", String(h[1]), size)
		text(ci, "ui", Vector2(cx, y), String(h[1]), size, PAPER_DIM, HALIGN_LEFT, 300.0)
		cx += minf(tw, 300.0) + 34.0
	return cx

# ---------------------------------------------------------------- names and colors

static func kingdom_color(k: String) -> Color:
	if k == "wei":
		return WEI
	if k == "shu":
		return SHU
	if k == "wu":
		return WU
	return OTHER

static func kingdom_name(k: String) -> String:
	if k == "wei":
		return "Wei"
	if k == "shu":
		return "Shu"
	if k == "wu":
		return "Wu"
	return "Other"

static func kingdom_cn(k: String) -> String:
	if k == "wei":
		return "魏"
	if k == "shu":
		return "蜀"
	if k == "wu":
		return "吳"
	return "群"

static func vignette(ci: CanvasItem, size: Vector2, strength := 0.6) -> void:
	var s := size
	var e := minf(s.x, s.y) * 0.5
	var c0 := Color(0, 0, 0, strength)
	var c1 := Color(0, 0, 0, 0)
	ci.draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(s.x, 0), Vector2(s.x, e), Vector2(0, e)]), PackedColorArray([c0, c0, c1, c1]))
	ci.draw_polygon(PackedVector2Array([Vector2(0, s.y - e), Vector2(s.x, s.y - e), Vector2(s.x, s.y), Vector2(0, s.y)]), PackedColorArray([c1, c1, c0, c0]))
	ci.draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(e, 0), Vector2(e, s.y), Vector2(0, s.y)]), PackedColorArray([c0, c1, c1, c0]))
	ci.draw_polygon(PackedVector2Array([Vector2(s.x - e, 0), Vector2(s.x, 0), Vector2(s.x, s.y), Vector2(s.x - e, s.y)]), PackedColorArray([c1, c0, c0, c1]))
