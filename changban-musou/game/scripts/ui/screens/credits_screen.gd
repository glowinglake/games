class_name CreditsScreen
extends UiScreen
## Credits: a centered scroll panel. A built-in block (game, team, sections) first, then res://assets/CREDITS.md (markdown, written by
## other agents and append-only). The text scrolls up slowly. Up, Down, the stick, the wheel, and Q E scroll by hand and pause the
## auto scroll for 3 s. Lines fade at the top and bottom edge and are never drawn outside the panel. When the end is reached it starts again.
## ctx: {} (optional: markdown: String, used instead of the file, for previews and tests). Back: Esc, B, right click, or the Back button.

const PANEL := Rect2(460.0, 206.0, 1000.0, 780.0)
const BOX := Rect2(500.0, 236.0, 920.0, 720.0)
const TEXT_W := 860.0
const FADE := 64.0
const AUTO_SPEED := 40.0
const HAND_SPEED := 480.0
const PAUSE_TIME := 3.0
const START := -90.0
const MIN_SCROLL := -140.0
const CREDITS_PATH := "res://assets/CREDITS.md"

var _rows: Array = []
var _total := 0.0
var _scroll := START
var _pause := 0.0
var _at_end := false

func on_open() -> void:
	backdrop = "ink"
	var md := ""
	if ctx.has("markdown"):
		md = String(ctx["markdown"])
	elif FileAccess.file_exists(CREDITS_PATH):
		md = FileAccess.get_file_as_string(CREDITS_PATH)
	var list := builtin()
	var extra := parse(md)
	if extra.size() > 0:
		list.append({"kind": "gap", "text": ""})
		if String(extra[0]["kind"]) == "line":
			list.append({"kind": "head", "text": "Assets and licenses"})
		list.append_array(extra)
	list.append({"kind": "gap", "text": ""})
	list.append({"kind": "head", "text": "Thank you for playing"})
	list.append({"kind": "gap", "text": ""})
	_layout(list)
	_scroll = START
	_pause = 1.5
	_at_end = false

# ---------------------------------------------------------------- content

## The built-in block: kinds title, cn (the Chinese game name), head, line, gap.
static func builtin() -> Array:
	var out: Array = []
	out.append({"kind": "title", "text": UiText.GAME_TITLE})
	out.append({"kind": "cn", "text": UiText.GAME_TITLE_CN})
	out.append({"kind": "line", "text": "A game by the Banners of Han team"})
	out.append({"kind": "line", "text": "Made with Godot Engine 4.8"})
	out.append({"kind": "line", "text": "Version " + UiText.VERSION})
	_section(out, "Design and code", ["Game design and rules", "Battle, camera, and combat systems", "Menus and interface"])
	_section(out, "Characters and weapons", ["Playable heroes and their weapons", "Poses, move sets, and character models"])
	_section(out, "World and maps", ["Campaign maps and their landmarks", "Terrain, walls, water, and props"])
	_section(out, "Effects", ["Hit effects, weapon trails, and musou effects", "Weather, fire, and smoke"])
	_section(out, "Music and sound", ["Menu, battle, and result music", "Weapon, voice, and interface sounds"])
	_section(out, "Special thanks", ["Everyone who tested the game", "The authors of the free assets listed below", "The Godot community", "The historians and storytellers of the Three Kingdoms"])
	return out

static func _section(out: Array, title: String, lines: Array) -> void:
	out.append({"kind": "head", "text": title})
	for l in lines:
		out.append({"kind": "line", "text": String(l)})

## Markdown to rows: [{"kind": "title"|"head"|"line"|"gap", "text": String}]. "# x" is a title, "## x" and deeper are heads, bullets and
## other text are lines, blank lines are gaps (never two in a row, none at the start or the end). Links, backticks, and bold marks are removed.
## Tables become one line for each row, cells joined with a dot. HTML comments, code fences, and rules are dropped.
static func parse(text: String) -> Array:
	var out: Array = []
	var lines := text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
	var in_comment := false
	for i in lines.size():
		var s := String(lines[i]).strip_edges()
		if in_comment:
			in_comment = s.find("-->") < 0
			continue
		if s.begins_with("<!--"):
			in_comment = s.find("-->") < 0
			continue
		if s.begins_with("```") or s.begins_with("~~~"):
			continue
		if s == "" or _is_rule(s):
			_add_gap(out)
			continue
		if s.begins_with("#"):
			var n := 0
			while n < s.length() and s[n] == "#":
				n += 1
			var h := s.substr(n).strip_edges()
			while h.ends_with("#"):
				h = h.substr(0, h.length() - 1).strip_edges()
			h = _clean(h)
			if h != "":
				out.append({"kind": "title" if n == 1 else "head", "text": h})
			continue
		if s.begins_with("|"):
			if _is_sep_row(s):
				continue
			if i + 1 < lines.size() and _is_sep_row(String(lines[i + 1]).strip_edges()):
				continue
			var row := _table_row(s)
			if row != "":
				out.append({"kind": "line", "text": row})
			continue
		if s.begins_with("- ") or s.begins_with("* ") or s.begins_with("+ "):
			s = s.substr(2).strip_edges()
		elif s.begins_with(">"):
			s = s.substr(1).strip_edges()
		var l := _clean(s)
		if l != "":
			out.append({"kind": "line", "text": l})
	while out.size() > 0 and String(out[out.size() - 1]["kind"]) == "gap":
		out.pop_back()
	return out

