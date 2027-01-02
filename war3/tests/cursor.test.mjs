import { test } from 'node:test'
import assert from 'node:assert/strict'
import { LockedFrameBudget } from '../src/scene/frameBudget.ts'
import { moveCursor } from '../src/input/cursor.ts'

test('relative mouse movement stays local and never accumulates overshoot at display seams', () => {
  for (const [w, h] of [
    [2048, 1152],
    [1440, 900],
    [1920, 1080],
    [1024, 600],
  ]) {
    for (const dx of [1, -1])
      for (const dy of [1, -1]) {
        const atCorner = { x: dx > 0 ? w - 1 : 0, y: dy > 0 ? h - 1 : 0 }
        const start = { x: w / 2, y: h / 2 }
        const pushed = moveCursor(start, dx * 50000, dy * 50000, w, h)
        assert.deepEqual(pushed, atCorner)
        assert.deepEqual(moveCursor(pushed, -dx, -dy, w, h), { x: pushed.x - dx, y: pushed.y - dy })
      }
  }
})

test('resizing to a smaller viewport clamps without a second movement', () => {
  assert.deepEqual(moveCursor({ x: 2047, y: 1151 }, 0, 0, 1440, 900), { x: 1439, y: 899 })
  assert.deepEqual(moveCursor({ x: 456.5, y: 104.5 }, 1, -1, 1440, 900), { x: 457.5, y: 103.5 })
})

test('locked frame budget ignores occasional stalls and sheds only excess supersampling', () => {
  const budget = new LockedFrameBudget()
  for (let i = 0; i < 36; i++) budget.observe(i < 3 ? 1 / 30 : 1 / 60, 1.5)
  assert.equal(budget.limit, Infinity)
  for (let i = 0; i < 36; i++) budget.observe(1 / 30, 1.5)
  assert.equal(budget.limit, 1.125)
  for (let i = 0; i < 36; i++) budget.observe(1 / 30, budget.limit)
  assert.equal(budget.limit, 1)
  budget.reset()
  for (let i = 0; i < 36; i++) budget.observe(1 / 30, 1)
  assert.equal(budget.limit, Infinity)
})

test('a stuck or failed GPU fence cannot freeze locked rendering', () => {
  for (const status of ['TIMEOUT_EXPIRED', 'WAIT_FAILED']) {
    const pending = new Set()
    const gl = {
      TIMEOUT_EXPIRED: 1,
      WAIT_FAILED: 2,
      fenceSync() {
        const fence = {}
        pending.add(fence)
        return fence
      },
      clientWaitSync: () => gl[status],
      deleteSync: (fence) => assert.ok(pending.delete(fence)),
    }
    const budget = new LockedFrameBudget(gl)
    for (let i = 0; i < 60; i++) {
      const draw = budget.begin(1 / 60, 1)
      if (i >= 11 || status === 'WAIT_FAILED') assert.ok(draw)
      if (draw) budget.submitted()
    }
    assert.equal(pending.size, 0)
    budget.reset()
    budget.submitted()
    assert.equal(pending.size, 1)
    budget.reset()
  }
})

test('locked rendering bounds pending GPU work without blocking and recovers after a missed frame', () => {
  const pending = new Set()
  const gl = {
    TIMEOUT_EXPIRED: 1,
    SYNC_GPU_COMMANDS_COMPLETE: 2,
    fenceSync(condition, flags) {
      assert.equal(condition, this.SYNC_GPU_COMMANDS_COMPLETE)
      assert.equal(flags, 0)
      const fence = { done: false }
      pending.add(fence)
      return fence
    },
    clientWaitSync(fence, flags, timeout) {
      assert.equal(flags, 0)
      assert.equal(timeout, 0)
      return fence.done ? 0 : this.TIMEOUT_EXPIRED
    },
    deleteSync(fence) {
      assert.ok(pending.delete(fence))
    },
  }
  const budget = new LockedFrameBudget(gl)
  for (let i = 0; i < 2; i++) {
    assert.equal(budget.begin(1 / 60, 1.5), true)
    budget.submitted()
  }
  assert.equal(budget.begin(1 / 60, 1.5), false)
  assert.equal(pending.size, 2)
  pending.values().next().value.done = true
  assert.equal(budget.begin(1 / 60, 1.5), true)
  assert.equal(pending.size, 1)
  budget.reset()
  assert.equal(pending.size, 0)
  // Smooth animation timestamps alone can't detect a perpetually busy GPU.
  for (let i = 0; i < 36; i++) {
    assert.equal(budget.begin(1 / 60, 1.5), true)
    for (const fence of pending) fence.done = true
    budget.submitted()
  }
  assert.equal(budget.limit, 1.125)
  budget.reset()
  assert.equal(pending.size, 0)
})
