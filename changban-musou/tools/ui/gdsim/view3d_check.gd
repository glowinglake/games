extends RefCounted
## gdsim check of the 3D views with the REAL scripts, the real FighterBody and the real hero and weapon meshes (nothing is drawn: gdsim has no
## renderer, so framing is checked with the same pinhole math from the camera, the node transforms and the mesh bounds).
## Run: python3 tools/check/gdsim.py tools/ui/gdsim/view3d_check.gd --project next/game
## Checks: HeroView3D for 3 heroes with real body meshes + tall and short heroes (idle pose, breathing, fit); WeaponView3D for all weapon meshes
## (framing at 2 view shapes and many roll and sway angles, tier tint, glow, motes, dimming, dual weapons, missing data); the two screens
## with the real views (build, follow the focused tier, free on back and close).

var fails := 0
var total := 0
var root: Node = null

## Names the kit first, so that gdsim loads the kit classes before the screens (gdsim evaluates default arguments when a class is created).
const KIT := [UiStyle, UiItem, UiNav, UiSound, UiText, UiBackdrop, UiPortrait, UiScreen, Profile, GameData, Controls, Flow, WeaponInfo]
const HEROES := ["zhao_yun", "cao_cao", "sun_ce"]

func ck(name: String, ok: bool, info := "") -> void:
	total += 1
	if not ok:
		fails += 1
		print("FAIL  %s  %s" % [name, info])

## One frame of a screen and of the 3D view that it holds (gdsim does not step nodes by itself).
func _pump(s: Control, frames: int) -> void:
	for i in frames:
		s._process(1.0 / 60.0)
		for ch in s.get_children():
			if ch is HeroView3D or ch is WeaponView3D:
				ch._process(1.0 / 60.0)

func _fresh() -> void:
	Profile.path = "user://view3d_check_profile.json"
	Profile.reset_memory()

## Position of a world point in the view of a camera: x and y in -1..1 (1 = the edge of the view), or null behind the camera.
func _ndc(cam: Camera3D, p: Vector3, asp: float) -> Variant:
	var q := cam.global_transform.affine_inverse() * p
	if q.z >= -0.01:
		return null
	var k := tan(deg_to_rad(cam.fov) * 0.5)
	return Vector2(q.x / (-q.z * k * asp), q.y / (-q.z * k))

# ---------------------------------------------------------------- HeroView3D

func _hero_view(size: Vector2) -> HeroView3D:
	var v := HeroView3D.new()
	root.add_child(v)
	v.size = size
	return v

func _step_hero(v: HeroView3D, frames: int) -> void:
	for i in frames:
		v._process(1.0 / 60.0)

