import { forestTick } from './wild.ts'
import { Separation } from './separation.ts'
import { unitsById } from '../factions/roster.ts'
import { getMap, type MapId, type MapSpec } from '../maps.ts'
import { clamp, Navigation, distance, type Point } from '../navigation.ts'
import { type Faction, championsBySide } from '../factions/index.ts'
import { rivals } from '../factions/wild/rosters.ts'
import {
  type AttackType,
  type HeroClass,
  type ItemId,
  type ItemSlot,
  type UpgradeId,
} from '../factions/index.ts'
import { stats, type Kind, foodCost, type Recruit, type Structure } from '../factions/shared.ts'
import {
  dt,
  type Difficulty,
  type Order,
  type Zone,
  type Command,
  RULESET_VERSION,
  type RecordData,
  type Entity,
  type Effect,
  pos,
} from './entity.ts'
import { setup } from './setup.ts'
import { spawn, spawnHeroEntity } from './units.ts'
import { assign, move, registerEntityMap } from './movement.ts'
import { labor, valid, pay, rebuildNav } from './economy.ts'
import { canAttack, reach, power, armorOf, damage } from './combat.ts'
import { tickZones } from './abilities.ts'
import { raid, stepRival, updateRivalHero } from './ai.ts'
import { act } from './actions.ts'
import { issue } from './commands.ts'

