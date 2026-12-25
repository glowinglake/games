class_name Profile
extends RefCounted
## Save file, settings, and progress. Static class, no autoload. Save file: user://profile.json (version, safe write, backup, corrupted file recovery).
## Everything returns a sane value even if the file is broken or GameData has no data for an id.

const VERSION := 1
const MAX_LEVEL := 30
const TIERS := 4
const STARTERS_PER_KINGDOM := 2
const STARTER_IDS := ["zhao_yun", "zhang_fei", "cao_cao", "zhang_liao", "sun_ce", "sun_shangxiang"]
## Gold that a first clear pays for each hero it would unlock when that hero is already open.
const DUPLICATE_UNLOCK_GOLD := 400
const KINGDOMS := ["shu", "wei", "wu", "other"]
const DIFFICULTIES := ["easy", "normal", "hard", "nightmare"]

## Path of the save file. Tests change it.
static var path := "user://profile_test.json" if OS.has_environment("CHANGBAN_TEST") else "user://profile.json"
## "" or a short text when a broken save file was replaced. App shows it once and clears it.
static var recovered := ""
static var _d: Dictionary = {}
static var _loaded := false
static var _applied_window := ""

# ---------------------------------------------------------------- defaults

static func default_settings() -> Dictionary:
	return {
		"cam_sens_x": 1.0, "cam_sens_y": 1.0, "invert_x": false, "invert_y": false, "shake": 1.0, "hitstop": 1.0,
		"difficulty": "normal", "res_scale": 0.67, "window_mode": "windowed", "fps_cap": 0, "vsync": true,
		"name_lang": "cn", "colorblind": false, "show_fps": false, "unlock_all": false, "damage_numbers": false, "tutorial_hints": true,
		"color_style": "vivid", "color_vibrance": 1.0, "color_contrast": 1.0, "color_brightness": 1.0,
		"master_volume": 0.9, "music_volume": 0.7, "sfx_volume": 0.9, "voice_volume": 0.9, "ambience_volume": 0.8, "bindings": {},
	}

static func default_data() -> Dictionary:
	return {
		"version": VERSION, "gold": 0, "heroes": {}, "unlocked_heroes": [], "unlocked_campaigns": [], "cleared": [],
		"best": {}, "safety": [], "settings": default_settings(), "seen": {}, "last": {}, "stats": {"battles": 0, "wins": 0, "kos": 0, "play_time": 0.0},
	}

# ---------------------------------------------------------------- load and save

static func ensure() -> void:
	if not _loaded:
		load_profile()

## Reads the save file. A broken file is replaced by the backup, or by defaults. recovered tells what happened.
static func load_profile() -> void:
	_loaded = true
	_d = {}
	recovered = ""
	var bad := false
	var d := _read(path)
	if d.is_empty() and FileAccess.file_exists(path):
		bad = true
	if d.is_empty():
		var b := _read(path + ".bak")
		if not b.is_empty():
			d = b
			if bad:
				recovered = "The save file was damaged. The last backup was restored."
		elif bad:
			recovered = "The save file was damaged. A new profile was created."
		if bad:
			DirAccess.copy_absolute(path, path + ".corrupt")
			DirAccess.remove_absolute(path)
	_d = _normalize(d)
	_grant_progress()
	if recovered != "":
		save()

static func _read(p: String) -> Dictionary:
	if not FileAccess.file_exists(p):
		return {}
	var f := FileAccess.open(p, FileAccess.READ)
	if f == null:
		return {}
	var txt := f.get_as_text()
	f.close()
	var json := JSON.new()
	if json.parse(txt) != OK:
		return {}
	var v: Variant = json.data
	if typeof(v) != TYPE_DICTIONARY:
		return {}
	var dd: Dictionary = v
	if not dd.has("version"):
		return {}
	return dd

