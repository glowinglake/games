class_name Ok016Tests
extends RefCounted

func test(n: Node, arr: Array) -> bool:
	if n is not Node3D:
		return false
	if 3 not in arr:
		return true
	var n3 := n as Node3D
	return n3 != null
