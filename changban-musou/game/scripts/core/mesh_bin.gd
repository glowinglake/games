class_name MeshBin
extends RefCounted
## Loads cbm2 meshes (docs/factory/FORMAT.md) straight from res://assets/** with FileAccess. No Godot import is needed.
## Meshes, headers and textures are cached. A missing or broken file gives ONE warning and a small box, never a crash.
## load_mesh() gives the geometry and the surface names only. make_material() / materials() build the materials from the
## header descriptors, so every body can own its materials (hurt flash, glow) and share the mesh.

const ROOT := "res://assets/"
const SHADERS := {"char": "res://shaders/char.gdshader", "hair": "res://shaders/hair.gdshader", "cape": "res://shaders/cape.gdshader",
	"char_cut": "res://shaders/char_cut.gdshader"}
# Soldier meshes: bone ids and weights go to CUSTOM0 and CUSTOM1 as floats, the crowd shader skins them from a texture.
const CROWD_FLAGS := (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)

static var _mesh := {}
static var _head := {}
static var _tex := {}
static var _warned := {}
static var _shaders := {}
static var _fallback_mesh: ArrayMesh = null
static var _raw := {}               # path -> PackedByteArray read by prewarm()
static var _img := {}               # path -> Image decoded by prewarm()
static var _lock := Mutex.new()
static var _prewarm_groups: Array[int] = []

# ---------------------------------------------------------------------------------------------- files

static func exists(path_no_ext: String) -> bool:
	return FileAccess.file_exists(path_no_ext + ".bin") and FileAccess.file_exists(path_no_ext + ".json")

static func _warn(key: String, text: String) -> void:
	if _warned.has(key):
		return
	_warned[key] = true
	push_warning("MeshBin: " + text)

## The parsed json header of a mesh, or {} when the file is missing or broken (one warning).
static func header(path_no_ext: String) -> Dictionary:
	if _head.has(path_no_ext):
		return _head[path_no_ext]
	var h := {}
	var jp := path_no_ext + ".json"
	if not FileAccess.file_exists(jp):
		_warn(path_no_ext, "missing mesh header %s" % jp)
	else:
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(jp))
		if parsed is Dictionary and (parsed as Dictionary).get("format", "") == "cbm2":
			h = parsed
		else:
			_warn(path_no_ext, "%s is not a cbm2 header" % jp)
	_head[path_no_ext] = h
	return h

static func clear_cache() -> void:
	drain_prewarm(true)
	_mesh.clear()
	_head.clear()
	_tex.clear()
	_warned.clear()
	_lock.lock()
	_raw.clear()
	_img.clear()
	_lock.unlock()

static func v3(a: Variant, def := Vector3.ZERO) -> Vector3:
	if a is Array and (a as Array).size() >= 3:
		var l: Array = a
		return Vector3(float(l[0]), float(l[1]), float(l[2]))
	return def

## A socket of a header as {"pos": Vector3, "dir": Vector3, "bone": String}: the header gives [x, y, z] or {"bone", "pos", "dir"}. A list of points gives the first.
## Returns {} when the socket does not exist.
static func socket(head: Dictionary, sname: String) -> Dictionary:
	var sk: Dictionary = head.get("sockets", {})
	if not sk.has(sname):
		return {}
	var v: Variant = sk[sname]
	if v is Dictionary:
		var d: Dictionary = v
		return {"pos": v3(d.get("pos", null)), "dir": v3(d.get("dir", null), Vector3(0, 0, 1)), "bone": String(d.get("bone", ""))}
	if v is Array and (v as Array).size() > 0 and (v as Array)[0] is Array:
		return {"pos": v3((v as Array)[0]), "dir": Vector3(0, 0, 1), "bone": ""}
	return {"pos": v3(v), "dir": Vector3(0, 0, 1), "bone": ""}

static func color3(a: Variant, def := Color.WHITE) -> Color:
	if a is Array and (a as Array).size() >= 3:
		var l: Array = a
		return Color(float(l[0]), float(l[1]), float(l[2]), float(l[3]) if l.size() > 3 else 1.0)
	return def

# ---------------------------------------------------------------------------------------------- meshes

