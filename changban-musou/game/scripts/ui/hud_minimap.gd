class_name HudMinimap
extends RefCounted
## Round minimap at the top left and full tactical map overlay (toggled with M).
## The round minimap rotates with the camera so up is forward. The full map is north-up and fits the whole battlefield.
## Terrain is baked once per battle (or when a gate/wall changes) from NavMap.occ plus campaign roads, bridges/ways, and walls.

const RANGE_M := 80.0
const RIM_K := 0.93
const CONE_HALF := 0.7
const MAX_DOTS := 240
const MAX_FULL_DOTS := 600
const DOT_EVERY := 0.12
const MAX_FIRES := 48
const NAV_OBS := 1
const NAV_WAT := 2
const NAV_SLOW := 4

## Marks of this frame in map space (round minimap): {"p": Vector2 (meters), ...}
var bases: Array[Dictionary] = []
var objs: Array[Dictionary] = []
## Fire nodes: {"p": Vector2 (meters, map space), "r": radius m, "state": idle|burning|burnt|cut}
var fires: Array[Dictionary] = []
## Wind (world x, z): direction times speed. ZERO hides the compass.
var wind := Vector2.ZERO
var enemies: Array[Dictionary] = []
var allies: Array[Dictionary] = []
var has_horse := false
var horse_p := Vector2.ZERO
var horse_world := Vector2.ZERO
var dots_ally := PackedVector2Array()
var dots_enemy := PackedVector2Array()
var yaw := 0.0
var player_dir := 0.0
var player_yaw := 0.0
var player_world := Vector2.ZERO
var has_bounds := false
var world_bounds := Rect2(-120.0, -100.0, 240.0, 200.0)
var corners := PackedVector2Array()

## Full map data in world space (x, z).
var map_title := ""
var map_title_cn := ""
var full_bases: Array[Dictionary] = []
var full_objs: Array[Dictionary] = []
var full_fires: Array[Dictionary] = []
var full_allies: Array[Dictionary] = []
var full_enemies: Array[Dictionary] = []
var full_dots_ally := PackedVector2Array()
var full_dots_enemy := PackedVector2Array()

var _dot_t := 99.0
var _flame := PackedVector2Array()
var _flame_core := PackedVector2Array()
var _map_tex: ImageTexture = null
var _map_key := ""
var _map_bg := Color(0.26, 0.24, 0.18)

func _init() -> void:
	_flame = PackedVector2Array([Vector2(0.05, -1.05), Vector2(0.45, -0.4), Vector2(0.68, 0.1), Vector2(0.55, 0.62), Vector2(0.22, 0.98), Vector2(-0.22, 0.98),
		Vector2(-0.55, 0.62), Vector2(-0.68, 0.12), Vector2(-0.4, -0.15), Vector2(-0.3, -0.55), Vector2(-0.12, -0.28)])
	_flame_core = PackedVector2Array([Vector2(0.0, -0.1), Vector2(0.34, 0.42), Vector2(0.2, 0.84), Vector2(-0.2, 0.84), Vector2(-0.34, 0.42)])

## World offset (x, z) from the player to map space: rotated by the camera yaw, so that the camera looks up.
## The camera looks along (-sin yaw, -cos yaw) on the ground. At yaw 0, north (-z) is up and east (+x) is right.
static func to_map(d: Vector2, cam_yaw: float) -> Vector2:
	return d.rotated(cam_yaw)

## p (meters in map space) pulled inside the rim. Returns {"p": Vector2, "out": bool, "ang": float (0 = up, clockwise)}.
static func rim_clamp(p: Vector2, range_m: float) -> Dictionary:
	var m := p.length()
	var lim := range_m * RIM_K
	if m <= lim:
		return {"p": p, "out": false, "ang": atan2(p.x, -p.y)}
	return {"p": p / m * lim, "out": true, "ang": atan2(p.x, -p.y)}

## Convex clip (Sutherland-Hodgman) of a polygon by a convex polygon with counter clockwise (screen: clockwise y down) order given as `clip`.
static func clip_poly(poly: PackedVector2Array, clip: PackedVector2Array) -> PackedVector2Array:
	var out := poly
	var n := clip.size()
	for i in n:
		var a := clip[i]
		var b := clip[(i + 1) % n]
		var inp := out
		out = PackedVector2Array()
		if inp.size() == 0:
			break
		var prev := inp[inp.size() - 1]
		for cur in inp:
			var cin := _side(a, b, cur) >= 0.0
			var pin := _side(a, b, prev) >= 0.0
			if cin:
				if not pin:
					out.append(_cross(prev, cur, a, b))
				out.append(cur)
			elif pin:
				out.append(_cross(prev, cur, a, b))
			prev = cur
	return out

static func _side(a: Vector2, b: Vector2, p: Vector2) -> float:
	return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)

static func _cross(p: Vector2, q: Vector2, a: Vector2, b: Vector2) -> Vector2:
	var sp := _side(a, b, p)
	var sq := _side(a, b, q)
	var den := sp - sq
	if absf(den) < 0.000001:
		return q
	return p + (q - p) * (sp / den)

## The part of segment a-b that lies inside the circle (center 0). Empty when there is none.
static func clip_segment(a: Vector2, b: Vector2, r: float) -> PackedVector2Array:
	var d := b - a
	var qa := d.dot(d)
	var out := PackedVector2Array()
	if qa < 0.000001:
		return out
	var qb := 2.0 * a.dot(d)
	var qc := a.dot(a) - r * r
	var disc := qb * qb - 4.0 * qa * qc
	if disc <= 0.0:
		return out
	var sq := sqrt(disc)
	var t0 := maxf(0.0, (-qb - sq) / (2.0 * qa))
	var t1 := minf(1.0, (-qb + sq) / (2.0 * qa))
	if t1 <= t0:
		return out
	out.append(a + d * t0)
	out.append(a + d * t1)
	return out

