class_name AudioBus
extends RefCounted
## The bus layout, made in code, and the volume settings. Static only. Safe to call before any audio node exists (Profile does).
##   Master      Hard limiter (-1 dB)
##    Music      Low-pass filter (pause muffle), volume = music_volume + side-chain duck + pause offset
##    SFX        Compressor (glue for hundreds of hits), soft limiter
##    Voice      Compressor (battle cries stay clear under the hits)
##    UI         clean
##    Ambience   clean (-9 dB: a bed, never a roar)
##    Bed        clean: the long energy loop under a musou cast. It must not run through the SFX compressor, or it holds the compressor down
##               and takes the punch out of every hit on top of it.
## Buses are named like docs/SOUND_KEYS.md says: Music, SFX, Voice, UI, Ambience.

const BUSES: Array[String] = ["Music", "SFX", "Voice", "UI", "Ambience", "Bed"]
## Gain staging (dB) per bus; the settings sliders (0..1) come on top.
const TRIM := {"Music": 2.0, "SFX": 2.0, "Voice": -5.0, "UI": -3.0, "Ambience": -9.0, "Bed": 0.0}
const SETTING := {"Music": "music_volume", "SFX": "sfx_volume", "Voice": "voice_volume", "UI": "sfx_volume", "Ambience": "ambience_volume", "Bed": "sfx_volume"}

static var _ready := false
static var _master_lin := 0.9
static var _lin := {"Music": 0.7, "SFX": 0.9, "Voice": 0.9, "UI": 0.9, "Ambience": 0.8, "Bed": 0.9}
static var duck_db := 0.0        # side-chain duck of the music (<= 0), written by Sfx every frame
static var music_offset_db := 0.0   # pause muffle level offset, written by Music
static var _last_frame := -1

static func ensure() -> void:
	if _ready and AudioServer.get_bus_index("SFX") != -1:
		return
	_ready = true
	for n in BUSES:
		if AudioServer.get_bus_index(n) == -1:
			AudioServer.add_bus()
			var i := AudioServer.bus_count - 1
			AudioServer.set_bus_name(i, n)
			AudioServer.set_bus_send(i, "Master")
			_effects(n, i)
	# Master limiter, once.
	if AudioServer.get_bus_effect_count(0) == 0:
		if ClassDB.class_exists("AudioEffectHardLimiter"):
			var hl := AudioEffectHardLimiter.new()
			hl.pre_gain_db = 0.0
			hl.ceiling_db = -1.0
			hl.release = 0.06
			AudioServer.add_bus_effect(0, hl)
		else:
			var l := AudioEffectLimiter.new()
			l.ceiling_db = -1.0
			l.threshold_db = -4.0
			AudioServer.add_bus_effect(0, l)
	_apply_all()

static func _effects(n: String, i: int) -> void:
	if n == "SFX":
		var c := AudioEffectCompressor.new()
		c.threshold = -12.0
		c.ratio = 3.0
		c.attack_us = 3000.0
		c.release_ms = 160.0
		c.gain = 2.0
		AudioServer.add_bus_effect(i, c)
		var sl := AudioEffectLimiter.new()
		sl.ceiling_db = -1.5
		sl.threshold_db = -3.0
		sl.soft_clip_db = 2.0
		sl.soft_clip_ratio = 10.0
		AudioServer.add_bus_effect(i, sl)
	elif n == "Voice":
		var cv := AudioEffectCompressor.new()
		cv.threshold = -14.0
		cv.ratio = 3.0
		cv.attack_us = 8000.0
		cv.release_ms = 200.0
		cv.gain = 1.5
		AudioServer.add_bus_effect(i, cv)
	elif n == "Music":
		var f := AudioEffectLowPassFilter.new()
		f.cutoff_hz = 20500.0
		AudioServer.add_bus_effect(i, f)

static func _db(lin: float) -> float:
	return -80.0 if lin <= 0.0005 else linear_to_db(lin)

static func _apply_all() -> void:
	AudioServer.set_bus_volume_db(0, _db(_master_lin))
	AudioServer.set_bus_mute(0, _master_lin <= 0.0005)
	for n in BUSES:
		var i := AudioServer.get_bus_index(n)
		if i == -1:
			continue
		var lin: float = _lin[n]
		AudioServer.set_bus_mute(i, lin <= 0.0005)
		AudioServer.set_bus_volume_db(i, _db(lin) + float(TRIM[n]) + (duck_db + music_offset_db if n == "Music" else 0.0))

## settings: the Profile settings dictionary (master_volume, music_volume, sfx_volume, voice_volume, ambience_volume; 0..1).
static func apply_settings(s: Dictionary) -> void:
	_master_lin = clampf(float(s.get("master_volume", 0.9)), 0.0, 1.0)
	for n in BUSES:
		_lin[n] = clampf(float(s.get(SETTING[n], 0.9)), 0.0, 1.0)
	ensure()
	_apply_all()

## Music bus volume after duck and pause offset (called each frame by whoever changes them).
static func refresh_music() -> void:
	var i := AudioServer.get_bus_index("Music")
	if i != -1:
		AudioServer.set_bus_volume_db(i, _db(float(_lin["Music"])) + float(TRIM["Music"]) + duck_db + music_offset_db)

## Pause muffle: 0 = open, 1 = muffled (low-pass at 900 Hz).
static func set_music_muffle(amount: float) -> void:
	var i := AudioServer.get_bus_index("Music")
	if i == -1:
		return
	var f := AudioServer.get_bus_effect(i, 0)
	if f is AudioEffectLowPassFilter:
		(f as AudioEffectLowPassFilter).cutoff_hz = 20500.0 * pow(900.0 / 20500.0, clampf(amount, 0.0, 1.0))

static func peak_db(bus: String) -> float:
	var i := AudioServer.get_bus_index(bus)
	if i == -1:
		return -200.0
	return maxf(AudioServer.get_bus_peak_volume_left_db(i, 0), AudioServer.get_bus_peak_volume_right_db(i, 0))

## True once per rendered frame (two Sfx nodes may exist; the shared envelopes advance once).
static func new_frame() -> bool:
	var f := Engine.get_process_frames()
	if f == _last_frame:
		return false
	_last_frame = f
	return true
