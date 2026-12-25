class_name BattleCore
extends RefCounted
## All battle rules without a scene (docs/INTERFACES.md 8): fighters, damage flow, KO count, officers, hazards,
## lock-on, officer introduction, results. Battle (battle.gd) draws it, gdsim runs it.
## Presentation leaves as events in take_events(). The core never calls Fx, Sfx, Hud or World.
## OfficerAI and Director get this object as their `battle` argument (duck typed members: player, fighters, sim, nav,
## director, difficulty, time, cfg, campaign, rng, kos, damage_taken).

const DIFF := {
	"easy": {"dmg_in": 0.6, "officer_hp": 0.8, "tele": 1.35, "heal": 1.5},        # dmg_in is the only knob for soldier damage (team-lead 02:3x):
	"normal": {"dmg_in": 0.85, "officer_hp": 1.0, "tele": 1.0, "heal": 1.0},      # with the older 0.6/1.0/1.35/1.8 crowd measured an idle hero:
	"hard": {"dmg_in": 1.0, "officer_hp": 1.25, "tele": 0.85, "heal": 1.0},       # easy 60..150 s, normal 27..46 s, hard 17..21 s, nightmare 13..27 s
	"nightmare": {"dmg_in": 1.35, "officer_hp": 1.5, "tele": 0.7, "heal": 0.5}}
const HEAL := {"officer": 0.20, "base": 0.25, "captain": 0.05}   # provisions: share of the player's max hp (x DIFF heal)
const OFFICER_HP := 2.6        # officer health = hero health x this x difficulty
const BOSS_CAP := Vector2(0.25, 0.45)   # most that one hit of an officer or boss takes from the player: 25 % of his max hp, a musou hit 45 % (on normal)
const BOSS_HP := 2.3           # extra factor for a boss
const OFFICER_LEVEL_GAIN := 0.4 # campaign levels go up to 2.2 and scale hp, attack AND defence: use only this share
const COMBO_WINDOW := 2.2
const STOP_SCALE := 0.06       # world speed during hit-stop (the present value)
const MAX_EVENTS := 900
const SUMMON_MIX := {"xiliang_guard": {"sword": 0.7, "captain": 0.3}}     # `unit` of a hero boss.summon -> crowd mix
const MAX_PLANTED := 96        # planted delayed hits alive at the same time
const GENERIC_HERO := {"bow": "huang_zhong", "archer": "huang_zhong", "fan": "zhuge_liang", "staff": "zhuge_liang", "dual": "sun_shangxiang",
	"halberd": "lu_bu", "guandao": "guan_yu", "axe": "xu_chu", "mace": "dian_wei", "spear": "zhao_yun", "sword": "zhao_yun"}

var cfg: Dictionary = {}
var campaign: Dictionary = {}
var difficulty := "normal"
var time := 0.0
var fighters: Array[Fighter] = []
var player: Fighter = null
var player_horse: Horse = null
var sim: CrowdSim = null
var nav: NavMap = null
var director: Director = null
var projectiles := Projectiles.new()
var rng := RandomNumberGenerator.new()
var kos := 0                   # soldiers KO'd by the player (and the player's projectiles)
var allied_kos := 0            # soldiers KO'd by the player's side
var chain := 0
var chain_t := 0.0
var best_chain := 0
var damage_taken := 0.0
var officer_kos := 0
var result: Dictionary = {}
var done := false
var g := 0.0                   # game time step of the last tick (hit-stop and slow motion applied)
var intensity := 0.0           # music intensity 0..1
var hitstop_scale := 1.0       # setting
var lock_target: Fighter = null
var hazards: Array = []
var delayed: Array = []        # planted hits: {left, h, origin, fwd, src, team, mark, feet, yaw, fx}
var drops: Array = []
var events: Array = []

var _ais: Array = []           # OfficerAI for each AI fighter, same index as _ai_f
var _ai_f: Array[Fighter] = []
var _uid := 1
var _stop_t := 0.0
var _slow_t := 0.0
var _slow_scale := 1.0
var _ending := ""
var _end_t := 0.0
var _player_dead_sent := false
var _intro_t := 0.0
var _intro_f: Fighter = null
var _intro_acc := 0.0
var _intro_cool := 1.0
var _intro_seen := {}
var _ko_sfx := 0
var _music_cmd_t := 0.0       # seconds since the Director chose a track (the boss music logic waits)
var _boss_t := 0.0
var _boss_on := false
var _music_acc := 0.0
var stats := {"strikes": 0, "soldiers_hit": 0, "fighters_hit": 0, "player_strikes": 0}    # counters for tools and tests
var perf := {"tick": 0.0, "think": 0.0, "fighters": 0.0, "sim": 0.0, "rest": 0.0}      # smoothed milliseconds of the last frames
var _build := 0                # setup step (begin / build_step)
var _build_defs: Array = []
var duel: Dictionary = {}      # running duel: a, b (Fighter), center, radius
var buffs: Array = []          # Director buffs: {name, left, team, who, dmg, speed, reach, zone, flat_dmg, flat_speed}
var _freeze_t := 0.0           # world time stop of a move `freeze` (real seconds left)
var _gauge_full := false
var _low_t := 0.0
const FREEZE_SCALE := 0.02     # world speed during a freeze

## Builds nav, crowd, fighters and director in one call (gdsim). campaign_override is for tests.
func setup(cfg_: Dictionary, campaign_override := {}) -> void:
	begin(cfg_, campaign_override)
	while not build_step():
		pass

## Starts the setup in small steps: Battle calls build_step() once per frame while it loads.
func begin(cfg_: Dictionary, campaign_override := {}) -> void:
	cfg = cfg_
	difficulty = str(cfg.get("difficulty", "normal"))
	if not DIFF.has(difficulty):
		difficulty = "normal"
	rng.seed = int(cfg.get("seed", 1))
	campaign = campaign_override if not campaign_override.is_empty() else GameData.campaign(str(cfg.get("campaign", "")))
	_build = 0
	_build_defs.clear()

## One step of about 10 ms: nav, player, crowd, director, then one officer per call. True when the setup is complete.
func build_step() -> bool:
	if _build >= 4:
		if _build_defs.size() > 0:
			spawn_officer(_build_defs.pop_front())
		return _build_defs.is_empty()
	match _build:
		0:
			nav = NavMap.new()
			nav.build(campaign.get("map", {}))
		1:
			_make_player()
		2:
			sim = CrowdSim.new()
			var soldiers: Dictionary = campaign.get("soldiers", {})
			sim.setup({"campaign": campaign, "difficulty": difficulty, "reserve": int(soldiers.get("reserve", 60)), "looks": _looks()}, nav, rng.randi())
		3:
			director = Director.new()       # before the officers: the AI of a guardian looks for the bases of the Director
			director.setup(campaign, self)
			for def in campaign.get("officers", []):
				if def is Dictionary and str(def.get("arrive", "start")) != "event":
					_build_defs.append(def)
	_build += 1
	return false

func _looks() -> Dictionary:
	if cfg.has("looks"):
		return cfg["looks"]
	const IDX := {"shu": 0, "wei": 1, "wu": 2, "other": 3}
	var k := _kingdoms()
	return {"0": IDX.get(k[0], 0), "1": IDX.get(k[1], 1)}

## Kingdom of the player side and of the foe side: [mine, foe].
func _kingdoms() -> Array:
	const FOE := {"shu": "wei", "wei": "shu", "wu": "wei", "other": "wei"}
	var mine := GameData.kingdom_of(str(cfg.get("hero", "")))
	if mine == "":
		mine = str(campaign.get("kingdom", "shu"))
	var foe := str(campaign.get("enemy_kingdom", FOE.get(mine, "wei")))
	if foe == mine:      # the hero of the foe kingdom: the campaign kingdom is the look of the player side, else a neutral look
		var camp := str(campaign.get("kingdom", "shu"))
		mine = camp if camp != foe else "other"
	return [mine, foe]

static func level_scale(level: int) -> float:
	return 1.0 + 0.58 * float(clampi(level, 1, 30) - 1) / 29.0

