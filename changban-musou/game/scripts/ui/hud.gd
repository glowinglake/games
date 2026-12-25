class_name Hud
extends Control
## The battle overlay (docs/UI_CONTRACT.md section 4). Bronze and lacquer bars, K.O. counter with a pulse, hit chain, K.O. milestones,
## minimap, objectives, officer and boss bars, lock-on mark, threat and damage arrows, dialogue, banners, toasts, tutorial hints,
## controls panel, hurt vignette and a defeat screen. Everything is drawn in code.
## Battle creates it, calls setup() once, feed() every frame, and message(), banner(), say(), hurt_from() when things happen.
## All animation advances by the dt of feed(), never by the clock, so a paused battle freezes the HUD.
## The work is split: HudBars (player block), HudMinimap (also fire nodes, hint circles, wind), HudObjectives, HudTimers (countdown rows,
## base lost chips, fire counter), HudMeters (morale, capture, build), HudAllies (carry plate, reserve counter, buffs), HudStrips (alarm
## eye, duel strip), HudMarks (officer plates, lock-on, threat and damage arrows), HudBoss, HudNotices (banners, toasts, dialogue),
## HudTutorial (hints, situational tips, controls).

signal milestone(count: int)

const CHAIN_TIME := 2.2
const MARGIN := 56.0
const REGION_W := 2200.0
const MAP_R := 124.0
## Width of the left column (objectives, hints).
const LEFT_W := 364.0
const PAPER := UiStyle.PAPER
const GOLD := UiStyle.GOLD
## The controls panel shows this long (it fades out after) in the first battle only; the key H shows it again.
const HELP_START := 8.0
const HELP_KEY := KEY_H
const MAP_KEY := KEY_M
## Under this share of health the screen edge and the bar pulse.
const LOW_HP := 0.4
const EDGE_MAX := 0.35

## 0..1 health of the player, 0..1 musou bar, K.O. count, hit chain and its seconds left. feed() sets them.
var hp := 1.0
var gauge := 0.0
var kos := 0
var chain := 0
var chain_t := 0.0
var alive := true
## 1 starts the hurt flash, it fades by itself.
var hurt := 0.0
var show_fps := false
## Seconds left of the controls panel. show_controls(s) sets it.
var help_t := HELP_START
## True while the full tactical map overlay is shown (toggled by M).
var full_map := false

var bars := HudBars.new()
var map := HudMinimap.new()
var goals := HudObjectives.new()
var meters := HudMeters.new()
var timers := HudTimers.new()
var allies := HudAllies.new()
var strips := HudStrips.new()
var marks := HudMarks.new()
var boss_bar := HudBoss.new()
var notes := HudNotices.new()
var lesson := HudTutorial.new()

var _t := 0.0
var _dead_t := 0.0
var _lost := false
var _ko_shown := 0.0
var _prev_kos := 0
var _ko_punch := 0.0
var _chain_prev := 0
var _chain_punch := 0.0
var _chain_fade := 0.0
var _chain_keep := 0
var _fed := false
var _dlg_y := -1.0
var _player_id := 0
var _mount_prompt := ""
var _vig: ColorRect = null
var _vig_mat: ShaderMaterial = null
var _splat := PackedVector3Array()

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vig = ColorRect.new()
	_vig.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_vig.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vig.show_behind_parent = true
	_vig_mat = ShaderMaterial.new()
	_vig_mat.shader = load("res://shaders/fx_hurt.gdshader")
	_vig.material = _vig_mat
	add_child(_vig)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	for i in 46:
		var a := rng.randf() * TAU
		var d := pow(rng.randf(), 0.6) * 1.0
		_splat.append(Vector3(cos(a) * d, sin(a) * d * 0.45, rng.randf_range(2.0, 15.0) * (1.4 - d)))

# ---------------------------------------------------------------- API for Battle

func setup(battle: Battle) -> void:
	_fed = false
	_lost = false
	_dead_t = 0.0
	full_map = false
	notes.clear()
	lesson.setup()
	help_t = HELP_START if (bool(Profile.setting("tutorial_hints")) and not lesson.finished) else 0.0
	_dlg_y = -1.0
	marks.clear()
	boss_bar.clear()
	goals.clear()
	meters.clear()
	timers.clear()
	allies.clear()
	strips.clear()
	bars.reset()
	if battle != null:
		_read_player(battle)
		kos = battle.kos
		_prev_kos = kos
		_ko_shown = float(kos)

