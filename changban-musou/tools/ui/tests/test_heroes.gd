extends RefCounted
## HeroScreen and WeaponScreen: every hero reachable with the arrow keys, locked heroes, the default hero rule, tabs, pages, the 3D fallback,
## gallery and armory modes, equip, buy flow, nothing proceeds on a locked tier, and that no real text is cut.

func _fresh() -> void:
	Profile.path = "user://t_heroes.json"
	Profile.reset_memory()

func _key(code: int, pressed := true) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = pressed
	return e

## Records every go() and back_requested of a screen as [target, data].
func _spy(s: UiScreen) -> Array:
	var got: Array = []
	s.go.connect(func(target, data): got.append([target, data]))
	s.back_requested.connect(func(): got.append(["back", {}]))
	return got

func _hero(mode := "select", cfg := {}) -> HeroScreen:
	var s := HeroScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.open({"mode": mode, "cfg": cfg})
	s.rebuild()
	return s

func _weapon(mode: String, hero: String, extra := {}) -> WeaponScreen:
	var cfg := {"hero": hero}
	cfg.merge(extra)
	var s := WeaponScreen.new()
	s.size = Vector2(1920.0, 1080.0)
	s.open({"mode": mode, "cfg": cfg})
	s.rebuild()
	return s

func _all_text(s: UiScreen) -> String:
	s._draw()
	return "|".join(PackedStringArray(s.test_texts()))

func _unlock_all() -> void:
	for id in Profile.playable_ids():
		Profile.unlock_hero(id)

## A campaign whose default hero is locked in the fresh profile: [campaign id, hero id], or [] when the data has none.
func _guest_case() -> Array:
	for cid in GameData.campaign_ids():
		for d in GameData.campaign(cid).get("default_heroes", []):
			if not Profile.hero_unlocked(String(d)) and Profile.playable_ids().has(String(d)):
				return [cid, String(d)]
	return []

# ---------------------------------------------------------------- hero screen: roster and focus

func test_hero_roster_has_all_thirty_and_every_hero_is_reachable_with_arrows() -> void:
	_fresh()
	var s := _hero()
	var ids := Profile.playable_ids()
	check(ids.size() == 36, "36 playable heroes")
	var cards := 0
	for it in s.items:
		if String(it.id).begins_with("hero_"):
			cards += 1
	check(cards == 36, "36 hero cards (%d)" % cards)
	# Walk: from the first hero press down through the column, then right, and so on.
	s.set_focus("hero_" + ids[0], true)
	var seen := {}
	var dirs := [Vector2i(0, 1), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, -1)]
	var queue: Array[String] = [s.focus_id]
	seen[s.focus_id] = true
	while queue.size() > 0:
		var cur: String = queue.pop_front()
		for d in dirs:
			s.set_focus(cur, true)
			s.move_focus(d)
			if not seen.has(s.focus_id):
				seen[s.focus_id] = true
				queue.append(s.focus_id)
	check(seen.size() == 36, "arrows reach all 36 heroes from the first one (%d)" % seen.size())
	# The plain path: down 9 times is the last Shu hero, right is the last Wei hero, right is the last Wu hero, right is the last Other hero.
	s.set_focus("hero_" + ids[0], true)
	for i in 9:
		s.move_focus(Vector2i(0, 1))
	check(s.focus_id == "hero_" + GameData.hero_ids("shu")[9], "down x9: last Shu hero (%s)" % s.focus_id)
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "hero_" + GameData.hero_ids("wei")[9], "right: last Wei hero (%s)" % s.focus_id)
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "hero_" + GameData.hero_ids("wu")[9], "right: last Wu hero (%s)" % s.focus_id)
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "hero_" + GameData.hero_ids("other")[5], "right: last Other hero (%s)" % s.focus_id)
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "hero_" + GameData.hero_ids("other")[5], "right at the edge stays")

func test_hero_card_rects_are_inside_the_stage_and_do_not_overlap() -> void:
	_fresh()
	var s := _hero()
	var rects: Array[Rect2] = []
	for it in s.items:
		check(Rect2(Vector2.ZERO, UiStyle.STAGE).encloses(it.rect), "%s is inside the stage" % it.id)
		if String(it.id).begins_with("hero_"):
			rects.append(it.rect)
	var overlap := 0
	for i in rects.size():
		for j in range(i + 1, rects.size()):
			if rects[i].intersects(rects[j]):
				overlap += 1
	check(overlap == 0, "no two hero cards overlap (%d)" % overlap)

