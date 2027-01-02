import { heroSide, house, type WildHero, type WildSide } from '../factions/wild/rosters.ts'
import { wildHeroes } from '../factions/wild/heroes.ts'
import { court, riteIcons, type Lord } from '../factions/undead/index.ts'
import type { Entity, HeroClass, Recruit } from '../game.ts'

export type Portrait =
  | Exclude<Recruit, 'hero'>
  | Exclude<HeroClass, Lord | WildHero>
  | 'militia'
  | 'elemental'
  | 'phoenix'
export const champions: HeroClass[] = ['paladin', 'mountain_king', 'archmage', 'blood_mage']

// Each id selects its own depth field and the same atlas cell as the command card.
export const ids = {
  worker: 0,
  guard: 1,
  archer: 2,
  ballista: 3,
  paladin: 4,
  mountain_king: 5,
  archmage: 6,
  blood_mage: 7,
  militia: 8,
  knight: 9,
  priest: 10,
  sorceress: 11,
  breaker: 12,
  copter: 13,
  mortar: 14,
  tank: 15,
  gryphon: 16,
  dragonhawk: 17,
  elemental: 18,
  phoenix: 19,
} as const satisfies Record<Portrait, number>

export const shades = [
  ...court,
  'worker',
  'guard',
  'archer',
  'knight',
  'priest',
  'sorceress',
  'breaker',
  'copter',
  'mortar',
  'tank',
  'ballista',
  'gryphon',
  'dragonhawk',
  'militia',
  'elemental',
  'phoenix',
] as const
export function shadeIndex(key: string) {
  return shades.findIndex((k) => k === key)
}
export function courtArt(el: HTMLElement, key: string) {
  const portrait = shadeIndex(key)
  const i = portrait < 0 ? riteIcons[key] : portrait
  if (i === undefined) return false
  const rows = portrait < 0 ? 8 : 5
  if (el.dataset.portrait === 'undead-' + key) return true
  el.dataset.portrait = 'undead-' + key
  el.style.backgroundImage = 'url(/art/' + (portrait < 0 ? 'rites' : 'undead') + '.webp)'
  el.style.backgroundSize = '400% ' + rows * 100 + '%'
  el.style.backgroundPosition = ((i % 4) * 100) / 3 + '% ' + (Math.floor(i / 4) * 100) / (rows - 1) + '%'
  return true
}
export function sheet(kind: Portrait) {
  const id = ids[kind]
  if (id < 3) return { file: 'icons.png', col: [3, 1, 2][id], row: 3, cols: 4, rows: 4 }
  if (id === 3) return { file: 'ballista.webp', col: 0, row: 0, cols: 1, rows: 1 }
  if (id < 8) return { file: 'lords.png', col: id % 2, row: Math.floor((id - 4) / 2), cols: 2, rows: 2 }
  return { file: 'roster.webp', col: id % 4, row: Math.floor((id - 8) / 4), cols: 4, rows: 3 }
}

export function portraitKind(u: Entity, champion: number) {
  return u.kind === 'hero' ? (u.heroClass ?? champions[champion]) : u.kind
}

export function staticPortrait(el: HTMLElement, key: string) {
  const side = heroSide(key)
  if (side) return wildArt(el, side, key)
  if (court.some((id) => id === key)) return courtArt(el, key)
  if (!Object.hasOwn(ids, key)) return false
  if (el.dataset.portrait === key) return true
  el.dataset.portrait = key
  const { file, col, row, cols, rows } = sheet(key as Portrait)
  el.style.backgroundImage = 'url(/art/' + file + ')'
  el.style.backgroundSize = cols * 100 + '% ' + rows * 100 + '%'
  el.style.backgroundPosition =
    (col * 100) / Math.max(1, cols - 1) + '% ' + (row * 100) / Math.max(1, rows - 1) + '%'
  return true
}

const creatures = [
  'worker',
  'guard',
  'archer',
  'knight',
  'priest',
  'sorceress',
  'breaker',
  'copter',
  'mortar',
  'tank',
  'ballista',
  'gryphon',
  'dragonhawk',
  'militia',
  'elemental',
  'phoenix',
]
const buildings = [
  'keep',
  'altar',
  'barracks',
  'mill',
  'blacksmith',
  'scout_tower',
  'tower',
  'cannon_tower',
  'arcane_tower',
  'vault',
  'sanctum',
  'workshop',
  'aviary',
  'farm',
  'keep_up',
  'reserve',
]
const entries = (side: WildSide) => ({
  portraits: [...house(side), ...creatures],
  icons: [...buildings, ...house(side).flatMap((id) => wildHeroes[id].spells.map((s) => s.id))],
})
export const atlases = { orc: entries('orc'), nightelf: entries('nightelf') }
export function wildArt(el: HTMLElement, side: WildSide, key: string) {
  const atlas = atlases[side]
  const cell = atlas.portraits.indexOf(key)
  const icon = cell < 0
  const aliases: Record<string, string> = {
    war_horn: 'reserve',
    dew_vial: 'reserve',
    drums: 'reserve',
    totem: 'feral_spirit',
    dew: 'reserve',
    thorns: 'entangling_roots',
    call_to_arms: 'militia',
    back_to_work: 'worker',
  }
  if (key === 'call_to_arms' || key === 'back_to_work') return wildArt(el, side, aliases[key])
  const i = icon ? atlas.icons.indexOf(aliases[key] ?? key) : cell
  if (i < 0) return false
  if (el.dataset.portrait === side + '-' + key) return true
  el.dataset.portrait = side + '-' + key
  const rows = icon ? 8 : 5
  el.style.backgroundImage = 'url(/art/' + side + (icon ? '-icons' : '') + '.webp)'
  el.style.backgroundSize = '400% ' + rows * 100 + '%'
  el.style.backgroundPosition = ((i % 4) * 100) / 3 + '% ' + (Math.floor(i / 4) * 100) / (rows - 1) + '%'
  return true
}

export const humanSpellIcons: Record<string, number> = {
  holy_light: 0,
  divine_shield: 1,
  devotion_aura: 2,
  resurrection: 3,
  blizzard: 4,
  water_elemental: 5,
  brilliance_aura: 6,
  mass_teleport: 7,
  storm_bolt: 8,
  thunder_clap: 9,
  bash: 10,
  avatar: 11,
  flame_strike: 12,
  banish: 13,
  siphon_mana: 14,
  phoenix_spell: 15,
}
export function humanSpellArt(el: HTMLElement, key: string) {
  const i = humanSpellIcons[key]
  if (i === undefined) return false
  if (el.dataset.portrait === 'human-spell-' + key) return true
  el.dataset.portrait = 'human-spell-' + key
  el.style.backgroundImage = 'url(/art/human-spells.webp)'
  el.style.backgroundSize = '400% 400%'
  el.style.backgroundPosition = ((i % 4) * 100) / 3 + '% ' + (Math.floor(i / 4) * 100) / 3 + '%'
  return true
}