func _make_player() -> void:
	var defaults: Array = campaign.get("default_heroes", [])
	var hero_id := str(cfg.get("hero", defaults[0] if defaults.size() > 0 else "zhao_yun"))
	player = Fighter.new()
	player.setup(hero_id, int(cfg.get("weapon", 0)), 0, float(cfg.get("level_scale", level_scale(int(cfg.get("level", 1))))))
	player.player = true
	player.took_hit.connect(_on_player_hit)
	player.dmg_in = float(DIFF[difficulty]["dmg_in"])
	player.boss_cap = BOSS_CAP * player.dmg_in / float(DIFF["normal"]["dmg_in"])
	player.gauge = float(cfg.get("start_gauge", 40.0))
	player.nav = nav
	player.uid = _next_uid()
	player.rng.seed = rng.randi()
	var st: Dictionary = campaign.get("start", {})
	var p: Array = st.get("pos", [0.0, 0.0])
	player.position = Vector3(float(p[0]), 0.0, float(p[1]))
	player.yaw = deg_to_rad(float(st.get("yaw", 180.0)))
	fighters.append(player)
	events.append({"type": "fighter_added", "f": player})
	var hk := GameData.kingdom_of(hero_id)
	if hk == "":
		hk = str(campaign.get("kingdom", "shu"))
	player_horse = Horse.new()
	var side_v := Vector3(cos(player.yaw), 0.0, -sin(player.yaw))
	var hpos := player.position + side_v * 2.5
	player_horse.setup(hero_id, hk, hpos, player.yaw, nav)
	player.mount_horse = player_horse
	events.append({"type": "horse_added", "h": player_horse})

## Every damage the player takes (officers, projectiles, soldiers, fire) comes here through the took_hit signal.
func _on_player_hit(_f: Fighter, amount: float, _res: String) -> void:
	if amount > 0.0:
		damage_taken += amount
		if director != null:
			director.notify("player_hit", {"amount": amount})

func _next_uid() -> int:
	_uid += 1
	return _uid

func _team_of(v: Variant) -> int:
	if v is String:
		return 0 if (v == "ally" or v == "player") else 1
	return int(v)

func _generic_hero(def: Dictionary) -> String:
	var gen: Dictionary = def.get("generic", {})
	var cands: Array = []
	if gen.has("hero"):
		cands.append(str(gen["hero"]))
	var w := str(gen.get("weapon", "sword")).to_lower()
	for k in GENERIC_HERO:
		if w.find(str(k)) >= 0:
			cands.append(GENERIC_HERO[k])
	cands.append("zhao_yun")
	for c in cands:
		if not GameData.hero(str(c)).is_empty():
			return str(c)
	var ids := GameData.hero_ids()
	return ids[0] if ids.size() > 0 else "zhao_yun"

## Creates an officer from a campaign officer entry or a Director command. Returns the new Fighter (null if skipped).
func spawn_officer(def: Dictionary) -> Fighter:
	var hero: Variant = def.get("hero", null)
	var hero_id := str(hero) if (hero != null and str(hero) != "") else ""
	var team := _team_of(def.get("team", 1))
	if team == 0 and hero_id != "" and player != null and hero_id == player.hero_id:
		return null     # the player is this hero already
	if bool(def.get("skip_if_player", false)) and hero_id != "" and player != null and hero_id == player.hero_id:
		return null
	var id := str(def.get("id", ""))
	if id != "":
		for old in fighters:
			if old.officer_id == id and old.alive():
				return old
	var generic: Dictionary = def.get("generic", {})
	var level := 1.0 + (float(def.get("level", 1.0)) - 1.0) * OFFICER_LEVEL_GAIN
	var boss := bool(def.get("boss", false))
	var which := _officer_look(def)
	hero_id = str(which[0])
	var tier := int(which[1])
	var f := Fighter.new()
	f.setup(hero_id, tier, team, level)
	f.body_id = str(which[2])
	if not generic.is_empty():
		f.data = f.data.duplicate()
		f.data["generic"] = generic
		f.data["name"] = str(generic.get("name", f.data.get("name", "")))
		f.data["name_cn"] = str(generic.get("name_cn", ""))       # not the name of the donor hero
		f.data["title"] = str(generic.get("title", ""))
		f.data["title_cn"] = str(generic.get("title_cn", ""))
		f.data["courtesy"] = ""
		f.display_name = str(f.data["name"])
	f.officer_id = id
	f.defeat_style = str(def.get("defeat_style", ""))
	f.boss = boss
	f.start_boss()
	f.kind = str(def.get("ai", "charger"))
	f.nav = nav
	f.uid = _next_uid()
	f.rng.seed = rng.randi()
	f.scale_hp(OFFICER_HP * float(DIFF[difficulty]["officer_hp"]) * (BOSS_HP if boss else 1.0) * float(def.get("hp_mult", 1.0)))
	f.hp_floor = clampf(float(def.get("hp_floor", def.get("min_hp_pct", 0.0))), 0.0, 1.0)
	var sh_v: Variant = def.get("shield", false)
	f.shield = (sh_v is bool and bool(sh_v)) or (sh_v is Dictionary and not (sh_v as Dictionary).is_empty())
	f.protect = bool(def.get("protect", false))
	f.walk_mult = float(def.get("speed", 1.0))
	f.tele_scale = float(DIFF[difficulty]["tele"])
	f.gauge = float(def.get("gauge", rng.randf_range(0.0, 30.0)))
	var pv: Variant = def.get("pos", [0.0, 0.0])
	var p2 := Vector2(float(pv[0]), float(pv[1])) if pv is Array else (pv as Vector2)
	f.position = Vector3(p2.x, 0.0, p2.y)
	var look := (player.pos2() - p2) if player != null else -p2
	f.yaw = atan2(look.x, look.y) if look.length() > 0.01 else 0.0
	fighters.append(f)
	var ai := OfficerAI.new()
	ai.setup(f, f.kind, self)
	_ais.append(ai)
	_ai_f.append(f)
	events.append({"type": "fighter_added", "f": f})
	return f

## [hero id of the body, weapon tier] of an officer def (a generic officer takes a donor hero by its weapon word).
func _officer_look(def: Dictionary) -> Array:
	var hero: Variant = def.get("hero", null)
	var hero_id := str(hero) if (hero != null and str(hero) != "") else ""
	if hero_id == "" or GameData.hero(hero_id).is_empty():
		hero_id = _generic_hero(def)
	var level := float(def.get("level", 1.0))
	var boss := bool(def.get("boss", false))
	return [hero_id, int(def.get("tier", clampi(int(round((level - 1.0) * 4.0)) + (1 if boss else 0), 0, 3))), _officer_body(def)]

## Body id of a generic officer: `generic.body`, else `officer_<kingdom>_<type>` (type from the weapon words, the look text and the
## AI kind), else a neutral or lighter body of the same kingdom; "" (the donor hero's own body) when no such body is built.
func _officer_body(def: Dictionary) -> String:
	var gen: Dictionary = def.get("generic", {})
	if gen.is_empty() or (def.get("hero", null) != null and str(def.get("hero")) != "" and not GameData.hero(str(def.get("hero"))).is_empty()):
		return ""                     # a named hero keeps his own body
	var cands: Array = []
	if gen.has("body"):
		cands.append(str(gen["body"]))
	var team := _team_of(def.get("team", 1))
	var kd: String = str(_kingdoms()[0 if team == 0 else 1])
	var txt := (str(gen.get("weapon", "")) + " " + str(gen.get("look", ""))).to_lower()
	var typ := "light"
	if str(def.get("ai", "")) == "tactician" or _has_word(txt, ["fan", "feather", "scholar", "strategist", "staff"]):
		typ = "strategist"
	elif _has_word(txt, ["bow", "crossbow", "archer"]):
		typ = "archer"
	elif _has_word(txt, ["axe", "hammer", "halberd", "mace", "club", "heavy", "great", "two-handed", "pike", "plate"]):
		typ = "heavy"
	if team == 1 and str(campaign.get("id", "")) == "yellow_turban":
		cands.append("officer_yellow_rebel")
	for k in [kd, "other"]:
		cands.append("officer_%s_%s" % [k, typ])
		cands.append("officer_%s_light" % k)
	for c in cands:
		if _body_exists(str(c)):
			return str(c)
	return ""

func _has_word(txt: String, words: Array) -> bool:
	for w in words:
		if txt.find(str(w)) >= 0:
			return true
	return false

## A body id is usable when its hero json and its mesh file exist (the factory builds them into data/heroes and assets/heroes).
func _body_exists(id: String) -> bool:
	return FileAccess.file_exists("res://data/heroes/%s.json" % id) and FileAccess.file_exists("res://assets/heroes/%s.bin" % id)

## Bodies that the loading screen should build ahead: officers that arrive by event (their body would stall the first frame).
func event_bodies() -> Array:
	var out: Array = []
	for def in campaign.get("officers", []):
		if def is Dictionary and str(def.get("arrive", "start")) == "event":
			out.append(_officer_look(def))
	return out

## [hero ids, weapon ids] of every body that can appear in this battle (the player, all officers with their body ids and donors):
## for FighterBody.prewarm, which reads the mesh files on worker threads.
func warm_ids() -> Array:
	var heroes: Array = []
	var weapons: Array = []
	var list: Array = [[player.hero_id, player.hero_id, ""]]
	for def in campaign.get("officers", []):
		if def is Dictionary:
			list.append(_officer_look(def))
	for e in list:
		for id in [str(e[0]), str(e[2])]:
			if id != "" and not heroes.has(id):
				heroes.append(id)
		var w := str(GameData.hero(str(e[0])).get("weapon", e[0]))
		if not weapons.has(w):
			weapons.append(w)
	return [heroes, weapons]

