class_name Ok031Globals
extends RefCounted

func run(angle: float) -> float:
	var half_turn := PI
	var full := TAU
	var big := INF
	var nothing := NAN
	var e: Error = OK
	var k: Key = KEY_A
	var side: Side = SIDE_LEFT
	if e == OK and k == KEY_A and side == SIDE_LEFT and is_nan(nothing):
		return minf(half_turn + full + angle, big)
	return 0.0
