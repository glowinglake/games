class_name Ok011Exports
extends Node

@export var speed: float = 1.0
@export_range(0.0, 10.0, 0.1) var power: float = 1.0
@export_enum("Wei", "Shu", "Wu") var kingdom: int = 0
@export_flags("Fire", "Water") var elements: int = 0

@export_group("Paths")
@export_file("*.json") var data_path: String = ""
@export_node_path("Node3D") var focus_path: NodePath
@export_multiline var notes: String = ""

@export_subgroup("Look")
@export var tint: Color = Color.RED
@export_color_no_alpha var rim: Color = Color.WHITE
@export var skin_texture: Texture2D
@export var extra_nodes: Array[Node] = []

func summary() -> String:
	return "%s %s %s" % [speed, power, kingdom]
