extends RefCounted
## UiText: number and time formats, names, key labels.

func test_time_text() -> void:
	check(UiText.time_text(0.0) == "0:00", "zero")
	check(UiText.time_text(462.0) == "7:42", "7:42")
	check(UiText.time_text(59.9) == "0:59", "rounds down")
	check(UiText.time_text(3600.0 + 7 * 60 + 42) == "1:07:42", "hours")
	check(UiText.time_text(-5.0) == "0:00", "negative")

func test_num() -> void:
	check(UiText.num(0) == "0" and UiText.num(12) == "12" and UiText.num(999) == "999", "small")
	check(UiText.num(1000) == "1,000" and UiText.num(12345) == "12,345" and UiText.num(1234567) == "1,234,567", "groups")
	check(UiText.num(-5) == "-5" and UiText.num(-12345) == "-12,345", "negative")

func test_year_and_difficulty() -> void:
	check(UiText.year_text(208) == "AD 208" and UiText.year_text(0) == "", "year")
	check(UiText.difficulty_name("hard") == "Hard" and UiText.difficulty_name("x") == "Normal", "names")
	check(UiText.difficulty_stars("easy") == 1 and UiText.difficulty_stars("nightmare") == 4 and UiText.difficulty_stars("zzz") == 1, "stars")
	check(UiText.difficulty_desc("normal") != UiText.difficulty_desc("hard"), "descriptions differ")

func test_tips() -> void:
	Profile.reset_memory()
	check(UiText.tip(0) == (UiText.TIPS_CN[0] if UiText.want_cn() else UiText.TIPS[0]), "tip 0")
	check(UiText.tip(UiText.TIPS.size()) == UiText.tip(0) and UiText.tip(-1) == (UiText.TIPS_CN[UiText.TIPS.size() - 1] if UiText.want_cn() else UiText.TIPS[UiText.TIPS.size() - 1]), "tips wrap around")

func test_names_follow_the_setting() -> void:
	Profile.path = "user://t_profile.json"
	Profile.reset_memory()
	check(UiText.names("Zhao Yun", "趙雲") == PackedStringArray(["趙雲", ""]), "default cn")
	Profile.set_setting("name_lang", "both")
	check(UiText.names("Zhao Yun", "趙雲") == PackedStringArray(["Zhao Yun", "趙雲"]), "both")
	Profile.set_setting("name_lang", "en")
	check(UiText.names("Zhao Yun", "趙雲") == PackedStringArray(["Zhao Yun", ""]), "en")
	Profile.set_setting("name_lang", "cn")
	check(UiText.names("Zhao Yun", "趙雲") == PackedStringArray(["趙雲", ""]), "cn")
	check(UiText.names("Zhao Yun", "") == PackedStringArray(["Zhao Yun", ""]), "no Chinese name")
	var h := UiText.hero_names(GameData.hero("zhao_yun"))
	check(h.size() == 2 and h[0] == "趙雲", "hero names from data")
	check(UiText.hero_names({}) == PackedStringArray(["?", ""]) or UiText.hero_names({})[0] == "?", "unknown hero")

func test_move_keys_use_the_prompts() -> void:
	check(UiText.move_keys("L1") == "J" and UiText.move_keys("L3") == "J J J", "light chain")
	check(UiText.move_keys("H1") == "K" and UiText.move_keys("H3") == "J J K", "heavy chain")
	check(UiText.move_keys("JL") == "Space, then J" and UiText.move_keys("JH") == "Space, then K", "air")
	check(UiText.move_keys("DA") == "Shift, then J", "dodge attack")
	check(UiText.move_keys("MU") == "L (hold)" and UiText.move_keys("MF") == "L (ends the cast)", "musou")
	check(UiText.move_keys("??") == "", "unknown")
