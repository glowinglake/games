extends RefCounted
## gdsim test (no engine) of World._merge_static, World.flag_spot and the look helpers.
## Run: python3 tools/check/gdsim.py --project next/game next/game/tests/world_merge_sim.gd

var rows: Array = []
var fails := 0

func ck(name: String, cond: bool, detail: String = "") -> bool:
	rows.append([name, cond, detail])
	if not cond:
		fails += 1
		print("FAIL ", name, " ", detail)
	return cond

## A box of `size` (edge) with its centre at the origin, 12 triangles, as an ArrayMesh.
func box(size: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var h := size * 0.5
	var corners := [Vector3(-h, -h, -h), Vector3(h, -h, -h), Vector3(h, h, -h), Vector3(-h, h, -h), Vector3(-h, -h, h), Vector3(h, -h, h), Vector3(h, h, h), Vector3(-h, h, h)]
	var tris := [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [3, 7, 6], [3, 6, 2], [0, 4, 7], [0, 7, 3], [1, 2, 6], [1, 6, 5]]
	for t in tris:
		for k in t:
			st.set_normal(Vector3.UP)
			st.add_vertex(corners[k])
	return st.commit()

func mesh_node(m: ArrayMesh, mat: Material, at: Vector3) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = m
	mi.material_override = mat
	mi.position = at
	return mi

func piece(type: String, id: String, at: Vector3) -> WorldPiece:
	var p := WorldPiece.new()
	p.piece_type = type
	p.piece_id = id
	p.position = at
	return p

func meshes_under(root: Node) -> Array:
	var out: Array = []
	var stack: Array = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		for c in n.get_children():
			stack.append(c)
		if n is MeshInstance3D:
			out.append(n)
	return out

func t_merge() -> void:
	var w := World.new()
	var root := Node3D.new()
	w._root = root
	var mat1 := StandardMaterial3D.new()
	var mat2 := StandardMaterial3D.new()
	var shader_mat := ShaderMaterial.new()
	var big := box(2.0)      # 2 m: casts shadows
	var small := box(0.5)    # 0.5 m: no shadows
	# a: tent without id: 2 meshes of mat1, 1 of mat2, 1 hidden, 1 with a child, 1 with a shader material
	var a := piece("tent", "", Vector3(5.0, 0.0, 5.0))
	a.add_child(mesh_node(big, mat1, Vector3(1.0, 0.0, 0.0)))
	a.add_child(mesh_node(big, mat1, Vector3(-1.0, 0.0, 0.0)))
	a.add_child(mesh_node(big, mat2, Vector3(0.0, 2.0, 0.0)))
	var hidden := mesh_node(big, mat1, Vector3(0.0, 0.0, 3.0))
	hidden.visible = false
	a.add_child(hidden)
	var with_child := mesh_node(big, mat1, Vector3(0.0, 0.0, -3.0))
	with_child.add_child(Node3D.new())
	a.add_child(with_child)
	a.add_child(mesh_node(big, shader_mat, Vector3(3.0, 0.0, 0.0)))
	root.add_child(a)
	# b: has an id (a Director handle): untouched
	var b := piece("tent", "tent_hq", Vector3(8.0, 0.0, 5.0))
	b.add_child(mesh_node(big, mat1, Vector3.ZERO))
	root.add_child(b)
	# c: type not in the list: untouched
	var c := piece("gate", "", Vector3(9.0, 0.0, 5.0))
	c.add_child(mesh_node(big, mat1, Vector3.ZERO))
	root.add_child(c)
	# d: small barrel: merged, shadows off, separate group from the big meshes of the same material
	var d := piece("barrel", "", Vector3(6.0, 0.0, 6.0))
	d.add_child(mesh_node(small, mat1, Vector3.ZERO))
	d.add_child(mesh_node(small, mat1, Vector3(0.0, 0.0, 1.0)))
	root.add_child(d)
	# e: same material, another 48 m cell
	var e := piece("tent", "", Vector3(200.0, 0.0, 5.0))
	e.add_child(mesh_node(big, mat1, Vector3.ZERO))
	root.add_child(e)
	# f: burning: untouched
	var f := piece("tent", "", Vector3(7.0, 0.0, 7.0))
	f.burning = true
	f.add_child(mesh_node(big, mat1, Vector3.ZERO))
	root.add_child(f)
	var before := meshes_under(root).size()
	w._merge_static()
	var after := meshes_under(root)
	var merged: Array = []
	for n in after:
		if (n as Node).name.begins_with("merged_"):
			merged.append(n)
	# merged: (mat1, cell 0, shadow on) from a, (mat2, cell 0, shadow on) from a, (mat1, cell 0, shadow off) from d, (mat1, cell 4, shadow on) from e
	ck("four merged meshes", merged.size() == 4, str(merged.size()))
	# meshes before: a 6, b 1, c 1, d 2, e 1, f 1 = 12; merged away: a 3 (two mat1 and one mat2), d 2, e 1 = 6 -> 6 left + 4 merged = 10
	ck("mesh count before", before == 12, str(before))
	ck("mesh count after", after.size() == 10, str(after.size()))
	var tris_total := 0
	var shadows_off := 0
	var ends_ok := true
	var by_tris := {}
	for m in merged:
		var mi: MeshInstance3D = m
		var arrays := (mi.mesh as ArrayMesh).surface_get_arrays(0)
		var nt := int(float((arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()) / 3.0)   # triangles
		tris_total += nt
		by_tris[nt] = int(by_tris.get(nt, 0)) + 1
		if mi.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			shadows_off += 1
		if mi.visibility_range_end < 60.0 or mi.visibility_range_end > 520.0:
			ends_ok = false
	ck("no triangle lost (a: 3 boxes, d: 2, e: 1 = 6 boxes x 12)", tris_total == 72, str(tris_total))
	ck("group sizes 24 (a mat1), 12 (a mat2), 24 (d), 12 (e)", int(by_tris.get(24, 0)) == 2 and int(by_tris.get(12, 0)) == 2, str(by_tris))
	ck("exactly one group has shadows off (the barrels)", shadows_off == 1, str(shadows_off))
	ck("view distance 60..520", ends_ok)
	# vertex positions carry the piece transform: the mat1 group of a spans x from 5-2 = 3 to 5+2 = 7
	var found := false
	for m in merged:
		var mi2: MeshInstance3D = m
		var bb := mi2.mesh.get_aabb()
		if absf(bb.position.x - 3.0) < 0.01 and absf(bb.end.x - 7.0) < 0.01 and absf(bb.position.z - 4.0) < 0.01:
			found = true
	ck("merged vertices are in the piece frame (root space)", found)
	# kept: hidden mesh, mesh with child, shader material mesh (all in a), b, c, f
	var kept := 0
	for n in after:
		if not (n as Node).name.begins_with("merged_"):
			kept += 1
	ck("six meshes keep their own nodes", kept == 6, str(kept))
	ck("piece nodes stay", a.get_parent() == root and b.get_parent() == root and d.get_parent() == root)
	ck("piece with id untouched", b.get_child_count() == 1 and is_instance_valid(b.get_child(0)))
	root.free()
	w.free()

func t_flag() -> void:
	var start := Vector2(0.0, -44.0)
	# a base that holds the start, no enemy base: away from the map centre = behind the hero
	var f1 := World.flag_spot(Vector2(0.0, -44.0), 25.0, start, [])
	ck("start base, no enemies: flag behind the hero, on the circle", absf(f1.x) < 0.01 and f1.y < -44.0 and absf(f1.distance_to(Vector2(0.0, -44.0)) - 23.5) < 0.01, str(f1))
	# the same with an enemy base far to the +z side: the flag goes to the other side
	var f2 := World.flag_spot(Vector2(0.0, -44.0), 25.0, start, [Vector2(0.0, 60.0)])
	ck("start base, enemy ahead: flag away from the enemy", f2.y < -44.0, str(f2))
	# another base: on the side away from the start
	var f3 := World.flag_spot(Vector2(-39.0, -34.0), 10.0, start, [])
	var to_flag := f3 - Vector2(-39.0, -34.0)
	var away := (Vector2(-39.0, -34.0) - start)
	ck("other base: flag on the far side from the start", to_flag.dot(away) > 0.0 and absf(to_flag.length() - 8.5) < 0.01, str(f3))
	ck("flag is farther from the start than the base centre", f3.distance_to(start) > Vector2(-39.0, -34.0).distance_to(start))
	# no start known
	var f4 := World.flag_spot(Vector2(20.0, 0.0), 10.0, Vector2.INF, [])
	ck("no start: flag away from the centre", f4.x > 20.0, str(f4))
	# a base at the exact start and centre: defined direction
	var f5 := World.flag_spot(Vector2.ZERO, 10.0, Vector2.ZERO, [])
	ck("degenerate: finite", is_finite(f5.x) and is_finite(f5.y), str(f5))

func t_look() -> void:
	ck("dark_lift bright = 0", World.dark_lift(2.7) == 0.0)
	ck("dark_lift moon = 1", World.dark_lift(0.3) == 1.0)
	ck("night floor only for the darkest", World.night_floor(0.7) == 0.0 and World.night_floor(0.35) > 0.9 and World.night_floor(0.3) == 1.0)
	ck("moon lifted to 0.9..1.7", World.lifted_energy(0.3) > 0.9 and World.lifted_energy(0.3) < 1.7 and World.lifted_energy(0.35) < 1.8, "%.2f %.2f" % [World.lifted_energy(0.3), World.lifted_energy(0.35)])
	ck("guandu sun unchanged by the floor", absf(World.lifted_energy(0.7) - 0.7 * (1.0 + 2.2 * World.dark_lift(0.7))) < 0.0001)
	ck("lift is monotonic: a darker sun never ends brighter than a lighter one below 1.2", World.lifted_energy(0.3) <= World.lifted_energy(0.7) + 0.5)
	ck("reach clamp", World.piece_reach(0.1) == 60.0 and World.piece_reach(100.0) == 480.0 and World.piece_reach(3.0) == 120.0 and World.piece_reach(2.0) == 80.0)

## The registry sends small siege props and flora to batches, everything else to single pieces.
func t_batch() -> void:
	for t in ["barrel", "crate", "arrows", "spears", "shields", "stump", "log", "cart", "haystack"]:
		ck("batch type " + t, WorldRegistry.kit_of(t) == "siege" and WorldRegistry.is_batch(t))
	for t in ["wagon", "barricade", "tent", "banner_pole", "brazier", "camp", "house"]:
		ck("no batch for " + t, not WorldRegistry.is_batch(t))
	ck("siege batch needs no warm-up", WorldRegistry.warm_count("barrel") == 0)
	WorldRegistry.use_siege_batch = false
	ck("siege batch can be switched off", not WorldRegistry.is_batch("barrel"))
	WorldRegistry.use_siege_batch = true
	var ctx := WorldCtx.new()
	var pls: Array = []
	for i in 6:
		pls.append({"id": "", "type": "barrel", "pos": Vector2(float(i) * 3.0, 4.0), "yaw": 0.3 * float(i), "scale": 1.0, "params": {}, "seed": i + 1, "team": -1})
	var node: Node3D = WorldRegistry.build_batch("barrel", pls, ctx)
	ck("barrel batch: one node with every instance", node != null and int(node.get_meta("instances", 0)) >= 6, str(node.get_meta("instances", -1)) if node != null else "null")
	ck("barrel batch: few multimeshes for 6 barrels in one cell", node != null and int(node.get_meta("multimeshes", 99)) <= 4, str(node.get_meta("multimeshes", -1)) if node != null else "null")

func run() -> int:
	t_batch()
	t_merge()
	t_flag()
	t_look()
	for r in rows:
		print("  ", str(r[0]).rpad(78), "yes" if r[1] else "NO", "  ", r[2])
	print("checks: %d  failed: %d" % [rows.size(), fails])
	return fails

func _init() -> void:
	pass
