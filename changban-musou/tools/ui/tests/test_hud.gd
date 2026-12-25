extends RefCounted
## Hud: queues (banners, toasts, dialogue), the milestone signal, threat arrow choice, the minimap transform, officer bars, boss bar,
## tutorial progression, status badges, layout rects, and no error with an empty director state or a missing player.

const DT := 1.0 / 30.0

# ---------------------------------------------------------------- helpers

func _hud(preset := "calm", w := 1920.0, h := 1080.0, hints := true, seen := false) -> Hud:
	Profile.path = "user://t_hud_profile.json"
	Profile.reset_memory()
	Profile.set_setting("tutorial_hints", hints)
	if seen:
		Profile.mark_seen("tutorial_done")
	var hud := Hud.new()
	Node.new().get_tree().root.add_child(hud)
	hud.size = Vector2(w, h)
	_mock = HudMock.new()
	_mock.preset(preset)
	hud.setup(_mock)
	return hud

var _mock: HudMock = null

func _run(hud: Hud, secs: float) -> void:
	var n := int(round(secs / DT))
	for i in n:
		_mock.elapsed += DT
		hud.feed(_mock, DT)

func _cam() -> Camera3D:
	var cam := Node.new().get_tree().root.get_camera_3d()
	cam.test_set_projection(Vector2(960.0, 540.0), 40.0)
	cam.test_set_behind(false)
	cam.global_rotation = Vector3(0.0, 0.0, 0.0)
	return cam

# ---------------------------------------------------------------- banners

func test_banner_queue_never_overlaps() -> void:
	var h := _hud()
	h.banner("A", "first", "info")
	h.banner("B", "second", "good")
	h.banner("C", "third", "warn")
	check(h.notes.banner_now["title"] == "A", "the first banner shows at once")
	check(h.notes.banner_wait.size() == 2, "the others wait (%d)" % h.notes.banner_wait.size())
	_run(h, 2.9)
	check(h.notes.banner_now["title"] == "A", "a banner stays 3 s")
	_run(h, 0.3)
	check(h.notes.banner_now["title"] == "B" and h.notes.banner_wait.size() == 1, "then the next one")
	_run(h, 3.1)
	check(h.notes.banner_now["title"] == "C", "then the last one")
	_run(h, 3.1)
	check(h.notes.banner_now.size() == 0 and h.notes.banner_wait.size() == 0, "the queue ends empty")

func test_banner_queue_is_limited_and_defeat_has_its_own_screen() -> void:
	var h := _hud()
	for i in 9:
		h.banner("T%d" % i, "", "info")
	check(h.notes.banner_now["title"] == "T0", "the first stays")
	check(h.notes.banner_wait.size() == HudNotices.MAX_WAIT, "at most %d wait (%d)" % [HudNotices.MAX_WAIT, h.notes.banner_wait.size()])
	var d := _hud()
	d.banner("Defeat", "", "bad")
	check(d.notes.banner_now.size() == 0, "Defeat is not a normal banner")
	_run(d, 1.0)
	d.test_clear_calls()
	d._draw()
	check(d.test_texts().has("敗北") or d.test_texts().has("DEFEAT"), "Defeat shows the defeat screen")

func test_kinds_have_colors() -> void:
	var seen := {}
	for k in ["info", "good", "warn", "bad", "ms"]:
		seen[str(HudNotices.kind_color(k))] = true
	check(seen.size() >= 4, "info good warn bad differ (%d colors)" % seen.size())
	check(HudNotices.cn_title("Victory") != "" and HudNotices.cn_title("Other") == "", "known titles have a Chinese form")

# ---------------------------------------------------------------- milestone

func test_milestone_signal_every_hundred() -> void:
	var h := _hud()
	var got: Array = []
	h.milestone.connect(func(n: int) -> void: got.append(n))
	_mock.kos = 99
	_run(h, 0.1)
	check(got.size() == 0, "99 is no milestone")
	_mock.kos = 100
	_run(h, 0.1)
	check(got == [100], "100 fires once: %s" % str(got))
	_run(h, 0.5)
	check(got == [100], "it does not fire again")
	_mock.kos = 215
	_run(h, 0.1)
	check(got == [100, 200], "a jump over 200 fires 200: %s" % str(got))
	_mock.kos = 150
	_run(h, 0.1)
	check(got == [100, 200], "a lower count (a new battle) does not fire")
	check(h.notes.banner_now.size() > 0 or h.notes.banner_wait.size() > 0, "a milestone also shows a banner")

func test_milestone_banner_goes_first_but_does_not_interrupt() -> void:
	var h := _hud()
	h.banner("A", "", "info")
	h.banner("B", "", "info")
	h.notes.milestone(300)
	check(h.notes.banner_now["title"] == "A", "the banner on the screen stays")
	check(h.notes.banner_wait[0]["kind"] == "ms", "the milestone waits at the front")
	check(HudNotices._cn_num(300) == "三百人斬" and HudNotices._cn_num(100) == "百人斬" and HudNotices._cn_num(1000) == "千人斬", "Chinese counts")

# ---------------------------------------------------------------- toasts

func test_toast_stack_and_expiry() -> void:
	var h := _hud()
	for i in 6:
		h.message("Toast %d" % i, "info")
	check(h.notes.toasts.size() == HudNotices.MAX_TOASTS, "at most 4 toasts (%d)" % h.notes.toasts.size())
	check(h.notes.toasts[0]["text"] == "Toast 2" and h.notes.toasts[3]["text"] == "Toast 5", "the oldest leave first")
	_run(h, 2.9)
	check(h.notes.toasts.size() == 4, "they stay 3 s")
	_run(h, 0.3)
	check(h.notes.toasts.size() == 0, "then they are gone")
	h.message("Same", "good")
	_run(h, 0.5)
	h.message("Same", "good")
	check(h.notes.toasts.size() == 1, "the same text is not stacked twice")
	for k in ["info", "good", "warn", "bad", "loot"]:
		check(HudNotices.toast_color(k) != Color(0, 0, 0, 0), "color of %s" % k)

# ---------------------------------------------------------------- dialogue

func test_dialogue_types_36_chars_a_second_and_queues() -> void:
	var h := _hud()
	var sp := {"name": "Dong Zhuo", "name_cn": "董卓", "hero": "dong_zhuo", "team": 1}
	var text := "0123456789012345678901234567890123456789012345678901234567890123456789"
	h.say(sp, text, 1.0)
	_run(h, 1.0)
	check(absf(h.notes.typed - 35.0) < 2.0, "35 characters per second (%f)" % h.notes.typed)
	check(h.notes.line_now.size() > 0, "the line is still shown while it types")
	_run(h, 2.0)
	check(h.notes.line_now.size() == 0, "it hides after typing plus a short read")
	for i in 7:
		h.say(sp, "Line %d" % i, 1.0)
	check(h.notes.line_wait.size() == HudNotices.MAX_WAIT, "at most 4 lines wait (%d)" % h.notes.line_wait.size())
	check(h.notes.line_now["text"] == "Line 0", "the first line shows now")
	_run(h, 2.0)
	check(h.notes.line_now.size() > 0 and h.notes.line_now["text"] != "Line 0", "the next line follows")
	check(HudNotices.line_secs({"time": 1.0, "text": text}) >= text.length() / 35.0, "a line stays at least its typing time")

func test_typed_lines_reveal_over_wrapped_lines() -> void:
	var lines := PackedStringArray(["Fools! Eighteen lords", "could not stand"])
	var t0 := HudNotices.typed_lines(lines, 0)
	var t1 := HudNotices.typed_lines(lines, 8)
	var t2 := HudNotices.typed_lines(lines, 25)
	check(t0.size() == 0, "nothing typed")
	check(t1.size() == 1 and t1[0] == "Fools! E", "part of the first line")
	check(t2.size() == 2 and t2[0] == lines[0] and t2[1] == "coul", "then the second line")

func test_dialogue_never_draws_more_than_two_lines() -> void:
	var h := _hud()
	var long := ""
	for i in 40:
		long += "A very long sentence that never ends. "
	h.say({"name": "X", "name_cn": "", "hero": "", "team": 0}, long, 5.0)
	_run(h, 0.5)
	h.notes.typed = 5000.0
	h.test_clear_calls()
	h.notes.draw_dialogue(h, 960.0, 100.0, 1.0)
	var lines := 0
	for r in h.test_texts():
		if String(r).begins_with("A very") or String(r).ends_with("…"):
			lines += 1
	check(lines <= 2, "at most 2 text lines (%d)" % lines)
	var box := Rect2(960.0 - HudNotices.DIALOG_W * 0.5, 100.0, HudNotices.DIALOG_W, HudNotices.DIALOG_H)
	check(box.size.x <= 1920.0 * 0.40 and box.end.y <= 1080.0 * 0.35, "a narrow panel at the top: the middle of the screen stays free (%s)" % str(box))
	for r in h.test_text_rects():
		check(box.grow(2.0).encloses(r) or r.position.y > 400.0 or r.end.y < 90.0 or r.position.x < 600.0 or r.position.x > 1330.0, "text stays inside the panel: %s" % str(r))

