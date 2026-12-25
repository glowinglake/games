class_name Cb022Spawner
extends Node

var spawned: int = 0

func spawn(n: int) -> void:
	for i in n:
		make_enemy(i)  # EXPECT: error unknown-function
		spawned += 1
