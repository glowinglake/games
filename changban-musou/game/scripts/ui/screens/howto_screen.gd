class_name HowToScreen
extends UiScreen
## How to Play: five pages (moving and the camera, attacks, defense, musou, the battlefield). Each page has a diagram drawn in code on the
## left and short text on the right. The key labels come from Controls, so the pages follow the bindings of the player and the gamepad.
## ctx: {} (optional: page: int, the page to open, for previews). Emits back_requested (Esc, B, right click, or Done on the last page).
## Marks Profile.seen("howto_seen") when it opens and saves the profile when it closes.

const PAGES := 5
const SEEN_KEY := "howto_seen"
const TAB_Y := 192.0
const TAB_W := 336.0
const TAB_H := 56.0
const TAB_GAP := 12.0
const ART := Rect2(96.0, 272.0, 840.0, 632.0)
const TEXT := Rect2(960.0, 272.0, 864.0, 632.0)
const NAV_Y := 924.0
const NAV_W := 300.0
const NAV_H := 64.0
const NAMES := ["Move", "Attack", "Defense", "Musou", "Battlefield"]
const NAMES_CN := ["行軍", "攻擊", "防禦", "無雙", "戰場"]
const TITLES := ["Moving and the Camera", "Attacks", "Defense", "Musou", "The Battlefield"]
const TITLES_CN := ["行軍與視角", "攻擊", "防禦", "無雙", "戰場"]
const GOLD_ARC := Color(1.0, 0.82, 0.38)
const ORANGE := Color(1.0, 0.45, 0.10)
const RED_WARN := Color(1.0, 0.12, 0.07)
const SAFE := Color(0.45, 0.95, 0.55)
const BLOCK := Color(0.45, 0.72, 1.0)
const MUSOU_TOP := Color(1.0, 0.74, 0.32)
const MUSOU_BOT := Color(0.82, 0.36, 0.08)

var _page := 0
## Time (screen t) when the page was opened. The loops of the diagrams start from it.
var _page_t := 0.0

func on_open() -> void:
	backdrop = "ink"
	_page = clampi(int(ctx.get("page", 0)), 0, PAGES - 1)
	_page_t = 0.0
	Profile.mark_seen(SEEN_KEY)

## The first run of the game shows the New tag and the hint until this screen was opened once. The file is written when the screen closes.
func close() -> void:
	if active:
		Profile.save()
	super.close()

# ---------------------------------------------------------------- items and input

func build() -> void:
	for i in PAGES:
		add_item("tab%d" % i, Rect2(96.0 + i * (TAB_W + TAB_GAP), TAB_Y, TAB_W, TAB_H))
	add_item("prev", Rect2(96.0, NAV_Y, NAV_W, NAV_H), _page > 0)
	add_item("next", Rect2(1824.0 - NAV_W, NAV_Y, NAV_W, NAV_H))
	if focus_id == "":
		focus_id = "next"

func on_item(id: String, _it: UiItem) -> void:
	if id.begins_with("tab"):
		_set_page(int(id.substr(3)))
	elif id == "prev":
		_set_page(_page - 1)
	elif id == "next":
		if _page >= PAGES - 1:
			UiSound.play("ui_back")
			back_requested.emit()
		else:
			_set_page(_page + 1)

func on_tab(dir: int) -> void:
	_set_page(_page + dir)

## Left and right always turn the page, on every item. Up and down move the focus between the tabs and the buttons.
func on_adjust(_id: String, dir: int) -> bool:
	_set_page(_page + dir)
	return true

func on_scroll(dir: int) -> void:
	_set_page(_page + dir)

func on_mouse(e: InputEvent, pos: Vector2) -> bool:
	if e is InputEventMouseButton and (e as InputEventMouseButton).pressed and (e as InputEventMouseButton).button_index == MOUSE_BUTTON_LEFT:
		for i in PAGES:
			if _dot_rect(i).has_point(pos):
				_set_page(i)
				return true
	return false

func _set_page(k: int) -> void:
	var n := clampi(k, 0, PAGES - 1)
	if n == _page:
		return
	_page = n
	_page_t = t
	UiSound.play("ui_page")
	if focus_id.begins_with("tab"):
		focus_id = "tab%d" % n
	invalidate()

func _dot_rect(i: int) -> Rect2:
	return Rect2(960.0 + (i - (PAGES - 1) * 0.5) * 48.0 - 20.0, NAV_Y + NAV_H * 0.5 - 20.0, 40.0, 40.0)

# ---------------------------------------------------------------- labels of the keys

## First label of the prompt of an action: "J" from "J / LMB".
func _k(action: String) -> String:
	var p := Controls.prompt(action).split(" / ")[0]
	return p if p != "" else "?"

## All labels of an action for a sentence: "J or LMB".
func _ka(action: String) -> String:
	return Controls.prompt(action).replace(" / ", " or ")

## An arrow key name as an arrow.
func _glyph(s: String) -> String:
	if s == "Left":
		return "←"
	if s == "Right":
		return "→"
	if s == "Up":
		return "↑"
	if s == "Down":
		return "↓"
	return s

## The labels of four actions as one phrase: "W A S D", or "Left Stick" when they are the same.
func _four(a: String, b: String, c: String, d: String, arrows := false) -> String:
	var l: Array = [_k(a), _k(b), _k(c), _k(d)]
	if arrows:
		for i in 4:
			l[i] = _glyph(String(l[i]))
	if l[0] == l[1] and l[1] == l[2] and l[2] == l[3]:
		return String(l[0])
	return " ".join(PackedStringArray([String(l[0]), String(l[1]), String(l[2]), String(l[3])]))

# ---------------------------------------------------------------- the words of the pages

## [[label, text], ...] of a page. Short sentences, one idea each.
func _rows(page: int) -> Array:
	var pad := UiNav.pad_mode
	var out: Array = []
	if page == 0:
		out.append(["Move", "Use %s to run. Your hero runs the way you push, as the camera sees it." % _four("move_forward", "move_left", "move_back", "move_right")])
		var cam := _four("cam_left", "cam_right", "cam_up", "cam_down", true)
		out.append(["Camera", ("Use %s to turn the camera around your hero." % cam) if pad else ("Move the mouse or use %s to turn the camera around your hero." % cam)])
		out.append(["Face forward", "Press %s. The camera turns to look over the back of your hero." % _ka("face")])
		var lock := "Press %s to lock on to an officer near you. The camera keeps the officer in view. Press it again to let go." % _ka("lock")
		if pad:
			lock += " Flick the right stick to change the target."
		out.append(["Lock on", lock])
	elif page == 1:
		out.append(["Light attack", "Press %s. It is fast. Press it again and again to make a combo." % _ka("light")])
		out.append(["Heavy attack", "Press %s. It is slow and strong, and it breaks a guard." % _ka("heavy")])
		out.append(["Combos", "A heavy attack after light attacks is a new move. Try %s, then %s." % [UiText.move_keys("H2"), UiText.move_keys("H3")]])
		out.append(["Jump attack", "Press %s to jump. Then press light or heavy to strike in the air." % _ka("jump")])
		out.append(["Dodge attack", "Press %s to dodge. Press light or heavy during the roll, or just after it." % _ka("dodge")])
	elif page == 2:
		out.append(["Guard", "Hold %s. The guard blocks blows from the front. It does not protect your back." % _ka("guard")])
		out.append(["Perfect guard", "Start the guard just before a blow lands. In the first 0.15 seconds a block costs nothing and adds musou energy."])
		out.append(["Guard break", "Each block wears the guard down. Heavy attacks wear it down fast. A broken guard leaves you stunned."])
		out.append(["Dodge", "Press %s to roll. You cannot be hurt in the first 0.34 seconds. Roll as a blow lands: time slows and you gain musou energy." % _ka("dodge")])
		out.append(["Warning glow", "Officers glow before a heavy attack. Guard or dodge. A red glow means that a guard cannot stop it. Dodge."])
	elif page == 3:
		out.append(["Fill the bar", "Every hit adds musou energy. A hit on an officer adds more. A perfect guard and a perfect dodge add some too."])
		out.append(["Cast", "When the bar is full, press and hold %s. You cannot be hurt during the cast." % _ka("musou")])
		out.append(["Energy", "A cast uses 20 energy each second, so a full bar lasts 5 seconds. A cast lasts at least 1 second."])
		out.append(["Finisher", "Every cast ends with the finisher of your hero. Let go of the key, or run out of energy, to start it."])
		out.append(["Leftover", "If you let go early, the unused energy stays in the bar for the next cast."])
	else:
		out.append(["1  Objectives", "Gold marks on the minimap show your objectives. The tracker at the top left lists them."])
		out.append(["2  Morale", "The top bar shows the morale of both sides. Blue is your side. Red is the enemy."])
		out.append(["3  K.O. and chain", "Top right: your K.O. count. Hits in a row make a chain. Two seconds without a hit end it."])
		out.append(["4  Bases", "Defeat the captain. Then stand inside the ring to capture the base. Allies rally and your morale rises."])
		out.append(["5  Officers", "Officers are named enemy heroes with their own health bar. Defeat them to turn a battle."])
		out.append(["6  Growth", "After each battle your hero gains levels. Spend gold at the Armory. Each weapon has four tiers."])
	return out