static func _add_gap(out: Array) -> void:
	if out.size() > 0 and String(out[out.size() - 1]["kind"]) != "gap":
		out.append({"kind": "gap", "text": ""})

## "---", "***", "___", "===": a horizontal rule or a heading underline.
static func _is_rule(s: String) -> bool:
	if s.length() < 3:
		return false
	for i in s.length():
		if not "-*_= ".contains(s[i]):
			return false
	return true

static func _is_sep_row(s: String) -> bool:
	if not s.begins_with("|"):
		return false
	for i in s.length():
		if not "|-: \t".contains(s[i]):
			return false
	return s.find("-") >= 0

static func _table_row(s: String) -> String:
	var parts: Array = []
	for c in s.split("|"):
		var cell := _clean(String(c))
		if cell != "":
			parts.append(cell)
	return "  ·  ".join(PackedStringArray(parts))

## Removes markdown links (keeps the label), image marks, backticks, and bold marks.
static func _clean(src: String) -> String:
	var out := src
	var from := 0
	var guard := 0
	while guard < 80:
		guard += 1
		var a := out.find("[", from)
		if a < 0:
			break
		var b := out.find("](", a)
		var c := _close_paren(out, b + 2) if b >= 0 else -1
		if b < 0 or c < 0 or out.substr(a + 1, b - a - 1).find("[") >= 0:
			from = a + 1
			continue
		var head := out.substr(0, a)
		if head.ends_with("!"):
			head = head.substr(0, head.length() - 1)
		out = head + out.substr(a + 1, b - a - 1) + out.substr(c + 1)
		from = head.length()
	out = out.replace("`", "").replace("**", "").replace("__", "")
	return out.strip_edges()

## Index of the ")" that closes the "(" before start, or -1. Addresses may contain pairs of brackets.
static func _close_paren(s: String, start: int) -> int:
	var depth := 1
	for i in range(start, s.length()):
		if s[i] == "(":
			depth += 1
		elif s[i] == ")":
			depth -= 1
			if depth == 0:
				return i
	return -1

## Inserts spaces into words that are wider than max_w (long file names and addresses), so that they can wrap.
static func break_long(kind: String, s: String, fs: int, max_w: float) -> String:
	var out := PackedStringArray()
	for w in s.split(" "):
		var word := String(w)
		if UiStyle.text_w(kind, word, fs) <= max_w or _has_wide(word):
			out.append(word)
			continue
		var chunk := ""
		for i in word.length():
			var cand := chunk + word.substr(i, 1)
			if chunk != "" and UiStyle.text_w(kind, cand, fs) > max_w:
				out.append(chunk)
				chunk = word.substr(i, 1)
			else:
				chunk = cand
		out.append(chunk)
	return " ".join(out)

static func _has_wide(s: String) -> bool:
	for i in s.length():
		if s.unicode_at(i) >= 0x2E80:
			return true
	return false

# ---------------------------------------------------------------- layout

## font, size, line height, space before, space after, for a row kind.
static func _metrics(kind: String) -> Array:
	if kind == "title":
		return ["serif", 48, 60.0, 34.0, 12.0]
	if kind == "cn":
		return ["title", 64, 80.0, 0.0, 18.0]
	if kind == "head":
		return ["serif", 30, 40.0, 50.0, 40.0]
	return ["ui", 26, 37.0, 0.0, 5.0]

func _layout(list: Array) -> void:
	_rows = []
	var y := 0.0
	for e in list:
		var kind := String(e["kind"])
		var txt := String(e["text"])
		if kind == "gap":
			y += 30.0
			continue
		if kind == "cn" and not UiStyle.has_cjk():
			continue
		var m := _metrics(kind)
		var font := String(m[0])
		var fs := int(m[1])
		if kind == "head":
			txt = txt.to_upper()
		var lines := UiStyle.wrap_text(font, break_long(font, txt, fs, TEXT_W), fs, TEXT_W)
		var h := float(m[3]) + lines.size() * float(m[2]) + float(m[4])
		_rows.append({"kind": kind, "lines": lines, "y": y, "h": h})
		y += h
	_total = y

# ---------------------------------------------------------------- input and scrolling

func build() -> void:
	add_item("back", Rect2(96.0, 912.0, 300.0, 64.0))

func on_item(id: String, _it: UiItem) -> void:
	if id == "back":
		UiSound.play("ui_back")
		back_requested.emit()

func on_scroll(dir: int) -> void:
	_by_hand(dir * 110.0)

func on_tab(dir: int) -> void:
	_by_hand(dir * BOX.size.y * 0.8)

func _by_hand(d: float) -> void:
	_scroll = clampf(_scroll + d, MIN_SCROLL, maxf(MIN_SCROLL, _total - BOX.size.y * 0.5))
	_pause = PAUSE_TIME
	_at_end = false

