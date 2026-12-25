extends RefCounted
## Logic test of WorldFx, WorldWeather, WorldWater and WorldBanners in the Python GDScript simulator (tools/check/gdsim.py).
## Run:  python3 tools/check/gdsim.py tools/world/weather_tests/run_sim.py     (Python only, never starts Godot)
## The simulator has stubs for the engine, so it proves the script logic (counts, budgets, fading, geometry), not the look.

var fails := 0

func check(ok: bool, what: String) -> void:
	if not ok:
		fails += 1
		print("FAIL: ", what)
	else:
		print("ok:   ", what)

func make_ctx(map: Dictionary, theme: Dictionary) -> WorldCtx:
	var ctx := WorldCtx.new()
	ctx.map = map
	ctx.theme = theme
	ctx.half = Vector2(110, 85)
	return ctx

func lights_on(fx: WorldFx) -> int:
	var c := 0
	for n in fx.get_tree().get_nodes_in_group(WorldFx.GROUP):
		var fb := n as WorldFx.FireBase
		if fb != null and fb.light != null and fb.light.visible:
			c += 1
	return c

func test_fx(root: Node3D, sim: Variant) -> void:
	var ctx := make_ctx({"theme": "plains", "legacy": "changban", "fires": [[10.0, 5.0], {"pos": [-20.0, 8.0], "radius": 3.0, "kind": "burn"}, {"pos": [5.0, 30.0], "kind": "torch"}], "weather": "clear"},
		{"mist": 0.055, "fog": {"color": "#5c6b94"}, "sun": {"energy": 2.7}})
	var fx := WorldFx.new()
	root.add_child(fx)
	ctx.fx = fx
	var steps := fx.build_steps(ctx)
	for s in steps:
		s.call()
	check(fx.fire_count() == 3, "3 map fires burn after build (camp, burn, torch), got %d" % fx.fire_count())
	var holder := Node3D.new()
	root.add_child(holder)
	var handles: Array[Node3D] = []
	for i in 30:
		handles.append(fx.fire_at(holder, Vector3(i * 4.0, 1.0, 0.0), 1.0 + (i % 4)))
	check(fx.fire_count() == 33, "33 fires after 30 fire_at, got %d" % fx.fire_count())
	sim.run(1.2)
	check(lights_on(fx) <= WorldFx.MAX_LIGHTS, "at most 16 lights on with 33 fires, got %d" % lights_on(fx))
	check(lights_on(fx) >= 10, "the budget is used (at least 10 lights on), got %d" % lights_on(fx))
	# free fires: nothing stays behind
	for h in handles:
		h.queue_free()
	sim.run(0.2)
	check(fx.fire_count() == 3, "3 fires after freeing the handles, got %d" % fx.fire_count())
	# graceful stop
	var h2 := fx.fire_at(holder, Vector3(0, 1, 0), 2.0) as WorldFx.FireHandle
	sim.run(0.8)
	h2.stop()
	check(fx.fire_count() == 3, "a stopping fire is not counted any more, got %d" % fx.fire_count())
	sim.run(1.8)
	check(not is_instance_valid(h2) or h2.is_queued_for_deletion(), "a stopped fire frees itself after 1.5 s")
	# fire areas: 12 full areas, more fires become cheap cells; grow, stop, free
	for i in 16:
		fx.start_fire(Vector2(-60.0 + i * 8.0, 60.0), 4.0)
	var areas := 0
	for ch in fx.get_children():
		if ch is WorldFx.AreaFire:
			areas += 1
	check(areas == 12, "12 full fire areas at most, got %d" % areas)
	check(fx.fire_count() == 3 + 16, "16 fires burn (12 areas + 4 cells), got %d" % (fx.fire_count() - 3))
	fx.start_fire(Vector2(-60.0 + 15 * 8.0, 60.0), 9.0)
	check(fx.fire_count() == 3 + 16, "a second start_fire at the same place does not add a fire")
	sim.run(4.0)
	var area: WorldFx.AreaFire = null
	for ch2 in fx.get_children():
		if ch2 is WorldFx.AreaFire:
			area = ch2 as WorldFx.AreaFire
	check(area != null and area.age > 3.9, "area fire is growing (age %f)" % (area.age if area != null else -1.0))
	var planes := 0
	for n in fx.get_tree().get_nodes_in_group(WorldFx.GROUP):
		for pch in n.get_children():
			if pch.name == "Plume":
				planes += 1
	check(planes <= WorldFx.MAX_PLUMES and planes >= 1, "smoke columns: at least 1 and at most 6, got %d" % planes)
	fx.stop_fire(Vector2(0, 0), 1000.0)
	check(fx.fire_count() == 3, "stop_fire stops every area and cell, got %d" % fx.fire_count())
	sim.run(4.4)
	check(fx.get_tree().get_nodes_in_group(WorldFx.GROUP).size() == 3, "areas are freed 4 s after stop_fire, group has %d" % fx.get_tree().get_nodes_in_group(WorldFx.GROUP).size())
	# reed field: many cells with ash and ids
	for i in 30:
		fx.start_fire(Vector2(60.0 + (i % 6) * 5.0, -40.0 + (i / 6) * 5.0), 3.5, {"id": "cell_%d" % i, "ash": true, "time": 6.0, "kind": "field"})
	check(fx.fire_count() == 3 + 30, "30 field cells burn, got %d" % (fx.fire_count() - 3))
	var lights_before := lights_on(fx)
	sim.run(2.0)
	check(lights_on(fx) == lights_before, "cells use no lights")
	fx.stop_fire_id("cell_3")
	check(fx.fire_count() == 3 + 29, "stop_fire_id stops one cell, got %d" % (fx.fire_count() - 3))
	sim.run(7.0)
	check(fx.fire_count() == 3, "with ash and time 6 s the cells stop by themselves (3 map fires left), got %d" % fx.fire_count())
	sim.run(5.0)
	check(fx._patches.size() == 30, "30 ash patches stay, got %d" % fx._patches.size())
	fx.stop_fire(Vector2(60, -40), 100.0)
	check(fx._patches.size() == 30, "stop_fire keeps the ash")
	# an area with ash leaves a patch
	fx.start_fire(Vector2(-90.0, -60.0), 5.0, {"id": "burn_1", "ash": true})
	sim.run(1.0)
	fx.stop_fire_id("burn_1")
	sim.run(4.5)
	check(fx._patches.size() == 31, "a fire area with ash leaves a patch, got %d" % fx._patches.size())
	var srcs := fx.fire_sources()
	check(srcs.size() == 3, "fire_sources lists the 3 burning map fires, got %d" % srcs.size())
	# smoke and glow
	var sm := fx.smoke_at(holder, Vector3(0, 3, 0), 4.0)
	var du := fx.smoke_at(holder, Vector3(0, 3, 0), 6.0, "dust")
	check(sm != null and du != null, "smoke_at returns handles")
	var g := fx.glow_points([Vector3(1, 2, 3), Vector2(4, 5), [6.0, 7.0, 8.0], [9.0, 10.0]], Color(1, 0.5, 0.2), 0.8)
	check(g is MultiMeshInstance3D and (g as MultiMeshInstance3D).multimesh.instance_count == 4, "glow_points: one MultiMesh with 4 sprites")
	sim.run(0.5)

