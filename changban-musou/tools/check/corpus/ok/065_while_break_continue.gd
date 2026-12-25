class_name Ok065Loop
extends RefCounted

func run(limit: int) -> int:
	var i := 0
	var total := 0
	while i < limit:
		i += 1
		if i % 2 == 0:
			continue
		if i > 50:
			break
		total += i
	return total
