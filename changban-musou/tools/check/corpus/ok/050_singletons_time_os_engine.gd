class_name Ok050Singletons
extends RefCounted

func run() -> String:
	var t := Time.get_ticks_msec()
	var os_name := OS.get_name()
	var editor := Engine.is_editor_hint()
	var setting: Variant = ProjectSettings.get_setting("application/config/name", "x")
	return "%d %s %s %s" % [t, os_name, editor, setting]
