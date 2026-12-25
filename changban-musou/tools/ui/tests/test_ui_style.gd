extends RefCounted
## UiStyle: text measuring, wrap, fit_size, ellipsize and para never draw outside their limits.

const LATIN := "The quick brown fox jumps over the lazy dog and keeps running far away from the old stone bridge."
const CHINESE := "趙雲字子龍,常山真定人。長坂之戰中單騎救主,七進七出,無人能擋,後世稱其一身都是膽。"

func _long(n: int) -> String:
	var s := ""
	while s.length() < n:
		s += LATIN + " " + CHINESE + " "
	return s

func test_fonts_exist() -> void:
	check(UiStyle.has_cjk(), "a Chinese font is available")
	for kind in ["title", "serif", "ui", "ui_bold"]:
		check(UiStyle.text_w(kind, "Hello", 24) > 20.0, "%s has a width" % kind)
		check(UiStyle.line_h(kind, 24) > 20.0 and UiStyle.ascent(kind, 24) > 10.0, "%s has a height" % kind)
	check(UiStyle.text_w("ui", "WWWW", 24) > UiStyle.text_w("ui", "iiii", 24), "wide letters are wider")
	check(UiStyle.text_w("ui", "", 24) == 0.0, "empty string has no width")
	check(UiStyle.font("serif") == UiStyle.font("serif"), "fonts are cached")

func test_wrap_latin() -> void:
	var lines := UiStyle.wrap_text("ui", LATIN, 24, 300.0)
	check(lines.size() > 2, "wraps into several lines (%d)" % lines.size())
	for l in lines:
		check(UiStyle.text_w("ui", l, 24) <= 300.0, "line fits: %s" % l)
	check(" ".join(lines) == LATIN, "no word is lost or changed")

func test_wrap_chinese() -> void:
	var lines := UiStyle.wrap_text("title", CHINESE, 28, 220.0)
	check(lines.size() > 2, "wraps (%d lines)" % lines.size())
	var joined := ""
	for l in lines:
		check(UiStyle.text_w("title", l, 28) <= 220.0, "line fits: %s" % l)
		joined += l
	check(joined == CHINESE, "no character is lost")

func test_wrap_mixed_and_forced_breaks() -> void:
	check(UiStyle.wrap_text("ui", "one\ntwo\n\nfour", 24, 400.0).size() == 4, "newlines force breaks")
	check(UiStyle.wrap_text("ui", "", 24, 400.0).size() == 1, "empty text is one empty line")
	var lines := UiStyle.wrap_text("ui", "Zhao Yun 趙雲 rides again", 24, 150.0)
	check(" ".join(lines).replace("  ", " ").length() >= 20, "mixed text survives")
	for l in lines:
		check(UiStyle.text_w("ui", l, 24) <= 150.0, "mixed line fits: %s" % l)

func test_wrap_long_word_is_not_lost() -> void:
	var w := "Supercalifragilisticexpialidocious"
	var lines := UiStyle.wrap_text("ui", w, 24, 100.0)
	check(lines.size() == 1 and lines[0] == w, "a word wider than the box stays on one line")

func test_fit_size() -> void:
	check(UiStyle.fit_size("ui", "Short", 30, 500.0) == 30, "short text keeps its size")
	var lo := maxi(UiStyle.MIN_TEXT, int(40 * 0.7))
	check(UiStyle.fit_size("ui", _long(400), 40, 200.0) == lo, "never below 70 percent: %d" % lo)
	var mid := "A medium sized title for a menu"
	var w := UiStyle.text_w("serif", mid, 40) * 0.8
	var sz := UiStyle.fit_size("serif", mid, 40, w)
	check(sz < 40 and sz >= lo, "shrinks (%d)" % sz)
	check(UiStyle.text_w("serif", mid, sz) <= w, "and then fits")
	check(UiStyle.fit_size("serif", mid, 40, w, 38) >= 38, "min_size is respected")
	check(UiStyle.fit_size("ui", "x", 10, 100.0) <= 10, "never above the requested size")

func test_ellipsize_never_exceeds_width() -> void:
	var texts := [LATIN, CHINESE, "Armory and Heroes of the Three Kingdoms", "趙子龍", "W", "Wei  魏"]
	for s in texts:
		for kind in ["ui", "serif", "title"]:
			for w in [40.0, 60.0, 90.0, 140.0, 260.0, 500.0, 1200.0]:
				var e := UiStyle.ellipsize(kind, s, 24, w)
				var tw := UiStyle.text_w(kind, e, 24)
				check(tw <= w or e == "…", "%s w=%d: '%s' is %d wide" % [kind, int(w), e, int(tw)])
				if UiStyle.text_w(kind, s, 24) <= w:
					check(e == s, "text that fits is not changed")
				else:
					check(e.ends_with("…"), "cut text ends with an ellipsis")

func test_text_stays_inside_max_w() -> void:
	var ci := Control.new()
	var cases := [[UiStyle.HALIGN_LEFT, 300.0], [UiStyle.HALIGN_CENTER, 300.0], [UiStyle.HALIGN_RIGHT, 300.0]]
	for c in cases:
		ci.test_clear_calls()
		UiStyle.text(ci, "serif", Vector2(400.0, 200.0), _long(300), 40, Color.WHITE, c[0], c[1])
		var rects: Array = ci.test_text_rects()
		check(rects.size() == 1, "one string drawn")
		var r: Rect2 = rects[0]
		var left := 400.0 if c[0] == UiStyle.HALIGN_LEFT else (250.0 if c[0] == UiStyle.HALIGN_CENTER else 100.0)
		check(r.position.x >= left - 0.5 and r.end.x <= left + 300.5, "align %d: x %.1f..%.1f inside %.0f..%.0f" % [c[0], r.position.x, r.end.x, left, left + 300.0])
	check(ci.test_text_rects().size() == 1, "still one")
	ci.test_clear_calls()
	UiStyle.text(ci, "ui", Vector2.ZERO, "", 24, Color.WHITE)
	check(ci.test_call_count() == 0, "empty text draws nothing")

