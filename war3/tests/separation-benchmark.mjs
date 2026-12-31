import { Separation } from '../src/simulation/separation.ts'
import { reference } from './separation-reference.mjs'
import { scene } from './separation.mjs'
function time(count, dense, step) {
  const { units, nav } = scene(count, dense)
  const rounds = Math.ceil(15000 / count)
  for (let i = 0; i < 25; i++) step(units, nav)
  const samples = []
  for (let j = 0; j < 7; j++) {
    const start = performance.now()
    for (let i = 0; i < rounds; i++) step(units, nav)
    samples.push(((performance.now() - start) * 1000) / rounds)
  }
  return samples.sort((a, b) => a - b)[3]
}
for (const count of [24, 96, 256]) {
  for (const dense of [false, true]) {
    const solver = new Separation()
    const old = time(count, dense, reference)
    const current = time(count, dense, solver.resolve.bind(solver))
    console.log(
      count,
      dense ? 'clustered' : 'spread',
      old.toFixed(2),
      '→',
      current.toFixed(2),
      'µs per tick',
      (old / current).toFixed(2) + '×',
    )
  }
}