func fighter_by_id(id: String) -> Fighter:
	for f in fighters:
		if f.officer_id == id:
			return f
	return null

## Move, guard, musou key of the player this frame.
func player_input(move: Vector3, guard: bool, musou_held: bool) -> void:
	if player != null and player.alive():
		player.command(move, guard and _ending == "", musou_held and _ending == "")

## True while hit-stop runs (the camera and the wind use it).
func stopped() -> bool:
	return _stop_t > 0.0

func take_events() -> Array:
	var out := events
	events = []
	return out

func _ev(e: Dictionary) -> void:
	if events.size() < MAX_EVENTS:
		events.append(e)

func _sfx(key: String, db := 0.0, at: Variant = null, pitch := 0.0) -> void:
	var e := {"type": "sfx", "key": key, "db": db, "pitch": pitch}
	if at is Vector3:
		e["pos"] = at
	_ev(e)

# ---- frame ---------------------------------------------------------------------------------------

func tick(real_dt: float) -> void:
	if done or player == null:
		return
	var dt := minf(real_dt, 0.05)
	time += dt
	g = dt
	if _stop_t > 0.0:
		_stop_t -= dt
		g = dt * STOP_SCALE
	if _slow_t > 0.0:
		_slow_t -= dt
		g *= _slow_scale
	if _freeze_t > 0.0:
		_freeze_t -= dt
		g *= FREEZE_SCALE
	if not buffs.is_empty():
		_tick_buffs(dt)
	_intro_t = maxf(0.0, _intro_t - dt)
	chain_t = maxf(chain_t - dt, 0.0)
	if chain_t <= 0.0:
		chain = 0
	var t0 := Time.get_ticks_usec()
	_check_intro(dt)
	director.tick(g)
	_run_commands(director.drain())
	_ko_sfx = 0
	for i in _ais.size():
		if _ai_f[i].alive():
			_ais[i].think(g)
	var t1 := Time.get_ticks_usec()
	for f in fighters:
		f.tick(g)
	if player_horse != null:
		player_horse.tick(g, player)
	_drain_all()
	_soft_collisions()
	_validate_lock()
	_projectile_step(g)
	_drain_all()
	var t2 := Time.get_ticks_usec()
	_sim_events(sim.step(g, fighters))
	var t3 := Time.get_ticks_usec()
	_tick_hazards(g)
	_tick_delayed(g)
	_tick_duel()
	_tick_heal(dt)
	_drain_all()
	_cleanup()
	_music_zone(dt)
	var full := player.gauge >= 100.0
	if full and not _gauge_full:
		_sfx("musou_ready", 0.0)
	_gauge_full = full
	_low_t = maxf(0.0, _low_t - dt)
	if player.alive() and player.hp < player.hp_max * 0.25 and _low_t <= 0.0:
		_sfx("low_health", -6.0)
		_low_t = 1.2
	intensity = clampf(chain / 40.0, 0.15, 1.0) if player.alive() else 0.0
	intensity = maxf(intensity, float(director.intensity))
	_check_end(dt)
	var t4 := Time.get_ticks_usec()
	perf["think"] = lerpf(float(perf["think"]), float(t1 - t0) * 0.001, 0.05)
	perf["fighters"] = lerpf(float(perf["fighters"]), float(t2 - t1) * 0.001, 0.05)
	perf["sim"] = lerpf(float(perf["sim"]), float(t3 - t2) * 0.001, 0.05)
	perf["rest"] = lerpf(float(perf["rest"]), float(t4 - t3) * 0.001, 0.05)
	perf["tick"] = lerpf(float(perf["tick"]), float(t4 - t0) * 0.001, 0.05)

## Camera for the crowd (off-screen warnings). Battle calls this before tick.
func set_view(pos: Vector2, fwd: Vector2) -> void:
	if sim != null:
		sim.set_view(pos, fwd)

func _drain_all() -> void:
	for f in fighters:
		var evs := f.take_events()
		for e in evs:
			_fighter_event(f, e)

func _projectile_step(dt: float) -> void:
	for e in projectiles.step(dt, self):
		_ev(e)

# ---- fighter events ------------------------------------------------------------------------------

func _fighter_event(f: Fighter, e: Dictionary) -> void:
	var t := str(e["type"])
	match t:
		"hit":
			_melee(f, e)
		"proj":
			projectiles.spawn(e["p"], f.team, f, e["origin"], e["dir"], e["h"])
		"fx":
			_fx_entry(f, e["e"])
		"sfx":
			var s: Dictionary = e["e"]
			_sfx(str(s.get("key", "")), float(s.get("db", 0.0)), (f.position if not f.player else null), float(s.get("pitch", 0.0)))
		"telegraph":
			_ev({"type": "telegraph", "f": f, "kind": e["kind"], "time": e["time"], "move": e["move"]})
		"jump":
			_sfx("jump", -8.0)
		"land":
			_ev({"type": "land", "pos": f.position, "power": e["power"]})
			if f.player:
				_sfx("land_dirt", -6.0)
		"dodge":
			_ev({"type": "dodge", "pos": f.position, "dir": e["dir"]})
			_sfx("dodge", -7.0, (f.position if not f.player else null))
		"step":
			var ss := float(f.data.get("step_shake", 0.0))          # hero field: the camera shakes at each footstep (mass)
			if ss > 0.0 and f.position.distance_to(player.position) < 14.0:
				_ev({"type": "shake", "amount": ss * 0.15 * (1.0 - f.position.distance_to(player.position) / 14.0)})
			if f.player or f.position.distance_to(player.position) < 25.0:
				_ev({"type": "step", "pos": f.position, "speed": e["speed"]})
				_sfx("step_dirt", -15.0 if f.player else -22.0, (f.position if not f.player else null))
		"guard_break":
			_ev({"type": "fx", "e": {"type": "status", "kind": "guard_break", "time": 0.9}, "f": f})
			_sfx("guard_break", 0.0, f.position)
			if f == player:
				_ev({"type": "shake", "amount": 0.6})
		"perfect":
			_ev({"type": "fx", "e": {"type": "ring", "radius": 2.0}, "f": f})
			_sfx("guard_perfect", 0.0, f.position)
			if f == player:
				_stop_for(0.08)
		"perfect_dodge":
			_sfx("dodge_perfect", -2.0)
			if f == player:
				_slow(0.35, 0.25)
				f.add_gauge(5.0)
		"launched":
			_sfx("launch", -8.0, f.position)      # the fx comes with the "launch" result of the hit (_victim_feedback)
		"knockdown":
			_ev({"type": "fx", "e": {"type": "dust", "kind": "plume", "size": 0.8}, "f": f})
			_sfx("body_fall_armor" if not f.player else "body_fall_light", -4.0, f.position)
		"getup":
			_ev({"type": "fx", "e": {"type": "land", "size": 0.5}, "f": f})
		"status":
			_ev({"type": "status", "f": f, "id": e["id"], "on": e["on"]})
		"musou_start":
			_musou_start(f)
		"boss_phase":
			_ev({"type": "boss_phase", "f": f, "index": e["index"]})
			_ev({"type": "fx", "e": {"type": "ring", "radius": 3.5}, "f": f})
			_ev({"type": "shake", "amount": 0.5})
			_sfx("officer_roar", 0.0, f.position)
		"summon":
			_summon(f, e)
		"musou_finisher":
			_ev({"type": "finisher", "f": f})
		"musou_end":
			_ev({"type": "musou_stop", "f": f})
		"mount_msg":
			_ev({"type": "message", "text": str(e.get("text", "")), "text_cn": str(e.get("text_cn", "")), "kind": "info"})
		"dot":
			pass
		"heal":
			_ev({"type": "fx", "e": {"type": "status", "kind": "regen", "time": 0.8}, "f": f})
		"defeat":
			_on_defeat(f)
		"chain_shock":
			_shock_chain(f, e["pos"], float(e["dmg"]))
		"freeze":                      # move `freeze`: the world stops for dur real seconds, the fx of the entry play at once
			_freeze_t = maxf(_freeze_t, float(e["dur"]))
			for fe in e["fx"]:
				_fx_entry(f, fe)

func _musou_start(f: Fighter) -> void:
	_ev({"type": "musou_start", "f": f})
	_sfx("musou_start", 0.0)
	sim.notify("musou", {"team": f.team, "pos": f.pos2(), "radius": 14.0})
	if f == player:
		director.notify("musou", {})
	if f == player:
		_ev({"type": "punch", "deg": 7.0})
	else:
		_sfx("officer_roar", 0.0, f.position)

