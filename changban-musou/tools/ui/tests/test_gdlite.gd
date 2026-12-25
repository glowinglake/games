extends RefCounted
## The translator itself: semantics that UI code relies on.

func test_int_division_truncates_toward_zero() -> void:
	check(7 / 2 == 3 and -7 / 2 == -3 and 7 / -2 == -3, "int / int")
	check(7 / 2.0 == 3.5 and 7.0 / 2 == 3.5, "float division")
	var a := 9
	a /= 2
	check(a == 4, "/= truncates")
	var p := Probe.new()
	check(p.half(3) == 1.0 and p.fhalf(3.0) == 1.5, "typed float returns")
	check(typeof(p.half(3)) == TYPE_FLOAT, "an int result of a -> float function becomes float")

func test_modulo_and_format() -> void:
	check(7 % 3 == 1 and -7 % 3 == -1 and 7 % -3 == 1, "int modulo has the sign of the left side")
	check("%d:%02d" % [7, 5] == "7:05", "format with array")
	check("%s|%5s|%-5s|" % ["a", "b", "c"] == "a|    b|c    |", "string padding")
	check("%.2f" % 3.14159 == "3.14" and "%d" % 3.9 == "3", "number formats")
	check("%s" % 1.0 == "1" and "%s" % 0.5 == "0.5", "floats print like Godot")
	check("%d%%" % 50 == "50%", "percent sign")
	check("%x" % 255 == "ff" and "%03d" % 7 == "007", "hex and zero pad")
	check("%s and %s" % [Vector2(1, 2), true] == "(1, 2) and true", "values in format")

func test_str_int_float_typeof() -> void:
	check(str(1.0) == "1" and str(0.5) == "0.5" and str(3) == "3" and str(-2.25) == "-2.25", "str of numbers")
	check(str(Vector2(1, 2)) == "(1, 2)" and str(true) == "true" and str(null) == "<null>", "str of values")
	check(str([1, "a", 2.5]) == "[1, \"a\", 2.5]", "str of arrays: %s" % str([1, "a", 2.5]))
	check(str({"a": 1}) == "{ \"a\": 1 }", "str of dictionaries")
	check(str(Color(1, 0.5, 0, 1)) == "(1, 0.5, 0, 1)", "str of colors")
	check(int(3.9) == 3 and int(-3.9) == -3 and int("42") == 42 and int("x") == 0 and int(true) == 1, "int()")
	check(float("2.5") == 2.5 and float(3) == 3.0, "float()")
	check(typeof(1) == TYPE_INT and typeof(1.0) == TYPE_FLOAT and typeof("a") == TYPE_STRING, "typeof numbers")
	check(typeof(true) == TYPE_BOOL and typeof(null) == TYPE_NIL and typeof([]) == TYPE_ARRAY and typeof({}) == TYPE_DICTIONARY, "typeof containers")
	check(typeof(Vector2()) == TYPE_VECTOR2 and typeof(Color()) == TYPE_COLOR and typeof(Rect2()) == TYPE_RECT2, "typeof value types")
	check(typeof(PackedStringArray()) == TYPE_PACKED_STRING_ARRAY, "typeof packed arrays")

func test_value_types_are_copied() -> void:
	var v1 := Vector2(1.0, 2.0)
	var v2 := v1
	v2.x = 3.0
	check(v1.x == 1.0 and v2.x == 3.0, "v2 = v1 copies")
	var r1 := Rect2(1, 2, 3, 4)
	var r2 := r1
	r2.position.x = 50.0
	check(r1.position.x == 1.0, "nested value type is copied")
	var p := Probe.new()
	var q := p.pos
	q.x = 100.0
	check(p.pos.x == 1.0, "a member is copied on assignment")
	var got := p.get_pos()
	got.y = 77.0
	check(p.pos.y == 2.0, "a returned member is copied")
	var arg := Vector2(5, 5)
	var res := p.mutate_param(arg)
	check(arg.x == 5.0 and res.x == 99.0, "parameters are copies")
	var list := [Vector2(1, 1), Vector2(2, 2)]
	check(p.loop_mutate(list) == 5.0 and list[0].x == 1.0, "loop variables are copies")
	var c := Color(0.1, 0.2, 0.3)
	var d := c
	d.r = 0.9
	check(c.r == 0.1, "colors are copied")
	var zero := Vector2.ZERO
	zero.x = 4.0
	check(Vector2.ZERO.x == 0.0, "constants are fresh each time")

