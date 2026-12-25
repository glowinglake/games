extends SceneTree
## Verification test for:
## 1) Invisible event-spawned heroes in Hulao Gate as Guan Yu (post warm-up pool reset)
## 2) Weapon-in-hand accuracy across idle, full run cycle, and attacks for Guan Yu / Zhang Fei / Zhao Yun / Lu Bu / Zhou Yu / Lu Xun
## 3) Warhorse spawn, mount, gallop (> 10 m/s), dismount, and distant summon
## 4) Chinese text parity and Profile color/unlock_all settings

var _fails: Array[String] = []
var _passes := 0

func _check(cond: bool, msg: String) -> void:
	if cond:
		_passes += 1
	else:
		_fails.append(msg)
		push_error("FAIL: " + msg)

func _init() -> void:
	_run.call_deferred()

func _run() -> void:
	Profile.reset_memory()
	_test_profile_and_chinese()
	_test_hulao_event_heroes()
	_test_weapon_grips()
	_test_warhorse_mount()
	_test_floors_and_zoom()
	_test_mounted_attack_and_musou_speed()
	_test_minimap_and_full_map()
	_test_hp_bars_perspective_and_troops()
	print("test_fixes_and_features: %d passed, %d failed" % [_passes, _fails.size()])
	for f in _fails:
		print("  FAIL: ", f)
	quit(0 if _fails.is_empty() else 1)

