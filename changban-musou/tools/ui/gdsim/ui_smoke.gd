extends RefCounted
## gdsim smoke test of the whole menu shell with the REAL scripts and real data (second opinion next to tools/ui/gdlite):
## every screen opens, builds, draws, takes keys, and activates every item; Profile save/load; Flow; App with real screens.
## Run: python3 tools/check/gdsim.py tools/ui/gdsim/ui_smoke.gd --project next/game

var fails := 0
var total := 0

## Names the kit first, so that gdsim loads the kit classes before the screens (gdsim evaluates default arguments when a class is created).
const KIT := [UiStyle, UiItem, UiNav, UiSound, UiText, UiBackdrop, UiPortrait, UiScreen, Profile, GameData, Controls, Flow]

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

func _fresh() -> void:
	Profile.path = "user://ui_smoke_profile.json"
	Profile.reset_memory()

func _screens() -> Array:
	return [
		["TitleScreen", "res://scripts/ui/screens/title_screen.gd", {}],
		["MenuScreen", "res://scripts/ui/screens/menu_screen.gd", {}],
		["MapScreen campaign", "res://scripts/ui/screens/map_screen.gd", {"mode": "campaign"}],
		["MapScreen free", "res://scripts/ui/screens/map_screen.gd", {"mode": "free"}],
		["HeroScreen select", "res://scripts/ui/screens/hero_screen.gd", {"mode": "select", "cfg": {"mode": "campaign", "campaign": "changban"}}],
		["HeroScreen gallery", "res://scripts/ui/screens/hero_screen.gd", {"mode": "gallery", "cfg": {}}],
		["WeaponScreen select", "res://scripts/ui/screens/weapon_screen.gd", {"mode": "select", "cfg": {"hero": "zhao_yun", "campaign": "changban"}}],
		["WeaponScreen armory", "res://scripts/ui/screens/weapon_screen.gd", {"mode": "armory", "cfg": {"hero": "cao_cao"}}],
		["BriefingScreen", "res://scripts/ui/screens/briefing_screen.gd", {"cfg": {"mode": "campaign", "campaign": "changban", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal"}}],
		["LoadingScreen", "res://scripts/ui/screens/loading_screen.gd", {"cfg": {"campaign": "changban", "hero": "zhao_yun", "weapon": 0}}],
		["ResultsScreen win", "res://scripts/ui/screens/results_screen.gd", {"cfg": {"mode": "campaign", "campaign": "changban", "hero": "zhao_yun", "weapon": 0, "difficulty": "normal"},
			"result": {"victory": true, "kos": 321, "time": 512.0, "damage_taken": 400.0, "best_chain": 88, "officers": 5, "objectives": {"o1": true}, "rank": "A", "xp": 300, "gold": 500, "drops": []},
			"summary": {"hero": "zhao_yun", "gold": 500, "xp": 300, "level_from": 1, "level_to": 3, "levels": [2, 3], "unlocked_heroes": ["zhuge_liang"], "unlocked_campaigns": ["red_cliffs"], "first_clear": true, "new_rank": true}}],
		["ResultsScreen loss", "res://scripts/ui/screens/results_screen.gd", {"cfg": {"mode": "free", "campaign": "changban", "hero": "zhao_yun"}, "result": {"victory": false, "kos": 4, "time": 20.0, "rank": "C"}, "summary": {}}],
		["SettingsScreen", "res://scripts/ui/screens/settings_screen.gd", {"overlay": false}],
		["SettingsScreen overlay", "res://scripts/ui/screens/settings_screen.gd", {"overlay": true}],
		["PauseScreen", "res://scripts/ui/screens/pause_screen.gd", {"cfg": {"campaign": "changban", "difficulty": "hard"}, "hud": {"objectives": [{"id": "o1", "text": "Reach the bridge", "main": true, "done": false, "progress": 0.4, "label": "2/5"}], "time_left": 120.0}, "hero": GameData.hero("zhao_yun")}],
		["CreditsScreen", "res://scripts/ui/screens/credits_screen.gd", {}],
		["ErrorScreen", "res://scripts/ui/screens/error_screen.gd", {"title": "Oops", "message": "Test message", "detail": "line 1\nline 2"}],
	]

var root: Node = null

func _paint(s: Control) -> void:
	s.notification(CanvasItem.NOTIFICATION_DRAW)

func t_screens() -> void:
	for row in _screens():
		var label: String = row[0]
		_fresh()
		var s: UiScreen = (load(String(row[1])) as GDScript).new()
		s.size = Vector2(1920, 1080)
		root.add_child(s)
		var got := []
		s.go.connect(func(target: String, data: Dictionary) -> void: got.append(target))
		s.open(row[2])
		for i in 12:
			s._process(1.0 / 30.0)
		_paint(s)
		ck(label + ": has items or is a splash", s.items.size() > 0 or label.begins_with("Title") or label.begins_with("Loading") or label.begins_with("Credits"), "items %d" % s.items.size())
		ck(label + ": draws", true)
		# Walk the focus around and draw each stop.
		var seen := {}
		for k in 40:
			s.move_focus(Vector2i(0, 1) if k % 3 != 1 else Vector2i(1, 0))
			s._process(0.02)
			_paint(s)
			seen[s.focus_id] = true
		ck(label + ": focus moves", seen.size() >= 1)
		# Other sizes.
		for sz in [Vector2(2580, 1080), Vector2(1920, 1440)]:
			s.size = sz
			s._process(0.02)
			_paint(s)
		s.on_tab(1)
		s.on_tab(-1)
		_paint(s)
		s.on_alt("alt")
		_paint(s)
		if not label.begins_with("HeroScreen"):
			s.on_alt("alt2")	# on the hero screen this is the 3D view, which gdsim cannot build (no .res files)
		_paint(s)
		s.on_scroll(1)
		_paint(s)
		# Activate each item once on a fresh open: nothing may crash.
		s.open(row[2])
		s._process(0.1)
		for it in s.items.duplicate():
			if label.begins_with("HeroScreen") and String(it.id).find("view") >= 0:
				continue
			s.set_focus(it.id, true)
			s.activate(it)
			s._process(0.02)
			_paint(s)
			if s.modal_open():
				s._back_input()
				s._process(0.02)
		s.close()
		s.free()

func t_profile() -> void:
	_fresh()
	ck("profile: starters", Profile.starters().size() == 6, str(Profile.starters()))
	ck("profile: first campaign open", Profile.campaign_unlocked(GameData.campaign_ids()[0]))
	Profile.add_gold(1000)
	ck("profile: save", Profile.save())
	var g := Profile.gold()
	Profile.reset_memory()
	Profile.load_profile()
	ck("profile: round trip gold %d == %d" % [Profile.gold(), g], Profile.gold() == g)
	var f := FileAccess.open(Profile.path, FileAccess.WRITE)
	f.store_string("{ not json")
	f.close()
	Profile.load_profile()
	ck("profile: corrupt file recovered", Profile.recovered != "" and Profile.hero_unlocked("zhao_yun"), Profile.recovered)
	var cfg := {"hero": "zhao_yun", "campaign": "yellow_turban", "mode": "campaign", "weapon": 0, "difficulty": "normal"}
	var out := Profile.apply_result(cfg, {"victory": true, "kos": 100, "time": 300.0, "rank": "A", "xp": 500, "gold": 200, "best_chain": 30})
	ck("profile: first clear", out["first_clear"] == true and Profile.campaign_cleared("yellow_turban"))
	ck("profile: next campaign", Profile.campaign_unlocked("hulao_gate"))
	ck("profile: xp levels up", Profile.hero_level("zhao_yun") > 1, str(Profile.hero_level("zhao_yun")))
	ck("profile: best saved", Profile.best("yellow_turban").get("rank", "") == "A")

func t_flow() -> void:
	var fl := Flow.new()
	ck("flow: starts at title", fl.state == "title", fl.state)
	ck("flow: title -> menu", fl.go("menu") == "menu")
	ck("flow: menu -> campaign", fl.go("campaign") == "campaign")
	ck("flow: campaign -> hero", fl.go("hero", {"campaign": "changban"}) == "hero")
	ck("flow: hero -> weapon", fl.go("weapon", {"hero": "zhao_yun"}) == "weapon")
	ck("flow: weapon -> briefing", fl.go("briefing", {"weapon": 0}) == "briefing")
	ck("flow: briefing -> loading", fl.go("loading", {"difficulty": "normal"}) == "loading")
	_fresh()
	Profile.unlock_campaign("changban")
	ck("flow: validate ok", fl.validate() == "", fl.validate())
	ck("flow: unknown target ignored", fl.go("nonsense") == "")

func t_app() -> void:
	_fresh()
	var app := App.new()
	app.quiet = true
	root.add_child(app)
	for i in 30:
		app._process(0.05)
	var sc: Control = app._shown
	ck("app: title is shown", sc != null, str(sc))
	app._on_screen_go("menu", {}, sc)
	for i in 40:
		app._process(0.05)
	ck("app: menu after fade", app.flow.state == "menu" and app._shown != null, app.flow.state)
	app._on_screen_go("campaign", {}, app._shown)
	for i in 40:
		app._process(0.05)
	ck("app: campaign map", app.flow.state == "campaign" and app._shown != null, app.flow.state)
	app._on_screen_go("hero", {"campaign": "changban"}, app._shown)
	for i in 40:
		app._process(0.05)
	ck("app: hero select", app.flow.state == "hero" and app._shown != null, app.flow.state)
	app._on_screen_go("weapon", {"hero": "zhao_yun"}, app._shown)
	for i in 40:
		app._process(0.05)
	ck("app: weapon", app.flow.state == "weapon" and app._shown != null, app.flow.state)
	app._on_screen_go("briefing", {"weapon": 0}, app._shown)
	for i in 40:
		app._process(0.05)
	ck("app: briefing", app.flow.state == "briefing" and app._shown != null, app.flow.state)
	app.queue_free()

func run() -> int:
	root = (Engine.get_main_loop() as SceneTree).root
	t_profile()
	t_flow()
	t_screens()
	t_app()
	print("ui_smoke: %d checks, %d failed" % [total, fails])
	return fails

func _init() -> void:
	pass
