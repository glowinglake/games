class_name HudNotices
extends RefCounted
## Messages on the screen: event banners (a queue, 3 s each, never two at once), toasts under the K.O. block (up to 4, 3 s each)
## and the dialogue panel (a queue, the line is typed out at 35 characters per second).

const BANNER_TIME := 3.0
const MS_TIME := 3.4
const MAX_WAIT := 4
const TOAST_TIME := 3.0
const MAX_TOASTS := 4
const TOAST_H := 46.0
const TOAST_GAP := 10.0
const TYPE_SPEED := 35.0
## Narrow and at most 2 lines: about a third of the screen width, at the top.
const DIALOG_W := 740.0
const DIALOG_H := 156.0
const MAX_LINES := 2

## Banner now: {} or {"title","sub","kind","t","dur"}
var banner_now := {}
var banner_wait: Array[Dictionary] = []
## Toasts now (oldest first): {"text","kind","t","y"}
var toasts: Array[Dictionary] = []
## Dialogue line now: {} or {"en","cn","hero","team","text","time","t"}
var line_now := {}
var line_wait: Array[Dictionary] = []
var typed := 0.0

var _line_fit := {}
var _line_key := ""

func clear() -> void:
	banner_now = {}
	banner_wait = []
	toasts = []
	line_now = {}
	line_wait = []
	typed = 0.0
	_line_fit = {}
	_line_key = ""

# ---------------------------------------------------------------- queues

func banner(title: String, sub: String, kind: String, title_cn := "", sub_cn := "") -> void:
	_push_banner({"title": title, "title_cn": title_cn, "sub": sub, "sub_cn": sub_cn, "kind": kind, "t": 0.0, "dur": 4.2 if title == "Victory" else BANNER_TIME})

## K.O. milestone: goes before the other waiting banners, but never interrupts the one on the screen.
func milestone(n: int) -> void:
	var rec := {"title": str(n), "sub": "", "kind": "ms", "t": 0.0, "dur": MS_TIME}
	if banner_now.size() == 0:
		banner_now = rec
		return
	var at := 0
	while at < banner_wait.size() and String(banner_wait[at]["kind"]) == "ms":
		at += 1
	banner_wait.insert(at, rec)
	_trim_banners()

func _push_banner(rec: Dictionary) -> void:
	if banner_now.size() == 0:
		banner_now = rec
		return
	banner_wait.append(rec)
	_trim_banners()

func _trim_banners() -> void:
	while banner_wait.size() > MAX_WAIT:
		var at := banner_wait.size() - 1
		while at > 0 and String(banner_wait[at]["kind"]) == "ms":
			at -= 1
		banner_wait.remove_at(at)

func toast(text: String, kind: String, text_cn := "") -> void:
	var shown := UiText.pick(text, text_cn)
	for tt in toasts:
		if String(tt["text"]) == shown and float(tt["t"]) < 1.0:
			tt["t"] = 0.0
			return
	toasts.append({"text": shown, "kind": kind, "t": 0.0, "y": float(toasts.size()) * (TOAST_H + TOAST_GAP)})
	while toasts.size() > MAX_TOASTS:
		toasts.remove_at(0)

## speaker: {"name", "name_cn", "hero", "team"}
func say(speaker: Dictionary, text: String, time: float, text_cn := "") -> void:
	var nm := HudDraw.speaker_names(speaker)
	var rec := {"en": String(nm[0]), "cn": String(nm[1]), "hero": String(speaker.get("hero", "")),
		"team": int(speaker.get("team", 1)), "text": text, "text_cn": text_cn, "time": maxf(time, 0.5), "t": 0.0}
	if line_now.size() == 0:
		_start_line(rec)
		return
	line_wait.append(rec)
	while line_wait.size() > MAX_WAIT:
		line_wait.remove_at(0)

func _start_line(rec: Dictionary) -> void:
	line_now = rec
	typed = 0.0
	_line_key = ""

## Seconds that a line stays: its time, but at least the typing time and a short read.
static func line_secs(rec: Dictionary) -> float:
	return maxf(float(rec["time"]), String(rec["text"]).length() / TYPE_SPEED + 0.9)

