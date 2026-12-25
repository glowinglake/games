class_name HitShape
extends RefCounted
## Shape tests for hits (ARCHITECTURE 4.1). Pure and static, so tests can run it without a scene.
## A target is a circle: centre p, radius r. origin and forward are the attacker's 2D position and facing.

const NEAR := 0.9   # inside this distance the arc test is skipped, as in the present game

## True when the target circle touches the hit shape.
static func hits(h: Dictionary, origin: Vector2, forward: Vector2, p: Vector2, r := 0.3) -> bool:
	var off := p - origin
	var d := off.length()
	var reach: float = h.get("range", 2.5)
	var shape: String = h.get("shape", "arc")
	if shape == "circle":
		var c := origin + forward * float(h.get("offset", 0.0))
		return p.distance_to(c) <= reach + r
	if shape == "line":
		var along := off.dot(forward)
		if along < -r or along > reach + r:
			return false
		var side := absf(off.x * forward.y - off.y * forward.x)
		return side <= float(h.get("width", 1.0)) * 0.5 + r
	if shape == "ring":
		return d <= reach + r and d + r >= float(h.get("inner", 0.0))
	if shape == "cone_far":
		if d > reach + r or d + r < float(h.get("from", 0.0)):
			return false
		return _in_arc(h, off, d, forward)
	# "arc" and every unknown shape
	if d > reach + r:
		return false
	return _in_arc(h, off, d, forward)

static func _in_arc(h: Dictionary, off: Vector2, d: float, forward: Vector2) -> bool:
	var arc: float = h.get("arc", 60.0)
	if arc >= 179.0 or d <= NEAR:
		return true
	return (off / d).dot(forward) >= cos(deg_to_rad(arc))

## Radius around the origin that holds the whole shape (broad phase). Includes the target radius r.
static func bound(h: Dictionary, r := 0.3) -> float:
	var reach: float = h.get("range", 2.5)
	if h.get("shape", "arc") == "circle":
		return absf(float(h.get("offset", 0.0))) + reach + r
	if h.get("shape", "arc") == "line":
		return sqrt(reach * reach + pow(float(h.get("width", 1.0)) * 0.5, 2.0)) + r
	return reach + r
