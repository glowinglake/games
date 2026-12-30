import { lords, type Lord } from './undead.ts'
// Declarative Warcraft III: The Frozen Throne — Human Alliance data definitions.
// Pure data + combat math (no DOM or Three.js dependencies).

export type AttackType = 'Normal' | 'Piercing' | 'Siege' | 'Magic' | 'Hero' | ''
export type ArmorType = 'Unarmored' | 'Light' | 'Medium' | 'Heavy' | 'Fortified' | 'Hero' | 'Divine'
export type HumanHero = 'paladin' | 'archmage' | 'mountain_king' | 'blood_mage'
export type HeroClass = HumanHero | Lord
export type UpgradeId =
  | 'meleeAtk'
  | 'rangedAtk'
  | 'plateArmor'
  | 'leatherArmor'
  | 'lumber'
  | 'masonry'
  | 'defend'
  | 'longRifles'
  | 'animalWar'
  | 'priestTrain'
  | 'sorcTrain'
  | 'controlMagic'
  | 'flak'
  | 'barrage'
  | 'siegecraft'
  | 'stormHammers'

export type ItemId =
  | 'soul_jar'
  | 'hp_potion'
  | 'mp_potion'
  | 'scroll_regen'
  | 'scroll_speed'
  | 'scroll_tp'
  | 'orb_fire'

export type ItemSlot = { id: ItemId; charges: number }

export type SpellDef = {
  id: string
  slot: 0 | 1 | 2 | 3
  key: string
  zh: string
  en: string
  mana: number
  cd: number
  range: number
  targeted: 'none' | 'point' | 'enemy' | 'ally' | 'any'
  passive?: boolean
  ultimate?: boolean
  maxRank: number
  descZh: string
  descEn: string
}

export type HeroDef = {
  id: HeroClass
  zh: string
  en: string
  traitZh: string
  traitEn: string
  hotkey: string
  str: number
  agi: number
  int: number
  strPerLv: number
  agiPerLv: number
  intPerLv: number
  hp: number
  mana: number
  dmg: number
  spread: number
  reach: number
  armor: number
  speed: number
  attackInterval: number
  ranged: boolean
  spells: [SpellDef, SpellDef, SpellDef, SpellDef]
}

export const HERO_CLASSES: HeroClass[] = ['archmage', 'mountain_king', 'paladin', 'blood_mage']