## Small toast under the K.O. block. kind: info good warn bad loot.
func message(text: String, kind := "info", text_cn := "") -> void:
	notes.toast(text, kind, text_cn)

## Big banner in the middle of the top. kind: info good warn bad. "Defeat" starts the defeat screen.
func banner(title: String, sub := "", kind := "info", title_cn := "", sub_cn := "") -> void:
	if title == "Defeat" and kind == "bad":
		_lost = true
		return
	notes.banner(title, sub, kind, title_cn, sub_cn)

## Dialogue line. speaker: {"name", "name_cn", "hero": hero id or "", "team": 0|1}. time = seconds on screen after typing.
func say(speaker: Dictionary, text: String, time: float, text_cn := "") -> void:
	notes.say(speaker, text, time, text_cn)

## The player was hit by something at world_pos: hurt flash and a red arc at the screen edge toward the source.
func hurt_from(world_pos: Vector3) -> void:
	hurt = minf(1.0, maxf(hurt, 0.85))
	marks.add_hurt(world_pos)

## OPTIONAL: an attacker outside the view started a wind-up. A red arrow flashes toward world_pos for about a second.
func warn_at(world_pos: Vector3) -> void:
	marks.add_warn(world_pos)

## OPTIONAL: force one tutorial hint by id (move camera light heavy jump guard dodge lock musou), or one situational tip (bases morale officer).
func hint(id: String) -> void:
	lesson.force(id)

## Shows the controls panel for this many seconds (0 hides it).
func show_controls(seconds: float) -> void:
	help_t = maxf(0.0, seconds)

func toggle_full_map() -> void:
	full_map = not full_map
	queue_redraw()

func close_full_map() -> void:
	if full_map:
		full_map = false
		queue_redraw()

func _unhandled_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed or k.echo:
		return
	if k.keycode == HELP_KEY:
		show_controls(0.0 if help_t > 0.0 else HELP_START)
	elif k.keycode == MAP_KEY:
		toggle_full_map()
		if is_inside_tree() and get_viewport() != null:
			get_viewport().set_input_as_handled()
	elif full_map and k.keycode == KEY_ESCAPE:
		close_full_map()
		if is_inside_tree() and get_viewport() != null:
			get_viewport().set_input_as_handled()

## The hurt flash goes through the shader (hurt, pulse). The low health tint is drawn in code, at the screen edges only:
## low = 0..1 how low the health is, edge = alpha of the tint (at most 0.35).
func vignette() -> Dictionary:
	var low := pow(clampf((LOW_HP - hp) / LOW_HP, 0.0, 1.0), 0.7) if alive else 0.0
	var pulse := pow(0.5 + 0.5 * sin(_t * 7.0), 3.0)
	return {"hurt": hurt, "low": low, "pulse": pulse, "edge": EDGE_MAX * low * (0.5 + 0.5 * pulse)}

# ---------------------------------------------------------------- per frame

func feed(battle: Battle, dt: float) -> void:
	dt = clampf(dt, 0.0, 0.1)
	_t += dt
	help_t = maxf(0.0, help_t - dt)
	hurt = maxf(0.0, hurt - dt * 2.5)
	show_fps = bool(Profile.setting("show_fps"))
	if battle != null:
		_read_player(battle)
		_read_counts(battle)
	_tick_counts(dt)
	var cam := _camera()
	var yaw := _cam_yaw(cam)
	var pp := Vector2.ZERO
	var pf: Fighter = null
	if battle != null and is_instance_valid(battle.player):
		pf = battle.player
		pp = Vector2(pf.global_position.x, pf.global_position.z)
	var hs := _hud_state(battle)
	var first := not _fed
	_fed = true
	bars.tick(dt, hp, gauge, alive)
	if pf != null:
		bars.set_statuses(pf.statuses)
	goals.tick(dt, hs, pp, first)
	meters.tick(dt, hs, pp)
	timers.tick(dt, hs)
	allies.tick(dt, hs)
	strips.tick(dt, hs, battle)
	notes.tick(dt)
	marks.tick(dt)
	var tips_on := bool(Profile.setting("tutorial_hints"))
	if battle != null:
		map.gather(battle, hs, yaw, pp, dt)
		boss_bar.tick(dt, battle, pf)
		lesson.tick(dt, battle, yaw, tips_on, help_t > 0.0)
		lesson.tick_tips(dt, battle, hs, tips_on)
	var s := safe_rect()
	var dlg := _boss_top(s) - 2.0 + 100.0 * boss_bar.shown()
	if notes.banner_now.size() > 0:
		dlg = maxf(dlg, s.position.y + 262.0)
	_dlg_y = dlg if _dlg_y < 0.0 else lerpf(_dlg_y, dlg, 1.0 - exp(-9.0 * dt))
	if battle != null:
		marks.avoid = _avoid_rects(s)
		marks.gather(battle, cam, size, yaw, _t)
	if _vig != null:
		_vig.visible = hurt > 0.004
		_vig_mat.set_shader_parameter("hurt", hurt)
		_vig_mat.set_shader_parameter("low", 0.0)
		_vig_mat.set_shader_parameter("pulse", vignette()["pulse"])
	queue_redraw()

