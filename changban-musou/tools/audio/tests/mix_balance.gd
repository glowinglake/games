extends SceneTree
## Music vs SFX balance in the real engine mix (Dummy driver). Records the buses Music, SFX, Voice, Ambience and Master (all with the default
## settings of Profile) for three scenes and writes /tmp/mixbal/<scene>_<bus>.wav and /tmp/mixbal/events.json (times of hit calls).
##   tools/godot.sh next/game --headless --quit-after 60000 --script /Users/yinyi/changban-musou/tools/audio/tests/mix_balance.gd
##   tools/audio/run.sh mix_balance.py
## scenes: music (battle_04, intensity 0.7, nothing else), busy (about 10 sounds/s), frantic (about 28 sounds/s plus a musou cast)
const BUSES := ["Music", "SFX", "Voice", "Ambience", "UI", "Master"]
const TRACK := "battle_04"
var recs := {}
var sfx: Sfx
var events: Array = []
var t_rec := 0
var out_dir := "/tmp/mixbal"
var seek_to := 0.0
var duck_probe := false

func secs(t: float) -> void:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < t * 1000.0:
		await process_frame

func reseek(m: Music) -> void:
	if seek_to > 0.0:
		for d in m._decks:
			if d.active:
				d.player.seek(seek_to)
	await secs(0.6)

var duck_log: Array = []

func start_all() -> void:
	duck_log = []
	for b in recs:
		(recs[b] as AudioEffectRecord).set_recording_active(true)
	t_rec = Time.get_ticks_msec()

func stop_all(scene: String) -> void:
	for b in recs:
		var r: AudioEffectRecord = recs[b]
		r.set_recording_active(false)
		var w: AudioStreamWAV = r.get_recording()
		if w != null:
			w.save_to_wav("%s/%s_%s.wav" % [out_dir, scene, b])

func _initialize() -> void:
	Engine.max_fps = 60
	_run.call_deferred()

func _mean(a: Array) -> float:
	var s := 0.0
	for v in a:
		s += float(v)
	return s / maxf(1.0, float(a.size()))

func _min(a: Array) -> float:
	var m := 0.0
	for v in a:
		m = minf(m, float(v))
	return m

func _frac(a: Array, th: float) -> float:
	var n := 0
	for v in a:
		if float(v) < th:
			n += 1
	return float(n) / maxf(1.0, float(a.size()))

func _pick(rng: RandomNumberGenerator, tbl: Array) -> String:
	var tot := 0.0
	for e in tbl:
		tot += float(e[1])
	var x := rng.randf() * tot
	for e in tbl:
		x -= float(e[1])
		if x <= 0.0:
			return str(e[0])
	return str(tbl[0][0])

func fight(rate: float, dur: float, rng: RandomNumberGenerator, tag: String) -> void:
	duck_probe = true
	# what a real battle sends: the player's own sounds flat, everybody else positional within 30 m
	var tbl := [["hit_flesh_light", 8], ["hit_flesh_mid", 10], ["hit_flesh_heavy", 3], ["hit_leather_mid", 4], ["hit_armor_mid", 5], ["hit_armor_heavy", 2],
		["hit_shield_mid", 3], ["clash_light", 3], ["clash_mid", 2], ["guard_block_light", 2], ["guard_block_heavy", 1], ["launch", 2], ["body_fall_light", 3],
		["swing_lblade_light", 8], ["swing_hblade_heavy", 3], ["swing_polearm_thrust", 3], ["soldier_death", 4], ["soldier_pain", 3], ["soldier_shout", 3],
		["vox_m_grunt_light", 3], ["vox_m_kiai", 1], ["step_dirt", 6], ["arrow_whoosh", 2], ["arrow_hit_flesh", 2], ["armor_rattle", 2], ["ground_slam", 0.6]]
	var t0 := Time.get_ticks_msec()
	var acc := 0.0
	var last := t0
	while Time.get_ticks_msec() - t0 < int(dur * 1000.0):
		var now := Time.get_ticks_msec()
		acc += rate * float(now - last) / 1000.0
		last = now
		while acc >= 1.0:
			acc -= 1.0
			var key := _pick(rng, tbl)
			var player_side := rng.randf() < 0.3
			if player_side:
				sfx.play(key, rng.randf_range(-6.0, 0.0), 0.1)
			else:
				sfx.play_at(key, Vector3(rng.randf_range(-30, 30), 1.0, rng.randf_range(-30, 30)), rng.randf_range(-4.0, 0.0), 0.1)
			events.append({"tag": tag, "t": float(Time.get_ticks_msec() - t_rec) / 1000.0, "key": key})
		duck_log.append(AudioBus.duck_db)
		await process_frame