## Move fx entries: sweep, slam and musou_burst map to the present Fx functions, the rest goes to Fx.play.
func _fx_entry(f: Fighter, e: Dictionary) -> void:
	var fwd := Vector3(f.forward2().x, 0.0, f.forward2().y)
	var reach := float(e.get("reach", e.get("range", 3.0)))
	var radius := float(e.get("radius", e.get("range", e.get("reach", 3.0))))
	match str(e.get("type", "")):
		"sweep":
			_ev({"type": "sweep", "pos": f.position, "dir": fwd, "range": reach})
		"slam":
			_ev({"type": "slam", "pos": f.position + fwd * 1.2, "range": radius})
		"musou_burst":
			_ev({"type": "burst", "pos": f.position})
		_:
			_ev({"type": "fx", "e": e, "f": f})

# ---- strikes -------------------------------------------------------------------------------------

func _melee(f: Fighter, e: Dictionary) -> void:
	var h: Dictionary = e["h"]
	if float(h.get("trigger_marks", 0.0)) > 0.0:
		_trigger_marks(f, float(h["trigger_marks"]))
	if float(h.get("delay", 0.0)) > 0.0:
		_plant(f, h, e["origin"], e["forward"])
		return
	resolve_strike(h, e["origin"], e["forward"], f, f.team)
	if f == player or _near_player(f.pos2(), 14.0):
		var sh := float(h.get("shake", 0.0))
		if sh > 0.0:
			_ev({"type": "shake", "amount": sh * (1.0 if f == player else 0.6)})
		var pn := float(h.get("punch", 0.0))
		if pn > 0.0 and f == player:
			_ev({"type": "punch", "deg": pn})

var _heal_pending := 0.0
var _heal_t := 0.0
var _base_acc := 0.0
var _base_owner := {}          # base id -> owner seen last (a capture by the player side gives provisions)
var _summoned := {}            # fighter uid -> crowd slots that its boss `summon` made

## Hero boss.summon: `count` soldiers of `unit` appear at the ring edge (7 m) around the boss; at most `max_alive` of them live at a time.
func _summon(f: Fighter, e: Dictionary) -> void:
	var live: Array = []
	for i in _summoned.get(f.uid, []):
		if sim.alive_slot(int(i)):
			live.append(int(i))
	var n := mini(int(e["count"]), int(e["max_alive"]) - live.size())
	if n > 0:
		var a := rng.randf() * TAU
		var c := nav.clamp_pos(f.pos2() + Vector2(cos(a), sin(a)) * 7.0, 1.0)
		sim.spawn_wave(f.team, c, n, {"mix": SUMMON_MIX.get(str(e["unit"]), {"spear": 0.5, "sword": 0.5}), "order": "hunt", "spread": 3.0})
		for i in sim.last_spawn:
			live.append(int(i))
		_ev({"type": "fx", "e": {"type": "ring", "radius": 4.0}, "f": f})
	_summoned[f.uid] = live

## A hit with `delay` is planted at the place and facing of the strike and bursts `delay` seconds later, also after the move
## has ended. `at` [x left, z forward] moves the place; `burst_fx` plays at the burst; `mark` draws a seal until then.
func _plant(f: Fighter, h: Dictionary, origin: Vector2, fwd: Vector2) -> void:
	var at: Array = h.get("at", [0.0, 0.0])
	var left := Vector2(fwd.y, -fwd.x)
	var o := origin + left * float(at[0]) + fwd * float(at[1])
	var secs := float(h["delay"])
	if delayed.size() >= MAX_PLANTED:
		delayed.remove_at(0)
	delayed.append({"left": secs, "h": h, "origin": o, "fwd": fwd, "src": f, "team": f.team, "mark": bool(h.get("mark", false)),
		"feet": origin, "yaw": atan2(fwd.x, fwd.y), "fx": h.get("burst_fx", null), "sfx": h.get("burst_sfx", null)})
	var r := float(h.get("range", 2.0))
	if f != player and float(h.get("dmg", 0.0)) > 0.0:      # the player must see where an officer's event will burst
		_ev({"type": "volley", "phase": "warn", "pos": o, "radius": r, "delay": secs, "count": 0, "dmg": float(h.get("dmg", 0.0))})
	if bool(h.get("mark", false)):
		_ev({"type": "fx", "e": {"type": "circle_seal", "pos": Vector3(o.x, 0.05, o.y), "radius": r, "time": secs}, "f": null})

## Detonates the own planted marks within r metres of the caster now, nearest first, 0.1 s apart.
func _trigger_marks(f: Fighter, r: float) -> void:
	var near: Array = []
	for d in delayed:
		if d["src"] == f and bool(d["mark"]) and (d["origin"] as Vector2).distance_to(f.pos2()) <= r:
			near.append(d)
	var i := 0
	while not near.is_empty():
		var best := 0
		for k in near.size():
			if (near[k]["origin"] as Vector2).distance_to(f.pos2()) < (near[best]["origin"] as Vector2).distance_to(f.pos2()):
				best = k
		var d: Dictionary = near[best]
		d["left"] = minf(float(d["left"]), 0.1 * float(i))
		near.remove_at(best)
		i += 1

func _tick_delayed(dt: float) -> void:
	if delayed.is_empty():
		return
	var due: Array = []
	var i := delayed.size() - 1
	while i >= 0:
		var d: Dictionary = delayed[i]
		d["left"] = float(d["left"]) - dt
		if float(d["left"]) <= 0.0:
			due.push_front(d)
			delayed.remove_at(i)
		i -= 1
	for d in due:
		var h: Dictionary = d["h"]
		var src: Fighter = d["src"] if is_instance_valid(d["src"]) else null
		var o: Vector2 = d["origin"]
		resolve_strike(h, o, d["fwd"], src, int(d["team"]))
		_burst_fx(d)
		if d["sfx"] is Dictionary:
			_sfx(str(d["sfx"].get("key", "")), float(d["sfx"].get("db", 0.0)), Vector3(o.x, 1.0, o.y), float(d["sfx"].get("pitch", 0.0)))
		var sh := float(h.get("shake", 0.0))
		if sh > 0.0 and _near_player(o, 14.0):
			_ev({"type": "shake", "amount": sh * 0.7})

## burst_fx (one entry or a list): without `at`, `offset` and `pos` it plays on the planted place, else relative to the
## feet of the caster at the time of the strike (so it stays where it was planted when the caster moves).
func _burst_fx(d: Dictionary) -> void:
	var fxs: Variant = d["fx"]
	if fxs == null:
		return
	var list: Array = fxs if fxs is Array else [fxs]
	var o: Vector2 = d["origin"]
	var feet: Vector2 = d["feet"]
	for raw in list:
		var e: Dictionary = (raw as Dictionary).duplicate()
		if e.has("offset") or e.has("at"):
			var off: Array = e.get("offset", [0.0, 0.0, 0.0])
			var yaw := float(d["yaw"])
			var left := Vector2(cos(yaw), -sin(yaw))
			var fw := Vector2(sin(yaw), cos(yaw))
			var p2 := feet + left * float(off[0]) + fw * float(off[2])
			e["pos"] = Vector3(p2.x, float(off[1]), p2.y)
			e.erase("offset")
			e.erase("at")
		elif not e.has("pos"):
			e["pos"] = Vector3(o.x, 0.04, o.y)
		_ev({"type": "fx", "e": e, "f": null})

func _near_player(p: Vector2, d: float) -> bool:
	return player != null and p.distance_to(player.pos2()) < d

