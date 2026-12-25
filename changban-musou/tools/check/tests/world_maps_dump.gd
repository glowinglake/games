extends RefCounted
## gdsim helper of tools/world (maps agent): runs the real WorldObstacles.compute on a map file and prints the result as one line "@@OBST <json>".
## Run: MAPS_DUMP=<json path> python3 -I tools/check/gdsim.py --project next/game tools/check/tests/world_maps_dump.gd
## The json may be a campaign, a maps_demo file ({map, bases, start}) or a bare map block. bases and start are copied into the map block
## (WorldObstacles reads map.bases / map.start for the "center" avoid rule).


func _plain(v: Variant) -> Variant:
	if v is Vector2:
		return [snappedf((v as Vector2).x, 0.0001), snappedf((v as Vector2).y, 0.0001)]
	if v is PackedVector2Array:
		var out: Array = []
		for q in v as PackedVector2Array:
			out.append([snappedf(q.x, 0.0001), snappedf(q.y, 0.0001)])
		return out
	if v is Array:
		var a: Array = []
		for e in v as Array:
			a.append(_plain(e))
		return a
	if v is Dictionary:
		var d := {}
		for k in v as Dictionary:
			d[k] = _plain((v as Dictionary)[k])
		return d
	if v is float:
		return snappedf(v as float, 0.0001)
	return v


func run() -> int:
	var path := OS.get_environment("MAPS_DUMP")
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		print("@@ERR cannot open ", path)
		return 1
	var d: Dictionary = JSON.parse_string(f.get_as_text())
	var m: Dictionary = d
	if d.has("map"):
		m = d["map"]
		if d.has("bases"):
			m["bases"] = d["bases"]
		if d.has("start"):
			m["start"] = d["start"]
	var r := WorldObstacles.compute(m)
	var items: Array = []
	for it in r["items"]:
		var i: Dictionary = it
		items.append({"kind": i["kind"], "type": i["type"], "id": i["id"], "pos": i["pos"], "circles": i["circles"], "segments": i["segments"]})
	var sc: Array = []
	for p in r["scatter"]:
		var pd: Dictionary = p
		sc.append([pd["type"], pd["pos"], pd["scale"], pd["yaw"]])
	var out := {"bounds": r["bounds"], "circles": r["circles"], "segments": r["segments"], "water": r["water"], "gates": r["gates"], "breaks": r["breaks"],
		"ids": r["ids"], "items": items, "scatter": sc, "cliffs": r["cliffs"]}
	print("@@OBST ", JSON.stringify(_plain(out)))
	return 0
