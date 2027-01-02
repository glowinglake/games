import { test } from 'node:test'
import assert from 'node:assert/strict'
import { placeHealthBar } from '../src/scene/overlays.ts'

test('overlapping workers above the viewport cannot trap the frame in layout', () => {
  // Projected coordinates from a camera pan in Chrome at 1440 x 900.
  const bars = []
  const width = 33.728106162615724
  const a = placeHealthBar(bars, { x: 452.01613448925247, y: -61.708193628500915 }, width, 7)
  const b = placeHealthBar(bars, { x: 467.44816811617585, y: a.y + 1 }, width, 7)
  assert.equal(b.y, a.y - 7 - 2)
  assert.ok(b.y + 7 + 2 > a.y, 'fixture must reproduce the rounding error in the old collision test')
  assert.equal(bars.length, 2)
})

test('a mixed crowd stacks upward across earlier rows and leaves distant bars alone', () => {
  const bars = []
  const add = (x, y, h) => placeHealthBar(bars, { x, y }, 36, h).y
  assert.equal(add(40, 81, 13), 81)
  assert.equal(add(40, 100, 7), 100)
  assert.equal(add(40, 108, 7), 72)
  assert.equal(add(40, 109, 13), 109)
  assert.equal(add(79, 100, 7), 100)
  assert.deepEqual(
    bars.map((b) => b.y),
    [109, 100, 100, 81, 72],
  )
})
