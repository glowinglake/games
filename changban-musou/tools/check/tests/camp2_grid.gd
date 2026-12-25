extends SceneTree
## Prints an ASCII map of NavMap.is_free (. free, # blocked, ~ water) for a rectangle. Author: camp-2.
## args: id x0 z0 x1 z1 step
func _init() -> void:
	var a: PackedStringArray = OS.get_cmdline_user_args()
	var id := a[0]
	var core := BattleCore.new()
	var camp: Dictionary = GameData.campaign(id)
	core.setup({"campaign": id, "hero": str((camp["default_heroes"] as Array)[0]), "weapon": 0, "difficulty": "normal", "seed": 7, "no_intro": true})
	for gid in ["wuchao_gate", "wuchao_east", "north_postern", "guandu_east", "guandu_west", "baima_gate"]:
		core.nav.set_gate(gid, true)
	var x0 := float(a[1]); var z0 := float(a[2]); var x1 := float(a[3]); var z1 := float(a[4]); var st := float(a[5])
	var z := z0
	while z <= z1:
		var row := "%5.0f " % z
		var x := x0
		while x <= x1:
			var p := Vector2(x, z)
			row += "~" if core.nav.is_water(p) else ("." if core.nav.is_free(p, 0.5) else "#")
			x += st
		print(row)
		z += st
	quit(0)