func test_text_outline_and_depth_draw_extra_strings() -> void:
	var ci := Control.new()
	UiStyle.text(ci, "serif", Vector2(100.0, 100.0), "Hi", 30, Color.WHITE, UiStyle.HALIGN_LEFT, -1.0, 3, 2)
	check(ci.test_call_count() == 4, "2 depth layers + outline + fill (%d)" % ci.test_call_count())

func test_para_never_draws_outside_its_box() -> void:
	var ci := Control.new()
	var boxes := [Rect2(100.0, 200.0, 400.0, 150.0), Rect2(50.0, 50.0, 220.0, 60.0), Rect2(10.0, 10.0, 600.0, 400.0), Rect2(0.0, 0.0, 120.0, 40.0)]
	for kind in ["ui", "serif", "title"]:
		for box in boxes:
			for text in [_long(2000), CHINESE, "Short.", LATIN]:
				ci.test_clear_calls()
				var n := UiStyle.para(ci, kind, box, text, 26, Color.WHITE, 1.4, 0, UiStyle.HALIGN_LEFT)
				var rects: Array = ci.test_text_rects()
				check(rects.size() == n, "%d lines drawn, %d reported" % [rects.size(), n])
				for r in rects:
					check(r.position.x >= box.position.x - 0.5 and r.end.x <= box.end.x + 0.5, "%s %s: line x %.1f..%.1f inside box %.0f..%.0f" % [kind, str(box.size), r.position.x, r.end.x, box.position.x, box.end.x])
					check(r.position.y >= box.position.y - 0.5 and r.end.y <= box.end.y + 0.5, "%s %s: line y %.1f..%.1f inside box %.0f..%.0f" % [kind, str(box.size), r.position.y, r.end.y, box.position.y, box.end.y])

func test_para_centered_and_max_lines() -> void:
	var ci := Control.new()
	var box := Rect2(100.0, 100.0, 500.0, 400.0)
	var n := UiStyle.para(ci, "ui", box, _long(1000), 24, Color.WHITE, 1.4, 3, UiStyle.HALIGN_CENTER)
	check(n == 3, "max_lines is respected (%d)" % n)
	for r in ci.test_text_rects():
		check(absf((r.position.x + r.end.x) * 0.5 - 350.0) < 1.0 or r.size.x >= 499.0, "centered line")
	check(ci.test_texts()[2].ends_with("…"), "the last line is cut with an ellipsis")
	check(UiStyle.para(ci, "ui", Rect2(0.0, 0.0, 4.0, 4.0), "x", 24, Color.WHITE) == 0, "a tiny box draws nothing")
	check(UiStyle.para(ci, "ui", box, "", 24, Color.WHITE) == 0, "empty text draws nothing")

func test_para_h_matches_wrap() -> void:
	var h := UiStyle.para_h("ui", LATIN, 24, 300.0)
	var lines := UiStyle.wrap_text("ui", LATIN, 24, 300.0)
	check(h == lines.size() * roundf(24 * 1.4), "para_h is lines x line height")

func test_fit_log() -> void:
	UiStyle.log_fit = true
	UiStyle.fit_log = []
	var ci := Control.new()
	UiStyle.text(ci, "ui", Vector2.ZERO, "short", 24, Color.WHITE, UiStyle.HALIGN_LEFT, 400.0)
	check(UiStyle.fit_log.is_empty(), "no entry when the text fits")
	UiStyle.text(ci, "ui", Vector2.ZERO, _long(200), 24, Color.WHITE, UiStyle.HALIGN_LEFT, 100.0)
	check(UiStyle.fit_log.size() == 1 and UiStyle.fit_log[0].begins_with("cut"), "one 'cut' entry")
	UiStyle.log_fit = false

func test_helpers() -> void:
	check(UiStyle.rank_value("S") > UiStyle.rank_value("A") and UiStyle.rank_value("A") > UiStyle.rank_value("B"), "rank order")
	check(UiStyle.rank_value("C") == 1 and UiStyle.rank_value("?") == 0, "rank values")
	check(UiStyle.kingdom_color("wei") == UiStyle.WEI and UiStyle.kingdom_color("x") == UiStyle.OTHER, "kingdom colors")
	check(UiStyle.kingdom_name("wu") == "Wu" and UiStyle.kingdom_cn("shu") == "蜀", "kingdom names")
	check(UiStyle.with_a(Color(1, 0.5, 0.25, 0.8), 0.5).a == 0.4, "with_a multiplies alpha")
	check(UiStyle.stars_w(3) == 3 * 9.0 * 2.6, "stars width")
	check(UiStyle.STAGE == Vector2(1920.0, 1080.0), "stage is 1920 x 1080")
	var c := UiStyle.BRONZE_HI
	c.r = 0.0
	check(UiStyle.BRONZE_HI.r > 0.9, "a constant cannot be changed through a copy")
