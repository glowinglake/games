class_name HudStatus
extends RefCounted
## Status badges of the player block: a round bronze badge, a drawn glyph for each status id, and a clock sweep for the time left.
## Ids: burn freeze poison shock slow stun atk_up def_up speed_up regen armor haste rage. Other ids get a generic badge with letters.

const IDS := ["burn", "freeze", "poison", "shock", "slow", "stun", "atk_up", "def_up", "speed_up", "regen", "armor", "haste", "rage"]
const DEBUFFS := ["burn", "freeze", "poison", "shock", "slow", "stun"]
const COLORS := {
	"burn": Color(1.0, 0.48, 0.14), "freeze": Color(0.62, 0.9, 1.0), "poison": Color(0.5, 0.9, 0.3), "shock": Color(1.0, 0.9, 0.3),
	"slow": Color(0.62, 0.72, 0.95), "stun": Color(1.0, 0.88, 0.5), "atk_up": Color(1.0, 0.42, 0.28), "def_up": Color(0.5, 0.74, 1.0),
	"speed_up": Color(0.55, 0.95, 0.6), "regen": Color(0.45, 0.95, 0.55), "armor": Color(0.85, 0.82, 0.74), "haste": Color(0.62, 0.95, 1.0),
	"rage": Color(1.0, 0.3, 0.22),
}

static func known(id: String) -> bool:
	return IDS.has(id)

static func is_debuff(id: String) -> bool:
	return DEBUFFS.has(id)

static func color_of(id: String) -> Color:
	return COLORS.get(id, Color(0.8, 0.76, 0.68))

## Up to two letters for an unknown id: "fire_ward" -> "FW", "cursed" -> "CU".
static func letters(id: String) -> String:
	var parts := id.split("_")
	if parts.size() >= 2 and parts[0] != "" and parts[1] != "":
		return (parts[0].substr(0, 1) + parts[1].substr(0, 1)).to_upper()
	return id.substr(0, 2).to_upper()

## Draws one badge. c = center, r = radius, frac = time left as 0..1 (negative = until removed), t = animation time.
static func draw(ci: CanvasItem, id: String, c: Vector2, r: float, frac: float, t: float) -> void:
	var col := color_of(id)
	var bad := is_debuff(id)
	var rim_hi := Color(0.9, 0.42, 0.4) if bad else UiStyle.BRONZE_HI
	var rim_lo := Color(0.35, 0.08, 0.1) if bad else UiStyle.BRONZE_MID
	ci.draw_circle(c + Vector2(2, 3), r + 1.5, Color(0, 0, 0, 0.5))
	ci.draw_circle(c, r + 1.0, rim_lo.darkened(0.4))
	ci.draw_circle(c, r, Color(col.r * 0.22, col.g * 0.2, col.b * 0.2).lerp(Color(0.05, 0.035, 0.03), 0.55))
	ci.draw_circle(c + Vector2(0, -r * 0.35), r * 0.62, Color(col.r, col.g, col.b, 0.09))
	var g := r * 0.72
	if known(id):
		_glyph(ci, id, c, g, col, t)
	else:
		UiStyle.text(ci, "ui_bold", Vector2(c.x, c.y + r * 0.3), letters(id), int(r * 0.9), col, UiStyle.HALIGN_CENTER, r * 1.5, 2)
	if frac >= 0.0:
		var k := clampf(frac, 0.0, 1.0)
		HudDraw.pie(ci, c, r - 1.0, k * TAU, TAU, Color(0.0, 0.0, 0.0, 0.58))
		HudDraw.ring(ci, c, r - 1.2, 0.0, k * TAU, rim_hi, 3.0)
		if k < 0.2:
			var p := 0.5 + 0.5 * sin(t * 14.0)
			ci.draw_arc(c, r + 3.0, 0.0, TAU, 32, Color(1.0, 0.9, 0.7, 0.25 + 0.4 * p), 2.0, true)
	else:
		ci.draw_arc(c, r - 1.2, 0.0, TAU, 32, rim_hi, 3.0, true)

static func _poly(ci: CanvasItem, c: Vector2, g: float, pts: Array, col: Color) -> void:
	var out := PackedVector2Array()
	for p in pts:
		var v: Vector2 = p
		out.append(c + v * g)
	ci.draw_colored_polygon(out, col)

static func _line(ci: CanvasItem, c: Vector2, g: float, a: Vector2, b: Vector2, col: Color, w: float) -> void:
	ci.draw_line(c + a * g, c + b * g, col, w, true)