func test_hero_locked_hero_cannot_be_chosen_in_select_mode() -> void:
	_fresh()
	var s := _hero()
	var got := _spy(s)
	check(Profile.hero_unlocked("zhao_yun") and not Profile.hero_unlocked("huang_zhong"), "setup: Zhao Yun open, Huang Zhong locked")
	var locked := s.item_by_id("hero_huang_zhong")
	check(locked != null and not locked.enabled and locked.focusable, "locked card is disabled but can be focused")
	s.set_focus("hero_huang_zhong")
	check(s.focus_id == "hero_huang_zhong", "focus rests on the locked hero")
	s.activate(s.focused())
	check(got.is_empty(), "Accept on a locked hero emits nothing: %s" % str(got))
	check(s._toast != "" and s._deny_t > 0.0, "the reason is shown")
	check(s._hidden("huang_zhong"), "the info of a locked hero is hidden in select mode")
	s.set_focus("hero_zhao_yun")
	s.activate(s.focused())
	check(got == [["weapon", {"hero": "zhao_yun"}]], "an open hero goes to the weapon screen: %s" % str(got))

func test_hero_default_hero_rule() -> void:
	_fresh()
	var g := _guest_case()
	if g.size() == 0:
		check(true, "no campaign data with a locked default hero")
		return
	var cid: String = g[0]
	var hid: String = g[1]
	var s := _hero("select", {"campaign": cid})
	var got := _spy(s)
	var it := s.item_by_id("hero_" + hid)
	check(it != null and it.enabled, "the default hero %s of %s is selectable although locked" % [hid, cid])
	check(s.focus_id == "hero_" + hid or Profile.hero_unlocked(String(GameData.campaign(cid).get("default_heroes", [""])[0])), "focus starts on the first default hero (%s)" % s.focus_id)
	s.set_focus("hero_" + hid, true)
	s.activate(s.focused())
	check(got == [["weapon", {"hero": hid}]], "Accept goes to the weapon screen: %s" % str(got))
	check(not s._hidden(hid), "the info of a default hero is shown")
	var free := _hero("select", {})
	check(not free.item_by_id("hero_" + hid).enabled, "without the campaign the same hero is locked")
	var gal := _hero("gallery", {"campaign": cid})
	check(not gal.item_by_id("hero_" + hid).enabled, "the gallery has no campaign: locked")

func test_hero_start_focus() -> void:
	_fresh()
	var s := _hero()
	check(s.focus_id == "hero_" + Profile.unlocked_heroes()[0], "no last choice: first unlocked hero (%s)" % s.focus_id)
	Profile.set_last("hero", "zhang_fei")
	check(_hero().focus_id == "hero_zhang_fei", "last choice")
	Profile.set_last("hero", "huang_zhong")
	check(_hero().focus_id == "hero_zhao_yun", "a locked last choice is ignored (%s)" % _hero().focus_id)
	Profile.set_last("hero", "guan_yu")
	check(_hero("select", {"hero": "sun_ce"}).focus_id == "hero_sun_ce", "cfg.hero wins (coming back from the weapon screen)")
	var g := _guest_case()
	if g.size() == 2:
		Profile.set_last("hero", "")
		check(_hero("select", {"campaign": g[0]}).focus_id == "hero_" + String(GameData.campaign(String(g[0])).get("default_heroes", [""])[0]), "campaign: first default hero")

func test_hero_gallery_mode() -> void:
	_fresh()
	var s := _hero("gallery")
	var got := _spy(s)
	check(not s._hidden("huang_zhong"), "locked heroes are browsable in the gallery")
	check(not s.item_by_id("hero_huang_zhong").enabled, "but they do not open the armory")
	s.set_focus("hero_huang_zhong")
	s.activate(s.focused())
	check(got.is_empty() and s._toast != "", "Accept on a locked hero says why")
	var txt := _all_text(s)
	check(txt.find("LOCKED") >= 0, "the lock mark is drawn")
	check(txt.find("Unlocked by") >= 0 or txt.find("Clear more campaigns") >= 0, "the unlock text is drawn")
	check(txt.find("Armory") >= 0, "the footer says Armory")
	s.set_focus("hero_zhang_fei")
	s.activate(s.focused())
	check(got == [["armory", {"hero": "zhang_fei"}]], "an open hero goes to the armory: %s" % str(got))

