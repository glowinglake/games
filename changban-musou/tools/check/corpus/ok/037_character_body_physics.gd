class_name Ok037Body
extends CharacterBody3D

const SPEED: float = 5.0

func _physics_process(delta: float) -> void:
	var input := Input.get_vector("left", "right", "forward", "back")
	var dir := Vector3(input.x, 0.0, input.y)
	velocity.x = dir.x * SPEED
	velocity.z = dir.z * SPEED
	if not is_on_floor():
		velocity.y -= 9.8 * delta
	move_and_slide()
