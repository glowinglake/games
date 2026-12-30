import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Game, HERO_DEFS, stats } from '../src/game.ts'
import { court, tombNames, tombTech, tombUpgrades, riteIcons } from '../src/undead.ts'
import { shades } from '../src/scene/portraitArt.ts'

const fresh = (i = 0) => new Game(i, false, 'undead')
const own = (g, kind) => g.units.find((v) => !v.team && v.kind === kind)
const run = (g, ticks) => {
  for (let i = 0; i < ticks; i++) g.step()
}
function restore(history) {
  const data = JSON.parse(JSON.stringify(history))
  const g = new Game(data.champion, false, data.faction ?? 'legacy')
  let i = 0
  for (let t = 0; t <= data.length; t++) {
    while (data.commands[i]?.tick === t) assert.equal(g.issue(data.commands[i++].action, false), '')
    if (t < data.length) g.step()
  }
  return g
}
function cast(g, slot, p = g.hero) {
  return g.issue({ type: 'heroSpell', heroId: g.hero.id, slot, p: { x: p.x, y: p.y } })
}
const use = (g, u, ability) => g.issue({ type: 'unitAbility', ids: [u.id], ability })

test('Gravetenders channel gold, haul lumber, release a building and replay the mixed orders', () => {
  const g = fresh(2)
  const [builder, miner, logger] = g.units.filter((u) => !u.team && u.kind === 'worker')
  assert.equal(g.supply, 5)
  assert.ok(g.units.filter((u) => u.team === 1).every((u) => !u.undead))
  const p = { x: 510, y: 530 }
  assert.equal(g.issue({ type: 'place', kind: 'altar', id: builder.id, p }), '')
  const altar = own(g, 'altar')
  for (const [u, k] of [
    [miner, 'mine'],
    [logger, 'grove'],
  ]) {
    const v = g.units.find((u) => u.kind === k)
    assert.equal(
      g.issue({ type: 'order', order: 'gather', ids: [u.id], p: { x: v.x, y: v.y }, target: v.id }),
      '',
    )
  }
  run(g, 180)
  assert.ok(altar.progress > 0 && altar.manifesting)
  assert.equal(builder.order, 'idle')
  assert.equal(miner.cargo, false)
  assert.ok(g.gold > 320)
  run(g, 220)
  assert.ok(g.wood > 100)
  assert.equal(altar.progress, 0)
  assert.equal(g.issue({ type: 'summonHero', heroClass: 'archmage', id: altar.id }), 'invalid')
  assert.equal(g.issue({ type: 'train', kind: 'hero', id: altar.id }), '')
  run(g, 210)
  assert.equal(g.hero.heroClass, 'sexton')
  assert.equal(cast(g, 0), '')
  run(g, 15)
  const copy = restore(g.history)
  assert.deepEqual(copy.units, g.units)
  assert.deepEqual(copy.souls, g.souls)
  assert.equal(copy.gold, g.gold)
  assert.equal(copy.wood, g.wood)
  assert.equal(restore({ champion: 2, commands: [], length: 50 }).faction, 'human')
})

