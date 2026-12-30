import { clamp, Navigation, distance, land, type Point } from './navigation.ts'

export const dt = 0.05
export const stats = {
  keep: [1500, 0, 0, 57, 0, 0, 0],
  altar: [900, 0, 0, 38, 180, 50, 12],
  barracks: [850, 0, 0, 42, 160, 60, 10],
  tower: [510, 21, 147, 30, 115, 50, 9],
  farm: [500, 0, 0, 30, 80, 20, 6],
  mine: [1, 0, 0, 42, 0, 0, 0],
  grove: [1, 0, 0, 35, 0, 0, 0],
  hero: [570, 33, 22, 13, 0, 0, 10],
  ballista: [235, 24, 192, 14, 175, 65, 11],
  guard: [195, 16, 15, 10, 135, 0, 6],
  archer: [115, 15, 120, 10, 125, 30, 7],
  worker: [96, 6, 14, 9, 75, 0, 5],
} as const // hp, damage, reach, footprint, gold, timber, build/train seconds

export type Kind = keyof typeof stats
export const foodCost: Record<Kind, number> = {
  keep: 0,
  altar: 0,
  barracks: 0,
  tower: 0,
  farm: 0,
  mine: 0,
  grove: 0,
  worker: 1,
  guard: 2,
  archer: 2,
  ballista: 3,
  hero: 5,
}
export const unitMeta: Record<
  Kind,
  { armor: number; armorType: string; attackType: string; spread: number; str?: number; agi?: number; int?: number }
> = {
  keep: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  altar: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  barracks: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  tower: { armor: 5, armorType: 'Fortified', attackType: 'Piercing', spread: 3 },
  farm: { armor: 5, armorType: 'Fortified', attackType: '', spread: 0 },
  mine: { armor: 0, armorType: 'Divine', attackType: '', spread: 0 },
  grove: { armor: 0, armorType: 'Fortified', attackType: '', spread: 0 },
  hero: { armor: 4, armorType: 'Hero', attackType: 'Hero', spread: 5, str: 22, agi: 14, int: 17 },
  ballista: { armor: 2, armorType: 'Heavy', attackType: 'Siege', spread: 6 },
  guard: { armor: 2, armorType: 'Heavy', attackType: 'Normal', spread: 2 },
  archer: { armor: 0, armorType: 'Medium', attackType: 'Piercing', spread: 3 },
  worker: { armor: 0, armorType: 'Medium', attackType: 'Normal', spread: 1 },
}

export type ItemId = 'hp_potion' | 'mp_potion' | 'scroll_speed'
export type ItemSlot = { id: ItemId; charges: number }
export type Recruit = 'worker' | 'guard' | 'archer' | 'ballista' | 'hero'
export type Structure = 'farm' | 'tower' | 'barracks' | 'altar'
export type Order = 'idle' | 'walk' | 'march' | 'patrol' | 'hold' | 'attack' | 'gather' | 'build' | 'repair'
export type Spell = 'strike' | 'heal' | 'haste'
export type Upkeep = 'none' | 'low' | 'high'
export type Command =
  | { type: 'order'; order: Order; ids: number[]; p: Point; target?: number; enqueue?: boolean }
  | { type: 'talent'; skill: Spell }
  | { type: 'potion' }
  | { type: 'useItem'; slot: number }
  | { type: 'research' }
  | { type: 'place'; kind: Structure; id: number; p: Point }
  | { type: 'train'; id: number; kind: Recruit }
  | { type: 'cast'; skill: Spell; p: Point }
  | { type: 'rally'; id: number; p: Point }
  | { type: 'cancel'; id: number; index?: number }
  | { type: 'cancelBuild'; id: number }
export type RecordData = {
  champion: number
  commands: { tick: number; action: Command }[]
  length: number
}
export type Entity = Point & {
  id: number
  team: number
  kind: Kind
  hp: number
  max: number
  r: number
  mobile: boolean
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
  rally?: Point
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
}
export const cost = { strike: 35, heal: 45, haste: 30 }
export const enemies = (a: Entity, b: Entity) =>
  a.team + b.team === 1 || (a.team + b.team === 3 && (a.team === 0 || b.team === 0))
export const camps = [
  { x: 310, y: 212 },
  { x: 404, y: 721 },
]
export const isResource = (u: Entity) => u.kind === 'mine' || u.kind === 'grove'
export const pos = (p: Point) => ({ x: p.x, y: p.y })