# ---------------------------------------------------------------- threats

func test_bearing_is_relative_to_the_camera() -> void:
	check(absf(HudMarks.bearing(Vector2(0.0, -10.0), 0.0)) < 0.001, "north is ahead at yaw 0")
	check(absf(HudMarks.bearing(Vector2(10.0, 0.0), 0.0) - PI * 0.5) < 0.001, "east is on the right")
	check(absf(absf(HudMarks.bearing(Vector2(0.0, 10.0), 0.0)) - PI) < 0.001, "south is behind")
	check(absf(HudMarks.bearing(Vector2(-10.0, 0.0), 0.0) + PI * 0.5) < 0.001, "west is on the left")
	var yaw := 0.7
	var ahead := Vector2(-sin(yaw), -cos(yaw)) * 10.0
	check(absf(HudMarks.bearing(ahead, yaw)) < 0.001, "what the camera looks at is ahead for any yaw")
	var right := Vector2(cos(yaw), -sin(yaw)) * 10.0
	check(absf(HudMarks.bearing(right, yaw) - PI * 0.5) < 0.001, "and the camera right is on the right")

func test_pick_threats_orders_and_limits() -> void:
	var cands: Array = []
	for i in 7:
		cands.append({"dist": 30.0 - i * 3.0, "strike": false, "ang": float(i)})
	cands.append({"dist": 20.0, "strike": true, "ang": 9.0})
	var out := HudMarks.pick_threats(cands, 4)
	check(out.size() == 4, "at most 4 (%d)" % out.size())
	check(out[0]["strike"] == true and out[0]["ang"] == 9.0, "the one about to strike is first")
	check(float(out[1]["dist"]) <= float(out[2]["dist"]) and float(out[2]["dist"]) <= float(out[3]["dist"]), "then the nearest first")
	check(float(out[1]["dist"]) == 12.0, "the nearest of the rest is 12 m (%f)" % float(out[1]["dist"]))
	check(HudMarks.pick_threats([], 4).size() == 0, "no candidates, no arrows")

func test_threat_arrows_for_enemies_outside_the_view() -> void:
	var h := _hud("behind")
	var cam := _cam()
	_run(h, 0.2)
	# The test projection is flat: officers at x = -26 and x = 30 fall outside the screen, the ones near the middle are on it.
	check(h.marks.threats.size() == 2, "two officers are outside the view (%d)" % h.marks.threats.size())
	var left := false
	var right := false
	for t in h.marks.threats:
		left = left or float(t["ang"]) < -1.57
		right = right or float(t["ang"]) > 1.57
	check(left and right, "one arrow points left-behind and one right-behind")
	check(h.marks.bars.size() >= 2, "the officers in the view have bars")
	# Everything behind the camera: all four enemy officers, at most 4 arrows, the attacker within 6 m first.
	cam.test_set_behind(true)
	_run(h, 0.2)
	check(h.marks.threats.size() == 4, "at most 4 arrows (%d)" % h.marks.threats.size())
	check(h.marks.threats[0]["strike"] == true and float(h.marks.threats[0]["dist"]) < 6.0, "the attacker within 6 m comes first and flashes")
	check(float(h.marks.threats[1]["dist"]) <= float(h.marks.threats[2]["dist"]), "then the nearest first")
	_mock.fighters[1].phase = "idle"
	_mock.fighters[0].phase = "idle"
	_run(h, 0.2)
	check(not bool(h.marks.threats[0]["strike"]), "no flash when nobody attacks")
	_mock.fighters[1].team = 0
	_run(h, 0.2)
	check(h.marks.threats.size() == 3, "allies get no arrow (%d)" % h.marks.threats.size())

func test_warn_at_adds_a_flashing_arrow_for_a_second() -> void:
	var h := _hud("calm")
	var cam := _cam()
	cam.test_set_behind(true)
	h.warn_at(Vector3(0.0, 0.0, 12.0))
	_run(h, 0.1)
	check(h.marks.threats.size() == 1 and h.marks.threats[0]["strike"] == true, "a wind-up warning flashes")
	_run(h, 1.1)
	check(h.marks.threats.size() == 0, "and ends")

# ---------------------------------------------------------------- damage direction

func test_hurt_from_arcs() -> void:
	var h := _hud("calm")
	_cam()
	_run(h, 0.1)
	h.hurt_from(Vector3(0.0, 0.0, 10.0))
	check(h.hurt >= 0.8, "the hurt flash starts")
	check(h.marks.hurts.size() == 1, "one arc")
	h.hurt_from(Vector3(10.0, 0.0, 0.0))
	check(h.marks.hurts.size() == 2, "several arcs at once")
	check(absf(absf(HudMarks.bearing(h.marks.hurts[0]["d"], 0.0)) - PI) < 0.01, "from behind: the arc is at the bottom")
	check(absf(HudMarks.bearing(h.marks.hurts[1]["d"], 0.0) - PI * 0.5) < 0.01, "from the right: the arc is at the right edge")
	var cam := _cam()
	cam.global_rotation = Vector3(0.0, PI, 0.0)
	h.test_clear_calls()
	_run(h, 0.1)
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 50, "the arcs draw")
	_run(h, 1.3)
	check(h.marks.hurts.size() == 0, "arcs end after 1.2 s")
	check(h.hurt == 0.0, "the flash fades by itself")

# ---------------------------------------------------------------- minimap

func test_minimap_transform_with_yaw() -> void:
	var up := HudMinimap.to_map(Vector2(0.0, -10.0), 0.0)
	check(up.is_equal_approx(Vector2(0.0, -10.0)), "yaw 0: north is up")
	var east := HudMinimap.to_map(Vector2(10.0, 0.0), 0.0)
	check(east.is_equal_approx(Vector2(10.0, 0.0)), "yaw 0: east is right")
	# the camera looks west at yaw PI/2: a point to the west must be straight up
	var west := HudMinimap.to_map(Vector2(-10.0, 0.0), PI * 0.5)
	check(west.is_equal_approx(Vector2(0.0, -10.0)), "camera looking west: west is up (%s)" % str(west))
	# the camera looks south at yaw PI: south is up, north is down
	check(HudMinimap.to_map(Vector2(0.0, 10.0), PI).is_equal_approx(Vector2(0.0, -10.0)), "camera looking south: south is up")
	for yaw in [0.3, 1.1, 2.5, -0.8]:
		var f := Vector2(-sin(yaw), -cos(yaw)) * 25.0
		check(HudMinimap.to_map(f, yaw).is_equal_approx(Vector2(0.0, -25.0)), "any yaw: ahead is up (%f)" % yaw)
		check(is_equal_approx(HudMinimap.to_map(f, yaw).length(), 25.0), "a rotation keeps the distance")

func test_minimap_rim_clamp_and_clips() -> void:
	var inside := HudMinimap.rim_clamp(Vector2(10.0, -20.0), 80.0)
	check(not inside["out"] and inside["p"] == Vector2(10.0, -20.0), "a mark inside stays")
	var out := HudMinimap.rim_clamp(Vector2(0.0, -200.0), 80.0)
	check(out["out"] and absf((out["p"] as Vector2).length() - 80.0 * HudMinimap.RIM_K) < 0.01, "a far mark sits at the rim")
	check(absf(float(out["ang"])) < 0.001, "and points up")
	var right := HudMinimap.rim_clamp(Vector2(300.0, 0.0), 80.0)
	check(absf(float(right["ang"]) - PI * 0.5) < 0.001, "a mark far to the right points right")
	var clip := PackedVector2Array()
	for i in 24:
		clip.append(Vector2(cos(TAU * i / 24.0), sin(TAU * i / 24.0)) * 50.0)
	var big := PackedVector2Array([Vector2(-200, -200), Vector2(200, -200), Vector2(200, 200), Vector2(-200, 200)])
	var cut := HudMinimap.clip_poly(big, clip)
	var worst := 0.0
	for p in cut:
		worst = maxf(worst, p.length())
	check(cut.size() >= 20 and worst <= 50.01, "a polygon bigger than the map is cut to the disc (%d points, %f)" % [cut.size(), worst])
	var small := PackedVector2Array([Vector2(-10, -10), Vector2(10, -10), Vector2(10, 10), Vector2(-10, 10)])
	check(HudMinimap.clip_poly(small, clip).size() == 4, "a polygon inside is unchanged")
	check(HudMinimap.clip_poly(PackedVector2Array([Vector2(100, 100), Vector2(120, 100), Vector2(120, 120)]), clip).size() == 0, "a polygon outside is gone")
	check(HudMinimap.clip_segment(Vector2(-100, 0), Vector2(100, 0), 50.0).size() == 2, "a line through the disc is cut to two points")
	check(HudMinimap.clip_segment(Vector2(-100, 80), Vector2(100, 80), 50.0).size() == 0, "a line outside is gone")

