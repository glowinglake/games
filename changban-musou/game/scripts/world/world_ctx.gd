class_name WorldCtx
extends RefCounted
## Everything a kit or a world module needs while building: the map, the merged theme, a seeded RNG, terrain height, effect hooks and the shared plan.
## Owner: world-core. Fields marked (module) are written by World before the modules run.

var map := {}               ## the map block of the campaign (as given)
var theme := {}             ## themes.json entry of map.theme with map.sun / fog / ground / weather merged over it
var rng := RandomNumberGenerator.new()
var terrain: WorldTerrain
var root: Node3D            ## parent of all structures
var fx: WorldFx             ## fire and smoke hooks (may be null in tools)
var pieces := {}            ## id -> WorldPiece (landmarks, gates, walls, towers)
var half := Vector2(100, 80) ## half size of the walkable rectangle
var water: Array = []       ## (module) water shapes, see WorldTerrain.water_shapes(): {id, kind, poly, mesh_poly, path, width, level, depth, shallow, flow, ways, sea}
var plan := {}              ## (module) WorldObstacles.plan(map): {items: [...], scatter: [...], ...}, the same list that the AI footprint comes from
var scatter: Array = []     ## (module) scatter placements of flora kinds: [{type, pos: Vector2, yaw, scale, seed, obstacle}], not built as pieces: draw them as batches
var scenery: Array = []     ## (module) far scenery outside the walkable rectangle: [{type, pos, yaw, scale, seed}], draw as batches
var ground_rect := Rect2()  ## world rectangle (x, z, width, depth) that the ground maps cover
var cpu_map: Image          ## (module) baked map for the flora, R grass density, G reed band, B road/trample, A puddle; covers cpu_rect (read as ctx.get("cpu_map"))
var cpu_rect := Rect2()     ## (module) world rectangle of cpu_map
var ground_id := ""         ## folder name in assets/world/maps/ (or "changban" for the hand baked maps); "" = procedural
var sun_dir := Vector3(0.3, 0.6, 0.5)  ## (module) direction TO the sun, normalised
var night := false          ## (module) dark map: lamps and braziers lit, unshaded fx dimmed
var wind_dir := Vector2(0.85, 0.52)    ## direction the wind blows to (x, z)

func height(x: float, z: float) -> float:
	return terrain.sample(x, z) if terrain != null else 0.0

## True inside the walkable rectangle.
func in_play(x: float, z: float) -> bool:
	return absf(x) <= half.x and absf(z) <= half.y

## Reads a placement dictionary: {"id","type","pos": Vector2,"yaw": radians,"scale","params","seed"}.
static func placement(type: String, pos: Vector2, yaw_deg := 0.0, scale := 1.0, params := {}, id := "", seed_value := 0) -> Dictionary:
	return {"id": id, "type": type, "pos": pos, "yaw": deg_to_rad(yaw_deg), "scale": scale, "params": params, "seed": seed_value, "team": -1}