## Applies one hit shape to the soldiers and fighters of the other team. Returns the number of things hit.
## skip maps Fighter.uid to true for fighters that must not be hit again (piercing projectiles); it is filled.
func resolve_strike(h: Dictionary, origin: Vector2, fwd: Vector2, src: Fighter, team: int, skip: Dictionary = {}) -> int:
	var heavy := bool(h.get("heavy", false))
	var by_player := src != null and src == player
	var kos0 := sim.kos
	var pts := sim.apply_hit(team, origin, fwd, h)
	var n_s := pts.size()
	stats["strikes"] += 1
	if by_player:
		stats["player_strikes"] += 1
	var ko_n := (sim.kos - kos0) if team == 0 else 0
	var n_f := 0
	var off_ko := 0
	for t in fighters:
		if t.team == team or not t.alive() or t.protect or skip.has(t.uid):
			continue
		if not HitShape.hits(h, origin, fwd, t.pos2(), t.radius):
			continue
		var res := t.take_hit(h, origin, src)
		if res == "":
			continue
		if bool(h.get("grab", false)) and res == "hit" and src != null:
			t.hold(src, float(h.get("hold", 0.5)))
		skip[t.uid] = true
		n_f += 1
		if not t.alive():
			off_ko += 1
		_victim_feedback(res, h, src, t, origin)
	stats["soldiers_hit"] += n_s
	stats["fighters_hit"] += n_f
	if n_s > 0:
		_soldier_feedback(pts, h, src, origin, heavy)
	if ko_n > 0:
		allied_kos += ko_n
		director.notify("kill", {"n": ko_n, "team": 1})
		if by_player:
			_ev({"type": "ko", "n": ko_n, "pos": pts[0] if pts.size() > 0 else Vector3(origin.x, 1.0, origin.y)})
			kos += ko_n
			director.notify("ko_count", {"n": kos})
	if by_player and (n_s + n_f) > 0:
		var chain0 := chain
		chain += n_s + n_f
		for th in [25, 50, 100]:
			if chain0 < th and chain >= th:
				_sfx("combo_milestone", -2.0)
		chain_t = COMBO_WINDOW
		best_chain = maxi(best_chain, chain)
	if src != null and (n_s + n_f) > 0:
		src.on_dealt(h, n_s, n_f, ko_n, off_ko)
	return n_s + n_f

func _soldier_feedback(pts: PackedVector3Array, h: Dictionary, src: Fighter, origin: Vector2, heavy: bool) -> void:
	var by_player := src != null and src == player
	var launch := float(h.get("launch", 0.0))
	var el := str(h.get("element", "none"))
	if by_player:
		_stop_for(float(h.get("stop", 0.03)))
		_ev({"type": "shake", "amount": minf(0.2 + float(pts.size()) * 0.02, 0.55)})
		var big := float(h.get("dmg", 0.0)) >= 30.0 or heavy
		_ev({"type": "punch", "deg": 5.0 if big else 1.6})
	elif not _near_player(origin, 40.0):
		return
	var origin3 := Vector3(origin.x, 0.0, origin.y)
	for i in mini(pts.size(), 9 if by_player else 3):
		var off := pts[i] - origin3
		_ev({"type": "hit_fx", "pos": pts[i], "dir": Vector3(off.x, 0.15, off.z).normalized(), "heavy": heavy, "element": el,
			"launch": launch if i < 2 else 0.0})
	_hit_sfx(h, "flesh", (null if by_player else pts[0]))
	if launch >= 5.0:
		_sfx("launch_heavy" if launch >= 9.0 else "launch", -8.0, (null if by_player else pts[0]))
	if pts.size() > 2:
		_sfx("clash_light", -13.0)

## Effects of a hit on a fighter: result is what Fighter.take_hit returned.
func _victim_feedback(res: String, h: Dictionary, src: Fighter, t: Fighter, origin: Vector2) -> void:
	var at := t.position + Vector3(0.0, 1.2, 0.0)
	var d3 := Vector3(t.position.x - origin.x, 0.15, t.position.z - origin.y).normalized()
	var heavy := bool(h.get("heavy", false))
	var involved := t == player or (src != null and src == player)
	var is_player := t == player
	match res:
		"block":
			_ev({"type": "block", "pos": at - d3 * 0.6, "dir": -d3})
			_sfx("guard_block_heavy" if heavy else "guard_block_light", -2.0, (null if is_player else t.position))
			if is_player:
				_ev({"type": "shake", "amount": 0.25})
		"armor":
			_ev({"type": "armor", "pos": at})
			_sfx("armor_absorb", -8.0, (null if is_player else t.position))
			if is_player:
				_ev({"type": "shake", "amount": 0.35})
			elif involved:
				_ev({"type": "hit_fx", "pos": at, "dir": d3, "heavy": false, "element": str(h.get("element", "none")), "launch": 0.0})
		"break":
			_sfx("hit_armor_heavy", 0.0, (null if is_player else t.position))
			if is_player:
				_ev({"type": "shake", "amount": 0.6})
		_:
			if is_player:
				_ev({"type": "hurt", "pos": at, "dir": d3, "amount": float(h.get("dmg", 0.0))})
				_ev({"type": "hurt_from", "pos": Vector3(origin.x, 1.0, origin.y)})
				_ev({"type": "shake", "amount": 0.55 if res == "hit" else 0.35})
				_sfx("vox_%s_hurt_%s" % [str(t.data.get("gender", "m")), "heavy" if heavy else "light"], 0.0)
				_sfx("hit_armor_light", -8.0)
				if res == "hit":
					_stop_for(0.06)
			else:
				_ev({"type": "hit_fx", "pos": at, "dir": d3, "heavy": heavy, "element": str(h.get("element", "none")),
					"launch": 0.0})
				_hit_sfx(h, str(t.data.get("material", "armor")), (null if involved else t.position))
				if involved:
					_ev({"type": "shake", "amount": 0.3 if heavy else 0.2})
					_ev({"type": "punch", "deg": 4.0 if heavy else 1.2})
			if res == "launch":
				_ev({"type": "launch", "pos": at})
	if involved and res != "block":
		_stop_for(float(h.get("stop", 0.03)) if not is_player else 0.0)

## Impact sound hit_<material>_<weight> (docs/SOUND_KEYS.md); the key of the hit (`sfx`: hit_slash_heavy ...) is a second layer.
func _hit_sfx(h: Dictionary, material: String, at: Variant) -> void:
	var launch := float(h.get("launch", 0.0))
	var dmg := float(h.get("dmg", 0.0))
	var weight := "heavy" if (bool(h.get("heavy", false)) or launch >= 5.0 or dmg >= 30.0) else ("mid" if dmg >= 12.0 else "light")
	_sfx("hit_%s_%s" % [material, weight], 0.0, at)
	var extra := str(h.get("sfx", ""))
	if extra != "":
		_sfx(extra, -3.0, at)

func _stop_for(s: float) -> void:
	_stop_t = maxf(_stop_t, s * hitstop_scale)

func _slow(scale: float, secs: float) -> void:
	_slow_t = maxf(_slow_t, secs)
	_slow_scale = scale

## Lightning chain: a shock hit passes a small hit to the nearest enemies.
func _shock_chain(f: Fighter, pos: Vector2, dmg: float) -> void:
	var h := {"shape": "circle", "range": 3.5, "offset": 0.0, "dmg": dmg, "knock": 1.0, "launch": 0.0, "stun": 0.0, "stop": 0.0,
		"element": "lightning", "status": "", "heavy": false, "break": 0.0, "team": 1 - f.team}
	var n := 0
	for t in fighters:
		if n >= 2:
			break
		if t != f and t.team == f.team and t.alive() and t.pos2().distance_to(pos) < 6.0:
			t.take_hit(h, pos, null)
			_ev({"type": "fx", "e": {"type": "strike_lightning", "at": "feet", "count": 1, "radius": 0.5, "time": 0.3}, "f": t})
			n += 1

# ---- defeat, end ---------------------------------------------------------------------------------

## Provisions (classic musou healing): a defeated enemy officer, a captured base and a captain give hp back to the player. Gains
## of the same moment are summed into one toast, one sound and one heal.
func _provisions(kind: String) -> void:
	if player == null or not player.alive():
		return
	if _heal_pending <= 0.0:
		_heal_t = 0.35
	_heal_pending += float(HEAL[kind]) * float(DIFF[difficulty].get("heal", 1.0))

func _tick_heal(dt: float) -> void:
	_base_acc += dt
	if _base_acc >= 0.25 and director != null:
		_base_acc = 0.0
		for b in director.bases:
			var id := str(b["id"])
			var now := str(b["owner"])
			if _base_owner.has(id) and str(_base_owner[id]) != "player" and now == "player":
				_provisions("base")
			_base_owner[id] = now
	if _heal_pending <= 0.0:
		return
	_heal_t -= dt
	if _heal_t > 0.0:
		return
	var frac := _heal_pending
	_heal_pending = 0.0
	if player.alive():
		player.heal(frac * player.hp_max)
		_ev({"type": "message", "text": "Provisions +%d %%" % int(round(frac * 100.0)), "kind": "good"})
		_sfx("pickup_health", 0.0)

func _on_defeat(f: Fighter) -> void:
	_ev({"type": "defeat", "f": f})
	director.notify("fighter_dead", {"f": f})
	if f == player:
		if not _player_dead_sent:
			_player_dead_sent = true
			director.notify("player_dead", {})
		_slow(0.35, 2.4)
		_sfx("vox_%s_death" % str(f.data.get("gender", "m")), 0.0)
		return
	sim.notify("officer_defeated", {"team": f.team, "pos": f.pos2(), "id": f.officer_id})
	_ev({"type": "officer_down", "f": f, "style": f.defeat_style})
	if f.defeat_style == "withdraw":
		_ev({"type": "fx", "e": {"type": "dust", "kind": "plume", "size": 1.6}, "f": f})
	if f.team == 1:
		officer_kos += 1
		_provisions("officer")
		_sfx("officer_defeated", 0.0)
		if _near_player(f.pos2(), 30.0):
			_slow(0.3, 0.8)
		if rng.randf() < (0.8 if f.boss else 0.35):
			drops.append({"type": "gold", "n": int(rng.randf_range(60.0, 140.0) * (3.0 if f.boss else 1.0))})
	else:
		_sfx("officer_defeated_ally", 0.0)

