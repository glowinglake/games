class_name MeshKit
extends RefCounted
## Joins simple shapes into one mesh. COLOR = albedo, UV = (metal, rough), UV2.x = body part.

var _v := PackedVector3Array()
var _n := PackedVector3Array()
var _c := PackedColorArray()
var _uv := PackedVector2Array()
var _uv2 := PackedVector2Array()
var _i := PackedInt32Array()

func add(mesh: PrimitiveMesh, xf: Transform3D, col: Color, metal := 0.0, rough := 0.85, part := 0) -> MeshKit:
	var a := mesh.get_mesh_arrays()
	var base := _v.size()
	var nb := xf.basis.inverse().transposed()
	for k in a[Mesh.ARRAY_VERTEX].size():
		_v.append(xf * a[Mesh.ARRAY_VERTEX][k])
		_n.append((nb * a[Mesh.ARRAY_NORMAL][k]).normalized())
		_c.append(col)
		_uv.append(Vector2(metal, rough))
		_uv2.append(Vector2(part, 0))
	for k in a[Mesh.ARRAY_INDEX]:
		_i.append(base + k)
	return self

func build() -> ArrayMesh:
	var a := []
	a.resize(Mesh.ARRAY_MAX)
	a[Mesh.ARRAY_VERTEX] = _v
	a[Mesh.ARRAY_NORMAL] = _n
	a[Mesh.ARRAY_COLOR] = _c
	a[Mesh.ARRAY_TEX_UV] = _uv
	a[Mesh.ARRAY_TEX_UV2] = _uv2
	a[Mesh.ARRAY_INDEX] = _i
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	return m

static func at(p: Vector3, rot_deg := Vector3.ZERO, s := Vector3.ONE) -> Transform3D:
	return Transform3D(Basis.from_euler(rot_deg * PI / 180.0).scaled_local(s), p)

static func cyl(top: float, bottom: float, h: float, seg := 10) -> CylinderMesh:
	var m := CylinderMesh.new()
	m.top_radius = top
	m.bottom_radius = bottom
	m.height = h
	m.radial_segments = seg
	m.rings = 1
	return m

static func ball(r: float, seg := 12) -> SphereMesh:
	var m := SphereMesh.new()
	m.radius = r
	m.height = r * 2.0
	m.radial_segments = seg
	m.rings = seg / 2
	return m

static func box(x: float, yy: float, z: float) -> BoxMesh:
	var m := BoxMesh.new()
	m.size = Vector3(x, yy, z)
	return m

static func caps(r: float, h: float, seg := 10) -> CapsuleMesh:
	var m := CapsuleMesh.new()
	m.radius = r
	m.height = h
	m.radial_segments = seg
	m.rings = 3
	return m