# ---------------------------------------------------------------- drawing

func paint() -> void:
	screen_header("How to Play", "戰法", "The controls and the rules of battle")
	_tabs()
	UiStyle.panel(self, ART, "", UiStyle.BRONZE_MID, 0.9)
	UiStyle.panel(self, TEXT, "", UiStyle.BRONZE_MID, 0.9)
	var fade := minf(clampf((t - _page_t) / 0.3, 0.0, 1.0), ease_in(0.0, 0.5))
	var a := ART.grow(-28.0)
	if _page == 0:
		_art_move(a)
	elif _page == 1:
		_art_attack(a)
	elif _page == 2:
		_art_defense(a)
	elif _page == 3:
		_art_musou(a)
	else:
		_art_field(a)
	_text()
	if fade < 1.0:
		draw_rect(ART.grow(-3.0), Color(UiStyle.INK.r, UiStyle.INK.g, UiStyle.INK.b, 0.92 * (1.0 - fade)))
		draw_rect(TEXT.grow(-3.0), Color(UiStyle.INK.r, UiStyle.INK.g, UiStyle.INK.b, 0.92 * (1.0 - fade)))
	_nav_row()
	footer([[UiNav.glyph("adjust"), "Page"], [UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Select"], [UiNav.glyph("back"), "Back"]])

func _tabs() -> void:
	var cjk := UiStyle.has_cjk()
	for i in PAGES:
		var it := item_by_id("tab%d" % i)
		if it == null:
			continue
		var on := i == _page
		var r := it.rect
		var k := ease_in(0.04 * i, 0.35)
		draw_rect(Rect2(r.position + Vector2(3.0, 5.0), r.size), Color(0, 0, 0, 0.3 * k))
		draw_rect(r, Color(0.2, 0.07, 0.05, 0.96 * k) if on else Color(UiStyle.INK.r, UiStyle.INK.g, UiStyle.INK.b, 0.92 * k))
		if on:
			UiStyle.quad(self, r.position.x, r.position.y, r.size.x, r.size.y * 0.5, 0.0, Color(1.0, 0.75, 0.35, 0.16 * k), Color(1.0, 0.75, 0.35, 0.0))
		draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_HI if on else UiStyle.BRONZE_MID, k), false, 2.5 if on else 1.2)
		var c := Vector2(r.position.x + 30.0, r.get_center().y)
		draw_circle(c, 15.0, UiStyle.with_a(Color(0.05, 0.03, 0.025), k))
		draw_arc(c, 15.0, 0.0, TAU, 24, UiStyle.with_a(UiStyle.GOLD if on else UiStyle.BRONZE_MID, k), 1.6, true)
		UiStyle.text(self, "serif", Vector2(c.x, c.y + 7.0), str(i + 1), 20, UiStyle.with_a(UiStyle.GOLD if on else UiStyle.PAPER_DIM, k), UiStyle.HALIGN_CENTER)
		UiStyle.text(self, "serif", Vector2(r.position.x + 58.0, r.get_center().y + 9.0), String(NAMES[i]), 26, UiStyle.with_a(UiStyle.GOLD if on else UiStyle.PAPER_DIM, k), UiStyle.HALIGN_LEFT, r.size.x - 150.0, 2 if on else 0)
		if cjk:
			UiStyle.text(self, "title", Vector2(r.end.x - 20.0, r.get_center().y + 8.0), String(NAMES_CN[i]), 24, UiStyle.with_a(UiStyle.PAPER, (0.85 if on else 0.5) * k), UiStyle.HALIGN_RIGHT, 80.0)
		if is_focus(it):
			UiStyle.focus_box(self, r, t)

func _nav_row() -> void:
	var prev := item_by_id("prev")
	var nxt := item_by_id("next")
	var cjk := UiStyle.has_cjk()
	if prev != null:
		draw_button(prev, "Previous", "上頁" if cjk else "", 28)
	if nxt != null:
		if _page >= PAGES - 1:
			draw_button(nxt, "Done", "完畢" if cjk else "", 28)
		else:
			draw_button(nxt, "Next", "下頁" if cjk else "", 28)
	for i in PAGES:
		var c := _dot_rect(i).get_center()
		if i == _page:
			UiStyle.diamond(self, c, 11.0, UiStyle.GOLD)
			UiStyle.diamond(self, c, 5.0, Color(0.35, 0.1, 0.06))
		else:
			UiStyle.diamond(self, c, 8.0, Color(0.15, 0.1, 0.07))
			draw_polyline(PackedVector2Array([c + Vector2(0, -8), c + Vector2(8, 0), c + Vector2(0, 8), c + Vector2(-8, 0), c + Vector2(0, -8)]), UiStyle.BRONZE_MID, 1.4)

## The heading and the rows of the page. The text is as large as fits the panel (26 down to 20) and the rows share the room that is left.
func _text() -> void:
	var r := TEXT
	var x0 := r.position.x + 36.0
	var x1 := r.end.x - 36.0
	UiStyle.text(self, "serif", Vector2(x0, r.position.y + 64.0), String(TITLES[_page]).to_upper(), 38, UiStyle.GOLD, UiStyle.HALIGN_LEFT, x1 - x0 - 150.0, 5, 2, Color(0.35, 0.18, 0.06))
	if UiStyle.has_cjk():
		UiStyle.text(self, "title", Vector2(x1, r.position.y + 60.0), String(TITLES_CN[_page]), 32, UiStyle.with_a(UiStyle.PAPER, 0.85), UiStyle.HALIGN_RIGHT, 220.0, 3)
	UiStyle.rule(self, x0, x1, r.position.y + 86.0, UiStyle.BRONZE_HI, 1.8)
	var rows := _rows(_page)
	var label_w := 214.0
	var tx := x0 + label_w + 18.0
	var tw := x1 - tx
	var top := r.position.y + 112.0
	var avail := r.end.y - 24.0 - top
	var fs := 26
	while fs > 20 and _rows_h(rows, fs, tw) > avail:
		fs -= 1
	var lead := 1.32
	var lh := roundf(fs * lead)
	var gap := clampf((avail - _rows_h(rows, fs, tw)) / maxf(1.0, rows.size() - 1.0) + 20.0, 20.0, 44.0)
	var y := top
	for i in rows.size():
		var row: Array = rows[i]
		var lines := UiStyle.wrap_text("ui", String(row[1]), fs, tw)
		var h := maxf(lines.size() * lh, 34.0)
		var label := String(row[0])
		var base := y + (lh - UiStyle.line_h("ui", fs)) * 0.5 + UiStyle.ascent("ui", fs)
		var badge := _page == 4
		var lx := x0
		if badge:
			var c := Vector2(x0 + 14.0, base - 8.0)
			draw_circle(c, 14.0, UiStyle.GOLD)
			draw_circle(c, 11.5, Color(0.12, 0.07, 0.04))
			UiStyle.text(self, "serif", Vector2(c.x, c.y + 7.0), label.substr(0, 1), 20, UiStyle.GOLD, UiStyle.HALIGN_CENTER)
			label = label.substr(1).strip_edges()
			lx = x0 + 36.0
		UiStyle.text(self, "serif", Vector2(lx, base), label, 24, UiStyle.GOLD, UiStyle.HALIGN_LEFT, label_w - (lx - x0), 2)
		UiStyle.para(self, "ui", Rect2(tx, y, tw, h + 4.0), String(row[1]), fs, UiStyle.PAPER, lead, 0, UiStyle.HALIGN_LEFT, 20)
		y += h + gap
		if i < rows.size() - 1:
			UiStyle.rule(self, x0, x1, y - gap * 0.5, UiStyle.with_a(UiStyle.BRONZE_MID, 0.6), 0.9)

## Height of the rows with 20 px between them.
func _rows_h(rows: Array, fs: int, tw: float) -> float:
	var h := 0.0
	for row in rows:
		var n := UiStyle.wrap_text("ui", String((row as Array)[1]), fs, tw).size()
		h += maxf(n * roundf(fs * 1.32), 34.0) + 20.0
	return h - 20.0

# ---------------------------------------------------------------- small drawing helpers

func _sm(x: float) -> float:
	var k := clampf(x, 0.0, 1.0)
	return k * k * (3.0 - 2.0 * k)

## A card for one part of a diagram: dark box, thin bronze edge, small gold title.
func _card(r: Rect2, title := "") -> void:
	draw_rect(r, Color(0.02, 0.014, 0.012, 0.6))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.55), false, 1.2)
	if title != "":
		UiStyle.text(self, "serif", Vector2(r.position.x + 16.0, r.position.y + 29.0), title.to_upper(), 20, UiStyle.GOLD, UiStyle.HALIGN_LEFT, r.size.x - 32.0, 2)
		UiStyle.rule(self, r.position.x + 12.0, r.end.x - 12.0, r.position.y + 40.0, UiStyle.BRONZE_MID, 1.0)