func test_value_type_operators() -> void:
	check(Vector2(1, 2) + Vector2(3, 4) == Vector2(4, 6) and Vector2(1, 2) * 2 == Vector2(2, 4), "vector math")
	check(2 * Vector2(1, 2) == Vector2(2, 4) and Vector2(4, 2) / 2 == Vector2(2, 1), "scalar math")
	check(Vector2(3, 4).length() == 5.0 and Vector2(0, 0).normalized() == Vector2.ZERO, "length")
	check(Rect2(0, 0, 10, 10).get_center() == Vector2(5, 5) and Rect2(0, 0, 10, 10).end == Vector2(10, 10), "rect")
	check(Rect2(0, 0, 10, 10).has_point(Vector2(9.9, 9.9)) and not Rect2(0, 0, 10, 10).has_point(Vector2(10, 5)), "has_point is open at the end")
	check(Rect2(0, 0, 10, 10).grow(2) == Rect2(-2, -2, 14, 14), "grow")
	check(Color(1, 0, 0).lerp(Color(0, 0, 1), 0.5) == Color(0.5, 0, 0.5), "color lerp")
	check(Color.html("#ff8000").r == 1.0 and absf(Color.html("#ff8000").g - 0.502) < 0.01, "html color")
	check(Vector2i(3, 4) + Vector2i(1, 1) == Vector2i(4, 5) and Vector2i(7, 7) / 2 == Vector2i(3, 3), "Vector2i")
	check(Vector2(1.5, 2.5).floor() == Vector2(1, 2) and Vector2(-1.5, 2.5).round() == Vector2(-2, 3), "floor / round")
	var v := Vector2.ZERO
	check(not v and Vector2(0, 1), "truthiness")

func test_instances_do_not_share_state() -> void:
	var a := Probe.new()
	var b := Probe.new(10)
	a.items.append(99)
	a.table["k"] = 1
	a.pos.x = 8.0
	check(a.items == [3, 99] and b.items == [10], "each instance has its own array")
	check(a.table.size() == 1 and b.table.is_empty(), "and its own dictionary")
	check(b.pos.x == 1.0, "and its own vector")
	check(a.scale_f == 2.0 and typeof(a.scale_f) == TYPE_FLOAT, "float typed var converts an int default")
	check(a.label == "", "String default")
	check(Probe.K == 7 and Probe.NAMES == ["x", "y"], "constants")

func test_statics_and_enums() -> void:
	var a := Probe.new()
	var before := Probe.shared
	check(a.bump() == before + 1 and Probe.shared == before + 1, "static var from an instance method")
	Probe.shared = 40
	check(Probe.new().bump() == 41, "static var shared across instances")
	check(Probe.Mode.OFF == 0 and Probe.Mode.ON == 1 and Probe.Mode.AUTO == 5 and Probe.Mode.LATE == 6, "enum values")
	check(Probe.Mode.keys() == ["OFF", "ON", "AUTO", "LATE"], "enum keys")

func test_signals_and_default_arguments() -> void:
	var a := Probe.new()
	a.fire(5)
	a.fire(6)
	check(a.fired_log == [5, 6], "signal connected in _init")
	var seen := []
	a.fired.connect(func(v): seen.append(v * 2))
	a.fire(7)
	check(seen == [14] and a.fired_log == [5, 6, 7], "lambda connection")
	check(a.with_default() == [1] and a.with_default() == [1], "a default array is fresh for every call")
	var own := [0]
	a.with_default(own, 5)
	check(own == [0, 5], "a passed array is used by reference")

func test_match_and_lambdas() -> void:
	var p := Probe.new()
	check(p.classify(1) == "small" and p.classify(2) == "small", "multiple patterns")
	check(p.classify("hi") == "greeting" and p.classify(5) == "auto", "string and enum pattern")
	check(p.classify(2.5) == "float", "binding with a guard")
	check(p.classify("zzz") == "other:zzz", "binding")
	var sq := func(x): return x * x
	check(sq.call(4) == 16, "lambda call")
	var arr := [3, 1, 2]
	arr.sort_custom(func(a, b): return a > b)
	check(arr == [3, 2, 1], "sort_custom with a lambda")
	check([1, 2, 3, 4].filter(func(x): return x % 2 == 0) == [2, 4], "filter")
	check([1, 2, 3].map(func(x): return x + 1) == [2, 3, 4], "map")