## Reads the battle: bases and objectives from the director state, officers, soldiers, map bounds, and baked terrain texture.
func gather(battle: Object, hs: Dictionary, cam_yaw: float, pp: Vector2, dt: float) -> void:
	yaw = cam_yaw
	player_world = pp
	bases = []
	full_bases = []
	objs = []
	full_objs = []
	enemies = []
	allies = []
	full_enemies = []
	full_allies = []
	if battle == null:
		return
	var camp_v: Variant = battle.get("campaign")
	if camp_v is Dictionary:
		var cd := camp_v as Dictionary
		map_title = String(cd.get("title", ""))
		map_title_cn = String(cd.get("title_cn", ""))
	var bl: Array = hs.get("bases", [])
	for b in bl:
		var bd: Dictionary = b
		var pos: Variant = bd.get("pos")
		if pos is Vector2:
			var wp := pos as Vector2
			var own := String(bd.get("owner", "neutral"))
			var rad := float(bd.get("radius", 8.0))
			var cap := float(bd.get("capture", 0.0))
			var cont := bool(bd.get("contested", false))
			var att := bool(bd.get("attacked", false))
			bases.append({"p": to_map(wp - pp, yaw), "owner": own, "r": rad, "capture": cap, "contested": cont, "attacked": att})
			full_bases.append({"wp": wp, "owner": own, "r": rad, "capture": cap, "contested": cont, "attacked": att,
				"name": String(bd.get("name", "")), "name_cn": String(bd.get("name_cn", ""))})
	var ol: Array = hs.get("objectives", [])
	for o in ol:
		var od: Dictionary = o
		var opos: Variant = od.get("pos")
		if opos is Vector2 and not bool(od.get("done", false)) and not bool(od.get("failed", false)):
			var wp := opos as Vector2
			var main := bool(od.get("main", false))
			var hint := maxf(0.0, HudDraw.num(od.get("hint_radius"), 0.0))
			objs.append({"p": to_map(wp - pp, yaw), "main": main, "hint": hint})
			full_objs.append({"wp": wp, "main": main, "hint": hint,
				"text": String(od.get("text", "")), "text_cn": String(od.get("text_cn", ""))})
	_read_fires(hs, pp)
	var wv: Variant = hs.get("wind")
	wind = wv if wv is Vector2 else Vector2.ZERO
	var pf_v: Variant = battle.get("player")
	var pf: Fighter = pf_v as Fighter if (pf_v != null and is_instance_valid(pf_v)) else null
	var team := 0
	has_horse = false
	if pf != null:
		team = pf.team
		player_yaw = pf.yaw
		player_dir = _arc_angle(Vector2(sin(pf.yaw), cos(pf.yaw)).rotated(yaw))
		if pf.mount_horse != null and not pf.mounted:
			has_horse = true
			horse_world = pf.mount_horse.pos2()
			horse_p = to_map(horse_world - pp, yaw)
	var flist: Variant = battle.get("fighters")
	if flist is Array:
		for fv in (flist as Array):
			if fv == null or not is_instance_valid(fv):
				continue
			var f := fv as Fighter
			if f == null or f == pf or f.officer_id == "" or not f.alive():
				continue
			var wp := Vector2(f.global_position.x, f.global_position.z) if f.is_inside_tree() else f.pos2()
			var rel := to_map(wp - pp, yaw)
			var nm_cn := String(f.data.get("name_cn", ""))
			if f.team == team:
				allies.append({"p": rel})
				full_allies.append({"wp": wp, "name": f.display_name, "name_cn": nm_cn})
			else:
				enemies.append({"p": rel, "boss": f.boss})
				full_enemies.append({"wp": wp, "boss": f.boss, "name": f.display_name, "name_cn": nm_cn})
	_read_bounds(battle, pp)
	_ensure_map_tex(battle)
	_dot_t += dt
	if _dot_t >= DOT_EVERY:
		_dot_t = 0.0
		_read_soldiers(battle, pp, team)

func _read_fires(hs: Dictionary, pp: Vector2) -> void:
	fires = []
	full_fires = []
	var fl: Variant = hs.get("fire_nodes")
	if not (fl is Array):
		return
	for n in (fl as Array):
		if not (n is Dictionary) or fires.size() >= MAX_FIRES:
			continue
		var nd: Dictionary = n
		var pos: Variant = nd.get("pos")
		if pos is Vector2:
			var wp := pos as Vector2
			var rad := HudDraw.num(nd.get("radius"), 8.0)
			var st := String(nd.get("state", "idle"))
			fires.append({"p": to_map(wp - pp, yaw), "r": rad, "state": st})
			full_fires.append({"wp": wp, "r": rad, "state": st})

static func _arc_angle(v: Vector2) -> float:
	return atan2(v.x, -v.y)

func _read_bounds(battle: Object, pp: Vector2) -> void:
	has_bounds = false
	var nav_v: Variant = battle.get("nav")
	if nav_v == null:
		return
	var nav := nav_v as Object
	var b: Variant = nav.get("bounds")
	if b is Rect2:
		var r: Rect2 = b
		if r.size.x > 1.0 and r.size.y > 1.0:
			has_bounds = true
			world_bounds = r
			corners = PackedVector2Array([to_map(r.position - pp, yaw), to_map(Vector2(r.end.x, r.position.y) - pp, yaw),
				to_map(r.end - pp, yaw), to_map(Vector2(r.position.x, r.end.y) - pp, yaw)])

func _read_soldiers(battle: Object, pp: Vector2, team: int) -> void:
	dots_ally = PackedVector2Array()
	dots_enemy = PackedVector2Array()
	full_dots_ally = PackedVector2Array()
	full_dots_enemy = PackedVector2Array()
	var sim_v: Variant = battle.get("sim")
	if sim_v == null or not (sim_v as Object).has_method("positions"):
		return
	var sim := sim_v as Object
	for tm in [team, 1 - team]:
		var pts: Variant = sim.call("positions", tm)
		if not (pts is PackedVector2Array):
			continue
		for p in (pts as PackedVector2Array):
			if tm == team:
				if full_dots_ally.size() < MAX_FULL_DOTS:
					full_dots_ally.append(p)
			elif full_dots_enemy.size() < MAX_FULL_DOTS:
				full_dots_enemy.append(p)
			var m := to_map(p - pp, yaw)
			if m.length_squared() > RANGE_M * RANGE_M * 0.9:
				continue
			if tm == team:
				if dots_ally.size() < MAX_DOTS:
					dots_ally.append(m)
			elif dots_enemy.size() < MAX_DOTS:
				dots_enemy.append(m)

# ---------------------------------------------------------------- terrain texture baker

func _theme_palette(theme: String) -> Dictionary:
	match theme:
		"autumn_plateau", "canyon":
			return {"land": Color(0.36, 0.29, 0.20), "land_alt": Color(0.32, 0.26, 0.18), "grid": Color(0.45, 0.37, 0.26),
				"water": Color(0.15, 0.35, 0.50), "shallow": Color(0.22, 0.42, 0.50), "shore": Color(0.48, 0.42, 0.32),
				"obs": Color(0.17, 0.13, 0.11), "obs_rim": Color(0.24, 0.19, 0.15), "road": Color(0.58, 0.49, 0.34),
				"road_edge": Color(0.42, 0.35, 0.24), "bridge": Color(0.68, 0.52, 0.31), "wall": Color(0.74, 0.67, 0.56)}
		"fortress", "castle_town":
			return {"land": Color(0.31, 0.29, 0.25), "land_alt": Color(0.28, 0.26, 0.22), "grid": Color(0.41, 0.38, 0.33),
				"water": Color(0.14, 0.36, 0.52), "shallow": Color(0.22, 0.43, 0.52), "shore": Color(0.46, 0.43, 0.36),
				"obs": Color(0.15, 0.14, 0.13), "obs_rim": Color(0.23, 0.21, 0.19), "road": Color(0.56, 0.50, 0.39),
				"road_edge": Color(0.40, 0.35, 0.27), "bridge": Color(0.68, 0.52, 0.32), "wall": Color(0.78, 0.72, 0.62)}
		"river_night":
			return {"land": Color(0.22, 0.25, 0.26), "land_alt": Color(0.19, 0.22, 0.23), "grid": Color(0.30, 0.34, 0.35),
				"water": Color(0.13, 0.32, 0.48), "shallow": Color(0.18, 0.38, 0.52), "shore": Color(0.40, 0.40, 0.36),
				"obs": Color(0.12, 0.13, 0.14), "obs_rim": Color(0.20, 0.21, 0.22), "road": Color(0.48, 0.43, 0.34),
				"road_edge": Color(0.34, 0.30, 0.24), "bridge": Color(0.68, 0.52, 0.31), "wall": Color(0.66, 0.62, 0.54)}
		"snow":
			return {"land": Color(0.40, 0.43, 0.46), "land_alt": Color(0.36, 0.39, 0.42), "grid": Color(0.50, 0.53, 0.57),
				"water": Color(0.15, 0.36, 0.56), "shallow": Color(0.24, 0.44, 0.60), "shore": Color(0.54, 0.58, 0.62),
				"obs": Color(0.20, 0.22, 0.26), "obs_rim": Color(0.28, 0.31, 0.35), "road": Color(0.58, 0.53, 0.45),
				"road_edge": Color(0.44, 0.40, 0.34), "bridge": Color(0.68, 0.52, 0.34), "wall": Color(0.76, 0.75, 0.72)}
		"mountain", "forest_fire":
			return {"land": Color(0.26, 0.31, 0.21), "land_alt": Color(0.23, 0.27, 0.18), "grid": Color(0.35, 0.40, 0.29),
				"water": Color(0.14, 0.35, 0.50), "shallow": Color(0.21, 0.42, 0.50), "shore": Color(0.44, 0.42, 0.32),
				"obs": Color(0.14, 0.16, 0.11), "obs_rim": Color(0.21, 0.23, 0.16), "road": Color(0.55, 0.47, 0.33),
				"road_edge": Color(0.38, 0.33, 0.23), "bridge": Color(0.66, 0.50, 0.30), "wall": Color(0.74, 0.68, 0.56)}
		_:
			return {"land": Color(0.29, 0.32, 0.21), "land_alt": Color(0.26, 0.29, 0.19), "grid": Color(0.38, 0.41, 0.29),
				"water": Color(0.14, 0.36, 0.52), "shallow": Color(0.22, 0.43, 0.50), "shore": Color(0.48, 0.44, 0.32),
				"obs": Color(0.16, 0.14, 0.11), "obs_rim": Color(0.23, 0.20, 0.16), "road": Color(0.56, 0.48, 0.34),
				"road_edge": Color(0.40, 0.34, 0.24), "bridge": Color(0.68, 0.52, 0.32), "wall": Color(0.76, 0.69, 0.57)}

