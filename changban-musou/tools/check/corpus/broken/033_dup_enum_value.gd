class_name Cb033Kinds
extends RefCounted

enum Kind { SPEAR, SWORD, SPEAR }  # EXPECT: error dup-decl

var kind: Kind = Kind.SPEAR
