class_name Ok015Callables
extends RefCounted

func run() -> int:
	var add: Callable = func(a: int, b: int) -> int: return a + b
	var add5 := add.bind(5)
	return add5.call(3)

func apply(f: Callable, v: int) -> int:
	return f.call(v)
