class_name TitleScreen
extends UiScreen
## Title screen: the game name over a red dusk, a slow entrance (about 2.5 s), and a blinking "press any key".
## Any key, mouse click, or gamepad button goes to the menu. Input in the first 0.4 s is ignored, so a held key does not skip it.

const IGNORE_INPUT := 0.4
const TITLE_SIZE := 124
const TITLE_TRACK := 14.0
const CX := 960.0
const KEY_FROM := 2.6

## The base class draws no backdrop: paint() draws the living title scene (UiBackdrop.draw_title) itself.
func on_open() -> void:
	backdrop = "none"

## Esc and B do nothing on the title.
func on_back() -> void:
	pass

func _input(e: InputEvent) -> void:
	if active and t >= IGNORE_INPUT and _is_start(e):
		get_viewport().set_input_as_handled()
		UiSound.play("ui_confirm")
		go.emit("menu", {})
		return
	if e.is_action_pressed("ui_cancel"):
		return
	super._input(e)

func _is_start(e: InputEvent) -> bool:
	if e is InputEventKey:
		var k := e as InputEventKey
		return k.pressed and not k.echo and k.keycode != KEY_ESCAPE and k.physical_keycode != KEY_ESCAPE
	if e is InputEventMouseButton:
		var m := e as InputEventMouseButton
		return m.pressed and (m.button_index == MOUSE_BUTTON_LEFT or m.button_index == MOUSE_BUTTON_RIGHT)
	if e is InputEventJoypadButton:
		return (e as InputEventJoypadButton).pressed
	return false

# ---------------------------------------------------------------- drawing

func paint() -> void:
	var win := Rect2(-stage.position, size)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	UiBackdrop.draw_title(self, size, t, ease_in(0.5, 2.4))
	# Soft dark ellipse behind the title, so that the gold stays readable over the sun.
	var k0 := ease_in(0.0, 1.6)
	draw_set_transform(stage.position + Vector2(CX, 500.0), 0.0, Vector2(1.9, 0.42))
	UiStyle.glow(self, Vector2.ZERO, 560.0, Color(0.02, 0.01, 0.01, 0.34 * k0), 16)
	draw_set_transform(stage.position + Vector2(CX, 425.0), 0.0, Vector2(2.3, 0.3))
	UiStyle.glow(self, Vector2.ZERO, 430.0, Color(1.0, 0.6, 0.25, 0.13 * ease_in(0.5, 1.5)), 16)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)
	_title_block()
	_press_key()
	var v := ease_in(2.0, 1.0)
	UiStyle.text(self, "ui", Vector2(CX, 1040.0), "Version " + UiText.VERSION, 20, UiStyle.with_a(UiStyle.PAPER_FAINT, v), UiStyle.HALIGN_CENTER, 400.0)
	# Fade in from black.
	var fade := 1.0 - ease_in(0.0, 1.3)
	if fade > 0.002:
		draw_rect(win, Color(0, 0, 0, fade))

func _title_block() -> void:
	# English name: rises and fades in while the letters close up.
	var k1 := ease_in(0.25, 1.5)
	var track := lerpf(46.0, TITLE_TRACK, k1)
	var up := (1.0 - k1) * 44.0
	var gold := UiStyle.with_a(UiStyle.GOLD, k1)
	_tracked("serif", Vector2(CX, 470.0 + up), UiText.GAME_TITLE, TITLE_SIZE, gold, track, 7, 11, UiStyle.with_a(Color(0.46, 0.26, 0.07), k1))
	# Rule with a diamond.
	var k3 := ease_in(1.0, 1.1)
	if k3 > 0.01:
		var half := 520.0 * k3
		UiStyle.rule(self, CX - half, CX + half, 524.0, UiStyle.with_a(UiStyle.BRONZE_HI, k3), 1.6)
		UiStyle.diamond(self, Vector2(CX, 524.0), 7.0, UiStyle.with_a(UiStyle.GOLD, k3))
		UiStyle.diamond(self, Vector2(CX, 524.0), 3.0, Color(0.35, 0.1, 0.06, k3))
	# Chinese name with the red seal.
	var k2 := ease_in(0.8, 1.2)
	var cn := UiText.GAME_TITLE_CN
	var cn_on := UiStyle.has_cjk()
	var cn_w := _tracked_w("title", cn, 98, 26.0) if cn_on else 0.0
	var seal_s := 96.0
	var group := cn_w + (60.0 + seal_s if cn_on else 0.0)
	var x0 := CX - group * 0.5
	var cy := 640.0 + (1.0 - k2) * 26.0
	if cn_on:
		_tracked("title", Vector2(x0 + cn_w * 0.5, cy), cn, 98, Color(0.98, 0.93, 0.8, k2), 26.0, 6, 3, Color(0.3, 0.12, 0.05, k2))
		_stamp(Vector2(x0 + cn_w + 60.0 + seal_s * 0.5, cy - 38.0), seal_s, UiText.GAME_TITLE_CN.substr(0, 1))
	# Tagline.
	var k4 := ease_in(1.6, 1.0)
	_tracked("ui", Vector2(CX, 722.0 + (1.0 - k4) * 12.0), UiText.GAME_TAGLINE.to_upper(), 24, Color(UiStyle.PAPER_DIM.r, UiStyle.PAPER_DIM.g, UiStyle.PAPER_DIM.b, k4), 5.0, 2)

