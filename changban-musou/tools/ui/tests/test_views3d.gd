extends RefCounted
## The 3D parts of WeaponScreen and HeroScreen and the two view classes, as far as the preview tool can go (it draws no 3D): the screens must
## keep their drawn medallion / picture when the view script is missing, when it has no 3D classes (this tool), when show_*() fails, and
## when a mesh is missing; they must free the view on back, close and reopen, follow the focused tier, dim and lock the tiers that are not
## owned, and hide the view under a dialog. HeroView3D is driven with a stub body: pose() gets the idle view dictionary, the build waits for
## the focus to rest, the camera fits tall and short heroes. The real meshes and the real FighterBody run in tools/ui/gdsim/view3d_check.gd.

const STUB_VIEW := "res://tools/ui/tests/support/stub_view_3d.gd"
const STUB_BODY := "res://tools/ui/tests/support/stub_body_3d.gd"
const STUB_BAD := "res://tools/ui/tests/support/stub_body_bad.gd"

func _fresh() -> void:
	Profile.path = "user://t_views3d.json"
	Profile.reset_memory()
	StubView3D.fail = false
	StubView3D.calls = []
	StubView3D.freed = 0
	StubBody3D.calls = []
	StubBody3D.views = []
	StubBody3D.tips = 1.0

func _weapon(path: String, hero := "zhao_yun", mode := "select") -> WeaponScreen:
	var s := WeaponScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	if path != "":
		s.view3d_path = path
	s.open({"mode": mode, "cfg": {"hero": hero}})
	s.rebuild()
	return s

## Number of draw calls of one frame. The drawn medallion costs about 100 more than the quiet stage behind the 3D view.
func _calls(s: UiScreen) -> int:
	s.test_clear_calls()
	s._draw()
	return s.test_call_count()

## Draw calls of the weapon screen with the medallion (no view) and with the stage behind a working view, the same hero and tier.
func _medallion_extra() -> int:
	var plain := _calls(_weapon("res://scripts/ui/no_such_weapon_view.gd"))
	var staged := _calls(_weapon(STUB_VIEW))
	return plain - staged

# ---------------------------------------------------------------- WeaponScreen: the fallback

func test_weapon_screen_keeps_the_medallion_when_the_script_is_missing() -> void:
	_fresh()
	var s := _weapon("res://scripts/ui/no_such_weapon_view.gd")
	check(s._view3d == null and not s._view3d_on, "no view without the script")
	check(s._warned_3d and s._view3d_dead, "one warning, and no new try")
	check(_medallion_extra() > 20, "the medallion is drawn instead (%d more draw calls than the stage)" % _medallion_extra())
	s.set_focus("tier_2", true)
	s.tick(0.02)
	check(s._sel == 2 and s._view3d == null, "the tiers still work (tier %d)" % s._sel)
	check(s._mark == null, "no layer over the view")
	s.close()
	check(not s.active, "close works")

func test_weapon_screen_keeps_the_medallion_in_the_preview_tool() -> void:
	_fresh()
	# The real script, in a tool that has no GPUParticles3D: show_weapon() says no, the screen frees the view and draws the medallion.
	var s := _weapon("")
	check(s._view3d == null and not s._view3d_on, "no view in this tool")
	check(s._warned_3d, "one warning was printed")
	_fresh()
	var plain := _calls(_weapon("res://scripts/ui/no_such_weapon_view.gd"))
	_fresh()
	check(_calls(_weapon("")) == plain, "the preview draws the same as with no script at all: the medallion")
	var v := WeaponView3D.new()
	check(not v.show_weapon("zhao_yun", 3) and v.last_error != "", "WeaponView3D says why it cannot (%s)" % v.last_error)
	check(not v.show_weapon("no_such_hero", 0) and v.last_error.find("no weapon data") >= 0, "missing data: %s" % v.last_error)
	v.weapon_dir = "res://assets/no_such_folder/"
	check(not v.show_weapon("zhao_yun", 0) and v.last_error.find("no weapon mesh") >= 0, "missing mesh: %s" % v.last_error)
	v.set_tier(2)
	v.set_dim(0.5)
	v.free_view()
	check(true, "set_tier, set_dim and free_view on an empty view do not throw")

func test_weapon_screen_survives_show_weapon_failing() -> void:
	_fresh()
	StubView3D.fail = true
	var s := _weapon(STUB_VIEW, "zhao_yun", "armory")
	check(s._view3d == null and not s._view3d_on, "the failing view is freed")
	check(StubView3D.freed == 1, "and told to free itself (%d)" % StubView3D.freed)
	check(s._warned_3d, "one warning")
	var med := _calls(s)
	# Another hero tries again; a good view is then used, and the warning stays one.
	StubView3D.fail = false
	var other := "cao_cao" if s._strip_ids.has("cao_cao") else String(s._strip_ids[1])
	s.on_item("chip_" + other, null)
	check(s._view3d_on and s._view3d != null, "the next hero gets the 3D view")
	check(StubView3D.count("show_weapon") == 2, "show_weapon was tried for both heroes: %s" % str(StubView3D.calls))
	check(med > _calls(s) + 20, "and the medallion went away (%d against %d draw calls)" % [med, _calls(s)])
	s.close()