export const HERO_DEFS: Record<HeroClass, HeroDef> = {
  ...lords,
  paladin: {
    id: 'paladin',
    zh: '圣骑士',
    en: 'Paladin',
    traitZh: '圣光治疗 · 专注光环',
    traitEn: 'Holy Light healer · Devotion Aura',
    hotkey: 'p',
    str: 22,
    agi: 13,
    int: 17,
    strPerLv: 2.7,
    agiPerLv: 1.5,
    intPerLv: 1.8,
    hp: 650,
    mana: 255,
    dmg: 28,
    spread: 5,
    reach: 22,
    armor: 4,
    speed: 62,
    attackInterval: 1.05,
    ranged: false,
    spells: [
      {
        id: 'holy_light',
        slot: 0,
        key: 'q',
        zh: '圣光术',
        en: 'Holy Light',
        mana: 65,
        cd: 5,
        range: 195,
        targeted: 'any',
        maxRank: 3,
        descZh: '治疗友军 200/400/600 生命，或对亡灵造成一半伤害',
        descEn: 'Heal ally 200/400/600 HP, or deal half damage to Undead',
      },
      {
        id: 'divine_shield',
        slot: 1,
        key: 'w',
        zh: '圣盾术',
        en: 'Divine Shield',
        mana: 25,
        cd: 30,
        range: 0,
        targeted: 'none',
        maxRank: 3,
        descZh: '无敌 15/30/45 秒',
        descEn: 'Invulnerable for 15/30/45 seconds',
      },
      {
        id: 'devotion_aura',
        slot: 2,
        key: 'e',
        zh: '专注光环',
        en: 'Devotion Aura',
        mana: 0,
        cd: 0,
        range: 200,
        targeted: 'none',
        passive: true,
        maxRank: 3,
        descZh: '附近友军护甲 +2/+4/+6',
        descEn: 'Nearby allies gain +2/+4/+6 armor',
      },
      {
        id: 'resurrection',
        slot: 3,
        key: 'r',
        zh: '复活术',
        en: 'Resurrection',
        mana: 200,
        cd: 120,
        range: 185,
        targeted: 'none',
        ultimate: true,
        maxRank: 1,
        descZh: '6 级大招 · 复活附近阵亡友军并治疗全军',
        descEn: 'Lv 6 Ult · Revive fallen allies and restore nearby army',
      },
    ],
  },
  archmage: {
    id: 'archmage',
    zh: '大法师',
    en: 'Archmage',
    traitZh: '暴风雪 · 水元素 · 辉煌光环',
    traitEn: 'Blizzard · Water Elemental · Brilliance',
    hotkey: 'a',
    str: 14,
    agi: 17,
    int: 19,
    strPerLv: 1.8,
    agiPerLv: 1.0,
    intPerLv: 3.2,
    hp: 475,
    mana: 285,
    dmg: 24,
    spread: 4,
    reach: 135,
    armor: 3,
    speed: 68,
    attackInterval: 1.12,
    ranged: true,
    spells: [
      {
        id: 'blizzard',
        slot: 0,
        key: 'q',
        zh: '暴风雪',
        en: 'Blizzard',
        mana: 75,
        cd: 8,
        range: 225,
        targeted: 'point',
        maxRank: 3,
        descZh: '降下多波冰锥区域伤害 35/50/65 × 5 波',
        descEn: 'Summons 5 waves of ice shards (35/50/65 dmg/wave)',
      },
      {
        id: 'water_elemental',
        slot: 1,
        key: 'w',
        zh: '召唤水元素',
        en: 'Water Elemental',
        mana: 125,
        cd: 20,
        range: 90,
        targeted: 'none',
        maxRank: 3,
        descZh: '召唤水元素作战 45 秒（随等级增强）',
        descEn: 'Summon a Water Elemental for 45s (scales with rank)',
      },
      {
        id: 'brilliance_aura',
        slot: 2,
        key: 'e',
        zh: '辉煌光环',
        en: 'Brilliance Aura',
        mana: 0,
        cd: 0,
        range: 215,
        targeted: 'none',
        passive: true,
        maxRank: 3,
        descZh: '附近友军法力回复加速',
        descEn: 'Boosts mana regeneration of nearby allies',
      },
      {
        id: 'mass_teleport',
        slot: 3,
        key: 'r',
        zh: '群体传送',
        en: 'Mass Teleport',
        mana: 100,
        cd: 20,
        range: 2000,
        targeted: 'point',
        ultimate: true,
        maxRank: 1,
        descZh: '6 级大招 · 传送英雄与附近友军至友方建筑旁',
        descEn: 'Lv 6 Ult · Teleport hero & nearby army to friendly building',
      },
    ],
  },
  mountain_king: {
    id: 'mountain_king',
    zh: '山丘之王',
    en: 'Mountain King',
    traitZh: '风暴之锤 · 雷霆一击 · 天神下凡',
    traitEn: 'Storm Bolt · Thunder Clap · Avatar',
    hotkey: 'm',
    str: 24,
    agi: 11,
    int: 15,
    strPerLv: 3.0,
    agiPerLv: 1.5,
    intPerLv: 1.5,
    hp: 700,
    mana: 225,
    dmg: 32,
    spread: 6,
    reach: 22,
    armor: 5,
    speed: 58,
    attackInterval: 1.0,
    ranged: false,
    spells: [
      {
        id: 'storm_bolt',
        slot: 0,
        key: 'q',
        zh: '风暴之锤',
        en: 'Storm Bolt',
        mana: 75,
        cd: 9,
        range: 175,
        targeted: 'enemy',
        maxRank: 3,
        descZh: '掷出战锤造成 100/210/325 伤害并眩晕 3 秒',
        descEn: 'Throw hammer for 100/210/325 dmg and 3s stun',
      },
      {
        id: 'thunder_clap',
        slot: 1,
        key: 'w',
        zh: '雷霆一击',
        en: 'Thunder Clap',
        mana: 90,
        cd: 7,
        range: 0,
        targeted: 'none',
        maxRank: 3,
        descZh: '震击周围敌人 60/100/140 伤害并减速 5 秒',
        descEn: 'Slam ground for 60/100/140 AoE dmg and 5s slow',
      },
      {
        id: 'bash',
        slot: 2,
        key: 'e',
        zh: '重击',
        en: 'Bash',
        mana: 0,
        cd: 0,
        range: 0,
        targeted: 'none',
        passive: true,
        maxRank: 3,
        descZh: '攻击有 20/30/40% 概率额外伤害并眩晕目标',
        descEn: '20/30/40% chance on hit for bonus dmg and stun',
      },
      {
        id: 'avatar',
        slot: 3,
        key: 'r',
        zh: '天神下凡',
        en: 'Avatar',
        mana: 150,
        cd: 120,
        range: 0,
        targeted: 'none',
        ultimate: true,
        maxRank: 1,
        descZh: '6 级大招 · 20 秒内 +300 生命、+20 攻击、+5 护甲与魔免',
        descEn: 'Lv 6 Ult · 20s: +300 HP, +20 dmg, +5 armor, Spell Immune',
      },
    ],
  },
  blood_mage: {
    id: 'blood_mage',
    zh: '血魔法师',
    en: 'Blood Mage',
    traitZh: '烈焰风暴 · 放逐 · 凤凰',
    traitEn: 'Flame Strike · Banish · Phoenix',
    hotkey: 'b',
    str: 18,
    agi: 14,
    int: 19,
    strPerLv: 2.0,
    agiPerLv: 1.0,
    intPerLv: 3.0,
    hp: 550,
    mana: 285,
    dmg: 25,
    spread: 4,
    reach: 135,
    armor: 3,
    speed: 64,
    attackInterval: 1.08,
    ranged: true,
    spells: [
      {
        id: 'flame_strike',
        slot: 0,
        key: 'q',
        zh: '烈焰风暴',
        en: 'Flame Strike',
        mana: 125,
        cd: 10,
        range: 220,
        targeted: 'point',
        maxRank: 3,
        descZh: '点燃目标区域造成持续火焰伤害 45/75/105/秒',
        descEn: 'Ignite area for 45/75/105 burning dmg/s over 5s',
      },
      {
        id: 'banish',
        slot: 1,
        key: 'w',
        zh: '放逐',
        en: 'Banish',
        mana: 75,
        cd: 5,
        range: 185,
        targeted: 'enemy',
        maxRank: 3,
        descZh: '减速敌人 6/8/10 秒并使其承受 +66% 魔法伤害',
        descEn: 'Slow enemy 6/8/10s; takes +66% magic damage',
      },
      {
        id: 'siphon_mana',
        slot: 2,
        key: 'e',
        zh: '法力吸取',
        en: 'Siphon Mana',
        mana: 10,
        cd: 6,
        range: 185,
        targeted: 'enemy',
        maxRank: 3,
        descZh: '吸取目标生命与法力 60/100/140 并回复自身法力',
        descEn: 'Drain 60/100/140 energy & mana to restore your mana',
      },
      {
        id: 'phoenix',
        slot: 3,
        key: 'r',
        zh: '召唤凤凰',
        en: 'Phoenix',
        mana: 175,
        cd: 120,
        range: 140,
        targeted: 'none',
        ultimate: true,
        maxRank: 1,
        descZh: '6 级大招 · 召唤烈焰飞行凤凰作战 40 秒',
        descEn: 'Lv 6 Ult · Summon a blazing flying Phoenix for 40s',
      },
    ],
  },
}