## A key cap. (x, y) is the top left. lit 0..1 presses the cap down and fills it with gold. Returns the width.
func _key(x: float, y: float, label: String, h := 56.0, lit := 0.0, min_w := 0.0) -> float:
	var fs := int(h * 0.42)
	var w := maxf(maxf(h, min_w), UiStyle.text_w("ui_bold", label, fs) + 28.0)
	var dy := lit * 4.0
	draw_rect(Rect2(x, y + 4.0, w, h), Color(0.45, 0.3, 0.13))
	var face := Rect2(x, y + dy, w, h)
	draw_rect(face, Color(0.14, 0.105, 0.08).lerp(Color(0.62, 0.40, 0.13), lit))
	draw_rect(face, UiStyle.BRONZE_HI.lerp(Color(1.0, 0.97, 0.8), lit), false, 1.8)
	draw_rect(Rect2(x + 3.0, y + dy + 3.0, w - 6.0, h * 0.34), Color(1.0, 0.95, 0.8, 0.06 + 0.08 * lit))
	UiStyle.text(self, "ui_bold", Vector2(x + w * 0.5, y + dy + h * 0.5 + fs * 0.36), label, fs, Color(0.98, 0.93, 0.8).lerp(Color.WHITE, lit * 0.5), UiStyle.HALIGN_CENTER, w - 10.0)
	return w

func _key_w(label: String, h := 56.0, min_w := 0.0) -> float:
	return maxf(maxf(h, min_w), UiStyle.text_w("ui_bold", label, int(h * 0.42)) + 28.0)

## A row of key caps from (x, y). lit is the index of the cap that is pressed now (-1 = none). Returns the end x.
func _keys(x: float, y: float, labels: Array, h: float, lit: int, gap := 10.0) -> float:
	var cx := x
	for i in labels.size():
		cx += _key(cx, y, String(labels[i]), h, 1.0 if i == lit else 0.0) + gap
	return cx - gap

## A small "then" arrow between two caps. c is the center.
func _then(c: Vector2, col := UiStyle.PAPER_FAINT) -> void:
	draw_colored_polygon(PackedVector2Array([c + Vector2(-6.0, -9.0), c + Vector2(7.0, 0.0), c + Vector2(-6.0, 9.0)]), col)

func _arrow(a: Vector2, b: Vector2, col: Color, w := 3.0, head := 12.0) -> void:
	var d := (b - a).normalized()
	var n := Vector2(-d.y, d.x)
	draw_line(a, b - d * head * 0.6, col, w, true)
	draw_colored_polygon(PackedVector2Array([b, b - d * head + n * head * 0.55, b - d * head - n * head * 0.55]), col)

## A fighter seen from above: a disc, a bright facing wedge. ang is the facing in radians (0 = up on the page).
func _token(c: Vector2, rad: float, col: Color, ang: float, ring := Color(0.0, 0.0, 0.0, 0.0)) -> void:
	draw_circle(c + Vector2(2.0, 3.0), rad + 1.0, Color(0, 0, 0, 0.45))
	draw_circle(c, rad, Color(0.04, 0.03, 0.03))
	draw_circle(c, rad * 0.84, col)
	draw_circle(c + Vector2(-rad * 0.22, -rad * 0.26), rad * 0.34, Color(1, 1, 1, 0.16))
	var d := Vector2(sin(ang), -cos(ang))
	var n := Vector2(-d.y, d.x)
	draw_colored_polygon(PackedVector2Array([c + d * rad * 1.6, c + d * rad * 0.62 + n * rad * 0.55, c + d * rad * 0.62 - n * rad * 0.55]), Color(0.97, 0.93, 0.82))
	if ring.a > 0.0:
		draw_arc(c, rad * 1.3, 0.0, TAU, 32, ring, 2.5, true)

## A sword swoosh: an arc from angle a0 toward a1 that thins out at its tail. k 0..1 is how far the stroke has gone.
func _swoosh(c: Vector2, rad: float, a0: float, a1: float, col: Color, k: float, w: float) -> void:
	var head := lerpf(a0, a1, clampf(k, 0.0, 1.0))
	var n := 12
	for i in n:
		var u0 := float(i) / n
		var u1 := float(i + 1) / n
		draw_arc(c, rad, lerpf(a0, head, u0), lerpf(a0, head, u1) + 0.02, 3, Color(col.r, col.g, col.b, col.a * u1 * u1), w * (0.2 + 0.8 * u1), true)

func _rrect(r: Rect2, rad: float, col: Color) -> void:
	draw_rect(Rect2(r.position.x + rad, r.position.y, r.size.x - rad * 2.0, r.size.y), col)
	draw_rect(Rect2(r.position.x, r.position.y + rad, r.size.x, r.size.y - rad * 2.0), col)
	for p in [Vector2(r.position.x + rad, r.position.y + rad), Vector2(r.end.x - rad, r.position.y + rad), Vector2(r.position.x + rad, r.end.y - rad), Vector2(r.end.x - rad, r.end.y - rad)]:
		draw_circle(p, rad, col)

## A caption under a diagram part. Wraps in w.
func _note(x: float, y: float, w: float, s: String, col := UiStyle.PAPER_DIM, fs := 20) -> void:
	UiStyle.para(self, "ui", Rect2(x, y, w, 84.0), s, fs, col, 1.25, 3, UiStyle.HALIGN_LEFT, 18)

func _ally() -> Color:
	return Profile.team_color(0)

func _enemy() -> Color:
	return Profile.team_color(1)

## A gamepad stick: a ring, a knob that leans toward dir.
func _stick(c: Vector2, rad: float, dir: Vector2, label: String) -> void:
	draw_circle(c, rad + 4.0, Color(0.4, 0.27, 0.12))
	draw_circle(c, rad, Color(0.07, 0.05, 0.04))
	draw_arc(c, rad, 0.0, TAU, 40, UiStyle.BRONZE_HI, 2.0, true)
	for i in 4:
		var a := i * PI * 0.5
		var d := Vector2(sin(a), -cos(a))
		UiStyle.diamond(self, c + d * rad * 0.78, 4.0, UiStyle.with_a(UiStyle.BRONZE_MID, 0.8))
	var kc := c + dir * rad * 0.42
	draw_circle(kc + Vector2(2.0, 4.0), rad * 0.5, Color(0, 0, 0, 0.5))
	draw_circle(kc, rad * 0.5, Color(0.2, 0.15, 0.11))
	draw_arc(kc, rad * 0.5, 0.0, TAU, 28, UiStyle.BRONZE_HI, 2.0, true)
	draw_circle(kc, rad * 0.3, Color(0.3, 0.22, 0.15))
	UiStyle.text(self, "ui_bold", Vector2(c.x, c.y + rad + 34.0), label, 20, UiStyle.PAPER, UiStyle.HALIGN_CENTER, rad * 2.8)

# ---------------------------------------------------------------- page 1: moving and the camera

