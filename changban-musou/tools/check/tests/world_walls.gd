extends RefCounted
## gdsim test for scripts/world/kit_walls.gd (class KitWalls): pure footprint logic of two sample walls and of the landmark types.
## The expected numbers were derived by hand and cross-checked with a throw-away Python port of wall_plan/wall_footprint.
## Run: python3 tools/check/gdsim.py tools/check/tests/world_walls.gd

var rows: Array = []
var fails := 0


func ck(name: String, cond: bool, detail: String = "") -> bool:
	rows.append([name, cond, detail])
	if not cond:
		fails += 1
		print("FAIL ", name, " ", detail)
	return cond


func finite_all(fp: Dictionary) -> bool:
	for s in fp["segments"]:
		for v in s:
			if is_nan(float(v)) or is_inf(float(v)):
				return false
	for c in fp["circles"]:
		for v in c:
			if is_nan(float(v)) or is_inf(float(v)):
				return false
	for wy in fp["ways"]:
		for v in wy:
			if is_nan(float(v)) or is_inf(float(v)):
				return false
	return true


func t_wall_gate_breach() -> void:
	# the example of docs/MAP_KIT.md: 120 m rammed wall, great gate in the middle, a breach 0.2..0.27, watch towers every 36 m
	var w := {"path": [[-60, 50], [60, 50]], "style": "rammed", "height": 7, "thick": 3,
		"towers": {"every": 36, "kind": "watch"},
		"gates": [{"id": "gate_n", "at": 0.5, "kind": "great", "open": false}], "broken": [[0.2, 0.27]]}
	var fp: Dictionary = KitWalls.wall_footprint(w)
	var segs: Array = fp["segments"]
	ck("w1 no NaN", finite_all(fp))
	# 3 wall runs (0..24, 32.4..47.9, 72.1..120) + gate (2 sides x 3 bands + 2 leaves) + 4 watch towers x 4 legs
	ck("w1 segment count 27", segs.size() == 27, str(segs.size()))
	ck("w1 two rubble circles at the breach", fp["circles"].size() == 2, str(fp["circles"].size()))
	var gates: Dictionary = fp["gates"]
	ck("w1 gate listed", gates.has("gate_n"))
	var leaves: Array = gates["gate_n"]
	ck("w1 gate has two leaf segments", leaves.size() == 2, str(leaves))
	var leaf_ok := true
	for i in leaves:
		var s: Array = segs[int(i)]
		# a closed leaf crosses the passage: it is parallel to the wall (same z = 50 - 1.4 outwards...) and half the passage long
		leaf_ok = leaf_ok and absf(float(s[1]) - float(s[3])) < 1e-4 and absf(float(s[2]) - float(s[0])) > 4.0
	ck("w1 leaves are across the passage", leaf_ok)
	var wall_first: Array = segs[0]
	ck("w1 first wall segment starts at the path start", absf(float(wall_first[0]) + 60.0) < 0.1 and absf(float(wall_first[1]) - 50.0) < 0.1, str(wall_first))
	ck("w1 half thickness 1.5", absf(float(wall_first[4]) - 1.5) < 1e-4)
	var total_len := 0.0
	for k in 3:
		var s2: Array = segs[k]
		total_len += Vector2(float(s2[0]), float(s2[1])).distance_to(Vector2(float(s2[2]), float(s2[3])))
	# 24 + 15.5 + 47.9 (the cut ends are trimmed by 0.001 m)
	ck("w1 wall length without gate and breach", absf(total_len - 87.4) < 0.1, str(total_len))


func t_wall_corner_open() -> void:
	# brick wall with a corner, an open town gate, corner towers; the wall id gives one default breakable section
	var w := {"id": "w2", "path": [[0, 0], [50, 0], [50, 50]], "style": "brick",
		"gates": [{"id": "g2", "at": 0.25, "kind": "town", "open": true}], "towers": {"every": 40, "kind": "corner"}}
	var fp: Dictionary = KitWalls.wall_footprint(w)
	var segs: Array = fp["segments"]
	ck("w2 no NaN", finite_all(fp))
	# 6 wall pieces (two runs are split by the section 45..55) + 4 gate side bands (no leaves: the gate is open) + 4 corner towers x 3 bands
	ck("w2 segment count 22", segs.size() == 22, str(segs.size()))
	var gates: Dictionary = fp["gates"]
	ck("w2 open gate is listed with no leaves", gates.has("g2") and gates["g2"].size() == 0)
	var brk: Dictionary = fp["breaks"]
	ck("w2 default breakable section", brk.has("w2") and brk["w2"].size() == 2, str(brk.get("w2", [])))
	var plan: Dictionary = KitWalls.wall_plan(w)
	ck("w2 four corner towers", plan["towers"].size() == 4, str(plan["towers"].size()))
	ck("w2 brick thickness 3.2", absf(float(plan["t"]) - 3.2) < 1e-4)


