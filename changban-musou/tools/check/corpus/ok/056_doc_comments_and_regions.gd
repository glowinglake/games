## A documented script.
## It has [b]BBCode[/b] in its description.
class_name Ok056Docs
extends RefCounted

#region Data
## The hit points.
var hp: int = 10
#endregion

## Heals by [param amount].
func heal(amount: int) -> void:
	hp += amount
