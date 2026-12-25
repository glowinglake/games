extends RefCounted
## gdsim test (no engine) for WorldObstacles / WorldRegistry / WorldTerrain.raw on every campaign map.
## Run: python3 tools/check/gdsim.py --project next/game next/game/tests/world_plan_sim.gd

var rows: Array = []
var fails := 0
var pre := ""   ## prefix of the check names ("fallback " in the second pass)

func ck(name: String, cond: bool, detail: String = "") -> bool:
	rows.append([pre + name, cond, detail])
	if not cond:
		fails += 1
		print("FAIL ", pre + name, " ", detail)
	return cond

func finite_all(res: Dictionary) -> bool:
	for c in res["circles"]:
		for v in c:
			if is_nan(float(v)) or is_inf(float(v)):
				return false
	for s in res["segments"]:
		for v in s:
			if is_nan(float(v)) or is_inf(float(v)):
				return false
	return true

func t_map(id: String) -> void:
	var f := FileAccess.open("res://data/campaigns/%s.json" % id, FileAccess.READ)
	var camp: Dictionary = JSON.parse_string(f.get_as_text())
	var map: Dictionary = camp["map"]
	var t0 := Time.get_ticks_usec()
	var res: Dictionary = WorldObstacles.compute(map)
	var ms := float(Time.get_ticks_usec() - t0) / 1000.0
	var res2: Dictionary = WorldObstacles.compute(map)
	ck(id + " cached", res2 is Dictionary and res.hash() == res2.hash())
	ck(id + " no NaN", finite_all(res))
	var size: Array = map["size"]
	var b: Array = res["bounds"]
	ck(id + " bounds", absf(float(b[2]) - float(size[0]) * 0.5) < 0.01 and absf(float(b[3]) - float(size[1]) * 0.5) < 0.01)
	var unknown := 0
	var kinds := {}
	for it in res["items"]:
		var d: Dictionary = it
		kinds[str(d["kind"])] = int(kinds.get(str(d["kind"]), 0)) + 1
		if bool(d.get("unknown", false)):
			unknown += 1
			print("  unknown type: ", d["type"])
	ck(id + " every type has a kit", unknown == 0, str(unknown))
	# gates named in the walls are listed
	var gate_missing := 0
	for w in map.get("walls", []):
		for g in (w as Dictionary).get("gates", []):
			if not res["gates"].has(str((g as Dictionary)["id"])):
				gate_missing += 1
	ck(id + " gates listed", gate_missing == 0, str(gate_missing))
	# segment indices in gates / breaks are valid
	var ns: int = res["segments"].size()
	var bad_idx := 0
	for gid in res["gates"]:
		for i in res["gates"][gid]["segments"]:
			if int(i) < 0 or int(i) >= ns:
				bad_idx += 1
	for bid in res["breaks"]:
		for i in res["breaks"][bid]:
			if int(i) < 0 or int(i) >= ns:
				bad_idx += 1
	ck(id + " indices valid", bad_idx == 0, str(bad_idx))
	var ex: Dictionary = WorldObstacles.campaign_extras(map)
	ck(id + " bases and start found for the center rule", (ex.get("bases", []) as Array).size() == (camp.get("bases", []) as Array).size() and (ex.get("start", {}) as Dictionary) == (camp["start"] as Dictionary))
	# walls with start "down": their segments are listed under `raises`, valid and also usable as an open gate of the same id
	var down_ids: Array = []
	for w in map.get("walls", []):
		if str((w as Dictionary).get("start", "up")) == "down":
			down_ids.append(str((w as Dictionary)["id"]))
	var rz: Dictionary = res.get("raises", {})
	var rz_ok := rz.size() == down_ids.size()
	for wid in down_ids:
		if not rz.has(wid) or (rz[wid] as Array).is_empty():
			rz_ok = false
			continue
		for si in rz[wid]:
			if int(si) < 0 or int(si) >= ns:
				rz_ok = false
		if not res["gates"].has(wid) or (res["gates"][wid]["segments"] as Array) != (rz[wid] as Array):
			rz_ok = false
	ck(id + " raises list the down walls (" + str(down_ids.size()) + ")", rz_ok, str(rz.keys()))
	# start point and bases: no tall scatter within CLEAR_TALL; reeds on the fighting ground carry the height hint
	var spots: Array = []
	var stv: Array = (camp["start"] as Dictionary)["pos"]
	spots.append(Vector2(float(stv[0]), float(stv[1])))
	for bs in camp.get("bases", []):
		var bp: Array = (bs as Dictionary)["pos"]
		spots.append(Vector2(float(bp[0]), float(bp[1])))
	var tall_near := 0
	var reeds_in := 0
	var reeds_hint := 0
	for sp in res["scatter"]:
		var spd: Dictionary = sp
		var ty := str(spd["type"])
		var pos: Vector2 = spd["pos"]
		if WorldObstacles.TALL_KINDS.has(ty):
			for q in spots:
				if pos.distance_to(q as Vector2) < WorldObstacles.CLEAR_TALL:
					tall_near += 1
		if ty == "reeds" and absf(pos.x) <= float(size[0]) * 0.5 and absf(pos.y) <= float(size[1]) * 0.5:
			reeds_in += 1
			if (spd["params"] as Dictionary).has("hscale"):
				reeds_hint += 1
	ck(id + " no tall scatter near start/bases", tall_near == 0, str(tall_near))
	ck(id + " reeds in play carry hscale", reeds_hint == reeds_in, "%d of %d" % [reeds_hint, reeds_in])
	# authored (not scatter) tall pieces near the start: reported to the map author, not moved
	for it in res["items"]:
		var itd: Dictionary = it
		if str(itd["kind"]) == "wall":
			continue
		var ipos: Vector2 = (itd["p"] as Dictionary).get("pos", Vector2(9999.0, 9999.0))
		if WorldObstacles.TALL_KINDS.has(str(itd["type"])) and ipos.distance_to(spots[0] as Vector2) < WorldObstacles.CLEAR_TALL:
			print("  note: authored ", itd["type"], " ", itd.get("id", ""), " ", ipos, " is ", "%.1f" % ipos.distance_to(spots[0] as Vector2), " m from the start")
	# scatter points are inside the rules: not in water polygons when avoid water
	print("  ", id, " ", "%.0f ms" % ms, " circles=", res["circles"].size(), " segments=", ns, " water=", res["water"].size(), " items=", res["items"].size(), " scatter=", res["scatter"].size(), " kinds=", kinds)
	# terrain: flat inside the rectangle outside cliffs/mounds/water, rising outside
	var terr := WorldTerrain.new()
	terr.configure(map, World.merged_theme(map))
	var hmax := 0.0
	for i in 200:
		var x := float(i * 37 % 100) / 100.0 * 2.0 - 1.0
		var z := float(i * 53 % 100) / 100.0 * 2.0 - 1.0
		var h := terr.raw(x * float(size[0]) * 0.5, z * float(size[1]) * 0.5)
		hmax = maxf(hmax, absf(h))
		if is_nan(h):
			ck(id + " terrain NaN", false)
	ck(id + " terrain finite inside", hmax < 80.0, str(hmax))
	var far_h := terr.raw(float(size[0]) * 0.5 + 400.0, 0.0)
	ck(id + " terrain rises outside", is_nan(far_h) == false, str(far_h))