func _ensure_map_tex(battle: Object) -> void:
	if not has_bounds:
		return
	var nav_v: Variant = battle.get("nav")
	if nav_v == null:
		return
	var nav := nav_v as Object
	var occ_v: Variant = nav.get("occ")
	if not (occ_v is PackedByteArray):
		return
	var occ := occ_v as PackedByteArray
	if occ.is_empty():
		return
	var fw := int(nav.get("_fw"))
	var fh := int(nav.get("_fh"))
	if fw <= 0 or fh <= 0 or occ.size() < fw * fh:
		return
	var camp_v: Variant = battle.get("campaign")
	var camp: Dictionary = camp_v as Dictionary if camp_v is Dictionary else {}
	var cid := String(camp.get("id", ""))
	var ver := int(nav.get("version"))
	var key := "%s|%d|%d|%d" % [cid, ver, fw, fh]
	if key == _map_key and _map_tex != null:
		return
	_map_key = key
	var map_d: Dictionary = camp.get("map", {}) if camp.get("map") is Dictionary else {}
	var pal := _theme_palette(String(map_d.get("theme", "plains")))
	_map_bg = pal["land"] as Color
	var c_land: Color = pal["land"]
	var c_alt: Color = pal["land_alt"]
	var c_grid: Color = pal["grid"]
	var c_water: Color = pal["water"]
	var c_shallow: Color = pal["shallow"]
	var c_shore: Color = pal["shore"]
	var c_obs: Color = pal["obs"]
	var c_obs_rim: Color = pal["obs_rim"]
	var c_road: Color = pal["road"]
	var c_road_e: Color = pal["road_edge"]
	var c_bridge: Color = pal["bridge"]
	var c_wall: Color = pal["wall"]

	var img := Image.create(fw, fh, false, Image.FORMAT_RGBA8)
	var bpos := world_bounds.position
	var bsize := world_bounds.size
	for y in fh:
		var wz := bpos.y + (float(y) + 0.5) / float(fh) * bsize.y
		var gz := posmod(int(floorf(wz / 25.0)), 2)
		var gline_z := absf(fposmod(wz + 1250.0, 25.0)) < 0.7
		var row := y * fw
		for x in fw:
			var f := occ[row + x]
			var wx := bpos.x + (float(x) + 0.5) / float(fw) * bsize.x
			var col: Color
			if (f & NAV_WAT) != 0:
				var near_land := false
				if x > 0 and (occ[row + x - 1] & NAV_WAT) == 0:
					near_land = true
				elif x + 1 < fw and (occ[row + x + 1] & NAV_WAT) == 0:
					near_land = true
				elif y > 0 and (occ[row - fw + x] & NAV_WAT) == 0:
					near_land = true
				elif y + 1 < fh and (occ[row + fw + x] & NAV_WAT) == 0:
					near_land = true
				col = c_shore if near_land else (c_shallow if (f & NAV_SLOW) != 0 else c_water)
			elif (f & NAV_OBS) != 0:
				var near_free := false
				if x > 0 and occ[row + x - 1] == 0:
					near_free = true
				elif x + 1 < fw and occ[row + x + 1] == 0:
					near_free = true
				elif y > 0 and occ[row - fw + x] == 0:
					near_free = true
				elif y + 1 < fh and occ[row + fw + x] == 0:
					near_free = true
				col = c_obs_rim if near_free else c_obs
			else:
				var gx := posmod(int(floorf(wx / 25.0)), 2)
				col = c_alt if ((gx + gz) & 1) == 1 else c_land
				if gline_z or absf(fposmod(wx + 1250.0, 25.0)) < 0.7:
					col = c_grid
			img.set_pixel(x, y, col)

	# Roads: draw darker border then warm sandstone center line
	for rv in map_d.get("roads", []):
		if not (rv is Dictionary):
			continue
		var rd := rv as Dictionary
		var pts := _path_pts(rd.get("path", []))
		if pts.size() < 2:
			continue
		var rw := maxf(2.0, float(rd.get("width", 5.0)) * 0.85)
		for i in pts.size() - 1:
			_img_line(img, _w2px(pts[i], fw, fh), _w2px(pts[i + 1], fw, fh), rw * 0.5 + 0.9, c_road_e)
		for i in pts.size() - 1:
			_img_line(img, _w2px(pts[i], fw, fh), _w2px(pts[i + 1], fw, fh), rw * 0.5, c_road)

	# Water crossings (bridges, piers, Red Cliffs fleet decks/links)
	for wv in map_d.get("water", []):
		if not (wv is Dictionary):
			continue
		for wyv in (wv as Dictionary).get("ways", []):
			if wyv is Array and (wyv as Array).size() >= 5:
				var wa := wyv as Array
				var p0 := Vector2(float(wa[0]), float(wa[1]))
				var p1 := Vector2(float(wa[2]), float(wa[3]))
				var hw := maxf(1.5, float(wa[4]))
				_img_line(img, _w2px(p0, fw, fh), _w2px(p1, fw, fh), hw + 0.7, Color(0.24, 0.16, 0.08))
				_img_line(img, _w2px(p0, fw, fh), _w2px(p1, fw, fh), hw, c_bridge)

	# Landmark bridges / piers / boat_bridge if not already in water.ways
	for lv in map_d.get("landmarks", []):
		if not (lv is Dictionary):
			continue
		var ld := lv as Dictionary
		var lt := String(ld.get("type", ""))
		if lt == "boat_bridge":
			var prm: Dictionary = ld.get("params", {}) if ld.get("params") is Dictionary else {}
			var fr: Variant = prm.get("from")
			var to: Variant = prm.get("to")
			if fr is Array and to is Array and (fr as Array).size() >= 2 and (to as Array).size() >= 2:
				var p0 := Vector2(float(fr[0]), float(fr[1]))
				var p1 := Vector2(float(to[0]), float(to[1]))
				_img_line(img, _w2px(p0, fw, fh), _w2px(p1, fw, fh), 3.0, Color(0.24, 0.16, 0.08))
				_img_line(img, _w2px(p0, fw, fh), _w2px(p1, fw, fh), 2.3, c_bridge)
		elif lt == "pier":
			var prm2: Dictionary = ld.get("params", {}) if ld.get("params") is Dictionary else {}
			var pv: Variant = ld.get("pos")
			if pv is Array and (pv as Array).size() >= 2:
				var p0 := Vector2(float(pv[0]), float(pv[1]))
				var yaw_r := deg_to_rad(float(ld.get("yaw", 0.0)))
				var ln := float(prm2.get("length", 10.0))
				var p1 := p0 + Vector2(sin(yaw_r), cos(yaw_r)) * ln
				_img_line(img, _w2px(p0, fw, fh), _w2px(p1, fw, fh), 2.4, c_bridge)

	# Walls (crisp stone lines; skip walls that start "down")
	for wlv in map_d.get("walls", []):
		if not (wlv is Dictionary):
			continue
		var wd := wlv as Dictionary
		if String(wd.get("start", "")) == "down":
			continue
		var pts := _path_pts(wd.get("path", []))
		if pts.size() < 2:
			continue
		var half_t := maxf(1.2, float(wd.get("thick", 2.0)) * 0.5)
		for i in pts.size() - 1:
			_img_line(img, _w2px(pts[i], fw, fh), _w2px(pts[i + 1], fw, fh), half_t + 0.6, Color(0.18, 0.15, 0.12))
		for i in pts.size() - 1:
			_img_line(img, _w2px(pts[i], fw, fh), _w2px(pts[i + 1], fw, fh), half_t, c_wall)

	_map_tex = ImageTexture.create_from_image(img)