func test_minimap_gathers_marks() -> void:
	var h := _hud("combat")
	_cam()
	_run(h, 0.3)
	check(h.map.enemies.size() == 3 and h.map.allies.size() == 2, "3 enemy officers (diamonds), 2 allies (circles): %d %d" % [h.map.enemies.size(), h.map.allies.size()])
	check(h.map.bases.size() == 4 and h.map.objs.size() == 1, "bases %d, objectives %d (done and failed have no mark)" % [h.map.bases.size(), h.map.objs.size()])
	check(h.map.dots_enemy.size() > 20 and h.map.dots_ally.size() > 10, "soldier dots from sim.positions")
	check(h.map.has_bounds and h.map.corners.size() == 4, "map bounds")
	_mock.sim = Node.new()
	h.map._dot_t = 1.0
	_run(h, 0.2)
	check(h.map.dots_enemy.size() == 0, "no positions(): no dots, no error")
	var boss := _hud("boss")
	_run(boss, 0.2)
	var has_boss := false
	for e in boss.map.enemies:
		has_boss = has_boss or bool(e["boss"])
	check(has_boss, "the boss is marked")

func test_full_map_toggle_and_draw() -> void:
	var h := _hud("combat")
	_cam()
	_run(h, 0.2)
	check(not h.full_map, "full map starts closed")
	var km := InputEventKey.new()
	km.keycode = KEY_M
	km.pressed = true
	h._unhandled_input(km)
	check(h.full_map, "M opens full map")
	h._draw()
	check(h.test_call_count() > 80, "full map draws cleanly (%d calls)" % h.test_call_count())
	var ke := InputEventKey.new()
	ke.keycode = KEY_ESCAPE
	ke.pressed = true
	h._unhandled_input(ke)
	check(not h.full_map, "Esc closes full map")
	h._unhandled_input(km)
	check(h.full_map, "M opens full map again")
	h._unhandled_input(km)
	check(not h.full_map, "M closes full map")

# ---------------------------------------------------------------- officer bars, lock, boss

func test_officer_bars_lock_and_limits() -> void:
	var h := _hud("combat")
	_cam()
	_run(h, 0.3)
	check(h.marks.bars.size() == 5, "3 enemy officers and 2 allies have a bar (%d)" % h.marks.bars.size())
	var locks := 0
	var allies := 0
	for b in h.marks.bars:
		if bool(b["lock"]):
			locks += 1
		if int(b["team"]) == 0:
			allies += 1
	check(locks == 1 and allies == 2, "one locked bar and two ally bars")
	check(h.marks.lock.size() > 0 and float(h.marks.lock["r"]) >= 34.0, "the lock-on mark is on the target")
	var far := _mock.hero_fighter("cao_ren", 1, Vector2(0.0, -80.0), 1.0, "far")
	_run(h, 0.2)
	check(h.marks.bars.size() == 5, "an officer 80 m away has no bar")
	for i in 8:
		_mock.hero_fighter("cao_ren", 1, Vector2(-8.0 + i * 2.0, -14.0 - i), 1.0, "extra%d" % i)
	_run(h, 0.2)
	check(h.marks.bars.size() <= HudMarks.MAX_BARS + 1, "at most 6 bars (and the lock target): %d" % h.marks.bars.size())
	check(far.alive(), "(sanity)")
	var cam := _cam()
	cam.test_set_behind(true)
	_run(h, 0.2)
	check(h.marks.bars.size() == 0 and h.marks.lock.size() == 0, "nothing behind the camera has a bar")

func test_boss_bar_slides_in_and_out() -> void:
	var h := _hud("boss")
	_cam()
	check(h.boss_bar.info.size() == 0, "no bar before the first frame")
	_run(h, 1.0)
	check(h.boss_bar.slide >= 0.99 and h.boss_bar.info.size() > 0, "the bar slides in")
	check(h.boss_bar.info["en"] == "Dong Zhuo" and h.boss_bar.info["cn"] == "董卓", "both names")
	var boss: Fighter = null
	for f in _mock.fighters:
		if f.boss:
			boss = f
	boss.hp = 0.0
	boss.state = Fighter.St.DEAD
	_run(h, 0.5)
	check(bool(h.boss_bar.info["dead"]), "the defeat is shown")
	_run(h, 3.0)
	check(h.boss_bar.slide <= 0.0 and h.boss_bar.info.size() == 0, "and the bar slides out")
	# a boss far away shows only when it is the lock target
	var h2 := _hud("boss")
	boss = null
	for f in _mock.fighters:
		if f.boss:
			boss = f
	boss.position = Vector3(0.0, 0.0, -200.0)
	boss.global_position = boss.position
	_run(h2, 1.0)
	check(h2.boss_bar.info.size() == 0, "a boss 200 m away has no bar")
	_mock.lock_target = boss
	_run(h2, 1.0)
	check(h2.boss_bar.info.size() > 0, "unless it is the lock target")

# ---------------------------------------------------------------- bars and status badges

func test_player_bars_follow_the_player() -> void:
	var h := _hud("combat")
	_run(h, 2.0)
	check(absf(h.hp - 0.35) < 0.001 and absf(h.gauge - 0.7) < 0.001, "hp and gauge are 0..1")
	check(h.bars.en == "Zhao Yun" and h.bars.cn == "趙雲" and h.bars.glyph == "趙", "names and the seal character")
	check(h.bars.level == 12, "level from the config")
	_mock.player.hp = 90.0
	_run(h, 0.05)
	_mock.player.hp = 10.0
	_run(h, 0.05)
	check(h.bars._lag > 0.8 * h.hp, "the lag trail stays above a falling bar")
	_run(h, 3.0)
	check(absf(h.bars._lag - h.hp) < 0.02, "and then catches up")
	_mock.player.player = true
	_mock.player.data = {"name": "Nobody"}
	h._player_id = 0
	_run(h, 0.1)
	check(h.bars.glyph == "N" and h.bars.cn == "", "no Chinese name: the first letter is the seal")

func test_status_icons() -> void:
	var b := HudBars.new()
	b.set_statuses({"burn": 6.0, "atk_up": 0.0, "mystery": 2.0})
	check(b.icons.size() == 3, "3 badges")
	check(is_equal_approx(float(b.icons[0]["frac"]), 1.0), "a new status starts at a full sweep")
	check(float(b.icons[1]["frac"]) < 0.0, "0 seconds = until removed: no sweep")
	b.set_statuses({"burn": 3.0, "atk_up": 0.0, "mystery": 2.0})
	check(is_equal_approx(float(b.icons[0]["frac"]), 0.5), "half the time left: half a sweep")
	b.set_statuses({"mystery": 2.0})
	b.set_statuses({"burn": 9.0})
	check(is_equal_approx(float(b.icons[0]["frac"]), 1.0), "a status that came back starts a new sweep")
	var many := {}
	for i in 20:
		many["s%d" % i] = 5.0
	b.set_statuses(many)
	check(b.icons.size() == HudBars.MAX_ICONS, "the row is limited (%d)" % b.icons.size())
	for id in HudStatus.IDS:
		check(HudStatus.known(id) and HudStatus.color_of(id).a > 0.0, "known: %s" % id)
	check(HudStatus.letters("fire_ward") == "FW" and HudStatus.letters("cursed") == "CU", "letters of an unknown id")
	check(HudStatus.is_debuff("burn") and not HudStatus.is_debuff("regen"), "debuffs have a red rim")

# ---------------------------------------------------------------- objectives, meters

func test_objectives_flash_once_and_pick_four() -> void:
	var h := _hud("combat")
	_run(h, 0.2)
	check(h.goals.rows.size() == 4, "4 rows (%d)" % h.goals.rows.size())
	check(h.goals.rows[0]["main"] == true and h.goals.rows[3]["done"] == true or h.goals.rows[3]["failed"] == true, "the active main objective first, finished ones last")
	check(h.goals.flash.size() == 0, "objectives that are there at the start do not flash")
	var list: Array = _mock.state["objectives"]
	list.append({"id": "o9", "text": "New order", "main": false, "done": false, "failed": false, "progress": 0.0, "label": "", "pos": null})
	_run(h, 0.1)
	check(h.goals.flash.has("o9"), "a new objective flashes")
	_run(h, 2.0)
	check(h.goals.flash.size() == 0, "once")
	var five := []
	for i in 7:
		five.append({"id": "x%d" % i, "text": "T", "main": i == 3, "done": false, "failed": false, "progress": 0.0, "label": "", "pos": null})
	_mock.state["objectives"] = five
	_run(h, 0.1)
	check(h.goals.rows.size() == 4 and h.goals.rows[0]["id"] == "x3", "never more than 4 rows, the main one first")
	check(h.goals.time_left == 24.0 and h.goals.chase.size() == 2, "time and chase are read")

