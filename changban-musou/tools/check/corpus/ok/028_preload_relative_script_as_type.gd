class_name Ok028Preload
extends RefCounted

const Helper = preload("support/helper.gd")

func make() -> int:
	var h: Helper = Helper.new()
	return h.double(4)
