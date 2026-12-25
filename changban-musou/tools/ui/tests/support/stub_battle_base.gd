class_name StubBattleBase
extends Node
## Test double of Battle (docs/UI_CONTRACT.md section 1) without prepare_step(). StubBattle adds it, StubBattlePlain does not.
## App makes the instance itself, so the behaviour is set with the static members before: mode "" | "no_player" | "leak" | "stuck".

signal finished(result: Dictionary)
signal pause_requested()

static var mode := ""
static var leak_nodes := 60
## When set, setup() sends this text to AppLog, like an engine error while the battle loads.
static var log_line := ""
## Every instance in the order of creation.
static var made: Array = []

var cfg: Dictionary = {}
var player: Node = null
var director := StubDirector.new()
var pauses: Array = []
var ready_called := false
var exited := false

func _init() -> void:
	StubBattleBase.made.append(self)

func setup(c: Dictionary) -> void:
	cfg = c.duplicate()
	if log_line != "":
		AppLog.note(log_line)

func _build() -> void:
	if mode != "no_player" and player == null:
		player = Node.new()

func _ready() -> void:
	_build()
	ready_called = true
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if mode == "leak":
		for i in leak_nodes:
			get_tree().root.add_child(Node.new())

func _exit_tree() -> void:
	exited = true

func on_pause(p: bool) -> void:
	pauses.append(p)

## The last instance that App made, or null.
static func last() -> StubBattleBase:
	if made.is_empty():
		return null
	return made[made.size() - 1]