func _test_profile_and_chinese() -> void:
	_check(String(Profile.default_settings()["name_lang"]) == "cn", "default name_lang is cn")
	Profile.set_setting("unlock_all", true)
	_check(Profile.hero_unlocked("zhuge_liang"), "unlock_all opens zhuge_liang")
	_check(Profile.campaign_unlocked("wuzhang"), "unlock_all opens wuzhang")
	for qid in ["lu_bu", "dong_zhuo", "zhang_jiao", "yuan_shao", "hua_xiong", "yan_liang"]:
		_check(Profile.playable_ids().has(qid), "playable_ids includes " + qid)
		_check(Profile.hero_unlocked(qid), "unlock_all opens " + qid)
	_check(Profile.playable_ids().size() == 36, "playable_ids has 36 heroes (got %d)" % Profile.playable_ids().size())
	var hs := HeroScreen.new()
	hs.size = Vector2(1920.0, 1080.0)
	hs.open({"mode": "select", "cfg": {"campaign": "yellow_turban"}})
	hs.rebuild()
	_check(hs._cols.size() == 4, "HeroScreen has 4 kingdom columns (got %d)" % hs._cols.size())
	var card_n := 0
	for it in hs.items:
		if String(it.id).begins_with("hero_"):
			card_n += 1
	_check(card_n == 36, "HeroScreen renders 36 hero cards (got %d)" % card_n)
	hs.free()
	Profile.set_setting("unlock_all", false)
	_check(not Profile.campaign_unlocked("wuzhang"), "unlock_all off restores campaign locks")
	for st in ["vivid", "balanced", "classic"]:
		Profile.set_setting("color_style", st)
		_check(String(Profile.setting("color_style")) == st, "color_style accepts " + st)
	Profile.set_setting("color_style", "vivid")
	Profile.set_setting("color_vibrance", 2.5)
	_check(absf(float(Profile.setting("color_vibrance")) - 1.5) < 0.001, "color_vibrance clamped to 1.5")
	Profile.set_setting("color_vibrance", 1.0)
	for cid in GameData.campaign_ids():
		var c := GameData.campaign(cid)
		_check(String(c.get("place_cn", "")) != "", cid + " place_cn non-empty")
		_check((c.get("intro_cn", []) as Array).size() == (c.get("intro", []) as Array).size(), cid + " intro_cn parity")
		_check((c.get("outro_win_cn", []) as Array).size() == (c.get("outro_win", []) as Array).size(), cid + " outro_win_cn parity")
		_check((c.get("outro_lose_cn", []) as Array).size() == (c.get("outro_lose", []) as Array).size(), cid + " outro_lose_cn parity")
		_check((c.get("tips_cn", []) as Array).size() == (c.get("tips", []) as Array).size(), cid + " tips_cn parity")
		for o in c.get("objectives", []):
			if o is Dictionary:
				_check(String((o as Dictionary).get("text_cn", "")) != "", cid + " obj text_cn non-empty")
		for ev in c.get("events", []):
			if ev is Dictionary:
				for a in (ev as Dictionary).get("do", []):
					if a is Dictionary:
						var ad: Dictionary = a
						var at := String(ad.get("type", ""))
						if (at == "say" or at == "message") and String(ad.get("text", "")) != "":
							_check(String(ad.get("text_cn", "")) != "", cid + " ev %s text_cn non-empty" % at)
						if at == "objective_add":
							var ob: Variant = ad.get("objective", null)
							if ob is Dictionary and String((ob as Dictionary).get("text", "")) != "":
								_check(String((ob as Dictionary).get("text_cn", "")) != "", cid + " objective_add text_cn non-empty")
	for hid in GameData.hero_ids():
		var hd := GameData.hero(hid)
		var wid := String(hd.get("weapon", hid))
		var w := GameData.weapon(wid)
		if String(w.get("lore", "")) != "":
			_check(String(w.get("lore_cn", "")) != "", wid + " weapon lore_cn non-empty")
		for td in w.get("tiers", []):
			if td is Dictionary and String((td as Dictionary).get("name", "")) != "":
				_check(String((td as Dictionary).get("name_cn", "")) != "", wid + " weapon tier name_cn non-empty")
	var gy := GameData.hero("guan_yu")
	var zy := GameData.hero("zhao_yun")
	_check(Director.fill_text_cn("{player}出戰", gy).find("關羽") >= 0, "fill_text_cn substitutes Chinese hero name")
	_check(Director.fill_text_cn("{courtesy}", zy) == "子龍", "fill_text_cn substitutes Zhao Yun courtesy_cn")
	_check(Director.fill_text_cn("{courtesy}", gy) == "雲長", "fill_text_cn substitutes Guan Yu courtesy_cn")
	# Verify Director._do preserves text_cn on scripted say and message commands
	var dr := Director.new()
	dr._do({"type": "say", "speaker": "guan_yu", "text": "Hold!", "text_cn": "守住！", "time": 3.0})
	dr._do({"type": "message", "text": "Attack!", "text_cn": "進攻！", "kind": "warn"})
	var got_say_cn := false
	var got_msg_cn := false
	for cmd in dr._cmds:
		if String(cmd.get("type", "")) == "say" and String(cmd.get("text_cn", "")) == "守住！":
			got_say_cn = true
		if String(cmd.get("type", "")) == "message" and String(cmd.get("text_cn", "")) == "進攻！":
			got_msg_cn = true
	_check(got_say_cn, "Director._do preserves say text_cn")
	_check(got_msg_cn, "Director._do preserves message text_cn")
	# Verify per-hero Musou aura theming produces distinct colors
	var fx_node := Fx.new()
	var seen_mu := {}
	for hid in ["zhao_yun", "guan_yu", "lu_bu", "zhou_yu"]:
		var dummy := Node3D.new()
		dummy.set_script(Fighter)
		(dummy as Fighter).data = GameData.hero(hid)
		var mc: Array[Color] = fx_node._musou_colors(dummy)
		seen_mu[mc[0].to_html(false)] = hid
		_check(mc[0].get_luminance() >= 0.22 and mc[1].get_luminance() >= 0.22, hid + " musou colors stay luminous")
		dummy.free()
	_check(seen_mu.size() == 4, "all 4 iconic heroes have distinct Musou primary colors (%s)" % str(seen_mu))
	fx_node.free()

func _test_hulao_event_heroes() -> void:
	var core := BattleCore.new()
	core.setup({"campaign": "hulao_gate", "hero": "guan_yu", "difficulty": "normal", "weapon": 0})
	var ev_list := core.event_bodies()
	for ent in ev_list:
		Fighter.prebuild_body(str(ent[0]), int(ent[1]), str(ent[2]))
	var holder := Node3D.new()
	root.add_child(holder)
	var shown := Fighter.show_pool(holder, Vector3(0.0, -0.9, -4.5))
	Fighter.hide_pool(shown)
	# Attach player + start officers
	for f in core.fighters:
		f.build_body()
		holder.add_child(f)
		f.tick(0.016)
	# Spawn all event officers from Hulao Gate
	var camp := GameData.campaign("hulao_gate")
	var spawned_n := 0
	for od in camp.get("officers", []):
		if od is Dictionary and str((od as Dictionary).get("arrive", "start")) == "event":
			var f2 := core.spawn_officer(od as Dictionary)
			if f2 != null:
				f2.build_body()
				holder.add_child(f2)
				f2.tick(0.016)
				spawned_n += 1
	_check(spawned_n >= 4, "Hulao Gate spawned >=4 event officers (%d)" % spawned_n)
	var saw_lubu := false
	for f in core.fighters:
		if f.officer_id == "lu_bu_1":
			saw_lubu = true
		var b: FighterBody = f.body as FighterBody
		_check(b != null, "fighter %s has body" % f.officer_id)
		if b != null:
			_check(b.is_inside_tree(), "%s body inside tree" % f.officer_id)
			_check(b.visible, "%s body visible" % f.officer_id)
			_check(b.position.length() < 0.001, "%s body local pos reset (got %s)" % [f.officer_id, str(b.position)])
			_check(b._body.position.length() < 0.05, "%s inner _body pos reset (got %s)" % [f.officer_id, str(b._body.position)])
			_check(FighterBody._bodies.has(b), "%s registered in FighterBody._bodies" % f.officer_id)
			_check(b.global_position.distance_to(f.global_position) < 0.05, "%s body matches fighter pos" % f.officer_id)
	_check(saw_lubu, "lu_bu_1 present and verified")
	holder.free()
	Fighter.clear_body_pool()