func _art_move(a: Rect2) -> void:
	var pad := UiNav.pad_mode
	var cw := (a.size.x - 24.0) * 0.5
	var th := 284.0
	var bh := a.size.y - th - 24.0
	var c_move := Rect2(a.position, Vector2(cw, th))
	var c_cam := Rect2(a.position + Vector2(cw + 24.0, 0.0), Vector2(cw, th))
	var c_face := Rect2(a.position + Vector2(0.0, th + 24.0), Vector2(cw, bh))
	var c_lock := Rect2(a.position + Vector2(cw + 24.0, th + 24.0), Vector2(cw, bh))
	_card(c_move, "Move")
	_card(c_cam, "Camera")
	_card(c_face, "Face forward")
	_card(c_lock, "Lock on")
	# Move: four keys (or the left stick) and a hero that runs the way the lit key points.
	var ph := fposmod((t - _page_t) / 0.9, 4.0)
	var idx := int(ph)
	var f := ph - idx
	var on := 1.0 if f < 0.72 else 0.0
	var dirs: Array = [Vector2(0.0, -1.0), Vector2(1.0, 0.0), Vector2(0.0, 1.0), Vector2(-1.0, 0.0)]
	var dv: Vector2 = dirs[idx]
	var run := sin(f * PI)
	var kc := Vector2(c_move.position.x + 124.0, c_move.position.y + 170.0)
	var hero := Vector2(c_move.end.x - 84.0, c_move.position.y + 170.0)
	draw_arc(hero, 56.0, 0.0, TAU, 40, Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.4), 1.5, true)
	if pad:
		_stick(kc, 58.0, dv * on, _k("move_left"))
	else:
		var keys: Array = [_k("move_forward"), _k("move_right"), _k("move_back"), _k("move_left")]
		var pos: Array = [Vector2(0.0, -39.0), Vector2(78.0, 39.0), Vector2(0.0, 39.0), Vector2(-78.0, 39.0)]
		for i in 4:
			var p: Vector2 = kc + (pos[i] as Vector2) - Vector2(34.0, 34.0)
			_key(p.x, p.y, String(keys[i]), 68.0, on if i == idx else 0.0, 68.0)
	var face := atan2(dv.x, -dv.y)
	for g in range(3, 0, -1):
		var back := sin(maxf(f - g * 0.07, 0.0) * PI)
		draw_circle(hero + dv * 40.0 * back, 15.0 - g * 2.0, Color(_ally().r, _ally().g, _ally().b, 0.16 * (4 - g)))
	_token(hero + dv * 40.0 * run, 17.0, _ally(), face)
	# Camera: arrow keys (or the right stick) and the mouse.
	var cx0 := c_cam.position.x + 26.0
	var cy0 := c_cam.position.y + 80.0
	var cph := fposmod((t - _page_t) / 0.8, 4.0)
	var cdirs: Array = [Vector2(-1.0, 0.0), Vector2(1.0, 0.0), Vector2(0.0, -1.0), Vector2(0.0, 1.0)]
	var cf := cph - int(cph)
	var cdir: Vector2 = cdirs[int(cph)]
	var con := 1.0 if cf < 0.7 else 0.0
	if pad:
		_stick(Vector2(c_cam.get_center().x, c_cam.position.y + 160.0), 58.0, cdir * con, _k("cam_left"))
	else:
		var ck: Array = [_glyph(_k("cam_left")), _glyph(_k("cam_right")), _glyph(_k("cam_up")), _glyph(_k("cam_down"))]
		var cp: Array = [Vector2(0.0, 72.0), Vector2(144.0, 72.0), Vector2(72.0, 0.0), Vector2(72.0, 72.0)]
		for i in 4:
			var p2: Vector2 = Vector2(cx0, cy0) + (cp[i] as Vector2)
			_key(p2.x, p2.y, String(ck[i]), 64.0, con if i == int(cph) else 0.0, 64.0)
		# The mouse.
		var mc := Vector2(c_cam.end.x - 84.0, c_cam.position.y + 150.0) + Vector2(sin((t - _page_t) * 2.4) * 8.0, 0.0)
		_rrect(Rect2(mc + Vector2(-27.0, -42.0), Vector2(54.0, 84.0)), 22.0, Color(0.4, 0.27, 0.12))
		_rrect(Rect2(mc + Vector2(-27.0, -46.0), Vector2(54.0, 84.0)), 22.0, Color(0.13, 0.095, 0.07))
		draw_line(mc + Vector2(-26.0, -14.0), mc + Vector2(26.0, -14.0), UiStyle.BRONZE_HI, 1.5)
		draw_line(mc + Vector2(0.0, -44.0), mc + Vector2(0.0, -14.0), UiStyle.BRONZE_HI, 1.5)
		draw_rect(Rect2(mc + Vector2(-3.0, -36.0), Vector2(6.0, 14.0)), UiStyle.BRONZE_HI)
		_arrow(mc + Vector2(-38.0, 34.0), mc + Vector2(-62.0, 34.0), UiStyle.with_a(GOLD_ARC, 0.85), 2.5, 9.0)
		_arrow(mc + Vector2(38.0, 34.0), mc + Vector2(62.0, 34.0), UiStyle.with_a(GOLD_ARC, 0.85), 2.5, 9.0)
		UiStyle.text(self, "ui_bold", Vector2(mc.x - sin((t - _page_t) * 2.4) * 8.0, c_cam.end.y - 20.0), "Mouse", 20, UiStyle.PAPER, UiStyle.HALIGN_CENTER, 100.0)
	# Face forward: the camera swings from the side to the back of the hero.
	var fk := Vector2(c_face.position.x + 28.0, c_face.position.y + 92.0)
	_key(fk.x, fk.y, _k("face"), 76.0, 1.0 if fposmod(t - _page_t, 4.0) < 1.0 else 0.0, 76.0)
	_note(c_face.position.x + 16.0, c_face.position.y + 184.0, 180.0, "The camera swings behind you.")
	var fc := Vector2(c_face.end.x - 118.0, c_face.position.y + 152.0)
	var lp := fposmod(t - _page_t, 4.0)
	var sw := _sm((lp - 1.0) / 1.2)
	var cam_a := lerpf(0.0, PI * 0.5, sw)
	var cam_p := fc + Vector2(cos(cam_a), sin(cam_a)) * 72.0
	draw_arc(fc, 72.0, 0.0, TAU, 40, Color(UiStyle.BRONZE_MID.r, UiStyle.BRONZE_MID.g, UiStyle.BRONZE_MID.b, 0.35), 1.5, true)
	var to := (fc - cam_p).normalized()
	var nn := Vector2(-to.y, to.x)
	draw_colored_polygon(PackedVector2Array([cam_p, cam_p + to * 130.0 + nn * 40.0, cam_p + to * 130.0 - nn * 40.0]), Color(1.0, 0.85, 0.45, 0.13))
	_token(fc, 15.0, _ally(), 0.0)
	_camera_icon(cam_p, to)
	# Lock on: a reticle closes on the officer that is nearest in front of the camera.
	var lk := Vector2(c_lock.position.x + 28.0, c_lock.position.y + 92.0)
	_key(lk.x, lk.y, _k("lock"), 76.0, 1.0 if fposmod(t - _page_t, 4.0) < 0.9 else 0.0, 110.0)
	_note(c_lock.position.x + 16.0, c_lock.position.y + 184.0, 160.0, "The camera follows the officer.")
	var me := Vector2(c_lock.end.x - 120.0, c_lock.end.y - 56.0)
	var of := Vector2(c_lock.end.x - 76.0, c_lock.position.y + 112.0)
	var lt := fposmod(t - _page_t, 4.0)
	for i in 5:
		var q := me.lerp(of, 0.12 + 0.76 * float(i) / 4.0)
		draw_circle(q, 2.5, Color(GOLD_ARC.r, GOLD_ARC.g, GOLD_ARC.b, 0.5 * _sm(lt / 0.5)))
	_token(Vector2(of.x - 92.0, of.y + 4.0), 9.0, _enemy(), PI * 0.6)
	_token(Vector2(of.x - 36.0, of.y + 64.0), 9.0, _enemy(), PI * 0.2)
	_token(of, 20.0, _enemy(), PI * 0.8, Color(1.0, 0.8, 0.3, 0.9))
	_token(me, 14.0, _ally(), atan2(of.x - me.x, -(of.y - me.y)))
	var rs := 1.0 + 0.9 * pow(1.0 - clampf(lt / 0.6, 0.0, 1.0), 2.0)
	_reticle(of, 34.0 * rs, UiStyle.with_a(GOLD_ARC, clampf(lt / 0.3, 0.0, 1.0)))

func _camera_icon(c: Vector2, dir: Vector2) -> void:
	var ang := atan2(dir.x, -dir.y)
	var d := Vector2(sin(ang), -cos(ang))
	var n := Vector2(-d.y, d.x)
	var body := PackedVector2Array([c - d * 11.0 + n * 11.0, c + d * 5.0 + n * 11.0, c + d * 5.0 - n * 11.0, c - d * 11.0 - n * 11.0])
	draw_colored_polygon(body, Color(0.07, 0.05, 0.04))
	draw_polyline(PackedVector2Array([body[0], body[1], body[2], body[3], body[0]]), UiStyle.BRONZE_HI, 2.0)
	draw_colored_polygon(PackedVector2Array([c + d * 5.0 + n * 6.0, c + d * 15.0 + n * 9.0, c + d * 15.0 - n * 9.0, c + d * 5.0 - n * 6.0]), UiStyle.BRONZE_HI)

func _reticle(c: Vector2, r: float, col: Color) -> void:
	for i in 4:
		var a := PI * 0.25 + i * PI * 0.5
		var d := Vector2(cos(a), sin(a))
		var n := Vector2(-d.y, d.x)
		var p := c + d * r
		draw_polyline(PackedVector2Array([p + n * -r * 0.38, p, p + n * r * 0.38]), col, 2.8)

# ---------------------------------------------------------------- page 2: attacks

func _art_attack(a: Rect2) -> void:
	var h := 132.0
	var gap := (a.size.y - 4.0 * h) / 3.0
	var light := _k("light")
	var heavy := _k("heavy")
	var jump := _k("jump")
	var dodge := _k("dodge")
	var tt := t - _page_t
	var rows: Array = [
		["Light combo", "Press again to chain.", [light, light, light, light, light]],
		["Heavy finisher", "A new blow after the lights.", [light, light, heavy]],
		["Jump attack", "Light or heavy in the air.", [jump, light]],
		["Dodge attack", "In the roll or just after it.", [dodge, light]],
	]
	for i in 4:
		var r := Rect2(a.position.x, a.position.y + i * (h + gap), a.size.x, h)
		var row: Array = rows[i]
		var keys: Array = row[2]
		_card(r)
		var ic := Rect2(r.position + Vector2(10.0, 10.0), Vector2(168.0, h - 20.0))
		draw_rect(ic, Color(0.05, 0.035, 0.03, 0.9))
		draw_rect(ic, UiStyle.with_a(UiStyle.BRONZE_MID, 0.5), false, 1.0)
		_attack_icon(i, ic, tt)
		UiStyle.text(self, "serif", Vector2(r.position.x + 202.0, r.position.y + 36.0), String(row[0]), 27, UiStyle.GOLD, UiStyle.HALIGN_LEFT, r.size.x - 216.0, 2)
		# The caps light up one after the other, as if a hand pressed them.
		var n := keys.size()
		var lit := int(fposmod(tt / 0.55, n + 2.0))
		var cx := r.position.x + 202.0
		var cy := r.position.y + 48.0
		for k in n:
			var w := _key(cx, cy, String(keys[k]), 46.0, 1.0 if lit == k else 0.0, 46.0)
			if k < n - 1:
				_then(Vector2(cx + w + 11.0, cy + 23.0))
			cx += w + 22.0
		UiStyle.text(self, "ui", Vector2(r.position.x + 202.0, r.end.y - 12.0), String(row[1]), 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, r.size.x - 216.0)

