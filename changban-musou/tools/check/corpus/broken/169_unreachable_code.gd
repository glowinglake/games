class_name Cb169Dead
extends RefCounted

func run() -> int:
	return 1
	print("never")  # EXPECT: warning unreachable
