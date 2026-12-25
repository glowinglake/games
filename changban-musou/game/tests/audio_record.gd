extends SceneTree
## Records the real master output (after the limiter) of three scenes with the Dummy audio driver, to /tmp/sfxwork/rec_*.wav:
##   stress  : music (battle_01, intensity 0.7) + 200 hits per second for 4 s + swings + steps + voices
##   single  : the same music and ONE heavy hit (shows the music ducking)
##   musou   : musou_start, loop for 2 s, finisher
## run: tools/godot.sh next/game --headless --script res://tests/audio_record.gd   then tools/audio/run.sh check_rec.py
var rec: AudioEffectRecord
var sfx: Sfx

func secs(t: float) -> void:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < t * 1000.0:
		await process_frame

func start_rec() -> void:
	rec.set_recording_active(true)

func stop_rec(path: String) -> void:
	rec.set_recording_active(false)
	var w: AudioStreamWAV = rec.get_recording()
	if w != null:
		w.save_to_wav(path)
		print("saved ", path, " bytes ", w.data.size())
	else:
		print("no recording for ", path)

func _initialize() -> void:
	Engine.max_fps = 60
	_run.call_deferred()

func _run() -> void:
	AudioBus.apply_settings({"master_volume": 0.9, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8})
	rec = AudioEffectRecord.new()
	AudioServer.add_bus_effect(0, rec)         # after the limiter
	sfx = Sfx.new()
	root.add_child(sfx)
	var m := Music.shared(self)
	await secs(0.5)
	m.play_track("battle_01", 0.2)
	m.set_intensity(0.7)
	await secs(6.0)
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var keys := ["hit_flesh_light", "hit_flesh_mid", "hit_flesh_heavy", "hit_armor_light", "hit_armor_mid", "hit_armor_heavy", "hit_shield_mid", "clash_light", "swing_lblade_light", "swing_hblade_heavy", "guard_block_heavy", "launch", "body_fall_light", "step_dirt", "soldier_death", "soldier_pain", "arrow_hit_flesh", "ground_slam"]
	await secs(0.5)
	start_rec()
	var t0 := Time.get_ticks_msec()
	var sent := 0
	while Time.get_ticks_msec() - t0 < 4000:
		for i in 3 + (1 if sent % 4 == 0 else 0):
			var key: String = keys[rng.randi() % keys.size()]
			if i % 2 == 0:
				sfx.play_at(key, Vector3(rng.randf_range(-20, 20), 1.0, rng.randf_range(-20, 20)), 0.0, 0.1)
			else:
				sfx.play(key, rng.randf_range(-8.0, 0.0), 0.1)
			sent += 1
		await process_frame
	print("sent ", sent, " in 4 s, stats ", sfx.stat)
	await secs(1.5)
	stop_rec("/tmp/sfxwork/rec_stress.wav")
	await secs(1.0)
	start_rec()
	await secs(1.0)
	sfx.play("hit_armor_heavy", 0.0, 0.0)
	await secs(0.1)
	sfx.play("ground_slam", 0.0, 0.0)
	await secs(4.0)
	stop_rec("/tmp/sfxwork/rec_single.wav")
	await secs(0.5)
	m.stop(0.1)
	await secs(0.5)
	start_rec()
	sfx.play("musou_start", 0.0, 0.0)
	await secs(1.8)
	sfx.musou_loop_start("fire")
	await secs(2.5)
	sfx.musou_loop_stop(0.12)
	sfx.play("musou_finisher_fire", 0.0, 0.0)
	await secs(4.0)
	stop_rec("/tmp/sfxwork/rec_musou.wav")
	print("AUDIO RECORD DONE")
	quit(0)