func test_morale_and_capture() -> void:
	var h := _hud("boss")
	_run(h, 2.0)
	check(h.meters.has_morale and absf(h.meters.morale_ally - 0.82) < 0.001 and absf(h.meters.morale_enemy - 0.38) < 0.001, "morale values")
	check(h.meters.base.size() > 0 and h.meters.base["id"] == "gate_n" and h.meters.cap_show > 0.99, "the capture bar shows inside a base")
	check(h.meters._cap_v > 0.55 and h.meters._cap_v < 0.65, "at about 60 percent (%f)" % h.meters._cap_v)
	_mock.move_player(Vector2(100.0, 100.0))
	_run(h, 1.0)
	check(h.meters.base.size() == 0 and h.meters.cap_show <= 0.001, "and hides when the player leaves")
	var near := HudMeters.base_at([{"id": "a", "pos": Vector2(0.0, 0.0), "radius": 10.0}, {"id": "b", "pos": Vector2(3.0, 0.0), "radius": 10.0}], Vector2(2.5, 0.0))
	check(near["id"] == "b", "overlapping bases: the nearest center wins")
	check(HudMeters.base_at([{"id": "a", "pos": Vector2(0.0, 0.0), "radius": 5.0}], Vector2(6.0, 0.0)).size() == 0, "outside the radius: none")

# ---------------------------------------------------------------- tutorial

func test_tutorial_progression_and_save() -> void:
	var h := _hud("tutorial")
	var cam := _cam()
	check(h.lesson.active and not h.lesson.finished, "hints are on for a new profile")
	_run(h, 1.0)
	check(h.lesson.show == 0.0, "nothing shows during the first 2 s")
	_run(h, 1.6)
	check(h.lesson.current_id() == "move" and h.lesson.show > 0.9, "the first hint is Move")
	_mock.move_player(Vector2(0.0, -5.0))
	_run(h, 0.1)
	check(h.lesson.check_t >= 0.0 and h.lesson.done[0], "moving completes it and the check mark runs")
	_run(h, 1.2)
	check(h.lesson.current_id() == "camera", "then Camera")
	cam.global_rotation = Vector3(0.0, 1.0, 0.0)
	_run(h, 1.2)
	check(h.lesson.current_id() == "light", "turning the camera completes it (%s)" % h.lesson.current_id())
	var steps := [["light", "attack", "L1"], ["heavy", "attack", "H2"], ["jump", "air", ""], ["guard", "guard", ""], ["dodge", "dodge", ""]]
	for st in steps:
		check(h.lesson.current_id() == st[0], "hint %s" % st[0])
		_mock.player.phase = st[1]
		_mock.player.move_id = st[2]
		_run(h, 0.2)
		_mock.player.phase = "idle"
		_mock.player.move_id = ""
		_run(h, 1.2)
	check(h.lesson.current_id() == "lock", "then Lock on")
	_mock.lock_target = _mock.fighters[1]
	_run(h, 1.3)
	check(h.lesson.current_id() == "musou", "then Musou")
	check(not Profile.seen("tutorial_done"), "not done yet")
	_mock.player.phase = "musou"
	_run(h, 1.3)
	check(h.lesson.finished and not h.lesson.active, "all done")
	check(Profile.seen("tutorial_done"), "the profile remembers it")
	check(FileAccess.file_exists("user://t_hud_profile.json"), "and it was saved")
	_run(h, 1.0)
	check(h.lesson.show == 0.0, "the panel is gone")

func test_tutorial_off_by_setting_or_when_seen() -> void:
	var h := _hud("tutorial", 1920.0, 1080.0, false)
	_run(h, 6.0)
	check(h.lesson.show == 0.0 and h.help_t <= 0.0, "setting off: no hints and no start controls panel")
	var h2 := _hud("tutorial", 1920.0, 1080.0, true, true)
	_run(h2, 6.0)
	check(h2.lesson.finished and h2.lesson.show == 0.0, "already seen: no hints")
	check(h2.help_t == 0.0, "the controls panel is for the first battle only")
	var key := InputEventKey.new()
	key.keycode = KEY_H
	key.pressed = true
	h2._unhandled_input(key)
	check(h2.help_t > 5.0, "the key H shows the panel again")
	h2._unhandled_input(key)
	check(h2.help_t == 0.0, "and hides it")
	var other := InputEventKey.new()
	other.keycode = KEY_J
	other.pressed = true
	h2._unhandled_input(other)
	check(h2.help_t == 0.0, "other keys do nothing")

func test_tutorial_hint_forced_and_controls_panel() -> void:
	var h := _hud("tutorial")
	h.hint("dodge")
	_run(h, 0.2)
	check(h.lesson.current_id() == "dodge", "hint() shows one hint")
	check(h.help_t > 7.0 and h.help_t <= 8.0, "the controls panel shows for the first 8 s of the first battle (%f)" % h.help_t)
	_run(h, 7.4)
	check(h.help_t < 1.0 and h.lesson.ctl_a > 0.99, "it is still fully there at 7.6 s")
	_run(h, 0.9)
	check(h.help_t == 0.0 and h.lesson.ctl_a > 0.0 and h.lesson.ctl_a < 1.0, "then it fades out (not a cut): %f" % h.lesson.ctl_a)
	_run(h, 1.5)
	check(h.lesson.ctl_a < 0.01, "and it is gone")
	h.show_controls(5.0)
	_run(h, 1.0)
	check(h.lesson.ctl_a > 0.99 and h.help_t > 3.0, "show_controls() shows it again")
	var rows := HudTutorial.control_rows()
	check(rows.size() == HudTutorial.ROWS.size() and rows.size() == 11 and rows[0][0].size() == 4, "11 essential rows from the bindings: WASD has 4 caps")
	check(HudTutorial.HINTS.size() + 2 == HudTutorial.ROWS.size(), "the 9 tutorial hints plus mount and full map")
	var light_caps: Array = rows[2][0]
	check(light_caps.has("J"), "the caps come from Controls.prompt (%s)" % str(light_caps))

# ---------------------------------------------------------------- layout, robustness

func test_safe_rect_layout() -> void:
	var h := _hud("calm", 1920.0, 1080.0)
	check(h.safe_rect() == Rect2(56.0, 56.0, 1808.0, 968.0), "1920x1080: 56 px margins (%s)" % str(h.safe_rect()))
	h.size = Vector2(2580.0, 1080.0)
	var s := h.safe_rect()
	check(s.position.x == 246.0 and absf(s.end.x - 2334.0) < 0.01, "ultrawide: groups stay in a 2200 px center region (%s)" % str(s))
	check(s.position.x >= (2580.0 - 2200.0) * 0.5, "and inside it")
	h.size = Vector2(1920.0, 1440.0)
	check(h.safe_rect().end.y == 1384.0 and h.safe_rect().position.x == 56.0, "4:3: bottom margin follows the height")

func test_no_error_without_director_player_or_positions() -> void:
	var h := _hud("calm")
	_mock.state = {}
	_run(h, 0.3)
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 20, "an empty director state draws the rest")
	_mock.director = null
	_mock.sim = null
	_mock.nav = null
	_run(h, 0.3)
	h._draw()
	_mock.player = null
	_mock.lock_target = null
	_run(h, 0.3)
	h._draw()
	check(h.alive and h.hp == 1.0, "no player: a neutral block, no crash")
	h.feed(null, 0.1)
	h._draw()
	h.setup(null)
	check(true, "a null battle is fine")
	var h2 := _hud("calm")
	_mock.state = {"objectives": [{"id": "z"}], "bases": [{"pos": null}], "chase": "x"}
	_run(h2, 0.3)
	h2._draw()
	check(h2.goals.rows.size() == 1, "partial entries do not crash")

func test_text_stays_inside_the_window() -> void:
	var h := _hud("worst")
	_cam()
	h.banner("A banner with a rather long title that goes on", "and a long sub title that also goes on and on and on", "warn")
	h.message("A toast with a very long text that has to be fit into the plate without ever being cut off by the edge", "warn")
	h.say({"name": "A Speaker With A Very Long Name Indeed", "name_cn": "名字很長很長的說話人", "hero": "", "team": 0}, "Short line.", 5.0)
	h.hurt_from(Vector3(5.0, 0.0, 5.0))
	_run(h, 2.0)
	h.test_clear_calls()
	h._draw()
	var win := Rect2(Vector2.ZERO, h.size)
	var bad := 0
	for r in h.test_text_rects():
		if r.position.x < -1.0 or r.position.y < -1.0 or r.end.x > win.end.x + 1.0 or r.end.y > win.end.y + 1.0:
			bad += 1
	check(bad == 0, "no text box leaves the window (%d)" % bad)
	check(h.test_call_count() > 300, "the worst case draws everything (%d calls)" % h.test_call_count())

