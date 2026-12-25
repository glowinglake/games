class_name Ok063Convert
extends RefCounted

func run(x: int, y: int) -> int:
	var a := int("12")
	var b := float("1.5")
	var c := str(x) + str(b)
	var d := bool(x)
	var bits := (1 << 4) | (x & 0xff) ^ (y >> 1)
	var inv := ~bits
	var p := 2 ** 8
	return a + c.length() + int(d) + inv + p
