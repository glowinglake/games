class_name Ok018Strings
extends RefCounted

func run(n: String) -> String:
	var a := "%d items" % 3
	var b := "%s: %.2f" % ["a", 1.5]
	var c := r"C:\dir\file"
	var d := """multi
line"""
	var e := 'single'
	var f: StringName = &"name"
	var g: NodePath = ^"Path/To"
	var h := "{x}".format({"x": 1})
	return a + b + c + d + e + str(f) + str(g) + h + n
