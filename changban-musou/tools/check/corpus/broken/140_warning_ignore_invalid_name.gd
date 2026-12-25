class_name Cb140Ignore
extends RefCounted

@warning_ignore("no_such_warning")  # EXPECT: error annotation-misuse
func compute(a: int) -> int:
	return a / 2
