class_name Sfx
extends Node
## Test double of Sfx (scripts/audio/sfx.gd). Records every play() key. One level deeper than the real file, so the loader prefers it.

var keys: Array = []

func play(key: String, _db := 0.0, _vary := 0.1) -> void:
	keys.append(key)
