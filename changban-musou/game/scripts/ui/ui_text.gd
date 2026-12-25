class_name UiText
extends RefCounted
## Words of the menus: tips, names, number formats. Short English. Names follow the setting name_lang (both, en, cn).

const TIPS: Array[String] = [
	"Hold L when the musou bar is full. Every cast ends with your hero's own finisher.",
	"Dodge right before a hit lands to slip out of a combo.",
	"Capture a base to rally your allies and to shake enemy morale.",
	"Heavy attacks break a guard. Light attacks keep the chain alive.",
	"Officers wear their name over their head. Defeat them to turn a battle.",
	"A long chain raises your musou gain. Keep the chain running.",
	"Press Tab to lock on an officer. Press it again to let go.",
	"In 208, Zhao Yun carried the young heir Liu Shan out of Changban.",
	"At Red Cliffs in 208, a fire fleet decided the war on the Yangtze.",
	"At Guandu in 200, Cao Cao burned the grain at Wuchao and broke Yuan Shao.",
	"Lu Bu, the Flying General, held Hulao Gate against eighteen lords.",
	"At Xiaoyao Ford, Zhang Liao charged Sun Quan's camp with 800 men.",
	"Lu Xun burned Liu Bei's linked camps at Yiling in 222.",
	"Guan Yu flooded the plain at Fan Castle in 219 and took Yu Jin's army.",
	"Zhuge Liang died at the Wuzhang Plains in 234, facing Sima Yi.",
	"Spend gold at the armory. Each hero's weapon has four tiers.",
	"Allies fight better near a captured base.",
	"Archers are weak up close. Rush them.",
	"Block with the guard key to cut damage. A guard does not stop a heavy attack for long.",
	"Face forward with P to turn the camera behind you.",
	"Your hero levels up with every battle. Higher levels raise health and attack.",
	"Every battle has a quiet minute. Use it to find the next objective.",
	"Fire, ice, and lightning weapons change how a combo feels.",
	"Check the minimap. Objectives show as gold marks.",
]

const TIPS_CN: Array[String] = [
	"無雙槽蓄滿時按住 L。每次施展皆以該武將專屬終結技收尾。",
	"在敵人命中前一刻閃避，即可脫離連擊。",
	"奪取據點可振奮我軍士氣並動搖敵軍軍心。",
	"重攻擊可破除防禦；輕攻擊則可延續連擊。",
	"武將頭頂會顯示名號，擊破敵將往往能扭轉戰局。",
	"連擊數越高，無雙槽累積越快。保持進攻節奏吧。",
	"按 Tab 可鎖定敵將，再按一次解除鎖定。",
	"西元 208 年，趙雲於長坂坡單騎救出幼主劉禪。",
	"西元 208 年赤壁之戰，連環火船決戰長江之上。",
	"西元 200 年官渡之戰，曹操夜襲烏巢燒糧，擊潰袁紹。",
	"飛將呂布鎮守虎牢關，力敵十八路諸侯。",
	"逍遙津一戰，張遼率八百精騎直衝孫權中軍大營。",
	"西元 222 年夷陵之戰，陸遜火燒劉備連營。",
	"西元 219 年樊城之戰，關羽水淹七軍生擒于禁。",
	"西元 234 年，諸葛亮與司馬懿對峙五丈原，積勞病逝。",
	"在兵器庫花費軍餉，可為每位武將打造四階神兵。",
	"我軍在已佔領的據點附近作戰更為勇猛。",
	"弓兵近戰薄弱，應迅速貼身擊破。",
	"按住防禦鍵可減輕傷害，但無法長久抵擋重攻擊。",
	"按 P 可將鏡頭轉至角色正後方。",
	"每場戰役皆能提升武將等級，強化體力與攻擊力。",
	"每場戰役皆有短暫喘息之機，善用此時確認下一目標。",
	"火、冰、雷屬性兵器會賦予連擊截然不同的威力。",
	"多留意小地圖，目標皆以金色標記顯示。",
]

static func tip(i: int) -> String:
	var idx := posmod(i, TIPS.size())
	return pick(TIPS[idx], TIPS_CN[idx])

## [primary, secondary] for a name pair, by the setting name_lang. The secondary is "" unless both languages show.
static func names(en: String, cn: String) -> PackedStringArray:
	var lang := String(Profile.setting("name_lang"))
	var cjk := UiStyle.has_cjk() and cn != ""
	if lang == "cn" and cjk:
		return PackedStringArray([cn, ""])
	if lang == "both" and cjk:
		return PackedStringArray([en, cn])
	return PackedStringArray([en, ""])

## Single text string honoring name_lang (cn -> Chinese, en -> English, both -> Chinese when available, else English).
static func pick(en: String, cn: String) -> String:
	var lang := String(Profile.setting("name_lang"))
	if UiStyle.has_cjk() and cn != "" and (lang == "cn" or lang == "both"):
		return cn
	return en

