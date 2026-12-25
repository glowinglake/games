class_name Ok006Inner
extends RefCounted

class Counter:
	static var total: int = 0
	const STEP: int = 2
	static func bump() -> int:
		total += STEP
		return total

class Named extends Counter:
	var label: String = "named"

func run() -> int:
	Counter.bump()
	var n := Named.new()
	return Counter.bump() + n.label.length()
