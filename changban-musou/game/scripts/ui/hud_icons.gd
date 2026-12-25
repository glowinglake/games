class_name HudIcons
extends RefCounted
## Small glyphs of the new HUD blocks, drawn in code: heart, helmet, banner, clock, flame, warning, crossed swords.
## c = center, s = half size in px. Static, no state. Every glyph has a dark rim so that it reads over bright ground.

const DARK := Color(0.03, 0.02, 0.015, 0.9)

## Heart (a carried child). beat 0..1 swells it a little.
static func heart(ci: CanvasItem, c: Vector2, s: float, col: Color, beat := 0.0) -> void:
	var k := s * (1.0 + 0.14 * beat) / 17.0
	var pts := PackedVector2Array()
	var rim := PackedVector2Array()
	for i in 24:
		var a := TAU * i / 24.0
		var x := 16.0 * pow(sin(a), 3.0)
		var y := -(13.0 * cos(a) - 5.0 * cos(2.0 * a) - 2.0 * cos(3.0 * a) - cos(4.0 * a)) + 1.0
		pts.append(c + Vector2(x, y) * k)
		rim.append(c + Vector2(x * 1.16, y * 1.16 - 0.4) * k)
	ci.draw_colored_polygon(rim, DARK)
	ci.draw_colored_polygon(pts, col)
	ci.draw_circle(c + Vector2(-6.2, -5.0) * k, 3.2 * k, Color(1, 1, 1, 0.5))

## Helmet with a plume (the reserve of soldiers).
static func helmet(ci: CanvasItem, c: Vector2, s: float, col: Color) -> void:
	var dome := PackedVector2Array()
	var rim := PackedVector2Array()
	for i in 13:
		var a := PI + PI * i / 12.0
		dome.append(c + Vector2(cos(a) * 0.8, sin(a) * 0.9 + 0.2) * s)
		rim.append(c + Vector2(cos(a) * 0.95, sin(a) * 1.05 + 0.2) * s)
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-0.14, -0.8) * s, c + Vector2(0.0, -1.35) * s, c + Vector2(0.16, -0.8) * s]), DARK)
	ci.draw_colored_polygon(rim, DARK)
	ci.draw_rect(Rect2(c + Vector2(-1.12, 0.1) * s, Vector2(2.24, 0.58) * s), DARK)
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-0.09, -0.8) * s, c + Vector2(0.0, -1.22) * s, c + Vector2(0.1, -0.8) * s]), Color(0.85, 0.2, 0.14))
	ci.draw_colored_polygon(dome, col)
	ci.draw_rect(Rect2(c + Vector2(-1.0, 0.18) * s, Vector2(2.0, 0.4) * s), col.darkened(0.25))
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-0.62, 0.58) * s, c + Vector2(-0.3, 0.58) * s, c + Vector2(-0.38, 1.0) * s, c + Vector2(-0.66, 0.9) * s]), col.darkened(0.3))
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0.62, 0.58) * s, c + Vector2(0.3, 0.58) * s, c + Vector2(0.38, 1.0) * s, c + Vector2(0.66, 0.9) * s]), col.darkened(0.3))
	ci.draw_line(c + Vector2(0.0, -0.68) * s, c + Vector2(0.0, 0.18) * s, col.darkened(0.35), maxf(1.5, s * 0.14), true)
	ci.draw_line(c + Vector2(-0.45, -0.3) * s, c + Vector2(-0.1, -0.62) * s, Color(1, 1, 1, 0.45), maxf(1.2, s * 0.12), true)