func t_hero_views() -> void:
	var sz := Vector2(352.0, 476.0)
	var asp := sz.x / sz.y
	var v := _hero_view(sz)
	var report: Array[String] = []
	for hid in HEROES + ["meng_huo", "xiao_qiao"]:
		var real := MeshBin.exists("res://assets/heroes/" + String(hid))
		ck("hero view %s: shows" % hid, v.show_hero(String(hid), 3), v.last_error)
		_step_hero(v, 4)
		ck("hero view %s: the body waits for the focus to rest" % hid, v._body == null and v._pend != null)
		_step_hero(v, 12)
		var b: Node3D = v._body
		ck("hero view %s: body is built and in the tree" % hid, b != null and b.is_inside_tree())
		if b == null:
			continue
		ck("hero view %s: real mesh when the file exists (%s)" % [hid, real], bool(b.get("legacy")) != real, "legacy=%s" % str(b.get("legacy")))
		ck("hero view %s: tier is passed to the body" % hid, int(b.get("tier")) == 3)
		ck("hero view %s: near level of detail" % hid, int(b.get("lod")) == 0, str(b.get("lod")))
		# Idle motion: in the frame of the body, the head moves a little (the spine breathes), and the arms and the weapon stay in place.
		var inv := b.global_transform.affine_inverse()
		var lo := Vector3(1e9, 1e9, 1e9)
		var hi := Vector3(-1e9, -1e9, -1e9)
		for i in 90:
			v._process(1.0 / 60.0)
			var hp: Vector3 = inv * (b.call("bone_pos", "head") as Vector3)
			lo = Vector3(minf(lo.x, hp.x), minf(lo.y, hp.y), minf(lo.z, hp.z))
			hi = Vector3(maxf(hi.x, hp.x), maxf(hi.y, hp.y), maxf(hi.z, hp.z))
		var move := (hi - lo).length()
		ck("hero view %s: idle breathing moves the head (%.4f m) but it stays an idle stand" % [hid, move], move > 0.002 and move < 0.15)
		# Fit: feet and head top inside the view, and the figure fills most of the height.
		var h := float(v._hero.get("height", 1.0)) * 1.82
		var feet := _ndc(v._cam, Vector3(0.0, 0.0, 0.0), asp)
		var head := _ndc(v._cam, Vector3(0.0, h, 0.0), asp)
		ck("hero view %s: feet and head are in the view" % hid, feet != null and head != null and absf((feet as Vector2).y) < 0.98 and absf((head as Vector2).y) < 0.98, "feet %s head %s" % [str(feet), str(head)])
		if feet != null and head != null:
			var fill := ((head as Vector2).y - (feet as Vector2).y) * 0.5
			ck("hero view %s: fills 60 to 95 percent of the height (%.2f)" % [hid, fill], fill > 0.6 and fill < 0.95)
			report.append("%s h=%.2f dist=%.2f fill=%.2f" % [hid, h, v._cam.position.z, fill])
		# The same hero with another tier only sets the tier; pose() has the idle view dictionary.
		ck("hero view %s: tier change keeps the body" % hid, v.show_hero(String(hid), 0) and v._body == b and int(b.get("tier")) == 0)
		v.show_hero(String(hid), 3)
		var vd: Dictionary = v._view
		ck("hero view %s: view dictionary is an idle stand" % hid, String(vd["mode"]) == "free" and float(vd["speed"]) == 0.0 and bool(vd["grounded"]) and float(vd["phase"]) > 0.0)
	print("  hero views: ", "; ".join(report))
	# Missing body script and unknown hero never throw.
	v.body_path = "res://scripts/battle/no_such_body.gd"
	ck("hero view: missing body script", not v.show_hero("zhao_yun", 0) and v.last_error != "")
	v.body_path = "res://scripts/battle/fighter_body.gd"
	ck("hero view: unknown hero", not v.show_hero("no_such_hero", 0) and v.last_error != "")
	ck("hero view: shows again after errors", v.show_hero("cao_cao", 1))
	_step_hero(v, 30)
	ck("hero view: body after errors", v._body != null)
	v.free_view()
	ck("hero view: free_view frees body and node", v._body == null and v.get_parent() == null)

# ---------------------------------------------------------------- WeaponView3D

func _weapon_view(size: Vector2) -> WeaponView3D:
	var v := WeaponView3D.new()
	root.add_child(v)
	v.size = size
	return v

func _step_weapon(v: WeaponView3D, frames: int) -> void:
	for i in frames:
		v._process(1.0 / 60.0)

## Largest |x| and |y| (in view units) over the eight corners of the bounds of every weapon on show.
func _extent(v: WeaponView3D, asp: float) -> Vector2:
	var ext := Vector2.ZERO
	for it in v._items:
		var bb: Array = (it["head"] as Dictionary)["aabb"]
		var node := it["node"] as Node3D
		for ix in 2:
			for iy in 2:
				for iz in 2:
					var c := Vector3(float(bb[ix * 3]), float(bb[1 + iy * 3]), float(bb[2 + iz * 3]))
					var n: Variant = _ndc(v._cam, node.global_transform * c, asp)
					if n == null:
						return Vector2(9.0, 9.0)
					ext = Vector2(maxf(ext.x, absf((n as Vector2).x)), maxf(ext.y, absf((n as Vector2).y)))
	return ext

