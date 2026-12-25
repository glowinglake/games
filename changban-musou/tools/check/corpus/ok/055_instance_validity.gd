class_name Ok055Valid
extends Node

func check(n: Node) -> bool:
	if not is_instance_valid(n):
		return false
	return not n.is_queued_for_deletion()
