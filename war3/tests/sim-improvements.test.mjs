import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Game, HERO_DEFS, ITEM_DEFS } from '../src/game.ts'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

const run = (g, ticks) => {
  for (let i = 0; i < ticks; i++) g.step()
}
const own = (g, kind) => g.units.find((u) => u.team === 0 && u.kind === kind)

test('Human parity: ranged heroes hit air, hero armor matches defs, stun/poly block spells', () => {
  const g = new Game(0, false, 'human')
  const am = g.spawnHeroEntity('archmage', 420, 450)
  const bm = g.spawnHeroEntity('blood_mage', 460, 450)
  const pal = g.spawnHeroEntity('paladin', 500, 450)
  const mk = g.spawnHeroEntity('mountain_king', 540, 450)
  const flyer = g.spawn('gryphon', 1, 440, 450)

  // Ranged Human heroes hit air; melee heroes do not without Orb of Fire
  assert.equal(g.canAttack(am, flyer), true)
  assert.equal(g.canAttack(bm, flyer), true)
  assert.equal(g.canAttack(pal, flyer), false)
  assert.equal(g.canAttack(mk, flyer), false)

  // Hero armor uses HERO_DEFS[heroClass].armor
  assert.equal(g.armorOf(am), HERO_DEFS.archmage.armor)
  assert.equal(g.armorOf(bm), HERO_DEFS.blood_mage.armor)
  assert.equal(g.armorOf(pal), HERO_DEFS.paladin.armor)
  assert.equal(g.armorOf(mk), HERO_DEFS.mountain_king.armor)

  // Stun and Polymorph block Human hero spell casting when !game.legacy
  pal.skillRanks[1] = 1
  pal.stunTimer = 2
  const manaBefore = pal.mana
  assert.equal(g.issue({ type: 'heroSpell', heroId: pal.id, slot: 1, p: { x: pal.x, y: pal.y } }), 'invalid')
  assert.equal(pal.mana, manaBefore)

  pal.stunTimer = 0
  pal.polyTimer = 2
  assert.equal(g.issue({ type: 'heroSpell', heroId: pal.id, slot: 1, p: { x: pal.x, y: pal.y } }), 'invalid')
  assert.equal(pal.mana, manaBefore)

  pal.polyTimer = 0
  assert.equal(g.issue({ type: 'heroSpell', heroId: pal.id, slot: 1, p: { x: pal.x, y: pal.y } }), '')
  assert.ok(pal.divineTimer > 0)
})

test('Human parity: heroCountAll tracks dead heroRecords & queued revivals without double-counting', () => {
  const g = new Game(0, false, 'human')
  g.gold = g.wood = 5000
  const keep = own(g, 'keep')
  keep.tier = 2
  g.spawn('farm', 0, 270, 590)
  g.spawn('farm', 0, 350, 590)
  const altar = g.spawn('altar', 0, 500, 540)

  assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'paladin' }), '')
  assert.equal(g.heroCountAll(), 1)
  run(g, 210)
  assert.equal(g.heroCountAll(), 1)

  // Kill paladin: dead hero still occupies its slot
  g.damage(g.hero, 9999)
  g.step()
  assert.equal(g.heroCountAll(), 1)

  // Queueing revival must NOT double-count paladin's slot
  assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'paladin' }), '')
  assert.equal(g.heroCountAll(), 1)

  // Tier 2 allows a second distinct hero, but not a third
  assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'archmage' }), '')
  assert.equal(g.heroCountAll(), 2)
  assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'mountain_king' }), 'tech')
})

test('Human parity: startUpgrade enforces researchSite and forbids duplicate in-progress research', () => {
  const g = new Game(0, false, 'human')
  g.gold = g.wood = 5000
  const bs1 = g.spawn('blacksmith', 0, 280, 580)
  const bs2 = g.spawn('blacksmith', 0, 360, 580)
  const mill = g.spawn('mill', 0, 200, 580)

  // Wrong site rejected
  assert.equal(g.issue({ type: 'startUpgrade', id: mill.id, upgrade: 'meleeAtk' }), 'invalid')
  assert.equal(g.issue({ type: 'startUpgrade', id: bs1.id, upgrade: 'masonry' }), 'invalid')

  // Correct site starts; duplicate research on second blacksmith rejected
  assert.equal(g.issue({ type: 'startUpgrade', id: bs1.id, upgrade: 'meleeAtk' }), '')
  assert.equal(g.issue({ type: 'startUpgrade', id: bs2.id, upgrade: 'meleeAtk' }), 'invalid')
  assert.equal(g.issue({ type: 'startUpgrade', id: bs2.id, upgrade: 'rangedAtk' }), '')
})