## The little picture of an attack row: 0 light chain, 1 heavy blow, 2 jump attack, 3 dodge attack. The hero faces right.
func _attack_icon(kind: int, r: Rect2, tt: float) -> void:
	var g := r.end.y - 20.0
	var p := fposmod(tt / 1.8, 1.0)
	var ally := _ally()
	if kind == 0:
		var base := Vector2(r.position.x + 40.0, g - 30.0)
		_token(base, 14.0, ally, PI * 0.5)
		for i in 3:
			var local := p * 3.0 - i
			if local < 0.0:
				continue
			var k := clampf(local * 2.0, 0.0, 1.0)
			var fade := 1.0 - 0.75 * clampf(local - 1.0, 0.0, 1.0)
			_swoosh(base + Vector2(10.0, 0.0), 32.0 + i * 15.0, -1.15, 1.0, Color(1.0, 0.92, 0.66, fade), k, 13.0)
	elif kind == 1:
		var base2 := Vector2(r.position.x + 40.0, g - 28.0)
		_token(base2, 14.0, ally, PI * 0.5)
		var k2 := _sm(p * 1.6)
		_swoosh(base2 + Vector2(8.0, 0.0), 66.0, -2.0, 1.1, Color(1.0, 0.55, 0.15, 1.0), k2, 26.0)
		if p > 0.55 and p < 0.95:
			var f := (p - 0.55) / 0.4
			var ip := base2 + Vector2(76.0, 12.0)
			for j in 8:
				var aa := j * TAU / 8.0
				draw_line(ip + Vector2(cos(aa), sin(aa)) * (8.0 + 8.0 * f), ip + Vector2(cos(aa), sin(aa)) * (18.0 + 20.0 * f), Color(1.0, 0.8, 0.4, 1.0 - f), 3.5)
	elif kind == 2:
		draw_line(Vector2(r.position.x + 10.0, g), Vector2(r.end.x - 10.0, g), UiStyle.with_a(UiStyle.BRONZE_MID, 0.8), 2.0)
		var x0 := r.position.x + 32.0
		var x1 := r.end.x - 52.0
		for j in 9:
			var uu := float(j) / 8.0
			draw_circle(Vector2(lerpf(x0, x1, uu), g - 16.0 - 56.0 * sin(uu * PI)), 2.2, Color(1, 1, 1, 0.3))
		var px := lerpf(x0, x1, p)
		var py := g - 16.0 - 56.0 * sin(p * PI)
		_token(Vector2(px, py), 14.0, ally, PI * 0.5)
		if p > 0.4:
			_swoosh(Vector2(px + 8.0, py), 32.0, -0.9, 1.5, Color(1.0, 0.92, 0.66, 0.95), clampf((p - 0.4) * 3.0, 0.0, 1.0), 12.0)
	else:
		draw_line(Vector2(r.position.x + 10.0, g), Vector2(r.end.x - 10.0, g), UiStyle.with_a(UiStyle.BRONZE_MID, 0.8), 2.0)
		var sx := lerpf(r.position.x + 36.0, r.end.x - 66.0, p)
		for j in 4:
			var gx := sx - (j + 1) * 20.0
			if gx > r.position.x + 14.0:
				draw_circle(Vector2(gx, g - 20.0), 13.0 - j * 2.0, Color(ally.r, ally.g, ally.b, 0.38 - j * 0.08))
		_token(Vector2(sx, g - 20.0), 14.0, ally, PI * 0.5)
		for j in 3:
			draw_line(Vector2(sx - 28.0 - j * 8.0, g - 8.0 - j * 11.0), Vector2(sx - 56.0 - j * 8.0, g - 8.0 - j * 11.0), Color(1, 1, 1, 0.3), 2.5)
		if p > 0.55:
			_swoosh(Vector2(sx + 10.0, g - 26.0), 32.0, -1.1, 1.3, Color(1.0, 0.92, 0.66, 0.95), clampf((p - 0.55) * 3.5, 0.0, 1.0), 12.0)

# ---------------------------------------------------------------- page 3: defense

func _art_defense(a: Rect2) -> void:
	var cg := Rect2(a.position, Vector2(a.size.x, 196.0))
	var cd := Rect2(a.position + Vector2(0.0, 214.0), Vector2(a.size.x, 176.0))
	var cw := Rect2(a.position + Vector2(0.0, 408.0), Vector2(a.size.x, a.size.y - 408.0))
	_card(cg, "Guard")
	_card(cd, "Dodge")
	_card(cw, "Warning glow")
	var tt := t - _page_t
	var ally := _ally()
	# Guard: the arc in front of the hero stops a blow from the front. A blow from behind goes through.
	var hc := Vector2(cg.position.x + 116.0, cg.position.y + 130.0)
	var pulse := 0.6 + 0.4 * sin(tt * 5.0)
	draw_arc(hc, 46.0, -PI * 0.5 - 1.05, -PI * 0.5 + 1.05, 24, Color(BLOCK.r, BLOCK.g, BLOCK.b, 0.5 + 0.3 * pulse), 10.0, true)
	draw_arc(hc, 46.0, -PI * 0.5 - 1.05, -PI * 0.5 + 1.05, 24, Color(0.9, 0.97, 1.0, 0.9), 2.0, true)
	_token(hc, 16.0, ally, 0.0)
	var q := fposmod(tt / 2.4, 1.0)
	if q < 0.5:
		var tip := Vector2(hc.x, lerpf(cg.position.y + 62.0, hc.y - 56.0, clampf(q * 2.4, 0.0, 1.0)))
		_arrow(tip - Vector2(0.0, 30.0), tip, RED_WARN, 4.0, 12.0)
		if q > 0.2:
			UiStyle.glow(self, hc + Vector2(0.0, -48.0), 24.0, Color(0.8, 0.95, 1.0, 0.7), 5)
		UiStyle.text(self, "ui_bold", Vector2(hc.x + 62.0, hc.y - 44.0), "Blocked", 20, BLOCK, UiStyle.HALIGN_LEFT, 100.0)
	else:
		var s2 := clampf((q - 0.5) * 2.4, 0.0, 1.0)
		var tip2 := Vector2(hc.x + 4.0, lerpf(cg.end.y - 8.0, hc.y + 18.0, s2))
		_arrow(tip2 + Vector2(0.0, 30.0), tip2, RED_WARN, 4.0, 12.0)
		UiStyle.text(self, "ui_bold", Vector2(hc.x + 62.0, hc.y + 52.0), "Hurts", 20, Color(1.0, 0.5, 0.42), UiStyle.HALIGN_LEFT, 100.0)
	# Guard timeline and the guard strength.
	var bx := cg.position.x + 270.0
	var bw := cg.end.x - bx - 28.0
	UiStyle.text(self, "ui_bold", Vector2(bx, cg.position.y + 68.0), "Hold the guard key", 20, UiStyle.PAPER, UiStyle.HALIGN_LEFT, bw)
	var by := cg.position.y + 80.0
	draw_rect(Rect2(bx - 2.0, by - 2.0, bw + 4.0, 32.0), Color(0, 0, 0, 0.5))
	var pw := bw * 0.15
	UiStyle.quad(self, bx, by, pw, 28.0, 0.0, Color(1.0, 0.92, 0.55), Color(0.85, 0.6, 0.15))
	UiStyle.quad(self, bx + pw, by, bw - pw, 28.0, 0.0, Color(BLOCK.r, BLOCK.g, BLOCK.b, 0.9), Color(0.2, 0.4, 0.75, 0.9))
	var cur := bx + bw * fposmod(tt / 3.0, 1.0)
	draw_line(Vector2(cur, by - 6.0), Vector2(cur, by + 34.0), Color(1, 1, 1, 0.9), 2.5)
	UiStyle.text(self, "ui", Vector2(bx, by + 54.0), "First 0.15 s: perfect", 20, GOLD_ARC, UiStyle.HALIGN_LEFT, 190.0)
	UiStyle.text(self, "ui", Vector2(bx + bw, by + 54.0), "then a normal block", 20, BLOCK, UiStyle.HALIGN_RIGHT, bw - 200.0)
	var gs := 1.0 - fposmod(tt / 4.0, 1.0)
	UiStyle.text(self, "ui", Vector2(bx, cg.end.y - 14.0), "Guard strength", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 150.0)
	UiStyle.bar(self, Rect2(bx + 164.0, cg.end.y - 30.0, bw - 164.0, 14.0), gs, Color(0.7, 0.9, 1.0), Color(0.25, 0.5, 0.9))
	if gs < 0.14:
		UiStyle.text(self, "ui_bold", Vector2(bx + bw, cg.end.y - 38.0), "BREAK", 20, UiStyle.with_a(RED_WARN, 0.6 + 0.4 * sin(tt * 14.0)), UiStyle.HALIGN_RIGHT, 80.0)
	# Dodge: a roll with a safe window.
	var dc := Vector2(cd.position.x + 116.0, cd.position.y + 112.0)
	var dp := fposmod(tt / 1.5, 1.0)
	var rx := lerpf(-42.0, 42.0, _sm(dp / 0.6))
	for j in 4:
		var gx := dc.x + rx - (j + 1) * 17.0
		draw_circle(Vector2(gx, dc.y), 13.0 - j * 2.0, Color(ally.r, ally.g, ally.b, (0.34 - j * 0.07) * (1.0 if dp < 0.7 else 0.0)))
	if dp < 0.6:
		draw_arc(Vector2(dc.x + rx, dc.y), 26.0, -PI * 0.9, -PI * 0.1, 14, UiStyle.with_a(SAFE, 0.8), 3.0, true)
	_token(Vector2(dc.x + rx, dc.y), 16.0, ally, PI * 0.5, UiStyle.with_a(SAFE, 0.9) if dp < 0.6 else Color(0.0, 0.0, 0.0, 0.0))
	UiStyle.text(self, "ui_bold", Vector2(bx, cd.position.y + 66.0), "A dodge lasts 0.42 s", 20, UiStyle.PAPER, UiStyle.HALIGN_LEFT, bw)
	var dy := cd.position.y + 78.0
	draw_rect(Rect2(bx - 2.0, dy - 2.0, bw + 4.0, 32.0), Color(0, 0, 0, 0.5))
	var sw := bw * 0.81
	UiStyle.quad(self, bx, dy, sw, 28.0, 0.0, Color(0.7, 1.0, 0.7), Color(0.2, 0.65, 0.3))
	UiStyle.quad(self, bx + sw, dy, bw - sw, 28.0, 0.0, Color(1.0, 0.5, 0.4), Color(0.65, 0.15, 0.1))
	var dcur := bx + bw * clampf(dp * 1.3, 0.0, 1.0)
	draw_line(Vector2(dcur, dy - 6.0), Vector2(dcur, dy + 34.0), Color(1, 1, 1, 0.9), 2.5)
	UiStyle.text(self, "ui", Vector2(bx, dy + 54.0), "First 0.34 s: no damage", 20, SAFE, UiStyle.HALIGN_LEFT, sw)
	UiStyle.text(self, "ui", Vector2(bx + bw, dy + 54.0), "0.08 s", 20, Color(1.0, 0.55, 0.45), UiStyle.HALIGN_RIGHT, bw - sw)
	UiStyle.text(self, "ui", Vector2(bx, cd.end.y - 14.0), "A blow in the safe time: slow motion, musou energy", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, bw)
	# Warning: an officer glows before a heavy blow (orange) or an unblockable blow (red).
	for i in 2:
		var oc := Vector2(cw.position.x + 66.0 + i * 396.0, cw.position.y + 100.0)
		var wp := fposmod(tt / 1.3 + i * 0.35, 1.0)
		var col := ORANGE if i == 0 else RED_WARN
		var rr := lerpf(52.0, 24.0, wp)
		draw_arc(oc, rr, 0.0, TAU, 40, Color(col.r, col.g, col.b, 0.35 + 0.6 * wp), 4.0 + 3.0 * wp, true)
		UiStyle.glow(self, oc + Vector2(18.0, -6.0), 14.0 + 12.0 * wp, Color(col.r, col.g, col.b, 0.7), 5)
		_token(oc, 17.0, _enemy(), PI * 0.5, Color(1.0, 0.8, 0.3, 0.8))
		if i == 1:
			UiStyle.text(self, "ui_bold", Vector2(oc.x, oc.y - 34.0), "!", 30, UiStyle.with_a(RED_WARN, 0.6 + 0.4 * sin(tt * 12.0)), UiStyle.HALIGN_CENTER)
		var lab := "Orange: guard or dodge" if i == 0 else "Red: dodge only"
		UiStyle.text(self, "ui_bold", Vector2(oc.x + 66.0, oc.y - 2.0), lab, 20, col.lerp(Color.WHITE, 0.35), UiStyle.HALIGN_LEFT, 250.0)
		UiStyle.text(self, "ui", Vector2(oc.x + 66.0, oc.y + 26.0), "A heavy blow is coming" if i == 0 else "A guard cannot stop it", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 250.0)

