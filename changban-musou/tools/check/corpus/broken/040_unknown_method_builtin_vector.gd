class_name Cb040Measure
extends RefCounted

func size_of(v: Vector3) -> float:
	return v.lenght()  # EXPECT: error unknown-member
