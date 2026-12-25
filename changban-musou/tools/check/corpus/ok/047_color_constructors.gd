class_name Ok047Colors
extends RefCounted

func run() -> Color:
	var a := Color("#ff0000")
	var b := Color.from_hsv(0.5, 1.0, 1.0)
	var c := Color(1, 0, 0, 0.5)
	var d := Color(Color.BLUE, 0.25)
	return a.lerp(b, 0.5).lerp(c, 0.5).lerp(d, 0.5)
