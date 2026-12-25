class_name Ok052Mesh
extends Node3D

func build() -> ArrayMesh:
	var verts := PackedVector3Array()
	verts.append(Vector3(0, 0, 0))
	verts.push_back(Vector3(1, 0, 0))
	verts.push_back(Vector3(0, 1, 0))
	var idx := PackedInt32Array([0, 1, 2])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
