extends SceneTree
## Audio smoke test (headless, Dummy audio driver):  tools/godot.sh next/game --headless --quit-after 20000 --script tools/audio/tests/audio_smoke.gd
## Checks: every music file loads and has the length of the manifest, layers are in sync, every sfx key loads and plays (flat and 3D),
## aliases work, unknown keys only warn, pause and scene teardown do not crash.

var errs := 0

func fail(msg: String) -> void:
	errs += 1
	print("FAIL: ", msg)

func _initialize() -> void:
	_run()

func _run() -> void:
	var t0 := Time.get_ticks_msec()
	AudioBus.ensure()
	for b in ["Music", "SFX", "Voice", "UI", "Ambience"]:
		if AudioServer.get_bus_index(b) == -1:
			fail("bus missing " + b)
	AudioBus.apply_settings({"master_volume": 0.8, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 1.0, "ambience_volume": 0.6})
	var music := Music.shared(self)
	var sfx := Sfx.new()
	root.add_child(sfx)
	await process_frame
	await process_frame
	print("buses ok, music node in tree: ", music.is_inside_tree(), "  sfx keys: ", sfx.key_count())
	# ---- music files
	var ids := Music.track_ids()
	ids.sort()
	print("music tracks in manifest: ", ids.size())
	var man := {}
	var f := FileAccess.open("res://assets/audio/music/manifest.json", FileAccess.READ)
	man = JSON.parse_string(f.get_as_text())
	for id in ids:
		var layers: Array = man[id]["layers"]
		var files: Array[String] = []
		if layers.size() == 2:
			files = ["res://assets/audio/music/%s_calm.ogg" % id, "res://assets/audio/music/%s_int.ogg" % id]
		else:
			files = ["res://assets/audio/music/%s.ogg" % id]
		var lens: Array[float] = []
		for p in files:
			var s := AudioStreamOggVorbis.load_from_file(p)
			if s == null:
				fail("cannot load " + p)
				continue
			lens.append(s.get_length())
		if lens.size() == 2 and absf(lens[0] - lens[1]) > 0.002:
			fail("%s layers differ in length: %s" % [id, str(lens)])
		if lens.size() > 0 and absf(lens[0] - float(man[id]["dur"])) > 0.1 and bool(man[id]["loop"]):
			fail("%s length %.2f vs manifest %.2f" % [id, lens[0], float(man[id]["dur"])])
		if not music.has_track(id):
			fail("has_track false for " + id)
	# ---- playing music: every track, with a quick switch
	for id in ids:
		music.play_track(id, 0.3)
		music.set_intensity(0.5)
		var waited := 0
		while not music.is_playing() and waited < 400:
			await process_frame
			waited += 1
		if not music.is_playing():
			fail("track did not start: " + id)
		for i in 6:
			await process_frame
	music.set_intensity(1.0)
	for i in 30:
		await process_frame
	print("music: intensity ", snappedf(music.intensity, 0.01), " track ", music.track)
	music.stinger("stinger_musou")
	music.play_track("battle_99", 0.2)          # missing id falls back to a real battle track
	for i in 10:
		await process_frame
	# ---- sfx: every key flat and positional
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.make_current()
	var keys := sfx.keys()
	keys.sort()
	var n_loop := 0
	for k in keys:
		var e := sfx.entry(k)
		if bool(e["loop"]):
			n_loop += 1
			sfx.play(k)
			await process_frame
			continue
		sfx.play(k, 0.0, 0.1)
		sfx.play_at(k, Vector3(3, 0, 5), -3.0)
		await process_frame
	sfx.stop_all(0.0)
	for a in ["swing", "heavy", "hit", "hit_heavy", "clang", "block", "armor", "slam", "hurt", "musou", "musou_burst", "step", "land", "boom", "dodge", "launch", "gong"]:
		if not sfx.has_key(a):
			fail("alias missing: " + a)
		sfx.play(a)
	sfx.play("no_such_key_xyz")
	sfx.play_voice("kiai", "f", 0.0, 2.0)
	sfx.musou_loop_start("earth")
	sfx.ambience("amb_plains", 0.5)
	for i in 20:
		await process_frame
	paused = true
	for i in 10:
		await process_frame
	paused = false
	sfx.musou_loop_stop(0.1)
	sfx.ambience("", 0.2)
	for i in 20:
		await process_frame
	print("sfx stat: ", sfx.stat, " keys ", keys.size(), " loops ", n_loop)
	if int(sfx.stat["unknown"]) != 1:
		fail("expected exactly 1 unknown key, got %d" % int(sfx.stat["unknown"]))
	music.stop(0.2)
	sfx.queue_free()
	cam.queue_free()
	for i in 12:
		await process_frame
	print("audio smoke test: %d failures, %.1f s" % [errs, (Time.get_ticks_msec() - t0) / 1000.0])
	quit(1 if errs > 0 else 0)
