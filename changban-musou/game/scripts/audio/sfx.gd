class_name Sfx
extends Node
## Sound effects: voice pool with priorities, per key limits, random pitch and level, flat or 3D playback, loops, ambience,
## and the ducking of the music on big hits. Sounds are WAV files built by tools/audio/build_sfx.py (assets/audio/sfx/,
## index = manifest.json). They are read from disk by this script, so no Godot import is needed.
##
##   play(key, db := 0.0, vary := 0.1, pitch := 0.0)             flat, centred (the player's own sounds, UI)
##   play_at(key, pos, db := 0.0, vary := 0.1, pitch := 0.0)     3D: pans, falls off with distance (silent at 70 m)
##   play_voice(kind, gender := "m", db := 0.0, pitch := 0.0)    = play("vox_<gender>_<kind>")
##   musou_loop_start(flavor) / musou_loop_stop(fade)            energy bed under a musou cast
##   ambience(id, fade := 2.0)                                   map ambience ("" stops); also starts the battle crowd bed
##   loop_start(key, db, fade, id) / loop_stop(id, fade)         any loop key
##   duck_music(db, hold, release)                               lower the music for a moment
##   weather(kind, fade)                                         rain loop and distant thunder
##   low_health(frac)                                            heartbeat below 30 % health (call every frame)
## Keys: docs/SOUND_KEYS.md. An unknown key prints one warning and plays nothing.

const DIR := "res://assets/audio/sfx/"
const POOL_2D := 40
const POOL_3D := 56
const FAR := 70.0                 # metres: the 3D range
const UNIT := 14.0                # metres: full volume inside
const FADE_STEAL := 0.012         # seconds: a stolen voice fades out instead of clicking
const MAX_STARTS_PER_FRAME := 28
const VOICE_SOFT_CAP := 4         # voices on the Voice bus: above this only hero voices and officers (prio 2+) start
const VOICE_HARD_CAP := 7         # ... and above this nothing but critical sounds
const VOICE_GAP := 0.08           # seconds between two unimportant voice starts (a battle is not a crowd of overlapping shouts)
const WARM_PER_FRAME := 6         # files read per frame while the cache warms up
const WARM_GROUPS: Array[String] = ["hit", "swing", "guard", "body", "ranged", "move", "voice", "ui"]   # used all the time; the rest loads on first use

## Shared by all Sfx nodes (the App one and the Battle one).
static var _man: Dictionary = {}
static var _alias: Dictionary = {}
static var _cache: Dictionary = {}
static var _warned: Dictionary = {}
static var _loaded := false
# Music ducking, shared by all Sfx nodes
static var _duck_t := 0.0         # hold time left
static var _duck_target := 0.0
static var _duck_cur := 0.0
static var _duck_rel := 0.9
static var _bed_target := 0.0
static var _bed_db := 0.0

class Voice extends RefCounted:
	var p2: AudioStreamPlayer = null
	var p3: AudioStreamPlayer3D = null
	var key := ""
	var prio := 0
	var t0 := 0.0
	var end := 0.0                  # time the sound ends
	var db := 0.0
	var fade := -1.0                # seconds of the fade-out that are left (< 0: not fading)
	var fade_len := 0.012
	var on_voice_bus := false
	var busy := false

	func begin_fade(sec: float) -> void:
		fade_len = maxf(sec, 0.002)
		fade = fade_len

	func playing() -> bool:
		return p2.playing if p2 != null else p3.playing

	func set_db(v: float) -> void:
		if p2 != null:
			p2.volume_db = v
		else:
			p3.volume_db = v

	func halt() -> void:
		if p2 != null:
			p2.stop()
		else:
			p3.stop()
		busy = false
		fade = -1.0