test('Ritual cancellation, night vision, sanctuary healing and soul conservation', () => {
  const g = fresh()
  const w = own(g, 'worker')
  g.issue({ type: 'place', kind: 'farm', id: w.id, p: { x: 510, y: 530 } })
  run(g, 145)
  const farm = own(g, 'farm')
  assert.ok(farm.manifesting)
  assert.equal(g.issue({ type: 'cancelBuild', id: farm.id }), '')
  assert.equal(g.gold, 480)
  assert.equal(g.capacity, 12)
  const day = g.sight(w)
  g.tick = 2000
  assert.ok(g.sight(w) > day)
  const guard = g.spawn('guard', 0, 460, 450)
  guard.hp = 50
  run(g, 20)
  assert.equal(guard.hp, 54)
  const keep = own(g, 'keep')
  const kill = (x = 460) => g.damage(g.spawn('guard', 1, x, 450), 999)
  kill(1200)
  assert.equal(g.souls[0], 0)
  kill()
  assert.equal(use(g, keep, 'raise'), 'souls')
  assert.equal(use(g, guard, 'feast'), '')
  assert.equal(guard.hp, 154)
  for (let i = 0; i < 15; i++) kill()
  assert.equal(g.souls[0], 12)
  const supply = g.supply
  assert.equal(use(g, keep, 'raise'), '')
  assert.equal(use(g, keep, 'raise'), 'cooldown')
  assert.equal(g.supply, supply)
  assert.equal(g.souls[0], 10)
  const summons = g.units.filter((u) => u.kind === 'elemental')
  assert.equal(summons.length, 2)
  g.damage(summons[0], 1000)
  assert.equal(g.souls[0], 10)
  summons[1].timedLife = 0.05
  g.step()
  assert.equal(own(g, 'elemental'), undefined)
  assert.equal(g.souls[0], 10)
})

test('All four lords have distinct spell kits, range validation, ultimate locks and revival', () => {
  const spells = new Set()
  for (const [i, id] of court.entries()) {
    const g = fresh(i)
    const altar = g.spawn('altar', 0, 500, 540)
    const h = g.spawnHeroEntity(id, 450, 470)
    const foe = g.spawn('guard', 1, 480, 470)
    const def = HERO_DEFS[id]
    for (const sp of def.spells) {
      assert.ok(Number.isInteger(riteIcons[sp.id]))
      spells.add(sp.id)
    }
    const learn = (slot) => g.issue({ type: 'learnSkill', heroId: h.id, slot })
    assert.equal(learn(3), 'level')
    h.points = 4
    h.level = 6
    for (const slot of [1, 2, 3]) assert.equal(learn(slot), '')
    assert.equal(cast(g, 2), 'invalid')
    if (def.spells[0].range > 0) {
      assert.equal(cast(g, 0, { x: 1200, y: 400 }), 'range')
      assert.equal(h.mana, h.maxMana)
    }
    h.hp -= 100
    assert.equal(cast(g, 0, foe), '')
    assert.equal(cast(g, 0, foe), 'cooldown')
    assert.equal(cast(g, 1, foe), '')
    h.mana = h.maxMana
    assert.equal(cast(g, 3, foe), '')
    if (id === 'regent') {
      assert.ok(h.hp > h.max - 100 && h.innerFireTimer > 0)
      assert.equal(g.units.filter((u) => u.kind === 'elemental').length, 5)
    } else if (id === 'winter') {
      assert.ok(foe.stunTimer > 0 && foe.slowTimer > 0)
      assert.equal(g.zones[0].kind, 'blizzard')
    } else if (id === 'sexton') {
      assert.equal(own(g, 'elemental').timedLife, 30)
      assert.equal(own(g, 'phoenix').flying, false)
      assert.equal(h.hp, h.max - 15)
    } else {
      assert.ok(foe.hp <= 0)
      assert.equal(g.reach(h), 170)
      assert.equal(g.zones[0].kind, 'flare')
    }
    g.damage(h, 9999)
    g.step()
    assert.equal(g.issue({ type: 'train', kind: 'hero', id: altar.id }), '')
    run(g, 250)
    assert.equal(g.hero.heroClass, id)
    assert.equal(g.hero.level, 6)
    assert.deepEqual(g.hero.skillRanks, h.skillRanks)
  }
  assert.equal(spells.size, 16)
})