## [primary, secondary] for prose (dialogue, stories, objectives): cn -> [cn, ""], en -> [en, ""], both -> [cn, en].
static func prose(en: String, cn: String) -> PackedStringArray:
	var lang := String(Profile.setting("name_lang"))
	var cjk := UiStyle.has_cjk() and cn != ""
	if lang == "cn" and cjk:
		return PackedStringArray([cn, ""])
	if lang == "both" and cjk:
		return PackedStringArray([cn, en])
	return PackedStringArray([en, ""])

## True when Chinese UI text should be displayed.
static func want_cn() -> bool:
	var lang := String(Profile.setting("name_lang"))
	return UiStyle.has_cjk() and (lang == "cn" or lang == "both")

static func hero_names(h: Dictionary) -> PackedStringArray:
	return names(String(h.get("name", "?")), String(h.get("name_cn", "")))

static func difficulty_name(d: String) -> String:
	if d == "easy":
		return "Easy"
	if d == "hard":
		return "Hard"
	if d == "nightmare":
		return "Nightmare"
	return "Normal"

static func difficulty_name_cn(d: String) -> String:
	if d == "easy":
		return "平易"
	if d == "hard":
		return "艱難"
	if d == "nightmare":
		return "夢魘"
	return "常規"

static func difficulty_desc(d: String) -> String:
	if d == "easy":
		return "Weaker enemies. For learning the moves."
	if d == "hard":
		return "Smarter, tougher officers. More damage taken."
	if d == "nightmare":
		return "Relentless officers. Little room for error."
	return "The intended battle."

static func difficulty_desc_cn(d: String) -> String:
	if d == "easy":
		return "敵軍較弱，適合熟悉操作與招式。"
	if d == "hard":
		return "敵將更為狡猾堅韌，承受傷害增加。"
	if d == "nightmare":
		return "敵將攻勢凌厲無情，容錯空間極小。"
	return "標準戰役體驗。"

static func difficulty_stars(d: String) -> int:
	return maxi(0, Profile.DIFFICULTIES.find(d)) + 1

static func kingdom_line(k: String) -> String:
	var lang := String(Profile.setting("name_lang"))
	var cjk := UiStyle.has_cjk()
	var en := "Wei" if k == "wei" else ("Shu" if k == "shu" else ("Wu" if k == "wu" else "Other"))
	var cn := "魏" if k == "wei" else ("蜀" if k == "shu" else ("吳" if k == "wu" else "群雄"))
	if lang == "cn" and cjk:
		return cn
	if lang == "both" and cjk:
		return en + "  " + cn
	return en

## "7:42" or "1:07:42".
static func time_text(seconds: float) -> String:
	var s := maxi(0, int(seconds))
	if s >= 3600:
		return "%d:%02d:%02d" % [floori(s / 3600.0), floori(s / 60.0) % 60, s % 60]
	return "%d:%02d" % [floori(s / 60.0), s % 60]

## 12345 -> "12,345".
static func num(n: int) -> String:
	var s := str(absi(n))
	var out := ""
	for i in s.length():
		if i > 0 and (s.length() - i) % 3 == 0:
			out += ","
		out += s[i]
	return ("-" if n < 0 else "") + out

## The year as text: 208 -> "AD 208".
static func year_text(y: int) -> String:
	return "AD %d" % y if y > 0 else ""

static func year_text_cn(y: int) -> String:
	return "西元 %d 年" % y if y > 0 else ""

## Key labels of a move id, for example L3 -> "J J J", H3 -> "J J K". Uses the bound keys of Controls.
static func move_keys(move_id: String) -> String:
	var l := _key_label("light", "J")
	var h := _key_label("heavy", "K")
	var jump := _key_label("jump", "Space")
	var dodge := _key_label("dodge", "Shift")
	var mu := _key_label("musou", "L")
	if move_id.length() == 2 and move_id.begins_with("L"):
		return " ".join(_rep(l, int(move_id.substr(1))))
	if move_id.length() == 2 and move_id.begins_with("H"):
		var parts := _rep(l, int(move_id.substr(1)) - 1)
		parts.append(h)
		return " ".join(parts)
	if move_id == "JL":
		return "%s, then %s" % [jump, l]
	if move_id == "JH":
		return "%s, then %s" % [jump, h]
	if move_id == "DA":
		return "%s, then %s" % [dodge, l]
	if move_id == "MU":
		return "%s (hold)" % mu
	if move_id == "MF":
		return "%s (ends the cast)" % mu
	return ""

static func _rep(s: String, n: int) -> PackedStringArray:
	var out := PackedStringArray()
	for i in n:
		out.append(s)
	return out

static func _key_label(action: String, fallback: String) -> String:
	# Controls.prompt joins the keyboard and mouse labels ("J / LMB"). A move list needs the first one only.
	var p := Controls.prompt(action).split(" / ")[0]
	return p if p != "" else fallback

# ---------------------------------------------------------------- game title (front screens: title, menu, credits, loading)

const GAME_TITLE := "BANNERS OF HAN"
const GAME_TITLE_CN := "漢末群雄"
const GAME_TAGLINE := "Three kingdoms. One age of war."
const VERSION := "1.0"