var _v2: Array[Voice] = []
var _v3: Array[Voice] = []
var _last_t: Dictionary = {}
var _last_var: Dictionary = {}
var _rng := RandomNumberGenerator.new()
var _started_frame := 0
var _frame := -1
var _loops: Dictionary = {}
var _lp_free: Array[AudioStreamPlayer] = []
var _amb_id := ""
var _crowd_on := false
var _warm: Array[String] = []
var _active := 0
var _bed_owner := false
var _hb_next := 0.0
var _weather := ""
var _thunder_t := 0.0
var _nvoice_now := 0
var _recent: Array = []           # start times of the last 0.3 s
var _nvoice := 0                  # busy voices on the Voice bus
var _last_voice_t := -9.0
var _ok := false
var stat := {"played": 0, "dropped_rate": 0, "dropped_full": 0, "stolen": 0, "culled": 0, "unknown": 0}
var key_stat: Dictionary = {}     # key -> [played, dropped] (for tests and tuning)

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_rng.randomize()
	AudioBus.ensure()
	_load_manifest()
	for i in POOL_2D:
		var p := AudioStreamPlayer.new()
		p.bus = "SFX"
		add_child(p)
		var v := Voice.new()
		v.p2 = p
		_v2.append(v)
	for i in POOL_3D:
		var q := AudioStreamPlayer3D.new()
		q.bus = "SFX"
		q.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		q.unit_size = UNIT
		q.max_db = 0.0
		q.max_distance = FAR
		q.attenuation_filter_cutoff_hz = 7500.0
		q.attenuation_filter_db = -18.0
		q.panning_strength = 1.2
		add_child(q)
		var v3 := Voice.new()
		v3.p3 = q
		_v3.append(v3)
	_ok = _loaded
	_queue_warm()

func _exit_tree() -> void:
	if _bed_owner:                       # a Battle freed during a musou cast must not leave the music ducked
		_bed_target = 0.0
		_bed_owner = false
	for id in _loops.keys():
		var p: AudioStreamPlayer = _loops[id]["p"]
		if is_instance_valid(p):
			p.stop()
	_loops.clear()

# ------------------------------------------------------------------ manifest and streams

static func _load_manifest() -> void:
	if _loaded:
		return
	var f := FileAccess.open(DIR + "manifest.json", FileAccess.READ)
	if f == null:
		print("Sfx: no sound index at ", DIR, "manifest.json (run tools/audio/build_sfx.py)")
		return
	var d: Variant = JSON.parse_string(f.get_as_text())
	if d is Dictionary:
		_man = (d as Dictionary).get("keys", {})
		_alias = (d as Dictionary).get("alias", {})
		_loaded = true

func has_key(key: String) -> bool:
	return _man.has(_alias.get(key, key))

func key_count() -> int:
	return _man.size()

func keys() -> Array:
	return _man.keys()

func entry(key: String) -> Dictionary:
	return _man.get(_alias.get(key, key), {})

## .wav (short sounds, 16 bit PCM) or .ogg (longer than 2 s), read from disk without import. null when the file is unusable.
static func load_sound(path: String) -> AudioStream:
	if path.ends_with(".ogg"):
		return AudioStreamOggVorbis.load_from_file(path)
	return load_wav(path)

## Reads a 16 bit PCM .wav into an AudioStreamWAV (no import needed). null when the file is unusable.
static func load_wav(path: String) -> AudioStreamWAV:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return null
	var b: PackedByteArray = f.get_buffer(f.get_length())
	if b.size() < 44 or b.slice(0, 4).get_string_from_ascii() != "RIFF" or b.slice(8, 12).get_string_from_ascii() != "WAVE":
		return null
	var pos := 12
	var ch := 1
	var rate := 44100
	var bits := 16
	var data_at := -1
	var data_n := 0
	while pos + 8 <= b.size():
		var id := b.slice(pos, pos + 4).get_string_from_ascii()
		var n := int(b.decode_u32(pos + 4))
		if id == "fmt ":
			ch = int(b.decode_u16(pos + 10))
			rate = int(b.decode_u32(pos + 12))
			bits = int(b.decode_u16(pos + 22))
		elif id == "data":
			data_at = pos + 8
			data_n = mini(n, b.size() - data_at)
			break
		pos += 8 + n + (n & 1)
	if data_at < 0 or bits != 16 or ch < 1 or ch > 2:
		return null
	var s := AudioStreamWAV.new()
	s.format = AudioStreamWAV.FORMAT_16_BITS
	s.mix_rate = rate
	s.stereo = ch == 2
	s.data = b.slice(data_at, data_at + data_n)
	return s

