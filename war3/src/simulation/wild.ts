import { distance, type Point } from '../navigation.ts'
import { radii } from '../factions/wild/heroes.ts'
import { reserveCap } from '../factions/wild/rosters.ts'
import { type Entity, enemies, pos } from './entity.ts'
import type { Game } from './game.ts'

export function earn(game: Game, team: number, amount = 1) {
  game.reserve[team] = Math.min(reserveCap, game.reserve[team] + amount)
}

export function forestTick(game: Game, team: number) {
  // Each pool and the starting tree collect dew, even while an army is away.
  const night = game.daylight < 0.5
  const refill = game.tick % (night ? 160 : 360) === 0
  for (const u of game.units) {
    if (u.team !== team || u.hp <= 0 || u.progress) continue
    if (refill && (u.kind === 'farm' || u.kind === 'keep')) earn(game, team)
    if (night && u.mobile && !u.focus && u.order !== 'attack') u.hp = Math.min(u.max, u.hp + 3)
  }
}

function troops(game: Game, source: Entity, p: Point, r: number) {
  return game.units.filter((u) => u.team === source.team && u.hp > 0 && u.mobile && distance(u, p) <= r)
}
export function battleRite(
  game: Game,
  u: Entity,
  key: 'drums' | 'totem' | 'dew' | 'thorns',
  p: Point,
  r: number,
) {
  const orc = u.faction === 'orc'
  const center = key === 'thorns' ? p : u
  if (key === 'thorns') {
    for (const v of game.units)
      if (enemies(u, v) && v.mobile && v.hp > 0 && !v.spellImmune && !v.divineTimer && distance(v, p) < r) {
        v.stunTimer = Math.max(v.stunTimer, 1.5)
        game.damage(v, 36, 'Magic', true)
      }
  } else if (key === 'totem') {
    summon(game, u, 'elemental', 2, 22)
  } else
    for (const v of troops(game, u, center, r)) {
      if (key === 'drums') v.frenzy = Math.max(v.frenzy, 9)
      else if (key === 'dew') {
        v.hp = Math.min(v.max, v.hp + 95)
        v.mana = Math.min(v.maxMana, v.mana + 40)
      }
    }
  pulse(game, center, r, orc)
}
function pulse(game: Game, p: Point, radius: number, orc: boolean) {
  game.effects.push({ ...pos(p), kind: orc ? 'ember' : 'moon', life: 0.85, total: 0.85, radius })
  game.sound(orc ? 'strike' : 'heal')
}
function summon(game: Game, u: Entity, kind: 'elemental' | 'phoenix', count: number, life: number) {
  for (let i = 0; i < count; i++) {
    const a = (2 * Math.PI * i) / count
    const v = game.spawn(kind, u.team, u.x + (u.r + 26) * Math.cos(a), u.y + (u.r + 26) * Math.sin(a))
    v.level = u.level
    v.timedLife = life
    if (count === 5) v.frenzy = life
    if (u.team === 1) game.assign(v, 'march', game.map.playerBase)
    else if (u.rally) game.assign(v, 'march', u.rally)
  }
}
export function castWild(game: Game, h: Entity, id: string, p: Point, rank: number) {
  const radius = radii[id]
  const orc = h.faction === 'orc'
  if (id === 'lunge') {
    const to = game.nav.nearest(p)
    h.x = to.x
    h.y = to.y
    game.assign(h, 'idle')
    p = to
  }
  pulse(game, p, radius, orc)
  switch (id) {
    case 'howl':
      return summon(game, h, 'elemental', rank, 25)
    case 'pride':
      return summon(game, h, 'elemental', 4, 40)
    case 'stampede':
      return summon(game, h, 'elemental', 5, 40)
    case 'colossus':
    case 'herald':
      return summon(game, h, 'phoenix', 1, 45)
    case 'veil':
      h.invisTimer = 4 + rank * 3
      h.divineTimer = 1 + rank
      game.assign(h, 'idle')
      return
    case 'meteor':
    case 'caldera': {
      const life = orc ? 6.05 : 7.05
      game.zones.push({
        ...pos(p),
        kind: orc ? 'flame_strike' : 'blizzard',
        team: h.team,
        r: radius,
        life,
        total: life,
        tickAcc: 0,
        dmg: orc ? 57 : 45,
      })
      return
    }
    case 'blooming':
    case 'rain':
    case 'tailwind':
    case 'warcry':
    case 'temper':
    case 'halo':
      for (const v of troops(game, h, p, radius)) {
        if (id === 'blooming' || id === 'rain')
          v.hp = Math.min(v.max, v.hp + (id === 'rain' ? 65 : 90) * rank + 40)
        if (id === 'rain' || id === 'tailwind') v.slowTimer = 0
        if (id === 'tailwind' || id === 'warcry') v.frenzy = Math.max(v.frenzy, 4 + rank * 2)
        if (id === 'temper') v.innerFireTimer = Math.max(v.innerFireTimer, 7 + rank * 5)
        if (id === 'halo') v.divineTimer = Math.max(v.divineTimer, 0.6 + rank * 0.75)
      }
      return
  }
  for (const v of game.units) {
    if (v.hp <= 0 || !enemies(h, v) || v.divineTimer || v.spellImmune || distance(v, p) > radius + v.r)
      continue
    let damage = 38 + 40 * rank
    switch (id) {
      case 'cleave':
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 1)
        break
      case 'fork':
        v.mana = Math.max(0, v.mana - rank * 30)
        break
      case 'twister':
        damage = 165
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 4)
        break
      case 'fang':
        v.slowTimer = Math.max(v.slowTimer, 3 + rank * 2)
        break
      case 'slag':
        if (!v.mobile) damage *= 2
        break
      case 'snare':
        damage = 35 * rank
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 1 + rank)
        break
      case 'salvo':
        damage += 18
        break
      case 'crescent':
        h.hp = Math.min(h.max, h.hp + 18 * rank)
        break
      case 'solstice':
        damage = 190
        if (!v.mobile) v.cloudTimer = 12
        break
      case 'lunge':
        damage += 10
        break
    }
    game.damage(v, damage, 'Magic', true)
  }
}