## Top of the boss bar: under the morale bar and the strips (alarm eye, duel title).
func _boss_top(s: Rect2) -> float:
	return s.position.y + 52.0 + strips.height()

## Screen rects that officer plates keep away from. They start at the top edge of the screen, so that a plate never jumps over them:
## the morale bar with the strips, the boss bar and the dialogue panel (the last two only while they show).
func _avoid_rects(s: Rect2) -> Array[Rect2]:
	var out: Array[Rect2] = []
	var cx := size.x * 0.5
	var top := _boss_top(s)
	var h := s.position.y + 30.0 + strips.height()
	if boss_bar.shown() > 0.05:
		out.append(Rect2(cx - HudBoss.BAR_W * 0.5 - 76.0, 0.0, HudBoss.BAR_W + 152.0, top + 96.0))
	if notes.line_now.size() > 0:
		out.append(Rect2(cx - HudNotices.DIALOG_W * 0.5 - 8.0, 0.0, HudNotices.DIALOG_W + 16.0, _dlg_y + HudNotices.DIALOG_H + 8.0))
	out.append(Rect2(cx - HudMeters.MORALE_W * 0.5 - 70.0, 0.0, HudMeters.MORALE_W + 140.0, h))
	return out

func _camera() -> Camera3D:
	if not is_inside_tree():
		return null
	var vp := get_viewport()
	if vp == null:
		return null
	return vp.get_camera_3d()

## Yaw of the camera (rotation around +Y). The camera looks along (-sin yaw, -cos yaw) on the ground.
func _cam_yaw(cam: Camera3D) -> float:
	if cam == null:
		return 0.0
	var rot: Variant = cam.get("global_rotation")
	if rot is Vector3:
		return float((rot as Vector3).y)
	return 0.0

func _hud_state(battle: Battle) -> Dictionary:
	if battle == null or battle.director == null:
		return {}
	if not battle.director.has_method("hud_state"):
		return {}
	var s: Variant = battle.director.call("hud_state")
	return s if s is Dictionary else {}

func _read_player(battle: Battle) -> void:
	var p: Fighter = battle.player
	if not is_instance_valid(p):
		alive = true
		hp = 1.0
		gauge = 0.0
		return
	var pid := p.get_instance_id()
	if pid != _player_id:
		_player_id = pid
		bars.set_hero(p.data, int(battle.cfg.get("level", 1)))
	alive = p.alive()
	hp = clampf(p.hp / maxf(p.hp_max, 1.0), 0.0, 1.0)
	gauge = clampf(p.gauge / 100.0, 0.0, 1.0)
	_mount_prompt = ""
	if p.alive() and p.mount_horse != null:
		var mk := _key("mount")
		if mk == "":
			mk = "C"
		if p.mounted:
			if p._mount_hint_t > 0.0:
				_mount_prompt = "[%s] Dismount 下馬" % mk if UiText.want_cn() else "[%s] Dismount" % mk
		elif p.pos2().distance_to(p.mount_horse.pos2()) <= Horse.MOUNT_DIST + 0.6:
			_mount_prompt = "[%s] Mount 上馬" % mk if UiText.want_cn() else "[%s] Mount" % mk

func _read_counts(battle: Battle) -> void:
	kos = battle.kos
	chain = battle.chain
	chain_t = battle.chain_t