func test_weather(root: Node3D, sim: Variant) -> void:
	var early := WorldWeather.new()
	root.add_child(early)
	sim.run(0.2)
	early.set_weather("rain", true)
	early.rebase()
	sim.run(0.2)
	check(true, "WorldWeather runs frames, set_weather and rebase before setup() without errors")
	early.queue_free()
	var ctx := make_ctx({"weather": "rain"}, {"sun": {"energy": 2.7}, "ground": {"wet": 0.1}})
	var env := Environment.new()
	env.fog_density = 0.001
	env.volumetric_fog_density = 0.0016
	env.ambient_light_energy = 1.0
	env.background_energy_multiplier = 0.7
	var sun := DirectionalLight3D.new()
	sun.light_energy = 2.7
	root.add_child(sun)
	var wx := WorldWeather.new()
	root.add_child(wx)
	wx.setup(ctx, env, sun)
	check(wx.kind == "rain", "map weather rain is on at setup")
	wx.follow(Vector3(5, 5, 5))
	sim.run(0.1)
	check(absf(sun.light_energy - 2.7 * 0.55) < 0.02, "instant rain: sun energy x0.55, got %f" % sun.light_energy)
	check(absf(env.fog_density - 0.0018) < 0.00005, "instant rain: fog density x1.8, got %f" % env.fog_density)
	wx.set_weather("snow")
	sim.run(3.0)
	check(wx.kind == "snow", "kind is snow")
	var mid := sun.light_energy
	check(mid > 2.7 * 0.55 and mid < 2.7, "after 3 s of the cross-fade the sun is between rain and snow light (%f)" % mid)
	sim.run(4.0)
	check(absf(sun.light_energy - 2.7 * 0.8) < 0.03, "after 7 s: snow light x0.8, got %f" % sun.light_energy)
	wx.set_weather("clear")
	sim.run(6.5)
	check(absf(sun.light_energy - 2.7) < 0.02, "clear again: sun back to 2.7, got %f" % sun.light_energy)
	check(absf(env.fog_density - 0.001) < 0.00001, "clear again: fog back to 0.001")
	wx.set_weather("leaves", true)
	wx.set_weather("ash", true)
	wx.set_weather("embers", true)
	wx.set_weather("fog", true)
	check(absf(env.fog_density - 0.003) < 0.0001, "fog x3, got %f" % env.fog_density)
	wx.set_weather("bogus", true)
	check(wx.kind == "clear", "unknown kind means clear")