## The seal lands about 1.5 s in: it shrinks from a larger size with a short red flash.
func _stamp(c: Vector2, s: float, glyph: String) -> void:
	var dt := t - 1.55
	if dt < 0.0:
		return
	var k := clampf(dt / 0.2, 0.0, 1.0)
	var big := s * (1.0 + 0.55 * pow(1.0 - k, 2.0))
	if dt < 1.0:
		UiStyle.glow(self, c, s * 1.5, Color(0.9, 0.2, 0.1, 0.35 * (1.0 - dt)), 6)
	UiStyle.seal(self, c, big, glyph)

func _press_key() -> void:
	var a := ease_in(KEY_FROM, 0.8)
	if a <= 0.0:
		return
	var blink := 0.55 + 0.45 * sin((t - KEY_FROM) * 3.4)
	# A soft warm light under the words that breathes with the blink.
	draw_set_transform(stage.position + Vector2(CX, 880.0), 0.0, Vector2(2.4, 0.2))
	UiStyle.glow(self, Vector2.ZERO, 230.0, Color(1.0, 0.7, 0.3, a * (0.04 + 0.09 * blink)), 6)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)
	var msg := "PRESS A" if UiNav.pad_mode else "PRESS ANY KEY"
	var col := Color(UiStyle.PAPER.r, UiStyle.PAPER.g, UiStyle.PAPER.b, a * blink)
	var w := _tracked("serif", Vector2(CX, 888.0), msg, 34, col, 7.0, 3)
	var al := a * (0.35 + 0.35 * blink)
	var gx0 := CX - w * 0.5 - 40.0
	var gx1 := CX + w * 0.5 + 40.0
	UiStyle.rule(self, gx0 - 170.0, gx0, 876.0, Color(UiStyle.BRONZE_HI.r, UiStyle.BRONZE_HI.g, UiStyle.BRONZE_HI.b, al), 1.2)
	UiStyle.rule(self, gx1, gx1 + 170.0, 876.0, Color(UiStyle.BRONZE_HI.r, UiStyle.BRONZE_HI.g, UiStyle.BRONZE_HI.b, al), 1.2)
	UiStyle.diamond(self, Vector2(gx0, 876.0), 5.0, UiStyle.with_a(UiStyle.GOLD, al + 0.2))
	UiStyle.diamond(self, Vector2(gx1, 876.0), 5.0, UiStyle.with_a(UiStyle.GOLD, al + 0.2))

# ---------------------------------------------------------------- letter-spaced text

func _tracked_w(kind: String, s: String, fs: int, track: float) -> float:
	var w := 0.0
	for i in s.length():
		w += UiStyle.text_w(kind, s.substr(i, 1), fs)
	return w + track * maxf(0.0, s.length() - 1.0)

## One line with extra space between the letters, centered on p.x. p.y is the baseline. Returns the width.
func _tracked(kind: String, p: Vector2, s: String, fs: int, col: Color, track: float, outline := 0, depth := 0, depth_col := Color(0.25, 0.13, 0.04)) -> float:
	var w := _tracked_w(kind, s, fs, track)
	var x := p.x - w * 0.5
	for i in s.length():
		var ch := s.substr(i, 1)
		UiStyle.text(self, kind, Vector2(x, p.y), ch, fs, col, UiStyle.HALIGN_LEFT, -1.0, outline, depth, depth_col)
		x += UiStyle.text_w(kind, ch, fs) + track
	return w
