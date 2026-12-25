class_name FxModule
extends RefCounted
## Base class of an effect family. Fx creates each module, then calls setup(), register(), and tick().
## A handler is a method `func _name(e: Dictionary, f: Node3D) -> void`. f can be null (warm up, or a world effect).
## Read docs/FX_CATALOG.md section "For implementers" before you write a module.

var fx: Fx

## Called once from Fx._ready after the node is in the tree. Build pools here, never later.
func setup(fx_: Fx) -> void:
	fx = fx_

## Fill `types` with name -> Callable(handler). Fill `presets` with name -> entry template (must contain "type").
func register(_types: Dictionary, _presets: Dictionary) -> void:
	pass

## dt is the game time step (slow during hit-stop). real is the real frame time.
func tick(_dt: float, _real: float) -> void:
	pass

## Stop everything at once (end of warm up, end of battle).
func clear() -> void:
	pass

# ---- short helpers, so handlers stay small ----

func col(e: Dictionary, key: String, f: Node3D, def: String = "fx") -> Color:
	return fx.col(e, key, f, def)

func hdr(c: Color, k: float) -> Color:
	return Color(c.r * k, c.g * k, c.b * k, c.a)

func pos(e: Dictionary, f: Node3D, def_anchor: String = "root") -> Vector3:
	return fx.place(e, f, def_anchor)

func dir(e: Dictionary, f: Node3D, def: String = "forward") -> Vector3:
	return fx.dir_of(e, f, def)

func size(e: Dictionary, def: float = 1.0) -> float:
	return float(e.get("size", def))

func dur(e: Dictionary, def: float) -> float:
	var d := float(e.get("time", def))
	if e.get("warm", false):
		d = minf(d, 0.3)
	return maxf(d, 0.05)

func gain(e: Dictionary) -> float:
	return float(e.get("intensity", 1.0))

## Particle count after the quality scale. Never below 1 if the entry asks for any.
func cnt(e: Dictionary, def: int, q: float) -> int:
	var n := int(round(float(e.get("count", def)) * q))
	return maxi(n, 1) if int(e.get("count", def)) > 0 else 0
