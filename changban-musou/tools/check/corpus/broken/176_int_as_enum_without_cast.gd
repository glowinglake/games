class_name Cb176Enum
extends RefCounted

enum State { IDLE, RUN }

var state: State = 1  # EXPECT: warning int-as-enum-without-cast