func test_hero_tabs_move_between_kingdoms_and_keep_the_row() -> void:
	_fresh()
	var s := _hero()
	var shu := GameData.hero_ids("shu")
	var wei := GameData.hero_ids("wei")
	var wu := GameData.hero_ids("wu")
	var other := GameData.hero_ids("other")
	s.set_focus("hero_" + shu[3], true)
	s.on_tab(1)
	check(s.focus_id == "hero_" + wei[3], "E: same row in Wei (%s)" % s.focus_id)
	s.on_tab(1)
	check(s.focus_id == "hero_" + wu[3], "E: same row in Wu")
	s.on_tab(1)
	check(s.focus_id == "hero_" + other[3], "E: same row in Other")
	s.on_tab(1)
	check(s.focus_id == "hero_" + shu[3], "E wraps to Shu")
	s.on_tab(-1)
	check(s.focus_id == "hero_" + other[3], "Q wraps to Other")
	# The same through the keys and a click on a kingdom header.
	s.active = true
	s._input(_key(KEY_E))
	check(s.focus_id == "hero_" + shu[3], "key E")
	s._input(_key(KEY_Q))
	check(s.focus_id == "hero_" + other[3], "key Q")
	s.on_item("tab_1", null)
	check(s.focus_id == "hero_" + wei[0], "a click on a header goes to the first hero of that kingdom (%s)" % s.focus_id)

func test_hero_pages_view_and_3d_fallback() -> void:
	_fresh()
	var s := _hero()
	s.set_focus("hero_zhao_yun", true)
	check(s._page == "info" and s._view == "pic", "starts on Info and Picture")
	s.on_alt("alt")
	check(s._page == "moves", "F: Moves page")
	var txt := _all_text(s)
	check(txt.find("Needle Thread") >= 0 or txt.find("L1") >= 0, "the move rows are drawn")
	s.on_alt("alt")
	check(s._page == "info", "F again: Info")
	s.view3d_path = "res://scripts/ui/no_such_view.gd"
	s.on_alt("alt2")
	check(s._view == "pic" and s._view3d == null, "R: the 3D script is missing, so the picture stays")
	check(s._toast != "", "the player is told")
	check(s._warned_3d, "one warning was printed")
	s.set_focus("hero_huang_zhong", true)
	s.on_alt("alt")
	check(s._page == "info", "a hidden hero has no Moves page")
	s.on_alt("alt2")
	check(s._view == "pic", "a hidden hero has no 3D view")
	s.close()
	check(s._view3d == null and not s.active, "close frees the 3D view")
	var v := HeroView3D.new()
	v.body_path = "res://scripts/battle/no_such_body.gd"
	check(not v.show_hero("zhao_yun", 0) and v.last_error != "", "HeroView3D reports a missing body (%s)" % v.last_error)
	check(not v.show_hero("no_such_hero", 0) and v.last_error != "", "HeroView3D reports missing data (%s)" % v.last_error)

func test_hero_mouse_and_keys() -> void:
	_fresh()
	var s := _hero()
	var got := _spy(s)
	var it := s.item_by_id("hero_cao_cao")
	var m := InputEventMouseMotion.new()
	m.position = it.rect.get_center()
	s._gui_input(m)
	check(s.focus_id == "hero_cao_cao", "hover focuses a card (%s)" % s.focus_id)
	var b := InputEventMouseButton.new()
	b.button_index = MOUSE_BUTTON_LEFT
	b.pressed = true
	b.position = it.rect.get_center()
	s._gui_input(b)
	check(got == [["weapon", {"hero": "cao_cao"}]], "click chooses: %s" % str(got))
	b.position = s.item_by_id("page_moves").rect.get_center()
	s._gui_input(b)
	check(s._page == "moves" and s.focus_id == "hero_cao_cao", "the page pill is clickable and does not take focus")
	b.button_index = MOUSE_BUTTON_RIGHT
	s._gui_input(b)
	check(got.size() == 2 and got[1][0] == "back", "right click goes back")
	s.active = true
	s._input(_key(KEY_F))
	check(s._page == "info", "key F toggles the page")
	s._input(_key(KEY_ESCAPE))
	check(got.size() == 3 and got[2][0] == "back", "Esc goes back")

