import type { AbilityId } from '../factions/abilities.ts'
import { type UnitId } from '../factions/roster.ts'
import { type Point } from '../navigation.ts'
import { type MapId } from '../maps.ts'
import { type Faction } from '../factions/undead/index.ts'
import { type HeroClass, type ItemId, type ItemSlot, type UpgradeId } from '../factions/index.ts'
import { type Kind, type Recruit, type Structure } from '../factions/shared.ts'

export const dt = 0.05
export type Difficulty = 'relaxed' | 'normal' | 'hard'
export type Order = 'idle' | 'walk' | 'march' | 'patrol' | 'hold' | 'attack' | 'gather' | 'build' | 'repair'
export type Spell = 'strike' | 'heal' | 'haste'

export type Zone = Point & {
  kind: 'blizzard' | 'flame_strike' | 'cloud' | 'flare'
  team: number
  r: number
  life: number
  total: number
  tickAcc: number
  dmg: number
}

export type Command =
  | { type: 'order'; order: Order; ids: number[]; p: Point; target?: number; enqueue?: boolean }
  | { type: 'talent'; skill: Spell }
  | { type: 'potion' }
  | { type: 'useItem'; slot: number; heroId?: number }
  | { type: 'buyItem'; shopId: number; heroId: number; item: ItemId }
  | { type: 'transferItem'; fromHeroId: number; toHeroId: number; slot: number }
  | { type: 'sellItem'; shopId: number; heroId: number; slot: number }
  | { type: 'dropItem'; heroId: number; slot: number }
  | { type: 'toggleAutocast'; ids: number[]; ability: 'heal' | 'slow' | 'inner_fire' }
  | { type: 'research' }
  | { type: 'startUpgrade'; id: number; upgrade: UpgradeId }
  | { type: 'upgradeBuilding'; id: number; to: 'keep2' | 'keep3' | 'tower' | 'cannon_tower' | 'arcane_tower' }
  | { type: 'place'; kind: Structure; id: number; p: Point }
  | { type: 'train'; id: number; kind: Recruit; heroClass?: HeroClass }
  | { type: 'summonHero'; id: number; heroClass: HeroClass }
  | { type: 'heroSpell'; heroId: number; slot: 0 | 1 | 2 | 3; p: Point; target?: number }
  | { type: 'learnSkill'; heroId: number; slot: 0 | 1 | 2 | 3 }
  | { type: 'unitAbility'; ids: number[]; ability: AbilityId; p?: Point; target?: number }
  | { type: 'cast'; skill: Spell; p: Point }
  | { type: 'rally'; id: number; p: Point; target?: number }
  | { type: 'cancel'; id: number; index?: number }
  | { type: 'cancelBuild'; id: number }

export const RULESET_VERSION = 1
export type RecordData = {
  version: number
  champion: number
  faction?: Faction
  rival?: Faction
  difficulty?: Difficulty
  map?: MapId
  commands: { tick: number; action: Command }[]
  length: number
}

export type Entity = Point & {
  id: number
  team: number
  unitId: UnitId
  faction: Faction
  frenzy: number
  undead: boolean
  manifesting?: boolean
  kind: Kind
  hp: number
  max: number
  r: number
  mobile: boolean
  flying: boolean
  spellImmune: boolean
  tier: 1 | 2 | 3
  heroClass?: HeroClass
  level: number
  xp: number
  mana: number
  maxMana: number
  points: number
  skillRanks: [number, number, number, number]
  skillCds: [number, number, number, number]
  items: (ItemSlot | null)[]
  timedLife: number
  stunTimer: number
  slowTimer: number
  banishTimer: number
  divineTimer: number
  avatarTimer: number
  innerFireTimer: number
  invisTimer: number
  polyTimer: number
  cloudTimer: number
  defending: boolean
  cooldown: number
  flash: number
  swing: number
  facing: number
  moving: boolean
  order: Order
  goal?: Point
  bridge?: Point
  target?: number
  focus?: number
  route: Point[]
  dest?: Point
  cargo: boolean
  work: number
  progress: number
  queue: { kind: Recruit; heroClass?: HeroClass; gold: number; wood: number }[]
  upgradingTo?: 'keep2' | 'keep3' | 'tower' | 'cannon_tower' | 'arcane_tower'
  researching?: UpgradeId
  researchLeft: number
  rally?: Point
  rallyTarget?: number
  home: Point
  camp?: number
  pending: { order: Order; p: Point; target?: number; bridge?: Point }[]
  goldLeft?: number
  mineWarned?: boolean
  autoCast?: { heal?: boolean; slow?: boolean; inner_fire?: boolean }
}

export type Effect = Point & {
  kind: string
  life: number
  total: number
  end?: Point
  label?: string
  launch?: number
  radius?: number
}

export const cost = { strike: 35, heal: 45, haste: 30 }
export const enemies = (a: Entity, b: Entity) =>
  a.team + b.team === 1 || (a.team + b.team === 3 && (a.team === 0 || b.team === 0))
export const camps = [
  { x: 310, y: 212 },
  { x: 404, y: 721 },
]
export const isResource = (u: Entity) => u.kind === 'mine' || u.kind === 'grove'
export const isDropoff = (u: Entity, lumber: boolean) => u.kind === 'keep' || (lumber && u.kind === 'mill')
export const pos = (p: Point) => ({ x: p.x, y: p.y })
