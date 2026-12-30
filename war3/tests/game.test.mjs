import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Game, stats, foodCost } from '../src/game.ts'
import { land } from '../src/navigation.ts'

const run = (game, n) => {
  for (let i = 0; i < n; i++) game.step()
}
const byKind = (game, k) => game.units.find((u) => u.team === 0 && u.kind === k)

test('authentic WC3 human start: 1 Town Hall, 5 idle Peasants, 500 gold, 150 lumber, 5/12 food', () => {
  const g = new Game()
  const ours = g.units.filter((u) => u.team === 0)
  assert.equal(ours.length, 6)
  assert.equal(ours.filter((u) => u.kind === 'keep').length, 1)
  assert.equal(ours.filter((u) => u.kind === 'worker' && u.order === 'idle').length, 5)
  assert.equal(g.hero, undefined)
  assert.equal(g.heroSummoned, false)
  assert.equal(g.army.length, 0)
  assert.equal(g.gold, 500)
  assert.equal(g.wood, 150)
  assert.equal(g.supply, 5)
  assert.equal(g.capacity, 12)
  assert.equal(g.upkeep, 'none')
  // 150s grace period before first raid
  run(g, 2999)
  assert.equal(g.raids, 0)
  g.step()
  assert.equal(g.raids, 1)
})

test('power-building accelerates construction and cancelBuild refunds 75%', () => {
  const g = new Game()
  const workers = g.units.filter((u) => u.team === 0 && u.kind === 'worker')
  // Invalid placement charges nothing
  assert.equal(g.issue({ type: 'place', kind: 'farm', id: workers[0].id, p: { x: 730, y: 476 } }), 'site')
  assert.equal(g.gold, 500)
  // Place a farm and cancel construction for 75% refund
  assert.equal(g.issue({ type: 'place', kind: 'farm', id: workers[0].id, p: { x: 540, y: 596 } }), '')
  assert.equal(g.gold, 420)
  assert.equal(g.wood, 130)
  const farm = g.units.find((u) => u.team === 0 && u.kind === 'farm')
  assert.ok(farm.progress > 0)
  assert.equal(g.issue({ type: 'cancelBuild', id: farm.id }), '')
  assert.equal(g.gold, 420 + Math.round(80 * 0.75))
  assert.equal(g.wood, 130 + Math.round(20 * 0.75))
  assert.equal(byKind(g, 'farm'), undefined)

  // Now power-build a farm with 2 workers vs 1 worker
  const g1 = new Game()
  const g2 = new Game()
  const w1 = g1.units.filter((u) => u.team === 0 && u.kind === 'worker')
  const w2 = g2.units.filter((u) => u.team === 0 && u.kind === 'worker')
  g1.issue({ type: 'place', kind: 'farm', id: w1[0].id, p: { x: 540, y: 596 } })
  g2.issue({ type: 'place', kind: 'farm', id: w2[0].id, p: { x: 540, y: 596 } })
  const f2 = byKind(g2, 'farm')
  g2.issue({ type: 'order', order: 'build', ids: [w2[1].id], p: { x: f2.x, y: f2.y }, target: f2.id })
  // Check mid-construction (workers arrive around ~95-115 ticks)
  let checked = false
  for (let i = 0; i < 320; i++) {
    g1.step()
    g2.step()
    const p1 = byKind(g1, 'farm').progress
    const p2 = byKind(g2, 'farm').progress
    if (p1 > 0 && p2 > 0 && p2 < p1 - 0.1) checked = true
  }
  assert.ok(checked, 'expected 2-peasant power-building to progress faster than 1 peasant')
  assert.equal(byKind(g2, 'farm').progress, 0)
  assert.equal(g2.capacity, 18)
})

test('Altar of Kings summons first Hero free (5 food), revives for gold after death', () => {
  const g = new Game(1)
  const w = g.units.filter((u) => u.team === 0 && u.kind === 'worker')
  assert.equal(g.issue({ type: 'place', kind: 'altar', id: w[0].id, p: { x: 510, y: 530 } }), '')
  const altar = byKind(g, 'altar')
  // Help power-build altar
  g.issue({ type: 'order', order: 'build', ids: [w[1].id, w[2].id], p: { x: altar.x, y: altar.y }, target: altar.id })
  run(g, 350)
  assert.equal(altar.progress, 0)
  const goldBefore = g.gold
  assert.equal(g.issue({ type: 'train', id: altar.id, kind: 'hero' }), '')
  assert.equal(g.gold, goldBefore) // First Hero is free!
  assert.equal(g.supply, 5 + foodCost.hero)
  run(g, 210)
  assert.ok(g.hero)
  assert.equal(g.heroSummoned, true)
  assert.equal(g.hero.max, 740)
  assert.equal(g.items[0].id, 'hp_potion')

  // Kill hero -> must revive at Altar for gold (no auto-revive)
  g.damage(g.hero, 2000)
  g.step()
  assert.equal(g.hero, undefined)
  assert.equal(g.heroDead, true)
  run(g, 400)
  assert.equal(g.hero, undefined)
  const reviveCost = g.heroReviveCost()
  g.gold = reviveCost
  assert.equal(g.issue({ type: 'train', id: altar.id, kind: 'hero' }), '')
  assert.equal(g.gold, 0)
  run(g, 250)
  assert.ok(g.hero)
  assert.equal(g.heroDead, false)
  assert.equal(g.hero.max, 740)
})