func _check_end(dt: float) -> void:
	if _ending == "":
		if not player.alive():
			_begin_end(false)
		elif director.state == "victory":
			_begin_end(true)
		elif director.state == "defeat":
			_begin_end(false)
	else:
		_end_t -= dt
		if _end_t <= 0.0:
			finish(_ending == "victory")

func _begin_end(victory: bool) -> void:
	_ending = "victory" if victory else "defeat"
	_end_t = 3.2 if victory else 2.4
	if victory:
		player.scripted = "win"
		player.command(Vector3.ZERO, false, false)
		_slow(0.4, 1.4)
		sim.order_team(1, "retreat", {})
		sim.order_team(0, "cheer")
	else:
		sim.order_team(1, "cheer")          # the winners (the soldiers of the foe) cheer on a defeat
	_ev({"type": "ending", "victory": victory, "reason": director.reason})

## Builds the result and stops the battle.
func finish(victory: bool) -> void:
	if done:
		return
	done = true
	var summary := {"victory": victory, "kos": kos, "time": time, "damage_taken": damage_taken, "best_chain": best_chain, "officers": officer_kos}
	var res: Dictionary = director.result(summary)
	result = {"victory": victory, "kos": kos, "time": time, "damage_taken": damage_taken, "best_chain": best_chain,
		"officers": officer_kos, "objectives": res.get("objectives", {}), "rank": str(res.get("rank", "C")),
		"xp": int(res.get("xp", 0)), "gold": int(res.get("gold", 0)), "drops": drops, "difficulty": difficulty,
		"hero": player.hero_id, "campaign": str(cfg.get("campaign", "")), "reason": str(res.get("reason", director.reason))}
	_ev({"type": "finished", "result": result})

# ---- crowd events --------------------------------------------------------------------------------

func _sim_events(evs: Array) -> void:
	for e in evs:
		var pos: Vector2 = e.get("pos", Vector2.ZERO)
		match str(e["type"]):
			"strike":
				var tgt: Variant = e.get("target", null)
				if tgt == null or not is_instance_valid(tgt) or not tgt.alive():
					continue
				if not duel.is_empty() and (tgt == duel["a"] or tgt == duel["b"]):
					continue          # the crowd leaves the duelists alone
				var h := {"dmg": float(e.get("dmg", 4.0)), "knock": float(e.get("knock", 3.0)), "launch": float(e.get("launch", 0.0)),
					"stun": float(e.get("stun", 0.42)), "stop": 0.0, "break": 100.0 if bool(e.get("guard_break", false)) else 0.0,
					"unblockable": bool(e.get("unblockable", false)), "kind": str(e.get("kind", "")), "heavy": false,
					"shape": "circle", "range": 1.0, "team": 1 - tgt.team}
				var res: String = tgt.take_hit(h, pos, null)
				if res != "":
					_victim_feedback(res, h, null, tgt, pos)
			"shot":
				var to: Vector2 = e.get("to", pos)
				var from3 := Vector3(pos.x, 1.5, pos.y)
				var to3 := Vector3(to.x, 1.0, to.y)
				var flight := float(e.get("flight", 0.5))
				projectiles.visual("arrow", from3, to3, flight)
				if _near_player(pos, 40.0):
					_sfx("arrow_whoosh", -10.0, from3)
			"volley":
				_ev({"type": "volley", "phase": str(e.get("phase", "warn")), "pos": pos, "radius": float(e.get("radius", 5.0)),
					"delay": float(e.get("delay", 1.0)), "count": int(e.get("count", 20)), "dmg": float(e.get("dmg", 6.0))})
				if str(e.get("phase", "warn")) == "warn":
					_sfx("arrow_volley_overhead", -4.0)
			"warn":
				_ev({"type": "warn", "pos": pos})
				_sfx("soldier_alert", -6.0)
			"windup":
				if _ko_sfx < 1 and _near_player(pos, 20.0) and rng.randf() < 0.15:
					_sfx("soldier_shout", -14.0, Vector3(pos.x, 1.5, pos.y))
			"death":
				if int(e.get("team", 0)) == 1 and str(e.get("kind", "")) == "captain" and bool(e.get("by_player", false)):
					_provisions("captain")
				if _ko_sfx < 2 and _near_player(pos, 35.0):
					_ko_sfx += 1
					_sfx("soldier_death", -8.0, Vector3(pos.x, 1.0, pos.y))
			"block":
				if _near_player(pos, 30.0):
					_sfx("hit_shield_mid", -4.0, Vector3(pos.x, 1.2, pos.y))
			"shield_break":
				if _near_player(pos, 30.0):
					_sfx("hit_shield_heavy", -2.0, Vector3(pos.x, 1.2, pos.y))
			"panic":
				_sfx("crowd_panic", -8.0)
			"cheer":
				_sfx("crowd_cheer", -6.0)
			"call":
				_sfx("officer_roar", -6.0)

# ---- Director commands ---------------------------------------------------------------------------

func _run_commands(cmds: Array) -> void:
	for c in cmds:
		match str(c.get("type", "")):
			"say":
				_ev({"type": "say", "speaker": _speaker_names(c.get("speaker", {})), "text": c.get("text", ""), "text_cn": c.get("text_cn", ""), "time": float(c.get("time", 4.0))})
			"message":
				_ev({"type": "message", "text": c.get("text", ""), "text_cn": c.get("text_cn", ""), "kind": c.get("kind", "info")})
				_sfx("ui_notify", -6.0)
			"spawn_officer":
				var f := spawn_officer(c)
				if f != null:
					_ev({"type": "message", "text": f.display_name, "text_cn": str(f.data.get("name_cn", "")), "kind": "warn"})
					_sfx("officer_roar", -2.0)
			"open_gate":
				var gate_open := bool(c.get("open", true))
				nav.set_gate(str(c.get("id", "")), gate_open)
				_ev({"type": "open_gate", "id": str(c.get("id", "")), "open": gate_open, "style": str(c.get("style", "door"))})
				_sfx("gate_open", 0.0)
			"weather":
				var wev: Dictionary = c.duplicate()      # only the given keys: a missing key never resets anything
				wev["type"] = "weather"
				_ev(wev)
			"music":
				_music_cmd_t = 12.0
				_boss_on = false
				_ev({"type": "music", "track": str(c.get("track", ""))})
			"fire_attack":
				add_fire(c.get("pos", Vector2.ZERO), float(c.get("radius", 8.0)), float(c.get("time", 10.0)), float(c.get("dps", 6.0)),
					str(c.get("id", "")), str(c.get("credit", "none")), bool(c.get("ash", false)))
			"fire_stop":
				_fire_stop(str(c.get("id", "")))
			"sfx":                           # a sound from the Director (for example reinforcements): {key, db?}
				_sfx(str(c.get("key", "")), float(c.get("db", 0.0)))
			"duel":
				_duel(c)
			"stealth":
				sim.notify("stealth", c)                      # the crowd may use the `unaware` flag of soldiers
				var st_ev: Dictionary = c.duplicate()
				_ev(st_ev)
			"fire_node", "raise_wall", "link", "deck":
				var pass_ev: Dictionary = c.duplicate()       # presentation only: World and Hud read these
				_ev(pass_ev)
				if str(c.get("type", "")) == "raise_wall" and nav.has_method("set_gate"):
					nav.set_gate(str(c.get("id", "")), false)
			"buff":
				_buff(c)
			"grant":
				player.heal(float(c.get("hp", 0.0)) * player.hp_max)
				player.gauge = clampf(player.gauge + float(c.get("gauge", 0.0)) * 100.0, 0.0, 100.0)
			"officer_set":
				_officer_set(str(c.get("id", "")), c.get("set", {}))
			"return":
				var back := fighter_by_id(str(c.get("id", "")))
				if back != null:
					back.protect = false
					back.heal(maxf(0.0, float(c.get("heal_to", 0.0)) * back.hp_max - back.hp))
			"camera":
				var secs := float(c.get("time", 3.0))
				var shows: bool = c.has("pos") or (c.has("focus") and fighter_by_id(str(c["focus"])) != null)
				if shows:
					var cam: Dictionary = c.duplicate()
					cam["mode"] = "cut"
					_ev(cam)
					_slow(0.3, secs)
					player.grant_invulnerable(secs + 0.5)
			"retreat":
				_retreat(int(c.get("team", 1)), c.get("ids", []), bool(c.get("protect", false)), float(c.get("heal_to", 0.0)))
			"ally_order":
				var f2 := fighter_by_id(str(c.get("id", "")))
				var k := _ai_f.find(f2) if f2 != null else -1
				if k >= 0:
					var oi := {}
					for key in ["radius", "time"]:
						if c.has(key):
							oi[key] = c[key]
					_order_ai(k, str(c.get("order", "follow")), c.get("pos", null), oi)

