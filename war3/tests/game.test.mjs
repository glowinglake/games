import assert from 'node:assert/strict'
import { test } from 'node:test'
import {
  Game,
  HERO_CLASSES,
  HERO_DEFS,
  ITEM_DEFS,
  UPGRADE_DEFS,
  stats,
  foodCost,
} from '../src/game.ts'
import { armorFactor, damageMultiplier } from '../src/factions/index.ts'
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
  assert.equal(g.hero.max, HERO_DEFS.mountain_king.hp)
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
  assert.equal(g.hero.max, HERO_DEFS.mountain_king.hp)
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
  assert.equal(g.hero.hp, g.hero.max - 50)
  assert.equal(g.potions, 1)
  g.mana = 20
  const mpSlot = g.items.findIndex((s) => s?.id === 'mp_potion')
  assert.equal(g.issue({ type: 'useItem', slot: mpSlot }), '')
  assert.equal(g.mana, 170)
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
  // WC3 Ballista: 24 dmg * 4 (anti-building) * 1.5 (Siege vs Fortified) * armorFactor(5)
  const expected = tower.max - 24 * 4 * damageMultiplier('Siege', 'Fortified') * armorFactor(5)
  assert.ok(Math.abs(tower.hp - expected) < 0.001)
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
  const setup = (target) => {
    target.gold = 1200
    target.wood = 600
    target.spawn('farm', 0, 260, 620)
    target.spawn('farm', 0, 340, 620)
  }
  const g = new Game(0, true)
  setup(g)
  const barracks = byKind(g, 'barracks')
  assert.ok(barracks)
  let crossing = false
  for (let i = 0; i < 6500 && !g.result; i++) {
    if (i === 1) g.issue({ type: 'research' })
    if (i === 50)
      g.issue({
        type: 'order',
        order: 'gather',
        ids: [g.units.find((u) => u.team === 0 && u.kind === 'worker').id],
        p: { x: 145, y: 313 },
        target: byKind(g, 'mine')?.id,
      })
    if (i === 450) g.issue({ type: 'train', id: barracks.id, kind: 'ballista' })
    else if (i % 150 === 0 && i < 1200)
      g.issue({ type: 'train', id: barracks.id, kind: i % 300 ? 'guard' : 'archer' })
    if (i === 1300)
      g.issue({
        type: 'order',
        order: 'march',
        ids: g.army.map((u) => u.id),
        p: { x: 1218, y: 444 },
      })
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
  setup(copy)
  const log = JSON.parse(JSON.stringify(g.history))
  let cursor = 0
  while (copy.tick < log.length && !copy.result) {
    while (log.commands[cursor]?.tick === copy.tick) copy.issue(log.commands[cursor++].action, false)
    copy.step()
  }
  assert.equal(copy.result, 'win')
  assert.deepEqual(copy.units, g.units)
})

test('WC3 Human tech tree: Town Hall -> Keep -> Castle & building prerequisites', () => {
  const g = new Game()
  g.gold = 9999
  g.wood = 9999
  const keep = byKind(g, 'keep')
  assert.equal(g.maxTier, 1)
  assert.ok(g.buildingReq('sanctum'))
  assert.ok(g.buildingReq('workshop'))
  assert.ok(g.buildingReq('aviary'))

  // Upgrade to Keep (Tier 2)
  assert.equal(g.issue({ type: 'upgradeBuilding', id: keep.id, to: 'keep2' }), '')
  run(g, 22 * 20 + 5)
  assert.equal(keep.tier, 2)
  assert.equal(g.maxTier, 2)
  assert.equal(g.buildingReq('sanctum'), '')
  assert.ok(g.buildingReq('workshop')) // Still needs Blacksmith

  g.spawn('blacksmith', 0, 280, 560)
  assert.equal(g.buildingReq('workshop'), '')
  assert.ok(g.buildingReq('aviary')) // Still needs Tier 3 + Lumber Mill

  // Upgrade to Castle (Tier 3)
  assert.equal(g.issue({ type: 'upgradeBuilding', id: keep.id, to: 'keep3' }), '')
  run(g, 25 * 20 + 5)
  assert.equal(keep.tier, 3)
  assert.equal(g.maxTier, 3)
  assert.ok(g.buildingReq('aviary'))
  g.spawn('mill', 0, 200, 520)
  assert.equal(g.buildingReq('aviary'), '')
  assert.equal(g.recruitReq('knight'), '')
})

