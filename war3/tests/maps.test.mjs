import assert from 'node:assert/strict'
import { test } from 'node:test'
import { MAP_IDS, MAPS, getMap } from '../src/maps.ts'
import { H, Navigation, W, distance, land, river } from '../src/navigation.ts'

// Full grid BFS reachability from `start` over Navigation's 10-unit cells.
function reachableSet(nav, start) {
  const cols = Math.ceil(nav.w / 10)
  const rows = Math.ceil(nav.h / 10)
  const size = cols * rows
  const idx = (p) =>
    Math.max(0, Math.min(rows - 1, Math.floor(p.y / 10))) * cols +
    Math.max(0, Math.min(cols - 1, Math.floor(p.x / 10)))
  const s = idx(nav.nearest(start))
  const seen = new Uint8Array(size)
  const queue = new Uint32Array(size)
  let head = 0
  let tail = 1
  seen[s] = 1
  queue[0] = s
  const dirs = [
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1],
  ]
  while (head < tail) {
    const i = queue[head++]
    const x = i % cols
    const y = (i - x) / cols
    for (const [dx, dy] of dirs) {
      const nx = x + dx
      const ny = y + dy
      if (nx < 0 || nx >= cols || ny < 0 || ny >= rows) continue
      const j = ny * cols + nx
      if (!seen[j] && nav.grid[j]) {
        seen[j] = 1
        queue[tail++] = j
      }
    }
  }
  return {
    count: tail,
    has(p) {
      return seen[idx(nav.nearest(p))] === 1
    },
    hasExact(p) {
      return seen[idx(p)] === 1
    },
  }
}

test('MAP_IDS, MAPS, and getMap expose all 5 maps with exact WC3 dimensions', () => {
  assert.deepEqual(MAP_IDS, [
    'valley',
    'lost_temple',
    'turtle_rock',
    'echo_isles',
    'twisted_meadows',
  ])
  assert.equal(getMap(), MAPS.valley)
  assert.equal(getMap('nonexistent'), MAPS.valley)
  for (const id of MAP_IDS) assert.equal(getMap(id).id, id)

  const expected = {
    valley: { w: 1536, h: 1024, wc3Size: '3:2', players: '2P', theme: 'valley', sandShore: false },
    lost_temple: { w: 1920, h: 1920, wc3Size: '128×128', players: '4P', theme: 'ruins', sandShore: false },
    turtle_rock: { w: 1920, h: 1920, wc3Size: '128×128', players: '4P', theme: 'summer', sandShore: true },
    echo_isles: { w: 1440, h: 1440, wc3Size: '96×96', players: '2P', theme: 'coastal', sandShore: true },
    twisted_meadows: { w: 1920, h: 1920, wc3Size: '128×128', players: '4P', theme: 'meadow', sandShore: false },
  }
  for (const [id, spec] of Object.entries(expected)) {
    const m = MAPS[id]
    assert.equal(m.w, spec.w, id)
    assert.equal(m.h, spec.h, id)
    assert.equal(m.wc3Size, spec.wc3Size, id)
    assert.equal(m.players, spec.players, id)
    assert.equal(m.theme, spec.theme, id)
    assert.equal(m.sandShore, spec.sandShore, id)
    if (spec.wc3Size === '96×96') assert.equal(m.w, 96 * 15)
    if (spec.wc3Size === '128×128') assert.equal(m.w, 128 * 15)
  }
})

test('valley maintains 100% parity with legacy navigation and economy', () => {
  const v = MAPS.valley
  assert.equal(v.w, W)
  assert.equal(v.h, H)
  assert.deepEqual(v.playerBase, { x: 361, y: 424 })
  assert.deepEqual(v.rivalBase, { x: 1218, y: 444 })
  assert.deepEqual(v.mines, [
    { x: 145, y: 313 },
    { x: 492, y: 778 },
    { x: 985, y: 295 },
  ])
  assert.deepEqual(v.groves, [
    { x: 189, y: 568 },
    { x: 547, y: 210 },
    { x: 1050, y: 774 },
  ])
  assert.deepEqual(v.camps, [
    { x: 310, y: 212, tier: 'orange' },
    { x: 404, y: 721, tier: 'orange' },
  ])

  for (let y = 0; y <= H; y += 16) {
    for (let x = 0; x <= W; x += 16) {
      const p = { x, y }
      assert.equal(v.land(p), land(p), `land mismatch at (${x},${y})`)
      const [west, east] = river(y)
      const inRiver = x > west && x < east
      if (inRiver) assert.ok(v.waterDepth(p) > 0, `expected water at (${x},${y})`)
      if (x < west || x > east) assert.ok(v.waterDepth(p) < 0, `expected dry land at (${x},${y})`)
    }
  }
  const legacyNav = new Navigation()
  assert.equal(legacyNav.w, W)
  assert.equal(legacyNav.h, H)
  assert.equal(legacyNav.map.id, 'valley')
  // Deterministic replay route check
  assert.deepEqual(legacyNav.route({ x: 420, y: 442 }, { x: 1134, y: 377 }, 7), [
    { x: 665, y: 285 },
    { x: 1055, y: 295 },
    { x: 1135, y: 375 },
  ])
  // Exact bridge build exclusion check
  assert.equal(v.canBuild({ x: 746, y: 277 }, 20), false)
  assert.equal(v.canBuild({ x: 746, y: 697 }, 20), false)
  assert.equal(v.canBuild({ x: 746, y: 245 }, 16), false)
  assert.equal(v.canBuild({ x: 95, y: 424 }, 10), false)
  assert.equal(v.canBuild({ x: 1441, y: 424 }, 10), false)
})