func t_weapon_framing() -> void:
	var all: Array[String] = []
	for hid in GameData.hero_ids():
		if MeshBin.exists("res://assets/weapons/" + hid):
			all.append(hid)
	ck("weapon meshes found", all.size() >= 30, str(all.size()))
	var shapes := [Vector2(700.0, 224.0), Vector2(352.0, 476.0)]
	var worst := 0.0
	var smallest := 9.0
	var dual_ok := 0
	for sz in shapes:
		var v := _weapon_view(sz)
		var asp: float = sz.x / sz.y
		for wid in all:
			var ok := v.show_weapon(wid, 3)
			if not ok:
				ck("weapon %s: shows (%s)" % [wid, v.last_error], false)
				continue
			if bool(GameData.weapon(wid).get("dual", false)):
				dual_ok += 1 if v._items.size() == 2 else 0
			var fill := 0.0
			for k in 12:
				# every roll angle and the extremes of the sway
				for k2 in v._spins.size():
					v._spins[k2].rotation.z = TAU * k / 12.0 * (1.0 if k2 == 0 else -1.0)
				v._rig.rotation.y = [-WeaponView3D.SWAY, 0.0, WeaponView3D.SWAY][k % 3]
				var e := _extent(v, asp)
				worst = maxf(worst, maxf(e.x, e.y))
				fill = maxf(fill, maxf(e.x, e.y))
				if e.x > 0.995 or e.y > 0.995:
					ck("weapon %s at %s: inside the view (%.3f, %.3f) roll %d" % [wid, str(sz), e.x, e.y, k], false)
			smallest = minf(smallest, fill)
			ck("weapon %s at %s: fills the view (%.2f)" % [wid, str(sz), fill], fill > 0.45)
		v.free_view()
	print("  weapon framing: largest extent %.3f of the view, smallest fill %.2f, %d dual weapons with two meshes" % [worst, smallest, dual_ok])

