class_name MenuScreen
extends UiScreen
## Main menu: a column of big buttons on the left, the player's record on the right, a tip, and a toast for a notice from App.
## ctx: {} (optional: notice: String, shown for 6 s; tip: int, fixed tip index for previews).

const BTN_X := 96.0
const BTN_W := 640.0
const BTN_H := 64.0
const COL_TOP := 196.0
const COL_H := 674.0
const PANEL := Rect2(860.0, 196.0, 964.0, 684.0)
const TOAST := Rect2(860.0, 906.0, 964.0, 80.0)
const TOAST_FROM := 0.4
const TOAST_TIME := 6.0
const TARGETS := {"continue": "campaign", "campaign": "campaign", "free": "free", "gallery": "gallery", "howto": "howto", "armory": "armory", "settings": "settings", "credits": "credits"}

var _rows: Array = []
var _tip := 0
var _notice := ""
var _rec: Dictionary = {}
## true until the player opened How to Play once: the button wears a small NEW tag.
var _howto_new := false

func on_open() -> void:
	backdrop = "ink"
	_notice = String(ctx.get("notice", ""))
	_tip = int(ctx.get("tip", int(Time.get_datetime_dict_from_system().get("minute", 0))))
	_rec = _read_record()
	_howto_new = not Profile.seen("howto_seen")
	_rows = []
	if _has_progress():
		_rows.append(["continue", "Continue", "繼續"])
	_rows.append(["campaign", "Campaign", "征戰"])
	_rows.append(["free", "Free Battle", "自由戰"])
	_rows.append(["gallery", "Heroes", "群英"])
	_rows.append(["howto", "How to Play", "戰法"])
	_rows.append(["armory", "Armory", "兵器庫"])
	_rows.append(["settings", "Settings", "設定"])
	_rows.append(["credits", "Credits", "製作"])
	_rows.append(["quit", "Quit", "離開"])

func _has_progress() -> bool:
	var st: Dictionary = Profile.data().get("stats", {})
	return Profile.cleared_count() > 0 or int(st.get("battles", 0)) > 0

func _read_record() -> Dictionary:
	var st: Dictionary = Profile.data().get("stats", {})
	var camp := GameData.campaign_ids()
	var ranks: Array = []
	for id in camp:
		var rank := ""
		if Profile.campaign_cleared(id):
			rank = String(Profile.best(id).get("rank", "C"))
		ranks.append([id, rank, Profile.campaign_unlocked(id)])
	return {
		"gold": Profile.gold(),
		"heroes": Profile.unlocked_heroes().size(), "heroes_max": Profile.playable_ids().size(),
		"camps": Profile.cleared_count(), "camps_max": camp.size(),
		"wins": int(st.get("wins", 0)), "battles": int(st.get("battles", 0)), "kos": int(st.get("kos", 0)),
		"ranks": ranks,
	}

# ---------------------------------------------------------------- items

func build() -> void:
	var n := _rows.size()
	var pitch := minf(BTN_H + 28.0, (COL_H - BTN_H) / maxf(1.0, n - 1.0))
	for i in n:
		add_item(String(_rows[i][0]), Rect2(BTN_X, COL_TOP + i * pitch, BTN_W, BTN_H))

func on_item(id: String, _it: UiItem) -> void:
	UiSound.play("ui_confirm")
	if id == "quit":
		_ask_quit()
		return
	var target := String(TARGETS.get(id, ""))
	if target != "":
		go.emit(target, {})

func on_back() -> void:
	_ask_quit()

func _ask_quit() -> void:
	show_modal("quit", "Quit?", "Leave the game? Your progress is saved.", "Quit", "Stay")

func on_modal(id: String, yes: bool) -> void:
	if id == "quit" and yes:
		go.emit("quit", {})

# ---------------------------------------------------------------- drawing

func paint() -> void:
	_header()
	_watermark(Vector2(1580.0, 690.0), 600.0)
	_buttons()
	_record_panel()
	_toast()
	footer([[UiNav.glyph("move"), "Move"], [UiNav.glyph("ok"), "Select"], [UiNav.glyph("back"), "Quit"]])