test('ground BFS connects bases, mines, groves, camps across all 5 maps', () => {
  const ltIslands = new Set(['230,672', '1690,1248'])
  for (const id of MAP_IDS) {
    const m = MAPS[id]
    const nav = new Navigation(m)
    assert.equal(nav.w, m.w)
    assert.equal(nav.h, m.h)
    const reach = reachableSet(nav, m.playerBase)
    assert.ok(reach.has(m.rivalBase), `${id}: rivalBase must be ground-reachable from playerBase`)
    for (const eb of m.extraBases) {
      assert.ok(reach.has(eb), `${id}: extraBase (${eb.x},${eb.y}) must be ground-reachable`)
    }
    for (const mine of m.mines) {
      const key = `${mine.x},${mine.y}`
      if (id === 'lost_temple' && ltIslands.has(key)) {
        assert.equal(
          reach.hasExact(mine),
          false,
          `lost_temple island mine (${key}) must NOT be ground-reachable`,
        )
        assert.equal(m.land(mine), true, `lost_temple island mine (${key}) must be dry land`)
      } else {
        assert.ok(
          reach.has(mine),
          `${id}: mine (${mine.x},${mine.y}) must be ground-reachable from playerBase`,
        )
      }
    }
    for (const grove of m.groves) {
      assert.ok(
        reach.has(grove),
        `${id}: grove (${grove.x},${grove.y}) must be ground-reachable from playerBase`,
      )
    }
    for (const camp of m.camps) {
      assert.ok(
        reach.has(camp),
        `${id}: camp (${camp.x},${camp.y}) must be ground-reachable from playerBase`,
      )
    }
    // Verify Navigation.route() actually reaches rivalBase cleanly without Int16 overflow.
    const route = nav.route(m.playerBase, m.rivalBase, 40)
    assert.ok(route.length > 0, `${id}: route to rivalBase must be non-empty`)
    const end = route[route.length - 1]
    assert.ok(
      distance(end, m.rivalBase) <= 65,
      `${id}: route end (${end.x},${end.y}) too far from rivalBase (${m.rivalBase.x},${m.rivalBase.y})`,
    )
  }
})

test('lost_temple has elevated plateaus, steep cliffs, walkable ramps, and isolated islands', () => {
  const lt = MAPS.lost_temple
  assert.equal(lt.mines.length, 10)
  assert.equal(lt.camps.length, 6)
  // Corner plateaus sit at +20 relative to flat lowland
  const lowH = lt.elevation({ x: 960, y: 400 })
  for (const base of [lt.playerBase, lt.rivalBase, ...lt.extraBases]) {
    const h = lt.elevation(base)
    assert.ok(h - lowH > 16, `plateau at (${base.x},${base.y}) should be ~+20 elevated (got ${h - lowH})`)
    assert.equal(lt.isCliffBlocked(base), false)
  }
  // Steep cliff wall edges are blocked
  assert.equal(lt.isCliffBlocked({ x: 485, y: 150 }), true)
  assert.equal(lt.land({ x: 485, y: 150 }), false)
  assert.equal(lt.isCliffBlocked({ x: 1435, y: 150 }), true)
  // Each ramp is unblocked and walkable
  const rampPoints = [
    { x: 485, y: 315 }, // NW ramp
    { x: 1605, y: 485 }, // NE ramp
    { x: 1435, y: 1605 }, // SE ramp
    { x: 315, y: 1435 }, // SW ramp
  ]
  for (const rp of rampPoints) {
    assert.equal(lt.isCliffBlocked(rp), false, `ramp (${rp.x},${rp.y}) must not be cliff-blocked`)
    assert.equal(lt.land(rp), true, `ramp (${rp.x},${rp.y}) must be walkable`)
  }
  // Both island mines are surrounded by a full water ring
  for (const isl of [
    { x: 230, y: 672 },
    { x: 1690, y: 1248 },
  ]) {
    assert.ok(lt.waterDepth(isl) < 0)
    for (let i = 0; i < 16; i++) {
      const a = (i * Math.PI) / 8
      const ring = { x: isl.x + Math.cos(a) * 128, y: isl.y + Math.sin(a) * 128 }
      assert.ok(lt.waterDepth(ring) > 0, `expected moat around island (${isl.x},${isl.y}) at angle ${a}`)
      assert.equal(lt.land(ring), false)
    }
  }
})