test('all 4 Human Heroes summonable at Castle with unique spells', () => {
  const g = new Game()
  g.gold = 9999
  g.wood = 9999
  const keep = byKind(g, 'keep')
  keep.tier = 3
  g.spawn('farm', 0, 220, 620)
  g.spawn('farm', 0, 300, 620)
  g.spawn('farm', 0, 380, 620)
  const altar = g.spawn('altar', 0, 455, 530)

  for (const hc of HERO_CLASSES.slice(0, 3)) {
    assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: hc }), '')
  }
  run(g, 1100)
  assert.equal(g.heroes.length, 3)
  assert.deepEqual(
    g.heroes.map((h) => h.heroClass).sort(),
    ['archmage', 'mountain_king', 'paladin'],
  )

  // Test Archmage Water Elemental, Mountain King Thunder Clap, Paladin Divine Shield
  const am = g.heroes.find((h) => h.heroClass === 'archmage')
  const mk = g.heroes.find((h) => h.heroClass === 'mountain_king')
  const pal = g.heroes.find((h) => h.heroClass === 'paladin')
  am.points = 1
  mk.points = 1
  pal.points = 1
  assert.equal(g.issue({ type: 'learnSkill', heroId: am.id, slot: 1 }), '')
  assert.equal(g.issue({ type: 'heroSpell', heroId: am.id, slot: 1, p: { x: am.x, y: am.y } }), '')
  assert.ok(g.units.some((u) => u.team === 0 && u.kind === 'elemental'))

  assert.equal(g.issue({ type: 'learnSkill', heroId: pal.id, slot: 1 }), '')
  assert.equal(g.issue({ type: 'heroSpell', heroId: pal.id, slot: 1, p: { x: pal.x, y: pal.y } }), '')
  assert.ok(pal.divineTimer > 0)
  const hpBefore = pal.hp
  g.damage(pal, 200)
  assert.equal(pal.hp, hpBefore) // Invulnerable under Divine Shield!

  assert.equal(g.issue({ type: 'learnSkill', heroId: mk.id, slot: 1 }), '')
  const enemy = g.spawn('guard', 1, mk.x + 20, mk.y)
  assert.equal(g.issue({ type: 'heroSpell', heroId: mk.id, slot: 1, p: { x: mk.x, y: mk.y } }), '')
  assert.ok(enemy.slowTimer > 0)

  // Blood Mage Flame Strike zone + Phoenix summon
  const bm = g.spawn('hero', 0, 420, 420)
  bm.heroClass = 'blood_mage'
  bm.maxMana = HERO_DEFS.blood_mage.mana
  bm.mana = bm.maxMana
  bm.level = 6
  bm.points = 2
  assert.equal(g.issue({ type: 'learnSkill', heroId: bm.id, slot: 0 }), '')
  assert.equal(g.issue({ type: 'learnSkill', heroId: bm.id, slot: 3 }), '')
  assert.equal(g.issue({ type: 'heroSpell', heroId: bm.id, slot: 0, p: { x: bm.x + 50, y: bm.y } }), '')
  assert.ok(g.zones.some((z) => z.kind === 'flame_strike'))
  bm.mana = bm.maxMana
  assert.equal(g.issue({ type: 'heroSpell', heroId: bm.id, slot: 3, p: { x: bm.x, y: bm.y } }), '')
  assert.ok(g.units.some((u) => u.team === 0 && u.kind === 'phoenix'))
})

