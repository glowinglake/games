class_name Music
extends Node
## Background music. One shared node (Music.shared(get_tree())), which lives in the root and survives scene changes.
##   play_track(id, fade := 1.2)   plays a track from assets/audio/music (battle tracks have a calm and an intense layer);
##                                 a running track fades out while the new one fades in (equal power)
##   stop(fade := 1.0)             fades out and stops
##   set_intensity(x)              0 = calm layer, 1 = intense layer; the two layers run in sync and cross-fade (equal power)
##   stinger(id, db := 0.0)        a short one-shot on top; the music ducks under it
## Loops are gapless (the Ogg files are read straight from disk, with the loop flag and loop point from manifest.json).
## The two layers of a track play inside ONE AudioStreamSynchronized, so they cannot drift apart.
## While the tree is paused the music is muffled and a little quieter, and plays on.
## Files are loaded on a worker thread, so changing a track never stalls a frame.

const DIR := "res://assets/audio/music/"
const MAX_DECKS := 3
const KEEP := 4                      # loaded tracks kept in memory
const INT_ATTACK := 0.9              # seconds the intensity needs to rise (time constant)
const INT_RELEASE := 3.0             # ... and to fall

signal track_changed(id: String)

static var _shared: Music = null
static var _man: Dictionary = {}
static var _man_loaded := false

class Deck extends RefCounted:
	var player: AudioStreamPlayer = null
	var sync: AudioStreamSynchronized = null
	var layers := 1
	var id := ""
	var g := 0.0                    # 0..1 progress of the fade
	var target := 0.0               # 1 fading in, 0 fading out
	var rate := 1.0
	var active := false
	var loop := true

var intensity := 0.0                # smoothed value (Sfx reads it for the crowd bed)
var track := ""                     # the id that was asked for last
var _target_int := 0.0
var _decks: Array[Deck] = []
var _stingers: Array[AudioStreamPlayer] = []
var _st_left := 0.0
var _st_duck := 0.0                 # dB, <= 0
var _muffle := 0.0
var _streams: Dictionary = {}       # id -> Array of AudioStreamOggVorbis
var _order: Array[String] = []      # most recently used last
var _jobs: Dictionary = {}          # id -> task id
var _want := {}                     # {"id","fade"} waiting for its files
var _warned: Dictionary = {}
var _mutex := Mutex.new()
var _done: Dictionary = {}          # id -> Array (written by the worker, under _mutex)

## The shared music node. Safe to call in _ready (the node enters the tree at the end of the frame).
static func shared(tree: SceneTree) -> Music:
	if _shared != null and is_instance_valid(_shared):
		return _shared
	_shared = Music.new()
	_shared.name = "Music"
	tree.root.add_child.call_deferred(_shared)
	return _shared

## The shared node when it exists, else null (never creates it).
static func peek() -> Music:
	return _shared if _shared != null and is_instance_valid(_shared) else null

static func track_ids() -> Array:
	_load_manifest()
	return _man.keys()

static func _load_manifest() -> void:
	if _man_loaded:
		return
	_man_loaded = true
	var f := FileAccess.open(DIR + "manifest.json", FileAccess.READ)
	if f == null:
		return
	var d: Variant = JSON.parse_string(f.get_as_text())
	if d is Dictionary:
		_man = d

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	AudioBus.ensure()
	_load_manifest()
	for i in MAX_DECKS:
		var d := Deck.new()
		d.player = AudioStreamPlayer.new()
		d.player.bus = "Music"
		d.player.volume_db = -80.0
		add_child(d.player)
		_decks.append(d)
	for i in 2:
		var s := AudioStreamPlayer.new()
		s.bus = "Music"
		add_child(s)
		_stingers.append(s)
	if _want.size() > 0:
		var w := _want
		_want = {}
		play_track(String(w["id"]), float(w["fade"]))

func _exit_tree() -> void:
	for id in _jobs.keys():
		WorkerThreadPool.wait_for_task_completion(int(_jobs[id]))
	_jobs.clear()

# ------------------------------------------------------------------ files

