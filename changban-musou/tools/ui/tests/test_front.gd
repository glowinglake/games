extends RefCounted
## Front screens: title (early keys), menu (arrows reach every item, targets, quit flow, notice), credits (parser, scrolling, clipping),
## loading (progress rules), error (detail cut, back to menu).

const MD := "# Asset credits\n\nAll assets are free.\n\n## Music\n- **Strings** by Ann, [CC0](https://x.org/a_b) ok\n- `Drums` by Bo\n\n\n| Asset | License |\n|---|---|\n| Rock | CC0 |\n"

# ---------------------------------------------------------------- helpers

func _key(code: int, pressed := true) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	return e

func _click(button := MOUSE_BUTTON_LEFT) -> InputEventMouseButton:
	var e := InputEventMouseButton.new()
	e.button_index = button
	e.pressed = true
	e.position = Vector2(500.0, 500.0)
	return e

func _pad_button() -> InputEventJoypadButton:
	var e := InputEventJoypadButton.new()
	e.button_index = JOY_BUTTON_A
	e.pressed = true
	return e

## Records every go() and back_requested of a screen as [target, data].
func _spy(s: UiScreen) -> Array:
	var got: Array = []
	s.go.connect(func(target, data): got.append([target, data]))
	s.back_requested.connect(func(): got.append(["back", {}]))
	return got

func _open(s: UiScreen, ctx := {}) -> UiScreen:
	s.size = Vector2(1920.0, 1080.0)
	s.open(ctx)
	s.rebuild()
	return s

func _progress_profile() -> void:
	var d := Profile.data()
	(d["cleared"] as Array).append("yellow_turban")
	(d["stats"] as Dictionary)["battles"] = 3

func _flat(rows: Array) -> Array:
	var out: Array = []
	for r in rows:
		out.append("%s:%s" % [r["kind"], r["text"]])
	return out

func _within(r: Rect2, box: Rect2, tol := 1.0) -> bool:
	return r.position.x >= box.position.x - tol and r.end.x <= box.end.x + tol and r.position.y >= box.position.y - tol and r.end.y <= box.end.y + tol

# ---------------------------------------------------------------- title

func test_title_ignores_early_input() -> void:
	var s := _open(TitleScreen.new()) as TitleScreen
	var got := _spy(s)
	check(s.backdrop == "none", "title backdrop")
	s.t = 0.1
	s._input(_key(KEY_ENTER))
	s._input(_click())
	s._input(_pad_button())
	check(got.is_empty(), "keys, clicks and pad buttons in the first 0.4 s are ignored: %s" % str(got))
	s.t = 0.39
	s._input(_key(KEY_SPACE))
	check(got.is_empty(), "still ignored at 0.39 s")

func test_title_any_input_goes_to_menu() -> void:
	var kinds := ["key", "click", "right click", "pad"]
	for k in kinds:
		var s := _open(TitleScreen.new()) as TitleScreen
		var got := _spy(s)
		s.t = 0.5
		if k == "key":
			s._input(_key(KEY_X))
		elif k == "click":
			s._input(_click())
		elif k == "right click":
			s._input(_click(MOUSE_BUTTON_RIGHT))
		else:
			s._input(_pad_button())
		check(got.size() == 1 and got[0][0] == "menu", "%s -> go(menu): %s" % [k, str(got)])

func test_title_escape_echo_and_motion_do_nothing() -> void:
	var s := _open(TitleScreen.new()) as TitleScreen
	var got := _spy(s)
	s.t = 1.0
	s._input(_key(KEY_ESCAPE))
	check(got.is_empty(), "Esc does nothing (%s)" % str(got))
	var echo := _key(KEY_A)
	echo.echo = true
	s._input(echo)
	check(got.is_empty(), "key repeat does nothing")
	s._input(_key(KEY_A, false))
	check(got.is_empty(), "a key release does nothing")
	var m := InputEventMouseMotion.new()
	s._input(m)
	var wheel := _click(MOUSE_BUTTON_WHEEL_UP)
	s._input(wheel)
	check(got.is_empty(), "mouse motion and the wheel do nothing")
	s.on_back()
	check(got.is_empty(), "back does nothing")
	s._input(_key(KEY_ENTER))
	check(got.size() == 1 and got[0][0] == "menu", "Enter still starts")

