import assert from 'node:assert/strict'
import { test } from 'node:test'
import { Game, HERO_DEFS, stats } from '../src/game.ts'
import { championsBySide } from '../src/factions/index.ts'
import { reserveCap, rivals } from '../src/factions/wild/rosters.ts'
import { rosters } from '../src/factions/roster.ts'
import { producer } from '../src/factions/roles.ts'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'
import { atlases } from '../src/scene/portraitArt.ts'
import { opening } from './wild-opening.mjs'

const run = (g, n) => {
  for (let i = 0; i < n; i++) g.step()
}
const ability = (g, u, ability, p) => g.issue({ type: 'unitAbility', ids: [u.id], ability, p })
const issueSpell = (g, h, slot, p = h) =>
  g.issue({ type: 'heroSpell', heroId: h.id, slot, p: { x: p.x, y: p.y } })

for (const side of ['orc', 'nightelf']) {
  const orc = side === 'orc'
  test(side + ' has unique unit identities, portraits, buildings, heroes and skill icons', () => {
    const g = new Game(0, false, side)
    assert.equal(g.rival, rivals[side])
    assert.ok(g.units.filter((u) => u.team === 1).every((u) => u.faction === g.rival))
    const { portraits, icons } = atlases[side]
    assert.equal(new Set(portraits).size, 20)
    assert.equal(new Set(icons).size, 32)
    for (const k of Object.keys(stats)) {
      if (['hero', 'mine', 'grove'].includes(k)) continue
      const def = rosters[side][k]
      assert.notEqual(def.id, rosters[g.rival][k].id)
      assert.ok((def.mobile ? portraits : icons).includes(k), k)
    }
    for (const id of championsBySide[side]) {
      assert.ok(portraits.includes(id))
      for (const sp of HERO_DEFS[id].spells) assert.ok(icons.includes(sp.id))
    }
  })
  test(side + ' trains every production role, prevents foreign heroes and retains revival slots', () => {
    const g = new Game(0, false, side)
    g.gold = g.wood = 30000
    g.units[0].tier = 3
    g.upgrades.siegecraft = 1
    const shops = {}
    for (const kind of new Set([...Object.values(producer), 'blacksmith']))
      shops[kind] = kind === 'keep' ? g.units[0] : g.spawn(kind, 0, 300 + Object.keys(shops).length * 75, 630)
    for (let i = 0; i < 10; i++) g.spawn('farm', 0, 90 + i * 60, 855)
    const altar = shops.altar
    for (const other of Object.keys(championsBySide))
      if (other !== side)
        assert.equal(
          g.issue({ type: 'summonHero', heroClass: championsBySide[other][0], id: altar.id }),
          'invalid',
        )
    for (const [kind, building] of Object.entries(producer))
      assert.equal(g.issue({ type: 'train', kind, id: shops[building].id }), '', kind)
    run(g, 1250)
    for (const kind of Object.keys(producer))
      assert.ok(
        g.units.some((u) => !u.team && u.unitId === rosters[side][kind].id),
        kind,
      )
    const h = g.hero
    h.level = 4
    g.damage(h, 9999)
    assert.equal(g.heroCountAll(), 1)
    assert.equal(g.issue({ type: 'summonHero', heroClass: h.heroClass, id: altar.id }), '')
    run(g, 245)
    assert.equal(g.hero.level, 4)
    assert.equal(g.hero.heroClass, h.heroClass)
  })
  test(side + ' has four playable hero kits, rank gates, cooldowns and area casting', () => {
    for (let i = 0; i < 4; i++) {
      const g = new Game(i, false, side)
      const h = g.spawnHeroEntity(g.chosenHero, 440, 470)
      h.points = 8
      const cast = (slot) => issueSpell(g, h, slot)
      const learn = (slot) => g.issue({ type: 'learnSkill', heroId: h.id, slot })
      assert.equal(learn(3), 'level')
      h.level = 6
      for (const slot of [1, 2, 3]) assert.equal(learn(slot), '')
      assert.equal(cast(2), 'invalid')
      for (const slot of [0, 1, 3]) {
        const def = HERO_DEFS[h.heroClass].spells[slot]
        h.mana = h.maxMana
        if (def.range) {
          assert.equal(issueSpell(g, h, slot, { x: 1200, y: 920 }), 'range')
          assert.equal(h.mana, h.maxMana)
        }
        assert.equal(cast(slot), '')
        assert.equal(h.mana, h.maxMana - def.mana)
        assert.equal(cast(slot), 'cooldown')
      }
      run(g, 5)
      if (i === 3 && !orc)
        assert.ok(g.army.some((v) => v.kind === 'phoenix' && !v.flying))
      if (i === 1 && orc)
        assert.ok(g.zones.some((z) => z.kind === 'flame_strike'))
    }
  })
  test(side + ' reserve is capped and cannot pay twice, overspend or use enemy abilities', () => {
    const g = opening(side)
    const hall = g.units[0]
    const cast = () => ability(g, hall, orc ? 'drums' : 'dew')
    const worker = g.units.find((u) => u.team === 0 && u.kind === 'worker')
    assert.ok(g.reserve[0] > 1)
    assert.equal(ability(g, hall, orc ? 'dew' : 'drums'), 'invalid')
    g.reserve[0] = 0
    assert.equal(cast(), 'reserve')
    g.reserve[0] = reserveCap
    run(g, 420)
    assert.equal(g.reserve[0], reserveCap)
    worker.x = hall.x + 70
    worker.y = hall.y
    worker.hp = 10
    assert.equal(cast(), '')
    assert.equal(cast(), 'cooldown')
    assert.equal(g.reserve[0], reserveCap - 2)
    assert.ok(orc ? worker.frenzy > 0 : worker.hp > 10)
  })
  test(side + ' AI fields its own hero and spends its resource', () => {
    const g = new Game(0, false, side)
    g.raids = 1
    g.raid()
    const h = g.units.find((u) => u.team === 1 && u.kind === 'hero')
    assert.equal(h.heroClass, championsBySide[g.rival][0])
    g.spawn(orc ? 'archer' : 'guard', 1, h.x + 12, h.y + 20)
    g.reserve[1] = 4
    g.spawn('guard', 0, h.x + 25, h.y)
    g.tick = 19
    g.step()
    assert.ok(h.skillCds[0] > 0)
    assert.equal(g.reserve[1], orc ? 1 : 2)
  })
  test(side + ' five-worker opening wins across the river and restores exactly', () => {
    const g = opening(side)
    const own = (k) => g.units.find((u) => !u.team && u.kind === k)
    for (let i = g.tick; i < 9000 && !g.result; i++) {
      if (i % 40 === 0 && !own('barracks')?.queue.length && own('barracks'))
        g.issue({ type: 'train', kind: g.army.length % 3 === 1 ? 'guard' : 'archer', id: own('barracks').id })
      if (i >= 2900 && i % 300 === 0) {
        if (g.hero) {
          if (g.hero.points) g.issue({ type: 'learnSkill', heroId: g.hero.id, slot: 0 })
          g.issue({
            type: 'heroSpell',
            slot: 0,
            heroId: g.hero.id,
            p: { x: Math.min(1218, g.hero.x + 100), y: g.hero.y },
          })
        }
        g.issue({ type: 'order', order: 'march', ids: g.army.map((u) => u.id), p: { x: 1218, y: 444 } })
      }
      g.step()
    }

    assert.equal(g.result, 'win')
    const copy = restoreGame(parseRecord(JSON.stringify(g.history)))
    assert.equal(copy.result, 'win')
    assert.deepEqual(copy.units, g.units)
    assert.deepEqual(copy.reserve, g.reserve)
    assert.equal(copy.gold, g.gold)
  })
}