func _streams(key: String) -> Array:
	if _cache.has(key):
		return _cache[key]
	var e: Dictionary = _man[key]
	var out: Array = []
	for fn in e["files"]:
		var s: AudioStream = load_sound(DIR + String(fn))
		if s == null:
			continue
		if bool(e["loop"]):
			if s is AudioStreamWAV:
				var w := s as AudioStreamWAV
				w.loop_mode = AudioStreamWAV.LOOP_FORWARD
				w.loop_begin = 0
				w.loop_end = w.data.size() >> (2 if w.stereo else 1)
			elif s is AudioStreamOggVorbis:
				(s as AudioStreamOggVorbis).loop = true
				(s as AudioStreamOggVorbis).loop_offset = 0.0
		out.append(s)
	_cache[key] = out
	return out

func _queue_warm() -> void:
	_warm.clear()
	for k in _man.keys():
		if not _cache.has(k) and WARM_GROUPS.has(String(_man[k]["group"])) and not bool(_man[k]["loop"]):
			_warm.append(String(k))

# ------------------------------------------------------------------ playing

## Flat, centred playback. vary 0..1 scales the random pitch and level (0.1 = a little). pitch in semitones.
func play(key: String, db := 0.0, vary := 0.1, pitch := 0.0) -> void:
	_start(key, db, vary, pitch, null)

## Positional playback (pans and falls off with the distance to the camera). Keys that are not positional play flat.
func play_at(key: String, pos: Vector3, db := 0.0, vary := 0.1, pitch := 0.0) -> void:
	_start(key, db, vary, pitch, pos)

func play_voice(kind: String, gender := "m", db := 0.0, pitch := 0.0) -> void:
	_start("vox_%s_%s" % [gender, kind], db, 0.15, pitch, null)

func _resolve(key: String) -> String:
	var k: String = _alias.get(key, key)
	if _man.has(k):
		return k
	if not _warned.has(key):
		_warned[key] = true
		print("Sfx: unknown sound key '", key, "'")
	stat["unknown"] += 1
	return ""

func _listener_pos() -> Variant:
	var vp := get_viewport()
	if vp != null:
		var cam := vp.get_camera_3d()
		if cam != null:
			return cam.global_position
	return null

func _start(key: String, db: float, vary: float, pitch: float, pos: Variant) -> bool:
	if not _ok or not is_inside_tree():
		return false
	var ok := _start2(key, db, vary, pitch, pos)
	var ks: Array = key_stat.get(key, [0, 0])
	ks[0 if ok else 1] += 1
	key_stat[key] = ks
	return ok

