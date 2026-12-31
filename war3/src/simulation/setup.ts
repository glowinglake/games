import { camps, isResource } from './entity.ts'
import { type Game } from './game.ts'
export function setup(game: Game, showcase: boolean) {
  game.spawn('keep', 0, 361, 424)
  const mine = game.spawn('mine', 2, 145, 313)
  const grove = game.spawn('grove', 2, 189, 568)
  game.spawn('grove', 2, 547, 210)
  game.spawn('mine', 2, 492, 778)
  game.spawn('grove', 2, 1050, 774)
  game.spawn('mine', 2, 985, 295)
  // Rival base
  game.spawn('keep', 1, 1218, 444)
  game.spawn('barracks', 1, 1170, 578)
  game.spawn('tower', 1, 1071, 410)
  game.spawn('tower', 1, 1294, 563)
  game.spawn('tower', 1, 1332, 418)
  for (const [i, node] of game.units.filter((u) => isResource(u) && u.x > 850).entries()) {
    const worker = game.spawn('worker', 1, 1136 + i * 30, 441)
    game.assign(worker, 'gather', node, node.id)
  }
  for (let i = 0; i < 5; i++) game.spawn(i < 3 ? 'guard' : 'archer', 1, 1105 + i * 33, 488 + (i % 2) * 30)
  // Neutral creep camps
  camps.forEach((camp, i) => {
    for (let j = -1; j <= 1; j++) {
      const monster = game.spawn(j === 0 ? 'archer' : 'guard', 3, camp.x + j * 30, camp.y + Math.abs(j) * 17)
      monster.camp = i
      monster.hp = monster.max = j === 0 ? 135 : 165
    }
  })

  if (showcase) {
    game.spawn('barracks', 0, 488, 362)
    game.spawn('tower', 0, 243, 432)
    game.spawn('farm', 0, 319, 537)
    game.spawn('altar', 0, 455, 530)
    const h = game.spawnHeroEntity(game.chosenHero, 441, 471)
    h.items[0] = { id: 'hp_potion', charges: 1 }
    game.heroSummoned = true
    game.spawn('guard', 0, 481, 449)
    game.spawn('guard', 0, 486, 494)
    game.spawn('archer', 0, 401, 518)
    game.spawn('archer', 0, 375, 499)
    for (const [i, node] of [mine, mine, grove].entries()) {
      const u = game.spawn('worker', 0, 232 + i * 34, 344 + i * 55)
      game.assign(u, 'gather', node, node.id)
      u.work = i * 0.4
    }
  } else {
    // Both sides start with a hall and five idle workers in a playable skirmish.
    const starts: [number, number][] = [
      [288, 388],
      [278, 428],
      [295, 470],
      [338, 498],
      [395, 498],
    ]
    for (const [x, y] of starts) game.spawn('worker', 0, x, y)
  }
}
