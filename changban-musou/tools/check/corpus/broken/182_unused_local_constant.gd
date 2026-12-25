class_name Cb182Limit
extends RefCounted

func run(a: int) -> int:
	const LIMIT := 3  # EXPECT: warning unused-local-constant
	return a