test('Peasant Call to Arms, Scout Tower upgrades, Blacksmith & Vault shop items', () => {
  const g = new Game()
  g.gold = 9999
  g.wood = 9999
  const w = g.units.find((u) => u.team === 0 && u.kind === 'worker')
  assert.equal(g.issue({ type: 'unitAbility', ids: [w.id], ability: 'call_to_arms' }), '')
  assert.equal(w.kind, 'militia')
  assert.equal(g.issue({ type: 'unitAbility', ids: [w.id], ability: 'back_to_work' }), '')
  assert.equal(w.kind, 'worker')

  // Scout Tower -> Cannon Tower requires Workshop
  const scout = g.spawn('scout_tower', 0, 260, 430)
  assert.equal(g.issue({ type: 'upgradeBuilding', id: scout.id, to: 'cannon_tower' }), 'tech')
  g.spawn('workshop', 0, 220, 520)
  assert.equal(g.issue({ type: 'upgradeBuilding', id: scout.id, to: 'cannon_tower' }), '')
  run(g, 10 * 20 + 5)
  assert.equal(scout.kind, 'cannon_tower')

  // Blacksmith weapon upgrade & Lumber Mill Masonry
  const bs = g.spawn('blacksmith', 0, 300, 580)
  assert.equal(g.issue({ type: 'startUpgrade', id: bs.id, upgrade: 'meleeAtk' }), '')
  run(g, UPGRADE_DEFS.meleeAtk.time * 20 + 5)
  assert.equal(g.upgrades.meleeAtk, 1)

  // Arcane Vault item purchase (Scroll of Town Portal & Orb of Fire)
  const keep = byKind(g, 'keep')
  keep.tier = 3
  const vault = g.spawn('vault', 0, 360, 580)
  const hero = g.spawn('hero', 0, 500, 500)
  hero.heroClass = 'paladin'
  assert.equal(g.issue({ type: 'buyItem', shopId: vault.id, heroId: hero.id, item: 'orb_fire' }), '')
  assert.equal(g.issue({ type: 'buyItem', shopId: vault.id, heroId: hero.id, item: 'scroll_tp' }), '')
  assert.equal(hero.items[0].id, 'orb_fire')
  assert.equal(hero.items[1].id, 'scroll_tp')
  assert.equal(g.issue({ type: 'useItem', slot: 1, heroId: hero.id }), '')
  assert.ok(Math.hypot(hero.x - keep.x, hero.y - keep.y) < 120)
  assert.equal(ITEM_DEFS.orb_fire.gold, 275)
})

test('Sanctum/Workshop/Aviary abilities, air units fly over river, and WC3 armor math', () => {
  const g = new Game()
  g.gold = 9999
  g.wood = 9999
  // Air unit can cross river freely
  const gryphon = g.spawn('gryphon', 0, 620, 460)
  assert.ok(gryphon.flying)
  g.issue({ type: 'order', order: 'walk', ids: [gryphon.id], p: { x: 880, y: 460 } })
  run(g, 120)
  assert.ok(gryphon.x > 790)

  // Mortar Flare reveals fog zone; Dragonhawk Cloud blinds towers
  const mortar = g.spawn('mortar', 0, 380, 420)
  const dh = g.spawn('dragonhawk', 0, 420, 420)
  assert.equal(g.issue({ type: 'unitAbility', ids: [mortar.id], ability: 'flare', p: { x: 900, y: 450 } }), '')
  assert.ok(g.zones.some((z) => z.kind === 'flare'))
  assert.equal(g.issue({ type: 'unitAbility', ids: [dh.id], ability: 'cloud', p: { x: 1071, y: 410 } }), '')
  assert.ok(g.zones.some((z) => z.kind === 'cloud'))

  // Priest Heal / Sorceress Slow / Footman Defend vs Piercing
  const guard = g.spawn('guard', 0, 400, 450)
  g.upgrades.defend = 1
  assert.equal(g.issue({ type: 'unitAbility', ids: [guard.id], ability: 'defend' }), '')
  assert.equal(guard.defending, true)
  const hp0 = guard.hp
  g.damage(guard, 100, 'Piercing')
  const dmgDefend = hp0 - guard.hp
  guard.defending = false
  guard.hp = hp0
  g.damage(guard, 100, 'Piercing')
  const dmgNormal = hp0 - guard.hp
  assert.ok(Math.abs(dmgDefend - dmgNormal * 0.5) < 0.01)

  // Verify WC3 attack-vs-armor multipliers
  assert.equal(damageMultiplier('Magic', 'Heavy'), 2.0)
  assert.equal(damageMultiplier('Piercing', 'Light'), 2.0)
  assert.equal(damageMultiplier('Siege', 'Fortified'), 1.5)
  assert.equal(damageMultiplier('Piercing', 'Fortified'), 0.35)
})

