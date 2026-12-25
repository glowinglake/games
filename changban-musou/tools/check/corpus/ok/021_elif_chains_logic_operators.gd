class_name Ok021Logic
extends RefCounted

func grade(score: int, bonus: bool) -> String:
	if score >= 90 and not bonus:
		return "A"
	elif score >= 80 or (bonus && score >= 70):
		return "B"
	elif !bonus || score < 50:
		return "D"
	else:
		return "C"
