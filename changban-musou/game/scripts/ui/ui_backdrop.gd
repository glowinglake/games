class_name UiBackdrop
extends RefCounted
## Animated ink backdrop for the menus: dusk sky, a low sun, layered mountain ridges, drifting mist, rising embers.
## Drawn with plain canvas calls, no shader and no texture. Call draw() from the screen's _draw() before the content.

static func _h(i: int, k: float) -> float:
	return fposmod(sin(i * 12.9898 + k * 78.233) * 43758.5453, 1.0)

## mood: "title" (red dusk, big sun), "menu" (calmer, darker), "night" (blue ink, moon), "dim" (a dark veil only, for the pause menu).
static func draw(ci: CanvasItem, size: Vector2, t: float, mood := "menu") -> void:
	if mood == "dim":
		ci.draw_rect(Rect2(Vector2.ZERO, size), Color(0.02, 0.012, 0.01, 0.78))
		UiStyle.vignette(ci, size, 0.7)
		return
	var night := mood == "night"
	var title := mood == "title"
	var sky_top := Color(0.025, 0.03, 0.06) if night else Color(0.04, 0.025, 0.025)
	var sky_mid := Color(0.09, 0.12, 0.2) if night else (Color(0.36, 0.13, 0.07) if title else Color(0.22, 0.09, 0.06))
	var sky_low := Color(0.03, 0.035, 0.06) if night else Color(0.05, 0.03, 0.03)
	var hy := size.y * 0.64
	ci.draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), Vector2(size.x, hy), Vector2(0, hy)]), PackedColorArray([sky_top, sky_top, sky_mid, sky_mid]))
	ci.draw_polygon(PackedVector2Array([Vector2(0, hy), Vector2(size.x, hy), Vector2(size.x, size.y), Vector2(0, size.y)]), PackedColorArray([sky_mid, sky_mid, sky_low, sky_low]))
	# Sun or moon.
	var sc := Vector2(size.x * (0.70 if title else 0.78), size.y * (0.50 if title else 0.42))
	var sr := size.y * (0.17 if title else 0.09)
	var sun := Color(0.75, 0.85, 1.0) if night else Color(1.0, 0.62, 0.30)
	UiStyle.glow(ci, sc, sr * 4.2, Color(sun.r, sun.g, sun.b, 0.22), 9)
	ci.draw_circle(sc, sr, Color(sun.r, sun.g, sun.b, 0.92))
	ci.draw_circle(sc, sr * 0.92, Color(1.0, 0.9, 0.7, 0.5) if not night else Color(0.95, 0.97, 1.0, 0.5))
	# Ridges, far to near.
	var haze := Color(0.55, 0.22, 0.12) if not night else Color(0.18, 0.25, 0.40)
	var n := 5
	for i in n:
		var k := float(i) / (n - 1)
		var base := hy - size.y * 0.02 + size.y * (0.02 + 0.075 * i)
		var amp := size.y * (0.13 - 0.012 * i)
		var top_c := haze.lerp(Color(0.02, 0.012, 0.012), k * 0.92 + 0.05)
		var bot_c := haze.lerp(Color(0.015, 0.01, 0.01), minf(1.0, k * 0.92 + 0.35))
		_ridge(ci, size, base, amp, 1.1 + 0.55 * i, 1.7 * i + 0.4 + t * (0.004 + 0.003 * i), top_c, bot_c)
		# Mist after each ridge except the last.
		if i < n - 1:
			for j in 3:
				var mx := fposmod(size.x * (_h(i * 7 + j, 3.0)) + t * (6.0 + 5.0 * i) * (1.0 if j % 2 == 0 else -0.7), size.x * 1.4) - size.x * 0.2
				var my := base + size.y * 0.012 + _h(i + j * 11, 5.0) * size.y * 0.025
				ci.draw_set_transform(Vector2(mx, my), 0.0, Vector2(1.0, 0.16))
				UiStyle.glow(ci, Vector2.ZERO, size.x * (0.22 + 0.06 * j), Color(haze.r, haze.g, haze.b, 0.10 + 0.03 * k), 5)
				ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	# Embers.
	var cnt := 90 if title else 55
	for i in cnt:
		var spd := 22.0 + 60.0 * _h(i, 1.0)
		var y := size.y * 1.05 - fposmod(t * spd + _h(i, 2.0) * size.y * 1.1, size.y * 1.1)
		var x := size.x * _h(i, 3.0) + sin(t * (0.4 + _h(i, 4.0)) + i) * 28.0 + t * 9.0
		x = fposmod(x, size.x)
		var fl := 0.45 + 0.55 * absf(sin(t * (1.5 + 3.0 * _h(i, 5.0)) + i))
		var life := clampf(y / (size.y * 0.35), 0.0, 1.0)
		var r := 1.0 + 2.2 * _h(i, 6.0)
		var c := Color(1.0, 0.55 + 0.35 * _h(i, 7.0), 0.18, fl * life * 0.9) if not night else Color(0.7, 0.85, 1.0, fl * life * 0.8)
		ci.draw_circle(Vector2(x, y), r * 3.2, Color(c.r, c.g, c.b, c.a * 0.12))
		ci.draw_circle(Vector2(x, y), r, c)
	UiStyle.vignette(ci, size, 0.75)

