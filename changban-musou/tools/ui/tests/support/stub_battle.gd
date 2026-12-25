class_name StubBattle
extends StubBattleBase
## Test double of Battle with prepare_step(): `steps_needed` calls give progress 1.0; the hero exists from the second call.

static var steps_needed := 4

var steps := 0

func prepare_step() -> float:
	steps += 1
	if mode == "stuck":
		return 0.5
	if steps >= 2:
		_build()
	return minf(1.0, float(steps) / float(steps_needed))