## Banner on a pole (a signal flag). wave animates the pennant (seconds).
static func banner(ci: CanvasItem, c: Vector2, s: float, col: Color, wave: float) -> void:
	var sw := sin(wave * 3.0) * 0.12
	var pole_a := c + Vector2(-0.55, 1.05) * s
	var pole_b := c + Vector2(-0.55, -1.1) * s
	var pen := PackedVector2Array([c + Vector2(-0.55, -1.0) * s, c + Vector2(0.95, -0.82 + sw) * s, c + Vector2(0.52, -0.42 + sw * 0.5) * s, c + Vector2(0.98, 0.02 - sw) * s, c + Vector2(-0.55, 0.2) * s])
	var big := PackedVector2Array()
	for p in pen:
		big.append(c + (p - c) * 1.14)
	ci.draw_line(pole_a, pole_b, DARK, maxf(3.0, s * 0.34), true)
	ci.draw_colored_polygon(big, DARK)
	ci.draw_line(pole_a, pole_b, Color(0.92, 0.88, 0.8), maxf(1.8, s * 0.16), true)
	ci.draw_colored_polygon(pen, col)
	ci.draw_colored_polygon(PackedVector2Array([pen[0], pen[1] * 0.5 + pen[0] * 0.5, pen[4] * 0.5 + pen[0] * 0.5]), Color(1, 1, 1, 0.22))
	UiStyle.diamond(ci, pole_b + Vector2(0, -1.5), maxf(2.0, s * 0.18), UiStyle.GOLD)

static func clock(ci: CanvasItem, c: Vector2, r: float, col: Color) -> void:
	ci.draw_circle(c, r, Color(0, 0, 0, 0.8))
	ci.draw_arc(c, r * 0.8, 0.0, TAU, 24, col, maxf(1.6, r * 0.2), true)
	ci.draw_line(c, c + Vector2(0, -r * 0.55), col, maxf(1.6, r * 0.2), true)
	ci.draw_line(c, c + Vector2(r * 0.4, r * 0.2), col, maxf(1.6, r * 0.2), true)

## Flame (a burning node). flick = 0..1 animation phase.
static func flame(ci: CanvasItem, c: Vector2, s: float, col: Color, flick := 0.0) -> void:
	var f := 1.0 + 0.08 * sin(flick * TAU)
	var pts := PackedVector2Array()
	for p in [Vector2(0.05, -1.05 * f), Vector2(0.45, -0.4), Vector2(0.68, 0.1), Vector2(0.55, 0.62), Vector2(0.22, 0.98), Vector2(-0.22, 0.98), Vector2(-0.55, 0.62), Vector2(-0.68, 0.12), Vector2(-0.4, -0.15), Vector2(-0.3, -0.55), Vector2(-0.12, -0.28)]:
		pts.append(c + (p as Vector2) * s)
	ci.draw_colored_polygon(pts, col)
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0.0, -0.1) * s, c + Vector2(0.34, 0.42) * s, c + Vector2(0.2, 0.84) * s, c + Vector2(-0.2, 0.84) * s, c + Vector2(-0.34, 0.42) * s]), Color(1.0, 0.9, 0.45))

## Warning triangle with an exclamation mark.
static func warn(ci: CanvasItem, c: Vector2, s: float, col: Color) -> void:
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0, -1.18) * s, c + Vector2(1.18, 0.9) * s, c + Vector2(-1.18, 0.9) * s]), DARK)
	ci.draw_colored_polygon(PackedVector2Array([c + Vector2(0, -0.82) * s, c + Vector2(0.9, 0.72) * s, c + Vector2(-0.9, 0.72) * s]), col)
	ci.draw_line(c + Vector2(0, -0.3) * s, c + Vector2(0, 0.22) * s, DARK, maxf(1.8, s * 0.22), true)
	ci.draw_circle(c + Vector2(0, 0.5) * s, maxf(1.3, s * 0.13), DARK)

## Two crossed swords (the duel).
static func swords(ci: CanvasItem, c: Vector2, s: float, col: Color) -> void:
	for sgn in [-1.0, 1.0]:
		var d := Vector2(float(sgn), -1.0).normalized()
		var n := Vector2(-d.y, d.x)
		var tip := c + d * s
		var hilt := c - d * s * 0.72
		ci.draw_line(hilt, tip, DARK, maxf(4.0, s * 0.3), true)
		ci.draw_line(hilt, tip, col, maxf(2.0, s * 0.16), true)
		var g := c - d * s * 0.3
		ci.draw_line(g - n * s * 0.34, g + n * s * 0.34, DARK, maxf(4.0, s * 0.28), true)
		ci.draw_line(g - n * s * 0.34, g + n * s * 0.34, UiStyle.GOLD, maxf(2.0, s * 0.14), true)
