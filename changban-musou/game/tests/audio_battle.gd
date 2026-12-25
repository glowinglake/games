extends SceneTree
## One minute of a battle, as the game plays it (same keys, flat or positional, same db trims as battle_core.gd), recorded from the real
## mixer (Dummy driver) per bus: /tmp/sfxwork/battle_<Master|Music|SFX|Voice|Ambience>.wav, then tools/audio/run.sh check_battle.py.
##   0-12 s  walking, a few shouts, arrows      intensity 0.15
##   12-30 s fighting: swings, hits, deaths      0.8
##   30-34 s an officer arrives                  0.9
##   34-46 s musou: start, loop, finisher        1.0
##   46-60 s the fight dies down, cheering       0.4
## tools/godot.sh next/game --headless --script res://tests/audio_battle.gd

var sfx: Sfx
var music: Music
var rng := RandomNumberGenerator.new()
var next := {}
var t := 0.0
var recs := {}
var swing_n := 0

func _initialize() -> void:
	Engine.max_fps = 60
	create_timer(200.0).timeout.connect(func() -> void:
		print("AUDIO BATTLE FAIL: timeout")
		quit(2))
	_run.call_deferred()

func every(name: String, period: float, jitter := 0.3) -> bool:
	if t >= float(next.get(name, 0.0)):
		next[name] = t + period * rng.randf_range(1.0 - jitter, 1.0 + jitter)
		return true
	return false

func around(rmin: float, rmax: float) -> Vector3:
	var a := rng.randf() * TAU
	var d := rng.randf_range(rmin, rmax)
	return Vector3(cos(a) * d, 1.0, sin(a) * d)

func _run() -> void:
	rng.seed = 5
	AudioBus.apply_settings({"master_volume": 0.9, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8})
	for b in ["Master", "Music", "SFX", "Voice", "Ambience"]:
		var r := AudioEffectRecord.new()
		AudioServer.add_bus_effect(AudioServer.get_bus_index(b), r)
		recs[b] = r
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.position = Vector3(0, 6.5, -8.5)
	cam.look_at(Vector3(0, 1, 0))
	cam.make_current()
	sfx = Sfx.new()
	root.add_child(sfx)
	music = Music.shared(self)
	await process_frame
	await process_frame
	music.play_track("battle_04", 0.5)
	sfx.ambience("amb_plains", 2.0)
	music.set_intensity(0.15)
	await create_timer(3.0).timeout          # the files load on a worker thread
	for r in recs.values():
		r.set_recording_active(true)
	sfx.play("battle_start", 0.0, 0.0)
	var t0 := Time.get_ticks_msec()
	var musou := false
	var fin := false
	while true:
		t = float(Time.get_ticks_msec() - t0) / 1000.0
		if t >= 60.0:
			break
		_tick()
		if t >= 34.0 and not musou:
			musou = true
			sfx.play("musou_start", 0.0, 0.0)
			music.stinger("stinger_musou")
			sfx.musou_loop_start("fire")
		if t >= 44.0 and not fin:
			fin = true
			sfx.musou_loop_stop(0.12)
			sfx.play("musou_finisher_fire", 0.0, 0.0)
		await process_frame
	for b in recs:
		var r: AudioEffectRecord = recs[b]
		r.set_recording_active(false)
		var w: AudioStreamWAV = r.get_recording()
		if w != null:
			w.save_to_wav("/tmp/sfxwork/battle_%s.wav" % b)
	var wl: AudioStreamWAV = (recs["Master"] as AudioEffectRecord).get_recording()
	if wl != null:
		var frames := wl.data.size() / (4 if wl.stereo else 2)
		print("SCALE ", float(frames) / float(wl.mix_rate) / t)      # recorded audio seconds per wall second (the dummy driver can lag)
	print("stats ", sfx.stat)
	var ks: Array = []
	for k in sfx.key_stat:
		ks.append("%s %d/%d" % [k, sfx.key_stat[k][0], sfx.key_stat[k][0] + sfx.key_stat[k][1]])
	ks.sort()
	print("per key played/asked: ", ", ".join(ks))
	print("AUDIO BATTLE DONE")
	quit(0)