func t_weapon_tiers() -> void:
	var v := _weapon_view(Vector2(700.0, 224.0))
	ck("weapon view: shows zhao_yun", v.show_weapon("zhao_yun", 0), v.last_error)
	_step_weapon(v, 10)
	var rims: Array[float] = []
	var halos: Array[float] = []
	var surfaces: Array[int] = []
	var motes: Array[int] = []
	for tier in 4:
		v.set_tier(tier)
		_step_weapon(v, 40)       # the flash ends
		rims.append(v._rim.light_energy)
		halos.append(((v._halo.material_override as StandardMaterial3D).albedo_color).a)
		surfaces.append(((v._items[0]["node"] as MeshInstance3D).mesh as ArrayMesh).get_surface_count())
		motes.append(v._motes.amount if v._motes.emitting else 0)
		var td: Dictionary = GameData.weapon("zhao_yun")["tiers"][tier]
		var tc := GameData.color(String(td["tint"]))
		# The blade takes the tint of the tier (same brightness as the base), the glow surfaces take tint and emission glow x 3.
		var mats: Array = v._items[0]["mats"]
		var roles: Array = v._items[0]["roles"]
		for i in mats.size():
			var m: ShaderMaterial = mats[i]
			if String(roles[i]) == "tint":
				var c: Color = m.get_shader_parameter("tint")
				ck("zhao_yun tier %d: blade has the hue of the tier (%s vs %s)" % [tier, str(c), str(tc)], absf(c.r / maxf(c.b, 0.001) - tc.r / maxf(tc.b, 0.001)) < 0.02)
			if String(roles[i]) == "glow":
				var e: Vector4 = m.get_shader_parameter("emission")
				ck("zhao_yun tier %d: glow surface emits glow x 3 (%.2f)" % [tier, e.w], absf(e.w - float(td["glow"]) * 3.0) < 0.01)
	ck("tier by tier: the rim light grows %s" % str(rims), rims[0] < rims[1] and rims[1] < rims[2] and rims[2] < rims[3])
	ck("tier by tier: the halo grows %s" % str(halos), halos[0] < halos[1] and halos[1] < halos[2] and halos[2] < halos[3])
	ck("tier 0 has no motes, tier 3 the most %s" % str(motes), motes[0] == 0 and motes[1] < motes[2] and motes[2] < motes[3])
	ck("the gem of zhao_yun comes with tier 3 (%s)" % str(surfaces), surfaces[3] > surfaces[2] and surfaces[2] == surfaces[0])
	# Dimming: darker tint, no emission, no motes; and back.
	v.set_tier(3)
	_step_weapon(v, 40)
	var bright := (v._items[0]["mats"][4] as ShaderMaterial).get_shader_parameter("tint") as Color
	v.set_dim(1.0)
	_step_weapon(v, 120)
	var dark := (v._items[0]["mats"][4] as ShaderMaterial).get_shader_parameter("tint") as Color
	ck("dim: the blade is darker (%.2f -> %.2f)" % [bright.r, dark.r], dark.r < bright.r * 0.4)
	ck("dim: no motes and a quiet halo", not v._motes.emitting and ((v._halo.material_override as StandardMaterial3D).albedo_color).a < 0.001)
	v.set_dim(0.0)
	_step_weapon(v, 120)
	var again := (v._items[0]["mats"][4] as ShaderMaterial).get_shader_parameter("tint") as Color
	ck("dim: and back to full", absf(again.r - bright.r) < 0.01)
	# The flash after a tier change fades.
	v.set_tier(1)
	ck("tier change flashes", v._flash > 0.9)
	_step_weapon(v, 40)
	ck("and the flash ends", v._flash == 0.0)
	# Motion: the shaft rolls and the rig sways.
	var r0: float = v._spins[0].rotation.z
	_step_weapon(v, 30)
	ck("the weapon rolls", absf(v._spins[0].rotation.z - r0) > 0.1)
	# Errors never throw.
	ck("unknown hero", not v.show_weapon("no_such_hero", 0) and v.last_error.find("no weapon data") >= 0, v.last_error)
	v.weapon_dir = "res://assets/no_such_folder/"
	ck("missing mesh", not v.show_weapon("cao_cao", 0) and v.last_error.find("no weapon mesh") >= 0, v.last_error)
	v.weapon_dir = "res://assets/weapons/"
	ck("shows again after errors", v.show_weapon("cao_cao", 2), v.last_error)
	ck("same hero, new tier keeps the weapon", v.show_weapon("cao_cao", 3) and v._tier == 3 and v._items.size() == 1)
	# Dual weapons: two meshes, crossed (long) or side by side (short), the left one mirrored when there is no _l mesh.
	for pair in [["liu_bei", false], ["xu_chu", false], ["zhurong", false], ["dian_wei", false]]:
		var wid := String(pair[0])
		ck("%s: dual shows both" % wid, v.show_weapon(wid, 2) and v._items.size() == 2, v.last_error)
		if v._items.size() == 2:
			var tilts: Array = v._tilts
			ck("%s: the two shafts do not lie on each other (%s)" % [wid, str(tilts)], absf(float(tilts[0]) - float(tilts[1])) > 0.1 or absf((v._slots[0].position - v._slots[1].position).x) > 0.1)
	v.free_view()
	ck("free_view frees the node", v.get_parent() == null)

# ---------------------------------------------------------------- the screens with the real views