func _start2(key: String, db: float, vary: float, pitch: float, pos: Variant) -> bool:
	var k := _resolve(key)
	if k == "":
		return false
	var e: Dictionary = _man[k]
	if bool(e["loop"]):
		loop_start(k, db, 0.05, "")
		return true
	var now := Time.get_ticks_msec() * 0.001
	var frame := Engine.get_process_frames()
	if frame != _frame:
		_frame = frame
		_started_frame = 0
	var prio := int(e["prio"])
	# rate limits: per key gap and per frame budget (critical sounds ignore both)
	if prio < 3:
		if now - float(_last_t.get(k, -9.0)) < float(e["gap"]):
			stat["dropped_rate"] += 1
			return false
		if _started_frame >= MAX_STARTS_PER_FRAME and prio < 2:
			stat["dropped_rate"] += 1
			return false
	var on_vbus := String(e["bus"]) == "Voice"
	if on_vbus and prio < 3:
		if _nvoice >= VOICE_HARD_CAP or (prio < 2 and (_nvoice >= VOICE_SOFT_CAP or now - _last_voice_t < VOICE_GAP)):
			stat["dropped_rate"] += 1
			return false
	var spatial := pos is Vector3 and bool(e["spatial"])
	var dist := 0.0
	if spatial:
		var lp: Variant = _listener_pos()
		if lp is Vector3:
			dist = (lp as Vector3).distance_to(pos as Vector3)
			if dist > FAR * 0.96:
				stat["culled"] += 1
				return false
	var streams: Array = _streams(k)
	if streams.is_empty():
		return false
	# level: caller + key trim + random + a little less for each crowded voice (so the limiter stays quiet)
	var vv := float(e["vv"]) * vary * 6.0
	var gain := db + float(e["trim"]) + (_rng.randf_range(-vv, vv) if vv > 0.0 else 0.0)
	# many starts in a short time (a crowd fight): the unimportant ones get a little quieter, so the limiter stays calm
	while _recent.size() > 0 and now - float(_recent[0]) > 0.3:
		_recent.pop_front()
	_recent.append(now)
	if prio <= 1:
		gain -= minf(5.0, 0.4 * maxf(0.0, float(_recent.size()) - 6.0))
	if gain < -62.0:
		return false
	# per key polyphony: at the limit the oldest voice of the key fades out
	var pool: Array[Voice] = _v3 if spatial else _v2
	var same := 0
	var oldest: Voice = null
	for v in pool:
		if v.busy and v.key == k and v.fade < 0.0:
			same += 1
			if oldest == null or v.t0 < oldest.t0:
				oldest = v
	if same >= int(e["voices"]) and oldest != null:
		oldest.begin_fade(FADE_STEAL)
		stat["stolen"] += 1
	var vc := _alloc(pool, prio, now)
	if vc == null:
		stat["dropped_full"] += 1
		return false
	# variation: never the same file twice in a row
	var idx := 0
	if streams.size() > 1:
		idx = _rng.randi() % streams.size()
		if idx == int(_last_var.get(k, -1)):
			idx = (idx + 1 + _rng.randi() % (streams.size() - 1)) % streams.size()
	_last_var[k] = idx
	var pv := float(e["pv"]) * vary * 16.0
	var st := pitch + (_rng.randf_range(-pv, pv) if pv > 0.0 else 0.0)
	var pscale := pow(2.0, st / 12.0)
	vc.key = k
	vc.prio = prio
	vc.t0 = now
	vc.end = now + (streams[idx] as AudioStream).get_length() / pscale
	vc.db = gain
	vc.fade = -1.0
	vc.busy = true
	vc.on_voice_bus = on_vbus
	if on_vbus:
		_nvoice += 1
		_last_voice_t = now
	var bus := String(e["bus"])
	if vc.p2 != null:
		vc.p2.bus = bus
		vc.p2.stream = streams[idx]
		vc.p2.volume_db = gain
		vc.p2.pitch_scale = pscale
		vc.p2.play()
	else:
		vc.p3.bus = bus
		vc.p3.stream = streams[idx]
		vc.p3.global_position = pos as Vector3
		vc.p3.volume_db = gain
		vc.p3.pitch_scale = pscale
		vc.p3.play()
	_last_t[k] = now
	_started_frame += 1
	_active += 1
	stat["played"] += 1
	var dk := float(e["duck"])
	if dk < 0.0 and gain > -14.0 and dist < 30.0:
		duck_music(dk * clampf(1.0 + gain / 14.0, 0.3, 1.0), 0.16, 0.8)
	return true

## A free voice, else the least important one that may be replaced; null when the sound has to be dropped.
func _alloc(pool: Array[Voice], prio: int, now: float) -> Voice:
	var worst: Voice = null
	var worst_score := 1e9
	for v in pool:
		if not v.busy:
			return v
		if v.fade >= 0.0:
			continue
		var score := float(v.prio) * 100.0 + maxf(0.0, v.end - now)     # unimportant first, then the one that ends soonest (quiet tail)
		if score < worst_score:
			worst_score = score
			worst = v
	if worst == null:
		return null
	var left := worst.end - now
	if prio >= 3 or worst.prio < prio or (worst.prio == prio and left < 0.35):
		worst.halt()          # the victim is an unimportant one or about to end: its tail is quiet
		stat["stolen"] += 1
		return worst
	return null