func _test_weapon_grips() -> void:
	var holder := Node3D.new()
	root.add_child(holder)
	for hid in ["zhao_yun", "guan_yu", "zhang_fei", "lu_bu", "zhou_yu", "lu_xun"]:
		var hd := GameData.hero(hid)
		var wd := GameData.weapon(str(hd.get("weapon", hid)))
		var b := FighterBody.new()
		b.setup(hd, wd, 0)
		holder.add_child(b)
		var max_r_gap := 0.0
		var max_l_shaft := 0.0
		# Idle frames
		for i in 12:
			b.tick(0.05, {"mode": "free", "speed": 0.0, "run_speed": 6.6, "phase": float(i) * 0.3, "grounded": true})
			var r_gap := _right_palm_gap(b)
			max_r_gap = maxf(max_r_gap, r_gap)
		# Full run cycle frames
		for i in 24:
			b.tick(0.04, {"mode": "free", "speed": 6.6, "run_speed": 6.6, "phase": float(i) * TAU / 24.0, "grounded": true})
			max_r_gap = maxf(max_r_gap, _right_palm_gap(b))
			if b._cur.has("reach") and float(b._ikw.get("reach", 0.0)) > 0.85 and float(b._ikw.get("grip_r", 0.0)) > 0.85:
				max_l_shaft = maxf(max_l_shaft, _left_palm_shaft_dist(b))
		# One light swing transition
		for i in 10:
			b.tick(0.04, {"mode": "move", "move_id": "L1", "move_t": float(i) * 0.04, "grounded": true})
			max_r_gap = maxf(max_r_gap, _right_palm_gap(b))
		_check(max_r_gap < 0.01, "%s right palm gap < 1cm (got %.4fm)" % [hid, max_r_gap])
		if max_l_shaft > 0.0:
			_check(max_l_shaft < 0.05, "%s left palm shaft dist < 5cm (got %.4fm)" % [hid, max_l_shaft])
		b.free()
	holder.free()

func _right_palm_gap(b: FighterBody) -> float:
	if b._wp.is_empty():
		return 0.0
	var w: Dictionary = b._wp[0]
	var side: String = w["side"]
	var node: MeshInstance3D = w["node"]
	var hi: int = Rig.HAND_R if side == "r" else Rig.HAND_L
	var palm: Vector3 = b._rig.g[hi] * b._rig.palm_offset(side)
	return node.transform.origin.distance_to(palm)

func _left_palm_shaft_dist(b: FighterBody) -> float:
	if b._wp.is_empty():
		return 0.0
	var node: MeshInstance3D = b._wp[0]["node"]
	var p0 := node.transform.origin
	var dir := node.transform.basis.z.normalized()
	var pl: Vector3 = b._rig.g[Rig.HAND_L] * b._rig.palm_offset("l")
	var v := pl - p0
	return (v - dir * v.dot(dir)).length()

