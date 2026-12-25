class_name SettingsSfxLog
extends Node
## Test stand-in for the App's Sfx node: UiSound.play() calls play(key, db, vary) and this keeps the keys.

var keys: Array[String] = []

func play(key: String, _db := 0.0, _vary := 0.0) -> void:
	keys.append(key)

func count(key: String) -> int:
	var n := 0
	for k in keys:
		if k == key:
			n += 1
	return n