func test_vignette_params() -> void:
	var h := _hud("combat")
	_run(h, 0.5)
	var v := h.vignette()
	check(float(v["low"]) > 0.1, "35 percent health: the edge pulses (%f)" % float(v["low"]))
	_mock.player.hp = 100.0
	_run(h, 0.1)
	check(float(h.vignette()["low"]) == 0.0, "full health: none")
	h.hurt = 1.0
	check(float(h.vignette()["hurt"]) == 1.0, "hurt flash")

func test_chain_and_ko_counters() -> void:
	var h := _hud("combat")
	_run(h, 1.0)
	check(h.chain == 87 and h.kos == 299, "read from the battle")
	check(Hud.chain_rank(87) == "GREAT" and Hud.chain_rank(29) == "" and Hud.chain_rank(30) == "GOOD" and Hud.chain_rank(100) == "EXCELLENT" and Hud.chain_rank(200) == "MUSOU", "rank words")
	_mock.kos = 342
	_run(h, 0.1)
	check(h._ko_shown > 299.0 and h._ko_shown < 342.0, "the number counts up (%f)" % h._ko_shown)
	_run(h, 2.0)
	check(is_equal_approx(h._ko_shown, 342.0), "and arrives")
	h.test_clear_calls()
	h._draw()
	check(h.test_texts().has("342") and h.test_texts().has("K.O.") and h.test_texts().has("87"), "K.O. count and hit chain are drawn")

func test_names_of_speakers_and_generic_officers() -> void:
	var a := HudDraw.speaker_names({"name": "zhang_liao", "name_cn": "", "hero": "zhang_liao", "team": 1})
	check(HudDraw.looks_like_id("zhang_liao") and not HudDraw.looks_like_id("Zhang Liao") and not HudDraw.looks_like_id("Narrator"), "ids and names")
	check(a[0] == "Zhang Liao" or a[0] == "Zhang Liao ", "a raw id is replaced by the hero name (%s)" % a[0])
	check(a[1] != "", "and brings the Chinese name (%s)" % a[1])
	var b := HudDraw.speaker_names({"name": "Li Dian", "name_cn": "", "hero": "", "team": 0})
	check(b[0] == "Li Dian" and b[1] == "", "a real name stays, no Chinese name is invented")
	var c := HudDraw.speaker_names({"name": "unknown_guy", "name_cn": "", "hero": "", "team": 1})
	check(c[0] == "Unknown Guy", "an id without a hero file is made readable (%s)" % c[0])
	var d := HudDraw.speaker_names({"name": "Narrator", "name_cn": "旁白", "hero": "", "team": 0})
	check(d[0] == "Narrator" and d[1] == "旁白", "given names are kept")
	var h := _hud("combat")
	_cam()
	_run(h, 0.3)
	var yue := ""
	var guard := ""
	for bar in h.marks.bars:
		if bar["en"] == "Yue Jin":
			yue = String(bar["cn"])
		if String(bar["en"]).begins_with("Captain"):
			guard = String(bar["cn"])
	check(yue == "", "a generic officer without a Chinese name shows none, not the name of its template hero (%s)" % yue)
	check(guard == "禁軍統領", "a generic officer shows its own Chinese name")
	h.say({"name": "zhang_liao", "name_cn": "", "hero": "zhang_liao", "team": 1}, "Hold the line.", 3.0)
	check(h.notes.line_now["en"] == "Zhang Liao", "say() shows the hero name, not the id")

func test_chase_line_is_merged_into_the_objective() -> void:
	var h := _hud("calm")
	_run(h, 0.2)
	check(h.goals.chase.size() == 0, "same text: no second line")
	check(float(h.goals.rows[0]["dist"]) == 66.0 and float(h.goals.rows[1]["dist"]) < 0.0, "the distance is on the objective")
	var h2 := _hud("combat")
	_run(h2, 0.2)
	check(h2.goals.chase.size() == 2, "a different text keeps its own line")
	h.test_clear_calls()
	h._draw()
	var count := 0
	for t in h.test_texts():
		if String(t).begins_with("Defeat the officers"):
			count += 1
	check(count <= 2, "the objective text is drawn once (as at most 2 wrapped lines), not twice (%d)" % count)
	check(h.test_texts().has("66 m"), "with its distance")

func test_low_health_tint_is_edges_only_and_capped() -> void:
	var h := _hud("combat")
	_mock.player.hp = 1.0
	_run(h, 0.5)
	var v := h.vignette()
	check(float(v["edge"]) <= 0.35 and float(v["edge"]) > 0.0, "the tint is at most 35 percent (%f)" % float(v["edge"]))
	for i in 40:
		_run(h, 0.05)
		check(float(h.vignette()["edge"]) <= 0.351, "never over 35 percent")
	h.size = Vector2(1920.0, 1080.0)
	h.test_clear_calls()
	h._draw_edge(h.size)
	check(h.test_call_count() == 4, "four edge bands, nothing over the middle (%d)" % h.test_call_count())
	_mock.player.hp = 100.0
	_run(h, 0.1)
	h.test_clear_calls()
	h._draw_edge(h.size)
	check(h.test_call_count() == 0, "no tint at full health")

# ---------------------------------------------------------------- controls panel size

func test_controls_panel_is_about_sixty_percent_and_the_tag_stays() -> void:
	var h := _hud("tutorial")
	_run(h, 0.5)
	var sz := h.lesson.controls_size()
	check(sz.x <= 380.0 * 0.78 and sz.y <= 390.0 * 0.78, "the panel stays compact (%s)" % str(sz))
	check(sz.x >= 380.0 * 0.5 and sz.y >= 390.0 * 0.5, "and not tiny (%s)" % str(sz))
	h.test_clear_calls()
	h._draw()
	var texts := h.test_texts()
	check((texts.has("操作") or texts.has("CONTROLS")) and (texts.has("無雙（按住）") or texts.has("Musou (hold)")), "the panel draws its rows")
	_run(h, 12.0)
	h.test_clear_calls()
	h._draw()
	check(not h.test_texts().has("CONTROLS") and (h.test_texts().has("操作") or h.test_texts().has("Controls")), "after it hides, only the small H Controls tag is left")
	h.show_controls(3.0)
	_run(h, 0.5)
	h.test_clear_calls()
	h._draw()
	check(h.test_texts().has("操作") or h.test_texts().has("CONTROLS"), "show_controls(seconds) still works")

# ---------------------------------------------------------------- officer plates

func _plate_rect(b: Dictionary) -> Rect2:
	var r: Rect2 = b["box"]
	return Rect2(r.position.x, r.position.y + float(b["dy"]), r.size.x, r.size.y)

func _same_spot(n: int) -> void:
	var at := Vector3(0.0, 0.0, -16.0)
	var k := 0
	for f in _mock.fighters:
		if f != _mock.player and k < n:
			f.global_position = at
			f.position = at
			k += 1

func test_plates_of_four_officers_at_one_spot_stack_without_overlap() -> void:
	var h := _hud("stack")
	_cam()
	_same_spot(4)
	_run(h, 0.8)
	var bars := h.marks.bars
	check(bars.size() == 4, "4 plates (%d)" % bars.size())
	var moved := 0
	for i in bars.size():
		if absf(float(bars[i]["dy"])) > 20.0:
			moved += 1
		for j in range(i + 1, bars.size()):
			check(not _plate_rect(bars[i]).intersects(_plate_rect(bars[j])), "plates %d and %d do not overlap (%s %s)" % [i, j, str(_plate_rect(bars[i])), str(_plate_rect(bars[j]))])
	check(moved == 3, "one stays, three move apart (%d)" % moved)
	for b in bars:
		check(float(b["dy"]) <= 0.5, "plates go up, never over the officer (dy %f)" % float(b["dy"]))
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 50, "and they draw")

func test_plate_stack_keeps_the_lock_target_in_place() -> void:
	var h := _hud("stack")
	_cam()
	_same_spot(4)
	var guard: Fighter = _mock.fighters[4]
	_mock.lock_target = guard
	_run(h, 0.8)
	var lock_dy := 99.0
	for b in h.marks.bars:
		if bool(b["lock"]):
			lock_dy = float(b["dy"])
	check(lock_dy == 0.0, "the lock target keeps its place (%f)" % lock_dy)
	for i in h.marks.bars.size():
		for j in range(i + 1, h.marks.bars.size()):
			check(not _plate_rect(h.marks.bars[i]).intersects(_plate_rect(h.marks.bars[j])), "no overlap with a lock plate (%d %d)" % [i, j])

