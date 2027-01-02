import { distance, type Point } from '../navigation.ts'
import { type Structure } from '../factions/shared.ts'
import { camps, isResource } from './entity.ts'
import { type Game } from './game.ts'

function dirToward(from: Point, to: Point): Point {
  const d = distance(from, to) || 1
  return { x: (to.x - from.x) / d, y: (to.y - from.y) / d }
}

function findBuildSite(
  game: Game,
  kind: Structure,
  center: Point,
  prefer: Point,
  minDist = 90,
  maxDist = 230,
): Point | undefined {
  const candidates: { p: Point; score: number }[] = []
  for (let dist = minDist; dist <= maxDist; dist += 24) {
    for (let i = 0; i < 16; i++) {
      const a = (i * Math.PI) / 8
      const dx = Math.cos(a)
      const dy = Math.sin(a)
      const p = { x: Math.round(center.x + dx * dist), y: Math.round(center.y + dy * dist) }
      const align = dx * prefer.x + dy * prefer.y
      candidates.push({ p, score: align * 60 - dist * 0.2 })
    }
  }
  candidates.sort((a, b) => b.score - a.score)
  for (const c of candidates) {
    if (game.valid(kind, c.p)) return c.p
  }
  return undefined
}

function findPassableSpots(
  game: Game,
  center: Point,
  prefer: Point,
  count: number,
  radius: number,
  spread = 32,
): Point[] {
  const out: Point[] = []
  const baseAngle = Math.atan2(prefer.y, prefer.x)
  for (let r = radius; r <= radius + 160 && out.length < count; r += 26) {
    for (let k = 0; k < 20 && out.length < count; k++) {
      const offset = (k % 2 === 0 ? 1 : -1) * Math.ceil(k / 2) * (Math.PI / 10)
      const a = baseAngle + offset
      const raw = { x: Math.round(center.x + Math.cos(a) * r), y: Math.round(center.y + Math.sin(a) * r) }
      const p = game.nav.nearest(raw)
      if (!game.nav.free(p)) continue
      if (out.some((o) => distance(o, p) < spread)) continue
      if (game.units.some((u) => !u.mobile && distance(u, p) < u.r + 14)) continue
      out.push(p)
    }
  }
  while (out.length < count) {
    out.push(game.nav.nearest({ x: center.x + prefer.x * (radius + out.length * 16), y: center.y + prefer.y * radius }))
  }
  return out
}