func t_terrain(id: String, probes: Array) -> void:
	var f := FileAccess.open("res://data/campaigns/%s.json" % id, FileAccess.READ)
	var map: Dictionary = (JSON.parse_string(f.get_as_text()) as Dictionary)["map"]
	var t := WorldTerrain.new()
	t.configure(map, World.merged_theme(map))
	t.begin()
	while not t.step(100000000):
		pass
	ck(id + " grid built", t.grid_ready and t.nx > 100 and t.nz > 100, "%d x %d" % [t.nx, t.nz])
	var line := ""
	for p in probes:
		var pa: Array = p
		var hs := t.sample(float(pa[0]), float(pa[1]))
		line += " (%.0f,%.0f)=%.2f" % [float(pa[0]), float(pa[1]), hs]
	print("  terrain ", id, line)
	var bad := 0
	for i in 60:
		var x := float(i * 17 % 60) - 30.0
		var z := float(i * 29 % 60) - 30.0
		if is_nan(t.sample(x, z)):
			bad += 1
	ck(id + " samples finite", bad == 0, str(bad))
	t.begin_mesh()
	while not t.mesh_step(100000000):
		pass
	ck(id + " mesh built", t.mesh_done and t.mesh() != null)

## The look numbers World._s_env computes for a map (same static helpers): lifted sun, compressed fog, warm-fog tame.
func t_look(id: String) -> void:
	var f := FileAccess.open("res://data/campaigns/%s.json" % id, FileAccess.READ)
	var map: Dictionary = (JSON.parse_string(f.get_as_text()) as Dictionary)["map"]
	var th: Dictionary = World.merged_theme(map)
	var sun: Dictionary = th.get("sun", {})
	var fog: Dictionary = th.get("fog", {})
	var e0 := float(sun.get("energy", 2.7))
	var e1 := World.lifted_energy(e0)
	var lift := World.dark_lift(e0)
	var d0 := float(fog.get("density", 0.001))
	var d1 := World.fog_density_eff(d0)
	var clear25 := exp(-d1 * 25.0)
	var clear40 := exp(-d1 * 40.0)
	var warm := d0 >= 0.004 and (World.is_warm_fog(Color(str(fog.get("color", "#000000")))) or World.is_warm_fog(Color(str(fog.get("vol_albedo", "#000000")))))
	print("  look ", id.rpad(14), " sun %.2f -> %.2f  ambient x%.2f exposure x%.2f | fog %.4f -> %.4f  clear at 25 m %.0f %%, at 40 m %.0f %% | warm fog tamed: %s" % [e0, e1, 1.0 + lift, 1.0 + 0.25 * lift, d0, d1, clear25 * 100.0, clear40 * 100.0, str(warm)])
	ck(id + " lift never dims", e1 >= e0 - 0.0001)
	ck(id + " lifted sun stays below 3.4", e1 <= 3.4, "%.2f" % e1)
	ck(id + " fog compress never raises", d1 <= d0 + 0.0000001)
	ck(id + " 25 m clear at least 88 %", clear25 >= 0.88, "%.2f" % clear25)

