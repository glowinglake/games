import assert from 'node:assert/strict'
import test from 'node:test'
import { Game, MAPS, getMap, MAP_IDS, isResource } from '../src/game.ts'
import { distance } from '../src/navigation.ts'
import { bridgeFor } from '../src/simulation/movement.ts'
import { stepRival } from '../src/simulation/ai.ts'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

const NEW_MAPS = ['lost_temple', 'turtle_rock', 'echo_isles', 'twisted_meadows']

test('Game exports Map helpers and omits map in valley history', () => {
  assert.deepEqual(MAP_IDS, ['valley', 'lost_temple', 'turtle_rock', 'echo_isles', 'twisted_meadows'])
  assert.equal(getMap('missing').id, 'valley')
  const v = new Game()
  assert.equal(v.mapId, 'valley')
  assert.equal(v.map, MAPS.valley)
  assert.equal(v.camps.length, MAPS.valley.camps.length)
  assert.equal('map' in v.history, false)
})

for (const mapId of NEW_MAPS) {
  test(`${mapId}: opening setup spawns base, 5 idle workers, resources, rival base, and camps cleanly`, () => {
    const g = new Game(0, false, 'human', 'undead', 'normal', mapId)
    assert.equal(g.mapId, mapId)
    assert.equal(g.history.map, mapId)
    assert.equal(g.nav.w, g.map.w)
    assert.equal(g.nav.h, g.map.h)

    const pKeep = g.units.find((u) => u.team === 0 && u.kind === 'keep')
    const rKeep = g.units.find((u) => u.team === 1 && u.kind === 'keep')
    assert.ok(pKeep, 'player keep exists')
    assert.ok(rKeep, 'rival keep exists')
    assert.equal(pKeep.x, g.map.playerBase.x)
    assert.equal(pKeep.y, g.map.playerBase.y)
    assert.equal(rKeep.x, g.map.rivalBase.x)
    assert.equal(rKeep.y, g.map.rivalBase.y)

    const workers = g.units.filter((u) => u.team === 0 && u.kind === 'worker')
    assert.equal(workers.length, 5)
    for (const w of workers) {
      assert.equal(w.order, 'idle')
      assert.ok(g.map.land(w), `worker at (${w.x},${w.y}) should be on passable land`)
      assert.ok(g.nav.free(w), `worker at (${w.x},${w.y}) should be on unblocked nav cell`)
    }

    const mines = g.units.filter((u) => u.kind === 'mine')
    const groves = g.units.filter((u) => u.kind === 'grove')
    assert.equal(mines.length, g.map.mines.length)
    assert.equal(groves.length, g.map.groves.length)

    // Rival production, towers, workers, and defenders
    assert.ok(g.units.some((u) => u.team === 1 && u.kind === 'barracks'), 'rival barracks exists')
    assert.equal(g.units.filter((u) => u.team === 1 && u.kind === 'tower').length, 2)
    const rWorkers = g.units.filter((u) => u.team === 1 && u.kind === 'worker')
    assert.ok(rWorkers.length >= 2 && rWorkers.length <= 3, `expected 2-3 rival workers, got ${rWorkers.length}`)
    for (const rw of rWorkers) assert.equal(rw.order, 'gather')
    const rDef = g.units.filter((u) => u.team === 1 && u.mobile && u.kind !== 'worker')
    assert.equal(rDef.length, 5)
    for (const d of rDef) assert.ok(g.map.land(d), `rival defender at (${d.x},${d.y}) on land`)

    // Neutral creep camps scaled by tier
    g.map.camps.forEach((camp, i) => {
      const creeps = g.units.filter((u) => u.team === 3 && u.camp === i)
      const expectedCount = camp.tier === 'red' ? 4 : 3
      assert.equal(creeps.length, expectedCount, `camp ${i} (${camp.tier}) count`)
      for (const c of creeps) assert.ok(g.map.land(c), `creep at (${c.x},${c.y}) on land`)
    })

    // Showcase mode spawns hero, buildings, soldiers, and gathering workers cleanly
    const s = new Game(0, true, 'human', 'orc', 'normal', mapId)
    assert.ok(s.hero, 'showcase hero exists')
    assert.ok(s.units.some((u) => u.team === 0 && u.kind === 'barracks'))
    assert.ok(s.units.some((u) => u.team === 0 && u.kind === 'altar'))
    assert.ok(s.units.some((u) => u.team === 0 && u.kind === 'farm'))
    assert.ok(s.units.some((u) => u.team === 0 && u.kind === 'tower'))
    assert.equal(s.units.filter((u) => u.team === 0 && (u.kind === 'guard' || u.kind === 'archer')).length, 4)
    assert.equal(s.units.filter((u) => u.team === 0 && u.kind === 'worker' && u.order === 'gather').length, 3)
  })

  test(`${mapId}: workers gather gold and lumber from nearest mine and grove`, () => {
    const g = new Game(0, false, 'human', 'undead', 'normal', mapId)
    const pKeep = g.units.find((u) => u.team === 0 && u.kind === 'keep')
    const workers = g.units.filter((u) => u.team === 0 && u.kind === 'worker')
    const nearMine = g.units
      .filter((u) => u.kind === 'mine')
      .sort((a, b) => distance(a, pKeep) - distance(b, pKeep))[0]
    const nearGrove = g.units
      .filter((u) => u.kind === 'grove')
      .sort((a, b) => distance(a, pKeep) - distance(b, pKeep))[0]
    assert.ok(nearMine && nearGrove)

    const gold0 = g.gold
    const wood0 = g.wood
    assert.equal(
      g.issue({ type: 'order', order: 'gather', ids: [workers[0].id], p: nearMine, target: nearMine.id }),
      '',
    )
    assert.equal(
      g.issue({ type: 'order', order: 'gather', ids: [workers[1].id], p: nearGrove, target: nearGrove.id }),
      '',
    )
    for (let i = 0; i < 650; i++) g.step()
    assert.ok(g.gold > gold0, `expected gold > ${gold0}, got ${g.gold}`)
    assert.ok(g.wood > wood0, `expected wood > ${wood0}, got ${g.wood}`)
  })

  test(`${mapId}: building placement succeeds near base and rejects bridge decks and water`, () => {
    const g = new Game(0, false, 'human', 'undead', 'normal', mapId)
    const base = g.map.playerBase
    let found = null
    for (let r = 80; r <= 240 && !found; r += 16) {
      for (let i = 0; i < 16 && !found; i++) {
        const a = (i * Math.PI) / 8
        const p = { x: Math.round(base.x + Math.cos(a) * r), y: Math.round(base.y + Math.sin(a) * r) }
        if (g.valid('farm', p)) found = p
      }
    }
    assert.ok(found, 'should find valid farm site near player base')

    // Reject on every bridge deck
    for (const b of g.map.bridges) {
      assert.equal(g.valid('farm', { x: b.cx, y: b.cy }), false, `farm must be rejected on bridge (${b.cx},${b.cy})`)
    }

    // Reject in water
    let waterPt = null
    for (let y = 100; y < g.map.h - 100 && !waterPt; y += 20) {
      for (let x = 100; x < g.map.w - 100 && !waterPt; x += 20) {
        if (g.map.waterDepth({ x, y }) > 12 && !g.map.isBridge({ x, y })) {
          waterPt = { x, y }
        }
      }
    }
    assert.ok(waterPt, 'map should contain a water tile')
    assert.equal(g.valid('farm', waterPt), false, 'farm must be rejected in water')
  })

  test(`${mapId}: rival AI raid marches toward playerBase, base defense triggers, and bridgeFor disabled`, () => {
    const g = new Game(0, false, 'human', 'undead', 'normal', mapId)
    const rKeep = g.units.find((u) => u.team === 1 && u.kind === 'keep')
    const pKeep = g.units.find((u) => u.team === 0 && u.kind === 'keep')
    assert.equal(bridgeFor(g.units.find((u) => u.team === 0 && u.kind === 'worker'), rKeep), undefined)

    // Trigger raid
    g.enemyGold = 300
    g.enemyWood = 90
    g.raid()
    const marching = g.units.filter((u) => u.team === 1 && u.order === 'march' && u.goal)
    assert.ok(marching.length >= 2, 'raid spawned marching attackers')
    for (const u of marching) {
      assert.ok(distance(u, rKeep) < 420, `raid unit spawned near rival base (${u.x},${u.y})`)
      assert.ok(distance(u.goal, pKeep) < 80, `raid unit marches toward playerBase`)
    }

    // Place a player intruder near rival base and ensure defenders rally
    const intruder = g.spawn('guard', 0, rKeep.x - 180, rKeep.y + 40)
    const defender = g.units.find((u) => u.team === 1 && u.kind === 'guard' && u.order === 'idle')
    stepRival(g)
    if (defender) {
      assert.equal(defender.order, 'march')
      assert.ok(distance(defender.goal, intruder) < 80)
    }

    // Destroy rival barracks and ensure rebuild places one on valid land near rival base
    const rBarracks = g.units.find((u) => u.team === 1 && u.kind === 'barracks')
    if (rBarracks) {
      rBarracks.hp = 0
      g.units = g.units.filter((u) => u.hp > 0)
      g.removeEntity(rBarracks.id)
      g.enemyGold = 400
      g.enemyWood = 200
      stepRival(g)
      assert.ok(g.units.some((u) => u.team === 1 && u.kind === 'barracks'), 'rival should queue barracks rebuild')
    }

    // Flying units clamp to map bounds
    const flyer = g.spawn('gryphon', 0, g.map.w - 60, g.map.h - 60)
    g.move(flyer, { x: g.map.w + 400, y: g.map.h + 400 }, 5)
    assert.ok(flyer.x <= g.map.w - 48 && flyer.y <= g.map.h - 48)
  })

  test(`${mapId}: save/parseRecord/restoreGame round-trips map cleanly`, () => {
    const g = new Game(1, false, 'orc', 'nightelf', 'hard', mapId)
    const worker = g.units.find((u) => u.team === 0 && u.kind === 'worker')
    const node = g.units.filter(isResource).sort((a, b) => distance(a, worker) - distance(b, worker))[0]
    g.issue({ type: 'order', order: 'gather', ids: [worker.id], p: node, target: node.id })
    for (let i = 0; i < 120; i++) g.step()

    const raw = JSON.stringify(g.history)
    const parsed = parseRecord(raw)
    assert.equal(parsed.map, mapId)
    const restored = restoreGame(parsed)
    assert.equal(restored.mapId, mapId)
    assert.equal(restored.tick, g.tick)
    assert.equal(restored.gold, g.gold)
    assert.equal(restored.wood, g.wood)
    assert.equal(restored.units.length, g.units.length)
  })
}

test('parseRecord rejects invalid map ids', () => {
  const g = new Game(0, false, 'human', 'undead', 'normal', 'lost_temple')
  const bad = { ...g.history, map: 'not_a_real_map' }
  assert.throws(() => parseRecord(JSON.stringify(bad)), /Invalid recording/)
})
