class_name WorldKitMesh
extends RefCounted
## Loads a Blender-made kit piece without the import system: assets/world/kits/<name>.wkm.json + .wkm.bin
## (written by tools/world/wkm_export.py). One part = one surface = one trim material id.
## load_kit(name) -> {"parts": {part_name: {"mesh": ArrayMesh, "mat": String, "pivot": Vector3}}, "anchors": {name: Vector3}, "aabb": AABB} or {} when missing.

const DIR := "res://assets/world/kits/"
static var _cache := {}

static func has(name: String) -> bool:
	return FileAccess.file_exists(DIR + name + ".wkm.json")

static func load_kit(name: String) -> Dictionary:
	if _cache.has(name):
		return _cache[name]
	var out := {}
	var jf := FileAccess.open(DIR + name + ".wkm.json", FileAccess.READ)
	var bf := FileAccess.open(DIR + name + ".wkm.bin", FileAccess.READ)
	if jf == null or bf == null:
		_cache[name] = out
		return out
	var head: Dictionary = JSON.parse_string(jf.get_as_text())
	var buf := bf.get_buffer(bf.get_length())
	var parts := {}
	for p in head.get("parts", []):
		var n: int = p["nv"]
		var ni: int = p["ni"]
		if n <= 0 or ni <= 0:
			continue   # an empty part of the kit file
		var o: int = p["off"]
		var pos := buf.slice(o, o + n * 12).to_vector3_array()
		var nor := buf.slice(o + n * 12, o + n * 24).to_vector3_array()
		var uv := buf.slice(o + n * 24, o + n * 32).to_vector2_array()
		var col := buf.slice(o + n * 32, o + n * 48).to_color_array()
		var idx := buf.slice(o + n * 48, o + n * 48 + ni * 4).to_int32_array()
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = pos
		arr[Mesh.ARRAY_NORMAL] = nor
		arr[Mesh.ARRAY_TEX_UV] = uv
		arr[Mesh.ARRAY_COLOR] = col
		arr[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var pv: Array = p.get("pivot", [0, 0, 0])
		parts[p["name"]] = {"mesh": m, "mat": p["mat"], "pivot": Vector3(pv[0], pv[1], pv[2])}
	var anchors := {}
	for k in head.get("anchors", {}):
		var a: Array = head["anchors"][k]
		anchors[k] = Vector3(a[0], a[1], a[2])
	var bb: Array = head.get("aabb", [0, 0, 0, 1, 1, 1])
	out = {"parts": parts, "anchors": anchors, "aabb": AABB(Vector3(bb[0], bb[1], bb[2]), Vector3(bb[3], bb[4], bb[5]))}
	_cache[name] = out
	return out

## Builds a Node3D with one MeshInstance3D per part (material from WorldTrims). Parts named in `separate` keep their own node
## (name = part name, position = pivot, mesh re-centred on the pivot) so that they can be animated; all others are merged per material.
static func instance(name: String, separate: Array = []) -> Node3D:
	var root := Node3D.new()
	root.name = name
	var kit := load_kit(name)
	if kit.is_empty():
		return root
	var merged := {}
	for pn in kit["parts"]:
		var part: Dictionary = kit["parts"][pn]
		if pn in separate:
			var mi := MeshInstance3D.new()
			mi.name = pn
			mi.mesh = part["mesh"]
			mi.material_override = WorldTrims.material(part["mat"])
			mi.position = part["pivot"]
			mi.mesh = _shifted(part["mesh"], -part["pivot"])
			root.add_child(mi)
		else:
			if not merged.has(part["mat"]):
				merged[part["mat"]] = []
			merged[part["mat"]].append(part["mesh"])
	for mat in merged:
		var st := SurfaceTool.new()
		for mesh in merged[mat]:
			st.append_from(mesh, 0, Transform3D.IDENTITY)
		var mi2 := MeshInstance3D.new()
		mi2.name = "m_" + mat
		mi2.mesh = st.commit()
		mi2.material_override = WorldTrims.material(mat)
		root.add_child(mi2)
	return root

static func _shifted(mesh: ArrayMesh, off: Vector3) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.append_from(mesh, 0, Transform3D(Basis.IDENTITY, off))
	return st.commit()
