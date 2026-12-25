class_name UiItem
extends RefCounted
## One thing on a menu screen that can be focused, clicked, or activated. Its rect is in stage coordinates (1920x1080 design space).

var id := ""
var rect := Rect2()
## false = cannot be activated, but it can still be focused so that the player can read why (a locked hero shows how to unlock it).
var enabled := true
var focusable := true
var data: Variant = null
## Free to use by screens (for example "tab", "cell", "slider").
var group := ""

func _init(id_ := "", rect_ := Rect2(), enabled_ := true, data_: Variant = null) -> void:
	id = id_
	rect = rect_
	enabled = enabled_
	data = data_
