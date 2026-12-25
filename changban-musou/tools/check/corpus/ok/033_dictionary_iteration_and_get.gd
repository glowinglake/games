class_name Ok033Dict
extends RefCounted

func run(table: Dictionary) -> int:
	var total := 0
	for v in table.values():
		total += int(v)
	for k in table.keys():
		total += str(k).length()
	total += table.get("a", 0)
	if table.has("b"):
		total += 1
	return total
