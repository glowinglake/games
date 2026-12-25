extends SceneTree
## Music and ambience of every campaign through the life of a battle, with the real Music and Sfx and a stand-in for the Battle node that makes the same
## audio calls as battle.gd and app.gd (briefing music -> battle track + ambience after the warm-up -> boss track and back -> pause -> victory or defeat
## music with the Battle freed -> results music -> retry: briefing -> battle again).
## tools/godot.sh next/game --headless --script res://tests/audio_flow.gd     (silent: Dummy driver). Prints AUDIO FLOW PASS or FAIL.

var fails := 0
var music: Music
var cams: Array = []

func check(ok: bool, what: String) -> void:
	if not ok:
		fails += 1
		print("  FAIL  " + what)

func _initialize() -> void:
	Engine.max_fps = 60
	create_timer(420.0).timeout.connect(func() -> void:
		print("AUDIO FLOW FAIL: timeout (a script error stops the test; read the output above)")
		quit(2))
	_run.call_deferred()

func secs(t: float) -> void:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < t * 1000.0:
		await process_frame

## Waits until cond is true (at most `limit` seconds): loading a track happens on a worker thread and takes a moment.
func until(cond: Callable, limit := 6.0) -> bool:
	var t0 := Time.get_ticks_msec()
	while float(Time.get_ticks_msec() - t0) < limit * 1000.0:
		if cond.call():
			return true
		await process_frame
	return bool(cond.call())

func peak_of(bus: String, frames: int = 30) -> float:
	var pk := -200.0
	for i in frames:
		await process_frame
		pk = maxf(pk, AudioBus.peak_db(bus))
	return pk

## The stand-in for Battle: a Node3D with its own Sfx, like battle.gd.
func make_battle() -> Node3D:
	var b := Node3D.new()
	var s := Sfx.new()
	s.name = "Sfx"
	b.add_child(s)
	root.add_child(b)
	return b

func sfx_of(b: Node3D) -> Sfx:
	return b.get_node("Sfx") as Sfx

func warm_done(b: Node3D, map: Dictionary) -> void:
	# battle.gd _warm(): after the warm-up frames
	music.play_track(str(map["music"]))
	sfx_of(b).ambience(str(map["ambience"]), 2.0)
	sfx_of(b).play("battle_start", 0.0, 0.0)

