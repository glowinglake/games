class_name Cb112Fetch
extends Node

func fetch() -> int:
	await get_tree().process_frame
	return 1

func run() -> void:
	var r: int = fetch()  # EXPECT: error await-misuse
	print(r)