test('Economy expansion: east bank buildable, bridge decks and out-of-bounds blocked', () => {
  const g = new Game(0, false, 'human')
  // East bank open ground should be valid
  assert.equal(g.valid('farm', { x: 1050, y: 500 }), true)
  // West bank open ground still valid
  assert.equal(g.valid('farm', { x: 540, y: 596 }), true)
  // Bridge decks blocked so bridges cannot be walled off
  assert.equal(g.valid('farm', { x: 746, y: 277 }), false)
  assert.equal(g.valid('farm', { x: 746, y: 697 }), false)
  assert.equal(g.valid('farm', { x: 680, y: 277 }), false)
  assert.equal(g.valid('farm', { x: 810, y: 697 }), false)
  // River blocked
  assert.equal(g.valid('farm', { x: 730, y: 476 }), false)
  // Out-of-bounds X blocked
  assert.equal(g.valid('farm', { x: 80, y: 420 }), false)
  assert.equal(g.valid('farm', { x: 1460, y: 420 }), false)
})

test('Gold mines start at 12500, deplete, alert mineLow at <=1500, and collapse cleanly at 0', () => {
  const g = new Game(0, false, 'human')
  g.nextRaid = Infinity
  const mine = g.units.find((u) => u.kind === 'mine' && u.x < 500 && u.y < 500)
  assert.equal(mine.goldLeft, 12500)
  assert.equal(mine.mineWarned, false)

  const [w1, w2] = g.units.filter((u) => u.team === 0 && u.kind === 'worker')
  assert.equal(
    g.issue({ type: 'order', order: 'gather', ids: [w1.id, w2.id], p: { x: mine.x, y: mine.y }, target: mine.id }),
    '',
  )

  // Put mine just above low warning threshold and let a worker deliver
  mine.goldLeft = 1510
  let warned = false
  for (let i = 0; i < 400; i++) {
    g.step()
    if (g.message === 'mineLow') {
      warned = true
      assert.equal(mine.mineWarned, true)
      assert.equal(g.lastAlert?.kind, 'mine')
      assert.equal(g.lastAlert?.x, mine.x)
      assert.equal(g.lastAlert?.y, mine.y)
      break
    }
  }
  assert.equal(warned, true, 'expected mineLow alert when goldLeft crosses <= 1500')

  // Deplete mine to collapse
  mine.goldLeft = 10
  const goldBefore = g.gold
  let collapsed = false
  for (let i = 0; i < 400; i++) {
    g.step()
    if (g.message === 'mineCollapsed') {
      collapsed = true
      assert.equal(g.lastAlert?.kind, 'mine')
      break
    }
  }
  assert.equal(collapsed, true, 'expected mineCollapsed alert when goldLeft reaches 0')
  assert.equal(g.find(mine.id), undefined)
  assert.equal(g.gold, goldBefore + 10)
  assert.equal(w1.order, 'idle')
  assert.equal(w2.order, 'idle')
})

test('Hero item management: transferItem, sellItem (50% scaled by charges), dropItem', () => {
  const g = new Game(0, false, 'human')
  const h1 = g.spawnHeroEntity('paladin', 400, 450)
  const h2 = g.spawnHeroEntity('archmage', 480, 450)
  const far = g.spawnHeroEntity('blood_mage', 900, 450)
  const vault = g.spawn('vault', 0, 420, 560)

  // Populate h1 inventory: 2x hp_potion (stackable), 1x orb_fire (non-stackable)
  h1.items[0] = { id: 'hp_potion', charges: 2 }
  h1.items[1] = { id: 'orb_fire', charges: 1 }
  h2.items[0] = { id: 'hp_potion', charges: 1 }
  h2.items[1] = { id: 'orb_fire', charges: 1 }

  // transferItem out of range rejected
  assert.equal(g.issue({ type: 'transferItem', fromHeroId: h1.id, toHeroId: far.id, slot: 0 }), 'range')
  assert.ok(h1.items[0])

  // transferItem stacks hp_potion into h2's existing slot
  assert.equal(g.issue({ type: 'transferItem', fromHeroId: h1.id, toHeroId: h2.id, slot: 0 }), '')
  assert.equal(h1.items[0], null)
  assert.equal(h2.items[0].id, 'hp_potion')
  assert.equal(h2.items[0].charges, 3)

  // transferItem does NOT stack orb_fire; places it in next free slot
  assert.equal(g.issue({ type: 'transferItem', fromHeroId: h1.id, toHeroId: h2.id, slot: 1 }), '')
  assert.equal(h1.items[1], null)
  assert.equal(h2.items[1].id, 'orb_fire')
  assert.equal(h2.items[1].charges, 1)
  assert.equal(h2.items[2].id, 'orb_fire')
  assert.equal(h2.items[2].charges, 1)

  // Full inventory rejects transfer and preserves source slot
  h1.items[0] = { id: 'scroll_speed', charges: 1 }
  h2.items[3] = { id: 'mp_potion', charges: 1 }
  h2.items[4] = { id: 'scroll_regen', charges: 1 }
  h2.items[5] = { id: 'scroll_tp', charges: 1 }
  assert.equal(g.issue({ type: 'transferItem', fromHeroId: h1.id, toHeroId: h2.id, slot: 0 }), 'invalid')
  assert.equal(h1.items[0].id, 'scroll_speed')

  // sellItem: refund = Math.round(ITEM_DEFS[id].gold * 0.5 * (slot.charges / def.charges))
  // Out-of-range sell rejected
  assert.equal(g.issue({ type: 'sellItem', shopId: vault.id, heroId: far.id, slot: 0 }), 'range')

  const goldBeforePot = g.gold
  assert.equal(g.issue({ type: 'sellItem', shopId: vault.id, heroId: h2.id, slot: 0 }), '')
  assert.equal(h2.items[0], null)
  assert.equal(g.gold, goldBeforePot + Math.round(ITEM_DEFS.hp_potion.gold * 0.5 * 3))

  // sellItem works for orb_fire too
  const goldBeforeOrb = g.gold
  assert.equal(g.issue({ type: 'sellItem', shopId: vault.id, heroId: h2.id, slot: 1 }), '')
  assert.equal(h2.items[1], null)
  assert.equal(g.gold, goldBeforeOrb + Math.round(ITEM_DEFS.orb_fire.gold * 0.5))

  // dropItem clears slot cleanly and rejects empty slot
  assert.equal(g.issue({ type: 'dropItem', heroId: h1.id, slot: 0 }), '')
  assert.equal(h1.items[0], null)
  assert.equal(g.issue({ type: 'dropItem', heroId: h1.id, slot: 0 }), 'invalid')
})