func _run() -> void:
	var args := OS.get_cmdline_user_args()          # optional: music=<0..1> master=<0..1> dir=<path>
	var mv := 0.7
	var ma := 0.9
	for a in args:
		if a.begins_with("music="):
			mv = float(a.substr(6))
		elif a.begins_with("master="):
			ma = float(a.substr(7))
		elif a.begins_with("seek="):
			seek_to = float(a.substr(5))
		elif a.begins_with("dir="):
			out_dir = a.substr(4)
	DirAccess.make_dir_recursive_absolute(out_dir)
	AudioBus.apply_settings({"master_volume": ma, "music_volume": mv, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8})
	for b in BUSES:
		var r := AudioEffectRecord.new()
		AudioServer.add_bus_effect(AudioServer.get_bus_index(b), r)
		recs[b] = r
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.make_current()
	sfx = Sfx.new()
	root.add_child(sfx)
	var m := Music.shared(self)
	await secs(0.5)
	m.play_track(TRACK, 0.2)
	m.set_intensity(0.7)
	sfx.ambience("amb_plains", 0.5)
	await secs(1.0)
	if seek_to > 0.0:           # jump to a loud part of the track (the climax), so the balance is measured where it matters
		for d in m._decks:
			if d.active:
				d.player.seek(seek_to)
	await secs(13.0)            # intensity settled
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	# scene 1: music + ambience only
	events = []
	await reseek(m)
	start_all()
	await secs(10.0)
	stop_all("music")
	# scene 2: busy battle
	await reseek(m)
	start_all()
	await fight(10.0, 10.0, rng, "busy")
	events.append({"tag": "busy", "duck_mean": _mean(duck_log), "duck_min": _min(duck_log), "duck_below3": _frac(duck_log, -3.0)})
	await secs(0.5)
	stop_all("busy")
	await secs(1.0)
	# scene 3: frantic, with a musou cast
	await reseek(m)
	start_all()
	var tf := Time.get_ticks_msec()
	sfx.play("musou_start", 0.0, 0.0)
	events.append({"tag": "frantic", "t": float(Time.get_ticks_msec() - t_rec) / 1000.0, "key": "musou_start"})
	await fight(28.0, 2.0, rng, "frantic")
	sfx.musou_loop_start("blade")
	await fight(28.0, 4.0, rng, "frantic")
	sfx.musou_loop_stop(0.12)
	sfx.play("musou_finisher_blade", 0.0, 0.0)
	events.append({"tag": "frantic", "t": float(Time.get_ticks_msec() - t_rec) / 1000.0, "key": "musou_finisher_blade"})
	await fight(28.0, 4.0, rng, "frantic")
	events.append({"tag": "frantic", "duck_mean": _mean(duck_log), "duck_min": _min(duck_log), "duck_below3": _frac(duck_log, -3.0)})
	await secs(0.5)
	stop_all("frantic")
	var fad := {}
	for b in BUSES:
		fad[b] = AudioServer.get_bus_volume_db(AudioServer.get_bus_index(b))
	events.append({"tag": "faders", "db": fad})
	var f := FileAccess.open(out_dir + "/events.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(events))
	f.close()
	print("MIX BALANCE RECORDED ", events.size(), " events, sfx stat ", sfx.stat)
	quit(0)