export class Game {
  tick = 0
  serial = 0
  units: Entity[] = []
  private byId = new Map<number, Entity>()
  private visTick = -1
  private visCache = new Map<number, boolean>()
  private visAllies: { u: Entity; sight: number }[] = []
  private visArcanes: Entity[] = []
  private visFlares: Zone[] = []
  private separation = new Separation()
  readonly mapId: MapId
  readonly map: MapSpec
  nav: Navigation
  get camps() {
    return this.map.camps
  }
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
    {
      level: number
      xp: number
      points: number
      skillRanks: [number, number, number, number]
      items: (ItemSlot | null)[]
      dead: boolean
      maxMana: number
      maxHp: number
    }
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
  lastAlert?: { x: number; y: number; tick: number; kind: 'attack' | 'mine' }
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
    if (u.faction === 'nightelf') return base * (1.2 - 0.2 * this.daylight)
    if (u.undead && !this.legacy) return base * (1.08 - 0.08 * this.daylight)
    return base * (0.74 + 0.26 * this.daylight)
  }

  readonly faction: Faction
  readonly legacy: boolean
  readonly difficulty: Difficulty
  private rivalSide?: Faction
  private exploredBuildings = new Set<number>()
  souls = [0, 0]
  reserve = [0, 0]
  get rival(): Faction {
    return this.rivalSide ?? rivals[this.faction]
  }
  get undead() {
    return this.faction === 'undead'
  }
  get chosenHero() {
    const roster = championsBySide[this.faction]
    return roster[this.history.champion] ?? roster[0]
  }
  constructor(
    champion = 0,
    showcase = false,
    faction: Faction | 'legacy' = 'human',
    rival?: Faction,
    difficulty: Difficulty = 'normal',
    mapId: MapId = 'valley',
  ) {
    this.map = getMap(mapId)
    this.mapId = this.map.id
    this.nav = new Navigation(this.map)
    this.legacy = faction === 'legacy'
    this.faction = faction === 'legacy' ? 'human' : faction
    this.rivalSide = rival
    this.difficulty = difficulty
    this.nextRaid = this.legacy ? 3000 : difficulty === 'hard' ? 2200 : difficulty === 'relaxed' ? 3600 : 3000
    this.history = {
      version: RULESET_VERSION,
      champion,
      faction: this.legacy ? undefined : this.faction,
      ...(this.rivalSide ? { rival: this.rivalSide } : {}),
      ...(this.difficulty !== 'normal' ? { difficulty: this.difficulty } : {}),
      ...(this.mapId !== 'valley' ? { map: this.mapId } : {}),
      commands: [],
      length: 0,
    }
    setup(this, showcase)
  }
  hasFinished(kind: Kind, minTier = 1) {
    return this.units.some(
      (u) => u.team === 0 && u.kind === kind && !u.progress && u.hp > 0 && u.tier >= minTier,
    )
  }

  buildingReq(kind: Structure): string {
    if (kind === 'sanctum') return this.maxTier >= 2 ? '' : 'tier2'
    if (kind === 'workshop') return this.maxTier >= 2 && this.hasFinished('blacksmith') ? '' : 'workshop'
    if (kind === 'aviary') return this.maxTier >= 3 && this.hasFinished('mill') ? '' : 'aviary'
    return ''
  }

  recruitReq(kind: Recruit): string {
    if (kind === 'ballista') return this.upgrades.siegecraft > 0 || this.research === -1 ? '' : 'research'
    if (kind === 'knight') return this.maxTier >= 3 && this.hasFinished('blacksmith') ? '' : 'knight'
    if (kind === 'tank') return this.maxTier >= 3 ? '' : 'tier3'
    return ''
  }

  heroCountAll(): number {
    if (!this.legacy) {
      // Dead heroes retain their slot. Queuing a revival must not count it twice.
      const lords = new Set(this.heroRecords.keys())
      for (const u of this.units)
        if (!u.team && u.kind === 'altar') for (const { heroClass: id } of u.queue) if (id) lords.add(id)
      return lords.size
    }
    const alive = this.heroes.length
    const queued = this.units.reduce(
      (n, u) => n + (u.team === 0 ? u.queue.filter((q) => q.kind === 'hero').length : 0),
      0,
    )
    return alive + queued
  }

  heroPrice(id: HeroClass) {
    if (this.heroRecords.get(id)?.dead) return { gold: this.heroReviveCost(id), wood: 0 }
    return this.heroSummoned || this.heroCountAll() > 0 ? { gold: 425, wood: 100 } : { gold: 0, wood: 0 }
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
    const altar = this.units.find((u) => u.team === 0 && u.kind === 'altar' && u.queue[0]?.kind === 'hero')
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
    if (u.team === 0 || u.team === 2) return true
    if (u.team === 1 && !u.mobile && this.exploredBuildings.has(u.id)) return true
    if (this.visTick !== this.tick) {
      this.visTick = this.tick
      this.visCache.clear()
      this.visAllies = []
      this.visArcanes = []
      for (const v of this.units) {
        if (v.team !== 0 || v.hp <= 0) continue
        this.visAllies.push({ u: v, sight: this.sight(v) })
        if (v.kind === 'arcane_tower' && !v.progress) this.visArcanes.push(v)
      }
      this.visFlares = this.zones.filter((z) => z.kind === 'flare' && z.team === 0)
    }
    const cached = this.visCache.get(u.id)
    if (cached !== undefined) return cached
    let res = false
    const pad = !u.mobile ? u.r : 0
    // Invisible enemies require Arcane Tower true sight nearby
    if (u.invisTimer > 0 && !this.visArcanes.some((v) => distance(v, u) < 220)) {
      res = false
    } else if (this.visAllies.some((a) => distance(a.u, u) < a.sight + pad)) {
      res = true
    } else {
      res = this.visFlares.some((z) => distance(z, u) < z.r + pad)
    }
    if (res && u.team === 1 && !u.mobile) this.exploredBuildings.add(u.id)
    this.visCache.set(u.id, res)
    return res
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
      for (const q of u.queue) total += foodCost[q.kind]
    }
    return total
  }

  get time() {
    return this.tick * dt
  }

  indexEntity(u: Entity) {
    this.byId.set(u.id, u)
    registerEntityMap(u, this.mapId)
    this.visTick = -1
  }

  removeEntity(id: number) {
    this.byId.delete(id)
    this.visTick = -1
  }

  find(id?: number) {
    if (id === undefined) return undefined
    const u = this.byId.get(id)
    return u && u.hp > 0 ? u : undefined
  }

  spawn(kind: Kind, team: number, x: number, y: number) {
    return spawn(this, kind, team, x, y)
  }

  spawnHeroEntity(heroClass: HeroClass, x: number, y: number) {
    return spawnHeroEntity(this, heroClass, x, y)
  }

  effect(p: Point, kind: string, total = 0.55, label?: string, end?: Point, launch?: number) {
    this.effects.push({ ...pos(p), kind, total, life: total, label, launch, end: end && pos(end) })
  }

  assign(u: Entity, order: Order, p?: Point, target?: number) {
    return assign(u, order, p, target)
  }

  valid(kind: Structure, p: Point) {
    return valid(this, kind, p)
  }

  pay(k: Kind) {
    return pay(this, k)
  }

  issue(a: Command, record = true): string {
    return issue(this, a, record)
  }

  canAttack(u: Entity, v: Entity) {
    return canAttack(u, v)
  }

  reach(u: Entity) {
    return reach(this, u)
  }

  power(u: Entity): number {
    return power(this, u)
  }

  armorOf(u: Entity) {
    return armorOf(this, u)
  }

  damage(u: Entity, n: number, attackType: AttackType = '', isSpell = false) {
    return damage(this, u, n, attackType, isSpell)
  }

  awardXp(gain: number) {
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
    return move(this, u, to, reach)
  }

  labor(u: Entity) {
    return labor(this, u)
  }

  act(u: Entity) {
    return act(this, u)
  }

  raid() {
    return raid(this)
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
      stepRival(this)
      if (this.faction === 'nightelf' || this.rival === 'nightelf')
        forestTick(this, this.faction === 'nightelf' ? 0 : 1)
      const side = this.undead ? 0 : 1
      const shrines = this.units.filter(
        (v) => v.team === side && v.hp > 0 && !v.progress && unitsById[v.unitId].sanctuary > 0,
      )
      for (const u of this.units) {
        if (
          u.team === side &&
          u.mobile &&
          u.hp > 0 &&
          u.hp < u.max &&
          shrines.some((v) => distance(v, u) < unitsById[v.unitId].sanctuary)
        )
          u.hp = Math.min(u.max, u.hp + 4)
        if (u.team === 1 && u.kind === 'hero') updateRivalHero(this, u)
      }
    }
    tickZones(this)
    if (this.tick >= this.nextRaid) this.raid()
    for (const u of this.units) this.act(u)
    this.separation.resolve(this.units, this.nav)
    let hasDead = false
    let removedStatic = false
    for (const u of this.units) {
      if (u.hp <= 0) {
        hasDead = true
        if (!u.mobile) removedStatic = true
        this.byId.delete(u.id)
      }
    }
    if (hasDead) {
      this.units = this.units.filter((u) => u.hp > 0)
      if (removedStatic) rebuildNav(this)
    }
    this.visTick = -1
  }
}