func tick(dt: float) -> void:
	if banner_now.size() > 0:
		banner_now["t"] = float(banner_now["t"]) + dt
		if float(banner_now["t"]) >= float(banner_now["dur"]):
			banner_now = {}
			if banner_wait.size() > 0:
				banner_now = banner_wait[0]
				banner_wait.remove_at(0)
	var keep: Array[Dictionary] = []
	for tt in toasts:
		tt["t"] = float(tt["t"]) + dt
		if float(tt["t"]) < TOAST_TIME:
			keep.append(tt)
	toasts = keep
	for i in toasts.size():
		var goal := float(i) * (TOAST_H + TOAST_GAP)
		toasts[i]["y"] = lerpf(float(toasts[i]["y"]), goal, 1.0 - exp(-12.0 * dt))
	if line_now.size() > 0:
		line_now["t"] = float(line_now["t"]) + dt
		typed += TYPE_SPEED * dt
		if float(line_now["t"]) >= line_secs(line_now):
			line_now = {}
			if line_wait.size() > 0:
				_start_line(line_wait[0])
				line_wait.remove_at(0)

# ---------------------------------------------------------------- banner

static func kind_color(kind: String) -> Color:
	if kind == "good":
		return UiStyle.JADE
	if kind == "warn":
		return UiStyle.WARN
	if kind == "bad":
		return Color(1.0, 0.36, 0.28)
	return Color(1.0, 0.86, 0.45)

static func cn_title(title: String) -> String:
	if title == "Victory":
		return "勝利"
	return ""

func draw_banner(ci: CanvasItem, z: Vector2, _t: float) -> void:
	if banner_now.size() == 0:
		return
	var t := float(banner_now["t"])
	var dur := float(banner_now["dur"])
	var kind := String(banner_now["kind"])
	var ms := kind == "ms"
	var col := kind_color(kind)
	var a := clampf(t / 0.18, 0.0, 1.0) * (1.0 - smoothstep(dur - 0.6, dur, t))
	var e := maxf(1.0 - pow(1.0 - clampf(t / 0.35, 0.0, 1.0), 3.0), 0.03)
	var sc := lerpf(2.1 if ms else 1.7, 1.0, e)
	var cx := z.x * 0.5
	var cy := z.y * 0.2
	var bh := 190.0 if ms else 170.0
	var dark := Color(0.03, 0.02, 0.015, 0.72 * a)
	var clear_col := Color(0, 0, 0, 0)
	ci.draw_polygon(PackedVector2Array([Vector2(0, cy - bh * 0.5), Vector2(cx, cy - bh * 0.5), Vector2(cx, cy + bh * 0.5), Vector2(0, cy + bh * 0.5)]), PackedColorArray([clear_col, dark, dark, clear_col]))
	ci.draw_polygon(PackedVector2Array([Vector2(cx, cy - bh * 0.5), Vector2(z.x, cy - bh * 0.5), Vector2(z.x, cy + bh * 0.5), Vector2(cx, cy + bh * 0.5)]), PackedColorArray([dark, clear_col, clear_col, dark]))
	for sgn in [-1.0, 1.0]:
		var ly: float = cy + float(sgn) * bh * 0.5
		var half := z.x * 0.4 * e
		UiStyle.rule(ci, cx - half, cx + half, ly, Color(col.r, col.g, col.b, a), 2.5)
	if t < 0.6:
		var f := 1.0 - t / 0.6
		for i in 6:
			ci.draw_circle(Vector2(cx, cy), 40.0 + i * 46.0 * (1.0 - f * 0.5), Color(col.r, col.g, col.b, 0.07 * f))
	var title := String(banner_now["title"])
	var t_cn := String(banner_now.get("title_cn", ""))
	var sub := String(banner_now["sub"])
	var s_cn := String(banner_now.get("sub_cn", ""))
	var want_cn := UiText.want_cn()
	var lang := String(Profile.setting("name_lang"))
	if ms:
		title = _ms_title(int(title))
		sub = ("%s K.O. · 勢不可擋" % String(banner_now["title"])) if want_cn else "UNSTOPPABLE"
	elif t_cn != "" and want_cn:
		var use_sub := s_cn if s_cn != "" else sub
		sub = (title + (" · " + use_sub if use_sub != "" else "")) if lang == "both" else use_sub
		title = t_cn
	elif cn_title(title) != "" and want_cn:
		sub = (title.to_upper() if sub == "" else sub) if lang == "both" else sub
		title = cn_title(title)
	var size := 112 if ms else (104 if title.length() <= 12 else (84 if title.length() <= 20 else 66))
	ci.draw_set_transform(Vector2(cx, cy), 0.0, Vector2(sc, sc))
	UiStyle.text(ci, "title", Vector2(0, 30.0 if ms else 26.0), title, size, Color(col.r, col.g, col.b, a), UiStyle.HALIGN_CENTER, minf(z.x * 0.62, 1250.0), 10, 5, Color(col.r * 0.4, col.g * 0.3, col.b * 0.2, a))
	ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	if sub != "":
		UiStyle.text(ci, "serif", Vector2(cx, cy + (82.0 if ms else 72.0)), sub, 26, Color(0.96, 0.92, 0.82, a * 0.95), UiStyle.HALIGN_CENTER, z.x * 0.6, 4)