func _run() -> void:
	AudioBus.apply_settings({"master_volume": 0.9, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8})
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.make_current()
	music = Music.shared(self)
	await secs(0.4)
	var dir := DirAccess.open("res://data/campaigns")
	for f in dir.get_files():
		if f.ends_with(".json"):
			cams.append(f.get_basename())
	cams.sort()
	print("campaigns: ", cams)
	var nodes0 := 0
	for id in cams:
		var c: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/campaigns/%s.json" % id))
		var map: Dictionary = c["map"]
		var mt := str(map["music"])
		var am := str(map["ambience"])
		print("-- ", id, "  music ", mt, "  ambience ", am)
		check(music.has_track(mt), "%s: music file exists (%s)" % [id, mt])
		# loading screen: briefing music (App._play_music)
		music.play_track("briefing")
		await until(func() -> bool: return music.current_id() == "briefing" and music.deck_count() == 1)
		await secs(0.5)
		check(music.current_id() == "briefing" and music.is_playing(), "%s: briefing music plays while the battle loads" % id)
		# the Battle enters the tree and has warmed up
		var b := make_battle()
		var s := sfx_of(b)
		await secs(0.3)
		warm_done(b, map)
		music.set_intensity(0.2)
		await until(func() -> bool: return music.current_id() == mt and music.deck_count() == 1)
		await secs(0.5)
		check(music.current_id() == mt or (music.current_id().begins_with("battle_")), "%s: battle track %s plays (now %s)" % [id, mt, music.current_id()])
		check(music.deck_count() == 1, "%s: one track after the cross-fade (%d)" % [id, music.deck_count()])
		check(s.has_loop("amb") and s.has_loop("crowd"), "%s: ambience and crowd bed run" % id)
		var pa := await peak_of("Ambience")
		var pm := await peak_of("Music")
		check(pa > -70.0, "%s: ambience is audible (%.1f dB)" % [id, pa])
		check(pm > -60.0, "%s: music is audible (%.1f dB)" % [id, pm])
		# boss music and back (battle_core _music_zone)
		music.play_track("boss")
		await until(func() -> bool: return music.current_id() == "boss")
		await secs(0.5)
		check(music.current_id() == "boss", "%s: boss track plays" % id)
		music.play_track(mt)
		await until(func() -> bool: return music.current_id() == mt and music.deck_count() == 1)
		check(music.current_id() == mt and music.deck_count() == 1, "%s: back on the battle track (%s, %d decks)" % [id, music.current_id(), music.deck_count()])
		# pause (App._on_pause_requested + Battle.on_pause)
		paused = true
		s.duck_music(-8.0, 0.3, 0.6)
		await secs(0.9)
		check(music._muffle > 0.9, "%s: pause muffles the music" % id)
		check(s.has_loop("amb") and music.is_playing(), "%s: ambience and music go on in the pause" % id)
		paused = false
		await secs(0.9)
		check(music._muffle < 0.1 and AudioBus.duck_db > -0.5, "%s: resume opens the music and the duck is gone (%.1f dB)" % [id, AudioBus.duck_db])
		# musou in the pause menu case: the loop stops when the Battle ends
		s.musou_loop_start("fire")
		await secs(0.4)
		check(s.has_loop("musou"), "%s: musou loop runs" % id)
		# victory (or defeat for every third campaign): App plays the end music, then the Battle is freed
		var win := cams.find(id) % 3 != 2
		music.play_track("victory" if win else "defeat")
		await until(func() -> bool: return music.current_id() == ("victory" if win else "defeat"))
		await secs(0.5)
		b.queue_free()
		await secs(0.6)
		var pa2 := await peak_of("Ambience")
		var pb2 := await peak_of("Bed")
		check(pa2 < -60.0, "%s: the ambience is silent after the Battle is freed (%.1f dB)" % [id, pa2])
		check(pb2 < -60.0, "%s: the musou loop is silent after the Battle is freed (%.1f dB)" % [id, pb2])
		check(music.current_id() == ("victory" if win else "defeat"), "%s: %s music plays (%s)" % [id, "victory" if win else "defeat", music.current_id()])
		# results screen music
		music.play_track("results")
		await until(func() -> bool: return music.current_id() == "results" and music.deck_count() == 1)
		check(music.current_id() == "results" and music.deck_count() == 1, "%s: results music plays alone (%d decks)" % [id, music.deck_count()])
		# retry: loading (briefing), then the battle again
		music.play_track("briefing")
		await until(func() -> bool: return music.current_id() == "briefing" and music.deck_count() == 1)
		var b2 := make_battle()
		await secs(0.3)
		warm_done(b2, map)
		await until(func() -> bool: return music.current_id() == mt and music.deck_count() == 1)
		await secs(0.5)
		check(music.current_id() == mt and music.deck_count() == 1, "%s: retry: battle music again (%s)" % [id, music.current_id()])
		check(sfx_of(b2).has_loop("amb"), "%s: retry: ambience again" % id)
		check(not sfx_of(b2).has_loop("musou"), "%s: retry: no musou loop left over" % id)
		b2.queue_free()
		await secs(0.5)
		if nodes0 == 0:
			nodes0 = int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	var nodes1 := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
	print("nodes after the first campaign ", nodes0, ", after the last ", nodes1)
	check(nodes1 - nodes0 < 40, "no node leak over %d campaigns (+%d nodes)" % [cams.size(), nodes1 - nodes0])
	check(music.deck_count() <= 2, "no deck leak")
	print("AUDIO FLOW " + ("PASS" if fails == 0 else "FAIL (%d)" % fails))
	quit(fails)