## The Director names a speaker by id: when the name is still the id (or empty), take the real name of the fighter or the hero.
func _speaker_names(sp: Variant) -> Dictionary:
	if not (sp is Dictionary):
		return {}
	var d: Dictionary = (sp as Dictionary).duplicate()
	var id := str(d.get("id", ""))
	var hero := str(d.get("hero", ""))
	var nm := str(d.get("name", ""))
	if nm == "" or nm == id or nm == hero:
		var f := fighter_by_id(id) if id != "" else null
		if f != null:
			d["name"] = f.display_name
			d["name_cn"] = str(f.data.get("name_cn", ""))
		elif hero != "":
			var hd := GameData.hero(hero)
			if not hd.is_empty():
				d["name"] = str(hd.get("name", nm))
				d["name_cn"] = str(hd.get("name_cn", ""))
	return d

## Gives an order to the AI of an ally or an enemy officer: OfficerAI.order(kind, info). Our names: hold, goto, follow, retreat.
func _order_ai(i: int, order: String, pos: Variant, info_in := {}) -> void:
	var ai: Object = _ais[i]
	var f := _ai_f[i]
	var info: Dictionary = info_in.duplicate()
	if pos is Vector2:
		info["pos"] = pos
	match order:
		"hold":
			ai.call("order", "hold", info)
		"goto":
			ai.call("order", "attack", info)
		"follow":
			info["target"] = player
			ai.call("order", "escort", info)
		"retreat":      # without a place the AI picks the nearest base of its side itself
			ai.call("order", "retreat", info)
		_:
			ai.call("order", order, info)
	if f == null:
		return


func _retreat(team: int, ids: Array, protect_it := false, heal_to := 0.0) -> void:
	for i in _ai_f.size():
		var f := _ai_f[i]
		if f.team == team and f.alive() and (ids.is_empty() or f.officer_id in ids):
			_order_ai(i, "retreat", null)
			if protect_it:
				f.protect = true
			if heal_to > 0.0:
				f.heal(maxf(0.0, heal_to * f.hp_max - f.hp))

## Director duel {on, a, b, center, radius, bare, time}: both fighters walk into the ring, face each other and are left alone by the crowd;
## `bare` = x1.25 damage dealt and x1.2 damage taken; the other officers hold. The Director ends it with {on: false}.
func _duel(c: Dictionary) -> void:
	if not bool(c.get("on", true)):
		_duel_end()
		return
	var a := player if str(c.get("a", "player")) == "player" else fighter_by_id(str(c.get("a", "")))
	var b := player if str(c.get("b", "")) == "player" else fighter_by_id(str(c.get("b", "")))
	if a == null or b == null or a == b or not a.alive() or not b.alive():
		return
	_duel_end()
	var center: Vector2 = c.get("center", a.pos2())
	a.cancel_for_scene()
	b.cancel_for_scene()
	a.position = Vector3(center.x - 3.0, 0.0, center.y)
	b.position = Vector3(center.x + 3.0, 0.0, center.y)
	a.yaw = PI * 0.5
	b.yaw = -PI * 0.5
	if bool(c.get("bare", true)):
		for f in [a, b]:
			f.duel_out = 1.25
			f.duel_in = 1.2
	duel = {"a": a, "b": b, "center": center, "radius": float(c.get("radius", 14.0))}
	for i in _ai_f.size():
		if _ai_f[i] != a and _ai_f[i] != b and _ai_f[i].alive():
			(_ais[i] as Object).callv("order", ["hold", {"pos": _ai_f[i].pos2(), "radius": 3.0, "time": 0.0}])
	sim.notify("duel", {"on": true, "center": center, "radius": float(duel["radius"])})
	_ev({"type": "banner", "title": "Duel", "title_cn": "單挑", "sub": "%s  vs  %s" % [a.display_name, b.display_name], "sub_cn": "%s  對決  %s" % [str(a.data.get("name_cn", a.display_name)), str(b.data.get("name_cn", b.display_name))], "kind": "warn"})
	var pass_ev: Dictionary = c.duplicate()
	_ev(pass_ev)

func _duel_end() -> void:
	if duel.is_empty():
		return
	for f in [duel["a"], duel["b"]]:
		if is_instance_valid(f):
			f.duel_out = 1.0
			f.duel_in = 1.0
	for i in _ai_f.size():
		if _ai_f[i] != duel["a"] and _ai_f[i] != duel["b"]:
			(_ais[i] as Object).callv("order", ["none", {}])
	sim.notify("duel", {"on": false})
	duel = {}

## The duelists stay inside the ring; the duel ends when one of them falls.
func _tick_duel() -> void:
	if duel.is_empty():
		return
	var a: Fighter = duel["a"]
	var b: Fighter = duel["b"]
	if not is_instance_valid(a) or not is_instance_valid(b) or not a.alive() or not b.alive():
		_duel_end()
		return
	var center: Vector2 = duel["center"]
	var r := float(duel["radius"]) - 1.0
	for f in [a, b]:
		var off: Vector2 = f.pos2() - center
		if off.length() > r:
			var q := center + off.normalized() * r
			f.position.x = q.x
			f.position.z = q.y

func _officer_set(id: String, fields: Variant) -> void:
	var f := fighter_by_id(id)
	if f == null or not (fields is Dictionary):
		return
	var s: Dictionary = fields
	if s.has("hp_floor"):
		f.hp_floor = clampf(float(s["hp_floor"]), 0.0, 1.0)
	if s.has("shield"):
		f.shield = bool(s["shield"])
	if s.has("protect"):
		f.protect = bool(s["protect"])
	if s.has("speed"):
		f.walk_mult = float(s["speed"])
	if s.has("pos") and f.alive():           # teleport: Array [x, z] or Vector2, to the nearest free place; the AI goes on
		var pv: Variant = s["pos"]
		var to := Vector2(float(pv[0]), float(pv[1])) if pv is Array else (pv as Vector2)
		to = nav.nearest_free(to, f.radius)
		f.position = Vector3(to.x, 0.0, to.y)
		f.reset_motion()
		_ev({"type": "fx", "e": {"type": "dust", "kind": "plume", "size": 1.0}, "f": f})
	var k := _ai_f.find(f)
	if k >= 0 and s.has("goal") and (_ais[k] as Object).has_method("set_goal"):
		(_ais[k] as Object).callv("set_goal", [str(s["goal"])])

## Director buff {name, on, team, time|dur, zone, speed, dmg, knock, flat_speed, flat_dmg, reach, who, fx}: dmg, speed and reach multiply
## the fighters of the team (who = "player" or an officer id: that fighter only). Without zone support the flat_* value is used
## when the buff names a zone. The crowd gets the same command through sim.notify("buff").
func _buff(c: Dictionary) -> void:
	var name_ := str(c.get("name", ""))
	var i := buffs.size() - 1
	while i >= 0:
		if str(buffs[i]["name"]) == name_:
			buffs.remove_at(i)
		i -= 1
	if bool(c.get("on", true)):
		var zone := str(c.get("zone", ""))
		var flat := zone != ""
		buffs.append({"name": name_, "left": float(c.get("time", c.get("dur", 30.0))), "team": int(c.get("team", 0)), "who": str(c.get("who", "")),
			"dmg": float(c.get("flat_dmg", c.get("dmg", 1.0))) if flat else float(c.get("dmg", 1.0)),
			"speed": float(c.get("flat_speed", c.get("speed", 1.0))) if flat else float(c.get("speed", 1.0)),
			"reach": float(c.get("reach", 1.0))})
		var fxn := str(c.get("fx", ""))
		if fxn != "":
			_ev({"type": "fx", "e": {"type": fxn}, "f": player})
	sim.notify("buff", c)
	_apply_buffs()

func _tick_buffs(dt: float) -> void:
	var changed := false
	var i := buffs.size() - 1
	while i >= 0:
		buffs[i]["left"] = float(buffs[i]["left"]) - dt
		if float(buffs[i]["left"]) <= 0.0:
			buffs.remove_at(i)
			changed = true
		i -= 1
	if changed:
		_apply_buffs()

