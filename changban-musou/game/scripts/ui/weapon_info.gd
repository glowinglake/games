class_name WeaponInfo
extends RefCounted
## Words and small drawings that the hero screen and the weapon screen share: element names and colors, the human text of each
## weapon skill (ARCHITECTURE section 5, numbers from INTERFACES section 3), and the colored letter discs.

## element -> [name, color, glyph (Chinese), letter]
const ELEMENTS := {
	"none": ["No element", Color(0.55, 0.52, 0.48), "無", "-"],
	"fire": ["Fire", Color(0.95, 0.38, 0.16), "火", "F"],
	"ice": ["Ice", Color(0.45, 0.80, 1.0), "冰", "I"],
	"lightning": ["Lightning", Color(0.98, 0.85, 0.25), "雷", "L"],
	"wind": ["Wind", Color(0.50, 0.88, 0.66), "風", "W"],
	"water": ["Water", Color(0.30, 0.50, 0.95), "水", "A"],
	"poison": ["Poison", Color(0.62, 0.82, 0.22), "毒", "P"],
	"light": ["Light", Color(1.0, 0.94, 0.68), "光", "H"],
	"dark": ["Dark", Color(0.58, 0.36, 0.78), "闇", "D"],
}

## element -> one line text about its effect on the hits of a weapon
const ELEMENT_TEXT := {
	"none": "Plain damage, no status effect.",
	"fire": "Hits can burn foes over time.",
	"ice": "Hits can freeze foes in place.",
	"lightning": "Hits can shock and stun foes.",
	"wind": "Hits throw foes back farther.",
	"water": "Hits can slow foes down.",
	"poison": "Hits can poison foes over time.",
	"light": "A pure edge with no status effect.",
	"dark": "A cursed edge with no status effect.",
}

## skill -> [name, one line effect, color, glyph (Chinese), letter]
const SKILLS := {
	"none": ["No skill", "A plain weapon with no special effect.", Color(0.55, 0.52, 0.48), "無", "-"],
	"fire": ["Searing Strike", "Hits may set foes on fire: light 20%, heavy 45%, Musou 80%.", Color(0.95, 0.38, 0.16), "火", "F"],
	"ice": ["Frost Touch", "Hits may freeze foes: light 20%, heavy 45%, Musou 80%.", Color(0.45, 0.80, 1.0), "冰", "I"],
	"lightning": ["Thunder Strike", "Hits may shock foes: light 20%, heavy 45%, Musou 80%.", Color(0.98, 0.85, 0.25), "雷", "L"],
	"wind": ["Gale Force", "Hits throw foes back 30% farther.", Color(0.50, 0.88, 0.66), "風", "W"],
	"poison": ["Venom", "Hits may poison foes: light 20%, heavy 45%, Musou 80%.", Color(0.62, 0.82, 0.22), "毒", "P"],
	"lifesteal": ["Life Drain", "You heal 4% of the damage you deal.", Color(0.85, 0.22, 0.32), "血", "V"],
	"musou_gain": ["Spirit Surge", "The Musou gauge fills 1.5 times faster.", Color(0.40, 0.62, 1.0), "氣", "M"],
	"attack_speed": ["Swift Strikes", "All attacks are 12% faster.", Color(0.95, 0.90, 0.60), "速", "S"],
	"range": ["Long Reach", "Attacks reach 15% farther.", Color(0.35, 0.80, 0.80), "遠", "R"],
	"guard_break": ["Guard Crusher", "Heavy attacks do 30 extra guard damage.", Color(0.95, 0.60, 0.25), "破", "G"],
	"armor": ["Iron Guard", "Take 15% less damage. Light hits do not stagger you.", Color(0.70, 0.74, 0.80), "甲", "A"],
	"critical_ko": ["Killing Edge", "12% chance to strike for 1.8 times damage.", Color(0.92, 0.30, 0.25), "殺", "K"],
	"wave_on_h4": ["Wave Cutter", "The fourth heavy attack also sends out a wave (60% damage).", Color(0.55, 0.85, 0.95), "波", "W"],
	"heal_on_ko": ["Spoils of War", "Heal 1.5 HP per soldier and 6 HP per officer defeated.", Color(0.55, 0.90, 0.55), "療", "H"],
}