## Which files a track has: [] when none. Layered tracks give [calm, int], single tracks [file].
static func _files(id: String) -> Array[String]:
	var out: Array[String] = []
	if FileAccess.file_exists(DIR + id + "_calm.ogg") and FileAccess.file_exists(DIR + id + "_int.ogg"):
		out.append(DIR + id + "_calm.ogg")
		out.append(DIR + id + "_int.ogg")
	elif FileAccess.file_exists(DIR + id + ".ogg"):
		out.append(DIR + id + ".ogg")
	return out

func has_track(id: String) -> bool:
	return _files(id).size() > 0

## A track that exists: the id itself, else (for a missing battle_NN) the nearest battle track, else "".
func _resolve(id: String) -> String:
	if has_track(id):
		return id
	var alt := ""
	if id.begins_with("battle_"):
		var want := int(id.substr(7))
		var best := 99
		for n in range(1, 11):
			var cand := "battle_%02d" % n
			if has_track(cand) and absi(n - want) < best:
				best = absi(n - want)
				alt = cand
	if not _warned.has(id):
		_warned[id] = true
		print("Music: no files for track '", id, "'", (", using " + alt) if alt != "" else "")
	return alt

func _load_job(id: String, paths: Array[String]) -> void:
	var out: Array = []
	for p in paths:
		var s := AudioStreamOggVorbis.load_from_file(p)
		out.append(s)
	_mutex.lock()
	_done[id] = out
	_mutex.unlock()

func _request(id: String) -> void:
	if _streams.has(id) or _jobs.has(id):
		return
	var tid := WorkerThreadPool.add_task(_load_job.bind(id, _files(id)), false, "music " + id)
	_jobs[id] = tid

func _collect() -> void:
	_mutex.lock()
	var ready_ids := _done.keys()
	var batch: Dictionary = _done.duplicate()
	_done.clear()
	_mutex.unlock()
	for id in ready_ids:
		if _jobs.has(id):
			WorkerThreadPool.wait_for_task_completion(int(_jobs[id]))
			_jobs.erase(id)
		var arr: Array = batch[id]
		var ok := arr.size() > 0
		for s in arr:
			if s == null:
				ok = false
		if ok:
			_streams[id] = arr
			_order.erase(id)
			_order.append(id)
		else:
			print("Music: could not read the files of '", id, "'")
	while _order.size() > KEEP:
		var old: String = _order.pop_front()
		var in_use := false
		for d in _decks:
			if d.active and d.id == old:
				in_use = true
		if in_use:
			_order.append(old)
			break
		_streams.erase(old)

# ------------------------------------------------------------------ playing

## Starts a track (ids: docs/SOUND_KEYS.md section 3). The same id again does nothing. fade = seconds of the cross-fade.
func play_track(id: String, fade := 1.2) -> void:
	if id == "":
		return
	if not is_inside_tree():
		_want = {"id": id, "fade": fade}
		track = id
		return
	if id == track and _current() != null and _current().target > 0.0:
		return
	var real := _resolve(id)
	if real == "":
		return
	track = id
	if real != id and _current() != null and _current().id == real:
		return
	_want = {"id": real, "fade": fade}
	_request(real)
	_begin_if_ready()

func stop(fade := 1.0) -> void:
	track = ""
	_want = {}
	for d in _decks:
		if d.active:
			d.target = 0.0
			d.rate = 1.0 / maxf(fade, 0.02)
	if fade <= 0.0:
		for d in _decks:
			if d.active:
				_halt(d)

## The id of the track that plays (or fades in) now, "" when none. For tests and the HUD.
func current_id() -> String:
	var d := _current()
	return d.id if d != null else ""

## How many tracks are audible (2 while one fades out under a new one).
func deck_count() -> int:
	var n := 0
	for d in _decks:
		if d.active:
			n += 1
	return n

func is_playing() -> bool:
	for d in _decks:
		if d.active and d.target > 0.0 and d.player.playing:
			return true
	return false

func set_intensity(x: float) -> void:
	_target_int = clampf(x, 0.0, 1.0)

## One-shot music on top of the running track (stinger_musou, stinger_officer, stinger_base ...).
func stinger(id: String, db := 0.0) -> void:
	if not is_inside_tree() or not FileAccess.file_exists(DIR + id + ".ogg"):
		return
	var s := AudioStreamOggVorbis.load_from_file(DIR + id + ".ogg")
	if s == null:
		return
	var p: AudioStreamPlayer = _stingers[0] if not _stingers[0].playing else _stingers[1]
	p.stream = s
	p.volume_db = db
	p.play()
	_st_left = maxf(_st_left, s.get_length() - 0.3)

