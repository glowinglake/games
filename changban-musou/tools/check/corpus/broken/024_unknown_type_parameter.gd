class_name Cb024Healer
extends Node

func heal(target: Wibble, amount: int) -> int:  # EXPECT: error unknown-type
	return amount
