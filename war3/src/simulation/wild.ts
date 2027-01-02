import { distance, type Point } from '../navigation.ts'
import { radii } from '../factions/wild/heroes.ts'
import { reserveCap } from '../factions/wild/rosters.ts'
import { type Entity, enemies, pos } from './entity.ts'
import type { Game } from './game.ts'

export function earn(game: Game, team: number, amount = 1) {
  game.reserve[team] = Math.min(reserveCap, game.reserve[team] + amount)
}

export function forestTick(game: Game, team: number) {
  // Each Moon Well and the Tree of Life collect Dew, even while an army is away.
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
  if (id === 'blink') {
    const to = game.nav.nearest(p)
    h.x = to.x
    h.y = to.y
    game.assign(h, 'idle')
    p = to
  }
  pulse(game, p, radius, orc)
  switch (id) {
    case 'feral_spirit':
      return summon(game, h, 'elemental', rank, 30)
    case 'mirror_image':
      return summon(game, h, 'elemental', rank, 25)
    case 'force_of_nature':
      return summon(game, h, 'elemental', rank + 1, 30)
    case 'vengeance':
      return summon(game, h, 'phoenix', 1, 45)
    case 'wind_walk':
      h.invisTimer = 2 + rank * 4
      h.divineTimer = 1 + rank
      h.frenzy = Math.max(h.frenzy, 4 + rank * 2)
      game.assign(h, 'idle')
      return
    case 'reincarnation':
      h.hp = h.max
      h.divineTimer = Math.max(h.divineTimer, 3)
      break
    case 'metamorphosis':
      if (h.avatarTimer <= 0) {
        h.max += 300
        h.hp += 300
      }
      h.avatarTimer = 25
      h.spellImmune = true
      break
    case 'bladestorm':
      h.divineTimer = Math.max(h.divineTimer, 2.5)
      break
    case 'big_bad_voodoo':
      for (const v of troops(game, h, p, radius)) {
        v.divineTimer = Math.max(v.divineTimer, 5)
        v.hp = Math.min(v.max, v.hp + 140)
      }
      return
    case 'scout':
      game.zones.push({
        ...pos(p),
        kind: 'flare',
        team: h.team,
        r: radius,
        life: 6 + 6 * rank,
        total: 6 + 6 * rank,
        dmg: 0,
        tickAcc: 0,
      })
      for (const v of troops(game, h, h, 145)) v.frenzy = Math.max(v.frenzy, 4 + rank * 2)
      return
    case 'earthquake':
    case 'starfall': {
      const life = 7.05
      game.zones.push({
        ...pos(p),
        kind: orc ? 'flame_strike' : 'blizzard',
        team: h.team,
        r: radius,
        life,
        total: life,
        tickAcc: 0,
        dmg: orc ? 55 : 48,
      })
      return
    }
    case 'healing_wave':
    case 'tranquility':
      for (const v of troops(game, h, p, radius)) {
        v.hp = Math.min(v.max, v.hp + (id === 'tranquility' ? 220 : 40 + 65 * rank))
        v.slowTimer = 0
      }
      return
  }
  for (const v of game.units) {
    if (v.hp <= 0 || !enemies(h, v) || v.divineTimer || v.spellImmune || distance(v, p) > radius + v.r)
      continue
    let damage = 35 + 45 * rank
    switch (id) {
      case 'shockwave':
        damage = 35 + 45 * rank
        break
      case 'war_stomp':
        damage = 25 + 35 * rank
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 1 + rank)
        break
      case 'reincarnation':
        damage = 160
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 2)
        break
      case 'chain_lightning':
        damage = 40 + 45 * rank
        v.mana = Math.max(0, v.mana - rank * 30)
        break
      case 'hex':
        damage = 25 + 25 * rank
        if (v.mobile) {
          v.polyTimer = Math.max(v.polyTimer, 0.5 + rank * 1.5)
          v.stunTimer = Math.max(v.stunTimer, 0.5 + rank * 1.5)
        }
        break
      case 'bladestorm':
        damage = 190
        break
      case 'searing_arrows':
        damage = 35 + 45 * rank
        break
      case 'entangling_roots':
        damage = 15 + 30 * rank
        if (v.mobile) v.stunTimer = Math.max(v.stunTimer, 1 + rank)
        break
      case 'mana_burn': {
        const burned = 10 + 50 * rank
        v.mana = Math.max(0, v.mana - burned)
        damage = burned
        break
      }
      case 'immolation':
        damage = 25 + 35 * rank
        h.hp = Math.min(h.max, h.hp + 18 * rank)
        break
      case 'metamorphosis':
        damage = 120
        break
      case 'fan_of_knives':
        damage = 35 + 45 * rank
        break
      case 'blink':
        damage = 48 + 40 * rank
        break
    }
    game.damage(v, damage, 'Magic', true)
  }
}
