class_name ErrorScreen
extends UiScreen
## Error: a calm panel with a red seal, a title, a short message, a small detail box, and one button back to the menu.
## ctx: {title: String, message: String, detail: String}. The detail shows at most 6 lines and ends with "…" when it is longer.

const PANEL_W := 960.0
const TEXT_W := 800.0
const DETAIL_LINES := 6
const DEFAULT_TITLE := "Something went wrong"
const DEFAULT_MESSAGE := "The game could not continue. Go back to the menu and try again."

var _title := ""
var _message := ""
var _detail := ""
var _panel := Rect2()
var _msg_r := Rect2()
var _det_r := Rect2()
var _title_lines := PackedStringArray()

func on_open() -> void:
	backdrop = "ink"
	_title = String(ctx.get("title", ""))
	if _title == "":
		_title = DEFAULT_TITLE
	_message = String(ctx.get("message", ""))
	if _message == "":
		_message = DEFAULT_MESSAGE
	_detail = break_long("ui", String(ctx.get("detail", "")).strip_edges(), 20, TEXT_W - 40.0)

## Inserts spaces into words that are wider than max_w (paths, addresses, long ids), so that they can wrap.
static func break_long(kind: String, s: String, fs: int, max_w: float) -> String:
	var out := PackedStringArray()
	for w in s.split(" "):
		var word := String(w)
		if UiStyle.text_w(kind, word, fs) <= max_w:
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

func build() -> void:
	_title_lines = UiStyle.wrap_text("serif", _title.to_upper(), 44, PANEL_W - 80.0)
	if _title_lines.size() > 2:
		_title_lines = PackedStringArray([_title_lines[0], UiStyle.ellipsize("serif", " ".join(_title_lines.slice(1)), 44, PANEL_W - 80.0)])
	var extra := (_title_lines.size() - 1) * 52.0
	var msg_lines := mini(5, UiStyle.wrap_text("ui", _message, 28, TEXT_W).size())
	var msg_h := msg_lines * roundf(28.0 * 1.4)
	var det_h := 0.0
	if _detail != "":
		det_h = 30.0 + mini(DETAIL_LINES, UiStyle.wrap_text("ui", _detail, 20, TEXT_W - 40.0).size()) * roundf(20.0 * 1.4) + 16.0
	var h := 170.0 + extra + msg_h + (28.0 + det_h if det_h > 0.0 else 0.0) + 40.0 + 72.0 + 48.0
	var py := float(floori((UiStyle.STAGE.y - h) * 0.5)) + 16.0
	var px := (UiStyle.STAGE.x - PANEL_W) * 0.5
	_panel = Rect2(px, py, PANEL_W, h)
	_msg_r = Rect2(px + (PANEL_W - TEXT_W) * 0.5, py + 170.0 + extra, TEXT_W, msg_h)
	_det_r = Rect2(_msg_r.position.x, _msg_r.end.y + 28.0, TEXT_W, det_h)
	var by := _panel.end.y - 48.0 - 72.0
	add_item("menu", Rect2(UiStyle.STAGE.x * 0.5 - 220.0, by, 440.0, 72.0))

func on_item(id: String, _it: UiItem) -> void:
	if id == "menu":
		UiSound.play("ui_confirm")
		go.emit("menu", {})

## Back also leaves for the menu: this screen must never trap the player.
func on_back() -> void:
	go.emit("menu", {})

func paint() -> void:
	var k := ease_in(0.0, 0.5)
	# A dark veil over the ink backdrop keeps the screen quiet.
	draw_rect(Rect2(-stage.position, size), Color(0.01, 0.006, 0.005, 0.55 * k))
	draw_set_transform(stage.position + Vector2(0.0, (1.0 - k) * 26.0), 0.0, Vector2.ONE)
	var p := _panel
	UiStyle.panel(self, p, "", UiStyle.BRONZE_MID, 0.95)
	UiStyle.seal(self, Vector2(p.get_center().x, p.position.y), 96.0, UiText.GAME_TITLE_CN.substr(0, 1) if UiStyle.has_cjk() else "H")
	for i in _title_lines.size():
		UiStyle.text(self, "serif", Vector2(p.get_center().x, p.position.y + 116.0 + i * 52.0), _title_lines[i], 44, UiStyle.GOLD, UiStyle.HALIGN_CENTER, PANEL_W - 80.0, 5, 2, Color(0.35, 0.18, 0.06))
	UiStyle.divider(self, p.position.x + 60.0, p.end.x - 60.0, p.position.y + 144.0 + (_title_lines.size() - 1) * 52.0)
	UiStyle.para(self, "ui", _msg_r, _message, 28, UiStyle.PAPER, 1.4, 5, UiStyle.HALIGN_CENTER)
	if _detail != "":
		_detail_box()
	var it := item_by_id("menu")
	if it != null:
		draw_button(it, "Back to menu", "返回" if UiStyle.has_cjk() else "", 32)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)

func _detail_box() -> void:
	var r := _det_r
	draw_rect(r, Color(0, 0, 0, 0.35))
	draw_rect(r, UiStyle.with_a(UiStyle.BRONZE_MID, 0.45), false, 1.0)
	UiStyle.text(self, "ui_bold", Vector2(r.position.x + 20.0, r.position.y + 24.0), "DETAILS", 18, UiStyle.PAPER_FAINT, UiStyle.HALIGN_LEFT, 200.0)
	UiStyle.para(self, "ui", Rect2(r.position.x + 20.0, r.position.y + 30.0, r.size.x - 40.0, r.size.y - 38.0), _detail, 20, UiStyle.PAPER_DIM, 1.4, DETAIL_LINES, UiStyle.HALIGN_LEFT, 20)
