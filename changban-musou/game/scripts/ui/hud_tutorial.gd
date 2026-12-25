class_name HudTutorial
extends RefCounted
## Tutorial hints of the first battle (one instruction at a time, with key caps; a hint completes when the player does it),
## three situational tips (a base is near, morale drops, an officer is near; each shows once, behind the basic tutorial)
## and the small controls panel that shows at the start and when show_controls() is called.

const HINTS := [
	{"id": "move", "title": "Move", "title_cn": "移動", "text": "Walk around the field.", "text_cn": "在戰場上移動。", "keys": ["move_forward", "move_left", "move_back", "move_right"], "extra": ""},
	{"id": "camera", "title": "Camera", "title_cn": "視角", "text": "Turn the camera around you.", "text_cn": "轉動身周鏡頭。", "keys": ["cam_left", "cam_right"], "extra": "Mouse"},
	{"id": "light", "title": "Light attack", "title_cn": "輕攻擊", "text": "Strike. Press again to chain.", "text_cn": "連續揮擊敵軍。", "keys": ["light"], "extra": ""},
	{"id": "heavy", "title": "Heavy attack", "title_cn": "重攻擊", "text": "A slow blow that breaks a guard.", "text_cn": "蓄力重擊，可破除防禦。", "keys": ["heavy"], "extra": ""},
	{"id": "jump", "title": "Jump", "title_cn": "跳躍", "text": "Leap over the crowd.", "text_cn": "縱身躍過敵陣。", "keys": ["jump"], "extra": ""},
	{"id": "guard", "title": "Guard", "title_cn": "防禦", "text": "Hold to block attacks.", "text_cn": "按住以格擋攻擊。", "keys": ["guard"], "extra": ""},
	{"id": "dodge", "title": "Dodge", "title_cn": "閃避", "text": "Roll out of danger.", "text_cn": "翻滾脫離險境。", "keys": ["dodge"], "extra": ""},
	{"id": "lock", "title": "Lock on", "title_cn": "鎖定", "text": "Lock on to an officer.", "text_cn": "鎖定附近敵將。", "keys": ["lock"], "extra": ""},
	{"id": "musou", "title": "Musou", "title_cn": "無雙亂舞", "text": "When the bar is full, hold the key.", "text_cn": "無雙槽蓄滿時按住施展。", "keys": ["musou"], "extra": ""},
]
const ROWS := [
	{"keys": ["move_forward", "move_left", "move_back", "move_right"], "extra": "", "label": "Move", "label_cn": "移動"},
	{"keys": ["cam_left", "cam_right"], "extra": "Mouse", "label": "Camera", "label_cn": "視角"},
	{"keys": ["light"], "extra": "", "label": "Light attack", "label_cn": "輕攻擊"},
	{"keys": ["heavy"], "extra": "", "label": "Heavy attack", "label_cn": "重攻擊"},
	{"keys": ["jump"], "extra": "", "label": "Jump", "label_cn": "跳躍"},
	{"keys": ["guard"], "extra": "", "label": "Guard (hold)", "label_cn": "防禦（按住）"},
	{"keys": ["dodge"], "extra": "", "label": "Dodge", "label_cn": "閃避"},
	{"keys": ["lock"], "extra": "", "label": "Lock on", "label_cn": "鎖定敵將"},
	{"keys": ["mount"], "extra": "", "label": "Mount / Dismount", "label_cn": "上馬 / 下馬"},
	{"keys": [], "extra": "M", "label": "Full Map", "label_cn": "戰場全圖"},
	{"keys": ["musou"], "extra": "", "label": "Musou (hold)", "label_cn": "無雙（按住）"},
]
## Situational tips: shown once each (Profile seen "hint_<id>"), one at a time, in the slot of the training panel.
const TIPS := {
	"bases": {"title": "Capture a base", "title_cn": "奪取據點", "text": "Stand in a base to capture it. Defeat its captain first.", "text_cn": "先擊破據點守將，再留在圈內奪取據點。", "keys": []},
	"morale": {"title": "Morale", "title_cn": "士氣", "text": "Defeating officers and capturing bases raise your morale and break the enemy's.", "text_cn": "擊破敵將與奪取據點皆可振奮我軍士氣、動搖敵軍。", "keys": []},
	"officer": {"title": "Officers", "title_cn": "敵方武將", "text": "Officers hit hard. Guard (hold) or dodge their big swings; their weapon glows before a heavy attack.", "text_cn": "敵將威力強大，兵器發光時代表蓄力重擊，請善用防禦或閃避。", "keys": ["guard", "dodge"]},
}
const TIP_IDS := ["bases", "morale", "officer"]
const TIP_LABELS := {"guard": "Guard", "dodge": "Dodge"}
const TIP_LABELS_CN := {"guard": "防禦", "dodge": "閃避"}
const TIP_W := 424.0
const TIP_SECS := 8.0
const BASE_NEAR := 40.0
const OFFICER_NEAR := 25.0
const MORALE_ENEMY := 0.6
const MORALE_ALLY := 0.4
const START_DELAY := 2.0
const CHECK_TIME := 1.0
const FALLBACK := 6.0
const MUSOU_WAIT := 45.0
const MOVE_M := 3.0
const TURN_RAD := 0.6
## Controls panel: compact caps (size 13), rows 21 px apart, fades in fast and out slowly.
const CTL_CAP := 13
const CTL_LABEL := 17
const CTL_ROW := 21.0
const CTL_HEAD := 42.0
const CTL_PAD := 16.0