# ---------------------------------------------------------------- page 4: musou

## Where the musou story is at time s (loop of 10 s): [energy 0..100, phase 0 fill / 1 ready / 2 hold / 3 finisher / 4 rest, seconds into the hold].
func _musou_state(s: float) -> Array:
	if s < 2.6:
		return [100.0 * _sm(s / 2.6), 0, 0.0]
	if s < 3.6:
		return [100.0, 1, 0.0]
	if s < 6.1:
		var h := s - 3.6
		return [100.0 - 20.0 * h, 2, h]
	if s < 7.4:
		return [50.0, 3, 2.5]
	return [50.0, 4, 2.5]

func _art_musou(a: Rect2) -> void:
	var s := fposmod(t - _page_t, 10.0)
	var st := _musou_state(s)
	var energy: float = st[0]
	var phase: int = st[1]
	var held: float = st[2]
	var full := energy >= 99.5
	var key := _k("musou")
	# The bar.
	var bar := Rect2(a.position.x, a.position.y + 40.0, a.size.x - 150.0, 44.0)
	UiStyle.text(self, "serif", Vector2(a.position.x, a.position.y + 26.0), "MUSOU", 22, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 200.0, 2)
	if full:
		UiStyle.glow(self, bar.get_center(), 330.0, Color(1.0, 0.6, 0.2, 0.10 + 0.07 * sin(s * 9.0)), 5)
	UiStyle.bar(self, bar, energy / 100.0, MUSOU_TOP, MUSOU_BOT)
	for i in range(1, 10):
		draw_line(Vector2(bar.position.x + bar.size.x * i / 10.0, bar.position.y + 4.0), Vector2(bar.position.x + bar.size.x * i / 10.0, bar.end.y - 4.0), Color(0, 0, 0, 0.35), 1.0)
	UiStyle.text(self, "serif", Vector2(bar.end.x + 20.0, bar.position.y + 34.0), "%d" % int(energy), 40, UiStyle.GOLD if full else UiStyle.PAPER, UiStyle.HALIGN_LEFT, 120.0, 4)
	var kl := _key_w(key, 54.0, 54.0)
	_key(a.end.x - kl, a.position.y + 2.0, key, 54.0, 1.0 if phase == 2 else (0.0 if phase != 1 else 0.5 + 0.5 * sin(s * 10.0)), 54.0)
	# Three steps.
	var steps: Array = ["1  Fill the bar", "2  Hold the key", "3  Finisher"]
	var sw := (a.size.x - 24.0) / 3.0
	var cur := 0
	if phase == 1 or phase == 2:
		cur = 1
	elif phase >= 3:
		cur = 2
	for i in 3:
		var r := Rect2(a.position.x + i * (sw + 12.0), a.position.y + 106.0, sw, 40.0)
		var on := i == cur
		draw_rect(r, Color(0.2, 0.07, 0.05, 0.95) if on else Color(0.03, 0.02, 0.018, 0.7))
		draw_rect(r, UiStyle.BRONZE_HI if on else UiStyle.with_a(UiStyle.BRONZE_MID, 0.6), false, 2.0 if on else 1.0)
		UiStyle.text(self, "serif", Vector2(r.get_center().x, r.get_center().y + 8.0), String(steps[i]), 22, UiStyle.GOLD if on else UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, r.size.x - 16.0)
	# The graph: energy against the seconds of the cast.
	var g := Rect2(a.position.x + 70.0, a.position.y + 200.0, a.size.x - 100.0, 316.0)
	draw_rect(g, Color(0.02, 0.014, 0.012, 0.6))
	for i in range(0, 6):
		var gx := g.position.x + g.size.x * i / 5.0
		draw_line(Vector2(gx, g.position.y), Vector2(gx, g.end.y), Color(1, 1, 1, 0.07), 1.0)
		UiStyle.text(self, "ui", Vector2(gx, g.end.y + 28.0), "%d s" % i, 20, UiStyle.PAPER_FAINT, UiStyle.HALIGN_CENTER, 50.0)
	for vi in 3:
		var v := vi * 50
		var gy := g.end.y - g.size.y * v / 100.0
		draw_line(Vector2(g.position.x, gy), Vector2(g.end.x, gy), Color(1, 1, 1, 0.07 if v > 0 else 0.25), 1.0)
		UiStyle.text(self, "ui", Vector2(g.position.x - 10.0, gy + 7.0), "%d" % v, 20, UiStyle.PAPER_FAINT, UiStyle.HALIGN_RIGHT, 56.0)
	UiStyle.text(self, "ui", Vector2(a.position.x, g.position.y - 16.0), "Energy", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, 90.0)
	# The minimum of one second.
	var mw := g.size.x / 5.0
	draw_rect(Rect2(g.position.x, g.position.y, mw, g.size.y), Color(1.0, 0.7, 0.3, 0.10))
	UiStyle.text(self, "ui", Vector2(g.position.x + mw * 0.5, g.end.y - 14.0), "min 1 s", 20, GOLD_ARC, UiStyle.HALIGN_CENTER, mw)
	# The drain line: 100 at 0 s, 0 at 5 s (20 per second).
	var p0 := Vector2(g.position.x, g.position.y)
	var p1 := Vector2(g.end.x, g.end.y)
	for i in 20:
		var u0 := float(i) / 20.0
		var u1 := float(i + 1) / 20.0
		var pa := p0.lerp(p1, u0)
		var pb := p0.lerp(p1, u1)
		if i % 2 == 0:
			draw_line(pa, pb, Color(MUSOU_TOP.r, MUSOU_TOP.g, MUSOU_TOP.b, 0.35), 3.0)
	UiStyle.text(self, "ui_bold", Vector2(g.position.x + g.size.x * 0.52, g.position.y + g.size.y * 0.22), "20 energy each second", 20, MUSOU_TOP, UiStyle.HALIGN_LEFT, 260.0)
	if phase >= 2:
		var hu := clampf(held / 5.0, 0.0, 1.0)
		var pe := p0.lerp(p1, hu)
		draw_line(p0, pe, MUSOU_TOP, 5.0, true)
		draw_circle(pe, 9.0, Color(1.0, 0.95, 0.7))
		draw_circle(pe, 5.0, MUSOU_BOT)
	# After the release: the finisher star and the energy that stays.
	if phase >= 3:
		var rp := p0.lerp(p1, 0.5)
		var fk := clampf((s - 6.1) / 0.5, 0.0, 1.0)
		draw_line(rp, Vector2(g.end.x, rp.y), Color(1.0, 0.8, 0.4, 0.8 * fk), 2.5)
		UiStyle.text(self, "ui_bold", Vector2(g.end.x - 8.0, rp.y - 12.0), "Unused energy stays", 20, UiStyle.with_a(GOLD_ARC, fk), UiStyle.HALIGN_RIGHT, 280.0)
		_burst(rp, 34.0 + 10.0 * fk, 1.0 - clampf((s - 6.1) / 1.3, 0.0, 1.0))
		UiStyle.text(self, "ui_bold", Vector2(rp.x, rp.y + 54.0), "Finisher", 20, UiStyle.with_a(UiStyle.PAPER, fk), UiStyle.HALIGN_CENTER, 140.0)
	UiStyle.text(self, "ui", Vector2(g.end.x, a.end.y - 4.0), "Seconds of the cast", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_RIGHT, 260.0)