test('7-slot production queue, indexed cancel refund and food cap', () => {
  const g = new Game(0, true)
  g.gold = 9999
  g.wood = 9999
  const barracks = byKind(g, 'barracks')
  const farmWorker = g.units.find((u) => u.team === 0 && u.kind === 'worker')
  // Add farms so food cap permits queuing 7 footmen
  g.spawn('farm', 0, 260, 620)
  g.spawn('farm', 0, 340, 620)
  g.spawn('farm', 0, 420, 620)
  const train = { type: 'train', kind: 'guard', id: barracks.id }
  for (let i = 0; i < 7; i++) assert.equal(g.issue(train), '')
  assert.equal(g.issue(train), 'queue')
  // Cancel slot index 2 (middle of queue) and verify exact refund
  const before = g.gold
  assert.equal(g.issue({ type: 'cancel', id: barracks.id, index: 2 }), '')
  assert.equal(g.gold, before + stats.guard[4])
  assert.equal(barracks.queue.length, 6)
  assert.ok(farmWorker)
})

test('neutral camps drop HP & Mana potions into 6-slot inventory and grant XP', () => {
  const g = new Game(0, true)
  assert.equal(g.issue({ type: 'talent', skill: 'strike' }), '')
  assert.equal(g.issue({ type: 'talent', skill: 'heal' }), 'invalid')
  g.issue({ type: 'order', ids: g.army.map((u) => u.id), order: 'march', p: { x: 310, y: 212 } })
  run(g, 380)
  assert.equal(g.potions, 2)
  assert.ok(g.items.some((s) => s?.id === 'mp_potion'))
  assert.ok(g.gold >= 620)
  assert.equal(g.points, 1)
  assert.equal(g.level, 2)
  g.damage(g.hero, 300)
  assert.equal(g.issue({ type: 'potion' }), '')
  assert.equal(g.hero.hp, g.hero.max - 60)
  assert.equal(g.potions, 1)
  g.mana = 20
  const mpSlot = g.items.findIndex((s) => s?.id === 'mp_potion')
  assert.equal(g.issue({ type: 'useItem', slot: mpSlot }), '')
  assert.equal(g.mana, 120)
})

test('siegecraft research unlocks anti-structure ballistas', () => {
  const g = new Game(0, true)
  g.spawn('farm', 0, 260, 620)
  const barracks = byKind(g, 'barracks')
  const cmd = { type: 'train', id: barracks.id, kind: 'ballista' }
  assert.equal(g.issue(cmd), 'research')
  assert.equal(g.issue({ type: 'research' }), '')
  assert.equal(g.issue({ type: 'research' }), 'invalid')
  run(g, 299)
  assert.equal(g.issue(cmd), 'research')
  run(g, 1)
  assert.equal(g.issue(cmd), '')
  run(g, 230)
  const siege = byKind(g, 'ballista')
  const tower = g.spawn('tower', 1, siege.x + 210, siege.y)
  g.issue({
    type: 'order',
    order: 'attack',
    p: { x: tower.x, y: tower.y },
    target: tower.id,
    ids: [siege.id],
  })
  g.step()
  assert.equal(tower.hp, tower.max - 96)
  assert.ok(g.reach(siege) > g.reach(tower))
})

test('patrol order swaps between origin and destination; night limits sight', () => {
  const g = new Game(0, true)
  const h = g.hero
  const startY = h.y
  g.issue({ type: 'order', ids: [h.id], order: 'patrol', p: { x: h.x, y: startY + 90 } })
  run(g, 40)
  assert.ok(h.y > startY + 60)
  // Wait for arrival and swap back toward startY
  run(g, 30)
  assert.ok(h.goal.y < startY + 20)
  // Clean sightline test from southernmost unit so no sibling overlaps at night
  const gn = new Game()
  const w = gn.units
    .filter((u) => u.team === 0 && u.kind === 'worker')
    .sort((a, b) => b.y - a.y)[0]
  const enemy = gn.spawn('guard', 1, w.x, w.y + 210)
  assert.ok(gn.visible(enemy))
  gn.tick = 2000
  assert.ok(!gn.visible(enemy))
})

test('army crosses bridges, destroys keep, and replays deterministically', () => {
  const g = new Game(0, true)
  const barracks = byKind(g, 'barracks')
  let crossing = false
  for (let i = 0; i < 6500 && !g.result; i++) {
    if (i === 50) g.issue({ type: 'order', order: 'gather', ids: [g.units.find((u) => u.team === 0 && u.kind === 'worker').id], p: { x: 145, y: 313 }, target: byKind(g, 'mine')?.id })
    if (i % 150 === 0 && i < 1200) g.issue({ type: 'train', id: barracks.id, kind: i % 300 ? 'guard' : 'archer' })
    if (i === 1300)
      g.issue({ type: 'order', order: 'march', ids: g.army.map((u) => u.id), p: { x: 1218, y: 444 } })
    if (i === 1650) g.issue({ type: 'cast', skill: 'haste', p: { x: 0, y: 0 } })
    if (i === 1790) g.issue({ type: 'cast', skill: 'heal', p: { x: 0, y: 0 } })
    g.step()
    for (const u of g.army)
      if (u.x > 726 && u.x < 790) {
        crossing = true
        assert.ok(land(u))
      }
  }
  assert.ok(crossing)
  assert.equal(g.result, 'win')
  const copy = new Game(0, true)
  const log = JSON.parse(JSON.stringify(g.history))
  let cursor = 0
  while (copy.tick < log.length && !copy.result) {
    while (log.commands[cursor]?.tick === copy.tick) copy.issue(log.commands[cursor++].action, false)
    copy.step()
  }
  assert.equal(copy.result, 'win')
  assert.deepEqual(copy.units, g.units)
})