## Index of the hint now, and which ones are done.
var idx := 0
var done: Array[bool] = []
## true while the hints are on (setting on, not finished).
var active := false
var finished := false
## Seconds of the check mark animation of the hint now, -1 while the player has not done it yet.
var check_t := -1.0
var hint_t := 0.0
var show := 0.0
var ctl_a := 0.0
## Situational tip now ("" = none), seconds it has been up, fade 0..1, and the ids that wait for a free slot.
var tip_now := ""
var tip_t := 0.0
var tip_show := 0.0
var tip_wait: Array[String] = []

var _age := 0.0
var _base := false
var _pos0 := Vector2.ZERO
var _yaw0 := 0.0
var _one := false
var _rows: Array = []
var _caps_w := 0.0
var _label_w := 0.0
var _ctl_was_on := false
var _tip_done := {}
var _tip_fit := {}
var _tip_age := 0.0

func setup() -> void:
	done = []
	for i in HINTS.size():
		done.append(false)
	idx = 0
	check_t = -1.0
	hint_t = 0.0
	show = 0.0
	ctl_a = 0.0
	_age = 0.0
	_base = false
	_one = false
	_rows = []
	_ctl_was_on = false
	tip_now = ""
	tip_t = 0.0
	tip_show = 0.0
	tip_wait = []
	_tip_done = {}
	_tip_fit = {}
	_tip_age = 0.0
	finished = Profile.seen("tutorial_done")
	active = not finished and bool(Profile.setting("tutorial_hints"))

func current_id() -> String:
	if idx >= HINTS.size():
		return ""
	return String(HINTS[idx]["id"])

## Shows one hint at once (the sequence ends after it). The ids of the situational tips (bases morale officer) queue that tip.
func force(id: String) -> void:
	if TIPS.has(id):
		_tip_done[id] = true
		if tip_now != id and not tip_wait.has(id):
			tip_wait.append(id)
		return
	for i in HINTS.size():
		if String(HINTS[i]["id"]) == id:
			idx = i
			check_t = -1.0
			hint_t = 0.0
			_base = false
			_one = true
			finished = false
			active = true
			_age = maxf(_age, START_DELAY)

static func angle_diff(a: float, b: float) -> float:
	return absf(wrapf(a - b, -PI, PI))

## True when the player has done what hint `id` asks. pos0 / yaw0 = the player position and camera yaw when the hint began.
static func is_done(id: String, p: Fighter, lock: Fighter, yaw: float, pos0: Vector2, yaw0: float) -> bool:
	var pos := Vector2(p.global_position.x, p.global_position.z)
	match id:
		"move":
			return pos.distance_to(pos0) >= MOVE_M
		"camera":
			return angle_diff(yaw, yaw0) >= TURN_RAD
		"light":
			return p.phase == "attack" and p.move_id.begins_with("L")
		"heavy":
			return p.phase == "attack" and p.move_id.begins_with("H")
		"jump":
			return p.phase == "air"
		"guard":
			return p.phase == "guard" or p.guarding
		"dodge":
			return p.phase == "dodge"
		"lock":
			return lock != null
		"musou":
			return p.phase == "musou"
	return false

