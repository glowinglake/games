import { court, ritualRadius, soulCap, tombUpgrades, type Faction } from './undead.ts'
import { clamp, Navigation, distance, land, type Point } from './navigation.ts'
import {
  HERO_DEFS,
  ITEM_DEFS,
  UPGRADE_DEFS,
  armorFactor,
  damageMultiplier,
  type ArmorType,
  type AttackType,
  type HeroClass,
  type ItemId,
  type ItemSlot,
  type UpgradeId,
} from './human.ts'

export {
  HERO_CLASSES,
  HERO_DEFS,
  ITEM_DEFS,
  ITEM_SHOP_ORDER,
  UPGRADE_DEFS,
  type AttackType,
  type ArmorType,
  type HeroClass,
  type ItemId,
  type ItemSlot,
  type UpgradeId,
} from './human.ts'

export const dt = 0.05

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
  dragonhawk: { armor: 1, armorType: 'Light', attackType: 'Piercing', spread: 3, hitsAir: true, flying: true },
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
  | { type: 'research' }
  | { type: 'startUpgrade'; id: number; upgrade: UpgradeId }
  | { type: 'upgradeBuilding'; id: number; to: 'keep2' | 'keep3' | 'tower' | 'cannon_tower' | 'arcane_tower' }
  | { type: 'place'; kind: Structure; id: number; p: Point }
  | { type: 'train'; id: number; kind: Recruit; heroClass?: HeroClass }
  | { type: 'summonHero'; id: number; heroClass: HeroClass }
  | { type: 'heroSpell'; heroId: number; slot: 0 | 1 | 2 | 3; p: Point; target?: number }
  | { type: 'learnSkill'; heroId: number; slot: 0 | 1 | 2 | 3 }
  | { type: 'unitAbility'; ids: number[]; ability: string; p?: Point; target?: number }
  | { type: 'cast'; skill: Spell; p: Point }
  | { type: 'rally'; id: number; p: Point; target?: number }
  | { type: 'cancel'; id: number; index?: number }
  | { type: 'cancelBuild'; id: number }

export type RecordData = {
  champion: number
  faction?: Faction
  commands: { tick: number; action: Command }[]
  length: number
}