static func _glyph(ci: CanvasItem, id: String, c: Vector2, g: float, col: Color, t: float) -> void:
	var hi := col.lerp(Color(1, 1, 1), 0.55)
	var dark := col.darkened(0.45)
	var lw := maxf(2.0, g * 0.2)
	match id:
		"burn":
			var f := 1.0 + 0.07 * sin(t * 11.0)
			_poly(ci, c, g, [Vector2(0.05, -1.05 * f), Vector2(0.45, -0.4), Vector2(0.68, 0.1), Vector2(0.55, 0.62), Vector2(0.22, 0.98), Vector2(-0.22, 0.98), Vector2(-0.55, 0.62), Vector2(-0.68, 0.12), Vector2(-0.4, -0.15), Vector2(-0.3, -0.55), Vector2(-0.12, -0.28)], col)
			_poly(ci, c + Vector2(0, g * 0.25), g * 0.6, [Vector2(0.0, -0.9), Vector2(0.45, -0.1), Vector2(0.55, 0.45), Vector2(0.2, 0.9), Vector2(-0.2, 0.9), Vector2(-0.55, 0.45), Vector2(-0.4, -0.1)], Color(1.0, 0.88, 0.4))
		"freeze":
			for i in 3:
				var a := i * PI / 3.0
				var d := Vector2(sin(a), -cos(a))
				ci.draw_line(c - d * g, c + d * g, col, lw * 0.8, true)
				for s in [-1.0, 1.0]:
					var e: Vector2 = d * g * float(s)
					var back: Vector2 = e * 0.62
					ci.draw_line(c + back, c + back + (e.rotated(0.9) * 0.28), hi, lw * 0.5, true)
					ci.draw_line(c + back, c + back + (e.rotated(-0.9) * 0.28), hi, lw * 0.5, true)
			ci.draw_circle(c, g * 0.2, hi)
		"poison":
			var pts := [Vector2(0.0, -1.05)]
			for i in 15:
				var a := -0.95 + float(i) / 14.0 * (PI + 1.9)
				pts.append(Vector2(cos(a) * 0.66, 0.3 + sin(a) * 0.66))
			_poly(ci, c, g, pts, col)
			ci.draw_circle(c + Vector2(-g * 0.22, g * 0.28), g * 0.13, Color(1, 1, 1, 0.75))
			ci.draw_circle(c + Vector2(g * 0.7, -g * 0.55), g * 0.13, hi)
			ci.draw_circle(c + Vector2(g * 0.9, -g * 0.15), g * 0.08, hi)
		"shock":
			_poly(ci, c, g, [Vector2(0.3, -1.05), Vector2(-0.52, 0.12), Vector2(-0.06, 0.12), Vector2(-0.34, 1.05), Vector2(0.56, -0.2), Vector2(0.1, -0.2)], col)
			_poly(ci, c, g * 0.6, [Vector2(0.3, -1.0), Vector2(-0.4, 0.05), Vector2(0.0, 0.05), Vector2(-0.2, 0.9), Vector2(0.4, -0.15), Vector2(0.05, -0.15)], Color(1, 1, 0.85, 0.7))
		"slow":
			_poly(ci, c, g, [Vector2(-0.62, -0.92), Vector2(0.62, -0.92), Vector2(0.0, -0.02)], col)
			_poly(ci, c, g, [Vector2(0.0, 0.02), Vector2(0.62, 0.92), Vector2(-0.62, 0.92)], col.darkened(0.15))
			_poly(ci, c, g, [Vector2(-0.18, 0.92), Vector2(0.18, 0.92), Vector2(0.0, 0.5)], hi)
			_line(ci, c, g, Vector2(-0.75, -0.98), Vector2(0.75, -0.98), hi, lw * 0.8)
			_line(ci, c, g, Vector2(-0.75, 0.98), Vector2(0.75, 0.98), hi, lw * 0.8)
		"stun":
			var pts := PackedVector2Array()
			for i in 26:
				var a := float(i) / 25.0 * PI * 3.2 + t * 4.0
				var rr := 0.12 + float(i) / 25.0 * 0.85
				pts.append(c + Vector2(cos(a), sin(a)) * rr * g)
			ci.draw_polyline(pts, col, lw * 0.75, true)
			for i in 3:
				var a2 := t * 3.0 + i * TAU / 3.0
				UiStyle.diamond(ci, c + Vector2(cos(a2), sin(a2)) * g * 1.02, g * 0.2, hi)
		"atk_up":
			_poly(ci, c + Vector2(-g * 0.12, 0), g, [Vector2(0.0, -1.05), Vector2(0.2, -0.7), Vector2(0.2, 0.28), Vector2(-0.2, 0.28), Vector2(-0.2, -0.7)], hi)
			_line(ci, c + Vector2(-g * 0.12, 0), g, Vector2(-0.52, 0.34), Vector2(0.52, 0.34), col, lw)
			_line(ci, c + Vector2(-g * 0.12, 0), g, Vector2(0.0, 0.34), Vector2(0.0, 0.98), col.darkened(0.2), lw)
			_poly(ci, c + Vector2(g * 0.62, g * 0.28), g, [Vector2(0.0, -0.46), Vector2(0.4, 0.04), Vector2(0.15, 0.04), Vector2(0.15, 0.46), Vector2(-0.15, 0.46), Vector2(-0.15, 0.04), Vector2(-0.4, 0.04)], Color(1.0, 0.85, 0.4))
		"def_up":
			_poly(ci, c, g, [Vector2(-0.78, -0.82), Vector2(0.0, -1.02), Vector2(0.78, -0.82), Vector2(0.72, 0.1), Vector2(0.0, 1.05), Vector2(-0.72, 0.1)], col)
			_poly(ci, c, g, [Vector2(0.0, -0.8), Vector2(0.58, -0.66), Vector2(0.54, 0.05), Vector2(0.0, 0.82), Vector2(-0.54, 0.05), Vector2(-0.58, -0.66)], dark)
			_poly(ci, c + Vector2(0, g * 0.02), g, [Vector2(0.0, -0.5), Vector2(0.4, 0.0), Vector2(0.16, 0.0), Vector2(0.16, 0.42), Vector2(-0.16, 0.42), Vector2(-0.16, 0.0), Vector2(-0.4, 0.0)], Color(1.0, 0.9, 0.5))
		"speed_up":
			for i in 3:
				var o := -0.55 + i * 0.5
				_poly(ci, c, g, [Vector2(-0.78 + i * 0.12, o + 0.42), Vector2(0.8 - i * 0.16, o - 0.12), Vector2(0.55 - i * 0.14, o + 0.14), Vector2(-0.6 + i * 0.12, o + 0.66)], col.lerp(hi, 0.25 * i))
		"regen":
			_poly(ci, c, g, [Vector2(-0.26, -0.98), Vector2(0.26, -0.98), Vector2(0.26, -0.26), Vector2(0.98, -0.26), Vector2(0.98, 0.26), Vector2(0.26, 0.26), Vector2(0.26, 0.98), Vector2(-0.26, 0.98), Vector2(-0.26, 0.26), Vector2(-0.98, 0.26), Vector2(-0.98, -0.26), Vector2(-0.26, -0.26)], col)
			_poly(ci, c, g * 0.5, [Vector2(-0.26, -0.98), Vector2(0.26, -0.98), Vector2(0.26, -0.26), Vector2(0.98, -0.26), Vector2(0.98, 0.26), Vector2(0.26, 0.26), Vector2(0.26, 0.98), Vector2(-0.26, 0.98), Vector2(-0.26, 0.26), Vector2(-0.98, 0.26), Vector2(-0.98, -0.26), Vector2(-0.26, -0.26)], Color(0.9, 1.0, 0.9, 0.55))
		"armor":
			_poly(ci, c, g, [Vector2(-0.98, -0.72), Vector2(-0.4, -0.95), Vector2(-0.22, -0.55), Vector2(0.22, -0.55), Vector2(0.4, -0.95), Vector2(0.98, -0.72), Vector2(0.8, -0.1), Vector2(0.62, 0.95), Vector2(-0.62, 0.95), Vector2(-0.8, -0.1)], col)
			_poly(ci, c, g, [Vector2(-0.14, -0.4), Vector2(0.14, -0.4), Vector2(0.14, 0.78), Vector2(-0.14, 0.78)], dark)
			_line(ci, c, g, Vector2(-0.5, 0.15), Vector2(0.5, 0.15), dark, lw * 0.6)
		"haste":
			for i in 2:
				var o2 := -0.62 + i * 0.7
				_poly(ci, c, g, [Vector2(o2, -0.92), Vector2(o2 + 0.62, 0.0), Vector2(o2, 0.92), Vector2(o2 + 0.32, 0.92), Vector2(o2 + 0.94, 0.0), Vector2(o2 + 0.32, -0.92)], col.lerp(hi, 0.3 * i))
		"rage":
			var pts2 := PackedVector2Array()
			for i in 16:
				var a3 := float(i) / 16.0 * TAU + t * 0.8
				var rr2 := 1.08 if i % 2 == 0 else 0.5
				pts2.append(c + Vector2(sin(a3), -cos(a3)) * rr2 * g)
			ci.draw_colored_polygon(pts2, col)
			ci.draw_circle(c, g * 0.32, Color(1.0, 0.88, 0.4))
		_:
			ci.draw_circle(c, g * 0.5, col)