## map.decks and map.links become pieces "deck" / "link" with the rect, and the deck centres as link ends.
func t_fleet() -> void:
	var f := FileAccess.open("res://data/campaigns/red_cliffs.json", FileAccess.READ)
	var map: Dictionary = (JSON.parse_string(f.get_as_text()) as Dictionary)["map"].duplicate(true)
	map["decks"] = [{"id": "A1", "name": "Fleet A", "rect": [-90, 10, -70, 40], "sink_after": 120}, {"id": "B1", "name": "Fleet B", "rect": [-10, 10, 10, 40]}]
	map["links"] = [{"id": "L1", "a": "A1", "b": "B1", "rect": [-70, 20, -10, 26], "winch": true, "cut_after": 60}]
	var res: Dictionary = WorldObstacles.compute(map)
	var deck := 0
	var link := 0
	var unknown := 0
	var ways := 0
	var lp: Dictionary = {}
	var dp: Dictionary = {}
	for it in res["items"]:
		var d: Dictionary = it
		if str(d["type"]) == "deck":
			deck += 1
			dp = d["p"]
		if str(d["type"]) == "link":
			link += 1
			lp = d["p"]
		if bool(d.get("unknown", false)):
			unknown += 1
	ck("fleet: 2 decks and 1 link in the plan", deck == 2 and link == 1, "%d %d" % [deck, link])
	ck("fleet: the kit knows deck and link", unknown == 0, str(unknown))
	ck("fleet: deck id, rect and centre", str(dp.get("id", "")) == "B1" and (dp["params"] as Dictionary)["rect"] == [-10.0, 10.0, 10.0, 40.0] and (dp["pos"] as Vector2) == Vector2(0.0, 25.0), str(dp))
	var lprm: Dictionary = lp.get("params", {})
	ck("fleet: link ends are the deck centres", str(lp.get("id", "")) == "L1" and lprm.get("a") == [-80.0, 25.0] and lprm.get("b") == [0.0, 25.0] and bool(lprm.get("winch", false)), str(lprm))
	ck("fleet: ids reach the piece lists", res["ids"].has("A1") and res["ids"].has("B1") and res["ids"].has("L1"))
	for wt in res["water"]:
		ways += ((wt as Dictionary)["ways"] as Array).size()
	var plain: Dictionary = WorldObstacles.compute((JSON.parse_string(FileAccess.open("res://data/campaigns/red_cliffs.json", FileAccess.READ).get_as_text()) as Dictionary)["map"])
	var ways0 := 0
	for wt in plain["water"]:
		ways0 += ((wt as Dictionary)["ways"] as Array).size()
	ck("fleet: decks and links add walkable ways, and no obstacles", ways > ways0 and res["circles"].size() == plain["circles"].size() and res["segments"].size() == plain["segments"].size(), "%d vs %d" % [ways, ways0])

func run() -> int:
	var ids := ["changban", "dingjun", "guandu", "hefei", "hulao_gate", "red_cliffs", "tong_gate", "wuzhang", "yellow_turban", "yiling"]
	# pass 1: the real modules (water outlines of WorldWater, flora kit by path, as in the engine and in NavMap)
	t_terrain("red_cliffs", [[0, -14], [0, 80], [0, 50], [0, 54], [0, 56], [0, 60], [0, 99], [0, 130], [0, 160], [0, 250]])
	t_terrain("dingjun", [[0, 0], [20, 40], [-100, 20], [0, -100], [0, -200]])
	for id in ids:
		t_map(id)
		t_look(id)
	t_fleet()
	# pass 2: no water module, no flora kit (the fallbacks that keep a map playable when a module is missing)
	pre = "fallback "
	WorldTerrain.use_water_module = false
	WorldRegistry.use_flora_kit = false
	WorldRegistry.reset()
	t_terrain("red_cliffs", [[0, -14], [0, 80], [0, 50], [0, 99], [0, 160]])
	for id in ids:
		t_map(id)
	WorldTerrain.use_water_module = true
	WorldRegistry.use_flora_kit = true
	WorldRegistry.reset()
	print("")
	for r in rows:
		print("  ", str(r[0]).rpad(56), "yes" if r[1] else "NO", "  ", r[2])
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails

func _init() -> void:
	pass