test('Only the correct faction can buy and consume its shop special', () => {
  for (const side of ['orc', 'nightelf']) {
    const g = new Game(0, false, side)
    const h = g.spawnHeroEntity(g.chosenHero, 410, 460)
    const shop = g.spawn('vault', 0, 510, 540)
    const buy = (item) => g.issue({ type: 'buyItem', item, shopId: shop.id, heroId: h.id })
    const orc = side === 'orc'
    assert.equal(buy('soul_jar'), 'invalid')
    assert.equal(buy(orc ? 'dew_vial' : 'war_horn'), 'invalid')
    assert.equal(buy(orc ? 'war_horn' : 'dew_vial'), '')
    h.mana = 0
    assert.equal(g.issue({ type: 'useItem', heroId: h.id, slot: 0 }), '')
    assert.equal(h.items[0], null)
    assert.equal(g.reserve[0], 3)
    assert.equal(orc ? h.frenzy : h.mana, orc ? 5 : 80)
  }
})
test('Orc attacks plunder enemy buildings and Wolf Totem calls temporary Spirit Wolves', () => {
  const g = new Game(0, false, 'orc')
  const u = g.spawn('guard', 0, 415, 455)
  const b = g.spawn('farm', 1, u.x + 40, u.y)
  g.issue({ type: 'order', order: 'attack', ids: [u.id], target: b.id, p: { x: b.x, y: b.y } })
  g.step()
  assert.equal(g.reserve[0], 1)
  assert.equal(g.gold, 502)
  const a = g.spawn('altar', 0, 490, 365)
  g.reserve[0] = 3
  assert.equal(ability(g, a, 'totem'), '')
  assert.equal(g.units.filter((v) => v.unitId === 'spirit_wolf' && !v.flying && v.timedLife === 22).length, 2)
})
test('Night recovery, increased vision and Briar Net range checks', () => {
  const g = new Game(0, false, 'nightelf')
  const a = g.spawn('archer', 0, 480, 460)
  const sight = g.sight(a)
  g.tick = 1999
  a.hp = 50
  g.step()
  assert.equal(a.hp, 53)
  assert.ok(g.sight(a) > sight)
  const foe = g.spawn('guard', 1, a.x + 60, a.y)
  g.reserve[0] = 3
  assert.equal(ability(g, a, 'thorns', { x: 920, y: 390 }), 'range')
  assert.equal(g.reserve[0], 3)
  assert.equal(ability(g, a, 'thorns', foe), '')
  assert.equal(g.reserve[0], 0)
  assert.equal(foe.stunTimer, 1.5)
  assert.equal(foe.hp, foe.max - 36)
})
