import { wildHeroes } from './wild/heroes.ts'
import { orcHeroes, elfHeroes } from './wild/rosters.ts'
import { court } from './undead/index.ts'
import type { Faction } from './types.ts'
import type { HeroClass, HeroDef } from './types.ts'
import { humanHeroes } from './human/heroes.ts'
import { lords } from './undead/index.ts'
export type * from './types.ts'
export { HERO_CLASSES } from './human/heroes.ts'
export * from './damage.ts'
export * from './technology.ts'
export * from './registry.ts'
export const HERO_DEFS: Record<HeroClass, HeroDef> = { ...humanHeroes, ...lords, ...wildHeroes }

export const championsBySide: Record<Faction, readonly HeroClass[]> = {
  human: ['paladin', 'mountain_king', 'archmage', 'blood_mage'],
  undead: court,
  orc: orcHeroes,
  nightelf: elfHeroes,
}
