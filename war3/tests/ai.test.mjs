import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Game, stats } from '../src/game.ts'
import { championsBySide } from '../src/factions/index.ts'
import { stepRival, updateRivalHero } from '../src/simulation/ai.ts'
import { distance } from '../src/navigation.ts'

const run = (g, ticks) => {
  for (let i = 0; i < ticks; i++) g.step()
}
const enemiesMobile = (g) => g.units.filter((u) => u.team === 1 && u.mobile && u.kind !== 'worker')

test('difficulty scaling: relaxed < normal < hard wave size, speed, trickle and unit tier', () => {
  const relaxed = new Game(0, false, 'human', 'undead', 'relaxed')
  const normal = new Game(0, false, 'human', 'undead', 'normal')
  const hard = new Game(0, false, 'human', 'undead', 'hard')

  // Equal large treasury and raid 4 to compare wave size, interval, and tier
  for (const g of [relaxed, normal, hard]) {
    g.raids = 3
    g.enemyGold = 600
    g.enemyWood = 200
  }
  const beforeR = enemiesMobile(relaxed).length
  const beforeN = enemiesMobile(normal).length
  const beforeH = enemiesMobile(hard).length

  relaxed.raid()
  normal.raid()
  hard.raid()

  const addedR = enemiesMobile(relaxed).length - beforeR
  const addedN = enemiesMobile(normal).length - beforeN
  const addedH = enemiesMobile(hard).length - beforeH
  assert.ok(addedR < addedN, `expected relaxed (${addedR}) < normal (${addedN})`)
  assert.ok(addedN < addedH, `expected normal (${addedN}) < hard (${addedH})`)
  assert.ok(relaxed.nextRaid > normal.nextRaid)
  assert.ok(normal.nextRaid > hard.nextRaid)

  // Relaxed does not field knight/priest/sorceress
  assert.ok(!relaxed.units.some((u) => u.team === 1 && ['knight', 'priest', 'sorceress'].includes(u.kind)))
  // Normal fields knight + priest on raid 4
  assert.ok(normal.units.some((u) => u.team === 1 && u.kind === 'knight'))
  assert.ok(normal.units.some((u) => u.team === 1 && u.kind === 'priest'))
  // Hard unlocks sorceress on raid 4 (and mortar/gryphon on raids 5/6)
  assert.ok(hard.units.some((u) => u.team === 1 && u.kind === 'sorceress'))

  // Hard trickle gives passive gold/wood in stepRival while relaxed/normal do not
  const rg = relaxed.enemyGold
  const ng = normal.enemyGold
  const hg = hard.enemyGold
  const hw = hard.enemyWood
  stepRival(relaxed)
  stepRival(normal)
  stepRival(hard)
  assert.equal(relaxed.enemyGold, rg)
  assert.equal(normal.enemyGold, ng)
  assert.ok(hard.enemyGold > hg)
  assert.ok(hard.enemyWood > hw)

  // Hard raid 6 unlocks mortar and gryphon when barracks exists
  hard.raids = 5
  hard.enemyGold = 800
  hard.enemyWood = 200
  hard.raid()
  assert.ok(hard.units.some((u) => u.team === 1 && u.kind === 'mortar'))
  assert.ok(hard.units.some((u) => u.team === 1 && u.kind === 'gryphon'))
})

test('destroying enemy barracks caps raid size and blocks hero/tier 2-3 spawns even on hard', () => {
  const g = new Game(0, false, 'human', 'undead', 'hard')
  const barracks = g.units.find((u) => u.team === 1 && u.kind === 'barracks')
  assert.ok(barracks)
  g.damage(barracks, 9999)
  g.step()
  assert.equal(g.units.find((u) => u.team === 1 && u.kind === 'barracks'), undefined)

  g.raids = 5
  g.enemyGold = 800
  g.enemyWood = 300
  const before = enemiesMobile(g).map((u) => u.id)
  g.raid()
  const spawned = enemiesMobile(g).filter((u) => !before.includes(u.id))
  assert.equal(spawned.length, 2)
  assert.ok(spawned.every((u) => u.kind === 'guard' || u.kind === 'archer'))
  assert.ok(!spawned.some((u) => ['hero', 'knight', 'priest', 'sorceress', 'mortar', 'gryphon'].includes(u.kind)))

  // Spawned near living enemy keep, not orphaned coordinates
  const keep = g.units.find((u) => u.team === 1 && u.kind === 'keep')
  assert.ok(spawned.every((u) => distance(u, keep) < 160))
})

