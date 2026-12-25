class_name Ok026Object
extends RefCounted

func run() -> String:
	var o: Object = Node.new()
	var cls := o.get_class()
	var has := o.has_method("queue_free")
	o.set("name", "n")
	var nm: Variant = o.get("name")
	o.call("queue_free")
	return "%s %s %s" % [cls, has, nm]
