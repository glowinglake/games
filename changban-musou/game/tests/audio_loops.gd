extends SceneTree
## Records every loop key of the sound set right across its loop point, with the real engine (Dummy driver), to /tmp/sfxwork/loop_<key>.wav.
## Each loop is started 0.6 s before its end, so the wrap happens 0.6 s into the recording. tools/audio/check_loops.py then compares the
## recording with the ideal wrapped signal and reports a glitch at the wrap.
##   tools/godot.sh next/game --headless --script res://tests/audio_loops.gd

func _initialize() -> void:
	Engine.max_fps = 60
	create_timer(300.0).timeout.connect(func() -> void:
		print("AUDIO LOOPS FAIL: timeout")
		quit(2))
	_run.call_deferred()

func secs(t: float) -> void:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < t * 1000.0:
		await process_frame

func _run() -> void:
	AudioBus.apply_settings({"master_volume": 1.0, "music_volume": 1.0, "sfx_volume": 1.0, "voice_volume": 1.0, "ambience_volume": 1.0})
	var rec := AudioEffectRecord.new()
	AudioServer.add_bus_effect(AudioServer.get_bus_index("Ambience"), rec)
	var sfx := Sfx.new()
	root.add_child(sfx)
	await secs(0.3)
	var p := AudioStreamPlayer.new()
	p.bus = "Ambience"
	root.add_child(p)
	var n := 0
	var keys: Array = sfx.keys()
	keys.sort()
	for k in keys:
		var e: Dictionary = sfx.entry(String(k))
		if not bool(e["loop"]):
			continue
		var st: AudioStream = sfx._streams(String(k))[0]
		var length := st.get_length()
		var start := maxf(0.0, length - 0.6)
		rec.set_recording_active(true)
		p.stream = st
		p.volume_db = 0.0
		p.play(start)
		await secs(1.6)
		p.stop()
		rec.set_recording_active(false)
		var w: AudioStreamWAV = rec.get_recording()
		if w != null:
			w.save_to_wav("/tmp/sfxwork/loop_%s.wav" % String(k))
			print("LOOP ", k, " ", String(e["files"][0]), " len ", snappedf(length, 0.0001), " start ", snappedf(start, 0.0001))
		n += 1
	print("AUDIO LOOPS DONE ", n)
	quit(0)