func _test_warhorse_mount() -> void:
	var core := BattleCore.new()
	core.setup({"campaign": "hulao_gate", "hero": "guan_yu", "difficulty": "normal", "weapon": 0})
	_check(core.player_horse != null, "warhorse spawned at battle start")
	var hr := core.player_horse
	var p := core.player
	_check(p.pos2().distance_to(hr.pos2()) < Horse.MOUNT_DIST, "warhorse starts within mount range")
	p.mount_toggle()
	_check(p.mounted, "mount_toggle mounts when near")
	for i in 60:
		core.player_input(Vector3(0, 0, -1), false, false)
		core.tick(1.0 / 60.0)
	_check(p.speed > 10.0, "mounted gallop exceeds 10 m/s (got %.2f)" % p.speed)
	p.mount_toggle()
	_check(not p.mounted, "mount_toggle dismounts cleanly")
	# Move horse 25m away and summon (use generous ticks to account for opening camera slow-mo)
	hr.position = p.position + Vector3(25.0, 0.0, 0.0)
	p.mount_toggle()
	_check(hr.summoning, "distant mount_toggle summons warhorse")
	for i in 480:
		core.tick(1.0 / 30.0)
		if p.mounted:
			break
	_check(p.mounted, "summoned warhorse arrives and auto-mounts player")
	core.cleanup()
	Fighter.clear_body_pool()

func _test_floors_and_zoom() -> void:
	_check(CameraRig.DIST_NORMAL >= 6.0, "default camera DIST_NORMAL >= 6.0 (got %.2f)" % CameraRig.DIST_NORMAL)
	var rig := CameraRig.new()
	rig.zoom(100.0)
	_check(absf(rig._zoom_goal - CameraRig.ZOOM_MAX) < 0.001, "camera zoom clamped to ZOOM_MAX")
	rig.zoom(-200.0)
	_check(absf(rig._zoom_goal - CameraRig.ZOOM_MIN) < 0.001, "camera zoom clamped to ZOOM_MIN")
	rig.free()
	# Verify walkable ground stays flat around mounds (guandu, changban) and cliffs (wuzhang)
	for cid in ["guandu", "changban", "wuzhang"]:
		var c := GameData.campaign(cid)
		var m: Dictionary = c.get("map", {})
		var nav := NavMap.new()
		nav.build(m)
		var w := World.new()
		w.setup(m, cid)
		var high_n := 0
		var max_y := 0.0
		var x := nav.min_x
		while x <= nav.max_x:
			var z := nav.min_z
			while z <= nav.max_z:
				if nav.is_free(Vector2(x, z), 0.5):
					var y := w.height_at(x, z)
					if y > 0.12:
						high_n += 1
						max_y = maxf(max_y, y)
				z += 2.0
			x += 2.0
		_check(high_n == 0, "%s has 0 walkable cells > 0.12m (got %d, max=%.3f)" % [cid, high_n, max_y])
		w.free()
	# Verify bridges sit at y = 0.0 and piers sit at y = 0.0
	for cid in ["yellow_turban", "hulao_gate", "hefei", "changban", "guandu"]:
		var c := GameData.campaign(cid)
		var m: Dictionary = c.get("map", {})
		var w := World.new()
		w.setup(m, cid)
		for ch in _all_pieces(w):
			var wp := ch as WorldPiece
			if wp.piece_type in ["bridge_wood", "bridge_stone", "pier"]:
				_check(absf(wp.position.y) < 0.05, "%s %s position.y near 0 (got %.3f)" % [cid, wp.piece_type, wp.position.y])
		w.free()