export type Entity = Point & {
  id: number
  team: number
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
  queue: Recruit[]
  queueHeroes: (HeroClass | undefined)[]
  upgradingTo?: 'keep2' | 'keep3' | 'tower' | 'cannon_tower' | 'arcane_tower'
  researching?: UpgradeId
  researchLeft: number
  rally?: Point
  rallyTarget?: number
  home: Point
  camp?: number
  pending: { order: Order; p: Point; target?: number; bridge?: Point }[]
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
export const isDropoff = (u: Entity, lumber: boolean) =>
  u.kind === 'keep' || (lumber && u.kind === 'mill')
export const pos = (p: Point) => ({ x: p.x, y: p.y })

const CHAMP_TO_HERO: HeroClass[] = ['paladin', 'mountain_king', 'archmage', 'blood_mage']
export class Game {
  tick = 0
  serial = 0
  units: Entity[] = []
  nav = new Navigation()
  effects: Effect[] = []
  zones: Zone[] = []
  deadAllies: { kind: Kind; x: number; y: number }[] = []
  gold = 500
  wood = 150
  research = 0
  upgrades: Record<UpgradeId, number> = {
    meleeAtk: 0,
    rangedAtk: 0,
    plateArmor: 0,
    leatherArmor: 0,
    lumber: 0,
    masonry: 0,
    defend: 0,
    longRifles: 0,
    animalWar: 0,
    priestTrain: 0,
    sorcTrain: 0,
    controlMagic: 0,
    flak: 0,
    barrage: 0,
    siegecraft: 0,
    stormHammers: 0,
  }
  heroSummoned = false
  heroDead = false
  // Per-hero persistence across death/revival
  heroRecords = new Map<
    HeroClass,
    { level: number; xp: number; points: number; skillRanks: [number, number, number, number]; items: (ItemSlot | null)[]; dead: boolean; maxMana: number; maxHp: number }
  >()
  // Fallback legacy items/stats for primary hero when not yet summoned
  private _items: (ItemSlot | null)[] = [null, null, null, null, null, null]
  private _fallbackLevel = 1
  private _fallbackXp = 0
  private _fallbackMana = 150
  private _fallbackPoints = 1
  private _fallbackRanks: [number, number, number, number] = [1, 1, 1, 0]
  private _fallbackCds: [number, number, number, number] = [0, 0, 0, 0]
  kills = 0
  enemyGold = 60
  enemyWood = 30
  nextRaid = 3000
  raids = 0
  haste = 0
  result = '' as '' | 'win' | 'loss'
  history: RecordData
  message = ''
  sound = (_name: string) => {}

  // Compatibility getters forwarding to primary player Hero
  get heroes() {
    return this.units.filter((u) => u.team === 0 && u.kind === 'hero' && u.hp > 0)
  }
  get hero() {
    return this.heroes[0]
  }
  get level() {
    return this.hero?.level ?? this._fallbackLevel
  }
  set level(v: number) {
    if (this.hero) this.hero.level = v
    this._fallbackLevel = v
  }
  get xp() {
    return this.hero?.xp ?? this._fallbackXp
  }
  set xp(v: number) {
    if (this.hero) this.hero.xp = v
    this._fallbackXp = v
  }
  get mana() {
    return this.hero?.mana ?? this._fallbackMana
  }
  set mana(v: number) {
    if (this.hero) this.hero.mana = clamp(v, 0, this.hero.maxMana)
    this._fallbackMana = clamp(v, 0, 285)
  }
  get points() {
    return this.hero?.points ?? this._fallbackPoints
  }
  set points(v: number) {
    if (this.hero) this.hero.points = v
    this._fallbackPoints = v
  }
  get ranks() {
    const r = this.hero?.skillRanks ?? this._fallbackRanks
    return { strike: r[0], heal: r[1], haste: r[2] }
  }
  get cds() {
    const c = this.hero?.skillCds ?? this._fallbackCds
    return { strike: c[0], heal: c[1], haste: c[2] }
  }
  get items(): (ItemSlot | null)[] {
    return this.hero?.items ?? this._items
  }
  get potions(): number {
    return this.items.reduce((n, s) => n + (s?.id === 'hp_potion' ? s.charges : 0), 0)
  }
  get maxTier(): 1 | 2 | 3 {
    let tier: 1 | 2 | 3 = 1
    for (const u of this.units) {
      if (u.team === 0 && u.kind === 'keep' && !u.progress && u.hp > 0 && u.tier > tier) {
        tier = u.tier
      }
    }
    return tier
  }
  get daylight() {
    return clamp(1.2 + Math.cos((this.time * Math.PI) / 100) * 1.6, 0, 1)
  }
  sight(u: Entity) {
    const base =
      u.kind === 'scout_tower'
        ? 340
        : u.kind === 'tower' || u.kind === 'cannon_tower' || u.kind === 'arcane_tower'
          ? 305
          : u.flying
            ? 280
            : u.mobile
              ? 223
              : 252
    if (u.undead && !this.legacy) return base * (1.08 - 0.08 * this.daylight)
    return base * (0.74 + 0.26 * this.daylight)
  }

  readonly faction: Faction
  readonly legacy: boolean
  souls = [0, 0]
  get undead() {
    return this.faction === 'undead'
  }
  get chosenHero() {
    return (
      (this.undead ? court : CHAMP_TO_HERO)[this.history.champion] ?? (this.undead ? 'regent' : 'paladin')
    )
  }
  constructor(champion = 0, showcase = false, faction: Faction | 'legacy' = 'human') {
    this.legacy = faction === 'legacy'
    this.faction = faction === 'undead' ? 'undead' : 'human'
    this.history = { champion, faction: this.legacy ? undefined : this.faction, commands: [], length: 0 }
    this.spawn('keep', 0, 361, 424)
    const mine = this.spawn('mine', 2, 145, 313)
    const grove = this.spawn('grove', 2, 189, 568)
    this.spawn('grove', 2, 547, 210)
    this.spawn('mine', 2, 492, 778)
    this.spawn('grove', 2, 1050, 774)
    this.spawn('mine', 2, 985, 295)
    // Rival base
    this.spawn('keep', 1, 1218, 444)
    this.spawn('barracks', 1, 1170, 578)
    this.spawn('tower', 1, 1071, 410)
    this.spawn('tower', 1, 1294, 563)
    this.spawn('tower', 1, 1332, 418)
    for (const [i, node] of this.units.filter((u) => isResource(u) && u.x > 850).entries()) {
      const worker = this.spawn('worker', 1, 1136 + i * 30, 441)
      this.assign(worker, 'gather', node, node.id)
    }
    for (let i = 0; i < 5; i++)
      this.spawn(i < 3 ? 'guard' : 'archer', 1, 1105 + i * 33, 488 + (i % 2) * 30)
    // Neutral creep camps
    camps.forEach((camp, i) => {
      for (let j = -1; j <= 1; j++) {
        const monster = this.spawn(
          j === 0 ? 'archer' : 'guard',
          3,
          camp.x + j * 30,
          camp.y + Math.abs(j) * 17,
        )
        monster.camp = i
        monster.hp = monster.max = j === 0 ? 135 : 165
      }
    })

    if (showcase) {
      this.spawn('barracks', 0, 488, 362)
      this.spawn('tower', 0, 243, 432)
      this.spawn('farm', 0, 319, 537)
      this.spawn('altar', 0, 455, 530)
      const h = this.spawnHeroEntity(this.chosenHero, 441, 471)
      h.items[0] = { id: 'hp_potion', charges: 1 }
      this.heroSummoned = true
      this.spawn('guard', 0, 481, 449)
      this.spawn('guard', 0, 486, 494)
      this.spawn('archer', 0, 401, 518)
      this.spawn('archer', 0, 375, 499)
      for (const [i, node] of [mine, mine, grove].entries()) {
        const u = this.spawn('worker', 0, 232 + i * 34, 344 + i * 55)
        this.assign(u, 'gather', node, node.id)
        u.work = i * 0.4
      }
    } else {
      // Both sides start with a hall and five idle workers in a playable skirmish.
      const starts: [number, number][] = [
        [288, 388],
        [278, 428],
        [295, 470],
        [338, 498],
        [395, 498],
      ]
      for (const [x, y] of starts) this.spawn('worker', 0, x, y)
    }
  }

  hasFinished(kind: Kind, minTier = 1) {
    return this.units.some(
      (u) => u.team === 0 && u.kind === kind && !u.progress && u.hp > 0 && u.tier >= minTier,
    )
  }

  buildingReq(kind: Structure): string {
    if (kind === 'sanctum') return this.maxTier >= 2 ? '' : 'tier2'
    if (kind === 'workshop')
      return this.maxTier >= 2 && this.hasFinished('blacksmith') ? '' : 'workshop'
    if (kind === 'aviary')
      return this.maxTier >= 3 && this.hasFinished('mill') ? '' : 'aviary'
    return ''
  }

  recruitReq(kind: Recruit): string {
    if (kind === 'ballista') return this.upgrades.siegecraft > 0 || this.research === -1 ? '' : 'research'
    if (kind === 'knight')
      return this.maxTier >= 3 && this.hasFinished('blacksmith') ? '' : 'knight'
    if (kind === 'tank') return this.maxTier >= 3 ? '' : 'tier3'
    return ''
  }

  heroCountAll(): number {
    if (this.undead) {
      // Dead lords retain their slot. Queuing a revival must not count it twice.
      const lords = new Set(this.heroRecords.keys())
      for (const u of this.units)
        if (!u.team && u.kind === 'altar') for (const id of u.queueHeroes) if (id) lords.add(id)
      return lords.size
    }
    const alive = this.heroes.length
    const queued = this.units.reduce(
      (n, u) => n + (u.team === 0 ? u.queue.filter((q) => q === 'hero').length : 0),
      0,
    )
    return alive + queued
  }

  heroReviveCost(heroClass?: HeroClass) {
    const hc = heroClass ?? this.chosenHero
    const rec = this.heroRecords.get(hc)
    const lv = rec?.level ?? this.level
    return 100 + lv * 25
  }

  buildTime(kind: Recruit, heroReviving = this.heroDead) {
    return kind === 'hero' ? (heroReviving ? 12 : 10) : stats[kind][6]
  }

  get revive(): number {
    const altar = this.units.find(
      (u) => u.team === 0 && u.kind === 'altar' && u.queue[0] === 'hero',
    )
    if (!altar) return 0
    return Math.max(0, this.buildTime('hero', this.heroDead) - altar.work)
  }

  get upkeep(): 'none' | 'low' | 'high' {
    const s = this.supply
    return s <= 50 ? 'none' : s <= 80 ? 'low' : 'high'
  }

  addItem(id: ItemId, count = 1, targetHero?: Entity) {
    const inv = targetHero?.items ?? this.hero?.items ?? this._items
    const existing = inv.find((s) => s?.id === id)
    if (existing && id !== 'orb_fire') {
      existing.charges += count
      return true
    }
    const idx = inv.findIndex((s) => !s)
    if (idx === -1) return false
    inv[idx] = { id, charges: count }
    return true
  }

  visible(u: Entity) {
    if (u.team === 0 || !u.mobile) return true
    // Invisible enemies require Arcane Tower true sight nearby
    if (u.invisTimer > 0) {
      const revealed = this.units.some(
        (v) => v.team === 0 && v.kind === 'arcane_tower' && !v.progress && distance(v, u) < 220,
      )
      if (!revealed) return false
    }
    if (this.units.some((v) => v.team === 0 && distance(v, u) < this.sight(v))) return true
    return this.zones.some((z) => z.kind === 'flare' && z.team === 0 && distance(z, u) < z.r)
  }

  get army() {
    return this.units.filter((u) => u.team === 0 && u.mobile && u.kind !== 'worker')
  }

  get capacity() {
    let cap = 0
    for (const u of this.units) {
      if (u.team !== 0 || u.progress || u.hp <= 0) continue
      if (u.kind === 'keep') cap += 12
      if (u.kind === 'farm') cap += 6
    }
    return cap
  }

  get supply() {
    let total = 0
    for (const u of this.units) {
      if (u.team !== 0 || u.hp <= 0) continue
      if (u.mobile) total += foodCost[u.kind]
      for (const q of u.queue) total += foodCost[q]
    }
    return total
  }

  get time() {
    return this.tick * dt
  }

  find(id?: number) {
    return this.units.find((u) => u.id === id && u.hp > 0)
  }

  private createEntity(kind: Kind, team: number, x: number, y: number): Entity {
    const [hp, , , r] = stats[kind]
    const mobile = !['keep', 'altar', 'barracks', 'mill', 'blacksmith', 'scout_tower', 'tower', 'cannon_tower', 'arcane_tower', 'vault', 'sanctum', 'workshop', 'aviary', 'farm', 'mine', 'grove'].includes(kind)
    const meta = unitMeta[kind]
    const undead = team === 0 ? this.undead : team === 1 && !this.undead
    const flying = !!meta.flying && !(undead && kind === 'phoenix')
    const p = mobile && !flying ? this.nav.nearest({ x, y }) : { x, y }
    const masonryBonus = !mobile && team === 0 ? 1 + this.upgrades.masonry * 0.2 : 1
    const animalBonus =
      team === 0 && this.upgrades.animalWar > 0 && ['knight', 'gryphon', 'dragonhawk'].includes(kind)
        ? 120
        : 0
    const maxHp = Math.round(hp * masonryBonus) + animalBonus
    const maxMana =
      kind === 'priest'
        ? 200 + (team === 0 ? this.upgrades.priestTrain * 100 : 0)
        : kind === 'sorceress'
          ? 200 + (team === 0 ? this.upgrades.sorcTrain * 100 : 0)
          : 0
    return {
      kind,
      team,
      undead,
      ...p,
      hp: maxHp,
      max: maxHp,
      r,
      id: ++this.serial,
      mobile,
      flying,
      spellImmune: kind === 'breaker' || kind === 'tank',
      tier: 1,
      level: 1,
      xp: 0,
      mana: maxMana,
      maxMana,
      points: 1,
      skillRanks: [1, 1, 1, 0],
      skillCds: [0, 0, 0, 0],
      items: [null, null, null, null, null, null],
      timedLife: 0,
      stunTimer: 0,
      slowTimer: 0,
      banishTimer: 0,
      divineTimer: 0,
      avatarTimer: 0,
      innerFireTimer: 0,
      invisTimer: 0,
      polyTimer: 0,
      cloudTimer: 0,
      defending: false,
      home: pos(p),
      pending: [],
      cooldown: 0,
      flash: 0,
      swing: 0,
      facing: team === 1 ? -1 : 1,
      moving: false,
      order: 'idle',
      route: [],
      work: 0,
      progress: 0,
      cargo: false,
      queue: [],
      queueHeroes: [],
      researchLeft: 0,
    }
  }

  spawn(kind: Kind, team: number, x: number, y: number) {
    const unit = this.createEntity(kind, team, x, y)
    this.units.push(unit)
    if (!unit.mobile) this.nav.block(unit, unit.r)
    return unit
  }

  spawnHeroEntity(heroClass: HeroClass, x: number, y: number) {
    const def = HERO_DEFS[heroClass]
    const h = this.createEntity('hero', 0, x, y)
    const rec = this.heroRecords.get(heroClass)
    h.heroClass = heroClass
    if (rec) {
      h.level = rec.level
      h.xp = rec.xp
      h.points = rec.points
      h.skillRanks = [...rec.skillRanks] as [number, number, number, number]
      h.items = rec.items.map((s) => (s ? { ...s } : null))
      h.max = h.hp = rec.maxHp
      h.maxMana = h.mana = rec.maxMana
      rec.dead = false
    } else {
      h.hp = h.max = def.hp
      h.maxMana = h.mana = def.mana
      h.skillRanks = [1, 0, 0, 0]
      h.points = 1
      this.heroRecords.set(heroClass, {
        level: 1,
        xp: 0,
        points: 1,
        skillRanks: [...h.skillRanks] as [number, number, number, number],
        items: h.items,
        dead: false,
        maxMana: def.mana,
        maxHp: def.hp,
      })
    }
    this.units.push(h)
    return h
  }

  effect(p: Point, kind: string, total = 0.55, label?: string, end?: Point, launch?: number) {
    this.effects.push({ ...pos(p), kind, total, life: total, label, launch, end: end && pos(end) })
  }

  assign(u: Entity, order: Order, p?: Point, target?: number) {
    u.order = order
    u.bridge = undefined
    u.goal = p && pos(p)
    u.target = target
    u.focus = undefined
    u.dest = undefined
    u.route = []
    u.work = 0
    if (order !== 'gather') u.cargo = false
  }

  valid(kind: Structure, p: Point) {
    const r = stats[kind][3]
    return (
      p.x < 635 &&
      [0, 1, 2, 3, 4, 5, 6, 7].every((i) =>
        land({ x: p.x + Math.cos((i * Math.PI) / 4) * r, y: p.y + Math.sin((i * Math.PI) / 4) * r }),
      ) &&
      this.units.every((u) => distance(p, u) > r + u.r + (u.mobile ? 0 : 18))
    )
  }

  pay(k: Kind) {
    const [, , , , gold, wood] = stats[k]
    if (this.gold < gold || this.wood < wood) return false
    this.gold -= gold
    this.wood -= wood
    return true
  }

  private rebuildNav() {
    this.nav = new Navigation()
    for (const u of this.units) if (!u.mobile && u.hp > 0) this.nav.block(u, u.r)
  }

  private upgradeCost(id: UpgradeId): [number, number, number] {
    const def = UPGRADE_DEFS[id]
    const lv = this.upgrades[id]
    return [def.gold + def.goldStep * lv, def.wood + def.woodStep * lv, def.time]
  }

  issue(a: Command, record = true): string {
    if (this.result) return 'ended'
    if (this.undead && (a.type === 'research' || a.type === 'talent' || a.type === 'cast')) return 'invalid'
    if (a.type === 'research') {
      if (this.research !== 0 || this.upgrades.siegecraft > 0) return 'invalid'
      if (this.gold < 160 || this.wood < 90) return 'funds'
      this.gold -= 160
      this.wood -= 90
      this.research = 15
    } else if (a.type === 'startUpgrade') {
      const b = this.find(a.id)
      if (!b || b.team !== 0 || b.progress || b.researching || b.upgradingTo) return 'invalid'
      if (
        this.undead &&
        (tombUpgrades[a.upgrade] !== b.kind ||
          this.units.some((v) => v.team === 0 && v.researching === a.upgrade))
      )
        return 'invalid'
      const def = UPGRADE_DEFS[a.upgrade]
      const cur = this.upgrades[a.upgrade]
      if (cur >= def.maxLevel) return 'invalid'
      if (def.reqTier && this.maxTier < def.reqTier) return 'tech'
      const [g, w, t] = this.upgradeCost(a.upgrade)
      if (this.gold < g || this.wood < w) return 'funds'
      this.gold -= g
      this.wood -= w
      b.researching = a.upgrade
      b.researchLeft = t
    } else if (a.type === 'upgradeBuilding') {
      const b = this.find(a.id)
      if (!b || b.team !== 0 || b.progress || b.upgradingTo || b.researching) return 'invalid'
      let g = 0,
        w = 0,
        time = 10
      if (a.to === 'keep2' && b.kind === 'keep' && b.tier === 1) {
        g = 320
        w = 210
        time = 22
      } else if (a.to === 'keep3' && b.kind === 'keep' && b.tier === 2) {
        g = 360
        w = 210
        time = 25
      } else if (a.to === 'tower' && b.kind === 'scout_tower') {
        g = 70
        w = 50
        time = 7
      } else if (a.to === 'arcane_tower' && b.kind === 'scout_tower') {
        g = 70
        w = 50
        time = 7
      } else if (a.to === 'cannon_tower' && b.kind === 'scout_tower') {
        if (!this.hasFinished('workshop')) return 'tech'
        g = 170
        w = 100
        time = 10
      } else return 'invalid'
      if (this.gold < g || this.wood < w) return 'funds'
      this.gold -= g
      this.wood -= w
      b.upgradingTo = a.to
      b.researchLeft = time
    } else if (a.type === 'buyItem') {
      const shop = this.find(a.shopId)
      const h = this.find(a.heroId)
      if (!shop || shop.kind !== 'vault' || shop.team !== 0 || shop.progress) return 'invalid'
      if (!h || h.team !== 0 || h.kind !== 'hero') return 'invalid'
      if (a.item === 'soul_jar' && !this.undead) return 'invalid'
      const def = ITEM_DEFS[a.item]
      if (this.maxTier < def.reqTier) return 'tech'
      if (this.gold < def.gold) return 'funds'
      if (!this.addItem(a.item, def.charges, h)) return 'invalid'
      this.gold -= def.gold
      this.sound('ready')
    } else if (a.type === 'talent') {
      const h = this.hero
      const idx = a.skill === 'strike' ? 0 : a.skill === 'heal' ? 1 : 2
      if (!h || !h.points || h.skillRanks[idx] >= 3) return 'invalid'
      h.skillRanks[idx]++
      h.points--
      this.effect(h, 'heal', 0.85, '★')
    } else if (a.type === 'learnSkill') {
      const h = this.find(a.heroId)
      if (!h || h.team !== 0 || h.kind !== 'hero' || !h.points) return 'invalid'
      const def = HERO_DEFS[h.heroClass ?? 'paladin'].spells[a.slot]
      if (def.ultimate && h.level < 6) return 'level'
      if (h.skillRanks[a.slot] >= def.maxRank) return 'invalid'
      h.skillRanks[a.slot]++
      h.points--
      this.effect(h, 'heal', 0.85, '★')
    } else if (a.type === 'potion') {
      const slot = this.items.findIndex((s) => s?.id === 'hp_potion' && s.charges > 0)
      if (slot === -1) return 'potion'
      return this.issue({ type: 'useItem', slot }, record)
    } else if (a.type === 'useItem') {
      const h = a.heroId ? this.find(a.heroId) : this.hero
      if (!h || h.team !== 0 || h.kind !== 'hero') return 'potion'
      const s = h.items[a.slot]
      if (!s || s.charges <= 0 || s.id === 'orb_fire') return 'potion'
      if (s.id === 'soul_jar') {
        if (!this.undead || this.souls[0] >= soulCap) return 'invalid'
        this.souls[0] = Math.min(soulCap, this.souls[0] + 3)
        this.effect(h, 'soul', 0.8)
        this.sound('soul')
      } else if (s.id === 'hp_potion') {
        if (h.hp >= h.max) return 'potion'
        h.hp = Math.min(h.max, h.hp + 250)
        this.effect(h, 'heal', 0.7, '+250')
        this.sound('heal')
      } else if (s.id === 'mp_potion') {
        if (h.mana >= h.maxMana) return 'potion'
        h.mana = Math.min(h.maxMana, h.mana + 150)
        this.effect(h, 'haste', 0.7, '+150 MP')
        this.sound('heal')
      } else if (s.id === 'scroll_regen') {
        for (const u of this.units)
          if (u.team === 0 && u.mobile && distance(u, h) < 160)
            u.hp = Math.min(u.max, u.hp + 140)
        this.effect(h, 'heal', 0.9, '+140')
        this.sound('heal')
      } else if (s.id === 'scroll_speed') {
        this.haste = Math.max(this.haste, 10)
        this.effect(h, 'haste', 0.85)
        this.sound('haste')
      } else if (s.id === 'scroll_tp') {
        const keep = this.units.find((u) => u.team === 0 && u.kind === 'keep' && u.hp > 0)
        if (!keep) return 'invalid'
        const group = this.units.filter((u) => u.team === 0 && u.mobile && distance(u, h) < 140)
        for (const u of group) {
          const dest = u.flying ? { x: keep.x + 20, y: keep.y + 65 } : this.nav.nearest({ x: keep.x + (u === h ? 0 : 28), y: keep.y + 72 })
          u.x = dest.x
          u.y = dest.y
          this.assign(u, 'idle')
          this.effect(u, 'haste', 0.7)
        }
        this.sound('haste')
      }
      s.charges--
      if (s.charges <= 0) h.items[a.slot] = null
    } else if (a.type === 'cast') {
      const h = this.hero,
        s = a.skill
      if (!h || this.cds[s] > 0 || h.mana < cost[s]) return 'cooldown'
      if (s === 'strike' && distance(h, a.p) > 215) return 'range'
      h.mana -= cost[s]
      const idx = s === 'strike' ? 0 : s === 'heal' ? 1 : 2
      h.skillCds[idx] = { strike: 7, heal: 15, haste: 21 }[s]
      this.effect(s === 'strike' ? a.p : h, s, 0.85)
      this.sound(s)
      if (s === 'haste') this.haste = 10 + 4 * (h.skillRanks[2] - 1)
      for (const u of this.units) {
        if (s === 'strike' && enemies(h, u) && distance(u, a.p) < 76 + u.r)
          this.damage(u, 80 + h.level * 12 + 40 * (h.skillRanks[0] - 1), 'Hero', true)
        if (s === 'heal' && u.team === 0 && u.mobile && distance(u, h) < 145)
          u.hp = Math.min(u.max, u.hp + 115 + 55 * (h.skillRanks[1] - 1))
      }
    } else if (a.type === 'heroSpell') {
      const h = this.find(a.heroId)
      if (!h || h.team !== 0 || h.kind !== 'hero' || !h.heroClass) return 'invalid'
      const err = this.castHeroSpell(h, a.slot, a.p, a.target)
      if (err) return err
    } else if (a.type === 'unitAbility') {
      const err = this.castUnitAbility(a.ids, a.ability, a.p, a.target)
      if (err) return err
    } else if (a.type === 'summonHero') {
      return this.issue({ type: 'train', id: a.id, kind: 'hero', heroClass: a.heroClass }, record)
    } else if (a.type === 'order') {
      if (this.undead && ['build', 'repair', 'gather'].includes(a.order)) {
        const target = this.find(a.target)
        if (!target || (a.order === 'gather' ? !isResource(target) : target.team !== 0 || target.mobile))
          return 'invalid'
      }
      const squad = a.ids
        .map((id) => this.find(id))
        .filter((u): u is Entity => !!u && u.mobile && !u.team)
      const cols = Math.ceil(Math.sqrt(squad.length))
      const lead = squad[0]
      const bridge =
        lead && ((lead.x < 650 && a.p.x > 860) || (lead.x > 860 && a.p.x < 650))
          ? { x: 746, y: (lead.y + a.p.y) / 2 < 487 ? 277 : 697 }
          : undefined
      squad.forEach((u, i) => {
        const p =
          a.target || u.flying
            ? a.p
            : this.nav.nearest({
                x: a.p.x + 28 * ((i % cols) - (cols - 1) / 2),
                y: a.p.y + 26 * (Math.floor(i / cols) - (Math.ceil(squad.length / cols) - 1) / 2),
              })
        if (['build', 'gather', 'repair'].includes(a.order) && u.kind !== 'worker') return
        const crossing =
          !u.flying && !a.enqueue && (a.order === 'march' || a.order === 'walk' || a.order === 'patrol')
            ? bridge
            : undefined
        if (a.enqueue && ['walk', 'attack', 'march', 'patrol', 'build', 'repair'].includes(u.order)) {
          if (u.pending.length < 16)
            u.pending.push({ order: a.order, p: pos(p), target: a.target, bridge: crossing })
        } else {
          u.pending = []
          if (a.order === 'patrol') u.home = pos(u)
          this.assign(u, a.order, p, a.target)
          u.bridge = crossing
        }
      })
      if (squad.length)
        this.effect(
          a.p,
          a.order === 'attack' || a.order === 'march' || a.order === 'patrol' ? 'red' : 'point',
        )
    } else if (a.type === 'cancelBuild') {
      const b = this.find(a.id)
      if (!b || b.team !== 0 || b.mobile || !b.progress) return 'invalid'
      this.gold += Math.round(stats[b.kind][4] * 0.75)
      this.wood += Math.round(stats[b.kind][5] * 0.75)
      for (const w of this.units) {
        if (w.team === 0 && w.order === 'build' && w.target === b.id) this.assign(w, 'idle')
      }
      b.hp = 0
      this.units = this.units.filter((u) => u.hp > 0)
      this.rebuildNav()
    } else {
      const u = this.find(a.id)
      if (!u || u.team || u.progress) return 'invalid'
      if (a.type === 'place') {
        if (u.kind !== 'worker' || !this.valid(a.kind, a.p)) return 'site'
        const req = this.buildingReq(a.kind)
        if (req) return req
        if (!this.pay(a.kind)) return 'funds'
        const b = this.spawn(a.kind, 0, a.p.x, a.p.y)
        b.progress = stats[b.kind][6]
        b.hp = b.max * 0.2
        u.pending = []
        this.assign(u, 'build', b, b.id)
        for (const x of this.units) x.dest = undefined
      } else if (a.type === 'rally') {
        const t = a.target ? this.find(a.target) : undefined
        if (t && t.id === u.id) {
          u.rally = undefined
          u.rallyTarget = undefined
        } else if (t) {
          u.rallyTarget = t.id
          u.rally = pos(t)
          this.effect(t, t.team === 1 || t.team === 3 ? 'red' : 'point')
        } else {
          u.rallyTarget = undefined
          u.rally = u.kind === 'aviary' ? pos(a.p) : this.nav.nearest(a.p)
          this.effect(u.rally, 'point')
        }
      } else if (a.type === 'train') {
        const expected =
          a.kind === 'worker'
            ? 'keep'
            : a.kind === 'hero'
              ? 'altar'
              : ['priest', 'sorceress', 'breaker'].includes(a.kind)
                ? 'sanctum'
                : ['copter', 'mortar', 'tank'].includes(a.kind)
                  ? 'workshop'
                  : ['gryphon', 'dragonhawk'].includes(a.kind)
                    ? 'aviary'
                    : 'barracks'
        if (u.kind !== expected) return 'invalid'
        const req = this.recruitReq(a.kind)
        if (req) return req
        if (u.queue.length >= 7) return 'queue'
        if (this.supply + foodCost[a.kind] > this.capacity) return 'supply'
        if (a.kind === 'hero') {
          const hc = a.heroClass ?? this.chosenHero
          if (court.some((id) => id === hc) !== this.undead) return 'invalid'
          const alreadyAlive = this.heroes.some((h) => h.heroClass === hc)
          const alreadyQueued = this.units.some(
            (v) => v.team === 0 && v.kind === 'altar' && v.queueHeroes.includes(hc),
          )
          if (alreadyAlive || alreadyQueued) return 'invalid'
          const rec = this.heroRecords.get(hc)
          const isRevive = !!rec?.dead
          if (!isRevive && this.heroCountAll() >= this.maxTier) return 'tech'
          if (isRevive) {
            const gCost = this.heroReviveCost(hc)
            if (this.gold < gCost) return 'funds'
            this.gold -= gCost
          } else if (this.heroSummoned || this.heroCountAll() > 0) {
            // 2nd & 3rd heroes cost 425G / 100L
            if (this.gold < 425 || this.wood < 100) return 'funds'
            this.gold -= 425
            this.wood -= 100
          }
          u.queue.push('hero')
          u.queueHeroes.push(hc)
        } else {
          if (!this.pay(a.kind)) return 'funds'
          u.queue.push(a.kind)
          u.queueHeroes.push(undefined)
        }
      } else if (a.type === 'cancel') {
        if (!u.queue.length) return 'invalid'
        const idx =
          a.index !== undefined ? clamp(a.index, 0, u.queue.length - 1) : u.queue.length - 1
        const [k] = u.queue.splice(idx, 1)
        const [hc] = u.queueHeroes.splice(idx, 1)
        if (k) {
          if (k === 'hero' && hc) {
            const rec = this.heroRecords.get(hc)
            if (rec?.dead) this.gold += this.heroReviveCost(hc)
            else if (this.heroSummoned || (this.undead && this.heroCountAll() > 0)) {
              this.gold += 425
              this.wood += 100
            }
          } else {
            this.gold += stats[k][4]
            this.wood += stats[k][5]
          }
        }
        if (idx === 0 || !u.queue.length) u.work = 0
      }
    }
    if (record) this.history.commands.push({ tick: this.tick, action: a })
    return ''
  }

  private castHeroSpell(h: Entity, slot: 0 | 1 | 2 | 3, p: Point, targetId?: number): string {
    const def = HERO_DEFS[h.heroClass ?? 'paladin'].spells[slot]
    if (def.passive) return 'invalid'
    const rank = h.skillRanks[slot]
    if (rank <= 0) return 'invalid'
    if (h.skillCds[slot] > 0 || h.mana < def.mana) return 'cooldown'
    const target = targetId ? this.find(targetId) : undefined
    if (
      !h.undead &&
      def.range > 0 &&
      def.targeted !== 'none' &&
      distance(h, target ?? p) > def.range + (target?.r ?? 0)
    )
      return 'range'
    if (h.undead && (h.stunTimer > 0 || h.polyTimer > 0)) return 'invalid'
    if (h.undead && def.targeted === 'point' && distance(h, p) > def.range) return 'range'
    h.mana -= def.mana
    h.skillCds[slot] = def.cd
    if (h.undead) {
      const center = def.targeted === 'none' ? h : p
      const radius = ritualRadius(def.id)
      const foes = this.units.filter((v) => v.hp > 0 && enemies(h, v) && distance(v, center) < radius + v.r)
      const allies = this.units.filter(
        (v) => v.team === h.team && v.hp > 0 && v.mobile && distance(v, center) < radius,
      )
      switch (def.id) {
        case 'reap':
          for (const v of foes) {
            this.damage(v, 25 + 35 * rank, 'Magic', true)
            if (v.mobile && !v.spellImmune && !v.divineTimer) h.hp = Math.min(h.max, h.hp + rank * 18)
          }
          break
        case 'ribcage':
          for (const v of allies) v.innerFireTimer = Math.max(v.innerFireTimer, 2 + rank * 3)
          break
        case 'legion':
          this.callShades(h, 5, 40)
          break
        case 'rime':
          for (const v of foes) {
            this.damage(v, 30 + rank * 35, 'Magic', true)
            if (!v.spellImmune && v.mobile) v.slowTimer = Math.max(v.slowTimer, 4)
          }
          break
        case 'fetters':
          for (const v of foes) if (v.mobile && !v.spellImmune) v.stunTimer = Math.max(v.stunTimer, rank)
          break
        case 'longnight':
          this.zones.push({
            ...pos(p),
            kind: 'blizzard',
            team: h.team,
            r: radius,
            life: 7.05,
            total: 7.05,
            dmg: 55,
            tickAcc: 0,
          })
          break
        case 'kindle':
          this.callShades(h, rank, 24 + h.skillRanks[2] * 6)
          break
        case 'lantern':
          for (const v of allies) v.hp = Math.min(v.max, v.hp + 30 + 55 * rank)
          break
        case 'titan':
          this.callShades(h, 1, 60 + h.skillRanks[2] * 6, true)
          break
        case 'volley':
          for (const v of foes) this.damage(v, 25 + 30 * rank, 'Hero', true)
          break
        case 'raven':
          this.zones.push({
            ...pos(p),
            kind: 'flare',
            team: h.team,
            r: radius,
            life: 6 + 6 * rank,
            total: 6 + 6 * rank,
            dmg: 0,
            tickAcc: 0,
          })
          break
        case 'eclipse':
          for (const v of foes) {
            this.damage(v, 180, 'Magic', true)
            if (!v.mobile) v.cloudTimer = 14
          }
          break
      }
      const kind =
        h.heroClass === 'winter'
          ? 'frost'
          : def.id === 'volley'
            ? 'volley'
            : h.heroClass === 'harrier'
              ? 'eclipse'
              : 'soul'
      this.effects.push({ ...pos(center), kind, life: 0.95, total: 0.95, radius })
      this.sound('soul')
      return ''
    }
    switch (def.id) {
      case 'holy_light': {
        const t = target ?? this.units.find((v) => v.team === 0 && v.mobile && v.hp < v.max && distance(v, p) < 40)
        if (!t) return 'invalid'
        const amt = rank * 200
        if (t.team === 0) t.hp = Math.min(t.max, t.hp + amt)
        else this.damage(t, amt * 0.5, 'Hero', true)
        this.effect(t, 'heal', 0.85, t.team === 0 ? '+' + amt : '-' + Math.round(amt * 0.5))
        this.sound('heal')
        break
      }
      case 'divine_shield': {
        h.divineTimer = rank * 15
        this.effect(h, 'haste', 0.9, 'SHIELD')
        this.sound('heal')
        break
      }
      case 'resurrection': {
        const revived = this.deadAllies.splice(0, 6)
        for (const d of revived) {
          const u = this.spawn(d.kind, 0, h.x + (d.x % 40) - 20, h.y + (d.y % 40) - 20)
          this.effect(u, 'heal', 1.1, '↑')
        }
        for (const u of this.units)
          if (u.team === 0 && u.mobile && distance(u, h) < 185) u.hp = u.max
        this.effect(h, 'heal', 1.2, 'RESURRECT')
        this.sound('heal')
        break
      }
      case 'blizzard': {
        this.zones.push({
          x: p.x,
          y: p.y,
          kind: 'blizzard',
          team: 0,
          r: 82,
          life: 5,
          total: 5,
          tickAcc: 0,
          dmg: 20 + rank * 15,
        })
        this.effect(p, 'haste', 1.0, 'BLIZZARD')
        this.sound('strike')
        break
      }
      case 'water_elemental': {
        const el = this.spawn('elemental', 0, h.x + 24, h.y + 20)
        el.max = el.hp = 320 + rank * 100
        el.timedLife = 45
        el.level = rank
        this.effect(el, 'haste', 0.9, 'SUMMON')
        this.sound('ready')
        break
      }
      case 'mass_teleport': {
        const keep = this.units.find((u) => u.team === 0 && !u.mobile && distance(u, p) < 140)
        const dest = keep ?? this.units.find((u) => u.team === 0 && u.kind === 'keep')
        if (!dest) return 'invalid'
        const group = this.units.filter((u) => u.team === 0 && u.mobile && distance(u, h) < 150)
        for (const u of group) {
          const spot = u.flying ? { x: dest.x + 22, y: dest.y + 62 } : this.nav.nearest({ x: dest.x + (u === h ? 0 : 28), y: dest.y + 72 })
          u.x = spot.x
          u.y = spot.y
          this.assign(u, 'idle')
          this.effect(u, 'haste', 0.7)
        }
        this.sound('haste')
        break
      }
      case 'storm_bolt': {
        if (!target || !enemies(h, target)) return 'invalid'
        const dmg = [0, 100, 210, 325][rank]
        this.damage(target, dmg, 'Hero', true)
        if (!target.spellImmune) target.stunTimer = Math.max(target.stunTimer, 3)
        this.effect(h, 'bolt', 0.25, undefined, target, 24)
        this.effect(target, 'strike', 0.7, 'STUN')
        this.sound('strike')
        break
      }
      case 'thunder_clap': {
        const dmg = 20 + rank * 40
        for (const u of this.units)
          if (enemies(h, u) && !u.flying && distance(u, h) < 110 + u.r) {
            this.damage(u, dmg, 'Hero', true)
            if (!u.spellImmune) u.slowTimer = Math.max(u.slowTimer, 5)
          }
        this.effect(h, 'strike', 0.85, 'CLAP')
        this.sound('strike')
        break
      }
      case 'avatar': {
        h.avatarTimer = 20
        h.spellImmune = true
        h.max += 300
        h.hp += 300
        this.effect(h, 'strike', 1.1, 'AVATAR')
        this.sound('haste')
        break
      }
      case 'flame_strike': {
        this.zones.push({
          x: p.x,
          y: p.y,
          kind: 'flame_strike',
          team: 0,
          r: 86,
          life: 5,
          total: 5,
          tickAcc: 0,
          dmg: 15 + rank * 30,
        })
        this.effect(p, 'strike', 1.1, 'FLAME')
        this.sound('strike')
        break
      }
      case 'banish': {
        if (!target || !enemies(h, target) || target.spellImmune) return 'invalid'
        target.banishTimer = 4 + rank * 2
        target.slowTimer = Math.max(target.slowTimer, target.banishTimer)
        this.effect(target, 'haste', 0.8, 'BANISH')
        this.sound('haste')
        break
      }
      case 'siphon_mana': {
        if (!target || !enemies(h, target) || target.spellImmune) return 'invalid'
        const drain = 20 + rank * 40
        this.damage(target, drain * 0.65, 'Magic', true)
        h.mana = Math.min(h.maxMana, h.mana + drain)
        this.effect(h, 'bolt', 0.35, '+' + drain + ' MP', target, 24)
        this.sound('heal')
        break
      }
      case 'phoenix': {
        const ph = this.spawn('phoenix', 0, h.x + 28, h.y + 18)
        ph.timedLife = 40
        this.effect(ph, 'strike', 1.2, 'PHOENIX')
        this.sound('strike')
        break
      }
    }
    return ''
  }

  private bridgeFor(u: Entity, to: Point): Point | undefined {
    if (u.flying) return undefined
    if ((u.x < 650 && to.x > 860) || (u.x > 860 && to.x < 650))
      return { x: 746, y: (u.y + to.y) / 2 < 487 ? 277 : 697 }
    return undefined
  }

  private sendToRally(source: Entity, recruit: Entity) {
    const target = source.rallyTarget ? this.find(source.rallyTarget) : undefined
    if (target) source.rally = pos(target)
    else if (source.rallyTarget) source.rallyTarget = undefined
    if (recruit.kind === 'worker') {
      if (target && isResource(target)) {
        this.assign(recruit, 'gather', pos(target), target.id)
      } else if (target && !target.team && !target.mobile) {
        this.assign(recruit, target.progress ? 'build' : 'repair', pos(target), target.id)
      } else if (target) {
        this.assign(recruit, 'walk', pos(target))
        recruit.bridge = this.bridgeFor(recruit, target)
      } else if (source.rally) {
        this.assign(recruit, 'walk', source.rally)
        recruit.bridge = this.bridgeFor(recruit, source.rally)
      }
    } else {
      if (target) {
        if (target.team === 1 || target.team === 3) {
          this.assign(recruit, 'attack', pos(target), target.id)
          recruit.bridge = this.bridgeFor(recruit, target)
        } else if (target.team === 0 && target.mobile) {
          this.assign(recruit, 'march', pos(target), target.id)
          recruit.bridge = this.bridgeFor(recruit, target)
        } else {
          this.assign(recruit, 'march', pos(target))
          recruit.bridge = this.bridgeFor(recruit, target)
        }
      } else if (source.rally) {
        this.assign(recruit, 'march', source.rally)
        recruit.bridge = this.bridgeFor(recruit, source.rally)
      } else {
        this.assign(recruit, 'march', { x: source.x + 64, y: source.y + 54 })
      }
    }
  }

  private callShades(source: Entity, count: number, duration: number, titan = false) {
    for (let i = 0; i < count; i++) {
      const a = (2 * Math.PI * i) / count + 0.6
      const r = source.r + 28
      const v = this.spawn(
        titan ? 'phoenix' : 'elemental',
        source.team,
        source.x + Math.cos(a) * r,
        source.y + Math.sin(a) * r,
      )
      v.timedLife = duration
      if (titan) {
        v.hp = v.max = 820
      } else {
        v.hp = v.max = 150
        v.level = source.level
      }
      if (source.team === 0 && (source.rally || source.rallyTarget)) this.sendToRally(source, v)
      else if (source.rally) this.assign(v, 'march', source.rally)
      this.effect(v, 'soul', 0.7)
    }
  }

  private castUnitAbility(ids: number[], ability: string, p?: Point, targetId?: number): string {
    const units = ids
      .map((id) => this.find(id))
      .filter((u): u is Entity => !!u && u.team === 0 && (!this.undead || (!u.stunTimer && !u.polyTimer)))
    if (!units.length) return 'invalid'
    const target = targetId ? this.find(targetId) : undefined
    if (ability === 'feast') {
      const injured = units.filter(
        (v) => v.undead && (v.kind === 'guard' || v.kind === 'knight') && v.hp < v.max && v.skillCds[0] <= 0,
      )
      if (!injured.length) return 'invalid'
      if (!this.souls[0]) return 'souls'
      for (const v of injured) {
        if (!this.souls[0]) break
        this.souls[0]--
        v.skillCds[0] = 10
        v.hp = Math.min(v.max, v.hp + 100)
        this.effect(v, 'soul', 0.6, '+')
      }
      this.sound('soul')
    } else if (ability === 'wail') {
      const caster = units.find((v) => v.undead && v.kind === 'sorceress' && v.mana >= 60 && !v.skillCds[0])
      if (!caster) return 'cooldown'
      if (!this.souls[0]) return 'souls'
      this.souls[0]--
      caster.mana -= 60
      caster.skillCds[0] = 14
      for (const foe of this.units)
        if (
          enemies(caster, foe) &&
          foe.mobile &&
          !foe.spellImmune &&
          !foe.divineTimer &&
          distance(foe, caster) < 120
        ) {
          foe.stunTimer = Math.max(foe.stunTimer, 2)
          this.damage(foe, 45, 'Magic', true)
        }
      this.effect(caster, 'soul', 0.8)
      this.sound('soul')
    } else if (ability === 'raise') {
      const source = units.find(
        (u) => u.undead && !u.progress && ['keep', 'priest', 'altar'].includes(u.kind),
      )
      if (!source) return 'invalid'
      if (this.souls[0] < 2) return 'souls'
      if (source.skillCds[0] > 0) return 'cooldown'
      this.souls[0] -= 2
      source.skillCds[0] = 12
      this.callShades(source, 2, 30)
      this.sound('soul')
    } else if (ability === 'call_to_arms') {
      for (const u of units) {
        if (u.kind !== 'worker') continue
        u.kind = 'militia'
        u.max = stats.militia[0]
        u.hp = Math.min(u.max, u.hp + 124)
        u.timedLife = 45
        u.cargo = false
        this.assign(u, 'idle')
        this.effect(u, u.undead ? 'soul' : 'haste', 0.6, u.undead ? '✦' : 'MILITIA')
      }
      this.sound('haste')
    } else if (ability === 'back_to_work') {
      for (const u of units) {
        if (u.kind !== 'militia') continue
        u.kind = 'worker'
        u.max = stats.worker[0]
        u.hp = Math.min(u.hp, u.max)
        u.timedLife = 0
        this.assign(u, 'idle')
      }
    } else if (ability === 'defend') {
      if (!this.upgrades.defend) return 'research'
      for (const u of units) if (u.kind === 'guard') u.defending = !u.defending
    } else if (ability === 'heal') {
      const caster = units.find((u) => u.kind === 'priest' && u.mana >= 5)
      const t =
        target ??
        this.units.find(
          (v) => v.team === 0 && v.mobile && v.hp < v.max && distance(v, caster ?? { x: 0, y: 0 }) < 170,
        )
      if (!caster || !t || (this.undead && (t.team !== 0 || !t.mobile || distance(caster, t) > 180)))
        return 'invalid'
      caster.mana -= 5
      t.hp = Math.min(t.max, t.hp + 25)
      this.effect(t, 'heal', 0.55, '+25')
      this.sound('heal')
    } else if (ability === 'dispel') {
      if (this.upgrades.priestTrain < 1 || !p) return 'research'
      const caster = units.find((u) => u.kind === 'priest' && u.mana >= 75)
      if (!caster) return 'cooldown'
      if (this.undead && distance(caster, p) > 200) return 'range'
      caster.mana -= 75
      for (const u of this.units)
        if (distance(u, p) < 90) {
          u.slowTimer = u.banishTimer = u.polyTimer = 0
          if (enemies(caster, u) && u.timedLife > 0) this.damage(u, 200, 'Magic', true)
        }
      this.effect(p, 'heal', 0.75, 'DISPEL')
      this.sound('heal')
    } else if (ability === 'inner_fire') {
      if (this.upgrades.priestTrain < 2) return 'research'
      const caster = units.find((u) => u.kind === 'priest' && u.mana >= 35)
      const t =
        target ??
        this.units.find((v) => v.team === 0 && v.mobile && distance(v, caster ?? { x: 0, y: 0 }) < 170)
      if (!caster || !t || (this.undead && (t.team !== 0 || !t.mobile || distance(caster, t) > 180)))
        return 'invalid'
      caster.mana -= 35
      t.innerFireTimer = 60
      this.effect(t, 'strike', 0.65, 'INNER FIRE')
      this.sound('haste')
    } else if (ability === 'slow') {
      const caster = units.find((u) => u.kind === 'sorceress' && u.mana >= 50)
      if (!caster || !target || !enemies(caster, target) || target.spellImmune) return 'cooldown'
      if (this.undead && (!target.mobile || distance(caster, target) > 180)) return 'range'
      caster.mana -= 50
      target.slowTimer = 15
      this.effect(target, 'haste', 0.6, 'SLOW')
    } else if (ability === 'invis') {
      if (this.upgrades.sorcTrain < 1) return 'research'
      const caster = units.find((u) => u.kind === 'sorceress' && u.mana >= 50)
      const t = target ?? units[0]
      if (!caster || !t || t.team !== 0) return 'cooldown'
      if (this.undead && (!t.mobile || distance(caster, t) > 180)) return 'range'
      caster.mana -= 50
      t.invisTimer = 30
      this.effect(t, 'haste', 0.7, 'INVIS')
    } else if (ability === 'polymorph') {
      if (this.upgrades.sorcTrain < 2) return 'research'
      const caster = units.find((u) => u.kind === 'sorceress' && u.mana >= 220)
      if (!caster || !target || !enemies(caster, target) || target.spellImmune) return 'cooldown'
      if (this.undead && (!target.mobile || distance(caster, target) > 180)) return 'range'
      caster.mana -= 220
      target.polyTimer = 15
      target.stunTimer = Math.max(target.stunTimer, 15)
      this.effect(target, 'haste', 0.8, 'SHEEP')
    } else if (ability === 'spell_steal') {
      const caster = units.find((u) => u.kind === 'breaker')
      if (
        !caster ||
        !target ||
        (this.undead && (!enemies(caster, target) || distance(caster, target) > 180 || caster.skillCds[0]))
      )
        return 'invalid'
      if (this.undead) caster.skillCds[0] = 10
      this.damage(target, 35 + this.upgrades.controlMagic * 25, 'Magic', true)
      caster.innerFireTimer = 25
      this.effect(caster, 'haste', 0.65, 'STEAL')
    } else if (ability === 'flare') {
      if (!p) return 'invalid'
      if (this.undead) {
        const caster = units.find((u) => u.kind === 'mortar' && !u.skillCds[0])
        if (!caster) return 'cooldown'
        if (distance(caster, p) > 500) return 'range'
        caster.skillCds[0] = 20
      }
      this.zones.push({ x: p.x, y: p.y, kind: 'flare', team: 0, r: 220, life: 15, total: 15, tickAcc: 0, dmg: 0 })
      this.effect(p, 'heal', 0.9, 'FLARE')
      this.sound('ready')
    } else if (ability === 'cloud') {
      if (!p) return 'invalid'
      if (this.undead) {
        const caster = units.find((u) => u.kind === 'dragonhawk' && !u.skillCds[1])
        if (!caster) return 'cooldown'
        if (distance(caster, p) > 220) return 'range'
        caster.skillCds[1] = 25
      }
      this.zones.push({ x: p.x, y: p.y, kind: 'cloud', team: 0, r: 105, life: 15, total: 15, tickAcc: 0, dmg: 0 })
      this.effect(p, 'haste', 1.0, 'CLOUD')
      this.sound('haste')
    } else if (ability === 'shackles') {
      const caster = units.find((u) => u.kind === 'dragonhawk')
      if (
        !caster ||
        !target ||
        !enemies(caster, target) ||
        (this.undead && (!target.mobile || distance(caster, target) > 200 || caster.skillCds[0]))
      )
        return 'invalid'
      if (this.undead) caster.skillCds[0] = 15
      target.stunTimer = Math.max(target.stunTimer, 6)
      this.damage(target, 120, 'Magic', true)
      this.effect(caster, 'bolt', 0.4, 'SHACKLE', target, 46)
    }
    return ''
  }

  canAttack(u: Entity, v: Entity) {
    if (!v.flying) return true
    if (u.undead && u.heroClass && HERO_DEFS[u.heroClass].ranged) return true
    if (u.undead && u.kind === 'phoenix') return false
    return !!unitMeta[u.kind].hitsAir || (u.kind === 'hero' && u.items.some((s) => s?.id === 'orb_fire'))
  }

  reach(u: Entity) {
    if (u.kind === 'hero') {
      if (u.heroClass)
        return HERO_DEFS[u.heroClass].reach + (u.heroClass === 'harrier' ? 15 * u.skillRanks[2] : 0)
      return this.history.champion === 3 ? 115 : stats.hero[2]
    }
    if (u.undead && u.kind === 'phoenix') return 30
    if (u.kind === 'archer' && u.team === 0 && this.upgrades.longRifles > 0) return stats.archer[2] + 45
    return stats[u.kind][2]
  }

  power(u: Entity): number {
    let base: number = stats[u.kind][1]
    if (u.kind === 'hero') {
      const def = HERO_DEFS[u.heroClass ?? 'paladin']
      base =
        (u.heroClass ? def.dmg : stats.hero[1]) +
        (u.level - 1) * Math.round(def.strPerLv + 2) +
        (u.avatarTimer > 0 ? 20 : 0) +
        (u.items.some((s) => s?.id === 'orb_fire') ? 10 : 0)
      if (!u.heroClass && this.history.champion === 2) base += 8
    } else if (u.team === 0) {
      if (['guard', 'knight', 'militia'].includes(u.kind)) base += this.upgrades.meleeAtk * 3
      if (['archer', 'mortar', 'copter', 'tank'].includes(u.kind)) base += this.upgrades.rangedAtk * 3
      if (u.kind === 'elemental') base += (u.level - 1) * 8
    }
    if (u.undead && !this.legacy) {
      if (u.kind === 'phoenix') base = 48
      if (u.kind === 'elemental') base = 13 + Math.min(7, u.level)
      if (u.kind === 'guard') base += 2
      if (u.kind === 'archer') base -= 2
      if (u.kind === 'breaker' && !u.team) base += this.upgrades.controlMagic * 7
    }
    if (u.innerFireTimer > 0) base = Math.round(base * 1.1)
    return base
  }

  armorOf(u: Entity) {
    let a = unitMeta[u.kind].armor
    if (u.kind === 'hero') {
      if (u.undead && u.heroClass) a = HERO_DEFS[u.heroClass].armor
      a += Math.floor((u.level - 1) * 0.5)
      if (u.avatarTimer > 0) a += 5
    } else if (u.team === 0) {
      if (!u.mobile) a += this.upgrades.masonry
      else if (['guard', 'knight', 'copter', 'tank', 'militia'].includes(u.kind)) a += this.upgrades.plateArmor * 2
      else if (['archer', 'mortar', 'gryphon', 'dragonhawk'].includes(u.kind)) a += this.upgrades.leatherArmor * 2
    }
    if (u.innerFireTimer > 0) a += 5
    // Devotion Aura from nearby allied Paladins
    if (u.team === 0 && u.mobile) {
      for (const h of this.heroes) {
        if (h.heroClass === 'paladin' && h.skillRanks[2] > 0 && distance(h, u) < 200) {
          a += h.skillRanks[2] * 2
          break
        }
      }
    }
    return a
  }

  damage(u: Entity, n: number, attackType: AttackType = '', isSpell = false) {
    if (u.hp <= 0 || u.divineTimer > 0) return
    if (isSpell && u.spellImmune) return
    let mult = 1
    if (!isSpell && attackType) {
      mult = damageMultiplier(attackType, unitMeta[u.kind].armorType) * armorFactor(this.armorOf(u))
      if (u.defending && attackType === 'Piercing') mult *= 0.5
    }
    if (u.banishTimer > 0 && (attackType === 'Magic' || isSpell)) mult *= 1.66
    const dealt = Math.max(1, n * mult)
    u.hp -= dealt
    u.flash = 0.15
    if (u.hp > 0) return
    this.effect(u, 'burst', 0.65)
    if (
      !this.legacy &&
      u.mobile &&
      !u.flying &&
      !u.timedLife &&
      u.kind !== 'elemental' &&
      u.kind !== 'phoenix'
    ) {
      const side = this.undead ? 0 : 1
      if (
        this.souls[side] < soulCap &&
        this.units.some((v) => v.team === side && v.hp > 0 && !v.progress && distance(v, u) < 240)
      ) {
        this.souls[side]++
        if (side === 0) this.effect(u, 'soul', 0.7, '+1 ✦')
      }
    }
    if (u.team === 0 && u.mobile && u.kind !== 'hero' && u.timedLife === 0) {
      this.deadAllies.unshift({ kind: u.kind, x: u.x, y: u.y })
      if (this.deadAllies.length > 24) this.deadAllies.pop()
    }
    if (u.team === 1 || u.team === 3) {
      this.kills++
      const xpGain = u.team === 3 ? 35 : u.mobile ? 25 : 50
      this.awardXp(xpGain)
      if (u.team === 3 && !this.units.some((v) => v.camp === u.camp && v.hp > 0)) {
        this.gold += 120
        this.addItem('hp_potion', 1)
        this.addItem('mp_potion', 1)
        this.message = 'camp'
        this.effect(u, 'mine', 1.8, '+120')
      }
    }
    if (u.kind === 'hero' && u.team === 0) {
      const hc = u.heroClass ?? this.chosenHero
      this.heroRecords.set(hc, {
        level: u.level,
        xp: u.xp,
        points: u.points,
        skillRanks: [...u.skillRanks] as [number, number, number, number],
        items: u.items.map((s) => (s ? { ...s } : null)),
        dead: true,
        maxMana: u.maxMana,
        maxHp: u.max - (u.avatarTimer > 0 ? 300 : 0),
      })
      this.heroDead = this.heroes.length <= (this.legacy ? 1 : 0)
      this.message = 'heroDead'
    }
    if (u.kind === 'keep') this.result = u.team ? 'win' : 'loss'
  }

  private awardXp(gain: number) {
    const alive = this.heroes
    if (!alive.length) {
      this._fallbackXp += gain
      if (this._fallbackXp >= 100) {
        this._fallbackXp -= 100
        this._fallbackLevel++
        if (this._fallbackLevel < 10) this._fallbackPoints++
      }
      return
    }
    const share = Math.max(10, Math.round(gain / alive.length))
    for (const h of alive) {
      h.xp += share
      while (h.xp >= 100 && h.level < 10) {
        h.xp -= 100
        h.level++
        h.points++
        h.max += 55
        h.hp = h.max
        h.maxMana += 25
        h.mana = h.maxMana
        this.effect(h, 'heal', 1.2, '↑ ' + h.level)
      }
    }
  }

  move(u: Entity, to: Point, reach: number) {
    if (distance(u, to) <= reach) return true
    const slowMult = u.slowTimer > 0 ? 0.52 : u.defending ? 0.65 : 1.0
    const baseSpeed = u.kind === 'hero'
      ? (u.heroClass ? HERO_DEFS[u.heroClass].speed : 64)
      : u.kind === 'knight'
        ? 74
        : u.kind === 'copter'
          ? 80
          : u.kind === 'gryphon' || u.kind === 'dragonhawk' || u.kind === 'phoenix'
            ? 72
            : u.kind === 'ballista' || u.kind === 'tank'
              ? 36
              : !u.team
                ? 56
                : 43
    const step = dt * baseSpeed * slowMult
    if (u.flying) {
      const d = distance(u, to)
      u.moving = true
      if (Math.abs(to.x - u.x) > 1) u.facing = Math.sign(to.x - u.x)
      u.x = clamp(u.x + ((to.x - u.x) / d) * Math.min(d, step), 48, 1488)
      u.y = clamp(u.y + ((to.y - u.y) / d) * Math.min(d, step), 48, 976)
      return false
    }
    if (!u.dest || distance(to, u.dest) > 9 || !u.route.length) {
      u.dest = pos(to)
      u.route = this.nav.route(u, to, reach)
    }
    const p = u.route[0]
    if (!p) return false
    const d = distance(u, p)
    if (d > 0) {
      u.moving = true
      if (Math.abs(p.x - u.x) > 1) u.facing = Math.sign(p.x - u.x)
      u.x += (p.x - u.x) * Math.min(1, step / d)
      u.y += (p.y - u.y) * Math.min(1, step / d)
    }
    if (d <= step) u.route.shift()
    return false
  }

  labor(u: Entity) {
    const b = this.find(u.target)
    if (!b) return this.assign(u, 'idle')
    const lumber = b.kind === 'grove'
    if (u.undead && !this.legacy && u.order === 'gather' && b.kind === 'mine') {
      u.cargo = false
      if (!this.move(u, b, b.r + 14)) return
      u.swing = 0.22
      if ((u.work += dt) >= 4) {
        const amount = u.team ? 11 : this.upkeep === 'high' ? 4 : this.upkeep === 'low' ? 7 : 10
        if (u.team) this.enemyGold += amount
        else this.gold += amount
        u.work = 0
        if (!u.team) this.effect(u, 'soul', 0.9, '+' + amount)
      }
      return
    }
    const dropoff = this.units
      .filter((v) => v.team === u.team && !v.progress && isDropoff(v, lumber))
      .sort((x, y) => distance(x, u) - distance(y, u))[0]
    const target = u.cargo ? dropoff : b
    if (!target || !this.move(u, target, target.r + 13)) return
    u.work += dt
    if (u.order === 'gather') {
      if (!u.cargo) {
        if (u.work < 2.4) {
          u.swing = u.work % 0.55
          return
        }
        u.cargo = true
      } else {
        const mining = b.kind === 'mine'
        const upkMult = this.upkeep === 'high' ? 0.4 : this.upkeep === 'low' ? 0.7 : 1.0
        const amount =
          u.team === 1
            ? mining
              ? 23
              : 18
            : mining
              ? Math.round(18 * upkMult)
              : 20 + this.upgrades.lumber * 5
        if (u.team === 1) {
          if (mining) this.enemyGold += amount
          else this.enemyWood += amount
        } else if (mining) this.gold += amount
        else this.wood += amount
        this.effect(u, b.kind, 0.95, '+' + amount)
        u.cargo = false
      }
      u.work = 0
      u.dest = undefined
    } else {
      u.swing = u.work % 0.5
      if (b.progress > 0 && b.undead) {
        b.manifesting = true
        this.effect(b, 'soul', 1)
        this.assign(u, 'idle')
      } else if (b.progress > 0) {
        let rank = 0
        for (const w of this.units) {
          if (w === u) break
          if (w.team === u.team && w.order === 'build' && w.target === b.id && distance(w, b) <= b.r + 22)
            rank++
        }
        const rate = rank === 0 ? 1.0 : 0.6
        b.hp = Math.min(b.max, b.hp + (dt * rate * b.max * 0.8) / stats[b.kind][6])
        b.progress = Math.max(0, b.progress - dt * rate)
        if (!b.progress) {
          this.sound('ready')
          this.effect(b, 'point')
        }
      } else {
        b.hp = Math.min(b.max, b.hp + dt * 15)
        if (b.hp === b.max) this.assign(u, 'idle')
      }
    }
  }

  private tickBuildingProgress(u: Entity) {
    if (u.upgradingTo && (u.researchLeft -= dt) <= 0.0001) {
      const to = u.upgradingTo
      u.upgradingTo = undefined
      u.researchLeft = 0
      if (to === 'keep2') {
        u.tier = 2
        u.max += 500
        u.hp += 500
        this.message = 'tier2'
      } else if (to === 'keep3') {
        u.tier = 3
        u.max += 500
        u.hp += 500
        this.message = 'tier3'
      } else {
        u.kind = to
        u.max = Math.round(stats[to][0] * (1 + this.upgrades.masonry * 0.2))
        u.hp = u.max
      }
      this.sound('ready')
      this.effect(u, 'heal', 1.0, '★')
    }
    if (u.researching && (u.researchLeft -= dt) <= 0.0001) {
      const up = u.researching
      u.researching = undefined
      u.researchLeft = 0
      this.upgrades[up]++
      if (up === 'masonry') {
        for (const b of this.units)
          if (b.team === 0 && !b.mobile && b.hp > 0) {
            const delta = Math.round(stats[b.kind][0] * 0.2)
            b.max += delta
            b.hp += delta
          }
      } else if (up === 'animalWar') {
        for (const b of this.units)
          if (b.team === 0 && ['knight', 'gryphon', 'dragonhawk'].includes(b.kind)) {
            b.max += 120
            b.hp += 120
          }
      } else if (up === 'priestTrain') {
        for (const b of this.units)
          if (b.team === 0 && b.kind === 'priest') {
            b.maxMana += 100
            b.mana += 100
          }
      } else if (up === 'sorcTrain') {
        for (const b of this.units)
          if (b.team === 0 && b.kind === 'sorceress') {
            b.maxMana += 100
            b.mana += 100
          }
      }
      this.message = 'upgradeDone'
      this.sound('ready')
    }
  }

  act(u: Entity) {
    u.moving = false
    u.cooldown -= dt
    u.flash -= dt
    u.swing -= dt
    for (let i = 0; i < 4; i++) u.skillCds[i] = Math.max(0, u.skillCds[i] - dt)
    u.stunTimer = Math.max(0, u.stunTimer - dt)
    u.slowTimer = Math.max(0, u.slowTimer - dt)
    u.banishTimer = Math.max(0, u.banishTimer - dt)
    u.divineTimer = Math.max(0, u.divineTimer - dt)
    u.innerFireTimer = Math.max(0, u.innerFireTimer - dt)
    u.invisTimer = Math.max(0, u.invisTimer - dt)
    u.polyTimer = Math.max(0, u.polyTimer - dt)
    u.cloudTimer = Math.max(0, u.cloudTimer - dt)
    if (u.avatarTimer > 0 && (u.avatarTimer -= dt) <= 0) {
      u.spellImmune = false
      u.max = Math.max(400, u.max - 300)
      u.hp = Math.min(u.hp, u.max)
    }
    if (u.timedLife > 0 && (u.timedLife -= dt) <= 0) {
      if (u.kind === 'militia') {
        u.kind = 'worker'
        u.max = stats.worker[0]
        u.hp = Math.min(u.hp, u.max)
      } else {
        u.hp = 0
        this.effect(u, 'burst', 0.45)
        return
      }
    }
    // Mana regeneration (with Brilliance Aura bonus from nearby Archmage)
    if (u.maxMana > 0) {
      let regen = u.kind === 'hero' ? 1.8 : 1.6
      if (u.team === 0) {
        for (const h of this.heroes) {
          if (h.heroClass === 'archmage' && h.skillRanks[2] > 0 && distance(h, u) < 215) {
            regen += 1.0 * h.skillRanks[2]
            break
          }
        }
      }
      if (u.heroClass === 'winter') regen += u.skillRanks[2]
      u.mana = Math.min(u.maxMana, u.mana + dt * regen)
    }
    if (u.hp <= 0) return
    if (u.manifesting && u.progress > 0) {
      u.hp = Math.min(u.max, u.hp + (dt * 0.8 * u.max) / stats[u.kind][6])
      u.progress = Math.max(0, u.progress - dt)
      if (!u.progress) {
        u.manifesting = false
        this.effect(u, 'soul')
        this.sound('ready')
      }
      return
    }
    if (u.progress || isResource(u)) return
    if (!u.mobile) this.tickBuildingProgress(u)
    if (u.queue.length) {
      const nextKind = u.queue[0]
      const nextHero = u.queueHeroes[0]
      const isRevive = nextKind === 'hero' && !!nextHero && !!this.heroRecords.get(nextHero)?.dead
      u.work += dt
      if (u.work >= this.buildTime(nextKind, isRevive)) {
        u.queue.shift()
        u.queueHeroes.shift()
        const spawnP = { x: u.x + 10, y: u.y + u.r + 8 }
        const recruit =
          nextKind === 'hero'
            ? this.spawnHeroEntity(nextHero ?? this.chosenHero, spawnP.x, spawnP.y)
            : this.spawn(nextKind, 0, spawnP.x, spawnP.y)
        if (nextKind === 'hero') {
          if (!this.heroSummoned) {
            this.heroSummoned = true
            this.addItem('hp_potion', 1, recruit)
          }
          this.heroDead = false
          this.message = 'revived'
          this.effect(recruit, 'heal', 1.1, '★')
        }
        this.sendToRally(u, recruit)
        u.work = 0
        this.sound('ready')
      }
    }
    if (u.stunTimer > 0 || u.cloudTimer > 0) return
    // Priest auto-Heal & Sorceress auto-Slow
    if (
      (u.team === 0 || (!this.legacy && u.team === 1)) &&
      u.kind === 'priest' &&
      u.mana >= 5 &&
      u.cooldown <= 0
    ) {
      const injured = this.units.find(
        (v) => v.team === u.team && v.mobile && v.hp > 0 && v.hp < v.max && distance(v, u) < 155,
      )
      if (injured) {
        u.mana -= 5
        u.cooldown = 1.25
        injured.hp = Math.min(injured.max, injured.hp + 25)
        this.effect(injured, 'heal', 0.45, '+25')
        return
      }
    }
    if (u.team === 0 && u.kind === 'sorceress' && u.mana >= 50 && u.cooldown <= 0) {
      const foe = this.units.find(
        (v) => enemies(u, v) && v.mobile && !v.spellImmune && v.slowTimer <= 0 && distance(v, u) < 160,
      )
      if (foe) {
        u.mana -= 50
        u.cooldown = 1.5
        foe.slowTimer = 10
        this.effect(foe, 'haste', 0.45, 'SLOW')
      }
    }
    if (!this.power(u)) return
    if (u.order === 'idle' && u.pending.length) {
      const next = u.pending.shift()!
      if (next.order === 'patrol') u.home = pos(u)
      this.assign(u, next.order, next.p, next.target)
      u.bridge = next.bridge
    }
    if (u.team === 3 && u.order !== 'walk' && distance(u, u.home) > 108) {
      u.focus = undefined
      this.assign(u, 'walk', u.home)
    }
    if (['gather', 'build', 'repair'].includes(u.order)) return this.labor(u)
    if (u.bridge && distance(u, u.bridge) < 28) {
      u.bridge = undefined
      u.dest = undefined
    }
    if (u.order === 'walk') {
      if (this.move(u, u.bridge ?? u.goal!, 7) && !u.bridge) this.assign(u, 'idle')
      return
    }
    let t = this.find(u.order === 'attack' ? u.target : u.focus)
    if (t && !this.canAttack(u, t)) t = undefined
    if (u.order === 'attack' && !t) {
      this.assign(u, 'idle')
      return
    }
    const reach = this.reach(u)
    const sight = u.team === 3 ? 87 : u.order === 'hold' || !u.mobile ? reach : Math.max(110, reach + 16)
    if (t && u.order !== 'attack' && distance(u, t) > sight + t.r + 20) t = undefined
    if (!t) {
      let min = Infinity
      for (const v of this.units)
        if (enemies(u, v) && v.hp > 0 && this.canAttack(u, v)) {
          const d = distance(u, v) - v.r
          const priority = d + (v.mobile ? 0 : 45)
          if (d <= sight && priority < min) {
            min = priority
            t = v
          }
        }
      u.focus = t?.id
    }
    if (t) {
      if (distance(u, t) <= reach + t.r) {
        u.facing = t.x >= u.x ? 1 : -1
        if (u.cooldown <= 0) {
          const interval =
            u.kind === 'hero' && u.heroClass
              ? HERO_DEFS[u.heroClass].attackInterval
              : u.kind === 'ballista' || u.kind === 'mortar'
                ? 2.4
                : u.kind === 'cannon_tower'
                  ? 2.0
                  : 1.25
          u.cooldown = interval * (!u.team && this.haste > 0 ? 0.6 : 1) * (u.slowTimer > 0 ? 1.45 : 1)
          u.swing = 0.3
          u.invisTimer = 0
          const atkType = unitMeta[u.kind].attackType
          const dmg = this.power(u) * (u.kind === 'ballista' && !t.mobile ? 4 : 1)
          this.effect(
            u,
            u.undead && reach > 80 ? 'soul' : reach > 80 ? 'bolt' : 'hit',
            0.21,
            undefined,
            t,
            u.flying ? 48 : u.mobile ? 19 : u.team === 1 ? 70 : 50,
          )
          this.damage(t, dmg, atkType)
          if (u.undead && !this.legacy && t.mobile && !t.divineTimer) {
            if (u.heroClass === 'regent') u.hp = Math.min(u.max, u.hp + 6 * u.skillRanks[2])
            if (u.kind === 'copter' || u.kind === 'knight') u.hp = Math.min(u.max, u.hp + 5)
            if ((u.kind === 'gryphon' || u.kind === 'arcane_tower') && !t.spellImmune)
              t.slowTimer = Math.max(t.slowTimer, 2)
          }
          // Special on-hit mechanics
          if (u.kind === 'mortar' || u.kind === 'cannon_tower' || u.kind === 'phoenix') {
            for (const s of this.units)
              if (s !== t && enemies(u, s) && !s.flying && distance(s, t) < 52)
                this.damage(s, dmg * 0.45, atkType)
          }
          if (u.team === 0 && u.kind === 'copter' && this.upgrades.flak > 0 && t.flying) {
            for (const s of this.units)
              if (s !== t && enemies(u, s) && s.flying && distance(s, t) < 60)
                this.damage(s, dmg * 0.5, atkType)
          }
          if (u.team === 0 && u.kind === 'tank' && this.upgrades.barrage > 0) {
            for (const s of this.units)
              if (s !== t && enemies(u, s) && distance(s, u) < 120)
                this.damage(s, 14, 'Piercing')
          }
          if (u.team === 0 && u.kind === 'gryphon' && this.upgrades.stormHammers > 0) {
            const bounce = this.units.find((s) => s !== t && enemies(u, s) && distance(s, t) < 75)
            if (bounce) this.damage(bounce, dmg * 0.5, 'Magic')
          }
          if (u.kind === 'breaker' || u.kind === 'arcane_tower') {
            if (t.maxMana > 0) t.mana = Math.max(0, t.mana - 20)
            if (t.timedLife > 0) this.damage(t, 20, 'Magic', true)
          }
          if (u.kind === 'hero' && u.heroClass === 'mountain_king' && u.skillRanks[2] > 0) {
            const chance = 15 + u.skillRanks[2] * 10
            if ((this.tick * 17 + u.id * 31) % 100 < chance) {
              this.damage(t, 25, 'Hero', true)
              if (!t.spellImmune) t.stunTimer = Math.max(t.stunTimer, 1.5)
              this.effect(t, 'strike', 0.45, 'BASH')
            }
          }
          if (u.kind === 'hero' && u.items.some((s) => s?.id === 'orb_fire')) {
            for (const s of this.units)
              if (s !== t && enemies(u, s) && distance(s, t) < 55)
                this.damage(s, 10, 'Magic', true)
          }
          this.sound('hit')
        }
      } else if (u.mobile && u.order !== 'hold') this.move(u, t, reach + t.r)
    } else if (u.order === 'march') {
      if (u.target) {
        const ally = this.find(u.target)
        if (ally && ally.team === u.team) {
          u.goal = pos(ally)
          if (distance(u, ally) <= u.r + ally.r + 36) this.assign(u, 'idle')
          else {
            if (!u.bridge) u.bridge = this.bridgeFor(u, ally)
            this.move(u, u.bridge ?? ally, u.r + ally.r + 28)
          }
          return
        }
        u.target = undefined
      }
      if (this.move(u, u.bridge ?? u.goal!, 9) && !u.bridge) this.assign(u, 'idle')
    } else if (u.order === 'patrol') {
      if (this.move(u, u.bridge ?? u.goal!, 9) && !u.bridge) {
        const oldGoal = u.goal!
        u.goal = pos(u.home)
        u.home = pos(oldGoal)
        u.dest = undefined
      }
    } else if ((u.team === 1 || u.team === 3) && u.mobile && distance(u, u.home) > 50)
      this.move(u, u.home, 12)
  }

  private tickZones() {
    this.zones = this.zones.filter((z) => {
      z.life -= dt
      z.tickAcc += dt
      if (z.kind === 'cloud') {
        for (const u of this.units)
          if (u.team === 1 && !u.mobile && distance(u, z) < z.r + u.r) u.cloudTimer = 0.25
      } else if ((z.kind === 'blizzard' || z.kind === 'flame_strike') && z.tickAcc >= 1.0) {
        z.tickAcc -= 1.0
        for (const u of this.units)
          if (u.team !== z.team && u.team !== 2 && u.hp > 0 && distance(u, z) < z.r + u.r)
            this.damage(u, z.dmg, 'Magic', true)
        this.effects.push({
          ...pos(z),
          kind: z.kind === 'blizzard' ? 'frost' : 'strike',
          life: 0.65,
          total: 0.65,
          radius: z.r,
        })
      }
      return z.life > 0
    })
  }

  raid() {
    this.raids++
    const barracks = this.units.find((u) => u.team === 1 && u.kind === 'barracks')
    this.enemyGold += 45
    const budget = Math.floor(this.enemyGold / 45)
    const n = barracks ? Math.min(9, this.raids + 2, budget) : Math.min(2, budget)
    this.enemyGold -= n * 45
    const intruders = this.army.filter((u) => u.x > 910)
    const threat = intruders.sort(
      (a, b) => distance(a, { x: 1218, y: 444 }) - distance(b, { x: 1218, y: 444 }),
    )[0]
    for (let i = 0; i < n; i++) {
      const ranged = this.enemyWood >= 30 && i % 3 === 2
      if (ranged) this.enemyWood -= 30
      const kind =
        !this.legacy &&
        i === 0 &&
        barracks &&
        this.raids >= 2 &&
        !this.units.some((v) => v.team === 1 && v.kind === 'hero')
          ? 'hero'
          : !this.legacy && barracks && this.raids >= 3 && i === 1
            ? 'knight'
            : !this.legacy && barracks && this.raids >= 4 && i === 3
              ? 'priest'
              : ranged
                ? 'archer'
                : 'guard'
      const u = this.spawn(kind, 1, 1090 + i * 17, 535)
      if (kind === 'hero') {
        u.heroClass = u.undead ? 'regent' : 'paladin'
        u.maxMana = u.mana = 180
        u.skillRanks = [1, 0, 0, 0]
        u.hp = u.max = 450
      }
      if (u.undead && !this.legacy && i === 0 && this.souls[1] >= 2) {
        this.souls[1] -= 2
        u.rally = threat ? pos(threat) : { x: 361, y: 424 }
        this.callShades(u, 2, 30)
        u.rally = undefined
      }
      this.assign(u, 'march', threat ?? { x: 361, y: 424 })
    }
    this.message = threat ? 'defend' : 'raid'
    this.nextRaid = this.tick + 1500
  }

  step() {
    if (this.result) return
    this.tick++
    this.history.length = this.tick
    this.effects = this.effects.filter((e) => (e.life -= dt) > 0)
    for (let i = 0; i < 4; i++) this._fallbackCds[i] = Math.max(0, this._fallbackCds[i] - dt)
    this.haste = Math.max(0, this.haste - dt)
    if (this.research > 0 && (this.research -= dt) <= 0.00001) {
      this.research = -1
      this.upgrades.siegecraft = 1
      this.message = 'research'
      this.sound('ready')
    }
    if (!this.legacy && this.tick % 20 === 0) {
      const side = this.undead ? 0 : 1
      const shrines = this.units.filter(
        (v) => v.team === side && v.hp > 0 && !v.progress && (v.kind === 'keep' || v.kind === 'farm'),
      )
      for (const u of this.units) {
        if (
          u.team === side &&
          u.mobile &&
          u.hp > 0 &&
          u.hp < u.max &&
          shrines.some((v) => distance(v, u) < (v.kind === 'keep' ? 180 : 125))
        )
          u.hp = Math.min(u.max, u.hp + 4)
        if (u.team === 1 && u.kind === 'hero' && u.hp > 0 && !u.stunTimer && u.skillCds[0] <= 0) {
          const foe = this.units.find(
            (v) => v.team === 0 && v.mobile && v.hp > 0 && distance(v, u) < (u.undead ? 80 : 140),
          )
          if (foe && u.undead) this.castHeroSpell(u, 0, u)
          if (foe && !u.undead && u.mana >= 50) {
            const ally = this.units.find(
              (v) => v.team === 1 && v.mobile && v.hp > 0 && v.hp < v.max * 0.65 && distance(v, u) < 150,
            )
            if (ally) {
              ally.hp = Math.min(ally.max, ally.hp + 75)
              u.mana -= 50
              u.skillCds[0] = 10
              this.effect(ally, 'heal')
            }
          }
        }
      }
    }
    this.tickZones()
    if (this.tick >= this.nextRaid) this.raid()
    for (const u of this.units) this.act(u)
    const moving = this.units.filter((u) => u.mobile && !u.flying)
    for (const u of moving)
      for (const v of moving) {
        if (u === v) continue
        const d = distance(u, v)
        if (d >= u.r + v.r + 3) continue
        const push = (u.r + v.r + 3 - d) * 0.19
        const p = {
          x: u.x + (d ? (u.x - v.x) / d : u.id > v.id ? 1 : -1) * push,
          y: u.y + ((u.y - v.y) / (d || 1)) * push,
        }
        if (this.nav.free(p)) Object.assign(u, p)
      }
    if (this.units.some((u) => !u.mobile && u.hp <= 0)) {
      this.units = this.units.filter((u) => u.hp > 0)
      this.rebuildNav()
    } else {
      this.units = this.units.filter((u) => u.hp > 0)
    }
  }
}
