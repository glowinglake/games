class_name Ok036Kinds
extends RefCounted

enum Kind { A, B }

func f(k: Kind) -> int:
	match k:
		Kind.A:
			return 1
		Kind.B:
			return 2
	return 0