static func _ridge(ci: CanvasItem, size: Vector2, base: float, amp: float, f: float, ph: float, top_c: Color, bot_c: Color) -> void:
	var n := 64
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	for i in n + 1:
		var u := float(i) / n * f
		var v := sin(u * TAU + ph) * 0.5 + sin(u * 13.1 + ph * 1.7) * 0.28 + sin(u * 27.3 + ph * 0.6) * 0.12
		var peak := 1.0 - absf(v) * 1.15
		pts.append(Vector2(size.x * i / n, base - amp * clampf(peak, -0.2, 1.0)))
		cols.append(top_c)
	pts.append(Vector2(size.x, size.y))
	cols.append(bot_c)
	pts.append(Vector2(0, size.y))
	cols.append(bot_c)
	ci.draw_polygon(pts, cols)

# ---------------------------------------------------------------- the title scene

## The living title scene (TitleScreen calls it with the identity transform): red dusk, a big sun with soft rays, five ridges that drift a
## few pixels like a camera (parallax), slow layered mist, three small pennants on far ridge tops, a large war banner at the left edge of the
## 1920x1080 stage, rising embers and sparks. All motion is a function of t. wind 0..1 unfurls the banner (the title uses it for its entrance).
static func draw_title(ci: CanvasItem, size: Vector2, t: float, wind := 1.0) -> void:
	var hy := size.y * 0.64
	var sky_top := Color(0.04, 0.025, 0.025)
	var sky_mid := Color(0.36, 0.13, 0.07)
	var sky_low := Color(0.05, 0.03, 0.03)
	ci.draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(size.x, 0), Vector2(size.x, hy), Vector2(0, hy)]), PackedColorArray([sky_top, sky_top, sky_mid, sky_mid]))
	ci.draw_polygon(PackedVector2Array([Vector2(0, hy), Vector2(size.x, hy), Vector2(size.x, size.y), Vector2(0, size.y)]), PackedColorArray([sky_mid, sky_mid, sky_low, sky_low]))
	var sc := Vector2(size.x * 0.70 + sin(t * 0.045) * 3.0, size.y * 0.50)
	var sr := size.y * 0.17
	var sun := Color(1.0, 0.62, 0.30)
	UiStyle.glow(ci, sc, sr * 4.2, Color(sun.r, sun.g, sun.b, 0.22 * (0.92 + 0.08 * sin(t * 0.7))), 9)
	ci.draw_circle(sc, sr, Color(sun.r, sun.g, sun.b, 0.92))
	ci.draw_circle(sc, sr * 0.92, Color(1.0, 0.9, 0.7, 0.5))
	_title_shafts(ci, size, sc, t)
	# Ridges, far to near. The banner stands between the fourth and the fifth.
	var haze := Color(0.55, 0.22, 0.12)
	var n := 5
	var pen_x := [[0.72, 0.80], [0.88, 0.97], [0.22, 0.32]]
	var pen_h := [104.0, 84.0, 112.0]
	var pen_r := [0, 1, 2]
	for i in n:
		var k := float(i) / (n - 1)
		var base := hy - size.y * 0.02 + size.y * (0.02 + 0.075 * i) + sin(t * 0.07 + i * 1.3) * (1.0 + 1.1 * i)
		var amp := size.y * (0.13 - 0.012 * i)
		var top_c := haze.lerp(Color(0.02, 0.012, 0.012), k * 0.92 + 0.05)
		var bot_c := haze.lerp(Color(0.015, 0.01, 0.01), minf(1.0, k * 0.92 + 0.35))
		var f := 1.1 + 0.55 * i
		var ph := 1.7 * i + 0.4 + t * (0.004 + 0.003 * i)
		var dx := sin(t * 0.045 + i * 0.9) * (3.0 + 4.5 * i)
		_ridge_shift(ci, size, base, amp, f, ph, top_c, bot_c, dx)
		# Pennants on the highest ridge top inside a range, so that they stand against the sky or the sun.
		for p in 3:
			if int(pen_r[p]) == i:
				var span: Array = pen_x[p]
				var px := _ridge_peak(size, base, amp, f, ph, dx, float(span[0]), float(span[1]))
				var foot := Vector2(px, _ridge_y(size, base, amp, f, ph, dx, px) + 3.0)
				UiBanner.pennant(ci, foot, float(pen_h[p]), t, Color(0.46, 0.06, 0.05), Color(haze.r, haze.g, haze.b, 0.34 - 0.08 * i), Vector2.ZERO, 1.7 * p)
		if i < n - 1:
			_title_mist(ci, size, i, base, haze, t)
		if i == n - 2:
			_title_banner(ci, size, t, wind)
	_title_fog(ci, size, t)
	_title_embers(ci, size, t)
	UiStyle.vignette(ci, size, 0.55)

