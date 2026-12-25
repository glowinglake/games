class_name Cb141Level
extends RefCounted

enum Level { LOW = 1.5, HIGH = 2 }  # EXPECT: error enum-misuse

var level: Level = Level.HIGH
