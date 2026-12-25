class_name Ok002Inline
extends RefCounted

func run(numbers: Array) -> Array:
	var doubled := numbers.map(func(x): return x * 2)
	var big: Array = doubled.filter(func(x): return x > 4)
	return big
