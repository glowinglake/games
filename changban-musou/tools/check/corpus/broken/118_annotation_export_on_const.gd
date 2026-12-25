class_name Cb118Limit
extends Node

@export const LIMIT: int = 10  # EXPECT: error annotation-misuse

func limit() -> int:
	return LIMIT
