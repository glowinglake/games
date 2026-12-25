class_name Cb044Dirs
extends RefCounted

func ahead() -> Vector3:
	return Vector3.FORWARDS  # EXPECT: error unknown-member
