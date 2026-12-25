extends SceneTree
## Largest damage that every enemy officer of every campaign can deal to a level-1 hero on normal, by static move data x the real
## Fighter formulas (Fighter._atk_total, player.dmg_in, player._def_total). One line per officer: biggest single hit and biggest move total
## (all hits of one move, once each) as a share of the hero hp. Owner: crowd.   Run: python3 tools/check/gdsim.py next/game/tests/crowd_hitscan.gd [-- hero]
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var hero := a[0] if a.size() > 0 else "zhao_yun"
	var ids := GameData.campaign_ids()
	for cid in ids:
		var camp := GameData.campaign(cid)
		for def in camp.get("officers", []):
			var team := str(def.get("team", "enemy"))
			if team != "enemy" and team != "1":
				continue
			var d: Dictionary = (def as Dictionary).duplicate(true)
			d["pos"] = [0.0, -40.0]
			d.erase("shield")
			d["arrive"] = "start"
			var ov := {"id": "arena", "order": 1, "title": "Arena", "year": 200, "place": "Nowhere", "kingdom": "shu", "default_heroes": [hero],
				"map": {"theme": "plains", "size": [160, 120], "seed": 3, "time": "dusk"}, "start": {"pos": [0, 30], "yaw": 180},
				"soldiers": {"enemy": 0, "ally": 0, "reserve": 10, "mix": {"spear": 1.0}}, "bases": [], "officers": [d],
				"objectives": [{"id": "o1", "text": "x", "type": "kos", "count": 100000, "main": true}], "lose": [{"type": "player_dead"}], "events": [],
				"rewards": {"gold": 1, "xp": 1}, "par": {"time": 300, "kos": 40}}
			var core := BattleCore.new()
			core.setup({"campaign": "arena", "hero": hero, "weapon": 0, "difficulty": "normal", "seed": 11, "no_intro": true, "mode": "campaign", "level": 1}, ov)
			var f: Fighter = null
			for x in core.fighters:
				if x.officer_id == str(d["id"]):
					f = x
			if f == null:
				print("HS|%s|%s|ERROR" % [cid, d["id"]])
				continue
			var p := core.player
			var best_hit := 0.0
			var best_hit_move := ""
			var best_move := 0.0
			var best_move_id := ""
			var moves: Dictionary = f.data.get("moves", {})
			for mid in moves:
				var m: Dictionary = moves[mid]
				var tot := 0.0
				for h in m.get("hits", []):
					var dm := float(h.get("dmg", 0.0)) * f._atk_total() * p.dmg_in / p._def_total()
					tot += dm
					if dm > best_hit:
						best_hit = dm
						best_hit_move = str(mid)
				if tot > best_move:
					best_move = tot
					best_move_id = str(mid)
			print("HS|%s|%s|%s|%s|lvl %.2f|atk %.2f|hit %.0f (%s) = %.0f%%|move %.0f (%s) = %.0f%%" % [cid, d["id"], "boss" if bool(d.get("boss", false)) else "off", f.hero_id, f.level, f._atk_total(), best_hit, best_hit_move, 100.0 * best_hit / p.hp_max, best_move, best_move_id, 100.0 * best_move / p.hp_max])
	quit(0)
