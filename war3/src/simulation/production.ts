import { producer, researchSite } from '../factions/roles.ts'
import { changeRole } from '../factions/roster.ts'
import { clamp } from '../navigation.ts'
import { championsBySide } from '../factions/index.ts'
import { UPGRADE_DEFS, upgradeCost } from '../factions/index.ts'
import { stats, foodCost } from '../factions/shared.ts'
import { dt, type Command, type Entity, pos } from './entity.ts'
import { sendToRally } from './movement.ts'
import { rebuildNav } from './economy.ts'
import { type Game } from './game.ts'
export function tickBuildingProgress(game: Game, u: Entity) {
  if (u.upgradingTo && (u.researchLeft -= dt) <= 0.0001) {
    const to = u.upgradingTo
    u.upgradingTo = undefined
    u.researchLeft = 0
    if (to === 'keep2') {
      u.tier = 2
      u.max += 500
      u.hp += 500
      game.message = 'tier2'
    } else if (to === 'keep3') {
      u.tier = 3
      u.max += 500
      u.hp += 500
      game.message = 'tier3'
    } else {
      changeRole(u, to)
      u.max = Math.round(stats[to][0] * (1 + game.upgrades.masonry * 0.2))
      u.hp = u.max
    }
    game.sound('ready')
    game.effect(u, 'heal', 1.0, '★')
  }
  if (u.researching && (u.researchLeft -= dt) <= 0.0001) {
    const up = u.researching
    u.researching = undefined
    u.researchLeft = 0
    game.upgrades[up]++
    if (up === 'masonry') {
      for (const b of game.units)
        if (b.team === 0 && !b.mobile && b.hp > 0) {
          const delta = Math.round(stats[b.kind][0] * 0.2)
          b.max += delta
          b.hp += delta
        }
    } else if (up === 'animalWar') {
      for (const b of game.units)
        if (b.team === 0 && ['knight', 'gryphon', 'dragonhawk'].includes(b.kind)) {
          b.max += 120
          b.hp += 120
        }
    } else if (up === 'priestTrain') {
      for (const b of game.units)
        if (b.team === 0 && b.kind === 'priest') {
          b.maxMana += 100
          b.mana += 100
        }
    } else if (up === 'sorcTrain') {
      for (const b of game.units)
        if (b.team === 0 && b.kind === 'sorceress') {
          b.maxMana += 100
          b.mana += 100
        }
    }
    game.message = 'upgradeDone'
    game.sound('ready')
  }
}
export function tickQueue(game: Game, u: Entity) {
  if (u.queue.length) {
    const { kind: nextKind, heroClass: nextHero } = u.queue[0]
    const isRevive = nextKind === 'hero' && !!nextHero && !!game.heroRecords.get(nextHero)?.dead
    u.work += dt
    if (u.work >= game.buildTime(nextKind, isRevive)) {
      u.queue.shift()
      const spawnP = { x: u.x + 10, y: u.y + u.r + 8 }
      const recruit =
        nextKind === 'hero'
          ? game.spawnHeroEntity(nextHero ?? game.chosenHero, spawnP.x, spawnP.y)
          : game.spawn(nextKind, 0, spawnP.x, spawnP.y)
      if (nextKind === 'hero') {
        if (!game.heroSummoned) {
          game.heroSummoned = true
          game.addItem('hp_potion', 1, recruit)
        }
        game.heroDead = false
        game.message = 'revived'
        game.effect(recruit, 'heal', 1.1, '★')
      }
      sendToRally(game, u, recruit)
      u.work = 0
      game.sound('ready')
    }
  }
}

