extends SceneTree
## Audio test (run through tools/godot.sh next/game --headless --script res://tests/audio_test.gd, silent: Dummy driver).
## Loads every sound of the manifest, plays hits, runs a 200 hits per second stress test, tests the music layers and the pause muffle.
## Prints "AUDIO TEST PASS" or "AUDIO TEST FAIL" and the reasons. Exit code = number of failures.

var fails := 0
var sfx: Sfx
var peak_max := -200.0

func check(ok: bool, what: String) -> void:
	print(("  ok    " if ok else "  FAIL  ") + what)
	if not ok:
		fails += 1

func _initialize() -> void:
	Engine.max_fps = 60
	create_timer(240.0).timeout.connect(func() -> void:
		print("AUDIO TEST FAIL: timeout (a script error stops the test; read the output above)")
		quit(2))
	_run.call_deferred()

func frames(n: int) -> void:
	for i in n:
		await process_frame
		peak_max = maxf(peak_max, AudioBus.peak_db("Master"))

func secs(t: float) -> void:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < t * 1000.0:
		await process_frame
		peak_max = maxf(peak_max, AudioBus.peak_db("Master"))

func _run() -> void:
	AudioBus.apply_settings({"master_volume": 0.9, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8})
	check(AudioServer.get_bus_index("SFX") != -1 and AudioServer.get_bus_index("Music") != -1 and AudioServer.get_bus_index("Voice") != -1
		and AudioServer.get_bus_index("UI") != -1 and AudioServer.get_bus_index("Ambience") != -1, "buses Music SFX Voice UI Ambience exist")
	check(AudioServer.get_bus_effect_count(0) >= 1, "master bus has the limiter")
	sfx = Sfx.new()
	root.add_child(sfx)
	await frames(3)
	var n := sfx.key_count()
	print("sound keys in the manifest: ", n)
	check(n > 100, "manifest has keys")
	# every file loads, loops are marked as loops
	var bad: Array[String] = []
	var files := 0
	for k in sfx.keys():
		var e: Dictionary = sfx.entry(String(k))
		var arr: Array = sfx._streams(String(k))
		if arr.size() != (e["files"] as Array).size():
			bad.append(String(k))
			continue
		files += arr.size()
		for s in arr:
			if s is AudioStreamWAV:
				var w := s as AudioStreamWAV
				if w.data.size() < 200 or w.mix_rate < 8000:
					bad.append(String(k) + " (empty)")
				elif bool(e["loop"]) and w.loop_mode != AudioStreamWAV.LOOP_FORWARD:
					bad.append(String(k) + " (loop)")
			elif s is AudioStreamOggVorbis:
				var o := s as AudioStreamOggVorbis
				if o.get_length() < 0.05:
					bad.append(String(k) + " (empty ogg)")
				elif bool(e["loop"]) and not o.loop:
					bad.append(String(k) + " (ogg loop)")
			else:
				bad.append(String(k) + " (unknown type)")
	print("files loaded: ", files)
	check(bad.is_empty(), "all files of all keys load " + str(bad.slice(0, 6)))
	# aliases and unknown key
	check(sfx.has_key("hit") and sfx.has_key("swing") and sfx.has_key("musou"), "old key aliases work")
	sfx.play("this_key_does_not_exist")
	sfx.play("this_key_does_not_exist")
	check(int(sfx.stat["unknown"]) == 2, "unknown key is counted and does not crash")
	# one hit
	sfx.play("hit_flesh_mid", 0.0, 0.1)
	sfx.play_at("hit_armor_heavy", Vector3(3, 1, 4), 0.0)
	await frames(2)
	check(sfx.active_voices() >= 2, "two voices play (%d)" % sfx.active_voices())
	await secs(1.2)
	# stress: 200 hits per second for 2 seconds, mixed keys, random places
	var keys := ["hit_flesh_light", "hit_flesh_mid", "hit_flesh_heavy", "hit_armor_light", "hit_armor_mid", "hit_armor_heavy", "hit_shield_mid", "clash_light", "swing_lblade_light", "guard_block_heavy", "launch", "body_fall_light"]
	keys = keys.filter(func(k): return sfx.has_key(k))
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	peak_max = -200.0
	var vmax := 0
	var t0 := Time.get_ticks_msec()
	var sent := 0
	while Time.get_ticks_msec() - t0 < 2000:
		for i in 4:
			var key: String = keys[rng.randi() % keys.size()]
			if i % 2 == 0:
				sfx.play_at(key, Vector3(rng.randf_range(-25, 25), 1.0, rng.randf_range(-25, 25)), 0.0, 0.1)
			else:
				sfx.play(key, rng.randf_range(-6.0, 0.0), 0.1)
			sent += 1
		await process_frame
		vmax = maxi(vmax, sfx.active_voices())
		peak_max = maxf(peak_max, AudioBus.peak_db("Master"))
	print("stress: sent ", sent, " (", float(sent) / 2.0, "/s), max voices ", vmax, ", stats ", sfx.stat, ", master peak ", snappedf(peak_max, 0.1), " dB")
	check(vmax <= Sfx.POOL_2D + Sfx.POOL_3D, "voices stay inside the pool")
	check(peak_max <= -0.3, "master bus never above -0.3 dB (limiter) peak %.1f" % peak_max)
	check(peak_max > -30.0 or AudioServer.get_driver_name() == "Dummy" and peak_max > -120.0, "audio was mixed (peak %.1f)" % peak_max)
	await secs(1.0)
	# stop_all with a fade, low health heartbeat
	for i in 12:
		sfx.play_at("hit_armor_heavy", Vector3(i, 1.0, 3.0), 0.0, 0.0)
		await process_frame
	sfx.stop_all(0.3)
	await secs(0.7)
	check(sfx.active_voices() == 0, "stop_all(0.3) ends all voices (%d left)" % sfx.active_voices())
	var before := int(sfx.stat["played"])
	sfx.low_health(0.15)
	await frames(2)
	check(int(sfx.stat["played"]) == before + 1, "low_health(0.15) plays a heartbeat")
	sfx.low_health(0.9)
	await frames(2)
	check(int(sfx.stat["played"]) == before + 1, "low_health(0.9) is silent")
	sfx.weather("rain", 0.3)
	await secs(0.6)
	check(sfx.has_loop("weather"), "weather(rain) starts the rain loop")
	sfx.weather("clear", 0.3)
	await secs(0.8)
	check(not sfx.has_loop("weather"), "weather(clear) stops it")
	# musou loop and ambience
	if sfx.has_key("musou_loop_blade"):
		sfx.musou_loop_start("blade")
		await secs(0.5)
		check(sfx.has_loop("musou"), "musou loop runs")
		sfx.musou_loop_stop(0.1)
		await secs(0.4)
		check(not sfx.has_loop("musou"), "musou loop stopped")
	if sfx.has_key("amb_plains"):
		sfx.ambience("amb_plains", 0.5)
		await secs(0.8)
		check(sfx.has_loop("amb"), "ambience runs")
		sfx.ambience("", 0.2)
		await secs(0.5)
	# ducking
	sfx.duck_music(-8.0, 0.2, 0.4)
	await frames(6)
	check(AudioBus.duck_db < -2.0, "music duck active (%.1f dB)" % AudioBus.duck_db)
	await secs(1.0)
	check(AudioBus.duck_db > -0.5, "music duck released (%.1f dB)" % AudioBus.duck_db)
	# music: layers, track change, pause
	var m := Music.shared(self)
	await frames(3)
	check(m != null and m.is_inside_tree(), "Music node is in the tree")
	m.play_track("battle_01", 0.3)
	await secs(1.5)
	check(m.is_playing(), "battle_01 plays")
	var d0 = m._decks[0]
	check(d0.sync != null and d0.layers == 2, "battle track has two synchronized layers")
	m.set_intensity(0.0)
	await secs(2.0)
	var calm_peak := -200.0
	for i in 30:
		await process_frame
		calm_peak = maxf(calm_peak, AudioBus.peak_db("Music"))
	m.set_intensity(1.0)
	await secs(6.0)
	var int_peak := -200.0
	for i in 30:
		await process_frame
		int_peak = maxf(int_peak, AudioBus.peak_db("Music"))
	print("music bus peak: calm ", snappedf(calm_peak, 0.1), " dB, intense ", snappedf(int_peak, 0.1), " dB, intensity ", snappedf(m.intensity, 0.01))
	check(m.intensity > 0.9, "intensity follows set_intensity")
	check(calm_peak > -40.0 and int_peak > -40.0, "music is audible on the Music bus")
	# per-layer volume works while playing: freeze Music's own mixing, mute / unmute each layer, read the Music bus
	var dk = m._current()
	m.set_process(false)
	var sy: AudioStreamSynchronized = dk.sync
	var lv: Array[float] = []
	for combo in [[-80.0, -80.0], [0.0, -80.0], [-80.0, 0.0], [0.0, 0.0]]:
		sy.set_sync_stream_volume(0, combo[0])
		sy.set_sync_stream_volume(1, combo[1])
		await secs(0.35)
		var pk := -200.0
		for i in 40:
			await process_frame
			pk = maxf(pk, AudioBus.peak_db("Music"))
		lv.append(pk)
	print("music layer test (Music bus peak, dB): ", lv)
	check(lv[0] < -60.0, "both layers muted: Music bus silent (%.1f)" % lv[0])
	check(lv[1] > -50.0 and lv[2] > -50.0 and lv[3] > -50.0, "each layer alone and both are audible")
	m.set_process(true)
	m.play_track("battle_02", 0.5)
	await secs(2.0)
	var live := 0
	for d in m._decks:
		if d.active:
			live += 1
	check(live == 1 and m._current().id == "battle_02", "cross-fade ends with one deck (battle_02)")
	m.stinger("stinger_musou")
	await secs(0.3)
	check(m._stingers[0].playing or m._stingers[1].playing, "stinger plays")
	paused = true
	await secs(0.8)
	check(m._muffle > 0.9, "pause muffles the music (%.2f)" % m._muffle)
	paused = false
	await secs(0.8)
	check(m._muffle < 0.1, "unpause opens the music again")
	m.play_track("this_track_is_missing", 0.2)
	m.play_track("battle_03", 0.2)
	await secs(1.0)
	check(m._current() != null, "a missing/new track keeps the music going")
	m.stop(0.3)
	await secs(0.8)
	check(not m.is_playing(), "stop() stops")
	print("AUDIO TEST " + ("PASS" if fails == 0 else "FAIL (%d)" % fails))
	quit(fails)
