class_name Flow
extends RefCounted
## Program flow of the game as a pure state machine (docs/ARCHITECTURE.md section 2, docs/UI_KIT.md screen protocol).
## No nodes, no timers: App owns the screens, the fades and the Battle; Flow only says what comes next and what the battle config is.
##
## States: title menu campaign free gallery armory howto hero weapon briefing loading battle results settings credits error.
## "campaign" and "free" are the map screen in two modes, "gallery" is the hero screen in browse mode, "armory" is the weapon screen in
## armory mode. The pause menu is not a state: it is an overlay of App on top of "battle".
## cfg = {mode, campaign, hero, weapon, difficulty}: the battle being built. go() merges the data of each screen into it.

const STATES := ["title", "menu", "campaign", "free", "gallery", "armory", "howto", "hero", "weapon", "briefing", "loading", "battle", "results", "settings", "credits", "error"]
const CFG_KEYS := ["mode", "campaign", "hero", "weapon", "difficulty"]
const MODES := ["campaign", "free"]

## state -> {target: next state}. "quit" is no state: go("quit") returns "quit" and the state stays (App quits the game).
## "continue" and "retry" belong to "results" and are resolved by after_results(). "error" is allowed from every state.
const MOVES := {
	"title": {"menu": "menu"},
	"menu": {"campaign": "campaign", "free": "free", "gallery": "gallery", "howto": "howto", "armory": "armory", "settings": "settings", "credits": "credits", "quit": "quit"},
	"campaign": {"hero": "hero"},
	"free": {"hero": "hero"},
	"gallery": {"armory": "armory"},
	"armory": {},
	"howto": {},
	"hero": {"weapon": "weapon"},
	"weapon": {"briefing": "briefing"},
	"briefing": {"loading": "loading"},
	"loading": {"battle": "battle"},
	"battle": {"results": "results", "menu": "menu", "loading": "loading"},
	"results": {"continue": "continue", "retry": "retry"},
	"settings": {},
	"credits": {},
	"error": {"menu": "menu"},
}

## States that accept back(): the screen that asked for it returns to the screen before it.
const BACK_STATES := ["campaign", "free", "gallery", "armory", "howto", "hero", "weapon", "briefing", "settings", "credits"]

var state := "title"
var history: Array[String] = []
var cfg: Dictionary = {}
## {title, message, detail} of the last error. Filled by go("error", data).
var error_info: Dictionary = {}
## Difficulty that a new cfg starts with. App sets it from Profile.setting("difficulty").
var default_difficulty := "normal"

func _init() -> void:
	cfg = new_cfg("campaign")

## A fresh cfg. Only mode and difficulty have a value.
func new_cfg(mode: String) -> Dictionary:
	return {"mode": mode, "campaign": "", "hero": "", "weapon": 0, "difficulty": default_difficulty}

# ---------------------------------------------------------------- moves

## Moves from the current state to target and merges data into cfg. Returns the new state, "quit" for the menu quit,
## or "" when the move is not possible from here (nothing changes). An unknown target also prints a warning.
func go(target: String, data := {}) -> String:
	if target == "error":
		error_info = _error_text(data)
		history.clear()
		state = "error"
		return state
	if not _known_target(target):
		push_warning("Flow: unknown target '%s' (state %s)" % [target, state])
		return ""
	var table: Dictionary = MOVES.get(state, {})
	if not table.has(target):
		return ""
	var nxt := String(table[target])
	if nxt == "quit":
		return "quit"
	if nxt == "continue":
		return after_results(false)
	if nxt == "retry":
		return after_results(true)
	var next_cfg := _merged(nxt, data)
	if not _ready_for(nxt, next_cfg):
		return ""
	cfg = next_cfg
	_push_history(nxt)
	state = nxt
	return state

## Goes back one screen. Returns the new state, or "" when the current state has no back.
func back() -> String:
	if not BACK_STATES.has(state) or history.is_empty():
		return ""
	state = String(history.pop_back())
	return state

## After the Results screen. retry: loading again with the same cfg. Else campaign mode returns to the map and free mode to the menu.
func after_results(retry := false) -> String:
	if state != "results":
		return ""
	if retry:
		state = "loading"
	elif String(cfg.get("mode", "campaign")) == "free":
		history.clear()
		state = "menu"
	else:
		history = ["menu"]
		state = "campaign"
	return state

## Jumps to a state and forgets the Back stack (App uses it for retreat and errors). The cfg starts new at the menu and the title.
func reset_to(s: String) -> String:
	if not STATES.has(s):
		push_warning("Flow: unknown state '%s'" % s)
		return ""
	history.clear()
	state = s
	if s == "menu" or s == "title":
		cfg = new_cfg(String(cfg.get("mode", "campaign")))
	return state

func _known_target(target: String) -> bool:
	for s in MOVES:
		if (MOVES[s] as Dictionary).has(target):
			return true
	return false

