class_name AppLog
extends Logger
## Keeps the first errors of the engine log while a battle loads, so that App can show them on the error screen.
## The engine calls a Logger from any thread, so the list is behind a Mutex. begin() starts to record, end() stops (the lines stay).

const MAX_LINES := 5

static var _lock := Mutex.new()
static var _lines: Array[String] = []
static var _on := false
static var _logger: AppLog = null

## Adds the logger to the engine (once).
static func install() -> void:
	if _logger != null:
		return
	_logger = AppLog.new()
	OS.add_logger(_logger)

static func uninstall() -> void:
	if _logger == null:
		return
	OS.remove_logger(_logger)
	_logger = null
	_on = false

## Forgets the old lines and starts to record.
static func begin() -> void:
	_lock.lock()
	_lines.clear()
	_on = true
	_lock.unlock()

## Stops to record. The lines stay until begin() or clear().
static func end() -> void:
	_on = false

static func clear() -> void:
	_lock.lock()
	_lines.clear()
	_lock.unlock()

## Records one line when recording is on and the list is not full.
static func note(line: String) -> void:
	if not _on:
		return
	_lock.lock()
	if _lines.size() < MAX_LINES:
		_lines.append(line)
	_lock.unlock()

## The recorded lines, joined with new lines. "" when there are none.
static func text() -> String:
	_lock.lock()
	var s := "\n".join(_lines)
	_lock.unlock()
	return s

func _log_error(_function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool, error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
	if error_type == Logger.ERROR_TYPE_WARNING:
		return
	var msg := rationale if rationale != "" else code
	AppLog.note("%s (%s:%d)" % [msg, file.get_file(), line])