## Fills missing keys, fixes types, and upgrades old versions.
static func _normalize(src: Dictionary) -> Dictionary:
	var d := default_data()
	var ver := int(src.get("version", VERSION))
	if ver > VERSION:
		push_warning("Profile: save file is from a newer version (%d). Unknown keys are kept." % ver)
	for k in src:
		d[k] = src[k]
	d["version"] = VERSION
	d["gold"] = maxi(0, int(d.get("gold", 0)))
	for key in ["heroes", "best", "seen", "last", "stats"]:
		if typeof(d.get(key)) != TYPE_DICTIONARY:
			d[key] = default_data()[key]
	for key in ["unlocked_heroes", "unlocked_campaigns", "cleared", "safety"]:
		if typeof(d.get(key)) != TYPE_ARRAY:
			d[key] = []
	var st: Dictionary = default_settings()
	if typeof(d.get("settings")) == TYPE_DICTIONARY:
		var cur: Dictionary = d["settings"]
		for k in cur:
			if st.has(k):
				st[k] = _coerce(st[k], cur[k])
	d["settings"] = st
	_clamp_settings(st)
	for id in d["heroes"].keys():
		var h: Variant = d["heroes"][id]
		if typeof(h) != TYPE_DICTIONARY:
			d["heroes"].erase(id)
			continue
		h["level"] = clampi(int(h.get("level", 1)), 1, MAX_LEVEL)
		h["xp"] = maxi(0, int(h.get("xp", 0)))
		h["owned"] = clampi(int(h.get("owned", 0)), 0, TIERS - 1)
		h["equipped"] = clampi(int(h.get("equipped", 0)), 0, int(h["owned"]))
	return d

## Takes v if it has the type of the default value (numbers convert), else keeps the default.
static func _coerce(default_v: Variant, v: Variant) -> Variant:
	var dt := typeof(default_v)
	var vt := typeof(v)
	if dt == TYPE_BOOL:
		return v if vt == TYPE_BOOL else default_v
	if dt == TYPE_INT:
		return int(v) if (vt == TYPE_INT or vt == TYPE_FLOAT) else default_v
	if dt == TYPE_FLOAT:
		return float(v) if (vt == TYPE_INT or vt == TYPE_FLOAT) else default_v
	if dt == TYPE_STRING:
		return v if vt == TYPE_STRING else default_v
	if dt == TYPE_DICTIONARY:
		return v if vt == TYPE_DICTIONARY else default_v
	return default_v

static func _clamp_settings(s: Dictionary) -> void:
	s["cam_sens_x"] = clampf(float(s["cam_sens_x"]), 0.3, 2.0)
	s["cam_sens_y"] = clampf(float(s["cam_sens_y"]), 0.3, 2.0)
	s["shake"] = clampf(float(s["shake"]), 0.0, 1.0)
	s["hitstop"] = clampf(float(s["hitstop"]), 0.0, 1.0)
	s["res_scale"] = clampf(float(s["res_scale"]), 0.5, 1.0)
	s["color_vibrance"] = clampf(float(s["color_vibrance"]), 0.7, 1.5)
	s["color_contrast"] = clampf(float(s["color_contrast"]), 0.8, 1.3)
	s["color_brightness"] = clampf(float(s["color_brightness"]), 0.8, 1.3)
	if not ["vivid", "balanced", "classic"].has(String(s["color_style"])):
		s["color_style"] = "vivid"
	for k in ["master_volume", "music_volume", "sfx_volume", "voice_volume", "ambience_volume"]:
		s[k] = clampf(float(s[k]), 0.0, 1.0)
	if not DIFFICULTIES.has(String(s["difficulty"])):
		s["difficulty"] = "normal"
	if not ["windowed", "borderless", "fullscreen"].has(String(s["window_mode"])):
		s["window_mode"] = "windowed"
	if not ["both", "en", "cn"].has(String(s["name_lang"])):
		s["name_lang"] = "cn"
	if not [0, 30, 60, 90, 120, 144, 240].has(int(s["fps_cap"])):
		s["fps_cap"] = 0
	s["fps_cap"] = int(s["fps_cap"])

## Safe write: temp file, backup of the last good file, then rename. Returns false if the disk write failed.
static func save() -> bool:
	ensure()
	var txt := JSON.stringify(_d, "\t")
	var tmp := path + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		push_warning("Profile: cannot write %s (error %d)" % [tmp, FileAccess.get_open_error()])
		return false
	f.store_string(txt)
	f.close()
	if FileAccess.file_exists(path):
		DirAccess.copy_absolute(path, path + ".bak")
	var err := DirAccess.rename_absolute(tmp, path)
	if err != OK:
		var f2 := FileAccess.open(path, FileAccess.WRITE)
		if f2 == null:
			return false
		f2.store_string(txt)
		f2.close()
	return true

