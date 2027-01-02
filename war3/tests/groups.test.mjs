import test from 'node:test'
import assert from 'node:assert/strict'
import { Game } from '../src/game.ts'
import { addMembers, nextSubgroup, restoreGroups, sortSelection } from '../src/ui/selection.ts'

test('group additions keep old members, skip duplicates and respect the 12-unit cap', () => {
  const g = new Game()
  const ids = Array.from({ length: 13 }, () => g.spawn('guard', 0, 420, 435).id)
  const hero = g.spawnHeroEntity('paladin', 480, 460)
  const { members, error } = addMembers(g, ids.slice(0, 10), [ids[9], ids[10], ids[11], hero.id])
  assert.equal(error, 'full')
  assert.deepEqual(members, [hero.id, ...ids.slice(0, 11)])
  assert.deepEqual(addMembers(g, members, [ids[12]]).members, members)
  assert.deepEqual(addMembers(g, members, [hero.id]), { members, error: '' })
})

test('saved groups remove dead or hostile members and incompatible buildings', () => {
  const g = new Game()
  const a = g.spawn('barracks', 0, 420, 435)
  const b = g.spawn('barracks', 0, 520, 435)
  const c = g.spawn('keep', 0, 580, 420)
  const dead = g.spawn('worker', 0, 430, 425)
  const enemy = g.spawn('guard', 1, 430, 425)
  dead.hp = 0
  assert.deepEqual(addMembers(g, [a.id], [b.id]).members, [a.id, b.id])
  assert.equal(addMembers(g, [a.id], [c.id]).error, 'type')
  assert.deepEqual(restoreGroups(g, { 0: [dead.id, a.id, enemy.id, c.id, b.id], 2: [dead.id], x: [c.id] }), {
    0: [a.id, b.id],
  })
  assert.deepEqual(restoreGroups(g, undefined), {})
})

test('like units stay together, and Shift+Tab reverses Tab even with multiple heroes', () => {
  const g = new Game()
  const [a, b, c] = ['guard', 'archer', 'guard'].map((kind) => g.spawn(kind, 0, 420, 435).id)
  const h1 = g.spawnHeroEntity('paladin', 480, 460).id
  const h2 = g.spawnHeroEntity('archmage', 520, 460).id
  const ids = sortSelection(g, [a, b, h1, c, h2])
  assert.deepEqual(ids, [h1, h2, a, c, b])
  assert.deepEqual(nextSubgroup(g, ids, true), [b, h1, h2, a, c])
  assert.deepEqual(nextSubgroup(g, nextSubgroup(g, ids), true), ids)
})
