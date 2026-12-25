class_name WorldPiece
extends Node3D
## A placed structure (gate, ship, tent, house...). Kits create one per landmark and fill in the handlers they support.
## The world calls these from the Director's events; unset handlers do nothing.

var piece_id := ""
var piece_type := ""
var team := -1
var burning := false
var broken := false
var is_open := false
var on_open: Callable = Callable()
var on_close: Callable = Callable()
var on_ignite: Callable = Callable()
var on_extinguish: Callable = Callable()
var on_break: Callable = Callable()
var on_team: Callable = Callable()

func open() -> void:
	if is_open:
		return
	is_open = true
	if on_open.is_valid():
		on_open.call()

func close() -> void:
	if not is_open:
		return
	is_open = false
	if on_close.is_valid():
		on_close.call()

func ignite() -> void:
	if burning:
		return
	burning = true
	if on_ignite.is_valid():
		on_ignite.call()

func extinguish() -> void:
	if not burning:
		return
	burning = false
	if on_extinguish.is_valid():
		on_extinguish.call()

func break_down() -> void:
	if broken:
		return
	broken = true
	if on_break.is_valid():
		on_break.call()

func set_team(t: int) -> void:
	team = t
	if on_team.is_valid():
		on_team.call(t)