func test_loops_and_control_flow() -> void:
	var s := 0
	for i in 5:
		s += i
	check(s == 10, "for over an int")
	var keys := ""
	for k in {"a": 1, "b": 2}:
		keys += k
	check(keys == "ab", "for over a dictionary gives keys")
	var chars := ""
	for ch in "xyz":
		chars += ch
	check(chars == "xyz", "for over a string")
	var tot := 0
	for i in range(10, 0, -3):
		tot += i
	check(tot == 10 + 7 + 4 + 1, "range with a step")
	var n := 0
	while true:
		n += 1
		if n < 3:
			continue
		if n >= 6:
			break
	check(n == 6, "while / continue / break")
	var x := 5
	var y := "big" if x > 3 else "small"
	check(y == "big", "ternary")
	check(not (x > 3 and x < 4) and (x == 5 or false), "and / or / not")
	check(3 in [1, 2, 3] and "a" in {"a": 1} and "ell" in "hello" and not (4 in [1]), "in")
	check((1 if x else 2) == 1, "truthy int")
	var empty := []
	check(not empty and not "" and not 0 and not null, "falsy values")
	check(x is int and "s" is String and [] is Array and {} is Dictionary and 1.5 is float and Vector2() is Vector2, "is")
	check(not (1 is float), "int is not float")

func test_string_and_array_methods() -> void:
	var s := "  Hello, World  "
	check(s.strip_edges() == "Hello, World" and s.strip_edges(false, true) == "  Hello, World", "strip_edges")
	check("a,b,,c".split(",").size() == 4 and "a,b,,c".split(",", false).size() == 3, "split")
	check("abc".substr(1) == "bc" and "abc".substr(1, 1) == "b" and "abc".left(2) == "ab" and "abc".right(2) == "bc", "substr left right")
	check("Hello".begins_with("He") and "Hello".ends_with("lo") and "Hello".to_upper() == "HELLO", "begins ends upper")
	check("abc".find("c") == 2 and "abc".find("z") == -1 and "a-b".replace("-", "+") == "a+b", "find replace")
	check("A".unicode_at(0) == 65 and "趙".unicode_at(0) == 0x8D99, "unicode_at")
	check("abc"[1] == "b" and "abc".length() == 3 and "abc".is_empty() == false, "index length")
	check("5".to_int() == 5 and "2.5".to_float() == 2.5 and "x".to_int() == 0, "to_int to_float")
	check(", ".join(PackedStringArray(["a", "b"])) == "a, b", "join")
	var a := [1, 2, 3]
	a.append(4)
	a.push_front(0)
	check(a == [0, 1, 2, 3, 4] and a.size() == 5 and a.back() == 4 and a.front() == 0, "append push_front back front")
	check(a.pop_back() == 4 and a.pop_front() == 0 and a == [1, 2, 3], "pops")
	a.insert(1, 9)
	a.erase(2)
	check(a == [1, 9, 3] and a.find(9) == 1 and a.has(3) and not a.has(7), "insert erase find has")
	var b := a.duplicate()
	b.append(5)
	check(a.size() == 3 and b.size() == 4, "duplicate")
	a.resize(5)
	check(a.size() == 5 and a[4] == null, "resize")
	check([5, 3, 4].slice(1) == [3, 4] and [1, 2, 3, 4].slice(1, 3) == [2, 3], "slice")
	var d := {"a": 1}
	d["b"] = 2
	check(d.has("a") and d.get("z", 7) == 7 and d.keys() == ["a", "b"] and d.values() == [1, 2], "dictionary basics")
	d.erase("a")
	d.merge({"c": 3, "b": 20})
	check(d == {"b": 2, "c": 3}, "merge keeps existing keys without overwrite")
	check(d.size() == 2 and not d.is_empty(), "size")