## The ridge profile (0..1 high) at u, the same shape as _ridge uses.
static func _peak(u: float, ph: float) -> float:
	var v := sin(u * TAU + ph) * 0.5 + sin(u * 13.1 + ph * 1.7) * 0.28 + sin(u * 27.3 + ph * 0.6) * 0.12
	return clampf(1.0 - absf(v) * 1.15, -0.2, 1.0)

## _ridge with the whole profile shifted by dx pixels (a slow parallax drift). dx = 0 gives the same polygon as _ridge.
static func _ridge_shift(ci: CanvasItem, size: Vector2, base: float, amp: float, f: float, ph: float, top_c: Color, bot_c: Color, dx: float) -> void:
	var n := 64
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	for i in n + 1:
		var x := size.x * i / n
		pts.append(Vector2(x, _ridge_y(size, base, amp, f, ph, dx, x)))
		cols.append(top_c)
	pts.append(Vector2(size.x, size.y))
	cols.append(bot_c)
	pts.append(Vector2(0, size.y))
	cols.append(bot_c)
	ci.draw_polygon(pts, cols)

## Height of a shifted ridge at x. It is exact at the 64 sample points of the polygon and linear between them.
static func _ridge_y(size: Vector2, base: float, amp: float, f: float, ph: float, dx: float, x: float) -> float:
	var step := size.x / 64.0
	var i0 := floorf(x / step)
	var x0 := i0 * step
	var y0 := base - amp * _peak((x0 - dx) / size.x * f, ph)
	var y1 := base - amp * _peak((x0 + step - dx) / size.x * f, ph)
	return lerpf(y0, y1, (x - x0) / step)

## x of the highest sample point of a ridge between two fractions of the width.
static func _ridge_peak(size: Vector2, base: float, amp: float, f: float, ph: float, dx: float, a: float, b: float) -> float:
	var best_x := size.x * a
	var best_y := INF
	for i in range(int(a * 64.0), int(b * 64.0) + 1):
		var x := size.x * i / 64.0
		var y := _ridge_y(size, base, amp, f, ph, dx, x)
		if y < best_y:
			best_y = y
			best_x = x
	return best_x

## Wide soft rays from the sun. Slow, faint, and cut off by the ridges that are drawn over them.
static func _title_shafts(ci: CanvasItem, size: Vector2, sc: Vector2, t: float) -> void:
	var reach := size.x * 1.1
	for k in 9:
		var a := lerpf(-0.97, -0.03, float(k) / 8.0) * PI + sin(t * 0.03 + k * 1.9) * 0.025
		var w := (0.035 + 0.03 * _h(k, 8.0)) * (1.0 + 0.1 * sin(t * 0.2 + k))
		var al := 0.075 * (0.55 + 0.45 * sin(t * 0.23 + k * 1.7)) * (0.6 + 0.8 * _h(k, 9.0))
		var d0 := Vector2(cos(a), sin(a))
		var d1 := Vector2(cos(a - w), sin(a - w))
		var d2 := Vector2(cos(a + w), sin(a + w))
		var near := Color(1.0, 0.72, 0.38, al)
		var far := Color(1.0, 0.55, 0.25, 0.0)
		ci.draw_polygon(PackedVector2Array([sc + d0 * size.y * 0.1, sc + d1 * reach, sc + d2 * reach]), PackedColorArray([near, far, far]))
	# Two rays that fall behind the ridges, so that the mist seems lit.
	for k in 4:
		var a := lerpf(0.18, 0.82, float(k) / 3.0) * PI + sin(t * 0.04 + k) * 0.02
		var w := 0.04 + 0.02 * _h(k, 10.0)
		var al := 0.06 * (0.55 + 0.45 * sin(t * 0.19 + k * 2.3))
		var near := Color(1.0, 0.7, 0.35, al)
		var far := Color(1.0, 0.5, 0.2, 0.0)
		ci.draw_polygon(PackedVector2Array([sc, sc + Vector2(cos(a - w), sin(a - w)) * reach, sc + Vector2(cos(a + w), sin(a + w)) * reach]), PackedColorArray([near, far, far]))

