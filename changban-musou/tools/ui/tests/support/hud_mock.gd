class_name HudMock
extends Node
## Mock Battle for the Hud preview and tests. It has the members of Battle that the Hud reads (UI_CONTRACT 4) and it is its own
## director (hud_state), nav (bounds) and sim (positions), so one object is enough. Fighters are real Fighter objects with
## fields set by hand (the Hud only reads them). Presets build the scenes of tools/ui/scenarios/hud.json.
## World: +y up, the camera looks along (-sin yaw, -cos yaw); at yaw 0 it looks toward -z (north).

var player: Fighter = null
var fighters: Array[Fighter] = []
var kos := 0
var chain := 0
var chain_t := 0.0
var elapsed := 0.0
var lock_target: Fighter = null
var director: Object = null
var campaign := {}
var cfg := {"level": 12, "difficulty": "normal"}
var nav: Object = null
var sim: Object = null
## Camera (the driver or the test reads them): position, yaw, pitch (radians, negative = looking down) and vertical fov (degrees).
var cam_pos := Vector3(0.0, 4.6, 7.4)
var cam_yaw := 0.0
var cam_pitch := -0.2
var cam_fov := 60.0
var bounds := Rect2(-120.0, -100.0, 240.0, 200.0)
var state := {}
var soldiers := {0: PackedVector2Array(), 1: PackedVector2Array()}
var hurt_soldiers: Array[Dictionary] = []

func _init() -> void:
	director = self
	nav = self
	sim = self

## Director.hud_state(): the dictionary in `state`. Tests may set it to {} or to a part of the keys.
func hud_state() -> Dictionary:
	return state

## CrowdSim.positions(team)
func positions(team: int) -> PackedVector2Array:
	return soldiers[team]

## CrowdSim.hurt_bars(...)
func hurt_bars(_origin: Vector2, _max_dist := 34.0, _window := 2.6, _limit := 24) -> Array[Dictionary]:
	return hurt_soldiers

## Sets one member by name (the driver calls it for scenario events).
func put(key: String, v: Variant) -> void:
	set(key, v)

# ---------------------------------------------------------------- builders

func clear() -> void:
	player = null
	fighters = []
	kos = 0
	chain = 0
	chain_t = 0.0
	elapsed = 0.0
	lock_target = null
	state = {}
	soldiers = {0: PackedVector2Array(), 1: PackedVector2Array()}
	hurt_soldiers = []

func hero_fighter(hero: String, team: int, pos: Vector2, hp_frac: float, officer_id := "", boss := false) -> Fighter:
	var f := Fighter.new()
	f.data = GameData.hero(hero).duplicate()
	f.hero_id = hero
	f.team = team
	f.hp_max = 100.0 if team == 0 else 600.0
	f.hp = f.hp_max * hp_frac
	f.officer_id = officer_id
	f.boss = boss
	f.display_name = String(f.data.get("name", hero))
	f.position = Vector3(pos.x, 0.0, pos.y)
	f.global_position = f.position
	f.yaw = PI
	fighters.append(f)
	return f

func generic_officer(en: String, cn: String, team: int, pos: Vector2, hp_frac: float, officer_id: String) -> Fighter:
	var f := Fighter.new()
	f.data = GameData.hero("zhao_yun").duplicate()   # a generic officer wears a template hero, as BattleCore does it
	f.data["generic"] = {"name": en, "name_cn": cn}
	f.data["name"] = en
	f.team = team
	f.hp_max = 400.0
	f.hp = 400.0 * hp_frac
	f.officer_id = officer_id
	f.display_name = en
	f.position = Vector3(pos.x, 0.0, pos.y)
	f.global_position = f.position
	fighters.append(f)
	return f

func make_player(hero: String, hp_frac: float, gauge: float) -> Fighter:
	player = hero_fighter(hero, 0, Vector2.ZERO, hp_frac)
	player.player = true
	player.gauge = gauge * 100.0
	player.yaw = PI
	return player

func move_player(to: Vector2) -> void:
	player.position = Vector3(to.x, 0.0, to.y)
	player.global_position = player.position

