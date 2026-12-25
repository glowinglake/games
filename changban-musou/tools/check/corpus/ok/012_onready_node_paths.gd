class_name Ok012Onready
extends Node

@onready var body := $Body as Node3D
@onready var label: Label = %Title
@onready var cam: Camera3D = $Rig/Arm/Camera
@onready var named: Node = get_node("Rig")

func _ready() -> void:
	print(body, label, cam, named)