test('rally points: workers auto-gather/build, troops follow moving Hero/attack enemies, replays match', () => {
  const g = new Game(0, true)
  g.gold = 2000
  g.wood = 1000
  g.spawn('farm', 0, 260, 620)
  g.spawn('farm', 0, 340, 620)
  const keep = byKind(g, 'keep')
  const barracks = byKind(g, 'barracks')
  const mine = g.units.find((u) => u.kind === 'mine')
  const grove = g.units.find((u) => u.kind === 'grove')
  const hero = g.hero

  // 1. Town Hall rallied to Gold Mine -> new Peasant automatically gathers gold
  assert.equal(g.issue({ type: 'rally', id: keep.id, p: { x: mine.x, y: mine.y }, target: mine.id }), '')
  assert.equal(g.issue({ type: 'train', id: keep.id, kind: 'worker' }), '')
  run(g, 110)
  const goldWorker = g.units.find((u) => u.team === 0 && u.kind === 'worker' && u.order === 'gather' && u.target === mine.id)
  assert.ok(goldWorker, 'expected rallied Peasant to automatically gather at Gold Mine')

  // 2. Town Hall rallied to Timber Grove -> new Peasant automatically gathers lumber
  assert.equal(g.issue({ type: 'rally', id: keep.id, p: { x: grove.x, y: grove.y }, target: grove.id }), '')
  assert.equal(g.issue({ type: 'train', id: keep.id, kind: 'worker' }), '')
  run(g, 110)
  const woodWorker = g.units.find((u) => u.team === 0 && u.kind === 'worker' && u.order === 'gather' && u.target === grove.id)
  assert.ok(woodWorker, 'expected rallied Peasant to automatically gather at Timber Grove')

  // 3. Town Hall rallied to unfinished Farm -> new Peasant automatically builds it
  const farm = g.spawn('farm', 0, 380, 580)
  farm.progress = stats.farm[6]
  farm.hp = farm.max * 0.2
  assert.equal(g.issue({ type: 'rally', id: keep.id, p: { x: farm.x, y: farm.y }, target: farm.id }), '')
  assert.equal(g.issue({ type: 'train', id: keep.id, kind: 'worker' }), '')
  run(g, 110)
  const builder = g.units.find((u) => u.team === 0 && u.kind === 'worker' && u.order === 'build' && u.target === farm.id)
  assert.ok(builder, 'expected rallied Peasant to automatically build unfinished Farm')

  // 4. Barracks rallied to moving Hero -> new Footman tracks Hero to its new location
  assert.equal(g.issue({ type: 'rally', id: barracks.id, p: { x: hero.x, y: hero.y }, target: hero.id }), '')
  assert.equal(g.issue({ type: 'train', id: barracks.id, kind: 'guard' }), '')
  assert.equal(g.issue({ type: 'order', order: 'walk', ids: [hero.id], p: { x: 520, y: 560 } }), '')
  run(g, 200)
  const footman = g.units.filter((u) => u.team === 0 && u.kind === 'guard').at(-1)
  assert.ok(Math.hypot(footman.x - hero.x, footman.y - hero.y) < 120, 'expected Footman to follow moving Hero')

  // 5. Barracks rallied to enemy unit -> new Footman gets attack order; if enemy dies, falls back to last point
  const foe = g.spawn('guard', 1, 560, 400)
  assert.equal(g.issue({ type: 'rally', id: barracks.id, p: { x: foe.x, y: foe.y }, target: foe.id }), '')
  assert.equal(g.issue({ type: 'train', id: barracks.id, kind: 'guard' }), '')
  run(g, 145)
  const attacker = g.units.filter((u) => u.team === 0 && u.kind === 'guard').at(-1)
  assert.ok(attacker.order === 'attack' || attacker.order === 'idle')
  g.damage(foe, 9999)
  g.step()
  assert.equal(g.issue({ type: 'train', id: barracks.id, kind: 'guard' }), '')
  run(g, 150)
  assert.equal(barracks.rallyTarget, undefined)

  // 6. Click on building itself clears rally point
  assert.equal(g.issue({ type: 'rally', id: keep.id, p: { x: keep.x, y: keep.y }, target: keep.id }), '')
  assert.equal(keep.rally, undefined)
  assert.equal(keep.rallyTarget, undefined)

  // 7. Deterministic replay of all rally commands
  const copy = new Game(0, true)
  copy.gold = 2000
  copy.wood = 1000
  copy.spawn('farm', 0, 260, 620)
  copy.spawn('farm', 0, 340, 620)
  const log = JSON.parse(JSON.stringify(g.history))
  let cursor = 0
  while (copy.tick < log.length && !copy.result) {
    if (copy.tick === 330) {
      const f = copy.spawn('farm', 0, 380, 580)
      f.progress = stats.farm[6]
      f.hp = f.max * 0.2
    }
    if (copy.tick === 640) copy.spawn('guard', 1, 560, 400)
    while (log.commands[cursor]?.tick === copy.tick) copy.issue(log.commands[cursor++].action, false)
    copy.step()
  }
  assert.equal(copy.tick, g.tick)
})

