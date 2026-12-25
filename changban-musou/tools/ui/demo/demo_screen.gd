class_name DemoScreen
extends UiScreen
## Kit demo: header, four buttons, a panel with a long paragraph, bars, stars, medals, key hints, a modal.

const LONG := "In the autumn of 208 Liu Biao died, and his son handed Jing Province to Cao Cao. Liu Bei fled south with his officers and a vast crowd of civilians who refused to be left behind. Cao Cao sent his fastest riders after them and caught the column at Changban. 趙雲單騎救主,張飛據水斷橋。"

var _labels := ["New Campaign", "Free Battle", "Armory and Heroes", "Settings"]
var _cn := ["征戰", "自由", "兵器", "設定"]

func on_open() -> void:
	backdrop = "ink"

func build() -> void:
	items.clear()
	for i in _labels.size():
		add_item("btn%d" % i, Rect2(96.0, 250.0 + i * 96.0, 620.0, 72.0), i != 2)
	add_item("cell", Rect2(800.0, 880.0, 120.0, 120.0))

func paint() -> void:
	screen_header("Kit Demo", "樣式", "Buttons, panels, bars, stars, medals and key hints")
	var k := ease_in(0.0, 0.5)
	for i in _labels.size():
		var it := item_by_id("btn%d" % i)
		if it != null:
			draw_button(it, _labels[i], _cn[i])
	UiStyle.panel(self, Rect2(800.0, 250.0, 1020.0, 360.0), "Briefing", UiStyle.BRONZE_MID)
	UiStyle.para(self, "ui", Rect2(832.0, 296.0, 956.0, 290.0), LONG, 26, UiStyle.PAPER, 1.4)
	UiStyle.text(self, "serif", Vector2(832.0, 660.0), "Health", 26, UiStyle.PAPER_DIM)
	UiStyle.bar(self, Rect2(1000.0, 640.0, 460.0, 22.0), 0.72 * k, Color(0.9, 0.25, 0.2), Color(0.5, 0.08, 0.06))
	UiStyle.text(self, "serif", Vector2(832.0, 712.0), "Musou", 26, UiStyle.PAPER_DIM)
	UiStyle.bar(self, Rect2(1000.0, 692.0, 460.0, 22.0), 0.35 * k, Color(0.4, 0.75, 1.0), Color(0.1, 0.3, 0.6))
	UiStyle.text(self, "serif", Vector2(832.0, 764.0), "Attack", 26, UiStyle.PAPER_DIM)
	UiStyle.compare_bar(self, Rect2(1000.0, 744.0, 460.0, 22.0), 62.0, 80.0, 100.0)
	UiStyle.text(self, "serif", Vector2(832.0, 818.0), "Rating", 26, UiStyle.PAPER_DIM)
	UiStyle.stars(self, 1000.0, 806.0, 4, 5)
	UiStyle.seal(self, Vector2(1580.0, 700.0), 84.0, "蜀")
	var ranks := ["S", "A", "B", "C"]
	for i in ranks.size():
		UiStyle.medal(self, Vector2(1010.0 + i * 130.0, 940.0), 46.0, ranks[i], t)
	UiStyle.text(self, "ui", Vector2(1600.0, 940.0), "Right aligned", 24, UiStyle.PAPER, UiStyle.HALIGN_RIGHT)
	UiStyle.text(self, "title", Vector2(1600.0, 990.0), "趙子龍", 44, UiStyle.GOLD, UiStyle.HALIGN_RIGHT, -1.0, 3, 2)
	UiStyle.text(self, "serif", Vector2(96.0, 660.0), "A very long label that must be shrunk and then cut with an ellipsis", 30, UiStyle.PAPER, UiStyle.HALIGN_LEFT, 560.0)
	UiStyle.divider(self, 96.0, 716.0, 700.0)
	var c := item_by_id("cell")
	if c != null:
		UiStyle.focus_box(self, c.rect, t)
	UiStyle.kingdom_cn("shu")
	footer_basic([[UiNav.glyph("alt"), "Details"], [UiNav.glyph("tab"), "Tabs"]])

func on_item(id: String, _it: UiItem) -> void:
	if id == "btn3":
		show_modal("quit", "Quit?", "Return to the title screen? Unsaved progress in this battle is lost.", "Yes", "No")