test('bridges are walkable and unbuildable on all 5 maps', () => {
  for (const id of MAP_IDS) {
    const m = MAPS[id]
    assert.ok(m.bridges.length >= 2, `${id}: expected bridges`)
    for (const b of m.bridges) {
      const center = { x: b.cx, y: b.cy }
      assert.equal(m.isBridge(center), true, `${id}: bridge center must satisfy isBridge`)
      assert.equal(m.land(center), true, `${id}: bridge center must be walkable`)
      assert.equal(m.canBuild(center, 18), false, `${id}: bridge center must be unbuildable`)
      // Sample along the span
      for (const t of [-0.3, 0, 0.3]) {
        const pt =
          b.orientation === 'h'
            ? { x: b.cx + b.length * t, y: b.cy }
            : { x: b.cx, y: b.cy + b.length * t }
        assert.equal(m.isBridge(pt), true, `${id}: bridge deck point must satisfy isBridge`)
        assert.equal(m.land(pt), true, `${id}: bridge deck point must be walkable`)
        assert.equal(m.canBuild(pt, 16), false, `${id}: bridge deck point must be unbuildable`)
      }
    }
  }
})

test('bases are flat and buildable (with worker spawn offsets) and entities have clean spacing', () => {
  const workerOffsets = [
    [-73, -36],
    [-83, 4],
    [-66, 46],
    [-23, 74],
    [34, 74],
  ]
  for (const id of MAP_IDS) {
    const m = MAPS[id]
    const allBases = [m.playerBase, m.rivalBase, ...m.extraBases]
    for (const b of allBases) {
      assert.equal(m.land(b), true, `${id}: base (${b.x},${b.y}) must be walkable`)
      assert.equal(m.canBuild(b, 30), true, `${id}: base (${b.x},${b.y}) must be buildable`)
      for (const [ox, oy] of workerOffsets) {
        const wp = { x: b.x + ox, y: b.y + oy }
        assert.equal(m.land(wp), true, `${id}: worker offset (${wp.x},${wp.y}) near base must be land`)
      }
    }
    // Check clean spacing between all bases, mines, groves, and camps
    const nodes = [
      ...allBases.map((p) => ({ kind: 'base', ...p })),
      ...m.mines.map((p) => ({ kind: 'mine', ...p })),
      ...m.groves.map((p) => ({ kind: 'grove', ...p })),
      ...m.camps.map((p) => ({ kind: 'camp', ...p })),
    ]
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const d = distance(nodes[i], nodes[j])
        assert.ok(
          d >= 85,
          `${id}: overlap between ${nodes[i].kind}(${nodes[i].x},${nodes[i].y}) and ${nodes[j].kind}(${nodes[j].x},${nodes[j].y}) (d=${d.toFixed(1)})`,
        )
      }
    }
    // forestDensity bounds and zero on bases / water / bridges
    assert.equal(m.forestDensity(m.playerBase), 0)
    assert.equal(m.forestDensity(m.rivalBase), 0)
    for (const b of m.bridges) assert.equal(m.forestDensity({ x: b.cx, y: b.cy }), 0)
    for (let y = 0; y < m.h; y += 96) {
      for (let x = 0; x < m.w; x += 96) {
        const fd = m.forestDensity({ x, y })
        assert.ok(fd >= 0 && fd <= 1, `${id}: forestDensity out of [0,1] at (${x},${y}): ${fd}`)
      }
    }
  }
})

test('map counts match spec for all 4 new maps', () => {
  assert.equal(MAPS.turtle_rock.mines.length, 8)
  assert.equal(MAPS.turtle_rock.camps.length, 8)
  assert.equal(MAPS.turtle_rock.bridges.length, 4)
  assert.equal(MAPS.turtle_rock.landmarks[0].kind, 'turtle_rock')

  assert.equal(MAPS.echo_isles.mines.length, 6)
  assert.equal(MAPS.echo_isles.camps.length, 6)
  assert.equal(MAPS.echo_isles.bridges.length, 2)
  assert.equal(MAPS.echo_isles.landmarks[0].kind, 'merchant')

  assert.equal(MAPS.twisted_meadows.mines.length, 8)
  assert.equal(MAPS.twisted_meadows.camps.length, 8)
  assert.equal(MAPS.twisted_meadows.bridges.length, 4)
  assert.equal(MAPS.twisted_meadows.landmarks[0].kind, 'tavern')

  assert.equal(MAPS.lost_temple.landmarks[0].kind, 'temple')
  assert.equal(MAPS.lost_temple.bridges.length, 4)
})