func _tick_counts(dt: float) -> void:
	if kos != _prev_kos:
		if kos > _prev_kos:
			_ko_punch = 1.0
			if floori(kos / 100.0) > floori(_prev_kos / 100.0):
				var n := floori(kos / 100.0) * 100
				notes.milestone(n)
				milestone.emit(n)
		else:
			_ko_shown = kos
		_prev_kos = kos
	_ko_shown = move_toward(_ko_shown, kos, dt * maxf(40.0, (kos - _ko_shown) * 8.0))
	_ko_punch = maxf(0.0, _ko_punch - dt * 3.2)
	if chain > _chain_prev:
		_chain_punch = 1.0
	_chain_prev = chain
	_chain_punch = maxf(0.0, _chain_punch - dt * 5.5)
	if chain > 1 and chain_t > 0.0:
		_chain_fade = minf(_chain_fade + dt * 8.0, 1.0)
		_chain_keep = chain
	else:
		_chain_fade = maxf(0.0, _chain_fade - dt * 3.0)
	if alive and not _lost:
		_dead_t = 0.0
	else:
		_dead_t += dt

# ---------------------------------------------------------------- layout

## The area where the groups live: 56 px margins; on windows wider than 2200 px the groups stay in a 2200 px wide center region.
func safe_rect() -> Rect2:
	var w := size.x
	var region := minf(w, REGION_W)
	var x0 := (w - region) * 0.5 + MARGIN
	return Rect2(x0, MARGIN, region - MARGIN * 2.0, size.y - MARGIN * 2.0)

# ---------------------------------------------------------------- main draw

func _draw() -> void:
	var z := size
	var s := safe_rect()
	var cx := z.x * 0.5
	_draw_edge(z)
	marks.draw(self, z, _t)
	var icons_end := bars.draw(self, Vector2(s.position.x, s.end.y), _key("musou"), allies.carry_shift())
	allies.draw_carry(self, s.position.x + HudBars.BX_OFF - 6.0, s.end.y - 50.0, _t)
	allies.draw_buffs(self, icons_end + (10.0 if bars.icons.size() > 0 else 0.0), s.end.y - 22.0, _t, cx - 150.0)
	var mc := Vector2(s.position.x + MAP_R + 12.0, s.position.y + MAP_R + 12.0)
	map.draw(self, mc, MAP_R, _t)
	map.draw_wind(self, mc + Vector2(cos(0.52), sin(0.52)) * (MAP_R + 50.0), _t)
	var ty := goals.draw(self, s.position.x, s.position.y + MAP_R * 2.0 + 46.0, LEFT_W, _t)
	if timers.active():
		ty = timers.draw(self, s.position.x, ty + 18.0, LEFT_W, _t) - 4.0
	lesson.draw_hint(self, s.position.x, ty + 26.0, LEFT_W, _t)
	lesson.draw_tip(self, s.position.x, ty + 26.0, _t, s.end.y - 184.0)
	_draw_kos(s)
	_draw_chain(s)
	if _mount_prompt != "":
		var mx := cx
		var my := s.end.y - 78.0
		var mw := UiStyle.text_w("ui_bold", _mount_prompt, 22) + 42.0
		HudDraw.soft_panel(self, Rect2(mx - mw * 0.5, my - 22.0, mw, 38.0), 0.72)
		UiStyle.text(self, "ui_bold", Vector2(mx, my + 4.0), _mount_prompt, 22, UiStyle.GOLD, UiStyle.HALIGN_CENTER, mw - 12.0, 3)
	notes.draw_toasts(self, s.end.x, s.position.y + 276.0)
	meters.draw_morale(self, cx, s.position.y, _t)
	allies.draw_reserve(self, cx - HudMeters.MORALE_W * 0.5 - 88.0, s.position.y + 11.0, _t)
	strips.draw(self, cx, s.position.y + 30.0, _t)
	boss_bar.draw(self, cx, _boss_top(s), _t)
	meters.draw_capture(self, cx, s.end.y - 52.0, _t)
	notes.draw_dialogue(self, cx, _dlg_y, _t)
	lesson.draw_controls(self, s)
	lesson.draw_tag(self, s)
	notes.draw_banner(self, z, _t)
	if full_map:
		map.draw_full(self, z, _t)
	if show_fps:
		UiStyle.text(self, "ui", Vector2(20, 30), "%d FPS" % int(Engine.get_frames_per_second()), 18, Color(0.85, 0.85, 0.85, 0.55))
	if not alive or _lost:
		_draw_defeat(z)