func _current() -> Deck:
	var best: Deck = null
	for d in _decks:
		if d.active and d.target > 0.0:
			best = d
	return best

func _begin_if_ready() -> void:
	if _want.size() == 0:
		return
	var id := String(_want["id"])
	if not _streams.has(id):
		return
	var fade := float(_want["fade"])
	_want = {}
	var d: Deck = null
	for c in _decks:
		if not c.active:
			d = c
			break
	if d == null:                                   # all decks busy: take the one that fades out the most
		var low := 2.0
		for c in _decks:
			if c.target <= 0.0 and c.g < low:
				low = c.g
				d = c
		if d == null:
			d = _decks[0]
		_halt(d)
	# the old tracks fade out
	for c in _decks:
		if c.active and c != d:
			c.target = 0.0
			c.rate = 1.0 / maxf(fade, 0.02)
	var arr: Array = _streams[id]
	var man: Dictionary = _man.get(id, {})
	var looping := bool(man.get("loop", true))
	for s in arr:
		var o := s as AudioStreamOggVorbis
		o.loop = looping
		o.loop_offset = float(man.get("loop_start", 0.0))
	intensity = _target_int                         # a new track starts at the intensity that is asked for now, not at the old smoothed value
	d.id = id
	d.layers = arr.size()
	d.loop = looping
	if arr.size() > 1:
		d.sync = AudioStreamSynchronized.new()
		d.sync.stream_count = arr.size()
		for i in arr.size():
			d.sync.set_sync_stream(i, arr[i])
		d.player.stream = d.sync
	else:
		d.sync = null
		d.player.stream = arr[0]
	d.g = 0.0
	d.target = 1.0
	d.rate = 1.0 / maxf(fade, 0.02)
	d.active = true
	d.player.volume_db = -80.0
	_layer_mix(d)
	d.player.play(0.0)
	_order.erase(id)
	_order.append(id)
	track_changed.emit(id)

func _halt(d: Deck) -> void:
	d.player.stop()
	d.player.stream = null
	d.sync = null
	d.active = false
	d.g = 0.0
	d.target = 0.0
	d.id = ""

## Layer volumes of a deck from the intensity: equal power cross-fade between calm and intense.
func _layer_mix(d: Deck) -> void:
	if d.sync == null:
		return
	var x := intensity
	var a := cos(x * PI * 0.5)
	var b := sin(x * PI * 0.5)
	d.sync.set_sync_stream_volume(0, -80.0 if a < 0.001 else linear_to_db(a))
	d.sync.set_sync_stream_volume(1, -80.0 if b < 0.001 else linear_to_db(b))

func _process(dt: float) -> void:
	_collect()
	_begin_if_ready()
	# intensity: quick up, slow down
	var tau := INT_ATTACK if _target_int > intensity else INT_RELEASE
	intensity = lerpf(intensity, _target_int, 1.0 - exp(-dt / tau))
	# stinger duck
	if _st_left > 0.0:
		_st_left -= dt
		_st_duck = move_toward(_st_duck, -4.5, dt * 60.0)
	else:
		_st_duck = move_toward(_st_duck, 0.0, dt * 10.0)
	for d in _decks:
		if not d.active:
			continue
		d.g = move_toward(d.g, d.target, dt * d.rate)
		if d.target <= 0.0 and d.g <= 0.0:
			_halt(d)
			continue
		if not d.player.playing and d.target > 0.0 and not d.loop:
			_halt(d)                                    # a one-shot track ended
			continue
		var amp := sin(d.g * PI * 0.5)
		d.player.volume_db = -80.0 if amp < 0.0005 else linear_to_db(amp) + _st_duck
		_layer_mix(d)
	# pause: muffle and a little lower
	var want := 1.0 if get_tree().paused else 0.0
	var m := move_toward(_muffle, want, dt * 4.0)
	if m != _muffle:
		_muffle = m
		AudioBus.set_music_muffle(_muffle)
		AudioBus.music_offset_db = -4.0 * _muffle
		AudioBus.refresh_music()
