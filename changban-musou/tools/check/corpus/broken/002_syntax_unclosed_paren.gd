class_name Cb002SpawnPoint
extends Marker3D

var offset := Vector3(1.0, 2.0, 3.0  # EXPECT: error syntax
var tag: String = "spawn"

func _ready() -> void:
	print(offset, tag)