func _tick() -> void:
	var ph := 0
	if t >= 12.0: ph = 1
	if t >= 30.0: ph = 2
	if t >= 34.0: ph = 3
	if t >= 46.0: ph = 4
	var inten: float = [0.15, 0.8, 0.9, 1.0, 0.4][ph]
	music.set_intensity(inten)
	var fight := ph >= 1 and ph <= 3
	# the player walks or fights
	if every("step", 0.36 if ph != 3 else 0.5):
		sfx.play("step_dirt", -15.0, 0.1)
	if every("npcstep", 0.12 if fight else 0.5):
		sfx.play_at("step_dirt", around(3, 25), -22.0, 0.1)
	if fight:
		var period := 0.32 if ph != 3 else 0.22
		if every("swing", period, 0.15):
			swing_n += 1
			sfx.play("swing_hblade_heavy" if swing_n % 4 == 0 else "swing_lblade_light", 0.0 if swing_n % 4 else 0.0, 0.1)
			if rng.randf() < 0.6:
				sfx.play("vox_m_grunt_heavy" if swing_n % 4 == 0 else "vox_m_grunt_light", -3.0, 0.15)
			if swing_n % 7 == 0:
				sfx.play("vox_m_kiai", 0.0, 0.15)
			for i in (2 if ph != 3 else 4):                      # a swing reaches several soldiers
				var k := "hit_armor_heavy" if (rng.randf() < 0.25 or ph == 3) else "hit_flesh_mid"
				sfx.play(k, 0.0, 0.1)
				if rng.randf() < 0.3:
					sfx.play("launch", -8.0, 0.1)
				if rng.randf() < 0.7:
					sfx.play("ko_tick", -8.0, 0.0)
			if swing_n % 5 == 0:
				sfx.play("ground_slam" if ph == 3 else "stomp_mid", 0.0, 0.1)
		if every("death", 0.45):
			sfx.play_at("soldier_death", around(3, 25), -8.0, 0.1)
			sfx.play_at("body_fall_light", around(3, 20), -4.0, 0.1)
		if every("shout", 0.5):
			sfx.play_at("soldier_shout", around(5, 25), -14.0, 0.1)
		if every("pain", 0.6):
			sfx.play_at("soldier_pain", around(4, 18), -8.0, 0.1)
		if every("clash", 0.45):
			sfx.play("clash_light", -13.0, 0.1)
		if every("enemyhit", 0.25):
			sfx.play_at("hit_shield_mid", around(3, 22), -4.0, 0.1)
			sfx.play_at("hit_flesh_mid", around(3, 22), 0.0, 0.1)
		if every("arrow", 0.8):
			sfx.play_at("arrow_whoosh", around(5, 30), -10.0, 0.1)
		if every("arrowhit", 0.7):
			sfx.play_at("arrow_hit_flesh", around(4, 25), -4.0, 0.1)
		if every("hurt", 3.5):
			sfx.play("vox_m_hurt_light", 0.0, 0.1)
			sfx.play("hit_armor_light", -8.0, 0.1)
	else:
		if every("calmhit", 1.4) and ph == 0:
			sfx.play("swing_lblade_light", 0.0, 0.1)
			sfx.play("hit_flesh_mid", 0.0, 0.1)
		if every("calmshout", 2.2):
			sfx.play_at("soldier_shout", around(8, 30), -14.0, 0.1)
		if every("calmarrow", 2.0):
			sfx.play_at("arrow_whoosh", around(8, 30), -10.0, 0.1)
	if ph == 2 and every("roar", 2.5):
		sfx.play_at("officer_roar", around(8, 12), -2.0, 0.0)
	if ph == 3 and every("musou_hits", 0.1, 0.2):
		sfx.play("hit_armor_heavy", 0.0, 0.1)
		sfx.play_at("burst_fire", around(2, 8), 0.0, 0.1)
	if ph == 3 and every("fire", 0.5):
		sfx.play_at("cast_fire", around(2, 6), -2.0, 0.1)
	if t > 14.0 and t < 15.0 and every("volley", 5.0):
		sfx.play("arrow_volley_overhead", -4.0, 0.0)
	# event sounds that engine wired (objectives, chain milestones, bases, musou ready, low health)
	if t > 8.0 and every("obj_new", 1000.0):
		sfx.play("objective_new", -3.0, 0.0)
	if t > 20.0 and every("combo", 1000.0):
		sfx.play("combo_milestone", -4.0, 0.0)
	if t > 27.0 and every("base", 1000.0):
		sfx.play("base_captured", 0.0, 0.0)
		music.stinger("stinger_base")
	if t > 31.0 and every("ready", 1000.0):
		sfx.play("musou_ready", -2.0, 0.0)
	if t > 49.0 and every("obj_done", 1000.0):
		sfx.play("objective_done", -2.0, 0.0)
	if t > 51.0 and every("lowhp", 1.2, 0.0):
		sfx.play("low_health", -4.0, 0.0)
	if t > 56.0 and every("cheer", 30.0):
		sfx.play("crowd_cheer", -4.0, 0.0)