func _header() -> void:
	var k := ease_in(0.0, 0.5)
	var w := minf(UiStyle.text_w("serif", UiText.GAME_TITLE, 44), 760.0)
	UiStyle.text(self, "serif", Vector2(BTN_X, 104.0), UiText.GAME_TITLE, 44, UiStyle.with_a(UiStyle.GOLD, k), UiStyle.HALIGN_LEFT, 760.0, 6, 3, Color(0.35, 0.18, 0.06, k))
	if UiStyle.has_cjk():
		UiStyle.text(self, "title", Vector2(BTN_X + w + 26.0, 100.0), UiText.GAME_TITLE_CN, 36, UiStyle.with_a(UiStyle.PAPER, 0.8 * k), UiStyle.HALIGN_LEFT, 300.0, 4)
	UiStyle.text(self, "ui", Vector2(UiStyle.STAGE.x - BTN_X, 104.0), "Version " + UiText.VERSION, 20, UiStyle.with_a(UiStyle.PAPER_FAINT, k), UiStyle.HALIGN_RIGHT, 300.0)
	UiStyle.rule(self, BTN_X, UiStyle.STAGE.x - BTN_X, 138.0, UiStyle.BRONZE_HI, 2.0)
	UiStyle.diamond(self, Vector2(UiStyle.STAGE.x - BTN_X, 138.0), 5.0, UiStyle.GOLD)

## A big faint red seal behind the record panel.
func _watermark(c: Vector2, s: float) -> void:
	var a := 0.17 * ease_in(0.2, 0.8)
	draw_set_transform(stage.position + c, -0.09, Vector2.ONE)
	var r := Rect2(Vector2(-s, -s) * 0.5, Vector2(s, s))
	draw_rect(r, Color(UiStyle.SEAL.r, UiStyle.SEAL.g, UiStyle.SEAL.b, a))
	draw_rect(r.grow(-s * 0.05), Color(1.0, 0.55, 0.35, a * 1.3), false, s * 0.014)
	var glyph := UiText.GAME_TITLE_CN.substr(0, 1) if UiStyle.has_cjk() else "H"
	UiStyle.text(self, "title", Vector2(0.0, s * 0.3), glyph, int(s * 0.68), Color(0.98, 0.9, 0.78, a * 1.15), UiStyle.HALIGN_CENTER)
	draw_set_transform(stage.position, 0.0, Vector2.ONE)

func _buttons() -> void:
	var cjk := UiStyle.has_cjk()
	for i in _rows.size():
		var it := item_by_id(String(_rows[i][0]))
		if it == null:
			continue
		var k := ease_in(0.05 + i * 0.045, 0.4)
		var r := Rect2(it.rect.position + Vector2(-(1.0 - k) * 90.0, 0.0), it.rect.size)
		UiStyle.button(self, r, String(_rows[i][1]), state_of(it), t, String(_rows[i][2]) if cjk else "", 34)
		if _howto_new and String(_rows[i][0]) == "howto":
			_new_tag(r, k)

## A small gold plate "NEW" after the label of a button.
func _new_tag(r: Rect2, a: float) -> void:
	var w := 70.0
	var h := 28.0
	var x := r.position.x + 330.0
	var y := r.get_center().y - h * 0.5
	var pulse := 0.5 + 0.5 * sin(t * 4.0)
	UiStyle.glow(self, Vector2(x + w * 0.5, y + h * 0.5), 54.0, Color(1.0, 0.8, 0.3, (0.08 + 0.10 * pulse) * a), 4)
	draw_rect(Rect2(x - 2.0, y - 2.0, w + 8.0, h + 4.0), Color(0.12, 0.06, 0.02, 0.9 * a))
	UiStyle.quad(self, x, y, w, h, 8.0, Color(1.0, 0.92, 0.58, a), Color(0.92, 0.62, 0.2, a))
	UiStyle.text(self, "ui_bold", Vector2(x + w * 0.5 + 4.0, y + h - 7.0), "NEW", 19, Color(0.28, 0.09, 0.04, a), UiStyle.HALIGN_CENTER, w - 14.0)