test('Night Market, Wail, tier gates, all production lines and research', () => {
  const g = fresh()
  g.gold = g.wood = 50000
  const keep = own(g, 'keep')
  assert.equal(g.buildingReq('sanctum'), 'tier2')
  assert.equal(g.recruitReq('tank'), 'tier3')
  for (const to of ['keep2', 'keep3']) {
    assert.equal(g.issue({ type: 'upgradeBuilding', to, id: keep.id }), '')
    run(g, 510)
  }
  for (let i = 0; i < 10; i++) g.spawn('farm', 0, 120, 80 + i * 60)
  const hero = g.spawnHeroEntity('winter', 460, 500)
  const shops = {}
  for (const [i, k] of ['vault', 'barracks', 'sanctum', 'workshop', 'aviary', 'blacksmith', 'mill'].entries())
    shops[k] = g.spawn(k, 0, 110 + i * 80, 580)
  assert.equal(g.buildingReq('aviary'), '')
  assert.equal(g.issue({ type: 'buyItem', shopId: shops.vault.id, heroId: hero.id, item: 'soul_jar' }), '')
  assert.equal(g.issue({ type: 'useItem', heroId: hero.id, slot: 0 }), '')
  assert.equal(g.souls[0], 3)
  const banshee = g.spawn('sorceress', 0, 450, 450)
  const target = g.spawn('guard', 1, 465, 450)
  assert.equal(use(g, banshee, 'wail'), '')
  assert.equal(target.hp, stats.guard[0] - 45)
  assert.equal(g.souls[0], 2)
  assert.ok(target.stunTimer > 0)
  g.damage(target, 900)
  g.nextRaid = Infinity
  for (const [upgrade, k] of Object.entries(tombUpgrades)) {
    assert.ok(tombTech[upgrade])
    assert.equal(g.issue({ type: 'startUpgrade', id: shops[k].id, upgrade }), '', upgrade)
    run(g, 450)
    assert.equal(g.upgrades[upgrade], 1, upgrade)
  }
  for (const [k, types] of Object.entries({
    barracks: ['guard', 'archer', 'knight', 'ballista'],
    workshop: ['copter', 'mortar', 'tank'],
    sanctum: ['priest', 'sorceress', 'breaker'],
    aviary: ['gryphon', 'dragonhawk'],
  })) {
    for (const kind of types) assert.equal(g.issue({ type: 'train', kind, id: shops[k].id }), '', kind)
  }
  run(g, 900)
  for (const k of shades.slice(4, 17)) {
    assert.ok(tombNames[k])
    assert.ok(own(g, k)?.undead, k)
  }
})

test('Army and AI swap sides, use soul reserves and keep rival hero deaths separate', () => {
  for (const g of [fresh(), new Game()]) {
    g.raids = 1
    g.enemyGold = 300
    g.souls[1] = 2
    g.raid()
    const rival = g.units.find((u) => u.team === 1 && u.kind === 'hero')
    assert.equal(rival.undead, !g.undead)
    assert.equal(g.souls[1], g.undead ? 2 : 0)
    g.damage(rival, 9999)
    assert.equal(g.heroRecords.size, 0)
    assert.equal(g.heroDead, false)
    g.damage(own(g, 'keep'), 9999)
    assert.equal(g.result, 'loss')
  }
})

test('A five-worker Night Court opening wins across the river and replays to the same result', () => {
  const g = fresh(2)
  const workers = g.units.filter((u) => !u.team && u.kind === 'worker')
  const gather = (i, k) => {
    const v = g.units.find((u) => u.kind === k)
    return g.issue({
      type: 'order',
      order: 'gather',
      ids: [workers[i].id],
      p: { x: v.x, y: v.y },
      target: v.id,
    })
  }
  const build = (i, kind, x, y) =>
    assert.equal(g.issue({ type: 'place', kind, id: workers[i].id, p: { x, y } }), '')
  gather(0, 'mine')
  gather(1, 'mine')
  gather(2, 'grove')
  build(3, 'altar', 510, 530)
  build(4, 'barracks', 488, 362)
  for (let t = 0; t < 6000 && !g.result; t++) {
    if (t === 180) gather(4, 'mine')
    if (t === 200) build(3, 'farm', 275, 595)
    if (t === 420) build(3, 'farm', 423, 580)
    if (t === 660) gather(3, 'mine')
    if (t === 420) assert.equal(g.issue({ type: 'train', kind: 'hero', id: own(g, 'altar').id }), '')
    if (t >= 450 && t % 50 === 0 && !own(g, 'barracks').queue.length)
      g.issue({ type: 'train', kind: g.army.length % 3 ? 'guard' : 'archer', id: own(g, 'barracks').id })
    if (t >= 2550 && t % 400 === 150) {
      if (g.hero) {
        if (g.hero.points) g.issue({ type: 'learnSkill', heroId: g.hero.id, slot: 0 })
        cast(g, 0)
      }
      if (g.souls[0] >= 2) use(g, own(g, 'keep'), 'raise')
      g.issue({ type: 'order', order: 'march', ids: g.army.map((u) => u.id), p: { x: 1218, y: 444 } })
    }
    g.step()
  }
  assert.equal(g.result, 'win')
  const copy = restore(g.history)
  assert.equal(copy.result, 'win')
  assert.deepEqual(copy.units, g.units)
})