test('Auto-cast toggles control Priest Heal, Priest Inner Fire, and Sorceress Slow', () => {
  const g = new Game(0, false, 'human')
  g.nextRaid = Infinity
  g.upgrades.priestTrain = 2
  const priest = g.spawn('priest', 0, 400, 450)
  const hurt = g.spawn('guard', 0, 420, 450)
  hurt.hp = 100

  // Default heal is ON -> toggles OFF
  assert.equal(g.issue({ type: 'toggleAutocast', ids: [priest.id], ability: 'heal' }), '')
  assert.equal(priest.autoCast.heal, false)
  run(g, 10)
  assert.equal(hurt.hp, 100)

  // Default inner_fire is OFF -> toggles ON
  assert.equal(g.issue({ type: 'toggleAutocast', ids: [priest.id], ability: 'inner_fire' }), '')
  assert.equal(priest.autoCast.inner_fire, true)
  run(g, 5)
  assert.ok(hurt.innerFireTimer > 0)

  // Toggle heal back ON -> heals injured ally
  assert.equal(g.issue({ type: 'toggleAutocast', ids: [priest.id], ability: 'heal' }), '')
  assert.equal(priest.autoCast.heal, true)
  priest.cooldown = 0
  g.step()
  assert.equal(hurt.hp, 125)

  // Enemy Sorceress auto-casts Slow when !game.legacy
  const sorcEnemy = g.spawn('sorceress', 1, 900, 500)
  const target = g.spawn('guard', 0, 940, 500)
  g.step()
  assert.ok(target.slowTimer > 0)
  assert.equal(sorcEnemy.mana, 150)

  // Player Sorceress respects toggle off
  const sorcAlly = g.spawn('sorceress', 0, 500, 500)
  const foe = g.spawn('guard', 1, 540, 500)
  assert.equal(g.issue({ type: 'toggleAutocast', ids: [sorcAlly.id], ability: 'slow' }), '')
  assert.equal(sorcAlly.autoCast.slow, false)
  g.step()
  assert.equal(foe.slowTimer, 0)
})

test('Formation movement spreads squads in grid offsets and walk follows allied mobile units', () => {
  const g = new Game(0, false, 'human')
  g.nextRaid = Infinity
  const guards = [0, 1, 2, 3].map((i) => g.spawn('guard', 0, 300 + i * 20, 450))
  assert.equal(
    g.issue({ type: 'order', order: 'walk', ids: guards.map((u) => u.id), p: { x: 500, y: 500 } }),
    '',
  )
  // All four destinations should be distinct and ~26px apart
  const goals = guards.map((u) => `${Math.round(u.goal.x)},${Math.round(u.goal.y)}`)
  assert.equal(new Set(goals).size, 4)
  assert.ok(Math.hypot(guards[1].goal.x - guards[0].goal.x, guards[1].goal.y - guards[0].goal.y) >= 20)

  // Walk with an allied mobile target continuously follows it
  const hero = g.spawnHeroEntity('paladin', 420, 480)
  const escort = g.spawn('guard', 0, 380, 480)
  assert.equal(
    g.issue({ type: 'order', order: 'walk', ids: [escort.id, hero.id], p: { x: hero.x, y: hero.y }, target: hero.id }),
    '',
  )
  assert.equal(escort.target, hero.id)
  assert.equal(hero.target, undefined) // does not self-follow

  // Move hero away; escort updates goal and follows
  assert.equal(g.issue({ type: 'order', order: 'walk', ids: [hero.id], p: { x: 540, y: 560 } }), '')
  run(g, 140)
  assert.ok(Math.hypot(escort.x - hero.x, escort.y - hero.y) < 85)
  assert.equal(escort.order, 'walk')
})