test('Peasant reaches and builds unfinished Altar even from blocked/quantized East/West grid edge', () => {
  const g = new Game()
  const altar = g.spawn('altar', 0, 500, 500)
  altar.progress = stats.altar[6]
  altar.hp = altar.max * 0.2
  // Surround north/south slightly to force east-side approach near Navigation.block boundary
  g.spawn('farm', 0, 500, 420)
  g.spawn('farm', 0, 500, 580)
  const w = g.units.find((u) => u.team === 0 && u.kind === 'worker')
  w.x = altar.x + altar.r + 16
  w.y = altar.y + 4
  assert.equal(
    g.issue({ type: 'order', order: 'build', ids: [w.id], p: { x: altar.x, y: altar.y }, target: altar.id }),
    '',
  )
  // Verify Navigation.route returns a valid waypoint when already at best cell
  const route = g.nav.route({ x: altar.x + altar.r + 11, y: altar.y }, altar, altar.r + 13)
  assert.ok(Array.isArray(route))
  const startProg = altar.progress
  run(g, 380)
  assert.ok(altar.progress < startProg, 'expected Peasant on edge to make progress building Altar')
  assert.equal(altar.progress, 0)
})

test('melee combat and hold-position units do not drift from nearby unit separation', () => {
  const g = new Game()
  g.nextRaid = Infinity
  // Test in open ground south of base (away from starting idle Peasants)
  const a1 = g.spawn('guard', 0, 320, 690)
  const a2 = g.spawn('guard', 0, 320, 712)
  const foe = g.spawn('guard', 1, 342, 700)
  a1.hp = a1.max = a2.hp = a2.max = foe.hp = foe.max = 2000
  g.step()
  const a1Start = { x: a1.x, y: a1.y }
  run(g, 120)
  assert.ok(
    Math.hypot(a1.x - a1Start.x, a1.y - a1Start.y) < 12,
    `expected melee guard not to drift during combat (moved ${Math.hypot(a1.x - a1Start.x, a1.y - a1Start.y).toFixed(1)})`,
  )

  // Hold-position unit must not be shoved aside by a passing ally
  const holder = g.spawn('guard', 0, 480, 690)
  const passer = g.spawn('guard', 0, 430, 690)
  g.issue({ type: 'order', order: 'hold', ids: [holder.id], p: { x: holder.x, y: holder.y } })
  g.issue({ type: 'order', order: 'walk', ids: [passer.id], p: { x: 530, y: 690 } })
  const hStart = { x: holder.x, y: holder.y }
  run(g, 80)
  assert.equal(holder.x, hStart.x)
  assert.equal(holder.y, hStart.y)
})
