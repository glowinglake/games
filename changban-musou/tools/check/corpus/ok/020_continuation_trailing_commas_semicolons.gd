class_name Ok020Layout
extends RefCounted

var total: int = 1 + \
	2 + 3
var arr: Array[int] = [
	1,
	2,
]
var dict: Dictionary = {
	"a": 1,
	"b": 2,
}

func f() -> int:
	var a := 1; var b := 2; return a + b

func g(x: int,
	y: int,
	) -> int:
	return x + y
