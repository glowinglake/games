class_name Cb025Machine
extends Node

enum State { IDLE, RUN, JUMP }

var state: State = State.IDLE

func fall() -> void:
	state = State.FALL  # EXPECT: error enum-misuse
