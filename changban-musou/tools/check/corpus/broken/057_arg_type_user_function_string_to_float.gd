class_name Cb057Boost
extends RefCounted

func boost(power: float) -> float:
	return power * 2.0

func run(label_text: String) -> float:
	return boost(label_text)  # EXPECT: error arg-type
