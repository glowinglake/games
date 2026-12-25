class_name Cr004Self
extends RefCounted

func read() -> Variant:
	return self.missing_prop  # EXPECT: runtime unknown-member