# ---------------------------------------------------------------- WeaponScreen: the 3D view in use

func test_weapon_3d_follows_the_focused_tier_and_locks_tiers_not_owned() -> void:
	_fresh()
	var s := _weapon(STUB_VIEW)
	check(s._view3d_on and s._view3d != null and s._mark != null, "the view and the layer over it exist")
	check(StubView3D.calls[0] == ["show_weapon", "zhao_yun", 0], "the view shows the hero at the equipped tier: %s" % str(StubView3D.calls[0]))
	s.tick(0.02)
	check(not s._lock.visible, "tier 0 is owned: no padlock")
	check(_medallion_extra() > 20, "the quiet stage is drawn behind the view, not the medallion")
	s.set_focus("tier_1", true)
	s.tick(0.02)
	check(StubView3D.count("set_tier") == 1 and StubView3D.calls[StubView3D.calls.size() - 2][1] == 1, "focus on tier 1 reaches the view at once")
	check(s._lock.visible and s._v_flash > 0.0, "tier 1 is not owned: padlock and a flash")
	var dims: Array = []
	for c in StubView3D.calls:
		if String(c[0]) == "set_dim":
			dims.append(float(c[1]))
	check(dims.size() >= 2 and is_equal_approx(dims[dims.size() - 1], 0.45), "the next tier is dimmed a little: %s" % str(dims))
	s.set_focus("tier_3", true)
	s.tick(0.02)
	check(is_equal_approx(float(StubView3D.calls[StubView3D.calls.size() - 1][1]), 0.72), "a locked tier is dimmed more")
	for i in 20:
		s.tick(0.05)
	check(s._v_flash == 0.0, "the flash ends")
	s.set_focus("tier_0", true)
	s.tick(0.02)
	check(not s._lock.visible, "back on an owned tier: no padlock")
	# A dialog hides the view (it is drawn under the view otherwise).
	s.show_modal("buy", "Buy", "Buy?", "Yes", "No")
	s.tick(0.02)
	check(not s._view3d.visible and not s._mark.visible, "the view hides under a dialog")
	s._close_modal(false)
	s.tick(0.02)
	check(s._view3d.visible and s._mark.visible, "and comes back")

func test_weapon_3d_is_freed_on_back_close_and_reopen() -> void:
	_fresh()
	var s := _weapon(STUB_VIEW, "zhao_yun", "armory")
	var got: Array = []
	s.back_requested.connect(func(): got.append("back"))
	check(s._view3d != null, "the view exists")
	s.on_back()
	check(s._view3d == null and s._mark == null and not s._view3d_on, "back frees the view")
	check(got == ["back"], "and still goes back")
	check(StubView3D.freed == 1, "the view was told to free itself")
	# Reopen for another hero: a new view, the old one is gone.
	s.open({"mode": "armory", "cfg": {"hero": "cao_cao"}})
	s.rebuild()
	check(s._view3d_on and s._view3d != null, "a new view after reopening")
	var last: Array = StubView3D.calls[StubView3D.calls.size() - 1]
	check(String(last[0]) == "show_weapon" and String(last[1]) == "cao_cao", "for the new hero: %s" % str(last))
	s.open({"mode": "armory", "cfg": {"hero": "zhao_yun"}})
	check(StubView3D.freed == 2, "opening again frees the view of the hero before (%d)" % StubView3D.freed)
	s.close()
	check(s._view3d == null and StubView3D.freed == 3 and not s.active, "close frees the view")
	# A hero without weapon data has no 3D view and shows the neutral card.
	var n := _weapon(STUB_VIEW, "no_such_hero")
	check(n._view3d == null and not n._view3d_on, "no weapon data: no view")
	n.close()

func test_weapon_3d_view_is_placed_in_the_stage() -> void:
	_fresh()
	var s := WeaponScreen.new()
	s.view3d_path = STUB_VIEW
	s.size = Vector2(2580.0, 1080.0)
	s.open({"mode": "select", "cfg": {"hero": "zhao_yun"}})
	s.rebuild()
	var want := s.stage.position + WeaponScreen.VIEW.position
	check(s._view3d.position == want and s._view3d.size == WeaponScreen.VIEW.size, "the view follows the centered stage: %s" % str(s._view3d.position))
	check(s._mark.position == want, "so does the layer over it")
	check(Rect2(WeaponScreen.VIEW.position, WeaponScreen.VIEW.size).end.y <= WeaponScreen.SHOW.position.y + 338.0, "the view ends above the divider of the lore")
	s.close()

