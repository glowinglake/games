extends RefCounted
## gdsim analysis (engine lead): time to kill of every enemy officer of every campaign, one on one, no soldiers.
## The BattleBot (immortal, so that the fight is not cut) fights the officer on `normal`. Targets (team-lead): bosses 60..90 s,
## other officers 15..30 s, for a level 1..3 hero with a tier 1 or 2 weapon.
## Run: python3 -I tools/check/gdsim.py --project next/game tools/check/tests/engine_ttk.gd [-- campaign_id ...]
## Columns: time to kill in seconds / damage the hero took in percent of his max hp (the hero cannot die here), for
## [level 1, tier 1] [level 1, tier 2] [level 3, tier 1] [level 3, tier 2].
## The bot is slower than a good player, so read the numbers as an upper bound; compare the classes, not single values.

const STEP := 1.0 / 30.0
const LIMIT := 240.0
const CONFIGS := [[1, 1], [1, 2], [3, 1], [3, 2]]    # [hero level, weapon tier]

var _foe: Fighter = null
var _max_hit := 0.0
var _max_mu := 0.0

func _on_took(_f: Fighter, amount: float, _res: String) -> void:
	if _foe == null or amount <= 0.0:
		return
	if _foe.in_musou():
		_max_mu = maxf(_max_mu, amount)
	else:
		_max_hit = maxf(_max_hit, amount)

func duel(base: Dictionary, def: Dictionary, level: int, weapon: int, difficulty: String) -> Vector2:
	var c := base.duplicate(true)
	c["soldiers"] = {"enemy": 0, "ally": 0, "mix": {"spear": 1.0}}
	c["start"] = {"pos": [0, 0], "yaw": 0}
	var d := def.duplicate(true)
	d["pos"] = [0, 9]
	d["arrive"] = "start"
	for k in ["hp_floor", "min_hp_pct", "shield", "protect"]:
		d.erase(k)
	c["officers"] = [d]
	c["bases"] = []
	c["events"] = []
	c["lose"] = []
	c["objectives"] = [{"id": "o1", "text": "x", "type": "kos", "count": 100000, "main": true}]
	var core := BattleCore.new()
	core.setup({"campaign": "ttk", "hero": "zhao_yun", "weapon": weapon, "level": level, "difficulty": difficulty, "seed": 7, "no_intro": true}, c)
	var bot := BattleBot.new()
	bot.setup(core, 7)
	bot.immortal = true
	core.player.hp_floor = 0.02          # a hit that is bigger than the bot's 40 % floor must not end the measure
	var foe: Fighter = null
	for f in core.fighters:
		if f != core.player:
			foe = f
	_foe = foe
	_max_hit = 0.0
	_max_mu = 0.0
	core.player.took_hit.connect(_on_took)
	var t := 0.0
	while t < LIMIT and foe != null and foe.alive():
		bot.think(STEP)
		core.tick(STEP)
		core.take_events()
		t += STEP
	var dead := foe != null and not foe.alive()
	var hpm := maxf(1.0, core.player.hp_max)
	var taken := core.damage_taken / hpm
	_max_hit /= hpm
	_max_mu /= hpm
	core.cleanup()
	return Vector2(t if dead else -1.0, taken)

func run() -> int:
	WorldTerrain.use_water_module = false          # gdsim cannot call a load()ed script: the plain fallbacks are enough for the nav map
	WorldRegistry.use_flora_kit = false
	WorldRegistry.reset()
	var args: Array = OS.get_cmdline_user_args()
	var ids: Array = args if not args.is_empty() else GameData.campaign_ids()
	var boss_all: Array = []
	var other_all: Array = []
	for cid in ids:
		var c: Dictionary = GameData.campaign(str(cid))
		for def in c.get("officers", []):
			if str(def.get("team", "")) != "enemy":
				continue
			var boss := bool(def.get("boss", false))
			var row := "%-14s %-16s %s lv%.1f " % [cid, str(def.get("id", "?")), "BOSS " if boss else "other", float(def.get("level", 1.0))]
			var mx := ""
			for cf in CONFIGS:
				var r := duel(c, def, int(cf[0]), int(cf[1]), "normal")
				var t := r.x
				if cf == CONFIGS[0]:
					mx = " | max hit %3d%% musou hit %3d%%" % [int(_max_hit * 100.0), int(_max_mu * 100.0)]
				row += " %5s/%3d%%" % ["%.0f" % t if t >= 0.0 else ">%d" % int(LIMIT), int(r.y * 100.0)]
				if t < 0.0:
					t = LIMIT
				(boss_all if boss else other_all).append(t)
			print(row + mx)
	print("bosses: n=%d mean %.0f s" % [boss_all.size(), _mean(boss_all)])
	print("others: n=%d mean %.0f s" % [other_all.size(), _mean(other_all)])
	return 0

func _mean(a: Array) -> float:
	if a.is_empty():
		return 0.0
	var s := 0.0
	for v in a:
		s += float(v)
	return s / float(a.size())

func _init() -> void:
	pass