static func element_info(el: String) -> Array:
	return ELEMENTS.get(el, ELEMENTS["none"])

static func element_name(el: String) -> String:
	return String(element_info(el)[0])

static func element_text(el: String) -> String:
	return String(ELEMENT_TEXT.get(el, ELEMENT_TEXT["none"]))

static func element_color(el: String) -> Color:
	var info := element_info(el)
	var c: Color = info[1]
	return c

## [name, one line effect] of a skill id. Unknown ids get a neutral text.
static func skill_text(skill: String) -> PackedStringArray:
	if not SKILLS.has(skill):
		return PackedStringArray([skill.replace("_", " ").capitalize(), "A special effect of this weapon."])
	var info: Array = SKILLS[skill]
	return PackedStringArray([String(info[0]), String(info[1])])

static func skill_color(skill: String) -> Color:
	var info: Array = SKILLS.get(skill, SKILLS["none"])
	var c: Color = info[2]
	return c

## The element that a weapon tier gives to a hero. Same rule as Fighter: the tier wins, then the hero, then an element skill.
static func tier_element(hero: Dictionary, tier: Dictionary) -> String:
	var el := String(tier.get("element", "none"))
	if el == "none":
		el = String(hero.get("element", "none"))
	if el == "none" and ["fire", "ice", "lightning", "wind", "poison"].has(String(tier.get("skill", "none"))):
		el = String(tier.get("skill", "none"))
	return el

static func numeral(i: int) -> String:
	return ["I", "II", "III", "IV"][clampi(i, 0, 3)]

## Letter of an element or a skill: the Chinese glyph when the font has it, else a Latin letter.
static func glyph(id: String, is_skill: bool) -> String:
	var info: Array = []
	if is_skill:
		info = SKILLS.get(id, SKILLS["none"])
	else:
		info = element_info(id)
	var g := String(info[3] if is_skill else info[2])
	var l := String(info[4] if is_skill else info[3])
	if g != "" and UiStyle.has_cjk() and UiStyle.font("title").has_char(g.unicode_at(0)):
		return g
	return l

## A round colored badge with one letter in it. dim = a grayed, empty look (a slot that does not apply).
static func disc(ci: CanvasItem, c: Vector2, r: float, col: Color, glyph_text: String, dim := false) -> void:
	var a := 0.4 if dim else 1.0
	ci.draw_circle(c + Vector2(1.5, 3.0), r + 1.5, Color(0, 0, 0, 0.5 * a))
	ci.draw_circle(c, r + 1.0, Color(UiStyle.BRONZE_LO.r, UiStyle.BRONZE_LO.g, UiStyle.BRONZE_LO.b, a))
	ci.draw_circle(c, r, UiStyle.with_a(col.darkened(0.55), a))
	ci.draw_circle(c + Vector2(0.0, -r * 0.06), r * 0.82, UiStyle.with_a(col, a))
	ci.draw_circle(c + Vector2(0.0, -r * 0.34), r * 0.5, Color(1, 1, 1, 0.16 * a))
	ci.draw_arc(c, r, 0.0, TAU, 32, UiStyle.with_a(UiStyle.BRONZE_HI, 0.85 * a), 1.6, true)
	if glyph_text == "":
		return
	var kind := "title" if glyph_text.unicode_at(0) >= 0x2E80 else "ui_bold"
	var sz := int(r * (1.2 if kind == "title" else 1.15))
	UiStyle.text(ci, kind, Vector2(c.x, c.y + sz * 0.34), glyph_text, sz, Color(0.08, 0.05, 0.03, a) if col.get_luminance() > 0.55 else Color(1, 0.97, 0.9, a), UiStyle.HALIGN_CENTER, r * 1.5)