func test_title_draws_texts_and_blinks() -> void:
	var s := _open(TitleScreen.new()) as TitleScreen
	s.t = 5.0
	s.test_clear_calls()
	s._draw()
	var texts := s.test_texts()
	check(texts.has("B") and texts.has("H") and texts.has("N"), "the English title is drawn letter by letter")
	check(texts.has("雄") or not UiStyle.has_cjk(), "the Chinese title is drawn")
	check(texts.has("Y"), "PRESS ANY KEY is on screen")
	UiNav.pad_mode = true
	s.test_clear_calls()
	s._draw()
	check(not s.test_texts().has("Y") and s.test_texts().has("A"), "the gamepad shows PRESS A")
	UiNav.pad_mode = false
	var early := _open(TitleScreen.new()) as TitleScreen
	early.t = 0.5
	early.test_clear_calls()
	early._draw()
	check(not early.test_texts().has("Y"), "no key prompt during the entrance")

# ---------------------------------------------------------------- menu

func _menu(progress := false, ctx := {"tip": 3}) -> MenuScreen:
	if progress:
		_progress_profile()
	return _open(MenuScreen.new(), ctx) as MenuScreen

func test_menu_new_profile_items_and_default_focus() -> void:
	var s := _menu()
	var ids: Array = []
	for it in s.items:
		ids.append(it.id)
	check(ids == ["campaign", "free", "gallery", "howto", "armory", "settings", "credits", "quit"], "8 items: %s" % str(ids))
	check(s.focus_id == "campaign", "default focus is Campaign (%s)" % s.focus_id)

func test_menu_with_progress_has_continue_on_top() -> void:
	var s := _menu(true)
	check(s.items.size() == 9 and s.items[0].id == "continue", "Continue is the first of 9 items")
	check(s.focus_id == "continue", "Continue has the default focus (%s)" % s.focus_id)
	var got := _spy(s)
	s.activate(s.focused())
	check(got == [["campaign", {}]], "Continue goes to the campaign map: %s" % str(got))

func test_menu_battles_played_also_shows_continue() -> void:
	var d := Profile.data()
	(d["stats"] as Dictionary)["battles"] = 1
	var s := _open(MenuScreen.new(), {}) as MenuScreen
	check(s.items.size() == 9 and s.items[0].id == "continue", "one battle played is progress")

func test_menu_every_item_reachable_with_arrows() -> void:
	for progress in [false, true]:
		var s := _menu(progress)
		var want: Array = []
		for it in s.items:
			want.append(it.id)
		var seen: Array = [s.focus_id]
		for i in range(want.size() - 1):
			s.move_focus(Vector2i(0, 1))
			seen.append(s.focus_id)
		check(seen == want, "down visits every item in order (progress %s): %s" % [str(progress), str(seen)])
		s.move_focus(Vector2i(0, 1))
		check(s.focus_id == want[0], "down from the last wraps to the first (%s)" % s.focus_id)
		s.move_focus(Vector2i(0, -1))
		check(s.focus_id == want[want.size() - 1], "up from the first wraps to the last (%s)" % s.focus_id)
		for i in range(want.size() - 1):
			s.move_focus(Vector2i(0, -1))
		check(s.focus_id == want[0], "up visits them all backwards")

func test_menu_wasd_keys_move_focus() -> void:
	var s := _menu()
	Input.test_set_key(KEY_S, true)
	s._poll_nav(0.016)
	check(s.focus_id == "free", "S moves down (%s)" % s.focus_id)
	Input.test_set_key(KEY_S, false)
	s._poll_nav(0.016)
	Input.test_set_key(KEY_W, true)
	s._poll_nav(0.016)
	check(s.focus_id == "campaign", "W moves up (%s)" % s.focus_id)
	Input.test_clear()

func test_menu_activation_emits_the_right_targets() -> void:
	var want := {"campaign": "campaign", "free": "free", "gallery": "gallery", "armory": "armory", "settings": "settings", "credits": "credits"}
	for id in want:
		var s := _menu()
		var got := _spy(s)
		s.set_focus(id, true)
		s._input(_key(KEY_ENTER))
		check(got == [[want[id], {}]], "%s -> go(%s): %s" % [id, want[id], str(got)])
	var m := _menu()
	var g2 := _spy(m)
	m.activate(m.item_by_id("free"))
	check(g2.size() == 1 and g2[0][0] == "free", "a click (activate) works as well")

