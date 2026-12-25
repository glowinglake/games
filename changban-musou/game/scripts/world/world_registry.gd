class_name WorldRegistry
extends RefCounted
## Which kit builds which type (owner: world-core). The world and WorldObstacles go through here, so a kit is added in one place.
## A kit is a script with `types()`, `footprint(type, p)` and `build(type, p, ctx)`; the wall kit also has `wall_plan(w)`, `wall_footprint(w)` and `build_wall(w, ctx)`.
## The building, wall and siege kits are called directly. The flora kit is volatile (it is still being worked on): it is loaded by path and called by name, so a flora
## kit that is missing, does not compile or lacks a function removes only the plants: the AI keeps trees and rocks as circles (FALLBACK_R) and the map still builds.
## `use_flora_kit = false` forces that fallback (tests).

const FLORA_KIT := "res://scripts/world/kit_flora.gd"
## Obstacle radius at scale 1 of the plant types when the flora kit is not there (the kit's own numbers win otherwise).
const FALLBACK_R := {"pine": 0.45, "pine_snow": 0.45, "fir": 0.4, "cypress": 0.35, "broadleaf": 0.6, "maple": 0.5, "willow": 0.65, "bamboo": 1.0, "dead": 0.35, "burnt": 0.4,
	"boulder": 1.0, "rock_cluster": 2.0, "rock_spire": 1.4}
const FALLBACK_SOFT := ["bush", "crops", "reeds"]

static var use_flora_kit := true
static var _by_type := {}
static var _ready_flag := false
static var _flora: Variant = null
static var _flora_types := {}

static func _init_table() -> void:
	if _ready_flag:
		return
	_ready_flag = true
	for t in KitBuildings.types():
		_by_type[t] = "buildings"
	for t in KitWalls.types():
		_by_type[t] = "walls"
	for t in KitSiege.types():
		_by_type[t] = "siege"
	_flora = null
	if use_flora_kit and ResourceLoader.exists(FLORA_KIT):
		_flora = load(FLORA_KIT)
		if _flora != null:
			var tv: Variant = _flora.types()
			if tv is PackedStringArray or tv is Array:
				for t in tv:
					_flora_types[str(t)] = true
					_by_type[str(t)] = "flora"
	if _flora == null:
		push_warning("WorldRegistry: no flora kit, plants are obstacles only")
		for t in FALLBACK_R:
			_by_type[t] = "flora"
		for t in FALLBACK_SOFT:
			_by_type[t] = "flora"

## Forget the loaded kits (after changing use_flora_kit).
static func reset() -> void:
	_by_type.clear()
	_flora_types.clear()
	_flora = null
	_ready_flag = false

## "buildings", "walls", "siege", "flora" or "" (unknown type).
static func kit_of(type: String) -> String:
	_init_table()
	return str(_by_type.get(type, ""))

static func has(type: String) -> bool:
	return kit_of(type) != ""

static func _empty_fp() -> Dictionary:
	return {"circles": [], "segments": [], "ways": [], "water": [], "gates": {}, "breaks": {}}

## Footprint of one placement (see WORLD_INTERNALS.md): {circles, segments, ways, water, gates, breaks}.
static func footprint(type: String, p: Dictionary) -> Dictionary:
	match kit_of(type):
		"buildings":
			return KitBuildings.footprint(type, p)
		"walls":
			return KitWalls.footprint(type, p)
		"siege":
			return KitSiege.footprint(type, p)
		"flora":
			if _flora != null:
				var v: Variant = _flora.footprint(type, p)
				return v as Dictionary if v is Dictionary else _empty_fp()
			var fp := _empty_fp()
			if FALLBACK_R.has(type):
				var pos: Vector2 = p.get("pos", Vector2.ZERO)
				(fp["circles"] as Array).append([pos.x, pos.y, float(FALLBACK_R[type]) * float(p.get("scale", 1.0))])
			return fp
	return _empty_fp()

## Visual of one placement. Returns null for an unknown type or when the kit cannot build it.
static func build(type: String, p: Dictionary, ctx: WorldCtx) -> WorldPiece:
	match kit_of(type):
		"buildings":
			return KitBuildings.build(type, p, ctx)
		"walls":
			return KitWalls.build(type, p, ctx)
		"siege":
			return KitSiege.build(type, p, ctx)
		"flora":
			if _flora != null:
				return _flora.build(type, p, ctx) as WorldPiece
	return null

static func wall_plan(w: Dictionary) -> Dictionary:
	return KitWalls.wall_plan(w)

static func wall_footprint(w: Dictionary) -> Dictionary:
	return KitWalls.wall_footprint(w)

static func build_wall(w: Dictionary, ctx: WorldCtx) -> WorldPiece:
	return KitWalls.build_wall(w, ctx)

## Types that are drawn as batches (one MultiMesh node per cell for all placements of a type): flora types (trees, rocks, plants) and the small siege props
## (barrel, crate, arrows, spears, shields, stump, log, cart, haystack: KitSiege.BATCH). A batch is static: no id, no handlers. `false` switches the siege batches off.
static var use_siege_batch := true

static func is_batch(type: String) -> bool:
	_init_table()
	if kit_of(type) == "siege":
		return use_siege_batch and KitSiege.has_batch(type)
	if _flora == null or not _flora_types.has(type):
		return false
	return bool(_flora.has_batch(type))

static func warm_count(type: String) -> int:
	_init_table()
	if _flora == null or kit_of(type) != "flora":
		return 0
	return int(_flora.warm_count(type))

static func warm(type: String, v: int, ctx: WorldCtx) -> void:
	_init_table()
	if _flora != null and kit_of(type) == "flora":
		_flora.warm(type, v, ctx)

static func build_batch(type: String, placements: Array, ctx: WorldCtx) -> Node3D:
	_init_table()
	if kit_of(type) == "siege":
		return KitSiege.build_batch(type, placements, ctx)
	if _flora == null:
		return null
	return _flora.build_batch(type, placements, ctx) as Node3D