func _burst(c: Vector2, r: float, k: float) -> void:
	if k <= 0.0:
		return
	UiStyle.glow(self, c, r * 1.6, Color(1.0, 0.7, 0.3, 0.5 * k), 6)
	for i in 12:
		var aa := i * TAU / 12.0
		var d := Vector2(cos(aa), sin(aa))
		draw_line(c + d * r * 0.45, c + d * r * (0.9 if i % 2 == 0 else 0.68), Color(1.0, 0.92, 0.6, k), 4.0 if i % 2 == 0 else 2.5, true)

# ---------------------------------------------------------------- page 5: the battlefield

func _badge(c: Vector2, n: int) -> void:
	draw_circle(c, 14.0, UiStyle.GOLD)
	draw_circle(c, 11.5, Color(0.12, 0.07, 0.04))
	UiStyle.text(self, "serif", Vector2(c.x, c.y + 7.0), str(n), 20, UiStyle.GOLD, UiStyle.HALIGN_CENTER)

func _art_field(a: Rect2) -> void:
	var tt := t - _page_t
	# A sketch of the battle screen with its marks numbered like the text.
	var f := Rect2(a.position, Vector2(a.size.x, 292.0))
	UiStyle.quad(self, f.position.x, f.position.y, f.size.x, f.size.y, 0.0, Color(0.08, 0.1, 0.16), Color(0.16, 0.12, 0.09))
	draw_rect(f, UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), false, 1.5)
	# Minimap.
	var mc := Vector2(f.position.x + 86.0, f.position.y + 100.0)
	draw_circle(mc, 64.0, Color(0.02, 0.02, 0.025, 0.95))
	draw_arc(mc, 63.0, 0.0, TAU, 48, UiStyle.BRONZE_HI, 4.0, true)
	draw_colored_polygon(PackedVector2Array([mc, mc + Vector2(-26.0, -52.0), mc + Vector2(26.0, -52.0)]), Color(1, 1, 1, 0.07))
	var ally := _ally()
	var foe := _enemy()
	for p in [Vector2(-30.0, 18.0), Vector2(-20.0, 30.0), Vector2(-38.0, 6.0), Vector2(-8.0, 36.0)]:
		draw_circle(mc + (p as Vector2), 2.6, ally)
	for p in [Vector2(20.0, -30.0), Vector2(34.0, -14.0), Vector2(12.0, -42.0), Vector2(40.0, 6.0), Vector2(-14.0, -30.0), Vector2(28.0, 26.0)]:
		draw_circle(mc + (p as Vector2), 2.6, foe)
	var bc := mc + Vector2(30.0, 28.0)
	draw_arc(bc, 10.0, 0.0, TAU, 20, UiStyle.with_a(foe, 0.7), 1.6, true)
	draw_line(bc + Vector2(0, 7), bc + Vector2(0, -9), Color(0.92, 0.88, 0.8), 2.0)
	draw_colored_polygon(PackedVector2Array([bc + Vector2(0, -9), bc + Vector2(9, -5), bc + Vector2(0, -1)]), foe)
	var oc := mc + Vector2(-22.0, -34.0)
	var op := 0.5 + 0.5 * sin(tt * 4.0)
	draw_arc(oc, 9.0 + 3.0 * op, 0.0, TAU, 20, Color(1.0, 0.85, 0.4, 0.4 + 0.4 * op), 1.6, true)
	UiStyle.diamond(self, oc, 6.0, UiStyle.GOLD)
	draw_colored_polygon(PackedVector2Array([mc + Vector2(0, -8), mc + Vector2(6, 6), mc + Vector2(0, 3), mc + Vector2(-6, 6)]), Color(1, 1, 1, 0.95))
	UiStyle.text(self, "serif", Vector2(mc.x, mc.y - 70.0), "N", 18, UiStyle.GOLD, UiStyle.HALIGN_CENTER)
	_badge(Vector2(mc.x + 76.0, mc.y - 46.0), 1)
	# Objective tracker.
	var trk := Rect2(f.position.x + 12.0, f.position.y + 178.0, 214.0, 100.0)
	draw_rect(trk, Color(0.02, 0.016, 0.014, 0.85))
	draw_rect(trk, UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), false, 1.2)
	UiStyle.text(self, "serif", Vector2(trk.position.x + 12.0, trk.position.y + 24.0), "OBJECTIVES", 18, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 180.0)
	for i in 2:
		UiStyle.diamond(self, Vector2(trk.position.x + 20.0, trk.position.y + 46.0 + i * 26.0), 4.5, UiStyle.GOLD)
		draw_rect(Rect2(trk.position.x + 34.0, trk.position.y + 41.0 + i * 26.0, 150.0 - i * 40.0, 8.0), Color(0.9, 0.86, 0.78, 0.55))
	UiStyle.bar(self, Rect2(trk.position.x + 12.0, trk.end.y - 16.0, trk.size.x - 24.0, 6.0), 0.35 + 0.1 * sin(tt), Color(1.0, 0.9, 0.5), Color(0.8, 0.55, 0.15))
	_badge(Vector2(trk.end.x + 16.0, trk.position.y + 12.0), 1)
	# Morale bar.
	var mb := Rect2(f.position.x + 284.0, f.position.y + 30.0, 220.0, 12.0)
	var mv := 0.55 + 0.05 * sin(tt * 0.8)
	UiStyle.text(self, "ui", Vector2(mb.position.x - 10.0, mb.position.y + 12.0), "ALLY", 20, ally.lerp(Color.WHITE, 0.3), UiStyle.HALIGN_RIGHT, 60.0)
	UiStyle.text(self, "ui", Vector2(mb.end.x + 10.0, mb.position.y + 12.0), "ENEMY", 20, foe.lerp(Color.WHITE, 0.3), UiStyle.HALIGN_LEFT, 70.0)
	draw_rect(mb.grow(2.0), UiStyle.BRONZE_LO)
	UiStyle.quad(self, mb.position.x, mb.position.y, mb.size.x * mv, mb.size.y, 0.0, ally.lerp(Color.WHITE, 0.25), ally)
	UiStyle.quad(self, mb.position.x + mb.size.x * mv, mb.position.y, mb.size.x * (1.0 - mv), mb.size.y, 0.0, foe.lerp(Color.WHITE, 0.2), foe)
	UiStyle.diamond(self, Vector2(mb.position.x + mb.size.x * mv, mb.get_center().y), 9.0, UiStyle.GOLD)
	draw_rect(mb.grow(2.0), UiStyle.BRONZE_MID, false, 1.0)
	_badge(Vector2(mb.position.x + mb.size.x * 0.5, mb.end.y + 28.0), 2)
	# Officer with a health bar and a name.
	var oc2 := Vector2(f.position.x + 394.0, f.position.y + 226.0)
	_token(oc2, 18.0, foe, PI * 0.3, Color(1.0, 0.8, 0.3, 0.85))
	var ob := Rect2(oc2.x - 62.0, oc2.y - 62.0, 124.0, 9.0)
	draw_rect(ob.grow(2.0), Color(0, 0, 0, 0.7))
	UiStyle.quad(self, ob.position.x, ob.position.y, ob.size.x * 0.72, ob.size.y, 0.0, Color(1.0, 0.45, 0.35), Color(0.7, 0.12, 0.08))
	UiStyle.text(self, "serif", Vector2(oc2.x, ob.position.y - 10.0), "Officer", 20, UiStyle.PAPER, UiStyle.HALIGN_CENTER, 120.0, 3)
	_badge(Vector2(oc2.x + 92.0, oc2.y - 56.0), 5)
	# K.O. count and chain.
	UiStyle.text(self, "serif", Vector2(f.end.x - 112.0, f.position.y + 70.0), "128", 52, UiStyle.PAPER, UiStyle.HALIGN_RIGHT, 130.0, 4)
	UiStyle.text(self, "serif", Vector2(f.end.x - 20.0, f.position.y + 66.0), "K.O.", 26, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 80.0, 3)
	UiStyle.rule(self, f.end.x - 200.0, f.end.x - 20.0, f.position.y + 84.0, UiStyle.BRONZE_HI, 1.4)
	UiStyle.text(self, "serif", Vector2(f.end.x - 20.0, f.position.y + 120.0), "34 HITS", 26, Color(1.0, 0.72, 0.3), UiStyle.HALIGN_RIGHT, 150.0, 3)
	_badge(Vector2(f.end.x - 160.0, f.position.y + 150.0), 3)
	# Base picture: defeat the captain, stand in the ring, the base turns to your side.
	var bp := Rect2(a.position.x, a.position.y + 316.0, 520.0, a.size.y - 316.0)
	_base_picture(bp, tt)
	# Growth card.
	var gc := Rect2(bp.end.x + 16.0, bp.position.y, a.end.x - bp.end.x - 16.0, bp.size.y)
	_card(gc, "Growth")
	_badge(Vector2(gc.end.x - 24.0, gc.position.y + 22.0), 6)
	var lc := Vector2(gc.position.x + 58.0, gc.position.y + 108.0)
	draw_circle(lc + Vector2(2.0, 3.0), 36.0, Color(0, 0, 0, 0.4))
	draw_circle(lc, 36.0, Color(0.05, 0.03, 0.025))
	draw_arc(lc, 35.0, 0.0, TAU, 40, UiStyle.BRONZE_HI, 3.0, true)
	UiStyle.text(self, "serif", Vector2(lc.x, lc.y + 11.0), "12", 34, UiStyle.GOLD, UiStyle.HALIGN_CENTER, 56.0, 3)
	UiStyle.text(self, "ui", Vector2(lc.x + 52.0, lc.y - 6.0), "Hero level", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, gc.end.x - lc.x - 64.0)
	UiStyle.bar(self, Rect2(lc.x + 52.0, lc.y + 8.0, gc.end.x - lc.x - 70.0, 12.0), 0.3 + 0.7 * _sm(fposmod(tt / 4.0, 1.0)), Color(0.62, 0.95, 0.72), Color(0.12, 0.55, 0.32))
	UiStyle.text(self, "ui", Vector2(gc.position.x + 20.0, gc.position.y + 176.0), "Weapon tier", 20, UiStyle.PAPER_DIM, UiStyle.HALIGN_LEFT, gc.size.x - 40.0)
	UiStyle.stars(self, gc.position.x + 16.0, gc.position.y + 204.0, 2, 4, 10.0, UiStyle.GOLD)