func test_menu_quit_flow() -> void:
	var s := _menu()
	var got := _spy(s)
	s.set_focus("quit", true)
	s._input(_key(KEY_ENTER))
	check(s.modal_open() and got.is_empty(), "Quit opens a dialog and emits nothing yet")
	s.rebuild()
	check(s.focus_id == "modal_no", "the dialog starts on Stay (%s)" % s.focus_id)
	s.activate(s.focused())
	check(not s.modal_open() and got.is_empty(), "Stay closes the dialog")
	check(s.focus_id == "quit", "focus returns to Quit (%s)" % s.focus_id)
	s.rebuild()
	s._input(_key(KEY_ENTER))
	s.rebuild()
	s.move_focus(Vector2i(-1, 0))
	check(s.focus_id == "modal_yes", "left moves to Quit")
	s.activate(s.focused())
	check(got == [["quit", {}]], "Quit emits go(quit): %s" % str(got))

func test_menu_back_key_opens_the_quit_dialog() -> void:
	var s := _menu()
	var got := _spy(s)
	s._input(_key(KEY_ESCAPE))
	check(s.modal_open() and got.is_empty(), "Esc opens the same dialog")
	s.rebuild()
	s._input(_key(KEY_ESCAPE))
	check(not s.modal_open() and got.is_empty(), "Esc inside the dialog answers Stay")
	s._input(_key(KEY_ESCAPE))
	s.rebuild()
	s._back_input()
	check(got.is_empty(), "no go(quit) without a yes")
	var s2 := _menu()
	var g2 := _spy(s2)
	s2.on_back()
	s2.rebuild()
	s2.activate(s2.item_by_id("modal_yes"))
	check(g2 == [["quit", {}]], "back, then Quit, emits go(quit)")

func _has_text(s: UiScreen, part: String) -> bool:
	s.test_clear_calls()
	s._draw()
	return "|".join(PackedStringArray(s.test_texts())).find(part) >= 0

func test_menu_notice_toast_shows_six_seconds() -> void:
	var note := "The save file was damaged. The last backup was restored."
	var s := _menu(false, {"notice": note, "tip": 1})
	var seen: Array = []
	for tt in [0.1, 1.0, 5.5, 7.5]:
		s.t = tt
		seen.append(_has_text(s, "The save file was damaged"))
	check(seen == [false, true, true, false], "toast at 0.1 s, 1 s, 5.5 s, 7.5 s: %s" % str(seen))
	var quiet := _menu()
	quiet.t = 1.0
	check(not _has_text(quiet, "damaged"), "no notice, no toast")

func test_menu_record_numbers() -> void:
	var d := Profile.data()
	d["gold"] = 12450
	var st: Dictionary = d["stats"]
	st["wins"] = 21
	st["kos"] = 18342
	st["battles"] = 27
	var s := _menu(false, {"tip": 5})
	s.t = 3.0
	s.test_clear_calls()
	s._draw()
	var all := "|".join(PackedStringArray(s.test_texts()))
	check(all.find("12,450") >= 0, "gold with a thousands mark")
	check(all.find("18,342") >= 0 and all.find("|21|") >= 0, "K.O. and wins")
	check(all.find("6 / %d" % Profile.playable_ids().size()) >= 0, "starter heroes n / total")
	check(all.find(UiText.tip(5).substr(0, 12)) >= 0, "the fixed tip is shown")

# ---------------------------------------------------------------- credits

func test_credits_parse_markdown() -> void:
	var rows := CreditsScreen.parse(MD)
	var want := ["title:Asset credits", "gap:", "line:All assets are free.", "gap:", "head:Music", "line:Strings by Ann, CC0 ok", "line:Drums by Bo", "gap:", "line:Rock  ·  CC0"]
	check(_flat(rows) == want, "parsed rows: %s" % str(_flat(rows)))