func t_landmarks() -> void:
	var tp: PackedStringArray = KitWalls.types()
	ck("types", tp.size() == 6 and "gate_tower" in tp and "bridge_wood" in tp)
	var p := {"id": "gt", "type": "gate_tower", "pos": Vector2(10, 20), "yaw": 0.0, "scale": 1.0, "params": {"kind": "great"}, "seed": 1, "team": 1}
	var fp: Dictionary = KitWalls.footprint("gate_tower", p)
	ck("gate_tower no NaN", finite_all(fp))
	ck("gate_tower leaves in gates", fp["gates"].has("gt") and fp["gates"]["gt"].size() == 2)
	ck("gate_tower breakable", fp["breaks"].has("gt"))
	var p2 := {"id": "gt2", "type": "gate_tower", "pos": Vector2(0, 0), "yaw": 1.2, "scale": 1.0, "params": {"kind": "small", "open": true}, "seed": 1, "team": 0}
	var fp2: Dictionary = KitWalls.footprint("gate_tower", p2)
	ck("open gate_tower has no leaves", fp2["gates"]["gt2"].size() == 0 and finite_all(fp2))
	for t in ["watchtower", "corner_tower", "beacon"]:
		var fp3: Dictionary = KitWalls.footprint(t, {"id": "t_" + t, "pos": Vector2(-5, 7), "yaw": 0.7, "scale": 1.0, "params": {}})
		ck(t + " footprint", fp3["segments"].size() >= 3 and finite_all(fp3), str(fp3["segments"].size()))
	var fb: Dictionary = KitWalls.footprint("bridge_stone", {"id": "br", "pos": Vector2(0, 0), "yaw": 0.0, "scale": 1.0, "params": {"length": 30.0}})
	ck("bridge_stone ways", fb["ways"].size() == 1 and fb["segments"].size() == 2 and finite_all(fb))
	var way: Array = fb["ways"][0]
	ck("bridge way spans the length", absf(Vector2(float(way[0]), float(way[1])).distance_to(Vector2(float(way[2]), float(way[3]))) - 31.2) < 0.01)
	var fb2: Dictionary = KitWalls.footprint("bridge_wood", {"id": "bw", "pos": Vector2(3, 3), "yaw": 2.0, "scale": 1.0, "params": {}})
	ck("bridge_wood ways", fb2["ways"].size() == 1 and finite_all(fb2))


func t_raise() -> void:
	# a sand wall that grows out of the ground: same footprint, every segment listed in "raise", no rubble circles
	var base := {"path": [[0, 0], [30, 0], [30, 20]], "style": "stone", "height": 5,
		"gates": [{"id": "gd", "at": 0.3, "kind": "small", "open": false}], "broken": [[0.55, 0.75]]}
	var up: Dictionary = KitWalls.wall_footprint(base)
	var wd := base.duplicate(true)
	wd["start"] = "down"
	var dn: Dictionary = KitWalls.wall_footprint(wd)
	ck("raise: empty for a normal wall", up.has("raise") and up["raise"].size() == 0)
	ck("raise: lists every segment of a start-down wall", dn["raise"].size() == dn["segments"].size() and dn["segments"].size() > 0, str(dn["raise"].size()) + " of " + str(dn["segments"].size()))
	ck("raise: same segments as the normal wall", dn["segments"].size() == up["segments"].size(), str(dn["segments"].size()) + " vs " + str(up["segments"].size()))
	ck("raise: no rubble circles while down", dn["circles"].size() == 0 and up["circles"].size() == 2, str(dn["circles"].size()) + "/" + str(up["circles"].size()))
	ck("raise: gate leaves still listed", dn["gates"].has("gd") and dn["gates"]["gd"].size() == 2)
	var ok := true
	for i in dn["raise"]:
		ok = ok and int(i) >= 0 and int(i) < dn["segments"].size()
	ck("raise: indices in range", ok and finite_all(dn))
	var plain: Dictionary = KitWalls.wall_footprint({"path": [[0, 0], [10, 0]], "style": "fence"})
	ck("raise: empty key exists on every wall", plain.has("raise") and plain["raise"].size() == 0)


func run() -> int:
	t_wall_gate_breach()
	t_raise()
	t_wall_corner_open()
	t_landmarks()
	print("")
	for r in rows:
		print("  ", str(r[0]).rpad(48), "yes" if r[1] else "NO", "  ", r[2])
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails


func _init() -> void:
	pass
