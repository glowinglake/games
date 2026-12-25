class_name UiSound
extends RefCounted
## UI sounds. App sets sfx to its own Sfx node. With no sfx (tests) nothing happens. Keys are audio's `ui_*` keys:
## ui_hover ui_click ui_confirm ui_back ui_error ui_tab ui_slider ui_toggle_on ui_toggle_off ui_page ui_scroll ui_select_hero ui_select_weapon
## ui_levelup ui_unlock ui_coin ui_buy ui_upgrade ui_equip ui_pause ui_resume ui_start_battle ui_map_move ui_map_select ui_dialog_tick
## ui_dialog_next ui_notify ui_warning ui_countdown ui_result_tick ui_rank_reveal ui_rank_s ui_save ui_typewriter

static var sfx: Node = null

static func play(key: String, db := 0.0) -> void:
	if sfx != null and is_instance_valid(sfx) and sfx.has_method("play"):
		sfx.call("play", key, db, 0.0)