export type UpgradeDef = {
  id: UpgradeId
  zh: string
  en: string
  key: string
  maxLevel: number
  gold: number
  goldStep: number
  wood: number
  woodStep: number
  time: number
  reqTier?: 1 | 2 | 3
  descZh: string
  descEn: string
}

export const UPGRADE_DEFS: Record<UpgradeId, UpgradeDef> = {
  meleeAtk: {
    id: 'meleeAtk',
    zh: '铁铸利剑',
    en: 'Iron Forged Swords',
    key: 's',
    maxLevel: 3,
    gold: 100,
    goldStep: 75,
    wood: 50,
    woodStep: 50,
    time: 12,
    descZh: '步兵、骑士、民兵攻击力 +3/级',
    descEn: '+3 melee damage per rank',
  },
  rangedAtk: {
    id: 'rangedAtk',
    zh: '黑火药',
    en: 'Black Gunpowder',
    key: 'g',
    maxLevel: 3,
    gold: 100,
    goldStep: 75,
    wood: 50,
    woodStep: 50,
    time: 12,
    descZh: '火枪手、迫击炮、飞行器、蒸汽坦克攻击 +3/级',
    descEn: '+3 ranged/siege damage per rank',
  },
  plateArmor: {
    id: 'plateArmor',
    zh: '铁甲护板',
    en: 'Iron Plating',
    key: 'p',
    maxLevel: 3,
    gold: 125,
    goldStep: 75,
    wood: 75,
    woodStep: 50,
    time: 12,
    descZh: '步兵、骑士、飞行器、蒸汽坦克护甲 +2/级',
    descEn: '+2 heavy/mechanical armor per rank',
  },
  leatherArmor: {
    id: 'leatherArmor',
    zh: '镶钉皮甲',
    en: 'Studded Leather Armor',
    key: 'a',
    maxLevel: 3,
    gold: 100,
    goldStep: 75,
    wood: 50,
    woodStep: 50,
    time: 12,
    descZh: '火枪手、迫击炮、狮鹫、龙鹰护甲 +2/级',
    descEn: '+2 light/air armor per rank',
  },
  lumber: {
    id: 'lumber',
    zh: '强化伐木',
    en: 'Improved Lumber Harvesting',
    key: 'l',
    maxLevel: 2,
    gold: 100,
    goldStep: 100,
    wood: 0,
    woodStep: 0,
    time: 10,
    reqTier: 2,
    descZh: '农民每次采集木材 +5',
    descEn: '+5 lumber carried per trip',
  },
  masonry: {
    id: 'masonry',
    zh: '强化石工',
    en: 'Improved Masonry',
    key: 'm',
    maxLevel: 3,
    gold: 100,
    goldStep: 50,
    wood: 50,
    woodStep: 25,
    time: 12,
    descZh: '所有己方建筑生命值 +20%、护甲 +1/级',
    descEn: '+20% building HP & +1 armor per rank',
  },
  defend: {
    id: 'defend',
    zh: '防御姿态',
    en: 'Defend',
    key: 'd',
    maxLevel: 1,
    gold: 150,
    goldStep: 0,
    wood: 100,
    woodStep: 0,
    time: 10,
    descZh: '步兵可开启防御姿态，减少 50% 穿刺伤害',
    descEn: 'Footmen can toggle Defend (-50% piercing dmg)',
  },
  longRifles: {
    id: 'longRifles',
    zh: '长管火枪',
    en: 'Long Rifles',
    key: 'l',
    maxLevel: 1,
    gold: 75,
    goldStep: 0,
    wood: 125,
    woodStep: 0,
    time: 10,
    reqTier: 2,
    descZh: '火枪手射程 +45',
    descEn: 'Riflemen gain +45 attack range',
  },
  animalWar: {
    id: 'animalWar',
    zh: '战兽训练',
    en: 'Animal War Training',
    key: 'a',
    maxLevel: 1,
    gold: 125,
    goldStep: 0,
    wood: 175,
    woodStep: 0,
    time: 12,
    reqTier: 3,
    descZh: '骑士、狮鹫、龙鹰生命值 +120',
    descEn: 'Knights, Gryphons & Dragonhawks +120 HP',
  },
  priestTrain: {
    id: 'priestTrain',
    zh: '牧师训练',
    en: 'Priest Training',
    key: 't',
    maxLevel: 2,
    gold: 100,
    goldStep: 0,
    wood: 50,
    woodStep: 100,
    time: 12,
    descZh: '解锁驱散魔法(1级)与心灵之火(2级)，并提高法力',
    descEn: 'Unlocks Dispel (Lv1) & Inner Fire (Lv2), +max mana',
  },
  sorcTrain: {
    id: 'sorcTrain',
    zh: '女巫训练',
    en: 'Sorceress Training',
    key: 'o',
    maxLevel: 2,
    gold: 100,
    goldStep: 0,
    wood: 50,
    woodStep: 100,
    time: 12,
    descZh: '解锁隐形术(1级)与变形术(2级)，并提高法力',
    descEn: 'Unlocks Invisibility (Lv1) & Polymorph (Lv2), +max mana',
  },
  controlMagic: {
    id: 'controlMagic',
    zh: '魔法控制',
    en: 'Control Magic',
    key: 'g',
    maxLevel: 1,
    gold: 75,
    goldStep: 0,
    wood: 75,
    woodStep: 0,
    time: 10,
    reqTier: 3,
    descZh: '强化破法者法术窃取与法力反馈伤害',
    descEn: 'Empowers Spell Breaker Feedback & Spell Steal',
  },
  flak: {
    id: 'flak',
    zh: '高射炮弹',
    en: 'Flak Cannons',
    key: 'c',
    maxLevel: 1,
    gold: 100,
    goldStep: 0,
    wood: 150,
    woodStep: 0,
    time: 12,
    reqTier: 3,
    descZh: '飞行机器对空造成溅射伤害',
    descEn: 'Flying Machines deal splash damage vs air',
  },
  barrage: {
    id: 'barrage',
    zh: '弹幕齐射',
    en: 'Barrage',
    key: 'g',
    maxLevel: 1,
    gold: 50,
    goldStep: 0,
    wood: 150,
    woodStep: 0,
    time: 12,
    reqTier: 3,
    descZh: '蒸汽坦克同时发射火箭攻击周围敌军',
    descEn: 'Siege Engines fire anti-air & ground barrage rockets',
  },
  siegecraft: {
    id: 'siegecraft',
    zh: '攻城术',
    en: 'Siegecraft',
    key: 'b',
    maxLevel: 1,
    gold: 160,
    goldStep: 0,
    wood: 90,
    woodStep: 0,
    time: 15,
    descZh: '解锁弩炮与增强攻城伤害',
    descEn: 'Unlocks Ballistas and empowers siege craft',
  },
  stormHammers: {
    id: 'stormHammers',
    zh: '风暴之锤',
    en: 'Storm Hammers',
    key: 'h',
    maxLevel: 1,
    gold: 125,
    goldStep: 0,
    wood: 225,
    woodStep: 0,
    time: 12,
    descZh: '狮鹫骑士攻击额外弹射附近一个敌人',
    descEn: 'Gryphon attacks bounce to a nearby enemy',
  },
}