func _apply_buffs() -> void:
	for f in fighters:
		f.dmg_out = 1.0
		f.speed_mult = 1.0
		f.reach_mult = 1.0
		for b in buffs:
			var who := str(b["who"])
			var hit_it := (f == player) if who == "player" else ((f.officer_id == who) if who != "" else (f.team == int(b["team"])))
			if hit_it:
				f.dmg_out *= float(b["dmg"])
				f.speed_mult *= float(b["speed"])
				f.reach_mult *= float(b["reach"])

# ---- hazards -------------------------------------------------------------------------------------

func add_fire(pos: Vector2, radius: float, secs: float, dps := 6.0, id := "", credit := "none", ash := false) -> void:
	hazards.append({"pos": pos, "radius": radius, "left": secs, "acc": 0.0, "dps": dps, "id": id, "credit": credit})
	_ev({"type": "fire", "pos": pos, "radius": radius, "on": true, "id": id, "time": secs, "ash": ash})
	_sfx("fire_attack_start", 0.0)

func _tick_hazards(dt: float) -> void:
	var i := hazards.size() - 1
	while i >= 0:
		var z: Dictionary = hazards[i]
		z["left"] = float(z["left"]) - dt
		z["acc"] = float(z["acc"]) + dt
		if float(z["acc"]) >= 0.5:
			z["acc"] = 0.0
			_burn_zone(z["pos"], float(z["radius"]), float(z["dps"]) * 0.5, str(z["credit"]) == "player")
		if float(z["left"]) <= 0.0:
			_ev({"type": "fire", "pos": z["pos"], "radius": z["radius"], "on": false})
			hazards.remove_at(i)
		i -= 1

## Puts out the hazard with this id (all of them when id is empty).
func _fire_stop(id: String) -> void:
	var i := hazards.size() - 1
	while i >= 0:
		if id == "" or str(hazards[i]["id"]) == id:
			_ev({"type": "fire", "pos": hazards[i]["pos"], "radius": hazards[i]["radius"], "on": false})
			hazards.remove_at(i)
		i -= 1

func _burn_zone(pos: Vector2, r: float, tick_dmg := 3.0, credit := false) -> void:
	var h := {"shape": "circle", "range": r, "offset": 0.0, "dmg": tick_dmg, "knock": 0.4, "launch": 0.0, "stun": 0.0, "stop": 0.0,
		"element": "fire", "status": "burn", "heavy": false, "break": 0.0}
	var k0 := sim.kos
	sim.apply_hit(0, pos, Vector2.RIGHT, h)
	sim.apply_hit(1, pos, Vector2.RIGHT, h)
	if sim.kos > k0:       # fire kills count for the side; with credit "player" also for the player
		allied_kos += sim.kos - k0
		director.notify("kill", {"n": sim.kos - k0, "team": 1})
		if credit:
			kos += sim.kos - k0
			director.notify("ko_count", {"n": kos})
	for t in fighters:
		if t.alive() and t.pos2().distance_to(pos) < r + t.radius:
			t.take_hit(h, pos, null)

# ---- collisions, lock-on, intro ------------------------------------------------------------------

func _soft_collisions() -> void:
	var n := fighters.size()
	for i in n:
		var a := fighters[i]
		if not a.alive() or a.state == Fighter.St.DOWN or a.position.y > 1.0:
			continue
		for j in range(i + 1, n):
			var b := fighters[j]
			if not b.alive() or b.state == Fighter.St.DOWN or b.position.y > 1.0:
				continue
			var d := a.pos2() - b.pos2()
			var min_d := a.radius + b.radius
			var l := d.length()
			if l < min_d:
				var dir := d / l if l > 0.001 else Vector2(0.7, 0.7)
				var push := (min_d - l) * 0.5
				a.push(dir * push)
				b.push(-dir * push)

func _best_lock(cam_fwd: Vector2, max_d: float, skip: Fighter = null) -> Fighter:
	var best: Fighter = null
	var best_score := 1e9
	for f in fighters:
		if f.team == player.team or not f.alive() or f == skip:
			continue
		var off := f.pos2() - player.pos2()
		var d := off.length()
		if d > max_d:
			continue
		var facing := off.normalized().dot(cam_fwd) if d > 0.1 else 1.0
		if facing < 0.1:
			continue
		var score := d * (1.0 + 2.0 * (1.0 - facing)) - (3.0 if (f.boss or f.officer_id != "") else 0.0)
		if score < best_score:
			best_score = score
			best = f
	return best

func lock_toggle(cam_fwd: Vector2) -> void:
	if player.lock_target != null:
		player.lock_target = null
	else:
		player.lock_target = _best_lock(cam_fwd, 22.0)
	lock_target = player.lock_target

## Switches the lock to the next target to the left (-1) or right (+1) of the present one.
func lock_cycle(side: int, _cam_fwd: Vector2) -> void:
	if player.lock_target == null:
		return
	var cur := player.lock_target
	var base := (cur.pos2() - player.pos2()).angle()
	var best: Fighter = null
	var best_d := 1e9
	for f in fighters:
		if f == cur or f.team == player.team or not f.alive():
			continue
		var off := f.pos2() - player.pos2()
		if off.length() > 22.0:
			continue
		var da := angle_difference(base, off.angle()) * float(side)
		if da > 0.05 and da < best_d:
			best_d = da
			best = f
	if best != null:
		player.lock_target = best
		lock_target = best

func _validate_lock() -> void:
	var cur := player.lock_target
	if cur == null:
		lock_target = null
		return
	if not cur.alive() or cur.pos2().distance_to(player.pos2()) > 30.0:
		var nxt := _best_lock(player.forward2(), 15.0, cur) if cur.team != player.team else null
		player.lock_target = nxt
	lock_target = player.lock_target

func _check_intro(dt: float) -> void:
	_intro_cool -= dt
	if _intro_f != null and _intro_t <= 0.0:
		if is_instance_valid(_intro_f):
			_intro_f.scripted = ""
		_intro_f = null
	if bool(cfg.get("no_intro", false)) or _intro_t > 0.0 or _intro_cool > 0.0 or player.in_musou() or _ending != "":
		return
	_intro_acc += dt
	if _intro_acc < 0.25:
		return
	_intro_acc = 0.0
	for f in fighters:
		if f.team != 1 or not f.alive() or f.officer_id == "" or _intro_seen.has(f.uid):
			continue
		if f.pos2().distance_to(player.pos2()) < 24.0 and nav.line_clear(player.pos2(), f.pos2()):
			_intro_seen[f.uid] = true
			_intro_f = f
			f.scripted = "intro"
			_intro_t = 1.8
			_intro_cool = 6.0
			_slow(0.12, 1.8)
			player.grant_invulnerable(2.2)
			_ev({"type": "intro", "f": f, "secs": 1.8})
			_ev({"type": "banner", "title": f.display_name, "title_cn": str(f.data.get("name_cn", "")), "sub": str(f.data.get("title", "")), "sub_cn": str(f.data.get("title_cn", "")), "kind": "warn"})
			_sfx("officer_roar", 0.0)
			return

## Boss music while an enemy boss is near the player, the map track again 5 s after it is gone or dead.
func _music_zone(dt: float) -> void:
	_music_cmd_t = maxf(0.0, _music_cmd_t - dt)
	_music_acc += dt
	if _music_acc < 0.5:
		return
	_music_acc = 0.0
	if _music_cmd_t > 0.0 or _ending != "":
		return
	var near := false
	for f in fighters:
		if f.boss and f.team != player.team and f.alive() and f.pos2().distance_to(player.pos2()) < 45.0:
			near = true
			break
	if near:
		_boss_t = 5.0
		if not _boss_on:
			_boss_on = true
			_ev({"type": "music", "track": "boss"})
	elif _boss_on:
		_boss_t -= 0.5
		if _boss_t <= 0.0:
			_boss_on = false
			_ev({"type": "music", "track": str(campaign.get("map", {}).get("music", ""))})

func _cleanup() -> void:
	var i := fighters.size() - 1
	while i >= 0:
		var f := fighters[i]
		if f != player and f.removable():
			var k := _ai_f.find(f)
			if k >= 0:
				_ai_f.remove_at(k)
				_ais.remove_at(k)
			fighters.remove_at(i)
			_ev({"type": "fighter_removed", "f": f})
		i -= 1

## Frees references (the Director, the AI and the projectiles point back to the core).
func cleanup() -> void:
	for f in fighters:
		if is_instance_valid(f) and f.get_parent() == null:     # gdsim: nobody put them in a tree
			f.free()
	_ais.clear()
	_ai_f.clear()
	fighters.clear()
	hazards.clear()
	delayed.clear()
	events.clear()
	director = null
	sim = null
	nav = null
	player = null
	lock_target = null