func t_screens() -> void:
	_fresh()
	var ws := WeaponScreen.new()
	ws.size = Vector2(1920.0, 1080.0)
	root.add_child(ws)
	ws.open({"mode": "armory", "cfg": {"hero": "zhao_yun"}})
	ws.rebuild()
	_pump(ws, 5)
	ck("weapon screen: the real 3D view is on", ws._view3d_on and ws._view3d is WeaponView3D, str(ws._warned_3d))
	if ws._view3d is WeaponView3D:
		var wv := ws._view3d as WeaponView3D
		ck("weapon screen: the view shows the hero at the equipped tier", wv._id == "zhao_yun" and wv._tier == 0)
		ws.set_focus("tier_3", true)
		_pump(ws, 3)
		ck("weapon screen: the focused tier reaches the view and it is dimmed (locked)", wv._tier == 3 and wv._dim > 0.7 and ws._lock.visible)
		ws.notification(CanvasItem.NOTIFICATION_DRAW)
		ws.on_item("chip_cao_cao", null)
		_pump(ws, 5)
		ck("weapon screen: another hero in the strip changes the weapon", (ws._view3d as WeaponView3D)._id == "cao_cao")
		ws.show_modal("buy", "Buy", "Buy?")
		_pump(ws, 1)
		ck("weapon screen: the view hides under a dialog", not ws._view3d.visible)
		ws._back_input()
		_pump(ws, 1)
		ck("weapon screen: and shows again", ws._view3d.visible)
		var seen := ws._view3d
		ws.on_back()
		ck("weapon screen: back frees the view", ws._view3d == null and ws._mark == null and (not is_instance_valid(seen) or seen.get_parent() == null))
	ws.open({"mode": "select", "cfg": {"hero": "no_such_hero"}})
	ck("weapon screen: no data, no view, no crash", ws._view3d == null and not ws._view3d_on)
	ws.open({"mode": "select", "cfg": {"hero": "sun_ce"}})
	ck("weapon screen: reopened for another hero", ws._view3d_on)
	ws.close()
	ck("weapon screen: close frees the view", ws._view3d == null)
	ws.free()
	# A hero whose mesh is missing keeps the medallion (a weapon json without a mesh).
	var wp := WeaponScreen.new()
	wp.size = Vector2(1920.0, 1080.0)
	root.add_child(wp)
	wp.open({"mode": "select", "cfg": {"hero": "zhao_yun"}})
	wp.rebuild()
	if wp._view3d is WeaponView3D:
		(wp._view3d as WeaponView3D).weapon_dir = "res://assets/no_such_folder/"
	wp._load_hero("cao_cao")
	ck("weapon screen: a missing mesh falls back to the medallion", not wp._view3d_on and wp._view3d == null and wp._warned_3d)
	wp.notification(CanvasItem.NOTIFICATION_DRAW)
	wp.close()
	wp.free()
	# Hero screen: the 3D toggle with the real view.
	var hs := HeroScreen.new()
	hs.size = Vector2(1920.0, 1080.0)
	root.add_child(hs)
	hs.open({"mode": "select", "cfg": {}})
	hs.rebuild()
	hs.set_focus("hero_zhao_yun", true)
	hs.on_alt("alt2")
	ck("hero screen: R shows the real 3D view", hs._view == "3d" and hs._view3d is HeroView3D, hs._view)
	_pump(hs, 20)
	hs.set_focus("hero_cao_cao", true)
	_pump(hs, 20)
	ck("hero screen: the view follows the focus", hs._view3d is HeroView3D and (hs._view3d as HeroView3D)._hero_id == "cao_cao" and (hs._view3d as HeroView3D)._body != null)
	hs.notification(CanvasItem.NOTIFICATION_DRAW)
	hs.on_alt("alt2")
	ck("hero screen: R again frees it", hs._view == "pic" and hs._view3d == null)
	hs.close()
	hs.free()

func run() -> int:
	root = (Engine.get_main_loop() as SceneTree).root
	_fresh()
	t_hero_views()
	t_weapon_framing()
	t_weapon_tiers()
	t_screens()
	print("view3d_check: %d checks, %d failed" % [total, fails])
	return fails

func _init() -> void:
	pass
