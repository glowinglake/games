import test from 'node:test'
import assert from 'node:assert/strict'
import { Game } from '../src/game.ts'
import { nextSubgroup, sortSelection } from '../src/ui/selection.ts'
import { parseRecord, restoreGame, Playback } from '../src/simulation/replay.ts'

test('Tab visits every subgroup, including two different heroes, before wrapping', () => {
  const g = new Game()
  const ids = ['guard', 'archer', 'guard', 'knight'].map((k) => g.spawn(k, 0, 480, 450).id)
  const a = g.spawnHeroEntity('paladin', 400, 520)
  const b = g.spawnHeroEntity('archmage', 420, 520)
  let selection = sortSelection(g, [...ids, a.id, b.id, a.id, -1])
  for (const id of [a.id, b.id, ids[0], ids[1], ids[3], a.id]) {
    assert.equal(selection[0], id)
    selection = nextSubgroup(g, selection)
    assert.equal(selection.length, 6)
  }
})

test('Rejected spell commands preserve mana, cooldown and recorded simulation state', () => {
  for (const [id, slot] of [
    ['mountain_king', 0],
    ['paladin', 0],
    ['blood_mage', 1],
    ['blood_mage', 2],
  ]) {
    const g = new Game()
    const hero = g.spawnHeroEntity(id, 500, 450)
    hero.skillRanks[slot] = 1
    const before = structuredClone(g.units)
    assert.equal(g.issue({ type: 'heroSpell', heroId: hero.id, slot, p: { x: 505, y: 455 } }), 'invalid')
    assert.deepEqual(g.units, before)
    assert.equal(g.history.commands.length, 0)
  }
})

test('Cancel refunds the paid price even when the first hero is still training', () => {
  for (const faction of ['human', 'undead']) {
    const g = new Game(0, false, faction)
    g.units[0].tier = 2
    g.spawn('farm', 0, 300, 550)
    const a = g.spawn('altar', 0, 510, 530)
    const heroes = g.undead ? ['winter', 'regent'] : ['paladin', 'archmage']
    for (const heroClass of heroes) assert.equal(g.issue({ type: 'summonHero', id: a.id, heroClass }), '')
    assert.equal(g.issue({ type: 'cancel', id: a.id, index: 1 }), '')
    assert.deepEqual([g.gold, g.wood], [500, 150])
    assert.equal(g.issue({ type: 'cancel', id: a.id, index: 0 }), '')
    assert.deepEqual([g.gold, g.wood], [500, 150])
  }
})

test('Save and replay reject mismatched rulesets and report the exact rejected order', () => {
  const g = new Game()
  const read = (data) => parseRecord(JSON.stringify(data))
  assert.throws(() => read({ ...g.history, version: undefined }), /version/i)
  assert.throws(() => read({ ...g.history, version: 9999 }), /version/i)
  assert.throws(() => parseRecord('invalid'))
  assert.throws(() => read({ ...g.history, length: -1 }))
  const bad = read({
    ...g.history,
    commands: [{ tick: 0, action: { type: 'train', kind: 'hero', id: 999 } }],
  })
  assert.throws(() => restoreGame(bad), /tick 0/)
  assert.throws(() => new Playback(bad).apply(g), /tick 0/)
  const worker = g.units.find((u) => !u.team && u.kind === 'worker')
  assert.equal(g.issue({ type: 'place', kind: 'altar', id: worker.id, p: { x: 510, y: 530 } }), '')
  for (let i = 0; i < 400; i++) g.step()
  assert.equal(g.issue({ type: 'train', kind: 'hero', id: g.units.find((v) => v.kind === 'altar').id }), '')
  const copy = restoreGame(read(g.history))
  assert.deepEqual(copy.units, g.units)
  assert.deepEqual(copy.history, g.history)
})

