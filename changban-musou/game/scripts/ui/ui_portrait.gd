class_name UiPortrait
extends RefCounted
## Hero portraits. The artist's files are assets/ui/portraits/<hero id>.png (square) and <hero id>_full.png (tall, transparent).
## If a file is missing, a drawn placeholder with the kingdom color, a silhouette, and the family seal is shown instead.

static var _tex := {}

## Texture of a portrait or null. kind: "" (square face) or "_full" (tall figure).
static func texture(id: String, kind := "") -> Texture2D:
	var key := id + kind
	if _tex.has(key):
		return _tex[key]
	var path := "res://assets/ui/portraits/%s%s.png" % [id, kind]
	var tex: Texture2D = null
	if ResourceLoader.exists(path):
		tex = load(path) as Texture2D
	elif FileAccess.file_exists(path):
		var img := Image.load_from_file(path)
		if img != null:
			tex = ImageTexture.create_from_image(img)
	_tex[key] = tex
	return tex

static func has_art(id: String) -> bool:
	return texture(id) != null

## Draws the square portrait of a hero inside r (cropped to fill). hero is the hero data (may be empty). locked = dark silhouette with a lock mark.
## Does not draw a border: use UiStyle.panel or focus_box around it.
static func draw(ci: CanvasItem, r: Rect2, id: String, hero: Dictionary, locked := false, _t := 0.0) -> void:
	var tex := texture(id)
	var kc := UiStyle.kingdom_color(String(hero.get("kingdom", "")))
	if tex != null:
		var ts := tex.get_size()
		var side := minf(ts.x, ts.y)
		var src := Rect2((ts.x - side) * 0.5, 0.0, side, side)
		ci.draw_texture_rect_region(tex, r, src, Color(0.12, 0.12, 0.12) if locked else Color.WHITE)
		if locked:
			ci.draw_rect(r, Color(0.02, 0.015, 0.012, 0.55))
	else:
		_placeholder(ci, r, hero, kc, locked)
	if locked:
		_lock(ci, r.get_center(), minf(r.size.x, r.size.y) * 0.22)
	# A kingdom colored strip along the bottom.
	var sh := maxf(3.0, r.size.y * 0.035)
	UiStyle.quad(ci, r.position.x, r.end.y - sh, r.size.x, sh, 0.0, UiStyle.with_a(kc, 0.0 if locked else 1.0), UiStyle.with_a(kc, 0.35 if locked else 1.0))

static func _placeholder(ci: CanvasItem, r: Rect2, hero: Dictionary, kc: Color, locked: bool) -> void:
	var dim := 0.35 if locked else 1.0
	var top := Color(kc.r * 0.22, kc.g * 0.22, kc.b * 0.22).lerp(Color(0.02, 0.015, 0.012), 1.0 - dim)
	var bot := Color(kc.r * 0.55, kc.g * 0.55, kc.b * 0.55).lerp(Color(0.02, 0.015, 0.012), 1.0 - dim)
	UiStyle.quad(ci, r.position.x, r.position.y, r.size.x, r.size.y, 0.0, top, bot)
	var c := r.get_center()
	var s := minf(r.size.x, r.size.y)
	# Soft light behind the head.
	UiStyle.glow(ci, c + Vector2(0, -s * 0.08), s * 0.55, Color(1.0, 0.85, 0.6, 0.10 * dim), 6)
	# Silhouette: shoulders and head.
	var sil := Color(0.03, 0.022, 0.02, 0.92)
	# The shoulders are the upper part of a big circle, cut at the bottom edge of r (a circle would spill out of the portrait).
	var sc := c + Vector2(0, s * 0.62)
	var arc := PackedVector2Array()
	for i in 25:
		var a := PI + PI * i / 24.0
		arc.append(Vector2(sc.x + cos(a) * s * 0.46, minf(sc.y + sin(a) * s * 0.46, r.end.y)))
	ci.draw_colored_polygon(arc, sil)
	ci.draw_circle(c + Vector2(0, -s * 0.06), s * 0.17, sil)
	ci.draw_rect(Rect2(c.x - s * 0.06, c.y + s * 0.04, s * 0.12, s * 0.12), sil)
	# The family seal in the corner.
	var cn := String(hero.get("name_cn", ""))
	var glyph := cn.substr(0, 1) if (cn != "" and UiStyle.has_cjk()) else String(hero.get("name", "?")).substr(0, 1)
	UiStyle.seal(ci, Vector2(r.end.x - s * 0.17, r.position.y + s * 0.17), s * 0.22, glyph, Color(0.62, 0.08, 0.05, dim))

static func _lock(ci: CanvasItem, c: Vector2, s: float) -> void:
	var body := Rect2(c.x - s * 0.5, c.y - s * 0.1, s, s * 0.75)
	ci.draw_arc(Vector2(c.x, c.y - s * 0.1), s * 0.32, PI, TAU, 24, UiStyle.PAPER_DIM, maxf(2.0, s * 0.1), true)
	ci.draw_rect(body, UiStyle.PAPER_DIM)
	ci.draw_rect(Rect2(c.x - s * 0.06, c.y + s * 0.15, s * 0.12, s * 0.28), Color(0.06, 0.04, 0.03))
