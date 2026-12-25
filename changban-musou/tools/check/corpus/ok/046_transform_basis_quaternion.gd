class_name Ok046Transforms
extends RefCounted

func run(angle: float) -> Vector3:
	var t := Transform3D(Basis.IDENTITY, Vector3.ZERO)
	t.origin.y += 1.0
	t = t.rotated(Vector3.UP, angle)
	var q := Quaternion(Vector3.UP, angle)
	var b := Basis(q)
	return t * (b.x + t.basis.z)