## Test helper: forget everything in memory and on disk state is untouched.
static func reset_memory() -> void:
	_d = _normalize({})
	_loaded = true
	recovered = ""
	_grant_progress()

## Deletes all progress (the settings stay).
static func reset_progress() -> void:
	ensure()
	var keep: Dictionary = _d["settings"]
	_d = default_data()
	_d["settings"] = keep
	_grant_progress()
	save()

static func data() -> Dictionary:
	ensure()
	return _d

# ---------------------------------------------------------------- settings

static func setting(key: String) -> Variant:
	ensure()
	var s: Dictionary = _d["settings"]
	if s.has(key):
		return s[key]
	return default_settings().get(key)

static func set_setting(key: String, v: Variant) -> void:
	ensure()
	var s: Dictionary = _d["settings"]
	s[key] = v
	_clamp_settings(s)

static func volume(kind: String) -> float:
	return float(setting(kind + "_volume"))

static func colorblind() -> bool:
	return bool(setting("colorblind"))

## Team color for markers and banners: 0 = player side, 1 = enemy. Color blind mode uses blue and orange.
static func team_color(team: int) -> Color:
	if colorblind():
		return Color(0.25, 0.55, 1.0) if team == 0 else Color(1.0, 0.62, 0.1)
	return Color(0.35, 0.72, 1.0) if team == 0 else Color(0.95, 0.25, 0.2)

static func level_scale(level: int) -> float:
	return 1.0 + 0.02 * (clampi(level, 1, MAX_LEVEL) - 1)

## Applies window mode, vsync, fps cap, 3D scale, and the volumes (through AudioBus). Call after load and after each change in Settings.
static func apply_settings(vp: Viewport) -> void:
	ensure()
	var mode := String(setting("window_mode"))
	# The window is touched only when the mode changed, so that a volume slider never makes the window jump.
	if mode != _applied_window:
		_applied_window = mode
		if mode == "fullscreen":
			DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_BORDERLESS, false)
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
		else:
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED)
			DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_BORDERLESS, mode == "borderless")
			if mode == "borderless":
				var scr := DisplayServer.window_get_current_screen()
				DisplayServer.window_set_position(DisplayServer.screen_get_position(scr))
				DisplayServer.window_set_size(DisplayServer.screen_get_size(scr))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if bool(setting("vsync")) else DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = int(setting("fps_cap"))
	if vp != null:
		vp.scaling_3d_scale = float(setting("res_scale"))
		var tree := vp.get_tree()
		if tree != null:
			for wn in tree.get_nodes_in_group("world"):
				if is_instance_valid(wn) and wn.has_method("apply_color_settings"):
					wn.call("apply_color_settings")
	AudioBus.apply_settings(_d["settings"])

# ---------------------------------------------------------------- gold

static func gold() -> int:
	ensure()
	return int(_d["gold"])

static func add_gold(n: int) -> void:
	ensure()
	_d["gold"] = maxi(0, int(_d["gold"]) + n)

static func spend_gold(n: int) -> bool:
	ensure()
	if n < 0 or int(_d["gold"]) < n:
		return false
	_d["gold"] = int(_d["gold"]) - n
	return true

# ---------------------------------------------------------------- heroes

## Ids of every playable hero in display order: Shu, Wei, Wu.
static func playable_ids() -> Array[String]:
	var out: Array[String] = []
	for k in KINGDOMS:
		for id in GameData.hero_ids(k):
			out.append(id)
	return out

## The heroes that are open from the first start: two for each kingdom (the lead decision in docs/ARCHITECTURE.md section 10).
## If one of them has no data, the first hero of that kingdom in index.json order takes its place.
static func starters() -> Array[String]:
	var out: Array[String] = []
	var playable := playable_ids()
	for id in STARTER_IDS:
		if playable.has(id):
			out.append(id)
	if out.size() < STARTER_IDS.size():
		for k in KINGDOMS:
			var have := 0
			for id in GameData.hero_ids(k):
				if out.has(id):
					have += 1
			for id in GameData.hero_ids(k):
				if have >= STARTERS_PER_KINGDOM:
					break
				if not out.has(id):
					out.append(id)
					have += 1
	return out

