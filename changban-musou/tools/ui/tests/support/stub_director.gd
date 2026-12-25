class_name StubDirector
extends RefCounted
## Test double of Director: only hud_state(), as the pause screen needs it.

func hud_state() -> Dictionary:
	return {"objectives": [], "bases": [], "morale_ally": 0.5, "morale_enemy": 0.5, "time_left": -1.0, "chase": null}
