class_name StubScreen
extends UiScreen
## Test double of every screen of the protocol (docs/UI_KIT.md). App makes one instance for each screen class name.
## It records open(), close() and set_progress(), and send_go() / send_back() play the part of the player.

var opened := 0
var closed := 0
var ctx_log: Array = []
var progress := -1.0
var progress_text := ""
var progress_log: Array = []

func on_open() -> void:
	opened += 1
	ctx_log.append(ctx)

func close() -> void:
	closed += 1
	super.close()

func set_progress(p: float, text := "") -> void:
	progress = p
	progress_text = text
	progress_log.append(p)

func send_go(target: String, data := {}) -> void:
	go.emit(target, data)

func send_back() -> void:
	back_requested.emit()