func tick(dt: float, battle: Battle, yaw: float, enabled: bool, controls_on: bool) -> void:
	ctl_a = move_toward(ctl_a, 1.0 if controls_on else 0.0, dt * (4.0 if controls_on else 1.6))
	if controls_on and not _ctl_was_on:
		_build_rows()
	_ctl_was_on = controls_on
	var on := enabled and active and not finished
	var p: Fighter = battle.player
	if not is_instance_valid(p):
		show = move_toward(show, 0.0, dt * 3.0)
		return
	var waiting := not on or _age < START_DELAY or p.scripted != "" or not p.alive()
	if on:
		_age += dt
	show = move_toward(show, 0.0 if waiting else 1.0, dt * 3.0)
	if waiting:
		return
	var pos := Vector2(p.global_position.x, p.global_position.z)
	if not _base:
		_base = true
		_pos0 = pos
		_yaw0 = yaw
		hint_t = 0.0
	if check_t >= 0.0:
		check_t += dt
		if check_t >= CHECK_TIME:
			_advance()
		return
	hint_t += dt
	var lock: Fighter = battle.lock_target
	if not is_instance_valid(lock):
		lock = null
	var id := current_id()
	var ok := is_done(id, p, lock, yaw, _pos0, _yaw0)
	if id == "musou":
		ok = ok or hint_t > MUSOU_WAIT
	elif not _detectable(id):
		ok = hint_t > FALLBACK
	if ok:
		done[idx] = true
		check_t = 0.0

static func _detectable(id: String) -> bool:
	return ["move", "camera", "light", "heavy", "jump", "guard", "dodge", "lock", "musou"].has(id)

func _advance() -> void:
	check_t = -1.0
	_base = false
	idx += 1
	if _one or idx >= HINTS.size():
		finished = true
		active = false
		if not _one:
			Profile.mark_seen("tutorial_done")
			Profile.save()

# ---------------------------------------------------------------- caps

static func _arrow(s: String) -> String:
	if s == "Left":
		return "←"
	if s == "Right":
		return "→"
	if s == "Up":
		return "↑"
	if s == "Down":
		return "↓"
	return s

## Key cap labels of an action list: one cap per action for keys, all caps of the action when there is only one.
static func caps_of(keys: Array, extra: String) -> Array:
	var out: Array = []
	var pad := Controls.device() != "kbm"
	if pad and keys.size() > 1:
		return ["Left Stick" if String(keys[0]).begins_with("move") else "Right Stick"]
	if extra != "" and not pad:
		out.append(extra)
	for k in keys:
		var list := HudDraw.cap_list(Controls.prompt(String(k)))
		if keys.size() == 1:
			for c in list:
				out.append(_arrow(String(c)))
		elif list.size() > 0:
			var first := _arrow(String(list[0]))
			if not out.has(first):
				out.append(first)
	return out

# ---------------------------------------------------------------- drawing