func test_plates_slide_instead_of_jumping() -> void:
	var h := _hud("stack")
	_cam()
	_run(h, 0.5)
	var first: Fighter = _mock.fighters[2]
	var at := first.global_position
	# a lone officer beside the pile, then walks into it: its offset must grow over several frames
	first.global_position = Vector3(12.0, 0.0, -16.0)
	_run(h, 0.5)
	var before := 0.0
	for b in h.marks.bars:
		if int(b["id"]) == first.get_instance_id():
			before = float(b["dy"])
	check(absf(before) < 0.5, "alone: no offset")
	first.global_position = at
	_run(h, 1.0 / 30.0)
	var one := 0.0
	for b in h.marks.bars:
		if int(b["id"]) == first.get_instance_id():
			one = float(b["dy"])
	_run(h, 0.6)
	var settled := 0.0
	for b in h.marks.bars:
		if int(b["id"]) == first.get_instance_id():
			settled = float(b["goal"])
	check(absf(one) < absf(settled) * 0.7 or absf(settled) < 1.0, "one frame after it arrives it has moved only part of the way (%f of %f)" % [one, settled])

func test_declutter_function() -> void:
	var box := Rect2(100.0, 300.0, 200.0, 56.0)
	var boxes: Array[Rect2] = [box, box, box, box]
	var none: Array[Rect2] = []
	var d := HudMarks.declutter(boxes, none, 1080.0)
	check(d[0] == 0.0 and d[1] < -50.0 and d[2] < d[1] and d[3] < d[2], "stacked upward in order (%s)" % str(d))
	var placed: Array[Rect2] = []
	for i in 4:
		placed.append(Rect2(box.position.x, box.position.y + d[i], box.size.x, box.size.y))
	for i in 4:
		for j in range(i + 1, 4):
			check(not placed[i].intersects(placed[j]), "no overlap %d %d" % [i, j])
	# a blocked rect above: the stack goes down, not over it
	var blocked: Array[Rect2] = [Rect2(0.0, 0.0, 600.0, 330.0)]
	var d2 := HudMarks.declutter(boxes, blocked, 1080.0)
	for i in 4:
		var r := Rect2(box.position.x, box.position.y + d2[i], box.size.x, box.size.y)
		check(not r.intersects(blocked[0]), "plate %d keeps out of the blocked rect (%s)" % [i, str(r)])
		check(r.end.y <= 1080.0 - HudMarks.EDGE_TOP, "and on the screen")
	# a plate that would be above the screen is pulled in
	var top: Array[Rect2] = [Rect2(100.0, -30.0, 200.0, 56.0)]
	check(HudMarks.declutter(top, none, 1080.0)[0] >= 30.0, "pulled down into the screen")
	# nothing to do
	var one: Array[Rect2] = [box]
	check(HudMarks.declutter(one, none, 1080.0)[0] == 0.0, "a lone plate stays")

func test_plates_keep_away_from_boss_bar_dialogue_and_morale_bar() -> void:
	var h := _hud("stack_top", 1920.0, 1080.0, false)
	_cam()
	h.say({"name": "Dong Zhuo", "name_cn": "董卓", "hero": "dong_zhuo", "team": 1}, "Come and die.", 8.0)
	_run(h, 2.5)
	check(h.marks.avoid.size() == 3, "boss bar, dialogue and morale bar are avoided (%d)" % h.marks.avoid.size())
	var bars := h.marks.bars
	check(bars.size() >= 4, "plates exist (%d)" % bars.size())
	for b in bars:
		for a in h.marks.avoid:
			check(not _plate_rect(b).intersects(a), "plate %s is not behind %s" % [str(_plate_rect(b)), str(a)])
	for r in h.marks.avoid:
		check(r.position.y == 0.0, "an avoid rect reaches the top edge, so no plate jumps over it")

func test_plate_leader_and_marks_do_not_crash_off_screen() -> void:
	var h := _hud("stack")
	_cam()
	_same_spot(4)
	_run(h, 0.5)
	_mock.fighters[1].global_position = Vector3(900.0, 0.0, -16.0)
	_mock.fighters[2].global_position = Vector3(-900.0, 0.0, -16.0)
	_run(h, 0.3)
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 50, "plates far outside the view are skipped, the rest draw")

# ---------------------------------------------------------------- new hud_state keys

func _texts(h: Hud) -> PackedStringArray:
	h.test_clear_calls()
	h._draw()
	return h.test_texts()

func test_timers_rows_and_red_under_twenty_seconds() -> void:
	var h := _hud("hefei")
	_run(h, 0.6)
	check(h.timers.rows.size() == 2 and String(h.timers.rows[0]["kind"]) == "timer", "two countdown rows (%d)" % h.timers.rows.size())
	check(float(h.timers.rows[0]["left"]) <= float(h.timers.rows[1]["left"]), "the nearest first")
	check(h.timers.rows[0]["time"] == "0:12" and h.timers.rows[1]["time"] == "3:25", "times as m:ss (%s %s)" % [h.timers.rows[0]["time"], h.timers.rows[1]["time"]])
	check(h.timers.active() and h.timers.height() > 60.0, "the block has a height")
	var t := _texts(h)
	check(t.has("Reinforcements from Hefei") and t.has("0:12"), "and draws the lines")
	_mock.state["timers"] = []
	_run(h, 0.2)
	check(not h.timers.active(), "no timers: no block")

func test_base_lost_chip_and_attacked_marker() -> void:
	var h := _hud("siege")
	_run(h, 0.6)
	var lost := 0
	for r in h.timers.rows:
		if String(r["kind"]) == "lost":
			lost += 1
	check(lost == 2 and String(h.timers.rows[0]["time"]) == "0:25" and (String(h.timers.rows[0]["text"]).begins_with("North Gate")), "two red rows, the sooner first (%d)" % lost)
	check(_texts(h).has(String(h.timers.rows[0]["text"])), "the chip shows")
	var att := 0
	for b in h.map.bases:
		if bool(b["attacked"]):
			att += 1
	check(att == 2, "the minimap knows the attacked bases (%d)" % att)
	_mock.state["bases"][1]["lost_left"] = -1.0
	_run(h, 0.2)
	var n := 0
	for r in h.timers.rows:
		if String(r["kind"]) == "lost":
			n += 1
	check(n == 1, "lost_left -1 = no chip")

func test_carry_plate_pulses_under_thirty_percent() -> void:
	var h := _hud("changban")
	_run(h, 1.0)
	check(h.allies.carry.size() > 0 and absf(float(h.allies.carry["f"]) - 38.0 / 60.0) < 0.001 and h.allies.c_show > 0.99, "carry plate with 63 percent")
	check(h.allies.carry_shift() > 300.0, "it moves the status icons to the right (%f)" % h.allies.carry_shift())
	var t := _texts(h)
	check(t.has("A-Dou") and t.has("63%"), "name and percent")
	_mock.state["carry"] = {"id": "a_dou", "name": "A-Dou", "hp": 12.0, "hp_max": 60.0}
	_run(h, 1.5)
	check(h.allies._c_hp < HudAllies.CARRY_LOW, "low: the pulse state")
	_mock.state["carry"] = null
	_run(h, 1.0)
	check(h.allies.carry.size() == 0 and h.allies.carry_shift() == 0.0, "null carry: nothing")
	_mock.state.erase("carry")
	_run(h, 0.2)
	check(true, "a missing key is fine")

func test_reserve_counter_and_buffs() -> void:
	var h := _hud("hefei")
	_run(h, 1.0)
	check(h.allies.reserve.size() > 0 and int(round(h.allies._r_n)) == 548 and h.allies.r_show > 0.99, "reserve 548 of 800")
	check(_texts(h).has("548"), "the number shows")
	_mock.state["reserve"] = {"n": 500.0, "max": 800.0}
	_run(h, 0.1)
	check(h.allies._r_n > 500.0 and h.allies._r_n < 548.0, "the number counts down, it does not jump (%f)" % h.allies._r_n)
	var d := _hud("dingjun")
	_run(d, 0.5)
	check(d.allies.buffs.size() == 2 and bool(d.allies.buffs[0]["flag"]) and d.allies.buffs[0]["name"] == "Signal", "flag buff first, name from the id (%s)" % str(d.allies.buffs))
	var tx := _texts(d)
	check(tx.has("Signal") and tx.has("0:42") and tx.has("Volley"), "flag and chip draw")
	_mock.state["buffs"] = [{"name": "signal", "left": 21.0, "flag": true}]
	_run(d, 0.1)
	check(absf(float(d.allies.buffs[0]["frac"]) - 0.5) < 0.01, "the ring counts down from the longest time seen (%f)" % float(d.allies.buffs[0]["frac"]))
	_mock.state["buffs"] = []
	_run(d, 0.1)
	check(d.allies.buffs.size() == 0, "empty list: none")

