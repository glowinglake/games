import { Game } from '../src/game.ts'
export function scene(count, dense = false) {
  const g = new Game()
  let seed = 212
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647
  const units = []
  for (let i = 0; i < count; i++) {
    const u = g.spawn(['knight', 'worker', 'archer', 'tank', 'guard', 'gryphon'][i % 6], 0, 500, 500)
    u.x = (dense ? 400 : 80) + rand() * (dense ? 150 : 1200)
    u.y = (dense ? 350 : 160) + rand() * (dense ? 150 : 650)
    u.moving = i % 3 !== 0
    u.order = i % 4 ? 'hold' : 'attack'
    if (i % 17 === 1) Object.assign(u, { x: units[i - 1].x, y: units[i - 1].y })
    units.push(u)
  }
  return { units, nav: g.nav }
}
