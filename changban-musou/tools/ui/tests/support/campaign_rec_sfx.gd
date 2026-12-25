class_name CampaignRecSfx
extends Node
## Test sound player for the campaign screens: records the keys that UiSound.play() sends.

var keys: Array = []

func play(key: String, _db: float, _vary: float) -> void:
	keys.append(key)

func count(key: String) -> int:
	var n := 0
	for k in keys:
		if k == key:
			n += 1
	return n
