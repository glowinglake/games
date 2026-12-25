class_name Music
extends Node
## Test double of Music (scripts/audio/music.gd, docs/SOUND_KEYS.md). It sits in a folder one level deeper than the real file,
## so the loader of tools/ui prefers it. Records every play_track() id.

static var _shared: Music = null
## Track ids in the order they were played.
static var played: Array = []
## Ids that this double does not know: play_track() prints nothing and plays nothing (like the real one, which warns once).
static var missing: Array = []

static func shared(_tree: SceneTree) -> Music:
	if _shared == null or not is_instance_valid(_shared):
		_shared = Music.new()
	return _shared

func play_track(id: String) -> void:
	if missing.has(id):
		return
	played.append(id)