## The base picture on page 5, a loop of 9 seconds: the captain falls, the capture ring fills while the hero stands inside, the base turns blue.
func _base_picture(r: Rect2, tt: float) -> void:
	draw_rect(r, Color(0.13, 0.15, 0.09, 0.95))
	for i in range(1, 8):
		draw_line(Vector2(r.position.x + r.size.x * i / 8.0, r.position.y), Vector2(r.position.x + r.size.x * i / 8.0, r.end.y), Color(1, 1, 1, 0.035), 1.0)
	for i in range(1, 6):
		draw_line(Vector2(r.position.x, r.position.y + r.size.y * i / 6.0), Vector2(r.end.x, r.position.y + r.size.y * i / 6.0), Color(1, 1, 1, 0.035), 1.0)
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), false, 1.5)
	var s := fposmod(tt, 9.0)
	var ally := _ally()
	var foe := _enemy()
	var c := Vector2(r.position.x + 290.0, r.get_center().y + 6.0)
	var rad := 82.0
	var captain_alive := s < 2.6
	var cap := clampf((s - 3.0) / 3.6, 0.0, 1.0)
	var mine := s >= 6.6
	var ring := ally if mine else foe
	draw_circle(c, rad, Color(ring.r, ring.g, ring.b, 0.12))
	draw_arc(c, rad, 0.0, TAU, 56, Color(ring.r, ring.g, ring.b, 0.8), 3.0, true)
	if cap > 0.0 and cap < 1.0:
		draw_arc(c, rad - 7.0, -PI * 0.5, -PI * 0.5 + TAU * cap, 48, UiStyle.GOLD, 7.0, true)
	if mine:
		var rp := clampf((s - 6.6) / 1.6, 0.0, 1.0)
		draw_arc(c, rad * (1.0 + 0.5 * rp), 0.0, TAU, 56, Color(ally.r, ally.g, ally.b, 0.6 * (1.0 - rp)), 3.0, true)
		draw_arc(c, rad * (1.0 + 0.9 * rp), 0.0, TAU, 56, Color(ally.r, ally.g, ally.b, 0.4 * (1.0 - rp)), 2.0, true)
	# Flag in the middle.
	var flag_col := ally if mine else foe
	UiBanner.flag(self, c + Vector2(-2.0, 26.0), 78.0, 46.0, tt, flag_col.darkened(0.1), UiBanner.TRIM, "", 1.0, Color(0, 0, 0, 0), Vector2.ZERO, 8, 0.0, 0.0)
	# Soldiers: the enemies around the base leave when it is lost, the allies come in.
	var gone := clampf((s - 3.6) / 2.0, 0.0, 1.0)
	for i in 6:
		var aa := i * TAU / 6.0 + 0.5
		var dp := c + Vector2(cos(aa), sin(aa)) * (rad * 0.82 + 40.0 * gone)
		draw_circle(dp, 7.0, Color(foe.r, foe.g, foe.b, 1.0 - gone))
	for i in 5:
		var aa2 := PI + 0.3 + i * 0.5
		var fromp := Vector2(r.position.x + 40.0, r.end.y - 40.0 - i * 6.0)
		var top := c + Vector2(cos(aa2), sin(aa2)) * rad * 0.55
		var k := _sm((s - 4.0) / 3.0)
		draw_circle(fromp.lerp(top, k), 7.0, ally)
	# The captain stands in the ring until the hero defeats him.
	var hero := Vector2(r.position.x + 70.0, r.end.y - 52.0)
	var hk := _sm(s / 2.2)
	var hp := hero.lerp(c + Vector2(-26.0, 30.0), hk)
	if captain_alive:
		_token(c + Vector2(30.0, -22.0), 17.0, foe, PI * 1.2, Color(1.0, 0.8, 0.3, 0.9))
		UiStyle.text(self, "ui_bold", Vector2(c.x + 30.0, c.y - 52.0), "Captain", 18, UiStyle.PAPER, UiStyle.HALIGN_CENTER, 90.0, 3)
		if s > 2.0:
			_swoosh(hp + Vector2(10.0, -4.0), 30.0, -1.2, 0.9, Color(1.0, 0.9, 0.6, 0.95), clampf((s - 2.0) * 3.0, 0.0, 1.0), 6.0)
	else:
		var fd := clampf((s - 2.6) / 0.6, 0.0, 1.0)
		if fd < 1.0:
			draw_circle(c + Vector2(30.0, -22.0), 17.0 * (1.0 + fd), Color(foe.r, foe.g, foe.b, 0.5 * (1.0 - fd)))
	_token(hp, 14.0, Color(0.95, 0.93, 0.85), PI * 0.4)
	# What to do now.
	var msg := "Defeat the captain"
	if s >= 3.0 and s < 6.6:
		msg = "Stand inside the ring"
	elif s >= 6.6:
		msg = "The base is yours"
	UiStyle.text(self, "ui_bold", Vector2(r.position.x + 16.0, r.position.y + 28.0), msg, 20, UiStyle.GOLD, UiStyle.HALIGN_LEFT, 260.0, 2)
	_badge(Vector2(r.end.x - 24.0, r.position.y + 24.0), 4)
	# Morale: it moves your way with the capture.
	var mv := lerpf(0.42, 0.62, _sm((s - 6.6) / 1.4))
	var mb := Rect2(r.position.x + 16.0, r.position.y + 42.0, 150.0, 8.0)
	UiStyle.quad(self, mb.position.x, mb.position.y, mb.size.x * mv, mb.size.y, 0.0, ally.lerp(Color.WHITE, 0.25), ally)
	UiStyle.quad(self, mb.position.x + mb.size.x * mv, mb.position.y, mb.size.x * (1.0 - mv), mb.size.y, 0.0, foe.lerp(Color.WHITE, 0.2), foe)
	UiStyle.diamond(self, Vector2(mb.position.x + mb.size.x * mv, mb.get_center().y), 6.0, UiStyle.GOLD)
