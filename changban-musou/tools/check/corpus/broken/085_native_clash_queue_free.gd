class_name Cb085Cleaner
extends Node

func queue_free() -> void:  # EXPECT: error native-clash
	print("custom free")
