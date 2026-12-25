class_name Cb132Cycle
extends RefCounted

class A extends B:  # EXPECT: error cyclic-inheritance
	pass

class B extends A:  # ALLOW: error
	pass