static func hero_unlocked(id: String) -> bool:
	ensure()
	if bool(setting("unlock_all")) and playable_ids().has(id):
		return true
	return (_d["unlocked_heroes"] as Array).has(id)

static func unlocked_heroes() -> Array[String]:
	ensure()
	var out: Array[String] = []
	for id in playable_ids():
		if hero_unlocked(id):
			out.append(id)
	return out

## Returns true if the hero was locked before.
static func unlock_hero(id: String) -> bool:
	ensure()
	if hero_unlocked(id) or id == "":
		return false
	(_d["unlocked_heroes"] as Array).append(id)
	return true

static func _hero_rec(id: String) -> Dictionary:
	var hs: Dictionary = _d["heroes"]
	if not hs.has(id):
		hs[id] = {"level": 1, "xp": 0, "owned": 0, "equipped": 0}
	return hs[id]

static func hero_level(id: String) -> int:
	ensure()
	return int(_hero_rec(id)["level"])

static func hero_xp(id: String) -> int:
	ensure()
	return int(_hero_rec(id)["xp"])

## XP that a hero needs to go from this level to the next.
static func xp_for_next(level: int) -> int:
	return 60 + 25 * level

## Adds XP. Returns the levels that were reached, for example [4, 5].
static func add_xp(id: String, amount: int) -> Array[int]:
	ensure()
	var gained: Array[int] = []
	var h := _hero_rec(id)
	if amount <= 0 or int(h["level"]) >= MAX_LEVEL:
		return gained
	h["xp"] = int(h["xp"]) + amount
	while int(h["level"]) < MAX_LEVEL and int(h["xp"]) >= xp_for_next(int(h["level"])):
		h["xp"] = int(h["xp"]) - xp_for_next(int(h["level"]))
		h["level"] = int(h["level"]) + 1
		gained.append(int(h["level"]))
	if int(h["level"]) >= MAX_LEVEL:
		h["xp"] = 0
	return gained

# ---------------------------------------------------------------- weapons (4 tiers for each hero)

## Highest tier index that the player owns (0..3).
static func weapon_owned(id: String) -> int:
	ensure()
	return int(_hero_rec(id)["owned"])

static func weapon_equipped(id: String) -> int:
	ensure()
	return mini(int(_hero_rec(id)["equipped"]), weapon_owned(id))

static func equip_weapon(id: String, tier: int) -> bool:
	ensure()
	if tier < 0 or tier > weapon_owned(id):
		return false
	_hero_rec(id)["equipped"] = tier
	return true

## Price of a tier from the weapon data. 0 if there is no data.
static func tier_cost(id: String, tier: int) -> int:
	var w := GameData.weapon(id)
	var tiers: Array = w.get("tiers", [])
	if tier < 0 or tier >= tiers.size():
		return 0
	return int((tiers[tier] as Dictionary).get("cost", 0))

## The next tier can be bought if it exists and there is enough gold.
static func can_buy_next(id: String) -> bool:
	var nxt := weapon_owned(id) + 1
	return nxt < TIERS and gold() >= tier_cost(id, nxt)

static func buy_next_tier(id: String) -> bool:
	ensure()
	var nxt := weapon_owned(id) + 1
	if nxt >= TIERS or not spend_gold(tier_cost(id, nxt)):
		return false
	var h := _hero_rec(id)
	h["owned"] = nxt
	h["equipped"] = nxt
	return true

# ---------------------------------------------------------------- campaigns

static func campaign_unlocked(id: String) -> bool:
	ensure()
	if bool(setting("unlock_all")):
		return true
	return (_d["unlocked_campaigns"] as Array).has(id)

static func campaign_cleared(id: String) -> bool:
	ensure()
	return (_d["cleared"] as Array).has(id)

static func unlock_campaign(id: String) -> bool:
	ensure()
	if campaign_unlocked(id) or id == "":
		return false
	(_d["unlocked_campaigns"] as Array).append(id)
	return true

