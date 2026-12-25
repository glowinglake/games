extends "res://scripts/does_not_exist/missing_base.gd"  # EXPECT: error bad-path

func ping() -> void:
	print("ping")