func _record_panel() -> void:
	var k := ease_in(0.15, 0.5)
	var p := PANEL
	UiStyle.panel(self, Rect2(p.position + Vector2((1.0 - k) * 40.0, 0.0), p.size), "Profile", UiStyle.BRONZE_MID, 0.8)
	if k < 0.6:
		return
	var a := clampf((k - 0.6) / 0.4, 0.0, 1.0)
	var x0 := p.position.x + 40.0
	var x1 := p.end.x - 40.0
	var bw := (x1 - x0) / 3.0
	# Three big numbers: gold, battles won, K.O. They share one size, so that the longest still fits its column.
	var gold_s := UiText.num(int(_rec["gold"]))
	var wins_s := UiText.num(int(_rec["wins"]))
	var kos_s := UiText.num(int(_rec["kos"]))
	var ns := mini(UiStyle.fit_size("serif", gold_s, 54, bw - 110.0, 34), mini(UiStyle.fit_size("serif", wins_s, 54, bw - 40.0, 34), UiStyle.fit_size("serif", kos_s, 54, bw - 40.0, 34)))
	var gw := UiStyle.text_w("serif", gold_s, ns)
	var gx := x0 + bw * 0.5 + 24.0
	_coin(Vector2(gx - gw * 0.5 - 30.0, 294.0 - ns * 0.38), 22.0, a)
	_stat(Vector2(gx, 294.0), gold_s, "GOLD", ns, a)
	_stat(Vector2(x0 + bw * 1.5, 294.0), wins_s, "BATTLES WON", ns, a)
	_stat(Vector2(x0 + bw * 2.5, 294.0), kos_s, "TOTAL K.O.", ns, a)
	for i in range(1, 3):
		draw_line(Vector2(x0 + bw * i, 244.0), Vector2(x0 + bw * i, 332.0), UiStyle.with_a(UiStyle.BRONZE_MID, 0.6 * a), 1.0)
	UiStyle.divider(self, x0, x1, 366.0)
	# Bars.
	var fill := ease_in(0.5, 0.9)
	_bar_row(x0, x1, 412.0, "Heroes unlocked", int(_rec["heroes"]), int(_rec["heroes_max"]), Color(0.62, 0.95, 0.72), Color(0.12, 0.55, 0.32), fill, a)
	_bar_row(x0, x1, 466.0, "Campaigns cleared", int(_rec["camps"]), int(_rec["camps_max"]), Color(0.98, 0.84, 0.5), Color(0.7, 0.42, 0.12), fill, a)
	UiStyle.divider(self, x0, x1, 508.0)
	# Best rank medals, one slot for each campaign.
	UiStyle.text(self, "serif", Vector2(x0, 544.0), "Best ranks", 26, UiStyle.with_a(UiStyle.PAPER_DIM, a), UiStyle.HALIGN_LEFT, 300.0)
	_medals(x0, x1, 616.0, a)
	UiStyle.divider(self, x0, x1, 704.0)
	# Tip.
	var tipr := Rect2(x0, 738.0, x1 - x0, 122.0)
	draw_rect(tipr, Color(1.0, 0.9, 0.7, 0.045 * a))
	draw_rect(Rect2(tipr.position, Vector2(4.0, tipr.size.y)), UiStyle.with_a(UiStyle.BRONZE_HI, 0.9 * a))
	UiStyle.text(self, "serif", Vector2(tipr.position.x + 24.0, tipr.position.y + 36.0), "TIP", 24, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, 120.0, 3)
	UiStyle.diamond(self, Vector2(tipr.position.x + 84.0, tipr.position.y + 28.0), 4.0, UiStyle.with_a(UiStyle.BRONZE_HI, a))
	var tw := _balanced_w(UiText.tip(_tip), 25, tipr.size.x - 48.0)
	UiStyle.para(self, "ui", Rect2(tipr.position.x + 24.0, tipr.position.y + 48.0, tw, 70.0), UiText.tip(_tip), 25, UiStyle.with_a(UiStyle.PAPER, a), 1.38, 2)

## The narrowest width that keeps the same number of lines, so that the last line is not a single word.
func _balanced_w(s: String, fs: int, w: float) -> float:
	var n := UiStyle.wrap_text("ui", s, fs, w).size()
	var bw := w
	while bw > w * 0.6 and UiStyle.wrap_text("ui", s, fs, bw - 24.0).size() == n:
		bw -= 24.0
	return bw