test('rival faction switching supports all 4 factions symmetrically', () => {
  for (const [player, rival] of [
    ['human', 'orc'],
    ['orc', 'undead'],
    ['undead', 'nightelf'],
    ['nightelf', 'human'],
  ]) {
    const g = new Game(0, false, player, rival, 'normal')
    assert.equal(g.faction, player)
    assert.equal(g.rival, rival)
    const enemyUnits = g.units.filter((u) => u.team === 1)
    assert.ok(enemyUnits.length > 0)
    assert.ok(enemyUnits.every((u) => u.faction === rival))
    g.raids = 1
    g.enemyGold = 300
    g.raid()
    const hero = g.units.find((u) => u.team === 1 && u.kind === 'hero')
    assert.ok(hero, `expected rival hero for ${player} vs ${rival}`)
    assert.equal(hero.faction, rival)
    assert.equal(hero.heroClass, championsBySide[rival][0])
  }
})

test('enemy workers repair damaged buildings and rebuild destroyed barracks on normal/hard', () => {
  // 1. Repair damaged tower
  const gr = new Game(0, false, 'human', 'orc', 'normal')
  const tower = gr.units.find((u) => u.team === 1 && u.kind === 'tower')
  tower.hp = Math.round(tower.max * 0.6)
  stepRival(gr)
  const repairer = gr.units.find(
    (u) => u.team === 1 && u.kind === 'worker' && u.order === 'repair' && u.target === tower.id,
  )
  assert.ok(repairer, 'expected enemy worker to be assigned to repair damaged tower')

  // 2. Rebuild barracks when destroyed and affordable on normal/hard
  const g = new Game(0, false, 'human', 'orc', 'normal')
  const barracks = g.units.find((u) => u.team === 1 && u.kind === 'barracks')
  g.damage(barracks, 9999)
  g.step()
  g.enemyGold = stats.barracks[4] + 20
  g.enemyWood = stats.barracks[5] + 20
  const goldBefore = g.enemyGold
  const woodBefore = g.enemyWood
  stepRival(g)
  const rebuilt = g.units.find((u) => u.team === 1 && u.kind === 'barracks')
  assert.ok(rebuilt, 'expected enemy to place a replacement barracks')
  assert.ok(rebuilt.progress > 0)
  assert.equal(g.enemyGold, goldBefore - stats.barracks[4])
  assert.equal(g.enemyWood, woodBefore - stats.barracks[5])
  assert.ok(
    g.units.some((u) => u.team === 1 && u.kind === 'worker' && u.order === 'build' && u.target === rebuilt.id),
    'expected enemy worker assigned to build replacement barracks',
  )

  // 3. Relaxed does NOT rebuild barracks
  const grx = new Game(0, false, 'human', 'orc', 'relaxed')
  const brx = grx.units.find((u) => u.team === 1 && u.kind === 'barracks')
  grx.damage(brx, 9999)
  grx.step()
  grx.enemyGold = 500
  grx.enemyWood = 300
  stepRival(grx)
  assert.equal(grx.units.find((u) => u.team === 1 && u.kind === 'barracks'), undefined)
})