test('Faction identities and combat traits follow the unit, including rival units', () => {
  for (const faction of ['human', 'undead']) {
    const g = new Game(0, false, faction)
    const team = g.undead ? 0 : 1
    const titan = g.spawn('phoenix', team, 480, 450)
    const phoenix = g.spawn('phoenix', 1 - team, 500, 450)
    const drake = g.spawn('gryphon', team, 470, 450)
    const gryphon = g.spawn('gryphon', 1 - team, 520, 450)
    assert.deepEqual(
      [titan.unitId, titan.max, g.power(titan), g.reach(titan), titan.flying],
      ['bone_titan', 820, 48, 30, false],
    )
    assert.equal(g.canAttack(titan, phoenix), false)
    assert.deepEqual(
      [phoenix.unitId, phoenix.flying, drake.unitId, gryphon.unitId],
      ['phoenix', true, 'bone_drake', 'gryphon'],
    )
    const worker = g.units.find((u) => u.team === 0 && u.kind === 'worker')
    const cast = (ability) => g.issue({ type: 'unitAbility', ids: [worker.id], ability })
    for (const manual of [true, false]) {
      assert.equal(cast('call_to_arms'), '')
      assert.equal(worker.unitId, g.undead ? 'reaper' : 'militia')
      if (manual) assert.equal(cast('back_to_work'), '')
      else {
        worker.timedLife = 0.01
        g.step()
      }
      assert.equal(worker.unitId, g.undead ? 'gravetender' : 'worker')
    }
  }
})

test('Unit abilities enforce caster, range and costs before recording a command', () => {
  const g = new Game(0, false, 'undead')
  const banshee = g.spawn('sorceress', 0, 450, 450)
  const mortar = g.spawn('mortar', 0, 460, 450)
  const flare = { type: 'unitAbility', ids: [banshee.id], ability: 'flare', p: { x: 1200, y: 450 } }
  assert.equal(g.issue(flare), 'invalid')
  assert.equal(g.issue({ ...flare, ids: [mortar.id] }), 'range')
  const wail = { type: 'unitAbility', ids: [banshee.id], ability: 'wail' }
  g.souls[0] = 0
  assert.equal(g.issue(wail), 'souls')
  assert.deepEqual(
    [banshee.mana, banshee.skillCds[0], mortar.skillCds[0], g.history.commands.length],
    [200, 0, 0, 0],
  )
  g.souls[0] = 2
  assert.equal(g.issue(wail), '')
  assert.equal(g.issue(wail), 'cooldown')
  assert.deepEqual(
    [banshee.mana, banshee.skillCds[0], g.souls[0], g.history.commands.length],
    [140, 14, 1, 1],
  )
})

test('Recorded orders and restored histories are independent of mutable caller data', () => {
  const g = new Game()
  const worker = g.units.find((u) => !u.team && u.kind === 'worker')
  const action = { type: 'order', order: 'walk', ids: [worker.id], p: { x: 440, y: 435 } }
  const issued = structuredClone(action)
  assert.equal(g.issue(action), '')
  action.p.x = 1200
  action.ids.length = 0
  assert.deepEqual(g.history.commands[0].action, issued)
  const restored = restoreGame(g.history)
  restored.step()
  assert.equal(g.history.length, 0)
  assert.equal(restored.history.length, 1)
})

test('Empty squads and invalid worker orders never enter either faction’s history', () => {
  for (const faction of ['human', 'undead']) {
    const g = new Game(0, false, faction)
    const worker = g.units.find((u) => !u.team && u.kind === 'worker')
    const keep = g.units.find((u) => !u.team && u.kind === 'keep')
    const p = { x: keep.x, y: keep.y }
    assert.equal(g.issue({ type: 'order', order: 'walk', ids: [keep.id], p }), 'invalid')
    assert.equal(g.issue({ type: 'order', order: 'gather', ids: [worker.id], p, target: keep.id }), 'invalid')
    assert.equal(g.history.commands.length, 0)
    assert.equal(worker.order, 'idle')
  }
})