func _path_pts(raw: Variant) -> Array[Vector2]:
	var out: Array[Vector2] = []
	if not (raw is Array):
		return out
	for pv in (raw as Array):
		if pv is Array and (pv as Array).size() >= 2:
			out.append(Vector2(float(pv[0]), float(pv[1])))
	return out

func _w2px(wp: Vector2, fw: int, fh: int) -> Vector2:
	var u := (wp.x - world_bounds.position.x) / maxf(world_bounds.size.x, 1.0)
	var v := (wp.y - world_bounds.position.y) / maxf(world_bounds.size.y, 1.0)
	return Vector2(u * float(fw), v * float(fh))

func _img_line(img: Image, a: Vector2, b: Vector2, radius: float, col: Color) -> void:
	var w := img.get_width()
	var h := img.get_height()
	var d := b - a
	var ln := d.length()
	var steps := maxi(1, int(ceilf(ln * 1.5)))
	var ir := int(ceilf(radius))
	var r2 := radius * radius
	for s in steps + 1:
		var t := float(s) / float(steps)
		var px := a.x + d.x * t
		var py := a.y + d.y * t
		var x0 := maxi(0, int(floorf(px)) - ir)
		var x1 := mini(w - 1, int(ceilf(px)) + ir)
		var y0 := maxi(0, int(floorf(py)) - ir)
		var y1 := mini(h - 1, int(ceilf(py)) + ir)
		for yy in range(y0, y1 + 1):
			var dy := float(yy) + 0.5 - py
			for xx in range(x0, x1 + 1):
				var dx := float(xx) + 0.5 - px
				if dx * dx + dy * dy <= r2:
					img.set_pixel(xx, yy, col)

# ---------------------------------------------------------------- round minimap drawing

## c = center, r = radius of the map disc (the frame is drawn outside r).
func draw(ci: CanvasItem, c: Vector2, r: float, t: float) -> void:
	var k := r / RANGE_M
	var ally_c := Profile.team_color(0)
	var enemy_c := Profile.team_color(1)
	ci.draw_circle(c + Vector2(4, 6), r + 12.0, Color(0, 0, 0, 0.42))
	ci.draw_circle(c, r + 1.0, Color(0.06, 0.05, 0.045, 0.94))
	ci.draw_circle(c, r * 0.97, Color(0.11, 0.10, 0.08, 0.92))
	var clip := PackedVector2Array()
	for i in 48:
		var a := TAU * i / 48.0
		clip.append(Vector2(cos(a), sin(a)) * (r - 1.5))
	if has_bounds:
		_draw_bounds(ci, c, k, r, clip)
	for ring_r in [0.5, 1.0]:
		ci.draw_arc(c, r * RIM_K * ring_r, 0.0, TAU, 48, Color(0.95, 0.85, 0.58, 0.18), 1.0, true)
	_draw_cone(ci, c, r)
	for p in dots_ally:
		ci.draw_circle(c + p * k, 2.1, UiStyle.with_a(ally_c, 0.78))
	for p in dots_enemy:
		ci.draw_circle(c + p * k, 2.1, UiStyle.with_a(enemy_c, 0.84))
	for fr in fires:
		_draw_fire_area(ci, c, k, fr, t)
	for o in objs:
		_draw_hint_ring(ci, c, k, r, o)
	_draw_fires(ci, c, k, t)
	for o in objs:
		_draw_objective(ci, c, k, r, o, t)
	for b in bases:
		_draw_base(ci, c, k, r, b, t)
	for a in allies:
		_draw_ally(ci, c, k, a, ally_c)
	for e in enemies:
		_draw_enemy(ci, c, k, r, e, enemy_c)
	if has_horse:
		var hi := rim_clamp(horse_p, RANGE_M)
		var hp: Vector2 = c + (hi["p"] as Vector2) * k
		if bool(hi["out"]):
			HudDraw.chevron(ci, hp, float(hi["ang"]), 5.5, Color(1.0, 0.88, 0.45))
		else:
			UiStyle.diamond(ci, hp, 7.2, Color(0, 0, 0, 0.9))
			UiStyle.diamond(ci, hp, 5.2, Color(1.0, 0.90, 0.46))
	_draw_player(ci, c, t)
	_draw_frame(ci, c, r)

func _draw_bounds(ci: CanvasItem, c: Vector2, k: float, r: float, clip: PackedVector2Array) -> void:
	var scaled := PackedVector2Array()
	for p in corners:
		scaled.append(p * k)
	var inside := clip_poly(scaled, clip)
	if inside.size() >= 3:
		var pts := PackedVector2Array()
		for p in inside:
			pts.append(c + p)
		if _map_tex != null:
			var uvs := PackedVector2Array()
			var bx := world_bounds.position.x
			var bz := world_bounds.position.y
			var bw := maxf(world_bounds.size.x, 1.0)
			var bh := maxf(world_bounds.size.y, 1.0)
			for p in inside:
				var wp := player_world + (p / k).rotated(-yaw)
				uvs.append(Vector2(clampf((wp.x - bx) / bw, 0.002, 0.998), clampf((wp.y - bz) / bh, 0.002, 0.998)))
			ci.draw_polygon(pts, PackedColorArray([Color.WHITE]), uvs, _map_tex)
		else:
			ci.draw_colored_polygon(pts, Color(0.28, 0.25, 0.19, 0.9))
	for i in 4:
		var seg := clip_segment(scaled[i], scaled[(i + 1) % 4], r - 1.5)
		if seg.size() == 2:
			ci.draw_line(c + seg[0], c + seg[1], Color(0.95, 0.72, 0.34, 0.85), 2.2, true)

