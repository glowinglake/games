class_name Ok013Consts
extends RefCounted

const COLORS := [Color.RED, Color.BLUE]
const TABLE := {"a": 1, "b": 2}
const NAMES: Array[String] = ["x", "y"]
const ORIGIN := Vector3(0.0, 1.0, 0.0)
const LIMIT: int = 3 * 4 + 1
const LABEL: String = "id_" + "7"

func pick(i: int) -> Color:
	return COLORS[i % COLORS.size()]

func lookup(key: String) -> int:
	return TABLE.get(key, 0)
