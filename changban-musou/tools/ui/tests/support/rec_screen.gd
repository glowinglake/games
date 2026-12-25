class_name RecScreen
extends UiScreen
## Test screen: items come from `cells` ([id, Rect2, enabled]) and every callback is recorded.

var cells: Array = []
var activated: Array = []
var disabled_hits: Array = []
var modal_answers: Array = []
var adjusts: Array = []
var focus_log: Array = []
var backs := 0

func build() -> void:
	for c in cells:
		add_item(String(c[0]), c[1], bool(c[2]))

func on_item(id: String, _it: UiItem) -> void:
	activated.append(id)

func on_disabled(id: String, _it: UiItem) -> void:
	disabled_hits.append(id)

func on_back() -> void:
	backs += 1

func on_modal(id: String, yes: bool) -> void:
	modal_answers.append([id, yes])

func on_adjust(id: String, dir: int) -> bool:
	adjusts.append([id, dir])
	return id == "slider"

func on_focus(id: String) -> void:
	focus_log.append(id)

## Test helper: 3 columns x 2 rows, ids a1 b1 c1 / a2 b2 c2.
func grid() -> void:
	cells = []
	for r in 2:
		for c in 3:
			cells.append(["%s%d" % [["a", "b", "c"][c], r + 1], Rect2(100.0 + c * 300.0, 100.0 + r * 200.0, 200.0, 100.0), true])
	size = Vector2(1920.0, 1080.0)
	rebuild()