func _draw_cone(ci: CanvasItem, c: Vector2, r: float) -> void:
	var pts := PackedVector2Array()
	var cols := PackedColorArray()
	pts.append(c)
	cols.append(Color(1.0, 0.95, 0.75, 0.28))
	for i in 11:
		var a := lerpf(-CONE_HALF, CONE_HALF, float(i) / 10.0)
		pts.append(c + Vector2(sin(a), -cos(a)) * r * 0.85)
		cols.append(Color(1.0, 0.95, 0.75, 0.0))
	ci.draw_polygon(pts, cols)

func _owner_color(owner: String) -> Color:
	if owner == "ally":
		return Profile.team_color(0)
	if owner == "enemy":
		return Profile.team_color(1)
	return Color(0.86, 0.83, 0.76)

func _draw_base(ci: CanvasItem, c: Vector2, k: float, _r: float, b: Dictionary, t: float) -> void:
	var col := _owner_color(String(b["owner"]))
	var hot := bool(b["attacked"]) and fmod(t, 0.7) < 0.38
	if hot:
		col = Color(1.0, 0.2, 0.14)
	var info := rim_clamp(b["p"], RANGE_M)
	var p: Vector2 = c + (info["p"] as Vector2) * k
	if bool(info["out"]):
		HudDraw.chevron(ci, p, float(info["ang"]), 6.0, col)
		return
	var rr := maxf(float(b["r"]) * k, 9.0)
	ci.draw_arc(p, rr, 0.0, TAU, 28, UiStyle.with_a(col, 0.65), 1.6, true)
	if hot:
		UiStyle.glow(ci, p, rr + 12.0, Color(1.0, 0.15, 0.1, 0.5), 5)
		ci.draw_arc(p, rr + 2.5, 0.0, TAU, 28, Color(1.0, 0.3, 0.2, 0.95), 3.0, true)
	var cap := float(b["capture"])
	if bool(b["contested"]):
		var pu := 0.5 + 0.5 * sin(t * 9.0)
		ci.draw_arc(p, rr + 2.5, 0.0, TAU, 28, Color(1.0, 0.7 + 0.25 * pu, 0.3, 0.45 + 0.5 * pu), 2.5, true)
	if cap > 0.01 and cap < 0.99:
		HudDraw.ring(ci, p, rr - 2.5, 0.0, cap * TAU, UiStyle.GOLD, 2.5)
	_draw_flag(ci, p, col, 1.0)

func _draw_flag(ci: CanvasItem, p: Vector2, col: Color, sc: float) -> void:
	ci.draw_line(p + Vector2(0, 8.0 * sc), p + Vector2(0, -12.0 * sc), Color(0, 0, 0, 0.85), 4.0 * sc, true)
	ci.draw_line(p + Vector2(0, 8.0 * sc), p + Vector2(0, -12.0 * sc), Color(0.92, 0.88, 0.8), 2.0 * sc, true)
	ci.draw_colored_polygon(PackedVector2Array([p + Vector2(-1.0, -13.5) * sc, p + Vector2(15.0, -7.5) * sc, p + Vector2(-1.0, -1.5) * sc]), Color(0, 0, 0, 0.85))
	ci.draw_colored_polygon(PackedVector2Array([p + Vector2(1.0, -11.0) * sc, p + Vector2(11.5, -7.5) * sc, p + Vector2(1.0, -4.0) * sc]), col)

func _draw_objective(ci: CanvasItem, c: Vector2, k: float, _r: float, o: Dictionary, t: float) -> void:
	var info := rim_clamp(o["p"], RANGE_M)
	var p: Vector2 = c + (info["p"] as Vector2) * k
	var gold := UiStyle.GOLD
	if bool(info["out"]):
		HudDraw.chevron(ci, p, float(info["ang"]), 6.5, gold)
		return
	var pu := fmod(t * 1.1, 1.0)
	ci.draw_arc(p, 7.0 + pu * 10.0, 0.0, TAU, 24, Color(gold.r, gold.g, gold.b, 0.7 * (1.0 - pu)), 2.0, true)
	var s := 7.5 if bool(o["main"]) else 6.0
	UiStyle.diamond(ci, p, s + 2.0, Color(0.1, 0.06, 0.02, 0.95))
	UiStyle.diamond(ci, p, s, gold)
	UiStyle.diamond(ci, p, s * 0.42, Color(1, 1, 0.9, 0.9))

## Dashed circle of hint_radius meters around an objective mark (the exact place is unknown). Only the dashes inside the disc show.
func _draw_hint_ring(ci: CanvasItem, c: Vector2, k: float, r: float, o: Dictionary) -> void:
	var hr := float(o["hint"]) * k
	if hr < 6.0:
		return
	var p: Vector2 = (o["p"] as Vector2) * k
	var lim := (r - 4.0) * (r - 4.0)
	var n := clampi(int(TAU * hr / 15.0), 10, 60)
	var step := TAU / n
	var col := Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, 0.8)
	for i in n:
		var a0 := i * step
		var a1 := a0 + step * 0.55
		var q0 := p + Vector2(cos(a0), sin(a0)) * hr
		var q1 := p + Vector2(cos(a1), sin(a1)) * hr
		if q0.length_squared() > lim or q1.length_squared() > lim:
			continue
		ci.draw_arc(c + p, hr, a0, a1, 3, Color(0.05, 0.03, 0.01, 0.7), 4.0, true)
		ci.draw_arc(c + p, hr, a0, a1, 3, col, 2.0, true)

## Faint disc under a burning node: how far it reaches.
func _draw_fire_area(ci: CanvasItem, c: Vector2, k: float, fr: Dictionary, t: float) -> void:
	if String(fr["state"]) != "burning":
		return
	var p: Vector2 = c + (fr["p"] as Vector2) * k
	if (fr["p"] as Vector2).length() > RANGE_M * RIM_K:
		return
	var rr := maxf(float(fr["r"]) * k, 6.0)
	ci.draw_circle(p, rr, Color(1.0, 0.4, 0.1, 0.12 + 0.04 * sin(t * 7.0)))
	ci.draw_arc(p, rr, 0.0, TAU, 24, Color(1.0, 0.5, 0.15, 0.35), 1.0, true)

## Flame marks of the fire nodes: burning = orange and flickering, burnt = charcoal, cut = grey, idle = pale.
func _draw_fires(ci: CanvasItem, c: Vector2, k: float, t: float) -> void:
	var i := 0
	for fr in fires:
		i += 1
		var info := rim_clamp(fr["p"], RANGE_M)
		var p: Vector2 = c + (info["p"] as Vector2) * k
		var st := String(fr["state"])
		if bool(info["out"]):
			if st == "burning":
				HudDraw.chevron(ci, p, float(info["ang"]), 4.5, Color(1.0, 0.55, 0.15))
			continue
		_draw_flame(ci, p, st, t, i, 1.0)