func scatter(team: int, center: Vector2, n: int, spread: float, seed_v: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_v
	var pts := PackedVector2Array()
	for i in n:
		var a := rng.randf() * TAU
		var d := sqrt(rng.randf()) * spread
		pts.append(center + Vector2(cos(a), sin(a)) * d)
	soldiers[team] = pts

func base_state() -> Dictionary:
	return {"objectives": [], "bases": [], "morale_ally": 0.9, "morale_enemy": 0.7, "time_left": -1.0, "chase": null}

# ---------------------------------------------------------------- presets

func preset(id: String) -> void:
	clear()
	state = base_state()
	elapsed = 20.0
	match id:
		"calm":
			_calm()
		"combat":
			_combat()
		"boss":
			_boss()
		"tutorial":
			_tutorial()
		"behind":
			_behind()
		"defeat":
			_defeat()
		"worst":
			_worst()
		"changban":
			_changban()
		"guandu":
			_guandu()
		"hefei":
			_hefei()
		"dingjun":
			_dingjun()
		"wuzhang":
			_wuzhang()
		"duel":
			_duel()
		"siege":
			_siege()
		"build":
			_build()
		"stack":
			_stack()
		"stack_top":
			_stack_top()
		"all_new":
			_all_new()

func _objectives() -> Array:
	return [
		{"id": "o1", "text": "Defeat the officers who guard the north gate", "main": true, "done": false, "failed": false, "progress": 0.4, "label": "2/5", "pos": Vector2(-30.0, -60.0)},
		{"id": "o2", "text": "Protect the refugees on the road", "main": false, "done": false, "failed": false, "progress": 0.0, "label": "", "pos": null},
		{"id": "o3", "text": "Capture the bridge", "main": false, "done": true, "failed": false, "progress": 1.0, "label": "", "pos": null},
		{"id": "o4", "text": "Escort the wagon", "main": false, "done": false, "failed": true, "progress": 0.0, "label": "", "pos": null},
	]

func _bases() -> Array:
	return [
		{"id": "gate_n", "name": "North Gate", "pos": Vector2(-30.0, -60.0), "radius": 9.0, "owner": "enemy", "capture": 0.0, "contested": false},
		{"id": "camp", "name": "Main Camp", "pos": Vector2(18.0, 36.0), "radius": 12.0, "owner": "ally", "capture": 1.0, "contested": false},
		{"id": "bridge", "name": "Changban Bridge", "pos": Vector2(52.0, -12.0), "radius": 8.0, "owner": "neutral", "capture": 0.3, "contested": true},
		{"id": "far", "name": "Far Ford", "pos": Vector2(-60.0, 70.0), "radius": 8.0, "owner": "enemy", "capture": 0.0, "contested": false},
	]

func _calm() -> void:
	make_player("zhao_yun", 1.0, 0.2)
	kos = 12
	state["objectives"] = [_objectives()[0], _objectives()[1]]
	state["bases"] = _bases()
	state["time_left"] = 412.0
	state["chase"] = {"text": "Defeat the officers who guard the north gate", "dist": 66.0}
	scatter(0, Vector2(12.0, 20.0), 70, 22.0, 3)
	scatter(1, Vector2(-26.0, -50.0), 120, 26.0, 4)

func _combat() -> void:
	var p := make_player("zhao_yun", 0.35, 0.7)
	p.statuses = {"burn": 4.0, "atk_up": 9.0, "armor": 0.0}
	kos = 299
	chain = 87
	chain_t = 1.6
	state["objectives"] = _objectives()
	state["bases"] = _bases()
	state["time_left"] = 24.0
	state["morale_ally"] = 0.55
	state["morale_enemy"] = 0.62
	state["chase"] = {"text": "Reach the north gate", "dist": 58.0}
	hero_fighter("hua_xiong", 1, Vector2(-5.0, -12.0), 0.62, "hua_xiong")
	lock_target = hero_fighter("xu_huang", 1, Vector2(4.0, -17.0), 0.38, "xu_huang")
	generic_officer("Captain of the Imperial Guard", "禁軍統領", 1, Vector2(-10.0, -24.0), 0.9, "guard_1")
	hero_fighter("zhang_fei", 0, Vector2(9.0, -6.0), 0.8, "zhang_fei")
	generic_officer("Yue Jin", "", 0, Vector2(16.0, -12.0), 0.7, "yue_jin")
	scatter(0, Vector2(6.0, -6.0), 60, 18.0, 5)
	scatter(1, Vector2(-2.0, -22.0), 170, 24.0, 6)

func _boss() -> void:
	make_player("zhao_yun", 0.72, 1.0)
	kos = 188
	chain = 24
	chain_t = 1.2
	state["objectives"] = [_objectives()[0], _objectives()[2]]
	state["bases"] = _bases()
	state["morale_ally"] = 0.82
	state["morale_enemy"] = 0.38
	state["time_left"] = 205.0
	state["chase"] = null
	state["bases"][0]["pos"] = Vector2(1.0, -4.0)
	state["bases"][0]["capture"] = 0.6
	state["bases"][0]["contested"] = false
	hero_fighter("dong_zhuo", 1, Vector2(0.0, -26.0), 0.64, "dong_zhuo", true)
	hero_fighter("hua_xiong", 1, Vector2(-9.0, -15.0), 0.9, "hua_xiong")
	scatter(0, Vector2(4.0, 4.0), 50, 14.0, 7)
	scatter(1, Vector2(0.0, -24.0), 120, 20.0, 8)

func _tutorial() -> void:
	make_player("zhao_yun", 1.0, 0.3)
	state["objectives"] = [_objectives()[0]]
	state["bases"] = [_bases()[0], _bases()[1]]
	state["chase"] = {"text": "Reach the north gate", "dist": 66.0}
	hero_fighter("xu_huang", 1, Vector2(2.0, -18.0), 1.0, "xu_huang")
	scatter(0, Vector2(8.0, 14.0), 40, 12.0, 9)
	scatter(1, Vector2(-8.0, -30.0), 90, 18.0, 10)

func _behind() -> void:
	make_player("zhao_yun", 0.22, 0.4)
	cam_pos = Vector3(0.0, 3.6, 4.6)
	cam_pitch = -0.14
	kos = 56
	chain = 8
	chain_t = 0.9
	state["objectives"] = [_objectives()[0]]
	state["bases"] = _bases()
	hero_fighter("hua_xiong", 1, Vector2(1.5, 5.2), 0.9, "hua_xiong").phase = "attack"
	hero_fighter("xu_huang", 1, Vector2(-26.0, 9.0), 0.7, "xu_huang")
	hero_fighter("cao_ren", 1, Vector2(30.0, 6.0), 0.8, "cao_ren")
	generic_officer("Elite Spearman", "精銳槍兵", 1, Vector2(-5.0, -14.0), 0.5, "spear_1")
	scatter(0, Vector2(0.0, 4.0), 30, 12.0, 11)
	scatter(1, Vector2(0.0, 12.0), 140, 22.0, 12)

func _defeat() -> void:
	make_player("zhao_yun", 0.0, 0.0)
	player.hp = 0.0
	kos = 342
	state["objectives"] = [_objectives()[0]]
	state["bases"] = _bases()
	hero_fighter("hua_xiong", 1, Vector2(-5.0, -10.0), 0.9, "hua_xiong")

func _worst() -> void:
	make_player("zhao_yun", 0.5, 1.0)
	player.statuses = {"burn": 5.0, "freeze": 2.0, "poison": 8.0, "shock": 3.0, "slow": 6.0, "stun": 1.0, "atk_up": 9.0, "def_up": 12.0, "speed_up": 3.0, "regen": 15.0, "armor": 0.0, "haste": 4.0, "rage": 7.0, "fire_ward": 5.0}
	kos = 9999
	chain = 250
	chain_t = 2.0
	state["objectives"] = _objectives()
	state["objectives"][0]["text"] = "Defeat all of the officers of the Wei vanguard, who hold the north gate of Changban, before the sun sets over the river"
	state["objectives"][1]["text"] = "Protect"
	state["bases"] = _bases()
	state["time_left"] = 12.0
	state["chase"] = {"text": "Reach the north gate of Changban before the enemy cavalry arrives", "dist": 1260.0}
	var boss := generic_officer("Zhang Liao, the Terror of Xiaoyao Ford, Commander of the Left Wing", "張遼", 1, Vector2(0.0, -30.0), 0.5, "zl")
	boss.boss = true
	lock_target = boss
	generic_officer("An Officer With A Name That Is Far Too Long To Fit Anywhere", "名字非常非常長的軍官", 1, Vector2(-9.0, -16.0), 0.7, "long_1")

# ---------------------------------------------------------------- campaign presets (the new hud_state keys, docs/DIRECTOR.md section 6)

func _obj(id: String, text: String, main: bool, progress: float, label: String, pos: Variant, hint := 0.0) -> Dictionary:
	return {"id": id, "text": text, "main": main, "done": false, "failed": false, "progress": progress, "label": label, "pos": pos, "hint_radius": hint}

## Changban: A-Dou is carried (carry bar), an escort objective, a countdown.
func _changban() -> void:
	var p := make_player("zhao_yun", 0.74, 0.35)
	p.statuses = {"burn": 4.0, "armor": 0.0}
	kos = 64
	chain = 12
	chain_t = 1.4
	state["objectives"] = [_obj("o1", "Escort A-Dou to the ford at Changban Bridge", true, 0.35, "", Vector2(-18.0, -64.0)), _obj("o2", "Hold off the Cao cavalry", false, 0.4, "12/30", null)]
	state["chase"] = {"text": "Escort A-Dou to the ford at Changban Bridge", "dist": 71.0}
	state["carry"] = {"id": "a_dou", "name": "A-Dou", "hp": 38.0, "hp_max": 60.0}
	state["timers"] = [{"id": "bridge", "text": "The bridge holds for", "left": 96.0}]
	state["time_left"] = -1.0
	state["morale_ally"] = 0.5
	state["morale_enemy"] = 0.8
	hero_fighter("xu_huang", 1, Vector2(-4.0, -20.0), 0.8, "xu_huang")
	hero_fighter("zhang_fei", 0, Vector2(12.0, -10.0), 0.9, "zhang_fei")
	scatter(0, Vector2(4.0, -2.0), 40, 10.0, 21)
	scatter(1, Vector2(-6.0, -26.0), 120, 18.0, 22)

## Guandu: the stealth alarm meter, a vague objective (hint circle), a dawn countdown.
func _guandu() -> void:
	make_player("cao_cao", 1.0, 0.1)
	kos = 8
	state["objectives"] = [_obj("o1", "Find the grain depot at Wuchao", true, 0.0, "", Vector2(26.0, -46.0), 22.0)]
	state["chase"] = {"text": "Find the grain depot at Wuchao", "dist": 53.0}
	state["alert"] = {"on": true, "disguised": true, "value": 62.0, "stage": 2}
	state["timers"] = [{"id": "dawn", "text": "Dawn breaks in", "left": 140.0}]
	state["bases"] = [_bases()[0], _bases()[1]]
	state["bases"][0]["pos"] = Vector2(26.0, -46.0)
	state["morale_ally"] = 0.7
	state["morale_enemy"] = 0.9
	hero_fighter("xu_huang", 1, Vector2(8.0, -22.0), 1.0, "xu_huang")
	scatter(0, Vector2(2.0, 6.0), 6, 5.0, 31)
	scatter(1, Vector2(16.0, -36.0), 60, 20.0, 32)

## Hefei: ally reserve counter, two countdown lines.
func _hefei() -> void:
	make_player("zhang_liao", 0.9, 0.5)
	kos = 212
	chain = 30
	chain_t = 1.0
	state["objectives"] = [_obj("o1", "Break the Wu siege camp", true, 0.45, "2/5", Vector2(-22.0, -50.0)), _obj("o2", "Keep the east gate", false, 0.0, "", null)]
	state["reserve"] = {"n": 548, "max": 800}
	state["timers"] = [{"id": "t1", "text": "Reinforcements from Hefei", "left": 12.0}, {"id": "t2", "text": "Sun Quan withdraws in", "left": 205.0}]
	state["bases"] = _bases()
	state["morale_ally"] = 0.62
	state["morale_enemy"] = 0.45
	hero_fighter("gan_ning", 1, Vector2(-6.0, -18.0), 0.7, "gan_ning")
	scatter(0, Vector2(2.0, 0.0), 70, 12.0, 41)
	scatter(1, Vector2(-8.0, -30.0), 120, 20.0, 42)

## Dingjun: the signal flag (a flag buff with a timer ring) and a chip.
func _dingjun() -> void:
	var p := make_player("huang_zhong", 0.8, 0.8)
	p.statuses = {"atk_up": 9.0, "speed_up": 14.0}
	kos = 120
	chain = 41
	chain_t = 1.5
	state["objectives"] = [_obj("o1", "Wait for the signal, then charge down the slope", true, 0.6, "", Vector2(0.0, -70.0))]
	state["buffs"] = [{"name": "signal", "left": 42.0, "flag": true}, {"name": "volley", "left": 12.0, "flag": false}]
	state["morale_ally"] = 0.85
	state["morale_enemy"] = 0.5
	hero_fighter("xiahou_dun", 1, Vector2(-3.0, -24.0), 0.6, "xiahou_dun")
	scatter(0, Vector2(0.0, 6.0), 60, 12.0, 51)
	scatter(1, Vector2(-2.0, -30.0), 150, 20.0, 52)

## Wuzhang: wind compass, fire nodes on the minimap, the burning counter and a burn objective.
func _wuzhang() -> void:
	make_player("zhuge_liang", 1.0, 0.3)
	kos = 40
	state["objectives"] = [_obj("o1", "Set the supply decks on fire", true, 0.375, "3/8", Vector2(-20.0, -44.0))]
	state["wind"] = Vector2(0.62, -0.5) * 1.1
	var nodes: Array = []
	var states := ["burning", "burning", "burning", "burnt", "idle", "idle", "cut", "idle"]
	for i in 8:
		var a := float(i) * 0.9 + 0.3
		nodes.append({"id": "d%d" % i, "group": "decks", "state": states[i], "pos": Vector2(cos(a), sin(a)) * (14.0 + 7.0 * i), "radius": 10.0})
	state["fire_nodes"] = nodes
	state["timers"] = []
	state["morale_ally"] = 0.7
	state["morale_enemy"] = 0.6
	scatter(0, Vector2(2.0, 4.0), 30, 8.0, 61)
	scatter(1, Vector2(-14.0, -34.0), 90, 18.0, 62)

## A duel: the title strip, a boss opponent.
func _duel() -> void:
	make_player("zhao_yun", 0.8, 0.2)
	kos = 5
	state["objectives"] = [_obj("o1", "Defeat Ma Chao in single combat", true, 0.3, "", null)]
	state["duel"] = {"a": "player", "b": "ma_chao", "left": 52.0}
	state["morale_ally"] = 0.8
	state["morale_enemy"] = 0.8
	var b := hero_fighter("ma_chao", 1, Vector2(0.0, -14.0), 0.7, "ma_chao", true)
	b.phase = "attack"

## A siege: base attacked (blinking), a lost timer in red, a second base on the rim.
func _siege() -> void:
	make_player("sun_ce", 0.55, 0.2)
	kos = 90
	chain = 5
	chain_t = 1.0
	state["bases"] = _bases()
	state["bases"][1]["owner"] = "ally"
	state["bases"][1]["attacked"] = true
	state["bases"][1]["lost_left"] = 25.0
	state["bases"][1]["name"] = "North Gate"
	state["bases"][0]["owner"] = "ally"
	state["bases"][0]["attacked"] = true
	state["bases"][0]["lost_left"] = 71.0
	state["bases"][0]["name"] = "East Camp"
	state["objectives"] = [_obj("o1", "Hold the gates until the fleet arrives", true, 0.5, "", null)]
	state["time_left"] = 150.0
	state["morale_ally"] = 0.4
	state["morale_enemy"] = 0.9
	hero_fighter("lu_xun", 1, Vector2(-5.0, -16.0), 0.9, "lu_xun")
	scatter(0, Vector2(12.0, 28.0), 20, 8.0, 71)
	scatter(1, Vector2(16.0, 30.0), 60, 10.0, 72)

## A build site: the player stands in a neutral base that is being built.
func _build() -> void:
	make_player("cao_ren", 1.0, 0.2)
	kos = 33
	state["bases"] = [{"id": "ws_w", "name": "West Wall", "pos": Vector2(0.0, 0.0), "radius": 10.0, "owner": "neutral", "capture": 0.0, "contested": false, "build": 0.42, "attacked": false, "lost_left": -1.0}]
	state["objectives"] = [_obj("o1", "Raise the west wall", true, 0.42, "42%", Vector2(0.0, 0.0))]
	scatter(0, Vector2(0.0, 2.0), 8, 4.0, 81)

## Four officers at the same screen place (name plates must stack).
func _stack() -> void:
	make_player("zhao_yun", 0.9, 0.4)
	kos = 31
	state["objectives"] = [_objectives()[0]]
	state["bases"] = [_bases()[1]]
	hero_fighter("xu_huang", 1, Vector2(0.0, -16.0), 0.9, "xu_huang")
	hero_fighter("hua_xiong", 1, Vector2(0.4, -16.3), 0.6, "hua_xiong")
	hero_fighter("cao_ren", 1, Vector2(-0.3, -16.6), 0.8, "cao_ren")
	generic_officer("Captain of the Imperial Guard", "禁軍統領", 1, Vector2(0.2, -17.0), 0.4, "guard_1")
	scatter(1, Vector2(0.0, -20.0), 60, 8.0, 91)

## Officers far away (plates high on the screen) with a boss bar and a dialogue panel on top.
func _stack_top() -> void:
	make_player("zhao_yun", 0.9, 0.4)
	kos = 31
	state["objectives"] = [_objectives()[0]]
	hero_fighter("dong_zhuo", 1, Vector2(0.0, -40.0), 0.8, "dong_zhuo", true)
	hero_fighter("xu_huang", 1, Vector2(1.0, -41.0), 0.9, "xu_huang")
	hero_fighter("hua_xiong", 1, Vector2(-1.0, -41.5), 0.6, "hua_xiong")
	hero_fighter("cao_ren", 1, Vector2(0.5, -42.0), 0.8, "cao_ren")
	hero_fighter("zhang_liao", 1, Vector2(-0.5, -42.5), 0.5, "zhang_liao")

## Everything at once (the busiest screen): checks that the blocks do not collide.
func _all_new() -> void:
	var p := make_player("zhao_yun", 0.45, 1.0)
	p.statuses = {"burn": 4.0, "atk_up": 9.0, "armor": 0.0, "regen": 11.0}
	kos = 187
	chain = 33
	chain_t = 1.4
	state["objectives"] = [_obj("o1", "Escort A-Dou to the ford", true, 0.35, "", Vector2(-18.0, -64.0), 16.0), _obj("o2", "Burn the supply decks", false, 0.25, "2/8", Vector2(30.0, -30.0)), _objectives()[2]]
	state["chase"] = {"text": "Escort A-Dou to the ford", "dist": 71.0}
	state["time_left"] = 95.0
	state["carry"] = {"id": "a_dou", "name": "A-Dou", "hp": 14.0, "hp_max": 60.0}
	state["reserve"] = {"n": 120, "max": 800}
	state["timers"] = [{"id": "t1", "text": "Dawn breaks in", "left": 14.0}, {"id": "t2", "text": "Relief arrives in", "left": 160.0}]
	state["buffs"] = [{"name": "signal", "left": 8.0, "flag": true}, {"name": "volley", "left": 30.0, "flag": false}]
	state["alert"] = {"on": true, "disguised": true, "value": 38.0, "stage": 1}
	state["wind"] = Vector2(-0.5, 0.4)
	state["duel"] = {"a": "player", "b": "ma_chao", "left": 7.0}
	var nodes: Array = []
	var states := ["burning", "burning", "idle", "burnt"]
	for i in 4:
		nodes.append({"id": "d%d" % i, "group": "decks", "state": states[i], "pos": Vector2(cos(i * 1.4), sin(i * 1.4)) * (20.0 + 8.0 * i), "radius": 10.0})
	state["fire_nodes"] = nodes
	state["bases"] = _bases()
	state["bases"][1]["attacked"] = true
	state["bases"][1]["lost_left"] = 18.0
	state["bases"][1]["name"] = "Main Camp"
	state["morale_ally"] = 0.35
	state["morale_enemy"] = 0.55
	hero_fighter("ma_chao", 1, Vector2(0.0, -12.0), 0.7, "ma_chao", true)
	lock_target = hero_fighter("xu_huang", 1, Vector2(3.0, -17.0), 0.4, "xu_huang")
	hero_fighter("hua_xiong", 1, Vector2(-3.0, -22.0), 0.6, "hua_xiong")
	scatter(0, Vector2(6.0, -6.0), 60, 18.0, 5)
	scatter(1, Vector2(-2.0, -22.0), 170, 24.0, 6)
