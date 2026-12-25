class_name Cb177Enum
extends RefCounted

enum Mode { A = 1, B = 2 }

var mode: Mode  # EXPECT: warning enum-variable-without-default
