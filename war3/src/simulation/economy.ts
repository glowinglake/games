import { earn } from './wild.ts'
import { Navigation, distance, land, type Point } from '../navigation.ts'
import { stats, type Kind, type Structure } from '../factions/shared.ts'
import { dt, type Entity, isDropoff } from './entity.ts'

import { type Game } from './game.ts'
export function labor(game: Game, u: Entity) {
  const b = game.find(u.target)
  if (!b) return game.assign(u, 'idle')
  const lumber = b.kind === 'grove'
  if (u.faction === 'nightelf' && lumber && u.order === 'gather') {
    u.cargo = false
    if (!game.move(u, b, b.r + 14)) return
    u.swing = 0.22
    if ((u.work += dt) >= 4) {
      const amount = u.team ? 10 : 12 + game.upgrades.lumber * 3
      if (u.team) game.enemyWood += amount
      else {
        game.wood += amount
        game.effect(u, 'grove', 0.8, '+' + amount)
      }
      u.work = 0
    }
    return
  }
  if (u.undead && !game.legacy && u.order === 'gather' && b.kind === 'mine') {
    u.cargo = false
    if (!game.move(u, b, b.r + 14)) return
    u.swing = 0.22
    if ((u.work += dt) >= 4) {
      const amount = u.team ? 11 : game.upkeep === 'high' ? 4 : game.upkeep === 'low' ? 7 : 10
      if (u.team) game.enemyGold += amount
      else game.gold += amount
      u.work = 0
      if (!u.team) game.effect(u, 'soul', 0.9, '+' + amount)
    }
    return
  }
  const dropoff = game.units
    .filter((v) => v.team === u.team && !v.progress && isDropoff(v, lumber))
    .sort((x, y) => distance(x, u) - distance(y, u))[0]
  const target = u.cargo ? dropoff : b
  const reach = target ? target.r + (u.order === 'gather' ? 13 : 18) : 0
  if (!target || !game.move(u, target, reach)) return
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
      const upkMult = game.upkeep === 'high' ? 0.4 : game.upkeep === 'low' ? 0.7 : 1.0
      const amount =
        u.team === 1 ? (mining ? 23 : 18) : mining ? Math.round(18 * upkMult) : 20 + game.upgrades.lumber * 5
      if (!mining && u.faction === 'orc') earn(game, u.team)
      if (u.team === 1) {
        if (mining) game.enemyGold += amount
        else game.enemyWood += amount
      } else if (mining) game.gold += amount
      else game.wood += amount
      game.effect(u, b.kind, 0.95, '+' + amount)
      u.cargo = false
    }
    u.work = 0
    u.dest = undefined
  } else {
    u.swing = u.work % 0.5
    if (b.progress > 0 && b.undead) {
      b.manifesting = true
      game.effect(b, 'soul', 1)
      game.assign(u, 'idle')
    } else if (b.progress > 0) {
      let rank = 0
      for (const w of game.units) {
        if (w === u) break
        if (w.team === u.team && w.order === 'build' && w.target === b.id && distance(w, b) <= b.r + 22)
          rank++
      }
      const rate = rank === 0 ? 1.0 : 0.6
      b.hp = Math.min(b.max, b.hp + (dt * rate * b.max * 0.8) / stats[b.kind][6])
      b.progress = Math.max(0, b.progress - dt * rate)
      if (!b.progress) {
        game.sound('ready')
        game.effect(b, 'point')
      }
    } else {
      b.hp = Math.min(b.max, b.hp + dt * 15)
      if (b.hp === b.max) game.assign(u, 'idle')
    }
  }
}
export function valid(game: Game, kind: Structure, p: Point) {
  const r = stats[kind][3]
  return (
    p.x < 635 &&
    [0, 1, 2, 3, 4, 5, 6, 7].every((i) =>
      land({ x: p.x + Math.cos((i * Math.PI) / 4) * r, y: p.y + Math.sin((i * Math.PI) / 4) * r }),
    ) &&
    game.units.every((u) => distance(p, u) > r + u.r + (u.mobile ? 0 : 18))
  )
}
export function pay(game: Game, k: Kind) {
  const [, , , , gold, wood] = stats[k]
  if (game.gold < gold || game.wood < wood) return false
  game.gold -= gold
  game.wood -= wood
  return true
}
export function rebuildNav(game: Game) {
  game.nav = new Navigation()
  for (const u of game.units) if (!u.mobile && u.hp > 0) game.nav.block(u, u.r)
}