## cfg after the move. Only the cfg keys of data are taken, with the right type. Entering a map screen or the menu starts a new cfg.
func _merged(nxt: String, data: Dictionary) -> Dictionary:
	var c: Dictionary = cfg.duplicate()
	if state == "menu" and (nxt == "campaign" or nxt == "free"):
		c = new_cfg(nxt)
	elif nxt == "menu":
		c = new_cfg(String(c["mode"]))
	for k in CFG_KEYS:
		if not data.has(k):
			continue
		var v: Variant = data[k]
		if k == "weapon":
			if typeof(v) == TYPE_INT or typeof(v) == TYPE_FLOAT:
				c[k] = int(v)
		elif typeof(v) == TYPE_STRING or typeof(v) == TYPE_STRING_NAME:
			c[k] = String(v)
	if nxt == "campaign" or nxt == "free":
		c["mode"] = nxt
	elif state == "campaign" or state == "free":
		c["mode"] = state
	return c

## The move needs these cfg values. Whether they are real (data exists, hero is unlocked) is validate().
func _ready_for(nxt: String, c: Dictionary) -> bool:
	if not MODES.has(String(c["mode"])):
		return false
	match nxt:
		"hero":
			return String(c["campaign"]) != ""
		"weapon":
			return String(c["hero"]) != "" and String(c["campaign"]) != ""
		"briefing":
			return String(c["hero"]) != "" and String(c["campaign"]) != "" and int(c["weapon"]) >= 0 and int(c["weapon"]) < Profile.TIERS
		"loading":
			return String(c["hero"]) != "" and String(c["campaign"]) != "" and Profile.DIFFICULTIES.has(String(c["difficulty"]))
	return true

func _push_history(nxt: String) -> void:
	if nxt == "menu" or state == "title" or state == "error":
		history.clear()
	elif state == "menu" or BACK_STATES.has(state):
		history.append(state)

func _error_text(data: Dictionary) -> Dictionary:
	return {
		"title": String(data.get("title", "Error")),
		"message": String(data.get("message", "Something went wrong.")),
		"detail": String(data.get("detail", "")),
	}

# ---------------------------------------------------------------- checks

## "" when cfg can start a battle, else a short message for the player.
func validate() -> String:
	var cid := String(cfg.get("campaign", ""))
	var hid := String(cfg.get("hero", ""))
	if cid == "" or GameData.campaign(cid).is_empty():
		return "The map data of this battle is missing."
	if not Profile.campaign_unlocked(cid):
		return "This map is locked."
	if hid == "" or GameData.hero(hid).is_empty():
		return "This hero is not known."
	if not Profile.hero_selectable(hid, cid):
		return "This hero is locked."
	var tier := int(cfg.get("weapon", 0))
	if tier < 0 or tier >= Profile.TIERS or tier > Profile.weapon_owned(hid):
		return "You do not own this weapon tier yet."
	if not Profile.DIFFICULTIES.has(String(cfg.get("difficulty", ""))):
		return "This difficulty is not known."
	return ""

# ---------------------------------------------------------------- what to show

## Class name of the screen for a state, "" for the battle (no screen).
static func screen_for(s: String) -> String:
	match s:
		"title":
			return "TitleScreen"
		"menu":
			return "MenuScreen"
		"campaign", "free":
			return "MapScreen"
		"gallery", "hero":
			return "HeroScreen"
		"armory", "weapon":
			return "WeaponScreen"
		"briefing":
			return "BriefingScreen"
		"loading":
			return "LoadingScreen"
		"results":
			return "ResultsScreen"
		"settings":
			return "SettingsScreen"
		"credits":
			return "CreditsScreen"
		"howto":
			return "HowToScreen"
		"error":
			return "ErrorScreen"
	return ""

## Music track id for a state. The battle has no track here: the campaign names it (map.music) and Battle plays it.
static func music_for(s: String) -> String:
	match s:
		"title":
			return "title"
		"menu", "campaign", "free", "settings", "credits", "howto", "error":
			return "menu"
		"hero", "weapon", "armory", "gallery":
			return "hero_select"
		"briefing", "loading":
			return "briefing"
		"results":
			return "results"
	return ""

## ctx for open() of the screen of the current state (UI_KIT screen protocol). Results and Pause are built by App (they need the result).
func screen_ctx() -> Dictionary:
	var c: Dictionary = cfg.duplicate()
	match state:
		"campaign", "free":
			return {"mode": state}
		"gallery":
			return {"mode": "gallery", "cfg": c}
		"hero":
			return {"mode": "select", "cfg": c}
		"armory":
			return {"mode": "armory", "cfg": c}
		"weapon":
			return {"mode": "select", "cfg": c}
		"briefing", "loading":
			return {"cfg": c}
		"settings":
			return {"overlay": false}
		"error":
			return error_info.duplicate()
	return {}