func test_credits_parse_edges() -> void:
	check(CreditsScreen.parse("").is_empty(), "empty text")
	check(CreditsScreen.parse("\n\n  \n").is_empty(), "blank lines only")
	var rows := CreditsScreen.parse("\n\n# T\r\n\r\n\r\n\r\ntext\r\n\n\n")
	check(_flat(rows) == ["title:T", "gap:", "line:text"], "CRLF, no leading, trailing, or double gaps: %s" % str(_flat(rows)))
	var c := CreditsScreen.parse("<!-- hidden\nstill hidden -->\n```\ncode\n```\n---\n* star bullet\n+ plus bullet\n> quote\n### Deep head ###")
	check(_flat(c) == ["line:code", "gap:", "line:star bullet", "line:plus bullet", "line:quote", "head:Deep head"], "comments, fences, rules: %s" % str(_flat(c)))
	var l := CreditsScreen.parse("See [the **docs**](http://a.b/c(d)) and ![logo](x.png).")
	check(_flat(l) == ["line:See the docs and logo."], "links and images keep only the label: %s" % str(_flat(l)))
	var br := CreditsScreen.parse("A [broken link](no close and `code` and [ok](y).")
	check(_flat(br) == ["line:A [broken link](no close and code and ok."], "an open link stays as it is: %s" % str(_flat(br)))
	var t := CreditsScreen.parse("| a | b |\n|:--|--:|\n| 1 | `2` |\n| 3 |  |")
	check(_flat(t) == ["line:1  ·  2", "line:3"], "table rows: %s" % str(_flat(t)))

func test_credits_builtin_block() -> void:
	var b := CreditsScreen.builtin()
	var heads: Array = []
	for r in b:
		if r["kind"] == "head":
			heads.append(r["text"])
	check(heads == ["Design and code", "Characters and weapons", "World and maps", "Effects", "Music and sound", "Special thanks"], "section titles: %s" % str(heads))
	check(b[0]["kind"] == "title" and b[0]["text"] == UiText.GAME_TITLE, "first row is the game title")

func _credits(md: String) -> CreditsScreen:
	var s := _open(CreditsScreen.new(), {"markdown": md}) as CreditsScreen
	s.tick(1.6)
	return s

func test_credits_wraps_long_lines() -> void:
	var long := "word ".repeat(120) + "https://example.org/" + "abcdefghij".repeat(30) + " 趙雲單騎救主".repeat(40)
	var s := _credits("# Long\n- " + long)
	var worst := 0.0
	var n := 0
	for row in s._rows:
		var m := CreditsScreen._metrics(String(row["kind"]))
		for line in row["lines"]:
			worst = maxf(worst, UiStyle.text_w(String(m[0]), String(line), int(m[1])))
			n += 1
	check(n > 8, "the long line became many lines (%d)" % n)
	check(worst <= CreditsScreen.TEXT_W + 1.0, "every line fits the text width (%d)" % int(worst))

func test_credits_auto_scroll_and_hand_scroll_pause() -> void:
	var s := _credits(MD)
	var p0 := s.scroll_pos()
	s.tick(1.0)
	check(is_equal_approx(s.scroll_pos(), p0 + CreditsScreen.AUTO_SPEED), "auto scroll moves up the text (%f -> %f)" % [p0, s.scroll_pos()])
	var p1 := s.scroll_pos()
	s.on_scroll(1)
	check(s.scroll_pos() > p1, "wheel down scrolls the text up")
	var p2 := s.scroll_pos()
	s.tick(2.9)
	check(s.scroll_pos() == p2, "auto scroll is paused for 3 s after a hand scroll")
	s.tick(0.3)
	s.tick(0.5)
	check(s.scroll_pos() > p2, "auto scroll runs again after the pause")
	var p3 := s.scroll_pos()
	Input.test_set_key(KEY_S, true)
	s.tick(0.25)
	check(s.scroll_pos() > p3 + 100.0, "S / Down scrolls by hand")
	Input.test_set_key(KEY_S, false)
	var p4 := s.scroll_pos()
	s.tick(1.0)
	check(s.scroll_pos() == p4, "and pauses the auto scroll")
	Input.test_set_key(KEY_W, true)
	for i in 80:
		s.tick(0.1)
	Input.test_clear()
	check(s.scroll_pos() == CreditsScreen.MIN_SCROLL, "Up stops at the top (%f)" % s.scroll_pos())
	s.on_tab(1)
	check(s.scroll_pos() > 400.0, "page down")

