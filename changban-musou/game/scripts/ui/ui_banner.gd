class_name UiBanner
extends RefCounted
## Cloth banners drawn in code, no texture, no shader. The cloth of a flag is a strip mesh: a row of vertical quads. The vertical offset
## of each quad edge follows a travelling sine wave that grows toward the free end, and each quad is shaded light or dark by the slope
## of the wave. Everything is a function of t, so a frame can be redrawn at any time. Used by the title scene (UiBackdrop.draw_title)
## and by the how-to-play diagrams.
##
## Coordinates are the ones that the caller draws in. origin is the offset that the caller's draw_set_transform uses (Vector2.ZERO when
## the caller has none): the glyph needs a transform of its own, and UiBanner puts the caller's transform back at the end.

const CLOTH := Color(0.58, 0.07, 0.06)
const TRIM := Color(0.96, 0.76, 0.36)

## Vertical wave of the cloth at u (0 at the pole, 1 at the free end), about -1.3 to 1.3. Multiply it by the amplitude in pixels.
static func wave(u: float, t: float, phase := 0.0) -> float:
	var gust := 0.84 + 0.16 * sin(t * 0.55 + phase)
	return pow(u, 1.2) * gust * (sin(u * 5.8 - t * 2.7 + phase) + 0.32 * sin(u * 12.4 - t * 4.3 + phase * 1.9 + 1.3))

## Color c mixed toward the haze color by haze.a (distance fog). No haze: c itself.
static func hazed(c: Color, haze: Color) -> Color:
	if haze.a <= 0.0:
		return c
	return c.lerp(Color(haze.r, haze.g, haze.b, c.a), haze.a)