func test_water(root: Node3D, sim: Variant) -> void:
	var ctx := make_ctx({"theme": "river_night", "water": [
		{"kind": "river", "path": [[-150, 20], [0, 30], [150, 10]], "width": 26, "flow": [1, 0]},
		{"kind": "lake", "poly": [[0, -40], [30, -40], [30, -10], [0, -10]], "color": "#112233"},
		{"kind": "marsh", "poly": [[-60, -60], [-40, -60], [-40, -40], [-60, -40]]}],
		"terrain": [{"type": "sea", "side": "s", "depth": 8}]}, {})
	var ww := WorldWater.new()
	root.add_child(ww)
	var steps := ww.build_steps(ctx)
	check(steps.size() == 1 + 4, "water steps: init + river, lake, marsh, sea from terrain, got %d" % steps.size())
	for s in steps:
		s.call()
	check(ww.get_child_count() == 4, "4 water meshes, got %d" % ww.get_child_count())
	check(ww.is_water(0.0, 30.0), "river centre is water")
	check(ww.is_water(15.0, -25.0), "lake is water")
	check(not ww.is_water(80.0, -60.0), "dry land is not water")
	check(ww.is_water(0.0, 120.0), "the sea beyond the south edge is water")
	check(ww.is_deep(0.0, 30.0), "river is deep")
	check(not ww.is_deep(-50.0, -50.0), "marsh is shallow")
	check(absf(ww.level() - -0.35) < 0.0001, "default level -0.35")
	sim.run(0.5)

func test_water_straight(root: Node3D, sim: Variant) -> void:
	var tri := WorldWater.triangulate(PackedVector2Array([Vector2(0, 0), Vector2(5, 0), Vector2(10, 0), Vector2(10, 10), Vector2(0, 10)]))
	var area := 0.0
	var pts := PackedVector2Array([Vector2(0, 0), Vector2(5, 0), Vector2(10, 0), Vector2(10, 10), Vector2(0, 10)])
	for i in range(0, tri.size(), 3):
		area += absf((pts[tri[i + 1]] - pts[tri[i]]).cross(pts[tri[i + 2]] - pts[tri[i]])) * 0.5
	check(absf(area - 100.0) < 0.001, "triangulate: a square with a collinear point covers its area 100, got %f" % area)
	var l_shape := PackedVector2Array([Vector2(0, 0), Vector2(10, 0), Vector2(10, 4), Vector2(4, 4), Vector2(4, 10), Vector2(0, 10)])
	var t2 := WorldWater.triangulate(l_shape)
	var a2 := 0.0
	for i in range(0, t2.size(), 3):
		a2 += absf((l_shape[t2[i + 1]] - l_shape[t2[i]]).cross(l_shape[t2[i + 2]] - l_shape[t2[i]])) * 0.5
	check(absf(a2 - 64.0) < 0.001, "triangulate: an L shape covers its area 64, got %f" % a2)
	var ctx := make_ctx({"water": [{"kind": "river", "path": [[-150, 0], [150, 0]], "width": 20}, {"kind": "lake", "poly": [[0, 40], [10, 40], [20, 40], [20, 60], [0, 60]]}]}, {})
	var ww := WorldWater.new()
	root.add_child(ww)
	for st in ww.build_steps(ctx):
		st.call()
	check(ww.get_child_count() == 2, "a straight river and a lake with a collinear point both build")
	check(ww.is_water(0.0, 3.0) and not ww.is_water(0.0, 30.0) and ww.is_water(10.0, 50.0), "is_water on a straight river and the lake")
	sim.run(0.6)

