class_name Cb131Loader
extends RefCounted

func load_it() -> Resource:
	var path := "res://icon.svg"
	return preload(path)  # EXPECT: error bad-path
