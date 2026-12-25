class_name StubView3D
extends Control
## Test double of HeroView3D and WeaponView3D: it records every call and can be told to fail (StubView3D.fail = true).

static var fail := false
static var calls: Array = []
static var freed := 0

var last_error := ""

func show_weapon(hero_id: String, tier: int) -> bool:
	calls.append(["show_weapon", hero_id, tier])
	return _result()

func show_hero(id: String, tier: int) -> bool:
	calls.append(["show_hero", id, tier])
	return _result()

func _result() -> bool:
	if fail:
		last_error = "stub failure"
		return false
	return true

func set_tier(tier: int) -> void:
	calls.append(["set_tier", tier])

func set_dim(amount: float) -> void:
	calls.append(["set_dim", amount])

func free_view() -> void:
	freed += 1
	calls.append(["free_view"])

## How many recorded calls have this name.
static func count(name_: String) -> int:
	var n := 0
	for c in calls:
		if String(c[0]) == name_:
			n += 1
	return n
