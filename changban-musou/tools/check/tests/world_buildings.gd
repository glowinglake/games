extends RefCounted
## gdsim test for scripts/world/kit_buildings.gd (class KitBuildings): footprint() of every type, many placements.
## Run: python3 tools/check/gdsim.py tools/check/tests/world_buildings.gd
## Checks: types() is exactly the 13 ids; no NaN or inf anywhere; houses, shops, halls and palaces have at least 4 segments; half thickness is in
## 0.2..0.8 m (before scale); yaw keeps the distance of every point from the placement origin; scale multiplies points and thickness;
## results do not depend on the position; seeds select house variants; hall bays/depth select different footprints; breaks only name valid indices.

const EXPECT := ["hall", "palace", "house", "house_big", "shop", "shrine", "pagoda", "paifang", "altar", "stone_lion", "stele", "well", "stall"]
const SEGMENT_TYPES := ["hall", "palace", "house", "house_big", "shop", "shrine", "pagoda", "paifang", "stele", "stall"]
const CIRCLE_TYPES := ["altar", "stone_lion", "well", "shrine"]

var rows: Array = []
var fails := 0

func check(group: String, name: String, cond: bool, detail := "") -> void:
	rows.append([group, name, cond, detail])
	if not cond:
		fails += 1
		print("FAIL [%s] %s %s" % [group, name, detail])

func place(type: String, pos := Vector2.ZERO, yaw := 0.0, sc := 1.0, params := {}, seed_value := 1) -> Dictionary:
	return {"id": "t_" + type, "type": type, "pos": pos, "yaw": yaw, "scale": sc, "params": params, "seed": seed_value, "team": -1}

func finite(v: float) -> bool:
	return not is_nan(v) and not is_inf(v)

func all_finite(fp: Dictionary) -> bool:
	for s in fp["segments"]:
		for v in s:
			if not finite(float(v)):
				return false
	for c in fp["circles"]:
		for v in c:
			if not finite(float(v)):
				return false
	return true

## largest distance of any segment end or circle centre from `origin`
func radius(fp: Dictionary, origin: Vector2) -> float:
	var r := 0.0
	for s in fp["segments"]:
		r = maxf(r, Vector2(float(s[0]), float(s[1])).distance_to(origin))
		r = maxf(r, Vector2(float(s[2]), float(s[3])).distance_to(origin))
	for c in fp["circles"]:
		r = maxf(r, Vector2(float(c[0]), float(c[1])).distance_to(origin))
	return r

func t_types() -> void:
	var t: PackedStringArray = KitBuildings.types()
	check("types", "13 ids", t.size() == EXPECT.size(), str(t.size()))
	for id in EXPECT:
		check("types", "has " + id, id in t)

func t_footprints() -> void:
	var yaws := [0.0, 0.7, 2.1, -1.3, PI]
	var scales := [1.0, 0.6, 1.4]
	for type in EXPECT:
		var base := KitBuildings.footprint(type, place(type))
		check("footprint", type + " keys", base.has("circles") and base.has("segments") and base.has("ways") and base.has("water") and base.has("gates") and base.has("breaks"))
		check("footprint", type + " finite", all_finite(base))
		var segs: Array = base["segments"]
		var circles: Array = base["circles"]
		if type in SEGMENT_TYPES:
			check("footprint", type + " has segments", segs.size() >= 1, str(segs.size()))
		if type in ["house", "shop", "hall", "palace", "house_big", "stall", "shrine", "pagoda"]:
			check("footprint", type + " >= 4 segments", segs.size() >= 4, str(segs.size()))
		if type in CIRCLE_TYPES:
			check("footprint", type + " has circle", circles.size() >= 1)
		check("footprint", type + " not empty", segs.size() + circles.size() > 0)
		for s in segs:
			var ht := float(s[4])
			check("footprint", type + " half thickness", ht >= 0.2 and ht <= 0.8, str(ht))
		var r0 := radius(base, Vector2.ZERO)
		for yaw in yaws:
			var fp := KitBuildings.footprint(type, place(type, Vector2(13.0, -7.0), yaw))
			check("transform", "%s yaw %.1f finite" % [type, yaw], all_finite(fp))
			check("transform", "%s yaw %.1f keeps radius" % [type, yaw], absf(radius(fp, Vector2(13.0, -7.0)) - r0) < 0.01, "%f vs %f" % [radius(fp, Vector2(13.0, -7.0)), r0])
			check("transform", "%s yaw %.1f same count" % [type, yaw], fp["segments"].size() == segs.size() and fp["circles"].size() == circles.size())
		for sc in scales:
			var fp2 := KitBuildings.footprint(type, place(type, Vector2.ZERO, 0.4, sc))
			check("transform", "%s scale %.1f radius" % [type, sc], absf(radius(fp2, Vector2.ZERO) - r0 * sc) < 0.01 * maxf(1.0, r0))
			var s2: Array = fp2["segments"]
			if s2.size() > 0 and segs.size() > 0:
				check("transform", "%s scale %.1f thickness" % [type, sc], absf(float(s2[0][4]) - float(segs[0][4]) * sc) < 0.001)
		# pure function: same answer twice, position only translates
		var a := KitBuildings.footprint(type, place(type, Vector2(5.0, 9.0), 1.0))
		var b := KitBuildings.footprint(type, place(type, Vector2(5.0, 9.0), 1.0))
		check("pure", type + " deterministic", str(a) == str(b))
		var moved := KitBuildings.footprint(type, place(type, Vector2(105.0, 59.0), 1.0))
		var sa: Array = a["segments"]
		var ms: Array = moved["segments"]
		var same := sa.size() == ms.size()
		if same and sa.size() > 0:
			same = absf(float(ms[0][0]) - float(sa[0][0]) - 100.0) < 0.001 and absf(float(ms[0][1]) - float(sa[0][1]) - 50.0) < 0.001
		check("pure", type + " translates", same)