function setupClassicMap(game: Game, showcase: boolean) {
  const map = game.map
  const center = { x: map.w / 2, y: map.h / 2 }
  const playerKeep = game.spawn('keep', 0, map.playerBase.x, map.playerBase.y)
  const rivalKeep = game.spawn('keep', 1, map.rivalBase.x, map.rivalBase.y)

  const mines = map.mines.map((m) => game.spawn('mine', 2, m.x, m.y))
  const groves = map.groves.map((g) => game.spawn('grove', 2, g.x, g.y))

  const rivalToCenter = dirToward(rivalKeep, center)
  const playerToCenter = dirToward(playerKeep, center)

  // Rival production + 2 defensive towers on buildable land near rivalBase toward center
  const rBarracksSite = findBuildSite(game, 'barracks', rivalKeep, rivalToCenter, 108, 250)
  if (rBarracksSite) game.spawn('barracks', 1, rBarracksSite.x, rBarracksSite.y)
  for (let i = 0; i < 2; i++) {
    const angle = Math.atan2(rivalToCenter.y, rivalToCenter.x) + (i === 0 ? -0.55 : 0.55)
    const towerDir = { x: Math.cos(angle), y: Math.sin(angle) }
    const towerSite = findBuildSite(game, 'tower', rivalKeep, towerDir, 86, 230)
    if (towerSite) game.spawn('tower', 1, towerSite.x, towerSite.y)
  }

  // 2-3 rival workers gathering nearest rival mine & grove(s)
  const rivalMines = [...mines].sort((a, b) => distance(a, rivalKeep) - distance(b, rivalKeep))
  const rivalGroves = [...groves].sort((a, b) => distance(a, rivalKeep) - distance(b, rivalKeep))
  const rivalNodes = [
    ...(rivalMines[0] ? [rivalMines[0]] : []),
    ...rivalGroves.filter((g) => distance(g, rivalKeep) < 550).slice(0, 2),
  ]
  if (rivalNodes.length < 2 && rivalGroves[0] && !rivalNodes.includes(rivalGroves[0])) {
    rivalNodes.push(rivalGroves[0])
  }
  const rivalWorkerSpots = findPassableSpots(
    game,
    rivalKeep,
    rivalNodes[0] ? dirToward(rivalKeep, rivalNodes[0]) : rivalToCenter,
    rivalNodes.length,
    62,
    24,
  )
  rivalNodes.forEach((node, i) => {
    const spot = rivalWorkerSpots[i]
    const w = game.spawn('worker', 1, spot.x, spot.y)
    game.assign(w, 'gather', node, node.id)
  })

  // 5 initial rival defenders positioned on passable land near rivalBase toward center
  const defSpots = findPassableSpots(game, rivalKeep, rivalToCenter, 5, 96, 28)
  defSpots.forEach((p, i) => {
    game.spawn(i < 3 ? 'guard' : 'archer', 1, p.x, p.y)
  })

  // Neutral creep camps scaled by tier
  map.camps.forEach((camp, i) => {
    const specs: { kind: 'guard' | 'archer'; hp: number; ox: number; oy: number }[] =
      camp.tier === 'green'
        ? [
            { kind: 'guard', hp: 125, ox: -24, oy: 12 },
            { kind: 'archer', hp: 105, ox: 0, oy: -14 },
            { kind: 'guard', hp: 125, ox: 24, oy: 12 },
          ]
        : camp.tier === 'red'
          ? [
              { kind: 'guard', hp: 230, ox: -28, oy: 16 },
              { kind: 'guard', hp: 230, ox: 28, oy: 16 },
              { kind: 'guard', hp: 230, ox: 0, oy: 24 },
              { kind: 'archer', hp: 185, ox: 0, oy: -18 },
            ]
          : [
              { kind: 'guard', hp: 165, ox: -28, oy: 16 },
              { kind: 'archer', hp: 135, ox: 0, oy: -12 },
              { kind: 'guard', hp: 165, ox: 28, oy: 16 },
            ]
    for (const s of specs) {
      const m = game.spawn(s.kind, 3, camp.x + s.ox, camp.y + s.oy)
      m.camp = i
      m.hp = m.max = s.hp
    }
  })

  const playerMine = [...mines].sort((a, b) => distance(a, playerKeep) - distance(b, playerKeep))[0]
  const playerGrove = [...groves].sort((a, b) => distance(a, playerKeep) - distance(b, playerKeep))[0]

  if (showcase) {
    const pOrder: { kind: Structure; angleOffset: number; minDist: number }[] = [
      { kind: 'barracks', angleOffset: -0.35, minDist: 108 },
      { kind: 'tower', angleOffset: 0.75, minDist: 86 },
      { kind: 'farm', angleOffset: -1.1, minDist: 82 },
      { kind: 'altar', angleOffset: 0.25, minDist: 104 },
    ]
    const baseAngle = Math.atan2(playerToCenter.y, playerToCenter.x)
    for (const spec of pOrder) {
      const a = baseAngle + spec.angleOffset
      const site = findBuildSite(game, spec.kind, playerKeep, { x: Math.cos(a), y: Math.sin(a) }, spec.minDist, 260)
      if (site) game.spawn(spec.kind, 0, site.x, site.y)
    }
    const heroSpot = findPassableSpots(game, playerKeep, playerToCenter, 1, 78, 24)[0]
    const h = game.spawnHeroEntity(game.chosenHero, heroSpot.x, heroSpot.y)
    h.items[0] = { id: 'hp_potion', charges: 1 }
    game.heroSummoned = true
    const squadSpots = findPassableSpots(game, playerKeep, playerToCenter, 4, 102, 26)
    squadSpots.forEach((p, i) => {
      game.spawn(i < 2 ? 'guard' : 'archer', 0, p.x, p.y)
    })
    const gatherNodes = [playerMine, playerMine, playerGrove].filter(Boolean)
    const workerDir = playerMine ? dirToward(playerKeep, playerMine) : playerToCenter
    const wSpots = findPassableSpots(game, playerKeep, workerDir, gatherNodes.length, 62, 24)
    gatherNodes.forEach((node, i) => {
      const u = game.spawn('worker', 0, wSpots[i].x, wSpots[i].y)
      game.assign(u, 'gather', node, node.id)
      u.work = i * 0.4
    })
  } else {
    // Bias starting workers onto the camera-facing front arc so none hide behind the Keep roof/canopy
    const workerDir = { x: playerKeep.x < map.w / 2 ? 0.65 : -0.65, y: 0.76 }
    const spots = findPassableSpots(game, playerKeep, workerDir, 5, playerKeep.r + 34, 24)
    for (const p of spots) game.spawn('worker', 0, p.x, p.y)
  }
}

