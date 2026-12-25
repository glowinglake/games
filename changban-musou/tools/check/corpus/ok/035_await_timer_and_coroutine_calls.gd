class_name Ok035Await
extends Node

func wait_a_bit() -> void:
	await get_tree().create_timer(0.1).timeout
	print("waited")

func run() -> int:
	await wait_a_bit()
	await get_tree().process_frame
	var frame: Variant = await get_tree().create_timer(0.0).timeout
	print(frame)
	return 1