func test_credits_loops_at_the_end() -> void:
	var s := _credits(MD)
	s._scroll = s.total_height()
	s.tick(0.1)
	var end_pos := s.scroll_pos()
	check(end_pos < s.total_height() and end_pos > 0.0, "it stops with the last section in view (%f)" % end_pos)
	s.tick(2.0)
	check(s.scroll_pos() == end_pos, "and holds there")
	s.tick(1.1)
	s.tick(0.1)
	check(s.scroll_pos() < 0.0, "then the text starts again from the bottom (%f)" % s.scroll_pos())
	s.tick(1.0)
	check(s.scroll_pos() > CreditsScreen.MIN_SCROLL - 700.0, "and scrolls on")

func test_credits_never_draws_outside_the_box() -> void:
	var worst := "# A very long title that wraps over several lines in the scroll panel so that it is cut by the edges\n" + "line with many words ".repeat(30) + "\n## Head ".repeat(1) + "\n- " + "Supercalifragilistic".repeat(12) + "\n- one\n- two\n- three"
	var s := _credits(MD + "\n" + worst)
	var total := s.total_height()
	var count := 0
	for v in [-140.0, -60.0, 0.0, 37.0, 200.0, 333.0, 500.0, 777.0, 1000.0, total * 0.5, total - 400.0, total - 100.0, total]:
		s._scroll = v
		s.test_clear_calls()
		s._draw_rows()
		for r in s.test_text_rects():
			count += 1
			check(_within(r, CreditsScreen.BOX, 1.0), "text rect inside the box at scroll %d: %s" % [int(v), str(r)])
	check(count > 40, "texts were drawn (%d)" % count)
	check(CreditsScreen.BOX.position.x >= CreditsScreen.PANEL.position.x and CreditsScreen.BOX.end.x <= CreditsScreen.PANEL.end.x and CreditsScreen.BOX.end.y <= CreditsScreen.PANEL.end.y, "the box is inside the panel")

func test_credits_back_and_item() -> void:
	var s := _credits(MD)
	var got := _spy(s)
	s._input(_key(KEY_ESCAPE))
	check(got == [["back", {}]], "Esc goes back: %s" % str(got))
	check(s.items.size() == 1 and s.focus_id == "back", "one Back button with focus")
	s._input(_key(KEY_ENTER))
	check(got.size() == 2, "Enter on Back goes back")
	s._back_input()
	check(got.size() == 3, "right click / B goes back")

func test_credits_markdown_rows_follow_the_built_in_block() -> void:
	var s := _open(CreditsScreen.new(), {}) as CreditsScreen
	check(s._rows.size() > 12, "the built-in block alone gives rows (%d)" % s._rows.size())
	var s2 := _open(CreditsScreen.new(), {"markdown": "## Extra section\n- extra line"}) as CreditsScreen
	var texts: Array = []
	for row in s2._rows:
		for l in row["lines"]:
			texts.append(l)
	check(texts.has("EXTRA SECTION") and texts.has("extra line"), "the markdown rows are in the list")
	check(texts.find("EXTRA SECTION") > texts.find("SPECIAL THANKS"), "and they come after the built-in sections")
	var s3 := _open(CreditsScreen.new(), {"markdown": "plain line without a heading"}) as CreditsScreen
	var t3: Array = []
	for row in s3._rows:
		for l in row["lines"]:
			t3.append(l)
	check(t3.has("ASSETS AND LICENSES"), "a markdown text without a heading gets one")

# ---------------------------------------------------------------- loading

func _loading(campaign := "changban", hero := "zhao_yun") -> LoadingScreen:
	return _open(LoadingScreen.new(), {"cfg": {"campaign": campaign, "hero": hero, "weapon": 1, "difficulty": "hard", "mode": "campaign"}}) as LoadingScreen