test('Lord slots include fallen heroes and refund the second queued summon', () => {
  const g = fresh()
  const altar = g.spawn('altar', 0, 500, 540)
  const hall = own(g, 'keep')
  hall.tier = 2
  g.spawn('farm', 0, 270, 590)
  const summon = (heroClass) => g.issue({ type: 'summonHero', heroClass, id: altar.id })
  assert.equal(summon('winter'), '')
  assert.equal(summon('harrier'), '')
  assert.equal(g.gold, 75)
  assert.equal(g.issue({ type: 'cancel', id: altar.id }), '')
  assert.equal(g.gold, 500)
  assert.equal(g.wood, 150)
  run(g, 210)
  g.damage(g.hero, 2000)
  assert.equal(summon('sexton'), '')
  assert.equal(summon('regent'), 'tech')
  assert.equal(g.heroCountAll(), 2)
})

test('Undead siege and air abilities respect cooldowns and range, and Watchstones upgrade', () => {
  const g = fresh()
  g.gold = g.wood = 2000
  g.spawn('workshop', 0, 500, 540)
  const towers = ['tower', 'cannon_tower', 'arcane_tower'].map((to, i) => {
    const tower = g.spawn('scout_tower', 0, 120 + 75 * i, 480)
    assert.equal(g.issue({ type: 'upgradeBuilding', id: tower.id, to }), '')
    return tower
  })
  run(g, 210)
  assert.deepEqual(
    towers.map((u) => u.kind),
    ['tower', 'cannon_tower', 'arcane_tower'],
  )
  const mortar = g.spawn('mortar', 0, 470, 485)
  const raven = g.spawn('dragonhawk', 0, 480, 485)
  const target = g.spawn('guard', 1, 590, 485)
  const fire = (u, ability, x) =>
    g.issue({ type: 'unitAbility', ids: [u.id], ability, p: { x, y: 485 }, target: target.id })
  for (const [caster, ability] of [
    [raven, 'cloud'],
    [mortar, 'flare'],
  ]) {
    assert.equal(fire(caster, ability, 1250), 'range')
    assert.equal(fire(caster, ability, 590), '')
    assert.equal(fire(caster, ability, 590), 'cooldown')
  }
  assert.equal(fire(raven, 'shackles', 590), '')
  assert.ok(target.stunTimer > 0)
  assert.equal(g.issue({ type: 'research' }), 'invalid')
})

test('Night Court rallied to Gold Mine sends new Gravetenders straight to channel gold', () => {
  const g = fresh()
  const courtHall = own(g, 'keep')
  const mine = g.units.find((u) => u.kind === 'mine')
  assert.equal(
    g.issue({ type: 'rally', id: courtHall.id, p: { x: mine.x, y: mine.y }, target: mine.id }),
    '',
  )
  assert.equal(g.issue({ type: 'train', id: courtHall.id, kind: 'worker' }), '')
  run(g, 110)
  const gt = g.units.find(
    (u) => u.team === 0 && u.kind === 'worker' && u.order === 'gather' && u.target === mine.id,
  )
  assert.ok(gt, 'expected new Gravetender to automatically gather/channel gold at the rallied mine')
})