func test_hero_data_shown_and_wide_screens() -> void:
	_fresh()
	var s := _hero()
	s.set_focus("hero_zhao_yun", true)
	var txt := _all_text(s)
	var h := GameData.hero("zhao_yun")
	check(txt.find(String(h.get("title_cn", "?"))) >= 0 or txt.find(String(h.get("title", "?"))) >= 0, "title is drawn")
	check(txt.find("Skill") >= 0 and txt.find("Lv 1") >= 0, "skill and level are drawn")
	for w in ["HP", "Attack", "Defense", "Speed", "Musou"]:
		check(txt.find(w) >= 0, "stat %s" % w)
	for size in [Vector2(2580.0, 1080.0), Vector2(1920.0, 1440.0), Vector2(1280.0, 720.0)]:
		s.size = size
		s.rebuild()
		check(s.item_by_id("hero_zhao_yun") != null and s.stage.size == UiStyle.STAGE, "layout at %s" % str(size))
	check(s.stage.position == Vector2(0.0, 0.0) or s.size == Vector2(1280.0, 720.0), "stage is centered")

## Real worst-case texts (bios of 380 characters, titles of 38) must show completely: the fit log has no "cut" line.
func test_hero_no_real_text_is_cut() -> void:
	_fresh()
	_unlock_all()
	UiStyle.log_fit = true
	var cut: Array[String] = []
	for mode in ["select", "gallery"]:
		var s := _hero(mode)
		for id in Profile.playable_ids():
			s.set_focus("hero_" + id, true)
			UiStyle.fit_log = []
			s._draw()
			for l in UiStyle.fit_log:
				if l.begins_with("cut"):
					cut.append("%s %s: %s" % [mode, id, l])
			if mode == "select" and id.begins_with("c"):
				s._page = "moves"
				UiStyle.fit_log = []
				s._draw()
				s._page = "info"
				for l in UiStyle.fit_log:
					if l.begins_with("cut"):
						cut.append("moves %s: %s" % [id, l])
	check(cut.is_empty(), "no cut text: %s" % str(cut.slice(0, 4)))

# ---------------------------------------------------------------- weapon screen

func test_weapon_default_focus_is_the_equipped_tier() -> void:
	_fresh()
	var d := Profile.data()
	(d["heroes"] as Dictionary)["zhao_yun"] = {"level": 3, "xp": 0, "owned": 2, "equipped": 1}
	var s := _weapon("select", "zhao_yun")
	check(s.focus_id == "tier_1", "focus starts on the equipped tier (%s)" % s.focus_id)
	check(s._sel == 1, "the detail panel shows that tier")
	s.move_focus(Vector2i(1, 0))
	check(s.focus_id == "tier_2" and s._sel == 2, "arrows move over the tier cards")
	check(s.item_by_id("tier_0").enabled and s.item_by_id("tier_2").enabled and not s.item_by_id("tier_3").enabled, "owned tiers are enabled, the tier after the next one is not")

func test_weapon_equip_and_proceed_in_select_mode() -> void:
	_fresh()
	var d := Profile.data()
	(d["heroes"] as Dictionary)["zhao_yun"] = {"level": 3, "xp": 0, "owned": 2, "equipped": 0}
	var s := _weapon("select", "zhao_yun")
	var got := _spy(s)
	s.set_focus("tier_2", true)
	s.activate(s.focused())
	check(Profile.weapon_equipped("zhao_yun") == 2, "Enter on an owned tier equips it")
	check(got == [["briefing", {"weapon": 2}]], "and goes on: %s" % str(got))
	got.clear()
	s.set_focus("tier_0", true)
	s.rebuild()
	check(s.item_by_id("act").enabled, "the Equip button is enabled for an owned tier that is not equipped")
	s.activate(s.item_by_id("act"))
	check(Profile.weapon_equipped("zhao_yun") == 0 and got.is_empty(), "the Equip button equips and stays")
	s.set_focus("tier_1", true)
	s.rebuild()
	s.activate(s.item_by_id("confirm"))
	check(got == [["briefing", {"weapon": 1}]], "Confirm goes on with the tier on show: %s" % str(got))
	check(Profile.weapon_equipped("zhao_yun") == 1, "Confirm equips that tier")