func _draw_flame(ci: CanvasItem, p: Vector2, st: String, t: float, idx: int, sc: float) -> void:
	var fl := 0.5 + 0.5 * sin(t * 11.0 + idx * 1.9)
	var base := Color(0.92, 0.88, 0.76, 0.9)
	var s := 7.5 * sc
	if st == "burning":
		base = Color(1.0, 0.45 + 0.2 * fl, 0.1)
		s = (8.0 + fl * 1.2) * sc
	elif st == "burnt" or st == "sunk":
		base = Color(0.2, 0.17, 0.16)
		s = 6.5 * sc
	elif st == "cut":
		base = Color(0.52, 0.54, 0.58)
		s = 6.0 * sc
	ci.draw_set_transform(p + Vector2(1.2, 1.6), 0.0, Vector2(s + 1.8 * sc, s + 1.8 * sc))
	ci.draw_colored_polygon(_flame, Color(0, 0, 0, 0.85))
	ci.draw_set_transform(p, 0.0, Vector2(s, s))
	ci.draw_colored_polygon(_flame, base)
	if st != "burning" and st != "burnt" and st != "sunk" and st != "cut":
		ci.draw_set_transform(p + Vector2(0.0, s * 0.16), 0.0, Vector2(s * 0.62, s * 0.62))
		ci.draw_colored_polygon(_flame, Color(0.1, 0.08, 0.07))
	if st == "burning":
		ci.draw_set_transform(p + Vector2(0.0, s * 0.12), 0.0, Vector2(s * 0.6, s * 0.6))
		ci.draw_colored_polygon(_flame_core, Color(1.0, 0.9, 0.45))
	elif st == "burnt" or st == "sunk":
		ci.draw_set_transform(p + Vector2(0.0, s * 0.45), 0.0, Vector2(s * 0.3, s * 0.3))
		ci.draw_colored_polygon(_flame_core, Color(0.85, 0.3, 0.1, 0.55))
	elif st == "cut":
		ci.draw_set_transform(p, 0.0, Vector2.ONE)
		ci.draw_line(Vector2(-s * 0.8, s * 0.7), Vector2(s * 0.8, -s * 0.7), Color(0.05, 0.05, 0.05, 0.9), 3.0, true)
		ci.draw_line(Vector2(-s * 0.8, s * 0.7), Vector2(s * 0.8, -s * 0.7), Color(0.85, 0.85, 0.88), 1.4, true)
	ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

## The wind compass: a bronze dial that turns with the camera like the minimap, an arrow in the direction the wind blows, and the speed.
## c = center of the dial (it is drawn outside the minimap disc).
func draw_wind(ci: CanvasItem, c: Vector2, t: float) -> void:
	var sp := wind.length()
	if sp < 0.02:
		return
	var r := 25.0
	ci.draw_circle(c + Vector2(2, 4), r + 4.0, Color(0, 0, 0, 0.45))
	ci.draw_circle(c, r + 3.0, UiStyle.BRONZE_LO)
	ci.draw_arc(c, r + 1.0, 0.0, TAU, 40, UiStyle.BRONZE_MID, 4.0, true)
	ci.draw_arc(c, r + 1.8, PI * 1.05, PI * 1.75, 16, UiStyle.BRONZE_HI, 2.0, true)
	ci.draw_circle(c, r - 1.5, Color(0.05, 0.04, 0.04, 0.92))
	for i in 8:
		var ta := yaw + i * TAU / 8.0
		var d := Vector2(sin(ta), -cos(ta))
		ci.draw_line(c + d * (r - 6.0 if i % 2 == 0 else r - 4.0), c + d * (r - 1.5), Color(0.9, 0.78, 0.5, 0.55), 1.2, true)
	var nd := Vector2(sin(yaw), -cos(yaw))
	UiStyle.diamond(ci, c + nd * (r - 5.0), 3.2, Color(0.9, 0.2, 0.14))
	var m := to_map(wind, yaw)
	var ang := atan2(m.x, -m.y)
	var dir := Vector2(sin(ang), -cos(ang))
	var side := Vector2(-dir.y, dir.x)
	var ln := (r - 6.0) * lerpf(0.62, 1.0, clampf(sp / 1.5, 0.0, 1.0))
	var sway := sin(t * 2.4) * 0.8
	var tail := c - dir * ln * 0.8
	var tip := c + dir * ln
	var neck := c + dir * (ln - 8.0)
	var col := Color(0.62, 0.9, 1.0)
	for sg in [-1.0, 1.0]:
		var o: Vector2 = side * float(sg) * 5.0
		ci.draw_line(tail + o, tail + o + dir * 7.0, Color(col.r, col.g, col.b, 0.5), 1.4, true)
	ci.draw_line(tail, neck, Color(0, 0, 0, 0.8), 5.0, true)
	ci.draw_line(tail, neck, col, 2.6, true)
	ci.draw_colored_polygon(PackedVector2Array([tip + dir * 2.0, neck + side * (6.0 + sway * 0.3), neck - side * (6.0 - sway * 0.3)]), Color(0, 0, 0, 0.85))
	ci.draw_colored_polygon(PackedVector2Array([tip, neck + side * 4.6, neck - side * 4.6]), col)
	var tx := c.x + r + 14.0
	UiStyle.text(ci, "ui", Vector2(tx, c.y - 5.0), "WIND", 18, UiStyle.with_a(UiStyle.PAPER_DIM, 0.9), UiStyle.HALIGN_LEFT, 60.0, 3)
	UiStyle.text(ci, "ui_bold", Vector2(tx, c.y + 22.0), "%.1f" % sp, 22, Color(0.8, 0.94, 1.0), UiStyle.HALIGN_LEFT, 60.0, 3)

func _draw_ally(ci: CanvasItem, c: Vector2, k: float, a: Dictionary, col: Color) -> void:
	var info := rim_clamp(a["p"], RANGE_M)
	var p: Vector2 = c + (info["p"] as Vector2) * k
	ci.draw_circle(p, 7.0, Color(0, 0, 0, 0.9))
	ci.draw_circle(p, 5.4, col)
	ci.draw_circle(p + Vector2(-1.2, -1.4), 1.8, Color(1, 1, 1, 0.55))

func _draw_enemy(ci: CanvasItem, c: Vector2, k: float, _r: float, e: Dictionary, col: Color) -> void:
	var info := rim_clamp(e["p"], RANGE_M)
	var p: Vector2 = c + (info["p"] as Vector2) * k
	var boss := bool(e["boss"])
	if bool(info["out"]) and not boss:
		HudDraw.chevron(ci, p, float(info["ang"]), 5.5, col)
		return
	var s := 10.0 if boss else 7.0
	UiStyle.diamond(ci, p, s + 2.0, Color(0, 0, 0, 0.92))
	UiStyle.diamond(ci, p, s, col)
	UiStyle.diamond(ci, p + Vector2(0, -s * 0.25), s * 0.38, Color(1, 1, 1, 0.4))
	if boss:
		_draw_crown(ci, p, s)

