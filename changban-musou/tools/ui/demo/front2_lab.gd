class_name FlagLab
extends UiScreen

func on_open() -> void:
	backdrop = "none"

func paint() -> void:
	draw_rect(Rect2(0, 0, 1920, 1080), Color(0.12, 0.05, 0.04))
	for i in 6:
		var x := 120.0 + i * 300.0
		UiBanner.flag(self, Vector2(x, 1000.0), 840.0, 172.0, 0.6 * i, UiBanner.CLOTH, UiBanner.TRIM, "漢", 1.0, Color(0, 0, 0, 0), stage.position)