func _ms_title(n: int) -> String:
	if not UiText.want_cn():
		return "%d K.O." % n
	return _cn_num(n)

static func _cn_num(n: int) -> String:
	var d := ["", "一", "二", "三", "四", "五", "六", "七", "八", "九"]
	var h := floori(n / 100.0)
	if n == 1000:
		return "千人斬"
	if h >= 1 and h <= 9:
		return ("" if h == 1 else String(d[h])) + "百人斬"
	return "%d人斬" % n

# ---------------------------------------------------------------- toasts

static func toast_color(kind: String) -> Color:
	if kind == "good":
		return Color(0.5, 0.92, 0.52)
	if kind == "warn":
		return Color(1.0, 0.66, 0.26)
	if kind == "bad":
		return Color(0.95, 0.3, 0.24)
	if kind == "loot":
		return Color(1.0, 0.84, 0.38)
	return Color(0.6, 0.82, 1.0)

## right_x = the right edge, top_y = top of the first toast.
func draw_toasts(ci: CanvasItem, right_x: float, top_y: float) -> void:
	for tt in toasts:
		var t := float(tt["t"])
		var a := clampf(t / 0.2, 0.0, 1.0) * (1.0 - smoothstep(TOAST_TIME - 0.5, TOAST_TIME, t))
		var e := 1.0 - pow(1.0 - clampf(t / 0.3, 0.0, 1.0), 3.0)
		var col := toast_color(String(tt["kind"]))
		var text := String(tt["text"])
		var tw := minf(UiStyle.text_w("ui", text, 22), 400.0)
		var w := tw + 66.0
		var x := right_x - w + (1.0 - e) * 70.0
		var y := top_y + float(tt["y"])
		var r := Rect2(x, y, w, TOAST_H)
		HudDraw.plate(ci, r, col, a, 8.0)
		var dc := Vector2(x + 26.0, y + TOAST_H * 0.5)
		UiStyle.glow(ci, dc, 15.0, Color(col.r, col.g, col.b, 0.5 * a), 5)
		ci.draw_circle(dc, 7.0, Color(0, 0, 0, 0.7 * a))
		ci.draw_circle(dc, 5.2, Color(col.r, col.g, col.b, a))
		ci.draw_circle(dc + Vector2(-1.4, -1.6), 1.7, Color(1, 1, 1, 0.7 * a))
		UiStyle.text(ci, "ui", Vector2(x + 46.0, y + 31.0), text, 22, Color(0.97, 0.94, 0.88, a), UiStyle.HALIGN_LEFT, w - 62.0, 2)

# ---------------------------------------------------------------- dialogue

## The visible lines for the line now at a given typing position (testable): the first n characters over the wrapped lines.
static func typed_lines(lines: PackedStringArray, n: int) -> PackedStringArray:
	var out := PackedStringArray()
	var left := n
	for l in lines:
		var s := String(l)
		if left <= 0:
			break
		out.append(s.substr(0, left))
		left -= s.length()
	return out

