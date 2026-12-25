class_name Cb074Waiter
extends RefCounted

var ticks: int = 0

# Godot does not treat `while true` as an exit-less loop: the function body has no final return.
func wait_until_ready() -> int:  # EXPECT: error missing-return
	while true:
		if ticks > 3:
			return ticks
		ticks += 1
