class_name Cb053Dot
extends RefCounted

func run(v: Vector3) -> float:
	var d: float = v.dot()  # EXPECT: error arg-count
	return d
