class_name Ok004Loops
extends RefCounted

func run() -> int:
	var total := 0
	var arr: Array[int] = [1, 2, 3]
	for x: int in arr:
		total += x
	for i in range(0, 10, 2):
		total += i
	var d := {"a": 1, "b": 2}
	for k in d:
		total += d[k]
	for ch in "abc":
		total += ch.length()
	for j in 3:
		total += j
	return total