func test_alert_meter_and_duel_strip() -> void:
	var h := _hud("guandu")
	_run(h, 1.5)
	check(h.strips.alert.size() > 0 and int(h.strips.alert["stage"]) == 2 and bool(h.strips.alert["disguised"]), "alarm stage, disguised")
	check(h.strips.height() > 30.0, "the strip pushes the boss bar down (%f)" % h.strips.height())
	var t := _texts(h)
	check((t.has("偽裝中") or t.has("DISGUISED")) and (t.has("發現") or t.has("ALARM")), "tag and stage word")
	_mock.state["alert"] = {"on": true, "disguised": false, "value": 100.0}
	_run(h, 0.5)
	check(int(h.strips.alert["stage"]) == 3 and not _texts(h).has("DISGUISED") and not _texts(h).has("偽裝中"), "stage from the value when it is missing, tag gone")
	_mock.state["alert"] = {"on": false, "disguised": true, "value": 50.0, "stage": 1}
	_run(h, 1.5)
	check(h.strips.alert.size() == 0 and h.strips.height() < 0.5, "on = false hides it")
	var c0 := HudStrips.alert_col(0.0)
	var c1 := HudStrips.alert_col(1.0)
	check(c0.b > c0.r and c1.r > c1.b, "calm is cool, alarm is red")
	var d := _hud("duel")
	_run(d, 1.2)
	check(d.strips.duel.size() > 0 and d.strips._names_a[0] == "Zhao Yun" and d.strips._names_b[0] == "Ma Chao", "a = player, b = officer id resolved through the fighters (%s %s)" % [d.strips._names_a[0], d.strips._names_b[0]])
	var tx := _texts(d)
	check((tx.has("單挑") or tx.has("DUEL")) and tx.has("0:52"), "title strip and seconds")
	_mock.state["duel"] = {"a": "Sun Ce", "b": "nobody_here", "left": 5.0}
	_run(d, 0.2)
	check(d.strips._names_a[0] == "Sun Ce" and d.strips._names_b[0] == "Nobody Here", "plain text stays, an unknown id is made readable (%s | %s)" % [d.strips._names_a[0], d.strips._names_b[0]])
	_mock.state["duel"] = null
	_run(d, 1.5)
	check(d.strips.duel.size() == 0, "null duel: gone")

func test_wind_fire_nodes_and_hint_circle_on_the_minimap() -> void:
	var h := _hud("wuzhang")
	_run(h, 0.5)
	check(h.map.fires.size() == 8 and absf(h.map.wind.length() - 1.1 * Vector2(0.62, -0.5).length()) < 0.01, "8 fire nodes, the wind")
	var c := HudTimers.fire_counts(_mock.state["fire_nodes"])
	check(int(c["total"]) == 8 and int(c["lit"]) == 4, "burning or burnt count as lit (%s)" % str(c))
	var t := _texts(h)
	check((t.has("Burning") or t.has("燃燒")) and t.has("4/8") and t.has("WIND") and t.has("0.9"), "counter and wind speed draw")
	_mock.state["wind"] = Vector2.ZERO
	_run(h, 0.1)
	check(not _texts(h).has("WIND"), "ZERO wind: no compass")
	_mock.state.erase("wind")
	_mock.state.erase("fire_nodes")
	_run(h, 0.1)
	check(h.map.fires.size() == 0 and not _texts(h).has("Burning"), "missing keys: no marks, no counter")
	var g := _hud("guandu")
	_run(g, 0.5)
	check(g.map.objs.size() == 1 and float(g.map.objs[0]["hint"]) == 22.0, "objective hint radius")
	check(g.goals.rows[0]["hint"], "the distance is shown as approximate")
	check(_texts(g).has("~53 m"), "~53 m")
	g.test_clear_calls()
	g.map.draw(g, Vector2(200.0, 200.0), 124.0, 0.5)
	check(g.test_call_count() > 40, "the dashed circle draws")

func test_build_bar_replaces_the_capture_bar_between_zero_and_one() -> void:
	var h := _hud("build")
	_run(h, 1.2)
	check(HudMeters.is_building(h.meters.base) and h.meters.cap_show > 0.99, "a base with build 0.42 under the player")
	var t := _texts(h)
	check((t.has("架設中") or t.has("BUILDING")) and t.has("42%") and t.has("West Wall"), "build bar with name and percent (%s)" % str(t))
	_mock.state["bases"][0]["build"] = 1.0
	_run(h, 0.5)
	check(not _texts(h).has("BUILDING") and not _texts(h).has("架設中"), "build = 1: the normal capture bar")
	_mock.state["bases"][0]["build"] = 0.0
	_run(h, 0.5)
	check(not _texts(h).has("BUILDING") and not _texts(h).has("架設中"), "build = 0: the normal capture bar")
	check(not HudMeters.is_building({}) and not HudMeters.is_building({"build": "x"}), "missing or odd values are no build site")

func test_new_keys_missing_wrong_or_empty_never_crash() -> void:
	var h := _hud("calm")
	var bad := {"timers": "x", "carry": 5, "reserve": [], "buffs": {"a": 1}, "alert": 3, "wind": "north", "fire_nodes": [1, null, {"pos": null}, {"pos": Vector2(1, 1)}], "duel": "x",
		"objectives": [{"id": "a", "hint_radius": "big", "pos": Vector2(3, 3)}], "bases": [{"pos": Vector2(1, 1), "build": "x", "attacked": 3, "lost_left": "soon"}]}
	for k in bad:
		_mock.state[k] = bad[k]
	_run(h, 0.5)
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 50, "wrong types are ignored")
	_mock.state = {"timers": [], "carry": null, "reserve": null, "buffs": [], "alert": null, "wind": Vector2.ZERO, "fire_nodes": [], "duel": null}
	_run(h, 0.5)
	h._draw()
	check(not h.timers.active() and h.allies.carry.size() == 0 and h.strips.height() < 0.5, "empty or null: nothing shows")

func test_new_blocks_do_not_collide_with_each_other() -> void:
	for w in [1920.0, 2580.0]:
		var h := _hud("all_new", w, 1080.0, false)
		_cam()
		_run(h, 2.0)
		h.test_clear_calls()
		h._draw()
		var all_rects := h.test_text_rects()
		var all_texts := h.test_texts()
		var rects: Array[Rect2] = []
		var texts: Array[String] = []
		for i in all_rects.size():
			# the outline and the fill of one text are two calls: keep one
			if i > 0 and all_texts[i] == all_texts[i - 1] and all_rects[i] == all_rects[i - 1]:
				continue
			rects.append(all_rects[i])
			texts.append(String(all_texts[i]))
		var bad := 0
		var why := ""
		for i in rects.size():
			for j in range(i + 1, rects.size()):
				var a: Rect2 = rects[i]
				var b: Rect2 = rects[j]
				if texts[i] == texts[j] or a.size.x < 2.0 or b.size.x < 2.0 or not a.grow(-1.5).intersects(b.grow(-1.5)):
					continue
				bad += 1
				if bad <= 14:
					why += "\n        '%s' %s x '%s' %s" % [texts[i], str(a), texts[j], str(b)]
		check(bad == 0, "no two texts overlap at %d px (%d overlaps)%s" % [int(w), bad, why])

# ---------------------------------------------------------------- situational tips

func _tips_hud(w := 1920.0) -> Hud:
	return _hud("tutorial", w, 1080.0, true, true)

func test_tip_bases_shows_once_when_a_base_is_within_forty_meters() -> void:
	var h := _tips_hud()
	_cam()
	Profile.mark_seen("hint_morale")
	Profile.mark_seen("hint_officer")
	_run(h, 3.0)
	check(h.lesson.tip_now == "" and h.lesson.tip_wait.size() == 0, "the base is 67 m away: nothing")
	_mock.move_player(Vector2(-30.0, -21.0))
	_run(h, 0.2)
	_run(h, 0.5)
	check(h.lesson.tip_now == "bases", "a base 39 m away shows the tip (%s)" % h.lesson.tip_now)
	check(Profile.seen("hint_bases"), "stored as seen")
	check(h.lesson.tip_show > 0.9, "and it fades in")
	var t := _texts(h)
	check((t.has("奪取據點") or t.has("Capture a base")) and (t.has("提示") or t.has("TIP")), "the panel draws a title")
	_run(h, 9.0)
	check(h.lesson.tip_now == "" and h.lesson.tip_show < 0.01, "it goes after 8 s")
	_run(h, 2.0)
	check(h.lesson.tip_now == "", "and does not come back while the base stays near")
	var h2 := Hud.new()
	Node.new().get_tree().root.add_child(h2)
	h2.size = Vector2(1920.0, 1080.0)
	h2.setup(_mock)
	_run(h2, 4.0)
	check(h2.lesson.tip_now == "" and h2.lesson.tip_wait.size() == 0, "a new battle with the same profile: never again")

