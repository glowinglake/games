extends RefCounted
## gdsim test: CrowdAnim bakes its bone texture (needs Image and ImageTexture; skip it if gdsim has no engine stubs).
## Prints clips, rows and the texture size. Run: python3 tools/check/gdsim.py tools/check/tests/ai_anim_bake.gd

func run() -> int:
	var fails := 0
	var a := CrowdAnim.new(true)
	if a.texture == null:
		print("FAIL no texture")
		fails += 1
	else:
		var img := a.texture.get_image()
		if img.get_width() != a.rig.g.size() * 3:
			print("FAIL width ", img.get_width())
			fails += 1
		if img.get_height() != a.rows:
			print("FAIL height ", img.get_height(), " rows ", a.rows)
			fails += 1
	print("bake: %d clips, %d rows (limit 8192), %d bytes" % [a.names.size(), a.rows, a.rows * a.rig.g.size() * 3 * 16])
	return fails

func _init() -> void:
	pass