func test_loading_progress_is_monotonic() -> void:
	var s := _loading()
	var last := 0.0
	var shown_last := 0.0
	for p in [0.1, 0.3, 0.2, 0.6, 0.05, 0.6, 0.9, 0.4]:
		s.set_progress(p)
		check(s.target() >= last, "the target never goes back (%f after %f)" % [s.target(), last])
		last = s.target()
		for i in 5:
			s.tick(1.0 / 30.0)
			check(s.bar_value() >= shown_last - 0.00001, "the bar never goes back (%f after %f)" % [s.bar_value(), shown_last])
			shown_last = s.bar_value()
	check(last == 0.9, "the target is the highest value (%f)" % last)
	s.set_progress(2.5)
	check(s.target() == 1.0, "values above 1 are clamped")
	s.set_progress(-3.0)
	check(s.target() == 1.0, "values below 0 are ignored")

func test_loading_eases_toward_the_target() -> void:
	var s := _loading()
	s.set_progress(0.5)
	s.tick(1.0 / 30.0)
	check(s.bar_value() > 0.0 and s.bar_value() < 0.5, "one frame moves part of the way (%f)" % s.bar_value())
	for i in 120:
		s.tick(1.0 / 30.0)
	check(is_equal_approx(s.bar_value(), 0.5) and s.percent() == 50, "it arrives (%f, %d)" % [s.bar_value(), s.percent()])

func test_loading_never_shows_100_before_done() -> void:
	var s := _loading()
	s.set_progress(0.9999)
	for i in 300:
		s.tick(1.0 / 30.0)
	check(s.percent() == 99, "0.9999 shows 99 (%d)" % s.percent())
	check(s.bar_value() < 1.0, "the bar is not full (%f)" % s.bar_value())
	s.test_clear_calls()
	s._draw()
	check(s.test_texts().has("99%") and not s.test_texts().has("100%"), "99% is on screen")
	s.set_progress(1.0)
	s.tick(1.0 / 30.0)
	check(s.percent() == 100 and s.bar_value() == 1.0, "100 at progress 1.0 (%d, %f)" % [s.percent(), s.bar_value()])
	var u := _loading()
	u.set_progress(0.5)
	for i in 120:
		u.tick(1.0 / 30.0)
	u.set_progress(1.0)
	check(u.percent() == 50 and u.bar_value() < 1.0, "100 waits until the bar has arrived (%d)" % u.percent())
	for i in 300:
		u.tick(1.0 / 30.0)
	check(u.percent() == 100 and u.bar_value() == 1.0, "and then it shows 100 (%d)" % u.percent())

func test_loading_status_text() -> void:
	var s := _loading()
	check(s.status_text() != "", "there is a default status")
	s.set_progress(0.2, "Loading the terrain")
	check(s.status_text() == "Loading the terrain", "status from App")
	s.set_progress(0.3)
	check(s.status_text() == "Loading the terrain", "an empty text keeps the last one")
	s.open({"cfg": {}})
	check(s.target() == 0.0 and s.percent() == 0 and s.bar_value() == 0.0, "open() resets the bar")
	check(s.status_text() != "Loading the terrain", "and the status")

func test_loading_tip_is_stable_and_changes_every_7_seconds() -> void:
	var a := _loading("changban")
	var b := _loading("changban")
	var c := _loading("red_cliffs")
	check(a.current_tip() == b.current_tip(), "the same campaign starts on the same tip")
	check(LoadingScreen.stable_hash("changban") == LoadingScreen.stable_hash("changban") and LoadingScreen.stable_hash("changban") != LoadingScreen.stable_hash("guandu"), "stable hash")
	var t0 := a.current_tip()
	a.t = 6.9
	check(a.current_tip() == t0, "same tip before 7 s")
	a.t = 7.1
	check(a.current_tip() != t0, "new tip after 7 s")
	a.t = 14.1
	check(a.current_tip() != t0, "and again")
	check(c.current_tip() != "", "tip text exists")

func test_loading_missing_data_does_not_crash() -> void:
	var s := _open(LoadingScreen.new(), {"cfg": {"campaign": "nowhere", "hero": "nobody", "weapon": 9}}) as LoadingScreen
	s.set_progress(0.3)
	s.tick(0.1)
	s.test_clear_calls()
	s._draw()
	check(s.test_call_count() > 50, "it still draws")
	var e := _open(LoadingScreen.new(), {}) as LoadingScreen
	e.test_clear_calls()
	e._draw()
	check(e.test_call_count() > 50, "no cfg at all still draws")
	s._input(_key(KEY_ESCAPE))
	check(s.active, "Esc does not close the loading screen")