func _test_mounted_attack_and_musou_speed() -> void:
	# 1. Mounted move + attack: horse never stops during L1/L2/H3 swings
	var core := BattleCore.new()
	core.setup({"campaign": "yellow_turban", "hero": "zhao_yun", "weapon": 0, "difficulty": "easy", "level": 1, "seed": 7})
	var p: Fighter = core.player
	p.position = Vector3.ZERO
	p.yaw = 0.0
	if p.mount_horse != null:
		p.mount_horse.position = Vector3(0.5, 0.0, 0.0)
	p.mount_toggle()
	_check(p.mounted, "mounted test: player mounted")
	var start_pos := p.pos2()
	var peak_spd := 0.0
	var attacked := false
	for i in 55:
		p.command(Vector3(0.0, 0.0, 1.0), false, false)
		if i == 12:
			p.press("light")
		elif i == 22:
			p.press("light")
		elif i == 32:
			p.press("heavy")
		p.tick(1.0 / 60.0)
		if p.mount_horse != null:
			p.mount_horse.tick(1.0 / 60.0, p)
		peak_spd = maxf(peak_spd, p.speed)
		if p.state == Fighter.St.MOVE:
			attacked = true
	var disp := p.pos2().distance_to(start_pos)
	_check(attacked, "mounted test: fighter entered MOVE state while galloping")
	_check(peak_spd > 8.0, "mounted test: peak speed during attack > 8.0 m/s (got %.2f)" % peak_spd)
	_check(p.speed > 8.0, "mounted test: sustained speed > 8.0 m/s (got %.2f)" % p.speed)
	_check(disp > 6.0, "mounted test: horse moved > 6.0 m while attacking (got %.2f)" % disp)
	if p.mount_horse != null:
		_check(p.mount_horse.speed > 8.0, "mounted test: mount_horse.speed > 8.0 (got %.2f)" % p.mount_horse.speed)
	core.cleanup()
	Fighter.clear_body_pool()

	# 2. Faster Musou movement across diverse heroes (including previously stationary casters/archers)
	for hid in ["zhao_yun", "huang_zhong", "dong_zhuo", "zhuge_liang"]:
		var mc := BattleCore.new()
		mc.setup({"campaign": "yellow_turban", "hero": hid, "weapon": 0, "difficulty": "easy", "level": 1, "seed": 7})
		var mp: Fighter = mc.player
		mp.position = Vector3.ZERO
		mp.yaw = 0.0
		mp.gauge = 100.0
		var mp0 := mp.pos2()
		var peak_mu := 0.0
		var stayed_mu := false
		for i in 48:
			mp.command(Vector3(0.0, 0.0, 1.0), false, true)
			if i == 0:
				mp.press("musou")
			mp.tick(1.0 / 60.0)
			if mp.in_musou():
				stayed_mu = true
				peak_mu = maxf(peak_mu, mp.speed)
		var mu_disp := mp.pos2().distance_to(mp0)
		_check(stayed_mu, "%s MU test: entered musou" % hid)
		_check(peak_mu > 8.5, "%s MU test: speed > 8.5 m/s (got %.2f, run=%.2f)" % [hid, peak_mu, mp.run_speed])
		_check(mu_disp > 5.0, "%s MU test: displacement > 5.0 m in 0.8s (got %.2f)" % [hid, mu_disp])
		mc.cleanup()
		Fighter.clear_body_pool()

	# 3. All 36 playable heroes: MU.steer == true, zero unknown FX types, Huang Zhong fires real arrows
	var fx := Fx.new()
	root.add_child(fx)
	var dir := DirAccess.open("res://data/heroes")
	var hero_n := 0
	var bad_fx := 0
	for fn in dir.get_files():
		if not fn.ends_with(".json") or fn.begins_with("officer_"):
			continue
		hero_n += 1
		var hd: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/heroes/" + fn))
		var moves: Dictionary = hd.get("moves", {})
		var mu: Dictionary = moves.get("MU", {})
		_check(bool(mu.get("steer", false)), "%s MU.steer is true" % fn)
		for mk in moves:
			for e in moves[mk].get("fx", []):
				var tname := String(e.get("type", ""))
				if not fx._types.has(tname) and not fx._presets.has(tname):
					bad_fx += 1
					push_error("UNKNOWN FX %s in %s.%s" % [tname, fn, mk])
	_check(hero_n == 36, "checked all 36 playable heroes (got %d)" % hero_n)
	_check(bad_fx == 0, "0 unknown FX types across all heroes (got %d)" % bad_fx)
	var hz := GameData.hero("huang_zhong")
	for mk in ["L1", "L5", "H1"]:
		var has_arrow := false
		for pr in hz["moves"][mk].get("projectiles", []):
			if String(pr.get("kind", "")) == "arrow":
				has_arrow = true
		_check(has_arrow, "huang_zhong %s emits real arrow projectile" % mk)
	root.remove_child(fx)
	fx.queue_free()

func _test_minimap_and_full_map() -> void:
	for cid in ["hulao_gate", "red_cliffs"]:
		var core := BattleCore.new()
		core.setup({"campaign": cid, "hero": "zhao_yun", "weapon": 0, "difficulty": "easy", "level": 1, "seed": 7})
		_check(core.nav.bounds.size.x >= 200.0 and core.nav.bounds.size.y >= 160.0, "%s nav.bounds valid (%s)" % [cid, str(core.nav.bounds)])
		var hud := Hud.new()
		var map := hud.map
		map.gather(core, core.director.hud_state() if core.director != null else {}, 0.0, core.player.pos2(), 0.2)
		_check(map.has_bounds and map.corners.size() == 4, "%s minimap has bounds" % cid)
		_check(map._map_tex != null, "%s minimap baked terrain texture" % cid)
		if map._map_tex != null:
			var img := map._map_tex.get_image()
			var lum_sum := 0.0
			var samples := 0
			var uniq := {}
			var sy := maxi(1, int(float(img.get_height()) / 24.0))
			var sx := maxi(1, int(float(img.get_width()) / 24.0))
			var y := 0
			while y < img.get_height():
				var x := 0
				while x < img.get_width():
					var c := img.get_pixel(x, y)
					lum_sum += (c.r + c.g + c.b) / 3.0
					samples += 1
					uniq["%d_%d_%d" % [int(c.r * 12), int(c.g * 12), int(c.b * 12)]] = true
					x += sx
				y += sy
			var avg := lum_sum / maxf(float(samples), 1.0)
			_check(avg > 0.15, "%s minimap terrain brightness > 0.15 (got %.3f)" % [cid, avg])
			_check(uniq.size() >= 3, "%s minimap has >= 3 distinct terrain colors (got %d)" % [cid, uniq.size()])
		_check(not hud.full_map, "%s full_map starts closed" % cid)
		hud.toggle_full_map()
		_check(hud.full_map, "%s toggle_full_map opens" % cid)
		hud.close_full_map()
		_check(not hud.full_map, "%s close_full_map closes" % cid)
		hud.free()
		core.cleanup()
		Fighter.clear_body_pool()

