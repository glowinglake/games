class_name Probe
extends RefCounted
## Test class for the translator: members, statics, constants, signals, enum, default arguments.

enum Mode { OFF, ON, AUTO = 5, LATE }

const K := 7
const NAMES: Array[String] = ["x", "y"]
static var shared := 0

var items: Array = []
var table := {}
var pos := Vector2(1.0, 2.0)
var scale_f: float = 2
var label: String
var fired_log: Array = []

signal fired(v: int)

func _init(start := 3) -> void:
	items.append(start)
	fired.connect(_on_fired)

func _on_fired(v: int) -> void:
	fired_log.append(v)

func bump() -> int:
	shared += 1
	return shared

func fire(v: int) -> void:
	fired.emit(v)

func get_pos() -> Vector2:
	return pos

func with_default(a: Array = [], n := 1) -> Array:
	a.append(n)
	return a

func mutate_param(v: Vector2) -> Vector2:
	v.x = 99.0
	return v

func loop_mutate(list: Array) -> float:
	var total := 0.0
	for p in list:
		p.x += 1.0
		total += p.x
	return total

func classify(x: Variant) -> String:
	match x:
		1, 2:
			return "small"
		"hi":
			return "greeting"
		Mode.AUTO:
			return "auto"
		var other when other is float:
			return "float"
		var other:
			return "other:" + str(other)
	return ""

func half(n: int) -> float:
	return n / 2

func fhalf(n: float) -> float:
	return n / 2