func test_loading_shows_campaign_and_hero() -> void:
	var s := _loading("changban", "zhao_yun")
	s.t = 3.0
	s.set_progress(0.5)
	s.test_clear_calls()
	s._draw()
	var all := "|".join(PackedStringArray(s.test_texts()))
	var camp := GameData.campaign("changban")
	check(all.find(String(camp.get("title_cn", "?"))) >= 0 or all.find(String(camp.get("title", "?")).to_upper()) >= 0, "campaign title shown")
	check(all.find("AD %d" % int(camp.get("year", 0))) >= 0, "year")
	check(all.find(String(GameData.hero("zhao_yun").get("name_cn", "?"))) >= 0 or all.find(String(GameData.hero("zhao_yun").get("name", "?"))) >= 0, "hero name")

# ---------------------------------------------------------------- error

func _error(ctx: Dictionary) -> ErrorScreen:
	return _open(ErrorScreen.new(), ctx) as ErrorScreen

func test_error_defaults_and_back_to_menu() -> void:
	var s := _error({})
	var got := _spy(s)
	s.t = 2.0
	s.test_clear_calls()
	s._draw()
	var all := "|".join(PackedStringArray(s.test_texts()))
	check(all.find("SOMETHING WENT WRONG") >= 0, "default title")
	check(all.find("Back to menu") >= 0, "button text")
	check(s.items.size() == 1 and s.focus_id == "menu", "one button, focused")
	s._input(_key(KEY_ENTER))
	check(got == [["menu", {}]], "Enter -> go(menu): %s" % str(got))
	s._input(_key(KEY_ESCAPE))
	check(got.size() == 2 and got[1][0] == "menu", "Esc -> go(menu) too")
	s.activate(s.item_by_id("menu"))
	check(got.size() == 3, "click -> go(menu)")

func test_error_detail_is_cut_to_six_lines_with_an_ellipsis() -> void:
	var detail := ""
	for i in 90:
		detail += "word%02d " % i
	var s := _error({"title": "T", "message": "M", "detail": detail})
	s.t = 2.0
	s.test_clear_calls()
	s._draw()
	var lines: Array = []
	for tx in s.test_texts():
		if String(tx).begins_with("word"):
			lines.append(tx)
	check(lines.size() == 6, "six detail lines (%d)" % lines.size())
	check(String(lines[lines.size() - 1]).ends_with("…"), "the last one ends with an ellipsis: %s" % str(lines.back()))
	var short := _error({"title": "T", "message": "M", "detail": "word00 word01"})
	short.t = 2.0
	short.test_clear_calls()
	short._draw()
	var n := 0
	for tx in short.test_texts():
		if String(tx).begins_with("word"):
			n += 1
			check(not String(tx).ends_with("…"), "short detail is not cut")
	check(n == 1, "a short detail is one line (%d)" % n)

func test_error_long_words_wrap_inside_the_box() -> void:
	var detail := "res://" + "very_long_folder_name/".repeat(20) + "file.gd:123"
	var s := _error({"title": "T", "message": "M", "detail": detail})
	s.t = 2.0
	s.test_clear_calls()
	s._draw()
	var panel := Rect2(s._panel.position + s.stage.position - Vector2(0.0, 60.0), s._panel.size + Vector2(0.0, 60.0))
	var rows := 0
	for r in s.test_text_rects():
		check(_within(r, panel, 0.5), "text inside the panel: %s" % str(r))
		rows += 1
	check(rows > 5, "texts drawn (%d)" % rows)
	check(s._det_r.size.y > 0.0 and s._det_r.end.y < s._panel.end.y, "the detail box is inside the panel")

func test_error_panel_stays_on_the_stage_for_long_texts() -> void:
	var s := _error({"title": "x ".repeat(40), "message": "word ".repeat(300), "detail": "detail ".repeat(300)})
	check(s._panel.position.y >= 0.0 and s._panel.end.y <= UiStyle.STAGE.y, "panel inside the stage (%s)" % str(s._panel))
	var it := s.item_by_id("menu")
	check(it != null and it.rect.end.y <= s._panel.end.y and it.rect.position.y >= s._det_r.end.y, "the button is under the detail box and inside the panel")