export type ItemDef = {
  id: ItemId
  zh: string
  en: string
  key: string
  gold: number
  reqTier: 1 | 2 | 3
  charges: number
  descZh: string
  descEn: string
}

export const ITEM_SHOP_ORDER: ItemId[] = [
  'scroll_regen',
  'hp_potion',
  'mp_potion',
  'scroll_speed',
  'scroll_tp',
  'orb_fire',
]

export const ITEM_DEFS: Record<ItemId, ItemDef> = {
  soul_jar: {
    id: 'soul_jar',
    zh: '封魂瓶',
    en: 'Soul Jar',
    gold: 95,
    key: 'j',
    reqTier: 1,
    charges: 1,
    descZh: '释放 3 个灵魂，最多储存 12 个',
    descEn: 'Release three souls into the Court reserve, up to 12.',
  },
  scroll_regen: {
    id: 'scroll_regen',
    zh: '恢复卷轴',
    en: 'Scroll of Regeneration',
    key: 'r',
    gold: 100,
    reqTier: 1,
    charges: 1,
    descZh: '治疗附近所有友军 140 点生命值',
    descEn: 'Heals all nearby allies for 140 HP',
  },
  hp_potion: {
    id: 'hp_potion',
    zh: '治疗药水',
    en: 'Potion of Healing',
    key: 'h',
    gold: 150,
    reqTier: 1,
    charges: 1,
    descZh: '立即恢复英雄 250 点生命值',
    descEn: 'Restores 250 HP to the Hero',
  },
  mp_potion: {
    id: 'mp_potion',
    zh: '法力药水',
    en: 'Potion of Mana',
    key: 'm',
    gold: 150,
    reqTier: 2,
    charges: 1,
    descZh: '立即恢复英雄 150 点法力值',
    descEn: 'Restores 150 Mana to the Hero',
  },
  scroll_speed: {
    id: 'scroll_speed',
    zh: '加速卷轴',
    en: 'Scroll of Speed',
    key: 's',
    gold: 75,
    reqTier: 1,
    charges: 1,
    descZh: '全军攻击速度大幅提升 10 秒',
    descEn: 'Hastes your army for 10 seconds',
  },
  scroll_tp: {
    id: 'scroll_tp',
    zh: '回城卷轴',
    en: 'Scroll of Town Portal',
    key: 't',
    gold: 250,
    reqTier: 2,
    charges: 1,
    descZh: '将英雄与附近友军传送回王城',
    descEn: 'Teleports Hero & nearby army to Town Hall',
  },
  orb_fire: {
    id: 'orb_fire',
    zh: '火焰之球',
    en: 'Orb of Fire',
    key: 'f',
    gold: 275,
    reqTier: 3,
    charges: 1,
    descZh: '被动：持有英雄攻击 +10，可对空并附加溅射火焰',
    descEn: 'Passive: +10 Hero dmg, hits air with fire splash',
  },
}