## cx = center x, top = the top edge of the panel. The panel sits at the top of the screen so that the hero in the middle stays free.
func draw_dialogue(ci: CanvasItem, cx: float, top: float, t: float) -> void:
	if line_now.size() == 0:
		return
	var age := float(line_now["t"])
	var total := line_secs(line_now)
	var a := clampf(age / 0.2, 0.0, 1.0) * (1.0 - smoothstep(total - 0.3, total, age))
	var e := 1.0 - pow(1.0 - clampf(age / 0.3, 0.0, 1.0), 3.0)
	var x0 := cx - DIALOG_W * 0.5
	var y0 := top - (1.0 - e) * 26.0
	var r := Rect2(x0, y0, DIALOG_W, DIALOG_H)
	var team := int(line_now["team"])
	var accent := Profile.team_color(team)
	UiStyle.panel(ci, r, "", UiStyle.with_a(accent.lerp(UiStyle.BRONZE_MID, 0.45), a), 0.9 * a)
	var pr := Rect2(x0 + 18.0, y0 + 20.0, 92.0, 92.0)
	_portrait(ci, pr, line_now, accent, a, t)
	var tx := x0 + 130.0
	var tw := DIALOG_W - 130.0 - 26.0
	HudDraw.name_pair(ci, tx, y0 + 40.0, String(line_now["en"]), String(line_now["cn"]), 24, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, a), tw - 40.0, 3, false)
	UiStyle.rule(ci, tx, tx + tw, y0 + 50.0, Color(UiStyle.BRONZE_HI.r, UiStyle.BRONZE_HI.g, UiStyle.BRONZE_HI.b, a), 1.4)
	var pair := UiText.prose(String(line_now["text"]), String(line_now.get("text_cn", "")))
	var main_txt := String(pair[0])
	var sub_txt := String(pair[1])
	var key := main_txt + "|" + sub_txt
	if _line_key != key:
		_line_key = key
		_line_fit = HudDraw.para_fit("ui", main_txt, 24, tw, MAX_LINES)
	var sz := int(_line_fit["size"])
	var lh := roundf(sz * 1.24)
	var lines := typed_lines(_line_fit["lines"], int(typed))
	var f := UiStyle.font("ui")
	var base := y0 + 56.0 + (lh - f.get_height(sz)) * 0.5 + f.get_ascent(sz)
	for i in lines.size():
		UiStyle.text(ci, "ui", Vector2(tx, base + i * lh), String(lines[i]), sz, Color(0.97, 0.94, 0.88, a), UiStyle.HALIGN_LEFT, tw)
	if sub_txt != "":
		UiStyle.text(ci, "ui", Vector2(tx, y0 + DIALOG_H - 18.0), sub_txt, 17, Color(0.84, 0.80, 0.72, a * 0.88), UiStyle.HALIGN_LEFT, tw)
	if typed >= main_txt.length() and line_wait.size() > 0:
		var p := 0.5 + 0.5 * sin(t * 6.0)
		UiStyle.diamond(ci, Vector2(r.end.x - 24.0, r.end.y - 20.0), 5.0, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, a * (0.4 + 0.6 * p)))

func _portrait(ci: CanvasItem, pr: Rect2, rec: Dictionary, accent: Color, a: float, t: float) -> void:
	ci.draw_rect(pr.grow(5.0), Color(0, 0, 0, 0.7 * a))
	var hero := String(rec["hero"])
	if hero != "":
		UiPortrait.draw(ci, pr, hero, GameData.hero(hero), false, t)
	else:
		_placeholder(ci, pr, rec, accent)
	ci.draw_rect(pr.grow(5.0), UiStyle.with_a(UiStyle.BRONZE_HI, 0.95 * a), false, 2.0)
	ci.draw_rect(pr.grow(8.0), UiStyle.with_a(UiStyle.BRONZE_MID, 0.5 * a), false, 1.0)
	if a < 0.99:
		ci.draw_rect(pr.grow(5.0), Color(0.03, 0.02, 0.02, 1.0 - a))

func _placeholder(ci: CanvasItem, pr: Rect2, rec: Dictionary, accent: Color) -> void:
	UiStyle.quad(ci, pr.position.x, pr.position.y, pr.size.x, pr.size.y, 0.0, Color(accent.r * 0.25, accent.g * 0.25, accent.b * 0.25), Color(accent.r * 0.6, accent.g * 0.6, accent.b * 0.6))
	var c := pr.get_center()
	var s := pr.size.x
	UiStyle.glow(ci, c + Vector2(0, -s * 0.08), s * 0.55, Color(1.0, 0.85, 0.6, 0.12), 6)
	var sil := Color(0.03, 0.022, 0.02, 0.92)
	var shoulders := PackedVector2Array()
	for i in 21:
		var a := PI + PI * i / 20.0
		shoulders.append(Vector2(c.x + cos(a) * s * 0.46, pr.end.y + sin(a) * s * 0.4))
	ci.draw_colored_polygon(shoulders, sil)
	ci.draw_circle(c + Vector2(0, -s * 0.06), s * 0.17, sil)
	ci.draw_rect(Rect2(c.x - s * 0.06, c.y + s * 0.04, s * 0.12, s * 0.12), sil)
	var cn := String(rec["cn"])
	var en := String(rec["en"])
	var glyph := cn.substr(0, 1) if (cn != "" and UiStyle.has_cjk()) else en.substr(0, 1).to_upper()
	if glyph != "":
		UiStyle.seal(ci, Vector2(pr.end.x - s * 0.17, pr.position.y + s * 0.17), s * 0.26, glyph)