test('Match config wires rival & difficulty into Game, history and replay round-trip', () => {
  const g = new Game(1, false, 'human', 'orc', 'hard')
  assert.equal(g.faction, 'human')
  assert.equal(g.rival, 'orc')
  assert.equal(g.difficulty, 'hard')
  assert.equal(g.history.rival, 'orc')
  assert.equal(g.history.difficulty, 'hard')
  assert.ok(g.units.filter((u) => u.team === 1).every((u) => u.faction === 'orc'))

  const worker = own(g, 'worker')
  assert.equal(g.issue({ type: 'order', order: 'walk', ids: [worker.id], p: { x: 430, y: 460 } }), '')
  run(g, 40)

  const parsed = parseRecord(JSON.stringify(g.history))
  assert.equal(parsed.rival, 'orc')
  assert.equal(parsed.difficulty, 'hard')

  const restored = restoreGame(parsed)
  assert.equal(restored.rival, 'orc')
  assert.equal(restored.difficulty, 'hard')
  assert.deepEqual(restored.units, g.units)

  // Invalid rival/difficulty rejected
  assert.throws(() => parseRecord(JSON.stringify({ ...parsed, rival: 'gnomes' })), /Invalid recording/i)
  assert.throws(() => parseRecord(JSON.stringify({ ...parsed, difficulty: 'impossible' })), /Invalid recording/i)
})

test('Under-attack alerts throttle to 160 ticks and O(1) find / visible cache stay coherent', () => {
  const g = new Game(0, false, 'human')
  g.nextRaid = Infinity
  const unit = g.spawn('guard', 0, 420, 480)
  g.tick = 10
  g.damage(unit, 15, 'Normal')
  assert.equal(g.message, 'underAttack')
  assert.deepEqual(g.lastAlert, { x: unit.x, y: unit.y, tick: 10, kind: 'attack' })

  // Within 160 ticks: throttled
  g.message = ''
  g.tick = 100
  g.damage(unit, 15, 'Normal')
  assert.equal(g.message, '')
  assert.equal(g.lastAlert.tick, 10)

  // At +160 ticks: alerts again
  g.tick = 170
  g.damage(unit, 15, 'Normal')
  assert.equal(g.message, 'underAttack')
  assert.equal(g.lastAlert.tick, 170)

  // O(1) find tracks spawn, cancelBuild, and death pruning
  const w = own(g, 'worker')
  assert.equal(g.issue({ type: 'place', kind: 'farm', id: w.id, p: { x: 540, y: 596 } }), '')
  const farm = own(g, 'farm')
  assert.equal(g.find(farm.id), farm)
  assert.equal(g.issue({ type: 'cancelBuild', id: farm.id }), '')
  assert.equal(g.find(farm.id), undefined)

  // visible() cache updates cleanly when tick changes
  const farEnemy = g.spawn('guard', 1, unit.x, unit.y + 210)
  g.tick = 0
  assert.equal(g.visible(farEnemy), true)
  assert.equal(g.visible(farEnemy), true) // cached hit
  g.tick = 2000
  assert.equal(g.visible(farEnemy), false)

  g.damage(farEnemy, 9999)
  g.step()
  assert.equal(g.find(farEnemy.id), undefined)
})

test('Un-scouted enemy buildings stay hidden under fog until spotted, then stay remembered', () => {
  const g = new Game(0, false, 'human', 'orc', 'normal', 'echo_isles')
  const enemyKeep = g.units.find((u) => u.team === 1 && u.kind === 'keep')
  const farMine = g.units.find((u) => u.team === 2 && u.kind === 'mine' && u.x > 900)
  assert.equal(g.visible(farMine), true) // neutral resource nodes stay visible
  assert.equal(g.visible(enemyKeep), false) // un-scouted rival building hidden

  // Spot with a scouting unit
  const scout = g.spawn('copter', 0, enemyKeep.x - 100, enemyKeep.y)
  g.tick++
  assert.equal(g.visible(enemyKeep), true)

  // Move scout away; discovered building stays remembered
  scout.x = 120
  scout.y = 120
  g.tick++
  assert.equal(g.visible(enemyKeep), true)
})
