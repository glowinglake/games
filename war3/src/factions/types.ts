import type { WildHero, WildSide } from './wild/rosters.ts'
export type Faction = 'human' | 'undead' | WildSide
export type Lord = 'death_knight' | 'lich' | 'dreadlord' | 'crypt_lord'
export type AttackType = 'Normal' | 'Piercing' | 'Siege' | 'Magic' | 'Hero' | ''
export type ArmorType = 'Unarmored' | 'Light' | 'Medium' | 'Heavy' | 'Fortified' | 'Hero' | 'Divine'
export type HumanHero = 'paladin' | 'archmage' | 'mountain_king' | 'blood_mage'
export type HeroClass = HumanHero | Lord | WildHero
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
  | 'war_horn'
  | 'dew_vial'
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
