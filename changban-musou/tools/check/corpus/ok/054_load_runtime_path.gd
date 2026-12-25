class_name Ok054Load
extends RefCounted

func read(path: String) -> Resource:
	if not ResourceLoader.exists(path):
		return null
	var res: Resource = load(path)
	return res