export class Game {
  tick = 0
  serial = 0
  units: Entity[] = []
  nav = new Navigation()
  effects: Effect[] = []
  gold = 500
  wood = 150
  mana = 150
  level = 1
  xp = 0
  research = 0
  points = 1
  ranks = { strike: 1, heal: 1, haste: 1 }
  heroSummoned = false
  heroDead = false
  items: (ItemSlot | null)[] = [null, null, null, null, null, null]
  get potions(): number {
    return this.items.reduce((n, s) => n + (s?.id === 'hp_potion' ? s.charges : 0), 0)
  }
  get daylight() {
    return clamp(1.2 + Math.cos((this.time * Math.PI) / 100) * 1.6, 0, 1)
  }
  sight(u: Entity) {
    return (u.kind === 'tower' ? 305 : u.mobile ? 223 : 252) * (0.74 + 0.26 * this.daylight)
  }
  kills = 0
  enemyGold = 60
  enemyWood = 30
  nextRaid = 3000 // 150s grace period for WC3 opening from 5 peasants + Town Hall
  raids = 0
  haste = 0
  cds = { strike: 0, heal: 0, haste: 0 }
  result = '' as '' | 'win' | 'loss'
  history: RecordData
  message = ''
  sound = (_name: string) => {}

  constructor(champion = 0, showcase = false) {
    this.history = { champion, commands: [], length: 0 }
    this.spawn('keep', 0, 361, 424)
    // Shared map resources
    const mine = this.spawn('mine', 2, 145, 313)
    const grove = this.spawn('grove', 2, 189, 568)
    this.spawn('grove', 2, 547, 210)
    this.spawn('mine', 2, 492, 778)
    this.spawn('grove', 2, 1050, 774)
    this.spawn('mine', 2, 985, 295)
    // Enemy base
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
      // Lively scenic base for Main Menu backdrop & lighting benchmark
      this.spawn('barracks', 0, 488, 362)
      this.spawn('tower', 0, 243, 432)
      this.spawn('farm', 0, 319, 537)
      this.spawn('altar', 0, 455, 530)
      const h = this.spawn('hero', 0, 441, 471)
      if (champion === 1) h.hp = h.max = 740
      this.heroSummoned = true
      this.items[0] = { id: 'hp_potion', charges: 1 }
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
      // Authentic Warcraft III Human start: ONLY 1 Town Hall + 5 idle Peasants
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

  heroReviveCost() {
    return 100 + this.level * 25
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
  get upkeep(): Upkeep {
    const s = this.supply
    return s <= 50 ? 'none' : s <= 80 ? 'low' : 'high'
  }
  addItem(id: ItemId, count = 1) {
    const existing = this.items.find((s) => s?.id === id)
    if (existing) {
      existing.charges += count
      return true
    }
    const idx = this.items.findIndex((s) => !s)
    if (idx === -1) return false
    this.items[idx] = { id, charges: count }
    return true
  }
  visible(u: Entity) {
    return (
      u.team === 0 || !u.mobile || this.units.some((v) => v.team === 0 && distance(v, u) < this.sight(v))
    )
  }
  get hero() {
    return this.units.find((u) => u.kind === 'hero' && u.hp > 0)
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
  spawn(kind: Kind, team: number, x: number, y: number) {
    const [hp, , , r] = stats[kind],
      mobile = r < 20
    const p = mobile ? this.nav.nearest({ x, y }) : { x, y }
    const unit: Entity = {
      kind,
      team,
      ...p,
      hp,
      max: hp,
      r,
      id: ++this.serial,
      mobile,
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
    }
    this.units.push(unit)
    if (!mobile) this.nav.block(unit, r)
    return unit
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
  issue(a: Command, record = true): string {
    if (this.result) return 'ended'
    if (a.type === 'research') {
      if (this.research !== 0) return 'invalid'
      if (this.gold < 160 || this.wood < 90) return 'funds'
      this.gold -= 160
      this.wood -= 90
      this.research = 15
    } else if (a.type === 'talent') {
      if (!this.points || this.ranks[a.skill] >= 3 || !this.hero) return 'invalid'
      this.ranks[a.skill]++
      this.points--
      this.effect(this.hero, 'heal', 0.85, '★')
    } else if (a.type === 'potion') {
      const slot = this.items.findIndex((s) => s?.id === 'hp_potion' && s.charges > 0)
      if (slot === -1) return 'potion'
      return this.issue({ type: 'useItem', slot }, record)
    } else if (a.type === 'useItem') {
      const s = this.items[a.slot]
      const h = this.hero
      if (!h || !s || s.charges <= 0) return 'potion'
      if (s.id === 'hp_potion') {
        if (h.hp >= h.max) return 'potion'
        h.hp = Math.min(h.hp + 240, h.max)
        this.effect(h, 'heal', 0.7, '+240')
        this.sound('heal')
      } else if (s.id === 'mp_potion') {
        if (this.mana >= 150) return 'potion'
        this.mana = Math.min(150, this.mana + 100)
        this.effect(h, 'haste', 0.7, '+100 MP')
        this.sound('heal')
      } else if (s.id === 'scroll_speed') {
        this.haste = Math.max(this.haste, 8)
        this.effect(h, 'haste', 0.85)
        this.sound('haste')
      }
      s.charges--
      if (s.charges <= 0) this.items[a.slot] = null
    } else if (a.type === 'cast') {
      const h = this.hero,
        s = a.skill
      if (!h || this.cds[s] > 0 || this.mana < cost[s]) return 'cooldown'
      if (s === 'strike' && distance(h, a.p) > 215) return 'range'
      this.mana -= cost[s]
      this.cds[s] = { strike: 7, heal: 15, haste: 21 }[s]
      this.effect(s === 'strike' ? a.p : h, s, 0.85)
      this.sound(s)
      if (s === 'haste') this.haste = 10 + 4 * (this.ranks.haste - 1)
      for (const u of this.units) {
        if (s === 'strike' && enemies(h, u) && distance(u, a.p) < 76 + u.r)
          this.damage(u, 80 + this.level * 12 + 40 * (this.ranks.strike - 1))
        if (s === 'heal' && u.team === 0 && u.mobile && distance(u, h) < 145)
          u.hp = Math.min(u.max, u.hp + 115 + 55 * (this.ranks.heal - 1))
      }
    } else if (a.type === 'order') {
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
        const p = a.target
          ? a.p
          : this.nav.nearest({
              x: a.p.x + 28 * ((i % cols) - (cols - 1) / 2),
              y: a.p.y + 26 * (Math.floor(i / cols) - (Math.ceil(squad.length / cols) - 1) / 2),
            })
        if (['build', 'gather', 'repair'].includes(a.order) && u.kind !== 'worker') return
        const crossing =
          !a.enqueue && (a.order === 'march' || a.order === 'walk' || a.order === 'patrol')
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
        if (!this.pay(a.kind)) return 'funds'
        const b = this.spawn(a.kind, 0, a.p.x, a.p.y)
        b.progress = stats[b.kind][6]
        b.hp = b.max * 0.2
        u.pending = []
        this.assign(u, 'build', b, b.id)
        for (const x of this.units) x.dest = undefined
      } else if (a.type === 'rally') {
        u.rally = this.nav.nearest(a.p)
        this.effect(u.rally, 'point')
      } else if (a.type === 'train') {
        const expected =
          a.kind === 'worker' ? 'keep' : a.kind === 'hero' ? 'altar' : 'barracks'
        if (u.kind !== expected) return 'invalid'
        if (a.kind === 'ballista' && this.research !== -1) return 'research'
        if (a.kind === 'hero') {
          const alreadyQueued = this.units.some(
            (v) => v.team === 0 && v.kind === 'altar' && v.queue.includes('hero'),
          )
          if (this.hero || alreadyQueued) return 'invalid'
        }
        if (u.queue.length >= 7) return 'queue'
        if (this.supply + foodCost[a.kind] > this.capacity) return 'supply'
        if (a.kind === 'hero') {
          if (this.heroDead) {
            const gCost = this.heroReviveCost()
            if (this.gold < gCost) return 'funds'
            this.gold -= gCost
          }
          // First hero summon is free of gold & lumber in Warcraft III
        } else if (!this.pay(a.kind)) {
          return 'funds'
        }
        u.queue.push(a.kind)
      } else if (a.type === 'cancel') {
        if (!u.queue.length) return 'invalid'
        const idx =
          a.index !== undefined ? clamp(a.index, 0, u.queue.length - 1) : u.queue.length - 1
        const [k] = u.queue.splice(idx, 1)
        if (k) {
          if (k === 'hero') {
            if (this.heroDead) this.gold += this.heroReviveCost()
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
  reach(u: Entity) {
    return u.kind === 'hero' && this.history.champion === 3 ? 115 : stats[u.kind][2]
  }
  power(u: Entity) {
    return (
      stats[u.kind][1] +
      (u.kind === 'hero' ? (this.level - 1) * 6 + (this.history.champion === 2 ? 8 : 0) : 0)
    )
  }
  damage(u: Entity, n: number) {
    if (u.hp <= 0) return
    u.hp -= n
    u.flash = 0.15
    if (u.hp > 0) return
    this.effect(u, 'burst', 0.65)
    if (u.team === 1 || u.team === 3) {
      this.kills++
      this.xp += u.team === 3 ? 35 : u.mobile ? 25 : 50
      if (u.team === 3 && !this.units.some((v) => v.camp === u.camp && v.hp > 0)) {
        this.gold += 120
        this.addItem('hp_potion', 1)
        this.addItem('mp_potion', 1)
        this.message = 'camp'
        this.effect(u, 'mine', 1.8, '+120')
      }
      if (this.xp >= 100) {
        this.xp -= 100
        this.level++
        if (this.level < 7) this.points++
        if (this.hero) {
          this.hero.max += 55
          this.hero.hp = this.hero.max
          this.effect(this.hero, 'heal', 1.2, '↑ ' + this.level)
        }
      }
    }
    if (u.kind === 'hero') {
      this.heroDead = true
      this.message = 'heroDead'
    }
    if (u.kind === 'keep') this.result = u.team ? 'win' : 'loss'
  }
  move(u: Entity, to: Point, reach: number) {
    if (distance(u, to) <= reach) return true
    if (!u.dest || distance(to, u.dest) > 9 || !u.route.length) {
      u.dest = pos(to)
      u.route = this.nav.route(u, to, reach)
    }
    const p = u.route[0]
    if (!p) return false
    const d = distance(u, p),
      step = dt * (u.kind === 'ballista' ? 33 : u.kind === 'hero' ? 64 : !u.team ? 56 : 43)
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
    const target = u.cargo ? this.units.find((v) => v.team === u.team && v.kind === 'keep')! : b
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
              : 20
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
      if (b.progress > 0) {
        // Human Power-Building: first builder contributes 1.0x, each extra builder adds 0.6x
        let rank = 0
        for (const w of this.units) {
          if (w === u) break
          if (
            w.team === u.team &&
            w.order === 'build' &&
            w.target === b.id &&
            distance(w, b) <= b.r + 22
          )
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
  act(u: Entity) {
    u.moving = false
    u.cooldown -= dt
    u.flash -= dt
    u.swing -= dt
    if (u.progress || isResource(u) || u.hp <= 0) return
    if (u.queue.length) {
      const nextKind = u.queue[0]
      u.work += dt
      const needed = this.buildTime(nextKind, this.heroDead)
      if (u.work >= needed) {
        u.queue.shift()
        const spawnP = { x: u.x + 10, y: u.y + u.r + 8 }
        const recruit = this.spawn(nextKind, 0, spawnP.x, spawnP.y)
        if (nextKind === 'hero') {
          recruit.hp = recruit.max =
            (this.history.champion === 1 ? 740 : 570) + (this.level - 1) * 55
          this.mana = 150
          if (!this.heroSummoned) {
            this.heroSummoned = true
            this.addItem('hp_potion', 1)
          }
          this.heroDead = false
          this.message = 'revived'
          this.effect(recruit, 'heal', 1.1, '★')
        }
        if (u.rally) this.assign(recruit, 'march', u.rally)
        else if (nextKind !== 'worker') this.assign(recruit, 'march', { x: u.x + 64, y: u.y + 54 })
        u.work = 0
        this.sound('ready')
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
    if (u.order === 'attack' && !t) {
      this.assign(u, 'idle')
      return
    }
    const reach = this.reach(u)
    const sight = u.team === 3 ? 87 : u.order === 'hold' || !u.mobile ? reach : Math.max(104, reach + 12)
    if (t && u.order !== 'attack' && distance(u, t) > sight + t.r + 20) t = undefined
    if (!t) {
      let min = Infinity
      for (const v of this.units)
        if (enemies(u, v) && v.hp > 0) {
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
          u.cooldown =
            (u.kind === 'ballista' ? 2.4 : u.kind === 'hero' ? 0.93 : 1.25) *
            (!u.team && this.haste > 0 ? 0.6 : 1)
          u.swing = 0.3
          this.effect(
            u,
            reach > 80 ? 'bolt' : 'hit',
            0.21,
            undefined,
            t,
            u.mobile ? 19 : u.team === 1 ? 70 : 50,
          )
          this.damage(t, this.power(u) * (u.kind === 'ballista' && !t.mobile ? 4 : 1))
          this.sound('hit')
        }
      } else if (u.mobile && u.order !== 'hold') this.move(u, t, reach + t.r)
    } else if (u.order === 'march') {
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
      const u = this.spawn(ranged ? 'archer' : 'guard', 1, 1090 + i * 17, 535)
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
    for (const k of ['strike', 'heal', 'haste'] as const) this.cds[k] = Math.max(0, this.cds[k] - dt)
    this.haste = Math.max(0, this.haste - dt)
    this.mana = Math.min(150, this.mana + dt * (this.history.champion === 0 ? 2.6 : 1.8))
    if (this.research > 0 && (this.research -= dt) <= 0.00001) {
      this.research = -1
      this.message = 'research'
      this.sound('ready')
    }
    if (this.tick >= this.nextRaid) this.raid()
    for (const u of this.units) this.act(u)
    const moving = this.units.filter((u) => u.mobile)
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