## Slow mist after ridge i: five wide ellipses (the menu has three) that drift at half the speed.
static func _title_mist(ci: CanvasItem, size: Vector2, i: int, base: float, haze: Color, t: float) -> void:
	var k := float(i) / 4.0
	for j in 5:
		var dir := 1.0 if j % 2 == 0 else -0.7
		var mx := fposmod(size.x * _h(i * 7 + j, 3.0) + t * (2.6 + 2.2 * i) * dir, size.x * 1.5) - size.x * 0.25
		var my := base + size.y * 0.012 + _h(i + j * 11, 5.0) * size.y * 0.03
		var br := 0.85 + 0.15 * sin(t * 0.17 + i * 2.0 + j * 1.3)
		ci.draw_set_transform(Vector2(mx, my), 0.0, Vector2(1.0, 0.15))
		UiStyle.glow(ci, Vector2.ZERO, size.x * (0.20 + 0.05 * j), Color(haze.r, haze.g, haze.b, (0.10 + 0.035 * k) * br), 5)
		ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

## Low fog in front of the last ridge.
static func _title_fog(ci: CanvasItem, size: Vector2, t: float) -> void:
	for j in 3:
		var mx := fposmod(size.x * (0.1 + 0.4 * j) + t * 3.0 * (1.0 if j != 1 else -1.0), size.x * 1.4) - size.x * 0.2
		ci.draw_set_transform(Vector2(mx, size.y * (0.90 + 0.02 * j)), 0.0, Vector2(1.0, 0.12))
		UiStyle.glow(ci, Vector2.ZERO, size.x * 0.32, Color(0.5, 0.2, 0.1, 0.07), 5)
		ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

## The war banner at the left edge of the stage (stage x 100). The nearest ridge hides the foot of the pole.
static func _title_banner(ci: CanvasItem, size: Vector2, t: float, wind: float) -> void:
	var sx := floorf((size.x - UiStyle.STAGE.x) * 0.5) + 100.0
	var h := minf(size.y * 0.78, 840.0)
	var foot := Vector2(sx, size.y * 0.965)
	UiBanner.flag(ci, foot, h, 172.0, t, UiBanner.CLOTH, UiBanner.TRIM, "漢" if UiStyle.has_cjk() else "H", wind)

## Embers that rise slowly, and sparks that fly fast and die in a few seconds.
static func _title_embers(ci: CanvasItem, size: Vector2, t: float) -> void:
	for i in 150:
		var spd := 20.0 + 56.0 * _h(i, 1.0)
		var y := size.y * 1.05 - fposmod(t * spd + _h(i, 2.0) * size.y * 1.1, size.y * 1.1)
		var x := size.x * _h(i, 3.0) + sin(t * (0.4 + _h(i, 4.0)) + i) * 28.0 + t * 12.0
		x = fposmod(x, size.x)
		var fl := 0.45 + 0.55 * absf(sin(t * (1.5 + 3.0 * _h(i, 5.0)) + i))
		var life := clampf(y / (size.y * 0.35), 0.0, 1.0)
		var r := 1.0 + 2.2 * _h(i, 6.0)
		var c := Color(1.0, 0.55 + 0.35 * _h(i, 7.0), 0.18, fl * life * 0.9)
		ci.draw_circle(Vector2(x, y), r * 3.2, Color(c.r, c.g, c.b, c.a * 0.12))
		ci.draw_circle(Vector2(x, y), r, c)
	for i in 40:
		var life_t := 2.2 + 2.2 * _h(i, 11.0)
		var age := fposmod(t + _h(i, 12.0) * life_t, life_t)
		var u := age / life_t
		var ox := size.x * (0.04 + 0.92 * _h(i, 13.0))
		var oy := size.y * (0.80 + 0.2 * _h(i, 14.0))
		var vx := 30.0 + 70.0 * _h(i, 15.0)
		var vy := -(150.0 + 170.0 * _h(i, 16.0))
		var drag := 1.0 - exp(-age * 1.3)
		var p := Vector2(ox + vx * drag / 1.3 + sin(age * 6.0 + i) * 5.0, oy + vy * drag / 1.3)
		var dir := Vector2(vx, vy).normalized()
		var a := minf(1.0, age * 6.0) * pow(1.0 - u, 1.3) * (0.7 + 0.3 * sin(age * 23.0 + i * 2.0))
		ci.draw_line(p, p - dir * (6.0 + 8.0 * (1.0 - u)), Color(1.0, 0.62 - 0.3 * u, 0.2, a * 0.8), 2.2)
		ci.draw_circle(p, 6.0, Color(1.0, 0.55, 0.18, a * 0.2))
		ci.draw_circle(p, 2.0, Color(1.0, 0.92 - 0.3 * u, 0.55 - 0.3 * u, a))