## The mesh of path_no_ext (.bin + .json). crowd = true gives soldier layout (bones in CUSTOM0, weights in CUSTOM1).
## The result is cached and shared: duplicate() it before you change its materials.
static func load_mesh(path_no_ext: String, crowd := false) -> ArrayMesh:
	var key := path_no_ext + ("#c" if crowd else "")
	if _mesh.has(key):
		return _mesh[key]
	var m := _build(path_no_ext, crowd)
	_mesh[key] = m
	return m

static func _build(path: String, crowd: bool) -> ArrayMesh:
	var head := header(path)
	if head.is_empty():
		return _box()
	var raw: PackedByteArray = _take_raw(path + ".bin")
	if raw.is_empty():
		_warn(path + ".bin", "missing or empty %s.bin" % path)
		return _box()
	var skinned := bool(head.get("skinned", false))
	var file_crowd := bool(head.get("crowd", false))
	var mesh := ArrayMesh.new()
	for sv in head.get("surfaces", []):
		var sd: Dictionary = sv
		var n := int(sd.get("verts", 0))
		var tris := int(sd.get("tris", 0))
		var o := int(sd.get("off", 0))
		var need := o + n * (72 + (32 if skinned else 0)) + tris * 12
		if n <= 0 or tris <= 0 or need > raw.size():
			_warn(path + String(sd.get("name", "")), "surface %s of %s is cut off (%d bytes needed, %d in file)" % [sd.get("name", "?"), path, need, raw.size()])
			continue
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = raw.slice(o, o + n * 12).to_vector3_array()
		o += n * 12
		a[Mesh.ARRAY_NORMAL] = raw.slice(o, o + n * 12).to_vector3_array()
		o += n * 12
		a[Mesh.ARRAY_TANGENT] = raw.slice(o, o + n * 16).to_float32_array()
		o += n * 16
		a[Mesh.ARRAY_TEX_UV] = raw.slice(o, o + n * 8).to_vector2_array()
		o += n * 8
		a[Mesh.ARRAY_TEX_UV2] = raw.slice(o, o + n * 8).to_vector2_array()
		o += n * 8
		a[Mesh.ARRAY_COLOR] = raw.slice(o, o + n * 16).to_color_array()
		o += n * 16
		var flags := 0
		if skinned:
			var braw := raw.slice(o, o + n * 16)
			o += n * 16
			var w := raw.slice(o, o + n * 16).to_float32_array()
			o += n * 16
			if crowd:
				var bf := PackedFloat32Array()
				if file_crowd:
					bf = braw.to_float32_array()
				else:
					var bi := braw.to_int32_array()
					bf.resize(bi.size())
					for k in bi.size():
						bf[k] = float(bi[k])
				a[Mesh.ARRAY_CUSTOM0] = bf
				a[Mesh.ARRAY_CUSTOM1] = w
				flags = CROWD_FLAGS
			else:
				var ids := PackedInt32Array()
				if file_crowd:
					var bf2 := braw.to_float32_array()
					ids.resize(bf2.size())
					for k in bf2.size():
						ids[k] = int(bf2[k] + 0.5)
				else:
					ids = braw.to_int32_array()
				a[Mesh.ARRAY_BONES] = ids
				a[Mesh.ARRAY_WEIGHTS] = w
		a[Mesh.ARRAY_INDEX] = raw.slice(o, o + tris * 12).to_int32_array()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, flags)
		mesh.surface_set_name(mesh.get_surface_count() - 1, String(sd.get("name", sd.get("mat", ""))))
	if mesh.get_surface_count() == 0:
		return _box()
	return mesh

static func _box() -> ArrayMesh:
	if _fallback_mesh == null:
		# A 30 cm cube made by hand (no dependency on primitive meshes), so that a missing file never crashes.
		var h := 0.15
		var v := PackedVector3Array([Vector3(-h, 0, -h), Vector3(h, 0, -h), Vector3(h, 0, h), Vector3(-h, 0, h),
			Vector3(-h, 2 * h, -h), Vector3(h, 2 * h, -h), Vector3(h, 2 * h, h), Vector3(-h, 2 * h, h)])
		var nrm := PackedVector3Array()
		for p in v:
			nrm.append((p - Vector3(0, h, 0)).normalized())
		var idx := PackedInt32Array([0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7])
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = v
		a[Mesh.ARRAY_NORMAL] = nrm
		a[Mesh.ARRAY_INDEX] = idx
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
		m.surface_set_name(0, "fallback")
		_fallback_mesh = m
	return _fallback_mesh