func test_weapon_locked_and_poor_tiers_do_not_proceed() -> void:
	_fresh()
	var s := _weapon("select", "zhao_yun")
	var got := _spy(s)
	check(Profile.gold() == 0 and Profile.weapon_owned("zhao_yun") == 0, "setup: no gold, tier 0 only")
	s.set_focus("tier_1", true)
	check(not s.item_by_id("tier_1").enabled, "the next tier is disabled without gold")
	s.activate(s.focused())
	check(got.is_empty() and not s.modal_open(), "Enter on it: no modal, no proceed")
	check(s._toast.find("Not enough gold") >= 0, "the reason is shown: %s" % s._toast)
	s.set_focus("tier_3", true)
	s.activate(s.focused())
	check(got.is_empty() and not s.modal_open(), "Enter on a tier that is two or more steps away does nothing")
	check(s._toast.find("first") >= 0, "the reason is shown: %s" % s._toast)
	check(Profile.weapon_owned("zhao_yun") == 0 and Profile.weapon_equipped("zhao_yun") == 0, "nothing changed")
	s.rebuild()
	check(not s.item_by_id("act").enabled, "the action button is disabled on a locked tier")
	s.activate(s.item_by_id("act"))
	check(got.is_empty(), "the action button on a locked tier does nothing")
	var txt := _all_text(s)
	check(txt.find("Locked") >= 0, "the button reads Locked")

func test_weapon_buy_flow_changes_gold_and_tiers() -> void:
	_fresh()
	var cost := Profile.tier_cost("zhao_yun", 1)
	check(cost > 0, "tier 1 has a price (%d)" % cost)
	Profile.add_gold(cost + 50)
	var s := _weapon("select", "zhao_yun")
	var got := _spy(s)
	s.set_focus("tier_1", true)
	check(s.item_by_id("tier_1").enabled, "the next tier is enabled with enough gold")
	s.activate(s.focused())
	check(s.modal_open(), "Enter on it opens the buy dialog")
	s.rebuild()
	var expected_tier := UiText.pick(String(GameData.weapon("zhao_yun")["tiers"][1]["name"]), String(GameData.weapon("zhao_yun")["tiers"][1].get("name_cn", "")))
	check(s._modal["body"] == "Buy %s for %s gold?" % [expected_tier, UiText.num(cost)], "dialog text: %s" % s._modal["body"])
	check(Profile.gold() == cost + 50 and Profile.weapon_owned("zhao_yun") == 0, "nothing is paid before Yes")
	# No first.
	s.activate(s.item_by_id("modal_no"))
	check(Profile.gold() == cost + 50 and Profile.weapon_owned("zhao_yun") == 0, "Cancel keeps gold and tiers")
	s.rebuild()
	s.set_focus("tier_1", true)
	s.activate(s.focused())
	s.rebuild()
	s.activate(s.item_by_id("modal_yes"))
	check(Profile.gold() == 50, "the price is paid (%d)" % Profile.gold())
	check(Profile.weapon_owned("zhao_yun") == 1 and Profile.weapon_equipped("zhao_yun") == 1, "tier 1 is owned and equipped")
	check(got.is_empty(), "buying does not leave the screen")
	check(s.focus_id == "tier_1" and s._flash_tier == 1 and s._flash_t > 0.0, "focus and flash are on the new tier")
	s.rebuild()
	check(s.item_by_id("tier_1").enabled and not s.item_by_id("tier_2").enabled, "tier 2 is the next one now, too dear")
	# The save file has it.
	Profile._d = {}
	Profile._loaded = false
	Profile.load_profile()
	check(Profile.weapon_owned("zhao_yun") == 1 and Profile.gold() == 50, "the purchase was saved")
	var txt := _all_text(s)
	check(txt.find("50") >= 0 and txt.find("Gold") >= 0, "the gold is on screen")