# ------------------------------------------------------------------ loops

## Starts a looping key on its own player. id names the loop (default: the key); a running loop with the same id is replaced.
func loop_start(key: String, db := 0.0, fade := 0.12, id := "") -> void:
	if not _ok or not is_inside_tree():
		return
	var k := _resolve(key)
	if k == "":
		return
	var streams: Array = _streams(k)
	if streams.is_empty():
		return
	if id == "":
		id = k
	if _loops.has(id):
		loop_stop(id, 0.05)
	var p: AudioStreamPlayer = null
	if _lp_free.size() > 0:
		p = _lp_free.pop_back()
	else:
		p = AudioStreamPlayer.new()
		add_child(p)
	var e: Dictionary = _man[k]
	var s: AudioStream = streams[_rng.randi() % streams.size()]
	p.bus = String(e["bus"])
	p.stream = s
	p.pitch_scale = 1.0
	p.volume_db = -60.0
	var start := 0.0
	if String(e["group"]) == "ambience":
		start = _rng.randf() * maxf(0.0, s.get_length() - 0.2)
	p.play(start)
	_loops[id] = {"p": p, "g": 0.0, "t": 1.0, "rate": 1.0 / maxf(fade, 0.01), "db": db + float(e["trim"]), "key": k}

## Fades a loop out (fade 0 stops it at once).
func loop_stop(id: String, fade := 0.2) -> void:
	if not _loops.has(id):
		return
	var l: Dictionary = _loops[id]
	_loops.erase(id)
	if fade <= 0.0:
		var p: AudioStreamPlayer = l["p"]
		p.stop()
		_lp_free.append(p)
		return
	l["t"] = 0.0
	l["rate"] = 1.0 / fade
	_loops["~%s~%d" % [id, Time.get_ticks_usec()]] = l      # a private id, so that the same id can start again at once

func loop_set_db(id: String, db: float) -> void:
	if _loops.has(id):
		var l: Dictionary = _loops[id]
		l["db"] = db + float(_man[l["key"]]["trim"])

func has_loop(id: String) -> bool:
	return _loops.has(id)

## Heartbeat under low health: call it every frame with the player's health 0..1. Below 0.3 it beats (faster and louder when lower).
func low_health(frac: float) -> void:
	if frac >= 0.3 or frac <= 0.0:
		return
	var now := Time.get_ticks_msec() * 0.001
	if now < _hb_next:
		return
	var k := frac / 0.3
	_hb_next = now + lerpf(0.5, 1.1, k)
	play("low_health", lerpf(2.0, -5.0, k), 0.0)

func musou_loop_start(flavor := "blade") -> void:
	var k := "musou_loop_" + flavor
	if not _man.has(k):
		k = "musou_loop_blade"
	loop_start(k, 0.0, 0.1, "musou")

func musou_loop_stop(fade := 0.1) -> void:
	loop_stop("musou", fade)

## Map ambience (ids amb_*). "" stops it. A battle also gets the crowd roar bed, which follows the music intensity.
func ambience(id: String, fade := 2.0) -> void:
	if id == _amb_id:
		return
	_amb_id = id
	loop_stop("amb", fade)
	if id == "":
		loop_stop("crowd", fade)
		_crowd_on = false
		return
	loop_start(id, 0.0, fade, "amb")
	if not _crowd_on and _man.has("crowd_roar_loop"):
		_crowd_on = true
		loop_start("crowd_roar_loop", -8.0, fade, "crowd")

## Weather sound. "rain" starts the rain loop and, now and then, a distant roll of thunder. Everything else ("clear", "snow", "fog", "") stops it.
## Call it from the Battle when the map starts (map.weather) and when a campaign event changes the weather.
func weather(kind: String, fade := 3.0) -> void:
	if kind == _weather:
		return
	_weather = kind
	loop_stop("weather", fade)
	if kind == "rain":
		loop_start("amb_rain", 0.0, fade, "weather")
		_thunder_t = _rng.randf_range(10.0, 25.0)

# ------------------------------------------------------------------ music ducking and bookkeeping