func _draw_crown(ci: CanvasItem, p: Vector2, s: float) -> void:
	var y := p.y - s - 3.0
	ci.draw_colored_polygon(PackedVector2Array([Vector2(p.x - 6.5, y + 1.0), Vector2(p.x - 6.5, y - 5.5), Vector2(p.x - 3.0, y - 2.5),
		Vector2(p.x, y - 7.5), Vector2(p.x + 3.0, y - 2.5), Vector2(p.x + 6.5, y - 5.5), Vector2(p.x + 6.5, y + 1.0)]), UiStyle.GOLD)

func _draw_player(ci: CanvasItem, c: Vector2, _t: float) -> void:
	_draw_arrow(ci, c, player_dir, 1.0)

func _draw_arrow(ci: CanvasItem, c: Vector2, ang: float, sc: float) -> void:
	var pts := PackedVector2Array()
	var outer := PackedVector2Array()
	for p in [Vector2(0, -12), Vector2(8, 9), Vector2(0, 4.5), Vector2(-8, 9)]:
		pts.append(c + (p as Vector2).rotated(ang) * sc)
	for p in [Vector2(0, -15), Vector2(11, 12), Vector2(0, 5.5), Vector2(-11, 12)]:
		outer.append(c + (p as Vector2).rotated(ang) * sc)
	ci.draw_colored_polygon(outer, Color(0, 0, 0, 0.9))
	ci.draw_colored_polygon(pts, Color(1.0, 0.95, 0.78))

func _draw_frame(ci: CanvasItem, c: Vector2, r: float) -> void:
	ci.draw_arc(c, r + 5.0, 0.0, TAU, 72, UiStyle.BRONZE_LO, 11.0, true)
	ci.draw_arc(c, r + 5.0, 0.0, TAU, 72, UiStyle.BRONZE_MID, 7.0, true)
	ci.draw_arc(c, r + 3.2, PI * 1.05, PI * 1.75, 28, UiStyle.BRONZE_HI, 3.0, true)
	ci.draw_arc(c, r + 7.2, PI * 0.1, PI * 0.6, 20, Color(0.3, 0.17, 0.07), 2.0, true)
	ci.draw_arc(c, r - 0.5, 0.0, TAU, 72, Color(0.02, 0.012, 0.01, 0.9), 2.0, true)
	for i in 8:
		var a := i * TAU / 8.0
		UiStyle.diamond(ci, c + Vector2(sin(a), -cos(a)) * (r + 5.0), 2.6, Color(1.0, 0.9, 0.62))
	# North marker on the ring: it moves around with the camera.
	var np := c + Vector2(sin(yaw), -cos(yaw)) * (r + 5.0)
	ci.draw_circle(np, 13.0, Color(0, 0, 0, 0.6))
	ci.draw_circle(np, 11.5, UiStyle.BRONZE_HI)
	ci.draw_circle(np, 9.5, Color(0.42, 0.07, 0.05))
	UiStyle.text(ci, "ui_bold", Vector2(np.x, np.y + 6.5), "N", 18, Color(1.0, 0.93, 0.75), UiStyle.HALIGN_CENTER, 16.0)
	# Compact [M] full map badge at bottom-left rim
	var mp := c + Vector2(-cos(0.72), sin(0.72)) * (r + 5.0)
	var mr := Rect2(mp.x - 16.0, mp.y - 12.0, 32.0, 24.0)
	ci.draw_rect(mr, Color(0.06, 0.04, 0.03, 0.92))
	ci.draw_rect(mr, UiStyle.BRONZE_HI, false, 1.5)
	UiStyle.text(ci, "ui_bold", Vector2(mp.x, mp.y + 6.5), "M", 16, UiStyle.GOLD, UiStyle.HALIGN_CENTER, 24.0)

# ---------------------------------------------------------------- full tactical map overlay (key M)

