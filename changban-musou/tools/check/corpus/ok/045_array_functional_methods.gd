class_name Ok045Arrays
extends RefCounted

func run(arr: Array) -> int:
	var evens: Array = arr.filter(func(x): return x % 2 == 0)
	var total = arr.reduce(func(acc, x): return acc + x, 0)
	var any_big: bool = arr.any(func(x): return x > 10)
	var all_pos: bool = arr.all(func(x): return x > 0)
	var part := arr.slice(1, 3)
	var copy := arr.duplicate(true)
	copy.sort()
	return evens.size() + total + part.size() + int(any_big) + int(all_pos)