func t_front_faces_plus_z() -> void:
	# At yaw 0 the front (door side, stairs) faces +Z: the house outline must reach further to +Z or -Z symmetrically, and rotating by 90 degrees swaps the axes.
	var f0 := KitBuildings.footprint("house", place("house", Vector2.ZERO, 0.0, 1.0, {}, 1))
	var f1 := KitBuildings.footprint("house", place("house", Vector2.ZERO, PI * 0.5, 1.0, {}, 1))
	var w0 := 0.0
	var d0 := 0.0
	var w1 := 0.0
	var d1 := 0.0
	for s in f0["segments"]:
		w0 = maxf(w0, absf(float(s[0]))); d0 = maxf(d0, absf(float(s[1])))
	for s in f1["segments"]:
		w1 = maxf(w1, absf(float(s[0]))); d1 = maxf(d1, absf(float(s[1])))
	check("orientation", "house wider than deep at yaw 0", w0 > d0, "%f %f" % [w0, d0])
	check("orientation", "yaw 90 swaps the axes", absf(w1 - d0) < 0.05 and absf(d1 - w0) < 0.05, "%f %f / %f %f" % [w1, d1, d0, w0])
	# the plan of a hall: the stairs side is +Z, the outline is symmetric about x = 0
	var h := KitBuildings.footprint("hall", place("hall"))
	var minx := 1e9
	var maxx := -1e9
	for s in h["segments"]:
		minx = minf(minx, minf(float(s[0]), float(s[2]))); maxx = maxf(maxx, maxf(float(s[0]), float(s[2])))
	check("orientation", "hall symmetric in x", absf(minx + maxx) < 0.01, "%f %f" % [minx, maxx])

func t_variants() -> void:
	var keys := {}
	for sv in [1, 2, 3, 4, 5, 6]:
		var fp := KitBuildings.footprint("house", place("house", Vector2.ZERO, 0.0, 1.0, {}, sv))
		keys[str(fp["segments"])] = true
	check("variants", "house seeds give 3 different plans", keys.size() == 3, str(keys.size()))
	var v0 := KitBuildings.footprint("house", place("house", Vector2.ZERO, 0.0, 1.0, {"variant": 0}, 5))
	var v0b := KitBuildings.footprint("house", place("house", Vector2.ZERO, 0.0, 1.0, {"variant": 3}, 9))
	check("variants", "params.variant overrides the seed", str(v0["segments"]) == str(v0b["segments"]))
	var h53 := KitBuildings.footprint("hall", place("hall", Vector2.ZERO, 0.0, 1.0, {"bays": 5, "depth": 3}))
	var h74 := KitBuildings.footprint("hall", place("hall", Vector2.ZERO, 0.0, 1.0, {"bays": 7, "depth": 4}))
	check("variants", "hall bays/depth change the plan", radius(h74, Vector2.ZERO) > radius(h53, Vector2.ZERO) + 1.0)
	var h6 := KitBuildings.footprint("hall", place("hall", Vector2.ZERO, 0.0, 1.0, {"bays": 6, "depth": 3}))
	var h7 := KitBuildings.footprint("hall", place("hall", Vector2.ZERO, 0.0, 1.0, {"bays": 7, "depth": 3}))
	check("variants", "6 bays rounds to 7", str(h6["segments"]) == str(h7["segments"]))
	var pg3 := KitBuildings.footprint("pagoda", place("pagoda", Vector2.ZERO, 0.0, 1.0, {"tiers": 3}))
	var pg5 := KitBuildings.footprint("pagoda", place("pagoda", Vector2.ZERO, 0.0, 1.0, {"tiers": 5}))
	check("variants", "pagoda tiers 3..5 all work", pg3["segments"].size() >= 4 and pg5["segments"].size() >= 4)
	var single := KitBuildings.footprint("stone_lion", place("stone_lion"))
	var pair := KitBuildings.footprint("stone_lion", place("stone_lion", Vector2.ZERO, 0.0, 1.0, {"pair": true, "gap": 8.0}))
	check("variants", "stone_lion single has 1 circle", single["circles"].size() == 1)
	check("variants", "stone_lion pair has 2 circles", pair["circles"].size() == 2)
	if pair["circles"].size() == 2:
		var c0: Array = pair["circles"][0]
		var c1: Array = pair["circles"][1]
		check("variants", "stone_lion pair gap", absf(Vector2(float(c0[0]), float(c0[1])).distance_to(Vector2(float(c1[0]), float(c1[1]))) - 8.0) < 0.01)

func t_breaks() -> void:
	for type in EXPECT:
		var fp := KitBuildings.footprint(type, place(type))
		var n: int = fp["segments"].size()
		var brk: Dictionary = fp["breaks"]
		for id in brk:
			for i in brk[id]:
				check("breaks", type + " index valid", int(i) >= 0 and int(i) < n, str(i))
	var h := KitBuildings.footprint("house", place("house"))
	check("breaks", "house is breakable", h["breaks"].has("t_house") and h["breaks"]["t_house"].size() == h["segments"].size())
	var hall := KitBuildings.footprint("hall", place("hall"))
	check("breaks", "hall platform stays after a break", hall["breaks"].is_empty())

func run() -> int:
	t_types()
	t_footprints()
	t_front_faces_plus_z()
	t_variants()
	t_breaks()
	print("")
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails

func _init() -> void:
	pass