## Red tint on the four screen edges while the health is low (a pulse, never over the middle of the picture).
func _draw_edge(z: Vector2) -> void:
	var a := float(vignette()["edge"])
	if a <= 0.004:
		return
	var d := minf(z.x, z.y) * 0.2
	var c0 := Color(0.8, 0.04, 0.02, a)
	var c1 := Color(0.8, 0.04, 0.02, 0.0)
	draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(z.x, 0), Vector2(z.x, d), Vector2(0, d)]), PackedColorArray([c0, c0, c1, c1]))
	draw_polygon(PackedVector2Array([Vector2(0, z.y - d), Vector2(z.x, z.y - d), Vector2(z.x, z.y), Vector2(0, z.y)]), PackedColorArray([c1, c1, c0, c0]))
	draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(d, 0), Vector2(d, z.y), Vector2(0, z.y)]), PackedColorArray([c0, c1, c1, c0]))
	draw_polygon(PackedVector2Array([Vector2(z.x - d, 0), Vector2(z.x, 0), Vector2(z.x, z.y), Vector2(z.x - d, z.y)]), PackedColorArray([c1, c0, c0, c1]))

func _key(action: String) -> String:
	var p := Controls.prompt(action)
	var list := HudDraw.cap_list(p)
	return String(list[0]) if list.size() > 0 else "L"

# ---------------------------------------------------------------- K.O. counter and chain

func _draw_kos(s: Rect2) -> void:
	var xr := s.end.x - 134.0
	var yb := s.position.y + 78.0
	var sc := 1.0 + _ko_punch * _ko_punch * 0.42
	var pivot := Vector2(xr - 60.0, yb - 36.0)
	draw_set_transform(pivot, 0.0, Vector2(sc, sc))
	var num := str(int(round(_ko_shown)))
	var col := PAPER.lerp(Color(1, 1, 1), _ko_punch)
	UiStyle.text(self, "serif", Vector2(xr, yb) - pivot, num, 108, col, UiStyle.HALIGN_RIGHT, 300.0, 9, 4, Color(0.42, 0.24, 0.08))
	if _ko_punch > 0.25:
		UiStyle.text(self, "serif", Vector2(xr, yb) - pivot, num, 108, Color(1, 0.9, 0.6, (_ko_punch - 0.25) * 0.5), UiStyle.HALIGN_RIGHT, 300.0)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	UiStyle.text(self, "serif", Vector2(xr + 22.0, yb - 6.0), "K.O.", 46, Color(1.0, 0.5, 0.28), UiStyle.HALIGN_LEFT, 120.0, 7, 2, Color(0.35, 0.1, 0.04))
	var uy := yb + 16.0
	var x1 := s.end.x - 4.0
	draw_polygon(PackedVector2Array([Vector2(x1 - 476.0, uy), Vector2(x1 - 8.0, uy - 3.0), Vector2(x1, uy + 1.0), Vector2(x1 - 476.0, uy + 3.0)]),
		PackedColorArray([Color(0.9, 0.55, 0.2, 0.0), Color(0.96, 0.62, 0.28, 0.9), Color(0.96, 0.62, 0.28, 0.9), Color(0.9, 0.55, 0.2, 0.0)]))
	UiStyle.diamond(self, Vector2(x1 - 4.0, uy), 4.5, GOLD)

func _chain_col(n: int) -> Color:
	if n < 10:
		return Color(0.95, 0.95, 0.92)
	if n < 30:
		return Color(1.0, 0.9, 0.5)
	if n < 60:
		return Color(1.0, 0.68, 0.22)
	if n < 100:
		return Color(1.0, 0.45, 0.16)
	return Color(1.0, 0.28, 0.14)