## A flag on a pole. base is the foot of the pole, height the length of the pole, width the width of the cloth when the wind is full.
## wind 0..1: 0 = the cloth hangs narrow and still, 1 = it flies and waves fully. tail 0..1 cuts the lower edge toward the free end
## (1 = a triangular pennant). glyph is one character on the cloth (empty = none). haze fades the colors into the distance.
## cols is the number of quads of the cloth. phase moves the wave, so that flags side by side do not wave together.
static func flag(ci: CanvasItem, base: Vector2, height: float, width: float, t: float, col := CLOTH, trim := TRIM, glyph := "", wind := 1.0, haze := Color(0.0, 0.0, 0.0, 0.0), origin := Vector2.ZERO, cols := 18, phase := 0.0, tail := 0.0) -> void:
	var wk := clampf(wind, 0.0, 1.0)
	var hw := clampf(height * 0.0075, 1.4, 7.0)
	var top_y := base.y - height
	var cloth_top := top_y + height * 0.075
	var cloth_h := height * (0.56 if tail < 0.5 else 0.5)
	var amp := cloth_h * 0.068 * wk
	var wid := width * (0.42 + 0.58 * wk)
	var dark := Color(col.r * 0.38, col.g * 0.30, col.b * 0.35)
	var lite := Color(minf(1.0, col.r * 1.55 + 0.06), minf(1.0, col.g * 2.2 + 0.03), minf(1.0, col.b * 1.9 + 0.02))
	var tdark := Color(trim.r * 0.42, trim.g * 0.40, trim.b * 0.36)
	var tlite := Color(minf(1.0, trim.r * 1.04), minf(1.0, trim.g * 1.06), minf(1.0, trim.b * 1.12))
	var band := clampf(cloth_h * 0.032, 1.5, 16.0)
	# Vertices of the cloth. The top edge and the bottom edge have their own phase, so that the cloth twists a little.
	var xs := PackedFloat32Array()
	var tys := PackedFloat32Array()
	var bys := PackedFloat32Array()
	var shade := PackedFloat32Array()
	var x := base.x + hw * 0.6
	var step := wid / cols
	var prev_off := 0.0
	for i in cols + 1:
		var u := float(i) / cols
		var off_t := amp * wave(u, t, phase)
		var off_b := amp * 1.12 * wave(u, t, phase + 0.8)
		var cut := tail * u * cloth_h * 0.88
		if i > 0:
			var s := (off_t - prev_off) / step
			x += step / sqrt(1.0 + s * s)
		prev_off = off_t
		xs.append(x)
		tys.append(cloth_top + off_t)
		bys.append(cloth_top + cloth_h - cut + off_b)
	for i in cols + 1:
		var a := maxi(i - 1, 0)
		var b := mini(i + 1, cols)
		var sl := ((tys[b] + bys[b]) - (tys[a] + bys[a])) * 0.5 / maxf(1.0, xs[b] - xs[a])
		shade.append(clampf(0.5 - sl * 0.95, 0.0, 1.0))
	# Cloth: one quad per column, then the gold bands on top and bottom, gold columns at both ends.
	for j in cols:
		var edge := j == 0 or j == cols - 1
		var k0 := shade[j]
		var k1 := shade[j + 1]
		var f0 := hazed(tdark.lerp(tlite, k0) if edge else dark.lerp(lite, k0), haze)
		var f1 := hazed(tdark.lerp(tlite, k1) if edge else dark.lerp(lite, k1), haze)
		var g0 := Color(f0.r * 0.74, f0.g * 0.74, f0.b * 0.74, f0.a)
		var g1 := Color(f1.r * 0.74, f1.g * 0.74, f1.b * 0.74, f1.a)
		var q := PackedVector2Array([Vector2(xs[j], tys[j]), Vector2(xs[j + 1], tys[j + 1]), Vector2(xs[j + 1], bys[j + 1]), Vector2(xs[j], bys[j])])
		ci.draw_polygon(q, PackedColorArray([f0, f1, g1, g0]))
		if not edge and band >= 1.5:
			var b0 := hazed(tdark.lerp(tlite, k0), haze)
			var b1 := hazed(tdark.lerp(tlite, k1), haze)
			ci.draw_polygon(PackedVector2Array([Vector2(xs[j], tys[j]), Vector2(xs[j + 1], tys[j + 1]), Vector2(xs[j + 1], tys[j + 1] + band), Vector2(xs[j], tys[j] + band)]), PackedColorArray([b0, b1, b1, b0]))
			var c0 := Color(b0.r * 0.8, b0.g * 0.8, b0.b * 0.8, b0.a)
			var c1 := Color(b1.r * 0.8, b1.g * 0.8, b1.b * 0.8, b1.a)
			ci.draw_polygon(PackedVector2Array([Vector2(xs[j], bys[j] - band), Vector2(xs[j + 1], bys[j + 1] - band), Vector2(xs[j + 1], bys[j + 1]), Vector2(xs[j], bys[j])]), PackedColorArray([c0, c1, c1, c0]))
			if height > 300.0:
				var ia := hazed(tdark.lerp(tlite, k0), haze)
				ci.draw_line(Vector2(xs[j], tys[j] + band * 2.1), Vector2(xs[j + 1], tys[j + 1] + band * 2.1), Color(ia.r, ia.g, ia.b, 0.75), 1.4)
				ci.draw_line(Vector2(xs[j], bys[j] - band * 2.1), Vector2(xs[j + 1], bys[j + 1] - band * 2.1), Color(ia.r, ia.g, ia.b, 0.75), 1.4)
	# Fringe on the free edge.
	if height > 300.0 and tail < 0.5:
		var n := 11
		for m in n:
			var v := (float(m) + 0.5) / n
			var p := Vector2(xs[cols], lerpf(tys[cols], bys[cols], v))
			var sw := sin(t * 3.1 + m * 0.9 + phase) * 2.0
			var fc := hazed(tdark.lerp(tlite, shade[cols]), haze)
			ci.draw_line(p, p + Vector2(9.0 + sw, 3.5 + sw * 0.4), fc, 2.0)
	# The character on the cloth: a shear, so that the upright strokes stay upright and the cross strokes follow the wave.
	if glyph != "" and cloth_h > 60.0 and wk > 0.2:
		var mid := cols >> 1
		var cx := xs[mid]
		var cy := (tys[mid] + bys[mid]) * 0.5
		var ang := ((tys[mid + 1] + bys[mid + 1]) - (tys[mid - 1] + bys[mid - 1])) * 0.5 / maxf(1.0, xs[mid + 1] - xs[mid - 1])
		var gs := minf(wid * 0.34, cloth_h * 0.2)
		var kc := shade[mid]
		var gold := hazed(tdark.lerp(tlite, 0.72 + 0.28 * kc), haze)
		ci.draw_set_transform_matrix(Transform2D(Vector2(1.0, ang), Vector2(0.0, 1.0), origin + Vector2(cx, cy - cloth_h * 0.04)))
		ci.draw_arc(Vector2.ZERO, gs, 0.0, TAU, 48, Color(gold.r, gold.g, gold.b, 0.9), maxf(2.0, gs * 0.06), true)
		ci.draw_arc(Vector2.ZERO, gs * 0.87, 0.0, TAU, 48, Color(gold.r, gold.g, gold.b, 0.4), 1.3, true)
		UiStyle.text(ci, "title", Vector2(0.0, gs * 0.46), glyph, int(gs * 1.4), gold, UiStyle.HALIGN_CENTER, -1.0, 0, 2, Color(0.12, 0.01, 0.01, gold.a))
		ci.draw_set_transform(origin, 0.0, Vector2.ONE)
	_pole(ci, base, height, hw, cloth_top, cloth_h, t, phase, haze, tail < 0.5)

