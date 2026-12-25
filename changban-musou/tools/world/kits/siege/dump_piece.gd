extends RefCounted
## Builds one piece with the real KitSiege.build() (no engine: gdsim) and prints its meshes as JSON, so that Blender can render the REAL geometry.
## python3 tools/check/gdsim.py tools/world/kits/siege/dump_piece.gd -- <type> '<json: pos,yaw,scale,params,team>' [state]  > /tmp/dump.txt
## then: tools/slot.sh blender --background --factory-startup --python tools/world/kits/siege/render_dump.py -- /tmp/dump.txt <name>

func _rel(n: Node3D, root: Node) -> Transform3D:
	var t := n.transform
	var par := n.get_parent()
	while par != null and par != root and par is Node3D:
		t = (par as Node3D).transform * t
		par = par.get_parent()
	return t


func _flat3(a: PackedVector3Array) -> Array:
	var out: Array = []
	for v in a:
		out.append(snappedf(v.x, 0.0001))
		out.append(snappedf(v.y, 0.0001))
		out.append(snappedf(v.z, 0.0001))
	return out


func run() -> int:
	var args := OS.get_cmdline_user_args()
	var type := String(args[0])
	var cfg: Dictionary = JSON.parse_string(String(args[1]))
	var pos: Array = cfg.get("pos", [0.0, 0.0])
	var p := {"id": "dump", "type": type, "pos": Vector2(float(pos[0]), float(pos[1])), "yaw": float(cfg.get("yaw", 0.0)), "scale": float(cfg.get("scale", 1.0)),
		"params": cfg.get("params", {}), "seed": int(cfg.get("seed", 1)), "team": int(cfg.get("team", -1))}
	var pc := KitSiege.build(type, p, null)
	if args.size() > 2 and pc.has_method("set_state"):
		pc.call("set_state", String(args[2]))
	var parts: Array = []
	var stack: Array = [pc]
	while not stack.is_empty():
		var nd: Node = stack.pop_back()
		for ch in nd.get_children():
			stack.append(ch)
		if nd is MeshInstance3D and (nd as MeshInstance3D).mesh != null and (nd as MeshInstance3D).visible:
			var mi := nd as MeshInstance3D
			var arr := mi.mesh.surface_get_arrays(0)
			var xf := _rel(mi, pc)
			var b := xf.basis
			var col: Array = []
			if arr[Mesh.ARRAY_COLOR] != null:
				for c in (arr[Mesh.ARRAY_COLOR] as PackedColorArray):
					col.append(snappedf(c.r, 0.001))
					col.append(snappedf(c.g, 0.001))
					col.append(snappedf(c.b, 0.001))
			var uvs: Array = []
			if arr[Mesh.ARRAY_TEX_UV] != null:
				for u in (arr[Mesh.ARRAY_TEX_UV] as PackedVector2Array):
					uvs.append(snappedf(u.x, 0.0001))
					uvs.append(snappedf(u.y, 0.0001))
			var idx: Array = []
			for i in (arr[Mesh.ARRAY_INDEX] as PackedInt32Array):
				idx.append(i)
			var nm := String(mi.name)
			var trim := nm.substr(2) if nm.begins_with("m_") else nm
			if nm == "chain":
				trim = "iron"
			elif nm == "Flag":
				trim = "cloth_red"
			if mi.material_override != null and mi.material_override == WorldTrims.material("charred"):
				trim = "charred"
			elif mi.material_override != null and mi.material_override == WorldTrims.material("ember"):
				trim = "ember"
			parts.append({"name": nm, "trim": trim, "xf": [b.x.x, b.x.y, b.x.z, b.y.x, b.y.y, b.y.z, b.z.x, b.z.y, b.z.z, xf.origin.x, xf.origin.y, xf.origin.z],
				"v": _flat3(arr[Mesh.ARRAY_VERTEX]), "uv": uvs, "c": col, "i": idx})
	print("DUMP:" + JSON.stringify({"type": type, "parts": parts}))
	return 0