func test_tip_ignores_ally_owned_bases() -> void:
	var h := _tips_hud()
	Profile.mark_seen("hint_morale")
	Profile.mark_seen("hint_officer")
	_mock.move_player(Vector2(18.0, 30.0))
	_run(h, 4.0)
	check(h.lesson.tip_now == "", "the camp at 6 m is the player's: no tip")
	_mock.state["bases"][1]["owner"] = "neutral"
	_run(h, 1.0)
	check(h.lesson.tip_now == "bases", "a neutral base: tip")

func test_tip_morale_thresholds() -> void:
	var h := _tips_hud()
	Profile.mark_seen("hint_bases")
	Profile.mark_seen("hint_officer")
	_mock.fighters[1].global_position = Vector3(0.0, 0.0, -90.0)
	_mock.state["morale_enemy"] = 0.61
	_mock.state["morale_ally"] = 0.41
	_run(h, 4.0)
	check(h.lesson.tip_now == "", "0.61 and 0.41: no tip")
	_mock.state["morale_enemy"] = 0.59
	_run(h, 1.0)
	check(h.lesson.tip_now == "morale", "enemy morale under 0.6")
	var g := _tips_hud()
	Profile.set_setting("tutorial_hints", true)
	_mock.fighters[1].global_position = Vector3(0.0, 0.0, -90.0)
	_mock.state["morale_enemy"] = 0.9
	_mock.state["morale_ally"] = 0.39
	_run(g, 4.0)
	check(g.lesson.tip_now == "morale" or Profile.seen("hint_morale"), "ally morale under 0.4")

func test_tip_officer_distance_and_team() -> void:
	var h := _tips_hud()
	Profile.mark_seen("hint_bases")
	Profile.mark_seen("hint_morale")
	var xu: Fighter = _mock.fighters[1]
	xu.global_position = Vector3(0.0, 0.0, -26.0)
	_run(h, 4.0)
	check(h.lesson.tip_now == "", "an enemy officer 26 m away: no tip")
	var ally := _mock.hero_fighter("zhang_fei", 0, Vector2(2.0, 2.0), 1.0, "zf")
	check(ally.team == 0, "(sanity)")
	_run(h, 1.0)
	check(h.lesson.tip_now == "", "an ally officer next to the player: no tip")
	xu.global_position = Vector3(0.0, 0.0, -24.0)
	_run(h, 1.0)
	check(h.lesson.tip_now == "officer", "an enemy officer 24 m away: the tip")
	check((_texts(h).has("敵方武將") or _texts(h).has("Officers")) and (_texts(h).has("防禦") or _texts(h).has("Guard")) and (_texts(h).has("閃避") or _texts(h).has("Dodge")), "with the Guard and Dodge key caps")

func test_tips_wait_for_the_basic_tutorial_and_show_one_at_a_time() -> void:
	var h := _hud("tutorial")
	_cam()
	_mock.move_player(Vector2(-30.0, -30.0))
	_mock.state["morale_enemy"] = 0.3
	_run(h, 6.0)
	check(h.lesson.active and h.lesson.show > 0.9, "the basic tutorial is on")
	check(h.lesson.tip_wait.size() >= 2 and h.lesson.tip_now == "", "tips are queued, none shows yet (%s)" % str(h.lesson.tip_wait))
	check(not Profile.seen("hint_bases"), "and are not stored as seen yet")
	for i in 30:
		check(not (h.lesson.show > 0.01 and h.lesson.tip_show > 0.01), "never both panels at once")
		_run(h, 0.1)
	h.lesson.finished = true
	h.lesson.active = false
	var shown := {}
	for i in 300:
		_run(h, 0.1)
		check(not (h.lesson.show > 0.01 and h.lesson.tip_show > 0.01), "never both panels at once (2)")
		if h.lesson.tip_now != "":
			shown[h.lesson.tip_now] = true
	check(shown.size() == 2 and Profile.seen("hint_bases") and Profile.seen("hint_morale") and not Profile.seen("hint_officer"), "after it, the two queued tips showed once each (%s)" % str(shown.keys()))
	check(h.lesson.tip_wait.size() == 0 and h.lesson.tip_now == "", "and the queue is empty")
	_mock.move_player(Vector2(0.0, -2.0))
	_run(h, 1.0)
	check(h.lesson.tip_now == "officer", "an officer comes near: the third tip")

func test_tips_follow_the_setting_and_force() -> void:
	var h := _hud("tutorial", 1920.0, 1080.0, false, true)
	_mock.move_player(Vector2(-30.0, -30.0))
	_run(h, 5.0)
	check(h.lesson.tip_now == "" and h.lesson.tip_wait.size() == 0 and not Profile.seen("hint_bases"), "setting off: no tips")
	var g := _tips_hud()
	g.hint("officer")
	_run(g, 1.0)
	check(g.lesson.tip_now == "officer", "hint('officer') queues that tip")
	g.hint("move")
	check(g.lesson.current_id() == "move", "the basic hints still work")

func test_tip_panel_fits_the_left_column() -> void:
	var h := _tips_hud()
	for id in HudTutorial.TIP_IDS:
		var th := h.lesson.tip_height(id)
		check(th > 90.0 and th < 200.0, "tip %s height %f" % [id, th])
	h.lesson.tip_now = "officer"
	h.lesson.tip_show = 1.0
	h.test_clear_calls()
	var r := h.lesson.draw_tip(h, 56.0, 600.0, 0.0, 1000.0)
	check(r.size.x == HudTutorial.TIP_W and r.end.y <= 1000.0, "it draws inside the room")
	var r2 := h.lesson.draw_tip(h, 56.0, 900.0, 0.0, 1000.0)
	check(r2.size == Vector2.ZERO, "and it does not draw when it would reach the player block")

func test_officer_bars_obey_perspective() -> void:
	var h := _hud("calm")
	var cam := _cam()
	cam.position = Vector3(0.0, 4.0, 6.0)
	cam.global_position = cam.position
	_mock.hero_fighter("zhang_fei", 1, Vector2(-3.0, -2.0), 0.8, "near_off")
	_mock.hero_fighter("cao_ren", 1, Vector2(3.0, -30.0), 0.8, "far_off")
	_run(h, 0.2)
	var near_b := {}
	var far_b := {}
	for b in h.marks.bars:
		if String(b["en"]) == "Zhang Fei":
			near_b = b
		elif String(b["en"]) == "Cao Ren":
			far_b = b
	check(near_b.size() > 0 and far_b.size() > 0, "both near and far officers have bars")
	if near_b.size() > 0 and far_b.size() > 0:
		check(float(far_b["w"]) < float(near_b["w"]) * 0.45, "far bar much shorter than near (%.1f vs %.1f)" % [float(far_b["w"]), float(near_b["w"])])
		check(float(far_b["ps"]) < float(near_b["ps"]) * 0.45, "far perspective scale < 45%% of near")
		check(int(far_b["nsz"]) < int(near_b["nsz"]), "far font size smaller than near (%d vs %d)" % [int(far_b["nsz"]), int(near_b["nsz"])])

func test_troop_hp_bars_only_when_attacked() -> void:
	var h := _hud("combat")
	var cam := _cam()
	cam.position = Vector3(0.0, 4.0, 6.0)
	cam.global_position = cam.position
	_run(h, 0.2)
	check(h.marks.soldier_bars.size() == 0, "no troop HP bars when no soldiers are attacked")
	_mock.hurt_soldiers = [
		{"id": 1, "pos": Vector3(-1.0, 1.85, -2.0), "hp": 0.65, "team": 1, "kind": 0, "age": 0.2, "dist": 2.2},
		{"id": 2, "pos": Vector3(1.5, 1.85, -20.0), "hp": 0.4, "team": 1, "kind": 0, "age": 0.5, "dist": 20.1},
		{"id": 3, "pos": Vector3(0.0, 1.85, -5.0), "hp": 0.5, "team": 1, "kind": 0, "age": HudMarks.SOLDIER_BAR_WINDOW + 0.2, "dist": 5.0},
	]
	_run(h, 0.2)
	check(h.marks.soldier_bars.size() == 2, "only non-expired attacked soldiers show bars (%d)" % h.marks.soldier_bars.size())
	if h.marks.soldier_bars.size() == 2:
		# sorted far-first for draw order
		var far_sb: Dictionary = h.marks.soldier_bars[0]
		var near_sb: Dictionary = h.marks.soldier_bars[1]
		check(float(far_sb["w"]) < float(near_sb["w"]) * 0.6, "far troop HP bar is shorter than near (%.1f vs %.1f)" % [float(far_sb["w"]), float(near_sb["w"])])
	h.test_clear_calls()
	h._draw()
	check(h.test_call_count() > 20, "troop HP bars draw cleanly")