static func _take_raw(path: String) -> PackedByteArray:
	_lock.lock()
	var r: Variant = _raw.get(path)
	if r != null:
		_raw.erase(path)
	_lock.unlock()
	if r != null:
		return r as PackedByteArray
	return FileAccess.get_file_as_bytes(path)

## True for a mesh that came from a real file (not the fallback box).
static func is_real(mesh: ArrayMesh) -> bool:
	return mesh != _fallback_mesh

# ---------------------------------------------------------------------------------------------- textures

## A texture of res://assets/<rel> (or a full res:// path). Imported textures use the resource loader; others are read with Image
## and get mipmaps. Missing files give one warning and null.
static func texture(rel: String) -> Texture2D:
	if rel == "":
		return null
	var path := rel if rel.begins_with("res://") else ROOT + rel
	if _tex.has(path):
		return _tex[path]
	var t: Texture2D = null
	if FileAccess.file_exists(path + ".import"):
		t = load(path) as Texture2D
	if t == null:
		_lock.lock()
		var im: Variant = _img.get(path)
		if im != null:
			_img.erase(path)
		_lock.unlock()
		var img: Image = im
		if img == null and FileAccess.file_exists(path):
			img = _decode(path)
		if img != null:
			t = ImageTexture.create_from_image(img)
	if t == null:
		_warn(path, "missing texture %s" % path)
	_tex[path] = t
	return t

static func _decode(path: String) -> Image:
	var img := Image.load_from_file(path)
	if img == null or img.is_empty():
		return null
	if not img.has_mipmaps():
		img.generate_mipmaps()
	return img

## Waits for completed (or all, when wait = true) prewarm worker groups so WorkerThreadPool groups never leak.
static func drain_prewarm(wait := false) -> void:
	var i := _prewarm_groups.size() - 1
	while i >= 0:
		var gid := _prewarm_groups[i]
		if wait or WorkerThreadPool.is_group_task_completed(gid):
			WorkerThreadPool.wait_for_group_task_completion(gid)
			_prewarm_groups.remove_at(i)
		i -= 1

## Reads mesh files and decodes textures on worker threads, so that the next load_mesh() and texture() calls are quick.
## paths: mesh paths without extension. textures: paths relative to assets/. Safe to call many times.
static func prewarm(paths: Array, textures: Array = []) -> void:
	drain_prewarm(false)
	var jobs := []
	var seen_mesh := {}
	var seen_tex := {}
	for p in paths:
		var ps := String(p)
		if seen_mesh.has(ps):
			continue
		seen_mesh[ps] = true
		var bin_path := ps + ".bin"
		_lock.lock()
		var have_raw := _raw.has(bin_path)
		_lock.unlock()
		if not _mesh.has(ps) and not _mesh.has(ps + "#c") and exists(ps) and not have_raw:
			jobs.append([0, bin_path])
			var h := header(ps)
			for mk in (h.get("materials", {}) as Dictionary):
				for k in ["col", "nrm", "orm", "fold"]:
					var d: Dictionary = h["materials"][mk]
					if d.has(k):
						textures.append(String(d[k]))
	for t in textures:
		var tp := String(t)
		tp = tp if tp.begins_with("res://") else ROOT + tp
		if seen_tex.has(tp):
			continue
		seen_tex[tp] = true
		_lock.lock()
		var have_img := _img.has(tp)
		_lock.unlock()
		if not _tex.has(tp) and not have_img and not FileAccess.file_exists(tp + ".import") and FileAccess.file_exists(tp):
			jobs.append([1, tp])
	if jobs.is_empty():
		return
	var gid := WorkerThreadPool.add_group_task(_prewarm_job.bind(jobs), jobs.size(), -1, false, "MeshBin.prewarm")
	_prewarm_groups.append(gid)

static func _prewarm_job(i: int, jobs: Array) -> void:
	var j: Array = jobs[i]
	var key: String = j[1]
	if int(j[0]) == 0:
		var b := FileAccess.get_file_as_bytes(key)
		_lock.lock()
		_raw[key] = b
		_lock.unlock()
	else:
		var im := _decode(key)
		if im != null:
			_lock.lock()
			_img[key] = im
			_lock.unlock()

# ---------------------------------------------------------------------------------------------- materials

static func _shader(kind: String) -> Shader:
	var p: String = SHADERS.get(kind, SHADERS["char"])
	if not _shaders.has(p):
		_shaders[p] = load(p)
	return _shaders[p]