func tick(dt: float) -> void:
	var held := UiNav.held()
	if held.y != 0:
		_by_hand(held.y * HAND_SPEED * dt)
		return
	if _pause > 0.0:
		_pause -= dt
		return
	if _at_end:
		_at_end = false
		_scroll = -BOX.size.y * 0.85
		return
	_scroll += AUTO_SPEED * dt
	var end_pos := _total - BOX.size.y * 0.55
	if _scroll >= end_pos:
		# The last section stays in view for a moment, then the text starts again from the bottom.
		_scroll = end_pos
		_pause = PAUSE_TIME
		_at_end = true

## The scroll position, in pixels. 0 puts the first row at the top of the text box.
func scroll_pos() -> float:
	return _scroll

func total_height() -> float:
	return _total

# ---------------------------------------------------------------- drawing

func paint() -> void:
	screen_header("Credits", "製作", "The people and tools behind the game")
	UiStyle.panel(self, PANEL, "", UiStyle.BRONZE_MID, 0.9)
	_draw_rows()
	_scrollbar()
	var it := item_by_id("back")
	if it != null:
		draw_button(it, "Back", "返回" if UiStyle.has_cjk() else "", 30)
	footer([[UiNav.glyph("move"), "Scroll"], [UiNav.glyph("tab"), "Page"], [UiNav.glyph("back"), "Back"]])

func _edge_alpha(top: float, bottom: float) -> float:
	var a0 := clampf((top - BOX.position.y) / FADE, 0.0, 1.0)
	var a1 := clampf((BOX.end.y - bottom) / FADE, 0.0, 1.0)
	var a := minf(a0, a1)
	return a * a * (3.0 - 2.0 * a)

func _draw_rows() -> void:
	var cx := BOX.get_center().x
	for row in _rows:
		var ry := BOX.position.y + float(row["y"]) - _scroll
		var rh := float(row["h"])
		if ry + rh < BOX.position.y or ry > BOX.end.y:
			continue
		var kind := String(row["kind"])
		var m := _metrics(kind)
		var font := String(m[0])
		var fs := int(m[1])
		var lh := float(m[2])
		var lines: PackedStringArray = row["lines"]
		var hh := UiStyle.line_h(font, fs)
		var asc := UiStyle.ascent(font, fs)
		var first := ry + float(m[3])
		for i in lines.size():
			var line_top := first + i * lh
			var ink_top := line_top + (lh - hh) * 0.5
			var a := _edge_alpha(ink_top, ink_top + hh)
			if a <= 0.01:
				continue
			var base := ink_top + asc
			var p := Vector2(cx, base)
			var s := String(lines[i])
			if kind == "title":
				UiStyle.text(self, font, p, s, fs, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_CENTER, TEXT_W, 5, 2, Color(0.35, 0.18, 0.06, a))
			elif kind == "cn":
				UiStyle.text(self, font, p, s, fs, Color(0.98, 0.93, 0.8, a * 0.92), UiStyle.HALIGN_CENTER, TEXT_W, 4, 2, Color(0.3, 0.12, 0.05, a))
			elif kind == "head":
				UiStyle.text(self, font, p, s, fs, UiStyle.with_a(UiStyle.BRONZE_HI, a), UiStyle.HALIGN_CENTER, TEXT_W, 3)
				_head_rule(base + 20.0, a)
			else:
				UiStyle.text(self, font, p, s, fs, UiStyle.with_a(UiStyle.PAPER, a * 0.95), UiStyle.HALIGN_CENTER, TEXT_W)

## The small ornament under a section title. It is only drawn where it is fully inside the text box.
func _head_rule(y: float, a: float) -> void:
	if y - 6.0 < BOX.position.y or y + 6.0 > BOX.end.y:
		return
	var al := a * _edge_alpha(y - 6.0, y + 6.0)
	if al <= 0.01:
		return
	var cx := BOX.get_center().x
	UiStyle.rule(self, cx - 190.0, cx - 12.0, y, UiStyle.with_a(UiStyle.BRONZE_HI, al * 0.8), 1.2)
	UiStyle.rule(self, cx + 12.0, cx + 190.0, y, UiStyle.with_a(UiStyle.BRONZE_HI, al * 0.8), 1.2)
	UiStyle.diamond(self, Vector2(cx, y), 4.0, UiStyle.with_a(UiStyle.BRONZE_HI, al))

func _scrollbar() -> void:
	var x := PANEL.end.x - 17.0
	var y0 := BOX.position.y + 6.0
	var h := BOX.size.y - 12.0
	draw_rect(Rect2(x, y0, 3.0, h), Color(1.0, 0.9, 0.7, 0.08))
	var span := maxf(1.0, _total - MIN_SCROLL)
	var th := maxf(44.0, h * BOX.size.y / (span + BOX.size.y))
	var k := clampf((_scroll - MIN_SCROLL) / span, 0.0, 1.0)
	draw_rect(Rect2(x - 1.0, y0 + (h - th) * k, 5.0, th), UiStyle.with_a(UiStyle.BRONZE_HI, 0.55))