// Authentic Warcraft III attack-type vs armor-type damage multipliers.
const ARMOR_TABLE: Record<Exclude<AttackType, ''>, Record<ArmorType, number>> = {
  Normal: { Unarmored: 1.0, Light: 1.0, Medium: 1.5, Heavy: 1.0, Fortified: 0.7, Hero: 1.0, Divine: 0.05 },
  Piercing: { Unarmored: 1.5, Light: 2.0, Medium: 0.75, Heavy: 1.0, Fortified: 0.35, Hero: 0.5, Divine: 0.05 },
  Siege: { Unarmored: 1.5, Light: 1.0, Medium: 0.5, Heavy: 1.0, Fortified: 1.5, Hero: 0.5, Divine: 0.05 },
  Magic: { Unarmored: 1.0, Light: 1.25, Medium: 0.75, Heavy: 2.0, Fortified: 0.35, Hero: 0.5, Divine: 0.05 },
  Hero: { Unarmored: 1.0, Light: 1.0, Medium: 1.0, Heavy: 1.0, Fortified: 0.5, Hero: 1.0, Divine: 0.05 },
}

export function damageMultiplier(attack: AttackType, armor: ArmorType): number {
  if (!attack) return 1
  return ARMOR_TABLE[attack]?.[armor] ?? 1
}

export function armorFactor(armor: number): number {
  if (armor >= 0) return 1 - (armor * 0.06) / (1 + armor * 0.06)
  return 2 - Math.pow(0.94, -armor)
}