static func cleared_count() -> int:
	ensure()
	return (_d["cleared"] as Array).size()

## Best result of a campaign: {"rank","time","kos","chain","hero","difficulty"} or {} if never played. free = best of free battle on that map.
static func best(campaign_id: String, free_mode := false) -> Dictionary:
	ensure()
	var b: Dictionary = _d["best"]
	var key := ("free:" if free_mode else "") + campaign_id
	if b.has(key):
		return b[key]
	return {}

## Unlocks what the progress allows: the first campaign, the starter heroes, the next campaign after each cleared one, and the heroes
## named in `rewards.unlock_heroes` of each cleared campaign. Safety net: a cleared campaign that names no heroes opens 3 more
## (once per campaign), in the order Shu, Wei, Wu, Shu, ... so that no data gap blocks the roster.
static func _grant_progress() -> void:
	var ids := GameData.campaign_ids()
	if ids.size() > 0:
		unlock_campaign(ids[0])
	for id in starters():
		unlock_hero(id)
	var granted: Array = _d["safety"]
	for id in ids:
		if not campaign_cleared(id):
			continue
		var c := GameData.campaign(id)
		var rewards: Dictionary = c.get("rewards", {})
		for nxt in rewards.get("unlock_campaigns", []):
			unlock_campaign(String(nxt))
		var i := ids.find(id)
		if i >= 0 and i + 1 < ids.size():
			unlock_campaign(ids[i + 1])
		var named: Array = rewards.get("unlock_heroes", [])
		for hid in named:
			unlock_hero(String(hid))
		if named.is_empty() and not granted.has(id):
			granted.append(id)
			var n := 0
			for hid in _unlock_order():
				if n >= 3:
					break
				if unlock_hero(hid):
					n += 1

## Locked heroes in the order the safety net gives them: Shu, Wei, Wu, Other, ...
static func _unlock_order() -> Array[String]:
	var out: Array[String] = []
	var lists: Array = []
	for k in KINGDOMS:
		lists.append(GameData.hero_ids(k))
	for i in range(0, 20):
		for l in lists:
			var arr: Array = l
			if i < arr.size():
				out.append(String(arr[i]))
	return out

## The hero that a new game should start on: last used, else the first starter.
static func last_choice(key: String, fallback: String) -> String:
	ensure()
	var l: Dictionary = _d["last"]
	return String(l.get(key, fallback))

static func set_last(key: String, v: String) -> void:
	ensure()
	(_d["last"] as Dictionary)[key] = v

static func seen(key: String) -> bool:
	ensure()
	return bool((_d["seen"] as Dictionary).get(key, false))

static func mark_seen(key: String) -> void:
	ensure()
	(_d["seen"] as Dictionary)[key] = true

# ---------------------------------------------------------------- battle result

