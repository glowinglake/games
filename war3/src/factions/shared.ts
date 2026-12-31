import { type ArmorType, type AttackType } from './types.ts'
// [hp, dmg, reach, footprint, gold, timber, build/train seconds]
export const stats = {
  keep: [1500, 0, 0, 57, 385, 205, 20],
  altar: [900, 0, 0, 38, 180, 50, 12],
  barracks: [850, 0, 0, 42, 160, 60, 10],
  mill: [600, 0, 0, 38, 120, 0, 9],
  blacksmith: [750, 0, 0, 38, 140, 60, 10],
  scout_tower: [300, 0, 0, 26, 30, 20, 5],
  tower: [510, 21, 147, 30, 70, 50, 7],
  cannon_tower: [600, 48, 168, 32, 170, 100, 10],
  arcane_tower: [500, 16, 158, 30, 70, 50, 7],
  vault: [550, 0, 0, 36, 130, 30, 8],
  sanctum: [750, 0, 0, 40, 150, 140, 11],
  workshop: [750, 0, 0, 40, 140, 140, 11],
  aviary: [850, 0, 0, 40, 140, 150, 12],
  farm: [500, 0, 0, 30, 80, 20, 6],
  mine: [1, 0, 0, 42, 0, 0, 0],
  grove: [1, 0, 0, 35, 0, 0, 0],
  hero: [570, 33, 22, 13, 0, 0, 10],
  worker: [96, 6, 14, 9, 75, 0, 5],
  militia: [220, 12, 15, 10, 0, 0, 0],
  guard: [210, 16, 15, 10, 135, 0, 6],
  archer: [145, 19, 125, 10, 155, 30, 7],
  knight: [430, 30, 18, 12, 245, 60, 10],
  priest: [135, 10, 130, 9, 135, 10, 7],
  sorceress: [145, 12, 130, 9, 155, 20, 8],
  breaker: [320, 18, 68, 10, 215, 30, 8],
  copter: [155, 13, 115, 11, 90, 30, 5],
  mortar: [195, 38, 195, 11, 180, 70, 9],
  tank: [480, 32, 24, 15, 195, 60, 11],
  ballista: [235, 24, 192, 14, 175, 65, 11],
  gryphon: [390, 34, 110, 12, 280, 70, 11],
  dragonhawk: [290, 20, 102, 11, 200, 30, 9],
  elemental: [320, 20, 72, 12, 0, 0, 0],
  phoenix: [580, 38, 125, 13, 0, 0, 0],
} as const

export type Kind = keyof typeof stats

export const foodCost: Record<Kind, number> = {
  keep: 0,
  altar: 0,
  barracks: 0,
  mill: 0,
  blacksmith: 0,
  scout_tower: 0,
  tower: 0,
  cannon_tower: 0,
  arcane_tower: 0,
  vault: 0,
  sanctum: 0,
  workshop: 0,
  aviary: 0,
  farm: 0,
  mine: 0,
  grove: 0,
  worker: 1,
  militia: 1,
  guard: 2,
  archer: 2,
  knight: 4,
  priest: 2,
  sorceress: 2,
  breaker: 3,
  copter: 1,
  mortar: 3,
  tank: 3,
  ballista: 3,
  gryphon: 4,
  dragonhawk: 3,
  elemental: 0,
  phoenix: 0,
  hero: 5,
}

export const unitMeta: Record<
  Kind,
  {
    armor: number
    armorType: ArmorType
    attackType: AttackType
    spread: number
    hitsAir?: boolean
    flying?: boolean
    str?: number
    agi?: number
    int?: number
  }
> = {
  keep: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  altar: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  barracks: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  mill: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  blacksmith: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  scout_tower: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  tower: { armor: 5, armorType: 'Fortified', attackType: 'Piercing', spread: 3, hitsAir: true },
  cannon_tower: { armor: 5, armorType: 'Fortified', attackType: 'Siege', spread: 8 },
  arcane_tower: { armor: 5, armorType: 'Fortified', attackType: 'Piercing', spread: 2, hitsAir: true },
  vault: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  sanctum: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  workshop: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  aviary: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  farm: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  mine: { armor: 0, armorType: 'Divine', attackType: '', spread: 0 },
  grove: { armor: 0, armorType: 'Fortified', attackType: '', spread: 0 },
  hero: { armor: 4, armorType: 'Hero', attackType: 'Hero', spread: 5, str: 22, agi: 14, int: 17 },
  worker: { armor: 0, armorType: 'Medium', attackType: 'Normal', spread: 1 },
  militia: { armor: 4, armorType: 'Heavy', attackType: 'Normal', spread: 2 },
  guard: { armor: 2, armorType: 'Heavy', attackType: 'Normal', spread: 2 },
  archer: { armor: 0, armorType: 'Medium', attackType: 'Piercing', spread: 3, hitsAir: true },
  knight: { armor: 5, armorType: 'Heavy', attackType: 'Normal', spread: 4 },
  priest: { armor: 0, armorType: 'Unarmored', attackType: 'Magic', spread: 2, hitsAir: true },
  sorceress: { armor: 0, armorType: 'Unarmored', attackType: 'Magic', spread: 2, hitsAir: true },
  breaker: { armor: 3, armorType: 'Medium', attackType: 'Normal', spread: 3 },
  copter: { armor: 2, armorType: 'Heavy', attackType: 'Piercing', spread: 2, hitsAir: true, flying: true },
  mortar: { armor: 0, armorType: 'Heavy', attackType: 'Siege', spread: 6 },
  tank: { armor: 4, armorType: 'Fortified', attackType: 'Siege', spread: 5 },
  ballista: { armor: 2, armorType: 'Heavy', attackType: 'Siege', spread: 6 },
  gryphon: { armor: 0, armorType: 'Light', attackType: 'Magic', spread: 6, hitsAir: true, flying: true },
  dragonhawk: {
    armor: 1,
    armorType: 'Light',
    attackType: 'Piercing',
    spread: 3,
    hitsAir: true,
    flying: true,
  },
  elemental: { armor: 2, armorType: 'Heavy', attackType: 'Piercing', spread: 4, hitsAir: true },
  phoenix: { armor: 1, armorType: 'Light', attackType: 'Magic', spread: 6, hitsAir: true, flying: true },
}

export type Recruit =
  | 'worker'
  | 'guard'
  | 'archer'
  | 'knight'
  | 'priest'
  | 'sorceress'
  | 'breaker'
  | 'copter'
  | 'mortar'
  | 'tank'
  | 'ballista'
  | 'gryphon'
  | 'dragonhawk'
  | 'hero'

export type Structure =
  | 'keep'
  | 'farm'
  | 'barracks'
  | 'mill'
  | 'blacksmith'
  | 'scout_tower'
  | 'tower'
  | 'altar'
  | 'vault'
  | 'sanctum'
  | 'workshop'
  | 'aviary'