func test_banners(root: Node3D, sim: Variant) -> void:
	var ctx := make_ctx({"legacy": "changban"}, {})
	var bn := WorldBanners.new()
	root.add_child(bn)
	var steps := bn.build_steps(ctx)
	for s in steps:
		s.call()
	check(bn.get_child_count() == 64, "32 standards = 64 nodes (pole + cloth), got %d" % bn.get_child_count())
	var bn2 := WorldBanners.new()
	root.add_child(bn2)
	var ctx2 := make_ctx({}, {})
	check(bn2.build_steps(ctx2).is_empty(), "other maps get no automatic standards")
	bn2.set_bases([
		{"id": "a", "pos": [10, 10], "radius": 9, "owner": "enemy"},
		{"id": "b", "pos": [-30, 0], "radius": 6, "owner": "player", "style": "camp"},
		{"id": "c", "pos": [0, -40], "radius": 8, "owner": -1}], ctx2)
	check(bn2.get_child_count() == 3, "3 bases, got %d" % bn2.get_child_count())
	bn2.set_base_owner("a", 0)
	bn2.set_base_contested("a", true)
	sim.run(1.5)
	bn2.set_base_owner("a", 1)
	sim.run(1.5)
	check(WorldBanners.team_of("enemy") == 1 and WorldBanners.team_of("player") == 0 and WorldBanners.team_of(-1) == -1 and WorldBanners.team_of(1) == 1, "team_of")

func test_geometry(_root: Node3D, _sim: Variant) -> void:
	var water: Array = [
		{"kind": "river", "path": [[-150, 20], [0, 30], [150, 10]], "width": 26, "ways": [[-5.0, 20.0, 5.0, 30.0, 2.0]]},
		{"kind": "lake", "poly": [[0, 0], [20, 0], [20, 15], [0, 15]]},
		{"kind": "marsh", "poly": [[-40, -40], [-20, -40], [-20, -20], [-40, -20]]},
		{"kind": "sea", "side": "s"},
		{"kind": "river"},
	]
	var polys := WorldWater.polygons(water, Vector2(220, 170))
	check(polys.size() == 4, "polygons: 4 outlines (a river without a path is left out)")
	check(bool((polys[2] as Dictionary)["shallow"]) and not bool((polys[1] as Dictionary)["shallow"]), "marsh is shallow by default, lake is not")
	var r: Array = (polys[3] as Dictionary)["rect"]
	check(absf(float(r[1]) - 85.0) < 0.01 and float(r[3]) > 800.0, "sea south starts at the edge z = 85 and reaches out")
	var pv := PackedVector2Array()
	for q in (polys[0] as Dictionary)["poly"] as Array:
		pv.append(Vector2(float((q as Array)[0]), float((q as Array)[1])))
	check(Geometry2D.is_point_in_polygon(Vector2(0, 30), pv) and Geometry2D.is_point_in_polygon(Vector2(-100, 24), pv), "river outline contains its centre line")
	check(not Geometry2D.is_point_in_polygon(Vector2(0, 50), pv), "a point 20 m from the centre (half width 13) is outside")
	var sp := WorldWater.smooth_path([[-150, 20], [0, 30], [150, 10]], 2.0)
	check(sp[0].is_equal_approx(Vector2(-150, 20)) and sp[sp.size() - 1].is_equal_approx(Vector2(150, 10)), "smoothed path keeps its end points")
	check(WorldWater.shore_factor(polys, 0.0, 30.0, 3.0) == 1.0, "shore factor inside = 1")
	check(WorldWater.shore_factor(polys, -200.0, -120.0, 3.0) == 0.0, "shore factor far away = 0")
	var edge := WorldWater.shore_factor(polys, 10.0, -1.5, 3.0)
	check(edge > 0.0 and edge < 1.0, "shore factor 1.5 m outside the lake is between 0 and 1")
	var o := WorldWater.river_outline([[0, 0], [100, 0]], 10.0, 2.0)
	var hw: PackedFloat32Array = o["hw"]
	var off: PackedFloat32Array = o["off"]
	var ek: PackedFloat32Array = o["endk"]
	check(absf(hw[5] - 5.0) < 0.001 and absf(off[5] - 7.0) < 0.001, "straight river: half width 5, mesh half width 7")
	check(ek[0] == 0.0 and ek[ek.size() - 1] == 0.0 and ek[ek.size() / 2] == 1.0, "river ends fade, the middle is solid")

func test_flag(root: Node3D, sim: Variant) -> void:
	var f := WorldBanners.flag("blue", "liu")
	check(f != null and f.mesh != null and f.material_override != null, "WorldBanners.flag builds a mesh with a material")
	root.add_child(f)
	var f2 := WorldBanners.flag("#c0a030", "")
	var f3 := WorldBanners.flag("red", "ally", Vector2(1.5, 4.0), 3.0)
	var f4 := WorldBanners.flag("nonsense", "no_such_glyph")
	root.add_child(f2)
	root.add_child(f3)
	root.add_child(f4)
	check(f.mesh == WorldBanners.flag("blue", "cao").mesh, "flags of the same size share one mesh")
	check(f3.mesh != f.mesh, "another size gets its own mesh")
	var c := WorldBanners.flag_colors("#ffffff")
	check((c[1] as Color).r < 0.5, "a light cloth gets a dark mark")
	sim.run(0.2)