## Lowers the music by db (negative) for `hold` seconds, then lets it come back in `release` seconds.
func duck_music(db := -8.0, hold := 0.4, release := 0.9) -> void:
	if _duck_t > 0.0:
		_duck_target = minf(_duck_target, db)
	else:
		_duck_target = db
	_duck_t = maxf(_duck_t, hold)
	_duck_rel = maxf(release, 0.05)

func stop_all(fade := 0.0) -> void:
	for v in _v2:
		_stop_voice(v, fade)
	for v in _v3:
		_stop_voice(v, fade)
	for id in _loops.keys():
		loop_stop(String(id), fade)

func _stop_voice(v: Voice, fade: float) -> void:
	if v.busy:
		if fade > 0.0:
			v.begin_fade(fade)
		else:
			v.halt()

func active_voices() -> int:
	return _active

func _process(dt: float) -> void:
	var n := 0
	_nvoice_now = 0
	for v in _v2:
		n += _tick_voice(v, dt)
	for v in _v3:
		n += _tick_voice(v, dt)
	_active = n
	_nvoice = _nvoice_now
	_tick_loops(dt)
	if _weather == "rain":
		_thunder_t -= dt
		if _thunder_t <= 0.0:
			_thunder_t = _rng.randf_range(25.0, 60.0)
			play("thunder_roll", -8.0, 0.1)
	if AudioBus.new_frame():
		_tick_duck(dt)
	# cache warm-up: a few files per frame, so that the first fight does not read the disk
	var w := 0
	while w < WARM_PER_FRAME and _warm.size() > 0:
		var k: String = _warm.pop_back()
		if not _cache.has(k):
			_streams(k)
		w += 1

func _tick_voice(v: Voice, dt: float) -> int:
	if not v.busy:
		return 0
	if not v.playing():
		v.busy = false
		v.fade = -1.0
		return 0
	if v.on_voice_bus:
		_nvoice_now += 1
	if v.fade >= 0.0:
		v.fade -= dt
		if v.fade <= 0.0:
			v.halt()
			return 0
		v.set_db(v.db - 40.0 * (1.0 - v.fade / v.fade_len))
	return 1

func _tick_loops(dt: float) -> void:
	var intensity := 0.0
	var m := Music.peek()
	if m != null:
		intensity = m.intensity
	if _crowd_on and _loops.has("crowd"):
		var cl: Dictionary = _loops["crowd"]
		cl["db"] = lerpf(-8.0, 0.0, intensity) + float(_man["crowd_roar_loop"]["trim"])
	for id in _loops.keys():
		var l: Dictionary = _loops[id]
		var p: AudioStreamPlayer = l["p"]
		var g := float(l["g"])
		var t := float(l["t"])
		var step := dt * float(l["rate"])
		g = minf(g + step, t) if g < t else maxf(g - step, t)
		l["g"] = g
		if t <= 0.0 and g <= 0.001:
			p.stop()
			_lp_free.append(p)
			_loops.erase(id)
			continue
		p.volume_db = float(l["db"]) + (linear_to_db(maxf(g * g, 0.0001)) if g < 1.0 else 0.0)
	# a musou bed pulls the music down a little while it runs
	if _loops.has("musou"):
		_bed_target = -3.0 * float(_loops["musou"]["g"])
		_bed_owner = true
	elif _bed_owner:
		_bed_target = 0.0
		_bed_owner = false

static func _tick_duck(dt: float) -> void:
	# attack fast, hold, then release linearly in dB
	_bed_db = lerpf(_bed_db, _bed_target, clampf(dt * 6.0, 0.0, 1.0))
	if _duck_t > 0.0:
		_duck_t -= dt
		_duck_cur = move_toward(_duck_cur, _duck_target, dt * 220.0)
	else:
		_duck_target = 0.0
		_duck_cur = move_toward(_duck_cur, 0.0, dt * (absf(_duck_cur) / maxf(_duck_rel, 0.05) + 4.0))
	AudioBus.duck_db = maxf(-8.0, _duck_cur + _bed_db)       # never more than 8 dB: the music stays there
	AudioBus.refresh_music()
