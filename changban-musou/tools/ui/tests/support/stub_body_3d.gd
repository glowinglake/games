class_name StubBody3D
extends Node3D
## Test double of FighterBody for HeroView3D: records setup() and pose().

static var calls: Array = []
static var views: Array = []
static var tips: float = 2.2

func setup(hero: Dictionary, weapon: Dictionary, tier: int) -> void:
	calls.append(["setup", String(hero.get("id", "")), String(weapon.get("id", "")), tier])

func pose(v: Dictionary, dt: float) -> void:
	calls.append(["pose", dt])
	views.append(v.duplicate())

func set_tier(tier: int) -> void:
	calls.append(["set_tier", tier])

func weapon_tip(_i: int = 0) -> Vector3:
	return Vector3(0.3, tips, 0.4)
