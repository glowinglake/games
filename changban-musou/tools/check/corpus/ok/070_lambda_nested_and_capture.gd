class_name Ok070Nested
extends RefCounted

func run(base: int) -> int:
	var outer := func(a: int) -> Callable:
		return func(b: int) -> int:
			return a + b + base
	var add_two: Callable = outer.call(2)
	return add_two.call(3)