## A new ShaderMaterial from a material descriptor (FORMAT.md). Missing keys keep the shader defaults.
static func make_material(d: Dictionary, surface_name := "", shader_path := "") -> ShaderMaterial:
	var m := ShaderMaterial.new()
	var kind := String(d.get("shader", "char"))
	if kind == "hair":
		m.shader = _shader("hair")
		m.set_shader_parameter("t_col", texture(String(d.get("col", "char/tex/hero_hair.png"))))
		m.set_shader_parameter("solid", 1.0 if (surface_name == "hair_solid" or bool(d.get("solid", false))) else 0.0)
		if d.has("tint"):
			m.set_shader_parameter("tint", color3(d["tint"]))
		return m
	if kind == "cape":
		m.shader = _shader("cape")
		m.set_shader_parameter("t_col", texture(String(d.get("col", "char/tex/quatrefoil_jacquard_fabric_Diffuse.jpg"))))
		m.set_shader_parameter("t_nrm", texture(String(d.get("nrm", "char/tex/quatrefoil_jacquard_fabric_nor_gl.jpg"))))
		m.set_shader_parameter("t_trim", texture("char/tex/trim_col.png"))
		m.set_shader_parameter("t_trim_n", texture("char/tex/trim_nrm.png"))
		m.set_shader_parameter("t_dirt", CharKit.noise())
		if d.has("tint"):
			m.set_shader_parameter("outer", color3(d["tint"]))
		if d.has("lining"):
			m.set_shader_parameter("lining", color3(d["lining"]))
		return m
	if shader_path != "":       # the crowd shaders (soldiers) include char.gdshaderinc, so the same descriptor keys apply
		if not _shaders.has(shader_path):
			_shaders[shader_path] = load(shader_path)
		m.shader = _shaders[shader_path]
	else:
		m.shader = _shader("char_cut" if float(d.get("cut", 0.0)) > 0.0 else "char")
	m.set_shader_parameter("t_dirt", CharKit.noise())
	if d.has("col"):
		m.set_shader_parameter("t_col", texture(String(d["col"])))
	if d.has("nrm"):
		m.set_shader_parameter("t_nrm", texture(String(d["nrm"])))
	if d.has("orm"):
		m.set_shader_parameter("t_orm", texture(String(d["orm"])))
	if d.has("fold"):
		m.set_shader_parameter("t_fold", texture(String(d["fold"])))
		m.set_shader_parameter("fold_depth", float(d.get("fold_depth", 1.3)))
	if d.has("uv"):
		var uv: Array = d["uv"]
		m.set_shader_parameter("uv_scale", Vector2(float(uv[0]), float(uv[uv.size() - 1])))
	if d.has("tint"):
		m.set_shader_parameter("tint", color3(d["tint"]))
	if d.has("cord_tint"):
		m.set_shader_parameter("cord_tint", color3(d["cord_tint"]))
	if d.has("emission"):
		var e: Array = d["emission"]
		if e.size() >= 4:
			m.set_shader_parameter("emission", Vector4(float(e[0]), float(e[1]), float(e[2]), float(e[3])))
	for k in ["gray", "metal_mul", "rough_mul", "nrm_depth", "fold_depth", "skin", "cloth", "dirt", "has_cord", "sway", "cut"]:
		if d.has(k):
			m.set_shader_parameter(k, float(d[k]))
	if d.has("use_uv1"):
		m.set_shader_parameter("use_uv1", 1.0 if d["use_uv1"] else 0.0)
	return m

## One new material per surface of the mesh, in surface order, from the header's descriptors.
static func materials(path_no_ext: String, mesh: ArrayMesh = null) -> Array[ShaderMaterial]:
	var head := header(path_no_ext)
	var out: Array[ShaderMaterial] = []
	var descs: Dictionary = head.get("materials", {})
	var mm := mesh if mesh != null else load_mesh(path_no_ext)
	for i in mm.get_surface_count():
		var sn := mm.surface_get_name(i)
		var mat_name := sn
		for sv in head.get("surfaces", []):
			if String((sv as Dictionary).get("name", "")) == sn:
				mat_name = String((sv as Dictionary).get("mat", sn))
				break
		var desc: Dictionary = descs.get(mat_name, {"shader": "char"})
		out.append(make_material(desc, sn))
	return out