func test_global_functions() -> void:
	check(clampi(5, 0, 3) == 3 and clampf(-1.0, 0.0, 1.0) == 0.0 and clamp(0.5, 0, 1) == 0.5, "clamp")
	check(maxi(2, 9) == 9 and mini(2, 9) == 2 and max(1, 2.5) == 2.5 and min(3, 1, 2) == 1, "min max")
	check(absf(-2.5) == 2.5 and absi(-3) == 3 and abs(-4) == 4 and sign(-3.0) == -1.0 and sign(5) == 1, "abs sign")
	check(floori(-1.5) == -2 and ceili(1.2) == 2 and roundi(2.5) == 3 and roundi(-2.5) == -3 and roundf(1.4) == 1.0, "rounding")
	check(typeof(floor(1.5)) == TYPE_FLOAT and floor(1.5) == 1.0, "floor returns a float")
	check(lerpf(0.0, 10.0, 0.25) == 2.5 and lerp(0, 10, 0.5) == 5.0, "lerp")
	check(smoothstep(0.0, 1.0, 0.5) == 0.5 and smoothstep(0.0, 1.0, 2.0) == 1.0, "smoothstep")
	check(fposmod(-0.5, 1.0) == 0.5 and posmod(-1, 3) == 2 and fmod(5.5, 2.0) == 1.5, "fposmod posmod fmod")
	check(snappedf(1.26, 0.25) == 1.25 and pow(2, 3) == 8.0 and sqrt(9.0) == 3.0, "snappedf pow sqrt")
	check(absf(deg_to_rad(180.0) - PI) < 0.0001 and absf(rad_to_deg(PI) - 180.0) < 0.0001 and TAU == 2.0 * PI, "angles")
	check(absf(linear_to_db(0.5) + 6.0206) < 0.001 and linear_to_db(0.0) == -INF, "linear_to_db")
	var r1 := randf()
	check(r1 >= 0.0 and r1 < 1.0 and randi() >= 0, "random")
	check(is_instance_valid(Control.new()) and not is_instance_valid(null), "is_instance_valid")
	check(KEY_A == 65 and KEY_SPACE == 32 and MOUSE_BUTTON_LEFT == 1 and OK == 0 and HORIZONTAL_ALIGNMENT_CENTER == 1, "constants")

func test_json_and_files() -> void:
	var txt := JSON.stringify({"b": [1, 2.5, "x", true, null], "a": {"n": 1}}, "\t")
	check(txt == "{\n\t\"a\": {\n\t\t\"n\": 1\n\t},\n\t\"b\": [\n\t\t1,\n\t\t2.5,\n\t\t\"x\",\n\t\ttrue,\n\t\tnull\n\t]\n}", "stringify with indent: %s" % txt)
	var back: Variant = JSON.parse_string(txt)
	check(back is Dictionary and back["b"][0] == 1.0 and typeof(back["b"][0]) == TYPE_FLOAT, "all numbers parse to float")
	var j := JSON.new()
	check(j.parse("{bad") != OK and j.parse("[1, 2]") == OK and j.data == [1.0, 2.0], "JSON.new().parse")
	check(JSON.parse_string("nope") == null, "parse_string returns null on error")
	var f := FileAccess.open("user://gdlite_test.txt", FileAccess.WRITE)
	f.store_string("line1\nline2")
	f.close()
	check(FileAccess.file_exists("user://gdlite_test.txt") and FileAccess.get_file_as_string("user://gdlite_test.txt") == "line1\nline2", "write and read a file")
	check(FileAccess.open("user://does_not_exist.txt", FileAccess.READ) == null and FileAccess.get_open_error() != OK, "missing file")
	check(DirAccess.copy_absolute("user://gdlite_test.txt", "user://gdlite_copy.txt") == OK and FileAccess.file_exists("user://gdlite_copy.txt"), "copy")
	check(DirAccess.rename_absolute("user://gdlite_copy.txt", "user://gdlite_moved.txt") == OK and not FileAccess.file_exists("user://gdlite_copy.txt"), "rename")
	check(DirAccess.remove_absolute("user://gdlite_moved.txt") == OK and DirAccess.remove_absolute("user://gdlite_moved.txt") != OK, "remove")
	check(not ResourceLoader.exists("res://assets/ui/portraits/nobody.png") and Image.load_from_file("res://assets/ui/portraits/nobody.png") == null, "missing resources")
	check(not FileAccess.file_exists("res://assets/ui/portraits/nobody.png"), "missing file in res://")

func test_game_data_fixtures() -> void:
	check(GameData.hero_ids().size() == 36 and GameData.hero_ids("shu").size() == 10 and GameData.hero_ids("other").size() == 6, "hero ids")
	check(GameData.campaign_ids().size() == 10 and GameData.campaign_ids()[3] == "changban", "campaign ids")
	var h := GameData.hero("zhou_yu")
	check(h["name"] == "Zhou Yu" and h["moves"].size() == 15 and h["kingdom"] == "wu", "hero data")
	check(GameData.weapon("zhou_yu")["tiers"].size() == 4 and GameData.campaign("changban")["year"] == 208, "weapon and campaign")
	check(GameData.hero("nobody").is_empty() and GameData.kingdom_of("lu_bu") == "other", "unknown and kingdom_of")
	check(GameData.color("#ff0000") == Color(1, 0, 0, 1) and GameData.color("main", {"main": "#00ff00"}).g == 1.0 and GameData.color("zz") == Color.WHITE, "color")
	check(GameData.v3([1, 2, 3]) == Vector3(1, 2, 3) and GameData.v3([4, 5]) == Vector3(4, 0, 5), "v3")
