class_name Cb195Enum
extends RefCounted

enum E { A = B, B }  # EXPECT: error enum-misuse

var e: E = E.B