func _draw_chain(s: Rect2) -> void:
	if _chain_fade <= 0.01:
		return
	var n := _chain_keep
	var a := _chain_fade * clampf(chain_t / 0.5, 0.0, 1.0) if chain_t > 0.0 else _chain_fade
	var col := _chain_col(n)
	col.a = a
	var xr := s.end.x - 134.0
	var y := s.position.y + 192.0
	var sc := 1.0 + _chain_punch * 0.4
	var pivot := Vector2(xr - 40.0, y - 26.0)
	draw_set_transform(pivot, 0.0, Vector2(sc, sc))
	UiStyle.text(self, "serif", Vector2(xr, y) - pivot, str(n), 78, col, UiStyle.HALIGN_RIGHT, 260.0, 7, 3, Color(0.3, 0.14, 0.05, a))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	UiStyle.text(self, "serif", Vector2(xr + 22.0, y - 4.0), "HITS", 32, Color(0.72, 0.88, 1.0, a), UiStyle.HALIGN_LEFT, 110.0, 5, 1, Color(0.06, 0.15, 0.3, a))
	var k := clampf(chain_t / CHAIN_TIME, 0.0, 1.0)
	var bw := 250.0
	var bx := xr + 100.0 - bw
	UiStyle.quad(self, bx, y + 14.0, bw, 5.0, 4.0, Color(0, 0, 0, 0.5 * a), Color(0, 0, 0, 0.5 * a))
	UiStyle.quad(self, bx, y + 14.0, bw * k, 5.0, 4.0, Color(col.r, col.g, col.b, a), Color(col.r * 0.6, col.g * 0.5, col.b * 0.4, a))
	var rank := chain_rank(n)
	if rank != "":
		UiStyle.text(self, "ui_bold", Vector2(xr + 100.0, y + 46.0), rank, 20, Color(col.r, col.g, col.b, a * 0.95), UiStyle.HALIGN_RIGHT, 200.0, 4)

## Rank word of a hit chain.
static func chain_rank(n: int) -> String:
	if n >= 200:
		return "MUSOU"
	if n >= 100:
		return "EXCELLENT"
	if n >= 60:
		return "GREAT"
	if n >= 30:
		return "GOOD"
	return ""

# ---------------------------------------------------------------- defeat

func _draw_defeat(z: Vector2) -> void:
	var cjk := UiStyle.has_cjk()
	var a := smoothstep(0.0, 1.5, _dead_t)
	draw_rect(Rect2(Vector2.ZERO, z), Color(0.02, 0.0, 0.0, 0.62 * a))
	var bh := z.y * 0.14 * a
	draw_rect(Rect2(0, 0, z.x, bh), Color(0, 0, 0, 0.85))
	draw_rect(Rect2(0, z.y - bh, z.x, bh), Color(0, 0, 0, 0.85))
	var ta := smoothstep(0.5, 1.6, _dead_t)
	var cx := z.x * 0.5
	var cy := z.y * 0.46
	var sc := lerpf(1.25, 1.0, 1.0 - pow(1.0 - ta, 3.0))
	for p in _splat:
		var r: float = p.z * (0.5 + ta * 0.5)
		draw_circle(Vector2(cx + p.x * z.x * 0.2, cy - 40.0 + p.y * z.y * 0.4), r, Color(0.04, 0.0, 0.0, 0.55 * ta))
	draw_set_transform(Vector2(cx, cy), 0.0, Vector2(sc, sc))
	UiStyle.text(self, "title" if cjk else "serif", Vector2(0, 70.0), "敗北" if cjk else "DEFEAT", 230 if cjk else 130, Color(0.8, 0.1, 0.07, ta), UiStyle.HALIGN_CENTER, 900.0, 14, 6, Color(0.2, 0.02, 0.01, ta))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
	if cjk:
		UiStyle.text(self, "serif", Vector2(cx, cy + 160.0), "D  E  F  E  A  T", 44, Color(0.92, 0.86, 0.76, ta), UiStyle.HALIGN_CENTER, 700.0, 6)
	for sgn in [-1.0, 1.0]:
		var ly: float = cy + 184.0 if sgn > 0.0 else cy - 110.0
		UiStyle.rule(self, cx - 360.0, cx + 360.0, ly, Color(0.95, 0.7, 0.35, ta * 0.8), 1.8)
	var sa := smoothstep(1.2, 2.0, _dead_t)
	UiStyle.text(self, "serif", Vector2(cx, cy + 248.0), "%d  K.O." % kos, 54, Color(PAPER.r, PAPER.g, PAPER.b, sa), UiStyle.HALIGN_CENTER, 700.0, 7, 3, Color(0.35, 0.2, 0.06, sa))
