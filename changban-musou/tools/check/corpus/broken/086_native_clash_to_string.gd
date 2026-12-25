class_name Cb086Label
extends RefCounted

func to_string() -> String:  # EXPECT: error native-clash
	return "label"
