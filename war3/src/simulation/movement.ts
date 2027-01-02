import { unitsById } from '../factions/roster.ts'
import { type MapId } from '../maps.ts'
import { clamp, distance, type Point } from '../navigation.ts'
import { HERO_DEFS } from '../factions/index.ts'
import { dt, type Order, type Command, type Entity, isResource, pos } from './entity.ts'

import { type Game } from './game.ts'

const nonValleyUnits = new WeakSet<Entity>()
export function registerEntityMap(u: Entity, mapId: MapId) {
  if (mapId !== 'valley') nonValleyUnits.add(u)
  else nonValleyUnits.delete(u)
}
export function assign(u: Entity, order: Order, p?: Point, target?: number) {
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
export function move(game: Game, u: Entity, to: Point, reach: number) {
  if (distance(u, to) <= reach) return true
  const slowMult = u.slowTimer > 0 ? 0.52 : u.defending ? 0.65 : 1.0
  const baseSpeed =
    u.kind === 'hero'
      ? u.heroClass
        ? HERO_DEFS[u.heroClass].speed
        : 64
      : (unitsById[u.unitId].speed ?? (!u.team ? 56 : 43))
  const step = dt * baseSpeed * slowMult
  if (u.flying) {
    const d = distance(u, to)
    u.moving = true
    if (Math.abs(to.x - u.x) > 1) u.facing = Math.sign(to.x - u.x)
    u.x = clamp(u.x + ((to.x - u.x) / d) * Math.min(d, step), 48, game.map.w - 48)
    u.y = clamp(u.y + ((to.y - u.y) / d) * Math.min(d, step), 48, game.map.h - 48)
    return false
  }
  if (!u.dest || distance(to, u.dest) > 9 || !u.route.length) {
    u.dest = pos(to)
    u.route = game.nav.route(u, to, reach)
    if (!u.route.length && distance(u, to) <= reach + 6) return true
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
export function bridgeFor(u: Entity, to: Point, game?: Game): Point | undefined {
  if (u.flying) return undefined
  if (game ? game.mapId !== 'valley' : nonValleyUnits.has(u)) return undefined
  if ((u.x < 650 && to.x > 860) || (u.x > 860 && to.x < 650))
    return { x: 746, y: (u.y + to.y) / 2 < 487 ? 277 : 697 }
  return undefined
}
export function sendToRally(game: Game, source: Entity, recruit: Entity) {
  const target = source.rallyTarget ? game.find(source.rallyTarget) : undefined
  if (target) source.rally = pos(target)
  else if (source.rallyTarget) source.rallyTarget = undefined
  if (recruit.kind === 'worker') {
    if (target && isResource(target)) {
      game.assign(recruit, 'gather', pos(target), target.id)
    } else if (target && !target.team && !target.mobile) {
      game.assign(recruit, target.progress ? 'build' : 'repair', pos(target), target.id)
    } else if (target) {
      game.assign(recruit, 'walk', pos(target))
      recruit.bridge = bridgeFor(recruit, target, game)
    } else if (source.rally) {
      game.assign(recruit, 'walk', source.rally)
      recruit.bridge = bridgeFor(recruit, source.rally, game)
    }
  } else {
    if (target) {
      if (target.team === 1 || target.team === 3) {
        game.assign(recruit, 'attack', pos(target), target.id)
        recruit.bridge = bridgeFor(recruit, target, game)
      } else if (target.team === 0 && target.mobile) {
        game.assign(recruit, 'march', pos(target), target.id)
        recruit.bridge = bridgeFor(recruit, target, game)
      } else {
        game.assign(recruit, 'march', pos(target))
        recruit.bridge = bridgeFor(recruit, target, game)
      }
    } else if (source.rally) {
      game.assign(recruit, 'march', source.rally)
      recruit.bridge = bridgeFor(recruit, source.rally, game)
    } else {
      game.assign(recruit, 'march', { x: source.x + 64, y: source.y + 54 })
    }
  }
}

export function orderSquad(game: Game, a: Extract<Command, { type: 'order' }>): string {
  const labor = ['build', 'repair', 'gather'].includes(a.order)
  if (labor) {
    const target = game.find(a.target)
    if (!target || (a.order === 'gather' ? !isResource(target) : target.team !== 0 || target.mobile))
      return 'invalid'
  }
  const squad = [...new Set(a.ids)]
    .map((id) => game.find(id))
    .filter((u): u is Entity => !!u && u.mobile && !u.team && (!labor || u.kind === 'worker'))
  if (!squad.length) return 'invalid'
  const cols = Math.ceil(Math.sqrt(squad.length))
  const rows = Math.ceil(squad.length / cols)
  const lead = squad[0]
  const followTarget =
    (a.order === 'walk' || a.order === 'march') && a.target ? game.find(a.target) : undefined
  const isAllyFollow = !!followTarget && followTarget.team === 0 && followTarget.mobile
  const bridge =
    game.mapId === 'valley' && lead && ((lead.x < 650 && a.p.x > 860) || (lead.x > 860 && a.p.x < 650))
      ? { x: 746, y: (lead.y + a.p.y) / 2 < 487 ? 277 : 697 }
      : undefined
  squad.forEach((u, i) => {
    const spread = {
      x: a.p.x + 26 * ((i % cols) - (cols - 1) / 2),
      y: a.p.y + 26 * (Math.floor(i / cols) - (rows - 1) / 2),
    }
    const p =
      a.target || squad.length === 1
        ? a.target
          ? a.p
          : u.flying
            ? { x: clamp(a.p.x, 48, game.map.w - 48), y: clamp(a.p.y, 48, game.map.h - 48) }
            : game.nav.nearest(a.p)
        : u.flying
          ? { x: clamp(spread.x, 48, game.map.w - 48), y: clamp(spread.y, 48, game.map.h - 48) }
          : game.nav.nearest(spread)
    const target = isAllyFollow && followTarget!.id === u.id ? undefined : a.target
    const crossing =
      !u.flying && !a.enqueue && (a.order === 'march' || a.order === 'walk' || a.order === 'patrol')
        ? bridge
        : undefined
    if (a.enqueue && ['walk', 'attack', 'march', 'patrol', 'build', 'repair'].includes(u.order)) {
      if (u.pending.length < 16)
        u.pending.push({ order: a.order, p: pos(p), target, bridge: crossing })
    } else {
      u.pending = []
      if (a.order === 'patrol') u.home = pos(u)
      game.assign(u, a.order, p, target)
      u.bridge = crossing
    }
  })
  game.effect(a.p, a.order === 'attack' || a.order === 'march' || a.order === 'patrol' ? 'red' : 'point')
  return ''
}
