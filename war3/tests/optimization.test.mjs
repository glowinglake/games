import { test } from 'node:test'
import assert from 'node:assert/strict'
import { Navigation } from '../src/navigation.ts'
import { Motion } from '../src/scene/motion.ts'
import { UnitInstances } from '../src/scene/instances.ts'
import * as T from 'three'

test('orders keep independent waypoints and deterministic detours across grid changes', () => {
  const nav = new Navigation()
  const route = nav.route({ x: 420, y: 442 }, { x: 1134, y: 377 }, 7)
  const a = { x: 390, y: 415 },
    b = { x: 500, y: 415 }
  assert.deepEqual(nav.route(a, b, 9), [b])
  nav.block({ x: 445, y: 415 }, 30)
  assert.deepEqual(nav.route(a, b, 9), [
    { x: 435, y: 445 },
    { x: 485, y: 435 },
    { x: 495, y: 415 },
  ])
  assert.deepEqual(route, [
    { x: 665, y: 285 },
    { x: 1055, y: 295 },
    { x: 1135, y: 375 },
  ])
})

test('motion interpolates at render rate and snaps across discontinuities without mutating the unit', () => {
  const unit = { x: 36, y: 40 }
  const motion = new Motion(unit, 0)
  unit.x += 3
  for (let i = 0; i < 3; i++) assert.equal(motion.sample(unit, 1, i / 3).x, 36 + i)
  assert.equal(unit.x, 39)
  // A multi-tick frame should still interpolate the last two ticks.
  motion.observe({ x: 42, y: 40 }, 2)
  assert.equal(motion.sample({ x: 45, y: 40 }, 3, 0.5).x, 43.5)
  assert.equal(motion.sample({ x: 200, y: 40 }, 12, 0.5).x, 200)
})

test('instance groups grow, skip hidden parts, and clear dead units', () => {
  const scene = new T.Scene(),
    batches = new UnitInstances(scene)
  const rig = new T.Group(),
    joint = new T.Group(),
    mesh = new T.Mesh(new T.BoxGeometry(), new T.MeshStandardMaterial())
  joint.add(mesh)
  rig.add(joint)
  batches.begin()
  for (let n = 0; n < 16; n++) {
    rig.position.x = n * 10
    joint.visible = n !== 5
    batches.add(rig)
  }
  batches.finish()
  assert.equal(scene.children.length, 1)
  const batch = scene.children[0]
  assert.equal(batch.count, 15)
  const m = new T.Matrix4()
  batch.getMatrixAt(14, m)
  assert.equal(m.elements[12], 150)
  batches.begin()
  batches.finish()
  assert.equal(batch.visible, false)
  batches.begin()
  rig.position.x = -500
  batches.add(rig)
  batches.finish()
  assert.equal(batch.count, 1)
  assert.equal(batch.boundingSphere.center.x, -500)
})