## A small triangular pennant on a short pole (far away, hazy).
static func pennant(ci: CanvasItem, base: Vector2, height: float, t: float, col := CLOTH, haze := Color(0.0, 0.0, 0.0, 0.0), origin := Vector2.ZERO, phase := 0.0) -> void:
	flag(ci, base, height, height * 0.62, t, col, TRIM, "", 1.0, haze, origin, 8, phase, 0.85)

## The bronze pole with two bands at the cloth, a spearhead on top, and a red tassel that swings in the wind.
static func _pole(ci: CanvasItem, base: Vector2, height: float, hw: float, cloth_top: float, cloth_h: float, t: float, phase: float, haze: Color, rich: bool) -> void:
	var x := base.x
	var top_y := base.y - height
	var lo := hazed(Color(UiStyle.BRONZE_LO.r * 1.3, UiStyle.BRONZE_LO.g * 1.3, UiStyle.BRONZE_LO.b * 1.3), haze)
	var mid := hazed(UiStyle.BRONZE_MID, haze)
	var hi := hazed(UiStyle.BRONZE_HI, haze)
	var hb := hw * 1.25
	var xm := x + hw * 0.25
	ci.draw_polygon(PackedVector2Array([Vector2(x - hw, top_y), Vector2(xm, top_y), Vector2(xm + (hb - hw) * 0.3, base.y), Vector2(x - hb, base.y)]), PackedColorArray([lo, hi, mid, lo]))
	ci.draw_polygon(PackedVector2Array([Vector2(xm, top_y), Vector2(x + hw, top_y), Vector2(x + hb, base.y), Vector2(xm + (hb - hw) * 0.3, base.y)]), PackedColorArray([hi, lo, lo, mid]))
	# Bands where the cloth is tied.
	var bh := maxf(2.0, hw * 0.9)
	for n in 2:
		var by := cloth_top + cloth_h * n - bh * 0.5
		ci.draw_rect(Rect2(x - hw * 1.45, by, hw * 2.9, bh), mid)
		ci.draw_rect(Rect2(x - hw * 1.45, by, hw * 2.9, bh * 0.4), hi)
	# Spearhead and ball.
	var sh := height * 0.085
	ci.draw_polygon(PackedVector2Array([Vector2(x, top_y - sh), Vector2(x + hw * 1.9, top_y - sh * 0.35), Vector2(x + hw * 0.9, top_y), Vector2(x - hw * 0.9, top_y), Vector2(x - hw * 1.9, top_y - sh * 0.35)]), PackedColorArray([hi, mid, lo, lo, lo]))
	ci.draw_polygon(PackedVector2Array([Vector2(x, top_y - sh), Vector2(x + hw * 1.9, top_y - sh * 0.35), Vector2(x + hw * 0.9, top_y), Vector2(x, top_y)]), PackedColorArray([hi, hi, mid, mid]))
	ci.draw_circle(Vector2(x, top_y + hw * 0.6), hw * 1.45, lo)
	ci.draw_circle(Vector2(x - hw * 0.2, top_y + hw * 0.4), hw * 1.05, mid)
	ci.draw_circle(Vector2(x - hw * 0.4, top_y + hw * 0.2), hw * 0.5, hi)
	if not rich:
		return
	# Tassel: five red threads that swing a little behind the wave.
	var red := hazed(Color(0.72, 0.10, 0.07), haze)
	var redd := hazed(Color(0.36, 0.04, 0.04), haze)
	var tl := height * 0.075
	for k in 5:
		var sw := sin(t * 2.6 - 0.8 + k * 0.35 + phase) * tl * 0.16 + tl * 0.10
		var p0 := Vector2(x + (k - 2) * hw * 0.28, top_y + hw * 1.6)
		var p1 := p0 + Vector2(sw * 0.6, tl * 0.55)
		var p2 := p0 + Vector2(sw, tl * (0.9 + 0.05 * k))
		ci.draw_polyline(PackedVector2Array([p0, p1, p2]), redd if k % 2 == 0 else red, maxf(1.6, hw * 0.45))
	ci.draw_circle(Vector2(x, top_y + hw * 1.6), hw * 0.7, hi)