export function upgrade(
  game: Game,
  a: Extract<Command, { type: 'research' | 'startUpgrade' | 'upgradeBuilding' }>,
): string {
  if (a.type === 'research') {
    if (game.research !== 0 || game.upgrades.siegecraft > 0) return 'invalid'
    if (game.gold < 160 || game.wood < 90) return 'funds'
    game.gold -= 160
    game.wood -= 90
    game.research = 15
  } else if (a.type === 'startUpgrade') {
    const b = game.find(a.id)
    if (!b || b.team !== 0 || b.progress || b.researching || b.upgradingTo) return 'invalid'
    if (
      !game.legacy &&
      (researchSite[a.upgrade] !== b.kind ||
        game.units.some((v) => v.team === 0 && v.researching === a.upgrade))
    )
      return 'invalid'
    const def = UPGRADE_DEFS[a.upgrade]
    const cur = game.upgrades[a.upgrade]
    if (cur >= def.maxLevel) return 'invalid'
    if (def.reqTier && game.maxTier < def.reqTier) return 'tech'
    const [g, w, t] = upgradeCost(a.upgrade, cur)
    if (game.gold < g || game.wood < w) return 'funds'
    game.gold -= g
    game.wood -= w
    b.researching = a.upgrade
    b.researchLeft = t
  } else if (a.type === 'upgradeBuilding') {
    const b = game.find(a.id)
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
      if (!game.hasFinished('workshop')) return 'tech'
      g = 170
      w = 100
      time = 10
    } else return 'invalid'
    if (game.gold < g || game.wood < w) return 'funds'
    game.gold -= g
    game.wood -= w
    b.upgradingTo = a.to
    b.researchLeft = time
  }
  return ''
}
export function produce(
  game: Game,
  a: Extract<Command, { type: 'cancelBuild' | 'place' | 'rally' | 'train' | 'cancel' }>,
): string {
  if (a.type === 'cancelBuild') {
    const b = game.find(a.id)
    if (!b || b.team !== 0 || b.mobile || !b.progress) return 'invalid'
    game.gold += Math.round(stats[b.kind][4] * 0.75)
    game.wood += Math.round(stats[b.kind][5] * 0.75)
    for (const w of game.units) {
      if (w.team === 0 && w.order === 'build' && w.target === b.id) game.assign(w, 'idle')
    }
    b.hp = 0
    game.removeEntity(b.id)
    game.units = game.units.filter((u) => u.hp > 0)
    rebuildNav(game)
  } else {
    const u = game.find(a.id)
    if (!u || u.team || u.progress) return 'invalid'
    if (a.type === 'place') {
      if (u.kind !== 'worker' || !game.valid(a.kind, a.p)) return 'site'
      const req = game.buildingReq(a.kind)
      if (req) return req
      if (!game.pay(a.kind)) return 'funds'
      const b = game.spawn(a.kind, 0, a.p.x, a.p.y)
      b.progress = stats[b.kind][6]
      b.hp = b.max * 0.2
      u.pending = []
      game.assign(u, 'build', b, b.id)
      for (const x of game.units) x.dest = undefined
    } else if (a.type === 'rally') {
      const t = a.target ? game.find(a.target) : undefined
      if (t && t.id === u.id) {
        u.rally = undefined
        u.rallyTarget = undefined
      } else if (t) {
        u.rallyTarget = t.id
        u.rally = pos(t)
        game.effect(t, t.team === 1 || t.team === 3 ? 'red' : 'point')
      } else {
        u.rallyTarget = undefined
        u.rally = u.kind === 'aviary' ? pos(a.p) : game.nav.nearest(a.p)
        game.effect(u.rally, 'point')
      }
    } else if (a.type === 'train') {
      const expected = producer[a.kind]
      if (u.kind !== expected) return 'invalid'
      const req = game.recruitReq(a.kind)
      if (req) return req
      if (u.queue.length >= 7) return 'queue'
      if (game.supply + foodCost[a.kind] > game.capacity) return 'supply'
      if (a.kind === 'hero') {
        const hc = a.heroClass ?? game.chosenHero
        if (!championsBySide[game.faction].includes(hc)) return 'invalid'
        const alreadyAlive = game.heroes.some((h) => h.heroClass === hc)
        const alreadyQueued = game.units.some(
          (v) => v.team === 0 && v.kind === 'altar' && v.queue.some((entry) => entry.heroClass === hc),
        )
        if (alreadyAlive || alreadyQueued) return 'invalid'
        const rec = game.heroRecords.get(hc)
        const isRevive = !!rec?.dead
        if (!isRevive && game.heroCountAll() >= game.maxTier) return 'tech'
        const price = game.heroPrice(hc)
        if (game.gold < price.gold || game.wood < price.wood) return 'funds'
        game.gold -= price.gold
        game.wood -= price.wood
        u.queue.push({ kind: 'hero', heroClass: hc, ...price })
      } else {
        if (!game.pay(a.kind)) return 'funds'
        const [, , , , gold, wood] = stats[a.kind]
        u.queue.push({ kind: a.kind, gold, wood })
      }
    } else if (a.type === 'cancel') {
      if (!u.queue.length) return 'invalid'
      const idx = a.index !== undefined ? clamp(a.index, 0, u.queue.length - 1) : u.queue.length - 1
      const [entry] = u.queue.splice(idx, 1)
      game.gold += entry.gold
      game.wood += entry.wood
      if (idx === 0 || !u.queue.length) u.work = 0
    } else return 'invalid'
  }
  return ''
}
