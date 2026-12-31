import type { UpgradeId } from './types.ts'
import type { Kind, Recruit, Structure } from './shared.ts'
export type UnitType = {
  id: string
  damage?: number
  hp?: number
  reach?: number
  flying?: boolean
  hitsAir?: boolean
  drain?: number
  frost?: number
  sanctuary?: number
}
export const producer: Record<Recruit, Structure> = {
  worker: 'keep',
  hero: 'altar',
  guard: 'barracks',
  archer: 'barracks',
  knight: 'barracks',
  ballista: 'barracks',
  priest: 'sanctum',
  sorceress: 'sanctum',
  breaker: 'sanctum',
  copter: 'workshop',
  mortar: 'workshop',
  tank: 'workshop',
  gryphon: 'aviary',
  dragonhawk: 'aviary',
}
export const speeds: Partial<Record<Kind, number>> = {
  knight: 74,
  copter: 80,
  gryphon: 72,
  dragonhawk: 72,
  phoenix: 72,
  ballista: 36,
  tank: 36,
}

export const researchSite: Record<UpgradeId, Kind> = {
  meleeAtk: 'blacksmith',
  rangedAtk: 'blacksmith',
  plateArmor: 'blacksmith',
  leatherArmor: 'blacksmith',
  defend: 'barracks',
  longRifles: 'barracks',
  animalWar: 'barracks',
  lumber: 'mill',
  masonry: 'mill',
  priestTrain: 'sanctum',
  sorcTrain: 'sanctum',
  controlMagic: 'sanctum',
  flak: 'workshop',
  barrage: 'workshop',
  siegecraft: 'workshop',
  stormHammers: 'aviary',
}