func _stat(c: Vector2, value: String, caption: String, fs: int, a: float) -> void:
	UiStyle.text(self, "serif", c, value, fs, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_CENTER, 270.0, 5, 2, Color(0.35, 0.18, 0.06, a))
	UiStyle.text(self, "ui", Vector2(c.x, c.y + 40.0), caption, 20, UiStyle.with_a(UiStyle.PAPER_DIM, a), UiStyle.HALIGN_CENTER, 270.0)

func _bar_row(x0: float, x1: float, y: float, label: String, n: int, total: int, top: Color, bot: Color, fill: float, a: float) -> void:
	UiStyle.text(self, "serif", Vector2(x0, y + 9.0), label, 26, UiStyle.with_a(UiStyle.PAPER_DIM, a), UiStyle.HALIGN_LEFT, 280.0)
	var v := float(n) / maxf(1.0, float(total))
	UiStyle.bar(self, Rect2(x0 + 310.0, y - 10.0, 400.0, 22.0), v * fill, top, bot)
	UiStyle.text(self, "serif", Vector2(x1, y + 10.0), "%d / %d" % [n, total], 30, UiStyle.with_a(UiStyle.PAPER, a), UiStyle.HALIGN_RIGHT, 130.0)

func _medals(x0: float, x1: float, y: float, a: float) -> void:
	var ranks: Array = _rec["ranks"]
	var n := ranks.size()
	if n == 0:
		return
	var pitch := minf(88.0, (x1 - x0) / n)
	for i in n:
		var c := Vector2(x0 + pitch * (i + 0.5), y)
		var rank := String(ranks[i][1])
		if rank != "":
			UiStyle.medal(self, c, 32.0, rank, t)
		else:
			var unlocked := bool(ranks[i][2])
			draw_arc(c, 30.0, 0.0, TAU, 40, UiStyle.with_a(UiStyle.BRONZE_MID, (0.75 if unlocked else 0.35) * a), 2.0, true)
			draw_circle(c, 28.0, Color(0, 0, 0, 0.3 * a))
		UiStyle.text(self, "ui", Vector2(c.x, y + 62.0), str(i + 1), 18, UiStyle.with_a(UiStyle.PAPER_FAINT, a), UiStyle.HALIGN_CENTER, 40.0)

func _coin(c: Vector2, r: float, a: float) -> void:
	draw_circle(c + Vector2(2.0, 3.0), r + 1.0, Color(0, 0, 0, 0.45 * a))
	draw_circle(c, r, UiStyle.with_a(UiStyle.BRONZE_LO, a))
	draw_circle(c, r * 0.9, UiStyle.with_a(UiStyle.BRONZE_HI, a))
	draw_circle(c, r * 0.72, UiStyle.with_a(UiStyle.BRONZE_MID, a))
	draw_arc(c, r * 0.81, PI * 1.1, PI * 1.7, 14, Color(1.0, 0.96, 0.8, 0.7 * a), 2.0, true)
	var h := r * 0.32
	draw_rect(Rect2(c - Vector2(h, h), Vector2(h, h) * 2.0), Color(0.07, 0.04, 0.03, a))
	draw_rect(Rect2(c - Vector2(h, h), Vector2(h, h) * 2.0), UiStyle.with_a(UiStyle.BRONZE_HI, a), false, 1.5)

## The notice from App (for example a restored save) slides in from below, stays 6 seconds, and slides out.
func _toast() -> void:
	if _notice == "":
		return
	var tt := t - TOAST_FROM
	if tt < 0.0 or tt > TOAST_TIME + 0.4:
		return
	var k := minf(clampf(tt / 0.35, 0.0, 1.0), clampf((TOAST_TIME + 0.4 - tt) / 0.35, 0.0, 1.0))
	var r := Rect2(TOAST.position + Vector2(0.0, (1.0 - k) * 110.0), TOAST.size)
	UiStyle.panel(self, r, "", UiStyle.BRONZE_HI, 0.94)
	UiStyle.diamond(self, Vector2(r.position.x + 40.0, r.get_center().y), 8.0, UiStyle.GOLD)
	var tw := r.size.x - 100.0
	var ph := minf(UiStyle.para_h("ui", _notice, 24, tw, 1.3), r.size.y - 16.0)
	UiStyle.para(self, "ui", Rect2(r.position.x + 70.0, r.position.y + (r.size.y - ph) * 0.5, tw, ph), _notice, 24, UiStyle.PAPER, 1.3, 2)
