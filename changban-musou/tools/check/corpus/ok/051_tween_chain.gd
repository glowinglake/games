class_name Ok051Tween
extends Node3D

func slide(to: Vector3) -> void:
	var tw := create_tween()
	tw.tween_property(self, "position", to, 1.0).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_callback(queue_free)
