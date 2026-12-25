extends RefCounted
## gdsim script: dumps sample poses of every CrowdAnim clip as JSON, one file per family: [{"clip", "t", "k", "pose"}].
## A pose is what Rig.solve takes (joint angles in degrees, IK targets in metres, root space, +Z forward); the preview tool poses the soldier with it.
## gdsim writes no files outside user://, so the JSON goes to stdout between "@@FILE <path>" and "@@END" lines; split it with
##   python3 tools/check/gdsim.py tools/check/tests/ai_anim_dump.gd | python3 -I /tmp/ai_clips/split_dump.py /tmp/ai_clips
## /tmp/ai_clips/port/dump_json.py makes the same files without gdsim, from the Python mirror of crowd_anim.gd.

const FAMILIES := {"spear": "spear_", "blade": "blade_", "bow": "bow_", "any": "any_"}

func value(v: Variant) -> Variant:
	if v is Vector3:
		return [snappedf(v.x, 0.0001), snappedf(v.y, 0.0001), snappedf(v.z, 0.0001)]
	return snappedf(float(v), 0.0001)

func run() -> int:
	var a := CrowdAnim.new(false)
	for fam in FAMILIES:
		var rows := []
		for c in a.names:
			if not c.begins_with(FAMILIES[fam]):
				continue
			var l := a.length(c)
			var n := 8 if CrowdAnim.CLIPS[c][1] else 7
			for i in n:
				var k := float(i) / float(n if CrowdAnim.CLIPS[c][1] else n - 1)
				var p := a.pose_at(c, k * l)
				var out := {}
				for key in p:
					out[key] = value(p[key])
				rows.append({"clip": c, "t": snappedf(k * l, 0.001), "k": snappedf(k, 0.001), "pose": out})
		print("@@FILE /tmp/ai_clips/", fam, ".json")
		print(JSON.stringify(rows))
		print("@@END")
	return 0

func _init() -> void:
	pass
