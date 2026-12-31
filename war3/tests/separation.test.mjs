import test from 'node:test'
import assert from 'node:assert/strict'
import { Separation } from '../src/simulation/separation.ts'
import { reference } from './separation-reference.mjs'
import { scene } from './separation.mjs'
test('Spatial separation matches all pairs exactly through overlaps, obstacles and buffer reuse', () => {
  const solver = new Separation()
  for (const count of [10, 48, 95, 280, 70, 3]) {
    for (const dense of [true, false]) {
      const { units, nav } = scene(count, dense)
      const copy = structuredClone(units)
      for (let i = 0; i < 15; i++) {
        reference(copy, nav)
        solver.resolve(units, nav)
        assert.deepEqual(
          units.map((u) => [u.x, u.y]),
          copy.map((u) => [u.x, u.y]),
        )
      }
    }
  }
})