test('rival hero gains XP/skill ranks, casts spells safely, and retreats at low HP until >60%', () => {
  // Undead rival hero spell casting + retreat
  const g = new Game(0, false, 'human', 'undead', 'hard')
  g.raids = 1
  g.enemyGold = 300
  g.raid()
  const h = g.units.find((u) => u.team === 1 && u.kind === 'hero')
  assert.ok(h)

  // XP & skill rank progression in stepRival
  for (let i = 0; i < 30; i++) stepRival(g)
  assert.ok(h.level >= 2, `expected hard rival hero to level up (got lv ${h.level})`)
  assert.ok(h.skillRanks[1] >= 1, 'expected rival hero to unlock skill slot 1')

  // Stun/poly blocks casting
  h.x = 600
  h.y = 450
  const foe = g.spawn('guard', 0, h.x + 35, h.y)
  h.stunTimer = 2
  updateRivalHero(g, h)
  assert.equal(h.skillCds[0], 0)
  h.stunTimer = 0
  h.polyTimer = 2
  updateRivalHero(g, h)
  assert.equal(h.skillCds[0], 0)
  h.polyTimer = 0

  // Spell casting works when unstunned and enemy in range
  h.mana = h.maxMana
  updateRivalHero(g, h)
  assert.ok(h.skillCds[0] > 0, 'expected undead rival hero to cast slot 0 spell')
  assert.ok(foe.hp < foe.max)

  // Low HP triggers retreat toward eastern keep; base defense does NOT pull hero off retreat
  h.hp = Math.floor(h.max * 0.25)
  g.spawn('guard', 0, 920, 450)
  updateRivalHero(g, h)
  assert.equal(h.order, 'walk')
  assert.ok(h.goal.x > 1100, `expected hero retreating toward keep, got goal.x=${h.goal.x}`)
  stepRival(g)
  assert.equal(h.order, 'walk', 'base defense rally must not pull retreating hero off retreat')

  // Hero stays retreating at 50% HP, stops retreating at 65% HP
  h.hp = Math.floor(h.max * 0.5)
  h.skillCds = [0, 0, 0, 0]
  h.mana = h.maxMana
  updateRivalHero(g, h)
  assert.equal(h.order, 'walk')

  h.hp = Math.floor(h.max * 0.65)
  h.x = foe.x + 35
  h.y = foe.y
  updateRivalHero(g, h)
  assert.ok(h.skillCds[0] > 0, 'expected hero to resume fighting & casting after healing >= 60%')

  // Human rival paladin heals injured ally instead of damaging it via holy_light
  const gh = new Game(0, false, 'undead', 'human', 'normal')
  gh.raids = 1
  gh.enemyGold = 300
  gh.raid()
  const pal = gh.units.find((u) => u.team === 1 && u.kind === 'hero')
  assert.equal(pal.heroClass, 'paladin')
  const ally = gh.spawn('guard', 1, pal.x + 20, pal.y)
  ally.hp = 50
  gh.spawn('guard', 0, pal.x + 40, pal.y)
  pal.mana = pal.maxMana
  updateRivalHero(gh, pal)
  assert.ok(ally.hp > 50, 'expected rival paladin to heal injured ally, not damage it')
})

test('base defense rallies idle enemy defenders when player crosses x > 880', () => {
  const g = new Game(0, false, 'human', 'orc', 'normal')
  const defender = g.units.find((u) => u.team === 1 && u.kind === 'guard')
  assert.equal(defender.order, 'idle')

  // Player unit west of 880 does NOT trigger defense rally
  const scout = g.spawn('guard', 0, 820, 450)
  stepRival(g)
  assert.equal(defender.order, 'idle')

  // Crossing x > 880 triggers rally toward intruder
  scout.x = 920
  stepRival(g)
  assert.equal(defender.order, 'march')
  assert.ok(distance(defender.goal, scout) < 20)

  // Advancing ticks moves defender closer to intruder
  const d0 = distance(defender, scout)
  run(g, 20)
  assert.ok(distance(defender, scout) < d0)

  // Relaxed has higher intrusion threshold (960)
  const gr = new Game(0, false, 'human', 'orc', 'relaxed')
  const defR = gr.units.find((u) => u.team === 1 && u.kind === 'guard')
  gr.spawn('guard', 0, 920, 450)
  stepRival(gr)
  assert.equal(defR.order, 'idle')
})

test('initial first-raid timing scales by difficulty and hard AI builds extra towers', () => {
  const gr = new Game(0, false, 'human', 'orc', 'relaxed')
  const gn = new Game(0, false, 'human', 'orc', 'normal')
  const gh = new Game(0, false, 'human', 'orc', 'hard')
  assert.equal(gh.nextRaid, 2200)
  assert.equal(gn.nextRaid, 3000)
  assert.equal(gr.nextRaid, 3600)

  gh.enemyGold = 700
  gh.enemyWood = 300
  const towersBefore = gh.units.filter((u) => u.team === 1 && u.kind === 'tower').length
  stepRival(gh)
  const towersAfter = gh.units.filter((u) => u.team === 1 && u.kind === 'tower').length
  assert.ok(towersAfter > towersBefore, 'expected hard AI to spend surplus on extra tower')
})
