import assert from 'node:assert/strict'
import { Game } from '../src/game.ts'

export function opening(side) {
  const game = new Game(side === 'orc' ? 2 : 0, false, side)
  const workers = game.units.filter((u) => u.team === 0 && u.kind === 'worker')
  const own = (k) => game.units.find((u) => !u.team && u.kind === k)
  const issue = (cmd) => assert.equal(game.issue(cmd), '', JSON.stringify(cmd))
  const gather = (i, k) => {
    const node = ownNode(k)
    issue({
      type: 'order',
      order: 'gather',
      ids: [workers[i].id],
      p: { x: node.x, y: node.y },
      target: node.id,
    })
  }
  const ownNode = (k) => game.units.find((u) => u.kind === k)
  const build = (i, kind, x, y) => issue({ type: 'place', kind, id: workers[i].id, p: { x, y } })
  const until = (tick) => {
    while (game.tick < tick && !game.result) game.step()
  }
  gather(0, 'mine')
  gather(1, 'mine')
  gather(2, 'grove')
  build(3, 'altar', 510, 530)
  build(4, 'barracks', 488, 362)
  until(425)
  issue({ type: 'train', kind: 'hero', id: own('altar').id })
  build(4, 'farm', 275, 595)
  gather(3, 'mine')
  until(710)
  build(4, 'farm', 425, 589)
  until(975)
  gather(4, 'mine')
  return game
}