func draw_full(ci: CanvasItem, z: Vector2, t: float) -> void:
	ci.draw_rect(Rect2(Vector2.ZERO, z), Color(0.02, 0.015, 0.012, 0.78))
	var pad_x := 110.0
	var pad_y := 58.0
	var header_h := 56.0
	var footer_h := 48.0
	var panel := Rect2(pad_x, pad_y, z.x - pad_x * 2.0, z.y - pad_y * 2.0)
	UiStyle.panel(ci, panel)
	var cn := UiText.want_cn()
	var title_txt := ""
	if cn and map_title_cn != "":
		title_txt = "%s  ·  戰場全圖" % map_title_cn
	elif map_title != "":
		title_txt = "%s  —  Battlefield Map" % map_title
	else:
		title_txt = "戰場全圖" if cn else "Battlefield Map"
	UiStyle.text(ci, "title" if cn else "serif", Vector2(panel.position.x + 28.0, panel.position.y + 39.0), title_txt, 30, UiStyle.GOLD, UiStyle.HALIGN_LEFT, panel.size.x - 180.0, 3)
	# North compass indicator in header
	var npos := Vector2(panel.end.x - 46.0, panel.position.y + 28.0)
	ci.draw_circle(npos, 16.0, Color(0.42, 0.07, 0.05))
	ci.draw_arc(npos, 16.0, 0.0, TAU, 24, UiStyle.BRONZE_HI, 2.0, true)
	UiStyle.text(ci, "ui_bold", Vector2(npos.x, npos.y + 6.5), "N", 18, Color(1.0, 0.94, 0.78), UiStyle.HALIGN_CENTER, 20.0)
	UiStyle.rule(ci, panel.position.x + 18.0, panel.end.x - 18.0, panel.position.y + header_h, UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), 1.5)

	var inner := Rect2(panel.position.x + 24.0, panel.position.y + header_h + 12.0, panel.size.x - 48.0, panel.size.y - header_h - footer_h - 24.0)
	var bw := maxf(world_bounds.size.x, 1.0)
	var bh := maxf(world_bounds.size.y, 1.0)
	var sc := minf(inner.size.x / bw, inner.size.y / bh)
	var mw := bw * sc
	var mh := bh * sc
	var map_r := Rect2(inner.position.x + (inner.size.x - mw) * 0.5, inner.position.y + (inner.size.y - mh) * 0.5, mw, mh)
	if _map_tex != null:
		ci.draw_texture_rect(_map_tex, map_r, false)
	else:
		ci.draw_rect(map_r, _map_bg)
	ci.draw_rect(map_r, UiStyle.BRONZE_HI, false, 2.0)

	var ally_c := Profile.team_color(0)
	var enemy_c := Profile.team_color(1)
	var bpos := world_bounds.position
	# Soldiers
	for wp in full_dots_ally:
		ci.draw_circle(map_r.position + (wp - bpos) * sc, 2.6, UiStyle.with_a(ally_c, 0.80))
	for wp in full_dots_enemy:
		ci.draw_circle(map_r.position + (wp - bpos) * sc, 2.6, UiStyle.with_a(enemy_c, 0.84))
	# Fires
	var fi := 0
	for fr in full_fires:
		fi += 1
		var fp := map_r.position + ((fr["wp"] as Vector2) - bpos) * sc
		if String(fr["state"]) == "burning":
			var rr := maxf(float(fr["r"]) * sc, 8.0)
			ci.draw_circle(fp, rr, Color(1.0, 0.4, 0.1, 0.16 + 0.05 * sin(t * 7.0)))
			ci.draw_arc(fp, rr, 0.0, TAU, 24, Color(1.0, 0.5, 0.15, 0.45), 1.4, true)
		_draw_flame(ci, fp, String(fr["state"]), t, fi, 1.15)
	# Bases + labels
	for b in full_bases:
		var bp := map_r.position + ((b["wp"] as Vector2) - bpos) * sc
		var col := _owner_color(String(b["owner"]))
		var hot := bool(b["attacked"]) and fmod(t, 0.7) < 0.38
		if hot:
			col = Color(1.0, 0.2, 0.14)
		var rr := maxf(float(b["r"]) * sc, 12.0)
		ci.draw_circle(bp, rr, UiStyle.with_a(col, 0.16))
		ci.draw_arc(bp, rr, 0.0, TAU, 28, UiStyle.with_a(col, 0.8), 2.0, true)
		var cap := float(b["capture"])
		if cap > 0.01 and cap < 0.99:
			HudDraw.ring(ci, bp, rr - 3.0, 0.0, cap * TAU, UiStyle.GOLD, 3.0)
		_draw_flag(ci, bp, col, 1.1)
		var bname := String(b["name_cn"]) if (cn and String(b["name_cn"]) != "") else String(b["name"])
		if bname != "":
			var lx := clampf(bp.x, map_r.position.x + 56.0, map_r.end.x - 56.0)
			var ly := clampf(bp.y + rr + 14.0, map_r.position.y + 18.0, map_r.end.y - 8.0)
			var lw := minf(UiStyle.text_w("ui_bold", bname, 16) + 12.0, 140.0)
			ci.draw_rect(Rect2(lx - lw * 0.5, ly - 13.0, lw, 19.0), Color(0.04, 0.03, 0.02, 0.80))
			UiStyle.text(ci, "ui_bold", Vector2(lx, ly + 2.0), bname, 16, UiStyle.PAPER, UiStyle.HALIGN_CENTER, lw - 6.0)
	# Objectives
	for o in full_objs:
		var op := map_r.position + ((o["wp"] as Vector2) - bpos) * sc
		var hr := float(o["hint"]) * sc
		if hr >= 8.0:
			ci.draw_arc(op, hr, 0.0, TAU, 32, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, 0.65), 2.0, true)
		var pu := fmod(t * 1.1, 1.0)
		ci.draw_arc(op, 8.0 + pu * 14.0, 0.0, TAU, 24, Color(UiStyle.GOLD.r, UiStyle.GOLD.g, UiStyle.GOLD.b, 0.85 * (1.0 - pu)), 2.5, true)
		var s := 10.0 if bool(o["main"]) else 8.0
		UiStyle.diamond(ci, op, s + 2.5, Color(0.1, 0.06, 0.02, 0.95))
		UiStyle.diamond(ci, op, s, UiStyle.GOLD)
		UiStyle.diamond(ci, op, s * 0.42, Color(1, 1, 0.92))
	# Officers
	for a in full_allies:
		var ap := map_r.position + ((a["wp"] as Vector2) - bpos) * sc
		ci.draw_circle(ap, 8.0, Color(0, 0, 0, 0.9))
		ci.draw_circle(ap, 6.2, ally_c)
		ci.draw_circle(ap + Vector2(-1.4, -1.6), 2.0, Color(1, 1, 1, 0.55))
	for e in full_enemies:
		var ep := map_r.position + ((e["wp"] as Vector2) - bpos) * sc
		var boss := bool(e["boss"])
		var s := 11.5 if boss else 8.0
		UiStyle.diamond(ci, ep, s + 2.2, Color(0, 0, 0, 0.92))
		UiStyle.diamond(ci, ep, s, enemy_c)
		if boss:
			_draw_crown(ci, ep, s)
			var bnm := String(e["name_cn"]) if (cn and String(e["name_cn"]) != "") else String(e["name"])
			if bnm != "":
				UiStyle.text(ci, "ui_bold", Vector2(ep.x, ep.y - s - 12.0), bnm, 16, UiStyle.GOLD, UiStyle.HALIGN_CENTER, 120.0, 3)
	# Warhorse
	if has_horse:
		var hp := map_r.position + (horse_world - bpos) * sc
		UiStyle.diamond(ci, hp, 9.0, Color(0, 0, 0, 0.9))
		UiStyle.diamond(ci, hp, 6.8, Color(1.0, 0.90, 0.46))
		UiStyle.text(ci, "ui_bold", Vector2(hp.x, hp.y + 20.0), "馬" if cn else "Horse", 14, Color(1.0, 0.90, 0.46), UiStyle.HALIGN_CENTER, 60.0, 2)
	# Player + camera FOV cone (north-up)
	var pp := map_r.position + (player_world - bpos) * sc
	var cam_fwd := Vector2(-sin(yaw), -cos(yaw))
	var cam_ang := atan2(cam_fwd.x, -cam_fwd.y)
	var cone_pts := PackedVector2Array([pp])
	var cone_cols := PackedColorArray([Color(1.0, 0.95, 0.78, 0.30)])
	for i in 11:
		var a := cam_ang + lerpf(-CONE_HALF, CONE_HALF, float(i) / 10.0)
		cone_pts.append(pp + Vector2(sin(a), -cos(a)) * 62.0)
		cone_cols.append(Color(1.0, 0.95, 0.78, 0.0))
	ci.draw_polygon(cone_pts, cone_cols)
	var p_ang := atan2(sin(player_yaw), -cos(player_yaw))
	_draw_arrow(ci, pp, p_ang, 1.25)

	# Legend footer
	var fy := panel.end.y - 24.0
	UiStyle.rule(ci, panel.position.x + 18.0, panel.end.x - 18.0, panel.end.y - footer_h, UiStyle.with_a(UiStyle.BRONZE_MID, 0.7), 1.5)
	var lx := panel.position.x + 30.0
	var items: Array = [
		["circle", ally_c, "我軍" if cn else "Allies"],
		["diamond", enemy_c, "敵軍" if cn else "Enemies"],
		["gold_d", UiStyle.GOLD, "目標" if cn else "Objective"],
		["flag", UiStyle.PAPER, "據點" if cn else "Base"],
		["horse", Color(1.0, 0.90, 0.46), "戰馬" if cn else "Horse"],
		["crown", UiStyle.GOLD, "主將" if cn else "Boss"],
	]
	for it in items:
		var kind := String(it[0])
		var col: Color = it[1]
		var lbl := String(it[2])
		var ic := Vector2(lx + 8.0, fy)
		if kind == "circle":
			ci.draw_circle(ic, 6.5, col)
		elif kind == "diamond" or kind == "gold_d" or kind == "horse":
			UiStyle.diamond(ci, ic, 7.0, col)
		elif kind == "flag":
			_draw_flag(ci, ic + Vector2(0, 2.0), col, 0.72)
		elif kind == "crown":
			_draw_crown(ci, ic + Vector2(0, 8.0), 4.0)
		UiStyle.text(ci, "ui", Vector2(lx + 24.0, fy + 6.0), lbl, 18, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 100.0)
		lx += 24.0 + UiStyle.text_w("ui", lbl, 18) + 28.0
	var close_txt := "[M] / [Esc] 關閉地圖" if cn else "[M] / [Esc] Close Map"
	UiStyle.text(ci, "ui_bold", Vector2(panel.end.x - 28.0, fy + 6.0), close_txt, 19, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, 280.0)
