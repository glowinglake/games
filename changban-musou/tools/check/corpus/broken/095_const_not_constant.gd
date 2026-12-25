class_name Cb095Noise
extends RefCounted

const JITTER: float = randf() * 0.5  # EXPECT: error const-expr

func jittered(x: float) -> float:
	return x + JITTER