func _test_hp_bars_perspective_and_troops() -> void:
	# Perspective scale monotonicity & meaningful shortening at distance.
	_check(HudMarks.persp_scale(8.0) > HudMarks.persp_scale(20.0), "persp_scale(8) > persp_scale(20)")
	_check(HudMarks.persp_scale(20.0) > HudMarks.persp_scale(40.0), "persp_scale(20) > persp_scale(40)")
	_check(HudMarks.persp_scale(36.0) < HudMarks.persp_scale(9.0) * 0.45, "persp_scale(36) < 45% of persp_scale(9)")
	# Soldier HP constants exist and are positive.
	for kd in CrowdSim.K_HP.size():
		_check(float(CrowdSim.K_HP[kd]) > 0.0, "CrowdSim.K_HP[%d] > 0" % kd)
	# Real CrowdSim: zero hurt_bars before attack, only attacked soldiers shown after non-lethal hit, cleared after window.
	var sim := CrowdSim.new()
	sim.setup({"difficulty": "easy", "reserve": 16, "campaign": {"map": {"size": [120, 120]}, "soldiers": {"ally": 0, "enemy": 0, "garrisons": []}}}, null, 42)
	var spawned := sim.spawn_wave(1, Vector2(0.0, 2.0), 1, {"kind": "spear", "spread": 0.1, "order": "hold"})
	var s0 := int(sim.last_spawn[0]) if sim.last_spawn.size() > 0 else -1
	var spawned2 := sim.spawn_wave(1, Vector2(20.0, 2.0), 1, {"kind": "spear", "spread": 0.1, "order": "hold"})
	var s1 := int(sim.last_spawn[0]) if sim.last_spawn.size() > 0 else -1
	_check(spawned == 1 and spawned2 == 1 and s0 >= 0 and s1 >= 0, "spawned two test soldiers")
	if s0 >= 0 and s1 >= 0:
		sim.px[s0] = 0.0
		sim.pz[s0] = 2.0
		sim.px[s1] = 20.0
		sim.pz[s1] = 2.0
	_check(sim.hurt_bars(Vector2.ZERO).size() == 0, "untouched soldiers produce 0 hurt_bars")
	var hits := sim.apply_hit(0, Vector2.ZERO, Vector2(0.0, 1.0), {"reach": 4.0, "arc": 360.0, "dmg": 12.0, "knock": 0.5, "hit_id": 901})
	_check(hits.size() == 1, "non-lethal hit struck exactly 1 soldier (got %d)" % hits.size())
	var hb := sim.hurt_bars(Vector2.ZERO)
	_check(hb.size() == 1, "only the attacked soldier appears in hurt_bars (got %d)" % hb.size())
	if hb.size() == 1:
		var ratio := float(hb[0]["hp"])
		_check(ratio > 0.0 and ratio < 1.0, "hurt_bars hp ratio between 0 and 1 (got %.3f)" % ratio)
		_check(int(hb[0]["id"]) == s0, "hurt_bars id matches hit soldier")
	# Advance sim time past SOLDIER_BAR_WINDOW in small steps.
	for _i in 64:
		sim.step(0.05, [])
	_check(sim.hurt_bars(Vector2.ZERO).size() == 0, "hurt_bars cleared after visibility window expires")

func _all_pieces(n: Node) -> Array:
	var out: Array = []
	if n is WorldPiece:
		out.append(n)
	for ch in n.get_children():
		out.append_array(_all_pieces(ch))
	return out