## Stores the result of a battle: gold, XP, level-ups, unlocks, best results. Saves the file. Returns a summary for the Results screen:
## {"hero","gold","xp","level_from","level_to","levels":[...],"unlocked_heroes":[],"unlocked_campaigns":[],"first_clear","new_rank","new_time","new_kos","drops":[...]}
static func apply_result(cfg: Dictionary, result: Dictionary) -> Dictionary:
	ensure()
	var hero := String(cfg.get("hero", ""))
	var cid := String(cfg.get("campaign", ""))
	var free_mode := String(cfg.get("mode", "campaign")) == "free"
	var win := bool(result.get("victory", false))
	var out := {"hero": hero, "gold": 0, "xp": 0, "level_from": 1, "level_to": 1, "levels": [], "unlocked_heroes": [], "unlocked_campaigns": [],
		"first_clear": false, "new_rank": false, "new_time": false, "new_kos": false, "drops": [], "tiers": [], "bonus_gold": 0}
	var gold_gain := maxi(0, int(result.get("gold", 0)))
	var xp_gain := maxi(0, int(result.get("xp", 0)))
	for d in result.get("drops", []):
		if typeof(d) != TYPE_DICTIONARY:
			continue
		var kind := String(d.get("type", ""))
		if kind == "gold":
			gold_gain += maxi(0, int(d.get("n", 0)))
		elif kind == "xp":
			xp_gain += maxi(0, int(d.get("n", 0)))
		elif kind == "tier" and String(d.get("hero", "")) != "":
			var th := String(d["hero"])
			var tt := clampi(int(d.get("tier", 0)), 0, TIERS - 1)
			if tt > weapon_owned(th):
				_hero_rec(th)["owned"] = tt
				(out["tiers"] as Array).append({"hero": th, "tier": tt})
		(out["drops"] as Array).append(d)
	add_gold(gold_gain)
	out["gold"] = gold_gain
	out["xp"] = xp_gain
	if hero != "":
		out["level_from"] = hero_level(hero)
		var lv := add_xp(hero, xp_gain)
		out["level_to"] = hero_level(hero)
		out["levels"] = lv
		set_last("hero", hero)
		set_last("weapon", str(int(cfg.get("weapon", 0))))
	if cid != "":
		set_last("campaign", cid)
	set_last("difficulty", String(cfg.get("difficulty", "normal")))
	var stats: Dictionary = _d["stats"]
	stats["battles"] = int(stats.get("battles", 0)) + 1
	stats["kos"] = int(stats.get("kos", 0)) + maxi(0, int(result.get("kos", 0)))
	stats["play_time"] = float(stats.get("play_time", 0.0)) + float(result.get("time", 0.0))
	if win:
		stats["wins"] = int(stats.get("wins", 0)) + 1
		_record_best(cid, free_mode, result, hero, String(cfg.get("difficulty", "normal")), out)
		if not free_mode and cid != "":
			if not campaign_cleared(cid):
				(_d["cleared"] as Array).append(cid)
				out["first_clear"] = true
			var before_h := unlocked_heroes()
			var before_c: Array = (_d["unlocked_campaigns"] as Array).duplicate()
			if out["first_clear"] and not bool(setting("unlock_all")):
				var named: Array = (GameData.campaign(cid).get("rewards", {}) as Dictionary).get("unlock_heroes", [])
				var dup := 0
				for hid in named:
					if before_h.has(String(hid)):
						dup += 1
				if dup > 0:
					add_gold(dup * DUPLICATE_UNLOCK_GOLD)
					out["gold"] = int(out["gold"]) + dup * DUPLICATE_UNLOCK_GOLD
					out["bonus_gold"] = dup * DUPLICATE_UNLOCK_GOLD
			_grant_progress()
			for id in unlocked_heroes():
				if not before_h.has(id):
					(out["unlocked_heroes"] as Array).append(id)
			for id in _d["unlocked_campaigns"]:
				if not before_c.has(id):
					(out["unlocked_campaigns"] as Array).append(id)
	save()
	return out

static func _record_best(cid: String, free_mode: bool, result: Dictionary, hero: String, diff: String, out: Dictionary) -> void:
	if cid == "":
		return
	var key := ("free:" if free_mode else "") + cid
	var b: Dictionary = _d["best"]
	var cur: Dictionary = b.get(key, {})
	var first := cur.is_empty()
	var rank := String(result.get("rank", "C"))
	var tm := float(result.get("time", 0.0))
	var kos := int(result.get("kos", 0))
	if first or UiStyle.rank_value(rank) > UiStyle.rank_value(String(cur.get("rank", "C"))):
		out["new_rank"] = true
		cur["rank"] = rank
		cur["hero"] = hero
		cur["difficulty"] = diff
	if tm > 0.0 and (not cur.has("time") or tm < float(cur["time"])):
		out["new_time"] = not first
		cur["time"] = tm
	if kos > int(cur.get("kos", 0)):
		out["new_kos"] = not first
		cur["kos"] = kos
	cur["chain"] = maxi(int(cur.get("chain", 0)), int(result.get("best_chain", 0)))
	b[key] = cur

# ---------------------------------------------------------------- selection rule (added for the program flow)

## true if the player may choose this hero: it is unlocked, or it is a default hero of that campaign (campaign_id "" = no campaign).
static func hero_selectable(id: String, campaign_id := "") -> bool:
	ensure()
	if id == "":
		return false
	if hero_unlocked(id):
		return true
	if campaign_id == "":
		return false
	var defaults: Array = GameData.campaign(campaign_id).get("default_heroes", [])
	return defaults.has(id)