## The hint panel, top left corner (x, y), width w.
func draw_hint(ci: CanvasItem, x: float, y: float, w: float, t: float) -> void:
	if show <= 0.01 or idx >= HINTS.size():
		return
	var a := show
	var h: Dictionary = HINTS[idx]
	var px := x - (1.0 - a) * 40.0
	var ph := 168.0
	var r := Rect2(px, y, w, ph)
	var checking := check_t >= 0.0
	var ok := Color(0.5, 0.95, 0.55)
	var accent := ok if checking else UiStyle.BRONZE_MID
	UiStyle.panel(ci, r, "", UiStyle.with_a(accent, a), 0.84 * a)
	if checking:
		var f := 1.0 - clampf(check_t / CHECK_TIME, 0.0, 1.0)
		ci.draw_rect(r, Color(0.4, 1.0, 0.5, 0.18 * f * a))
	UiStyle.text(ci, "serif", Vector2(px + 20.0, y + 32.0), "稽古" if UiText.want_cn() else "TRAINING", 18, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, 120.0, 2)
	if String(Profile.setting("name_lang")) == "both" and UiStyle.has_cjk():
		UiStyle.text(ci, "title", Vector2(px + 118.0, y + 32.0), "TRAINING", 16, UiStyle.with_a(UiStyle.PAPER, 0.7 * a), UiStyle.HALIGN_LEFT, 100.0, 2)
	for i in HINTS.size():
		var c := Vector2(px + w - 24.0 - (HINTS.size() - 1 - i) * 16.0, y + 25.0)
		var on := i < idx or bool(done[i])
		var cur := i == idx
		UiStyle.diamond(ci, c, 6.0, Color(0.03, 0.02, 0.015, 0.9 * a))
		if on:
			UiStyle.diamond(ci, c, 4.6, UiStyle.with_a(ok, a))
		elif cur:
			var p := 0.6 + 0.4 * sin(t * 6.0)
			UiStyle.diamond(ci, c, 4.6, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, a * p))
	UiStyle.rule(ci, px + 16.0, px + w - 16.0, y + 42.0, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.2)
	UiStyle.text(ci, "serif", Vector2(px + 20.0, y + 76.0), UiText.pick(String(h["title"]), String(h.get("title_cn", ""))), 30, UiStyle.with_a(ok if checking else UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, w - 90.0, 3)
	UiStyle.text(ci, "ui", Vector2(px + 20.0, y + 104.0), UiText.pick(String(h["text"]), String(h.get("text_cn", ""))), 20, Color(0.95, 0.92, 0.86, a), UiStyle.HALIGN_LEFT, w - 40.0, 2)
	var caps := caps_of(h["keys"], String(h["extra"]))
	if HudDraw.caps_w(caps, 20) > w - 40.0:
		caps = caps.slice(0, 4)
	HudDraw.caps(ci, px + 20.0, y + 142.0, caps, 20, a)
	if checking:
		var cc := Vector2(px + w - 38.0, y + 66.0)
		var k := clampf(check_t / 0.35, 0.0, 1.0)
		ci.draw_circle(cc, 17.0, Color(0.05, 0.2, 0.08, 0.95 * a))
		ci.draw_arc(cc, 16.0, 0.0, TAU, 28, UiStyle.with_a(ok, a), 2.5, true)
		var p0 := cc + Vector2(-8.0, 1.0)
		var p1 := cc + Vector2(-2.5, 7.0)
		var p2 := cc + Vector2(9.0, -7.0)
		var pts := PackedVector2Array([p0])
		if k < 0.5:
			pts.append(p0.lerp(p1, k * 2.0))
		else:
			pts.append(p1)
			pts.append(p1.lerp(p2, (k - 0.5) * 2.0))
		ci.draw_polyline(pts, UiStyle.with_a(ok, a), 3.5, true)

## Rows of the controls panel: [[caps], label]. Testable.
static func control_rows() -> Array:
	var out: Array = []
	for r in ROWS:
		out.append([caps_of(r["keys"], String(r["extra"])), UiText.pick(String(r["label"]), String(r.get("label_cn", "")))])
	return out

## Reads the bindings once when the panel opens (the caps do not change while it shows) and measures the columns.
func _build_rows() -> void:
	_rows = control_rows()
	_caps_w = 0.0
	_label_w = 0.0
	for r in _rows:
		_caps_w = maxf(_caps_w, HudDraw.caps_mini_w(r[0], CTL_CAP))
		_label_w = maxf(_label_w, UiStyle.text_w("ui", String(r[1]), CTL_LABEL))

## Width and height of the controls panel (testable).
func controls_size() -> Vector2:
	if _rows.size() == 0:
		_build_rows()
	return Vector2(CTL_PAD + _caps_w + 12.0 + _label_w + CTL_PAD, CTL_HEAD + _rows.size() * CTL_ROW + 10.0)

## The controls panel at the bottom right of the safe rect s: about 60 percent of the old size (9 rows, small caps).
func draw_controls(ci: CanvasItem, s: Rect2) -> void:
	if ctl_a <= 0.01:
		return
	var a := ctl_a
	if _rows.size() == 0:
		_build_rows()
	var sz := controls_size()
	var px := s.end.x - sz.x + (1.0 - a) * 30.0
	var py := s.end.y - sz.y
	var r := Rect2(px, py, sz.x, sz.y)
	UiStyle.panel(ci, r, "", UiStyle.with_a(UiStyle.BRONZE_MID, a), 0.84 * a)
	UiStyle.text(ci, "serif", Vector2(px + CTL_PAD, py + 28.0), "操作" if UiText.want_cn() else "CONTROLS", 18, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, 110.0, 2)
	if String(Profile.setting("name_lang")) == "both" and UiStyle.has_cjk():
		UiStyle.text(ci, "ui", Vector2(px + CTL_PAD + 56.0, py + 28.0), "CONTROLS", 14, UiStyle.with_a(UiStyle.PAPER, 0.7 * a), UiStyle.HALIGN_LEFT, 100.0, 2)
	UiStyle.rule(ci, px + 12.0, px + sz.x - 12.0, py + 36.0, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.0)
	var lx := px + CTL_PAD + _caps_w + 12.0
	for i in _rows.size():
		var by := py + CTL_HEAD + 15.0 + i * CTL_ROW
		HudDraw.caps_mini(ci, px + CTL_PAD, by, _rows[i][0], CTL_CAP, a)
		UiStyle.text(ci, "ui", Vector2(lx, by), String(_rows[i][1]), CTL_LABEL, Color(0.93, 0.9, 0.84, a), UiStyle.HALIGN_LEFT, _label_w + 4.0, 2)

# ---------------------------------------------------------------- situational tips

## One frame of the tip logic: finds new triggers, starts a tip when the slot is free, fades it. hs = Director.hud_state().
## enabled = the setting tutorial_hints. A tip is stored as seen when it appears (Profile "hint_<id>"), so it shows once ever.
func tick_tips(dt: float, battle: Battle, hs: Dictionary, enabled: bool) -> void:
	var p: Fighter = battle.player if battle != null else null
	if enabled:
		_tip_age += dt
	if enabled and is_instance_valid(p) and p.alive() and _tip_age >= START_DELAY:
		_scan_tips(battle, p, hs)
	var slot_free := enabled and not active and show <= 0.01 and tip_now == ""
	if slot_free and tip_wait.size() > 0 and is_instance_valid(p) and p.alive():
		tip_now = tip_wait[0]
		tip_wait.remove_at(0)
		tip_t = 0.0
		var key := "hint_" + tip_now
		if not Profile.seen(key):
			Profile.mark_seen(key)
			Profile.save()
	if tip_now != "":
		tip_t += dt
		if tip_t >= TIP_SECS or not enabled:
			tip_now = ""
	tip_show = move_toward(tip_show, 1.0 if tip_now != "" else 0.0, dt * (4.0 if tip_now != "" else 2.5))

## Queues the tips whose trigger holds now. Each id is looked at until it has fired or the profile has it as seen.
func _scan_tips(battle: Battle, p: Fighter, hs: Dictionary) -> void:
	var pp := Vector2(p.global_position.x, p.global_position.z)
	for id in TIP_IDS:
		if _tip_done.has(id):
			continue
		if Profile.seen("hint_" + id):
			_tip_done[id] = true
			continue
		var hit := false
		if id == "bases":
			hit = _base_near(hs, pp)
		elif id == "morale":
			hit = (HudDraw.num(hs.get("morale_enemy"), 1.0) < MORALE_ENEMY) or (HudDraw.num(hs.get("morale_ally"), 1.0) < MORALE_ALLY)
		else:
			hit = _officer_near(battle, p, pp)
		if hit:
			_tip_done[id] = true
			tip_wait.append(id)

## True when a base that is not the player side's is within BASE_NEAR meters (center distance).
static func _base_near(hs: Dictionary, pp: Vector2) -> bool:
	var bl: Variant = hs.get("bases")
	if not (bl is Array):
		return false
	for b in (bl as Array):
		if not (b is Dictionary):
			continue
		var bd: Dictionary = b
		var pos: Variant = bd.get("pos")
		if pos is Vector2 and String(bd.get("owner", "neutral")) != "ally" and pp.distance_to(pos as Vector2) <= BASE_NEAR:
			return true
	return false

## True when a live enemy officer is within OFFICER_NEAR meters of the player.
static func _officer_near(battle: Battle, p: Fighter, pp: Vector2) -> bool:
	for f in battle.fighters:
		if not is_instance_valid(f) or f == p or f.team == p.team or f.officer_id == "" or not f.alive():
			continue
		if Vector2(f.global_position.x, f.global_position.z).distance_to(pp) <= OFFICER_NEAR:
			return true
	return false

func _tip_lines(id: String, w: float) -> Dictionary:
	var txt := UiText.pick(String(TIPS[id]["text"]), String(TIPS[id].get("text_cn", "")))
	var key := "%s|%d|%s" % [id, int(w), txt]
	if not _tip_fit.has(key):
		_tip_fit[key] = HudDraw.para_fit("ui", txt, 20, w, 4)
	return _tip_fit[key]

## Height of the tip panel (for the layout and the tests).
func tip_height(id: String) -> float:
	if not TIPS.has(id):
		return 0.0
	var n := (_tip_lines(id, TIP_W - 40.0)["lines"] as PackedStringArray).size()
	return 56.0 + n * 26.0 + (42.0 if (TIPS[id]["keys"] as Array).size() > 0 else 0.0) + 12.0

## The tip panel with its top left corner at (x, y). It waits (draws nothing) when it would end below max_bottom.
## Returns the rect it covers (empty when nothing shows).
func draw_tip(ci: CanvasItem, x: float, y: float, t: float, max_bottom: float) -> Rect2:
	if tip_show <= 0.01 or tip_now == "":
		return Rect2()
	var a := tip_show * (1.0 - smoothstep(TIP_SECS - 0.6, TIP_SECS, tip_t))
	var h := tip_height(tip_now)
	if y + h > max_bottom:
		return Rect2()
	var px := x - (1.0 - tip_show) * 40.0
	var r := Rect2(px, y, TIP_W, h)
	var tip: Dictionary = TIPS[tip_now]
	UiStyle.panel(ci, r, "", UiStyle.with_a(UiStyle.BRONZE_MID, a), 0.84 * a)
	UiStyle.text(ci, "serif", Vector2(px + 20.0, y + 34.0), UiText.pick(String(tip["title"]), String(tip.get("title_cn", ""))), 24, UiStyle.with_a(UiStyle.GOLD, a), UiStyle.HALIGN_LEFT, TIP_W - 130.0, 3)
	var tag_x := px + TIP_W - 22.0
	UiStyle.text(ci, "ui_bold", Vector2(tag_x, y + 32.0), "提示" if UiText.want_cn() else "TIP", 18, UiStyle.with_a(UiStyle.PAPER_DIM, a), UiStyle.HALIGN_RIGHT, 50.0, 2)
	var pu := 0.6 + 0.4 * sin(t * 5.0)
	UiStyle.diamond(ci, Vector2(tag_x - 52.0, y + 26.0), 5.0, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, a * pu))
	UiStyle.rule(ci, px + 16.0, px + TIP_W - 16.0, y + 44.0, UiStyle.with_a(UiStyle.BRONZE_HI, a), 1.2)
	var fit := _tip_lines(tip_now, TIP_W - 40.0)
	var sz := int(fit["size"])
	var lines: PackedStringArray = fit["lines"]
	for i in lines.size():
		UiStyle.text(ci, "ui", Vector2(px + 20.0, y + 72.0 + i * 26.0), String(lines[i]), sz, Color(0.95, 0.92, 0.86, a), UiStyle.HALIGN_LEFT, TIP_W - 36.0, 2)
	var keys: Array = tip["keys"]
	if keys.size() > 0:
		var kx := px + 20.0
		var ky := y + h - 22.0
		for k in keys:
			var caps := caps_of([k], "")
			kx = HudDraw.caps(ci, kx, ky, caps, 18, a) + 8.0
			var lab := UiText.pick(String(TIP_LABELS.get(String(k), String(k))), String(TIP_LABELS_CN.get(String(k), "")))
			UiStyle.text(ci, "ui", Vector2(kx, ky), lab, 20, Color(0.93, 0.9, 0.84, a), UiStyle.HALIGN_LEFT, 110.0, 2)
			kx += minf(UiStyle.text_w("ui", lab, 20), 110.0) + 24.0
	return r

## The small reminder at the bottom right while the panel is hidden: [H] Controls.
func draw_tag(ci: CanvasItem, s: Rect2) -> void:
	var a := (1.0 - ctl_a) * 0.7
	if a <= 0.02:
		return
	var clab := "操作" if UiText.want_cn() else "Controls"
	var w := UiStyle.text_w("ui", clab, 18)
	var x := s.end.x - w - 6.0
	UiStyle.text(ci, "ui", Vector2(x, s.end.y - 4.0), clab, 18, Color(0.93, 0.9, 0.84, a), UiStyle.HALIGN_LEFT, 110.0, 3)
	HudDraw.caps(ci, x - 12.0 - HudDraw.caps_w(["H"], 18), s.end.y - 2.0, ["H"], 18, a)