export function setup(game: Game, showcase: boolean) {
  if (game.map.id !== 'valley') {
    setupClassicMap(game, showcase)
    return
  }
  game.spawn('keep', 0, 361, 424)
  const mine = game.spawn('mine', 2, 145, 313)
  const grove = game.spawn('grove', 2, 189, 568)
  game.spawn('grove', 2, 547, 210)
  game.spawn('mine', 2, 492, 778)
  game.spawn('grove', 2, 1050, 774)
  game.spawn('mine', 2, 985, 295)
  // Rival base
  game.spawn('keep', 1, 1218, 444)
  game.spawn('barracks', 1, 1170, 578)
  game.spawn('tower', 1, 1071, 410)
  game.spawn('tower', 1, 1294, 563)
  game.spawn('tower', 1, 1332, 418)
  for (const [i, node] of game.units.filter((u) => isResource(u) && u.x > 850).entries()) {
    const worker = game.spawn('worker', 1, 1136 + i * 30, 441)
    game.assign(worker, 'gather', node, node.id)
  }
  for (let i = 0; i < 5; i++) game.spawn(i < 3 ? 'guard' : 'archer', 1, 1105 + i * 33, 488 + (i % 2) * 30)
  // Neutral creep camps
  camps.forEach((camp, i) => {
    for (let j = -1; j <= 1; j++) {
      const monster = game.spawn(j === 0 ? 'archer' : 'guard', 3, camp.x + j * 30, camp.y + Math.abs(j) * 17)
      monster.camp = i
      monster.hp = monster.max = j === 0 ? 135 : 165
    }
  })

  if (showcase) {
    game.spawn('barracks', 0, 488, 362)
    game.spawn('tower', 0, 243, 432)
    game.spawn('farm', 0, 319, 537)
    game.spawn('altar', 0, 455, 530)
    const h = game.spawnHeroEntity(game.chosenHero, 441, 471)
    h.items[0] = { id: 'hp_potion', charges: 1 }
    game.heroSummoned = true
    game.spawn('guard', 0, 481, 449)
    game.spawn('guard', 0, 486, 494)
    game.spawn('archer', 0, 401, 518)
    game.spawn('archer', 0, 375, 499)
    for (const [i, node] of [mine, mine, grove].entries()) {
      const u = game.spawn('worker', 0, 232 + i * 34, 344 + i * 55)
      game.assign(u, 'gather', node, node.id)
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
    for (const [x, y] of starts) game.spawn('worker', 0, x, y)
  }
}