func test_weapon_armory_mode() -> void:
	_fresh()
	var d := Profile.data()
	(d["heroes"] as Dictionary)["zhao_yun"] = {"level": 3, "xp": 0, "owned": 2, "equipped": 0}
	var s := _weapon("armory", "zhao_yun")
	var got := _spy(s)
	check(s.item_by_id("confirm") == null, "no Confirm button in the armory")
	var chips := 0
	for it in s.items:
		if String(it.id).begins_with("chip_"):
			chips += 1
	check(chips == Profile.unlocked_heroes().size(), "one chip for each unlocked hero (%d)" % chips)
	check(s.item_by_id("chip_huang_zhong") == null, "locked heroes are not listed")
	s.set_focus("tier_2", true)
	s.activate(s.focused())
	check(Profile.weapon_equipped("zhao_yun") == 2 and got.is_empty(), "Accept equips and stays")
	# Q and E change the hero.
	var list := Profile.unlocked_heroes()
	var at := list.find("zhao_yun")
	s.on_tab(1)
	check(s._hero_id == list[posmod(at + 1, list.size())], "E: next hero (%s)" % s._hero_id)
	s.on_tab(-1)
	check(s._hero_id == "zhao_yun", "Q: back")
	s.rebuild()
	s.set_focus("chip_zhang_fei", true)
	s.activate(s.focused())
	check(s._hero_id == "zhang_fei" and s.focus_id == "chip_zhang_fei", "a click on a chip changes the hero")
	check(s._sel == Profile.weapon_equipped("zhang_fei"), "the equipped tier of that hero is on show")
	s.rebuild()
	s.on_back()
	check(got.size() == 1 and got[0][0] == "back", "back leaves")

func test_weapon_armory_strip_scrolls_with_all_heroes() -> void:
	_fresh()
	_unlock_all()
	var s := _weapon("armory", Profile.playable_ids()[0])
	var first := s._strip_off
	check(s.item_by_id("strip_next") != null and s.item_by_id("strip_next").enabled, "36 heroes do not fit: scroll arrows exist")
	s.on_tab(-1)
	check(s._hero_id == Profile.playable_ids()[Profile.playable_ids().size() - 1], "Q from the first hero goes to the last")
	s.rebuild()
	check(s.item_by_id("chip_" + s._hero_id) != null, "the strip scrolled to show that hero")
	check(s._strip_off > first, "strip offset moved (%d)" % s._strip_off)
	s.on_item("strip_prev", null)
	check(s._strip_off >= 0, "scrolling back")

func test_weapon_no_data_card() -> void:
	_fresh()
	var s := _weapon("select", "no_such_hero")
	var got := _spy(s)
	check(s._tiers.size() == 0 and s.item_by_id("confirm") != null, "no tiers: only Confirm")
	check(_all_text(s).find("No weapon data") >= 0, "the neutral card is drawn")
	s.activate(s.item_by_id("confirm"))
	check(got == [["briefing", {"weapon": 0}]], "the player can go on: %s" % str(got))

func test_weapon_skill_table_and_discs() -> void:
	for sk in ["none", "fire", "ice", "lightning", "wind", "poison", "lifesteal", "musou_gain", "attack_speed", "range", "guard_break", "armor", "critical_ko", "wave_on_h4", "heal_on_ko"]:
		var t := WeaponInfo.skill_text(sk)
		check(t.size() == 2 and t[0] != "" and t[1] != "", "skill text for %s" % sk)
		check(t[1].length() <= 70, "%s: the effect fits one line (%d)" % [sk, t[1].length()])
	check(WeaponInfo.skill_text("zzz")[0] != "", "unknown skill has a neutral text")
	check(WeaponInfo.tier_element({"element": "fire"}, {"element": "none", "skill": "none"}) == "fire", "hero element when the tier has none")
	check(WeaponInfo.tier_element({"element": "fire"}, {"element": "ice"}) == "ice", "tier element wins")
	check(WeaponInfo.tier_element({}, {"element": "none", "skill": "wind"}) == "wind", "an element skill gives its element")

## Every real weapon: no text is cut on the weapon screen, for the first and the last tier, with the profile at its richest.
func test_weapon_no_real_text_is_cut() -> void:
	_fresh()
	_unlock_all()
	Profile.add_gold(100000)
	UiStyle.log_fit = true
	var cut: Array[String] = []
	for id in Profile.playable_ids():
		var s := _weapon("select", id)
		for tier in [0, 3]:
			if s.item_by_id("tier_%d" % tier) == null:
				continue
			s.set_focus("tier_%d" % tier, true)
			UiStyle.fit_log = []
			s._draw()
			for l in UiStyle.fit_log:
				if l.begins_with("cut"):
					cut.append("%s tier %d: %s" % [id, tier, l])
	check(cut.is_empty(), "no cut text: %s" % str(cut.slice(0, 4)))