# ---------------------------------------------------------------- HeroScreen: a failing or working view

func test_hero_screen_view_failure_and_free() -> void:
	_fresh()
	StubView3D.fail = true
	var s := HeroScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.view3d_path = STUB_VIEW
	s.open({"mode": "select", "cfg": {}})
	s.rebuild()
	s.set_focus("hero_zhao_yun", true)
	s.on_alt("alt2")
	check(s._view == "pic" and s._view3d == null, "show_hero() fails: the picture stays")
	check(s._warned_3d and s._toast != "", "the player is told, one warning")
	StubView3D.fail = false
	s.on_alt("alt2")
	check(s._view == "3d" and s._view3d != null, "a working view is used")
	s.on_alt("alt2")
	check(s._view == "pic" and s._view3d == null, "R again frees it")
	s.on_alt("alt2")
	s.close()
	check(s._view3d == null, "close frees it")

# ---------------------------------------------------------------- HeroView3D

func _hero_view(body: String) -> HeroView3D:
	var v := HeroView3D.new()
	v.body_path = body
	v.size = Vector2(352.0, 476.0)
	return v

func test_hero_view_refuses_a_body_without_pose() -> void:
	_fresh()
	var v := _hero_view(STUB_BAD)
	check(not v.show_hero("zhao_yun", 0), "a body with setup() but no pose() is refused")
	check(v.last_error.find("pose") >= 0, "and the error names it: %s" % v.last_error)
	v.free_view()

func test_hero_view_idle_pose_and_debounce() -> void:
	_fresh()
	var v := _hero_view(STUB_BODY)
	check(v.show_hero("zhao_yun", 2), "show_hero accepts the stub body")
	check(StubBody3D.calls.is_empty(), "the body is not built yet: the focus may move on")
	v._process(0.05)
	check(StubBody3D.calls.is_empty(), "still waiting after 0.05 s")
	v.show_hero("cao_cao", 1)
	v.show_hero("sun_ce", 3)
	for i in 3:
		v._process(0.05)
	var setups := 0
	for c in StubBody3D.calls:
		if String(c[0]) == "setup":
			setups += 1
	check(setups == 1 and StubBody3D.calls[0] == ["setup", "sun_ce", "sun_ce", 3], "only the hero that rested is built, with the weapon and the tier: %s" % str(StubBody3D.calls))
	for i in 30:
		v._process(1.0 / 60.0)
	check(StubBody3D.views.size() >= 30, "pose() is called every frame (%d)" % StubBody3D.views.size())
	var p0: Dictionary = StubBody3D.views[2]
	var p1: Dictionary = StubBody3D.views[StubBody3D.views.size() - 1]
	check(String(p1["mode"]) == "free" and float(p1["speed"]) == 0.0 and bool(p1["grounded"]), "the idle stand: free mode, no speed, feet on the ground")
	check(float(p1["phase"]) > float(p0["phase"]), "the gait phase advances, so the body breathes (%.3f -> %.3f)" % [float(p0["phase"]), float(p1["phase"])])
	check(not bool(p1["player"]) and int(p1["team"]) == 0, "no player rim")
	v.show_hero("sun_ce", 0)
	check(StubBody3D.calls.has(["set_tier", 0]), "the same hero with another tier only sets the tier")
	v.free_view()
	check(v._body == null, "free_view frees the body")

func test_hero_view_camera_fits_tall_and_short_heroes() -> void:
	_fresh()
	var v := _hero_view(STUB_BODY)
	var dist := {}
	for hid in ["meng_huo", "zhao_yun", "xiao_qiao"]:
		v.show_hero(hid, 0)
		for i in 8:
			v._process(0.05)
		dist[hid] = v._cam.position.z
	check(float(dist["meng_huo"]) > float(dist["zhao_yun"]) and float(dist["zhao_yun"]) > float(dist["xiao_qiao"]), "the camera is farther for a tall hero (%s)" % str(dist))
	# A weapon tip above the head makes room for it, but only up to a fifth above the head.
	StubBody3D.tips = 9.0
	v.show_hero("zhao_yun", 0)
	for i in 8:
		v._process(0.05)
	var capped: float = v._cam.position.z
	StubBody3D.tips = 1.0
	v.show_hero("cao_cao", 0)
	v.show_hero("zhao_yun", 0)
	for i in 8:
		v._process(0.05)
	check(capped > float(dist["zhao_yun"]) and capped < float(dist["zhao_yun"]) * 1.25, "a 9 m tip is capped (%.2f against %.2f)" % [capped, float(dist["zhao_yun"])])
	v.free_view()
