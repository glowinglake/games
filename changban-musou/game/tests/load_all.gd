extends SceneTree
## Compiles every script with the real parser. Prints one line for each script that fails.
func _initialize() -> void:
	var bad := 0
	var stack := ["res://scripts"]
	while not stack.is_empty():
		var d: String = stack.pop_back()
		for s in DirAccess.get_directories_at(d):
			stack.append(d + "/" + s)
		for f in DirAccess.get_files_at(d):
			if f.ends_with(".gd"):
				var r = load(d + "/" + f)
				if r == null or not (r as GDScript).can_instantiate() and not (r as GDScript).is_abstract():
					bad += 1; print("BAD ", d, "/", f)
	print("load_all: ", bad, " bad")
	quit()
