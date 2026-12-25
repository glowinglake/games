class_name Ok007Enum
extends RefCounted

enum { A, B = 5, C }
enum State { IDLE, RUN = 3, JUMP }

var raw: int = State.RUN
var anon: int = C

func next_state(s: State) -> int:
	return s + 1

func is_run(s: State) -> bool:
	return s == State.RUN
