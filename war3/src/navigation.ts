import { MAPS, type MapId, type MapSpec } from './maps.ts'

export type Point = { x: number; y: number }
export const W = 1536,
  H = 1024
export const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y)
export const clamp = (n: number, min: number, max: number) => Math.max(min, Math.min(max, n))

// Navigation and the 3D river share these bank control points.
const banks = [
  [0, 625, 915],
  [235, 656, 843],
  [290, 655, 834],
  [417, 715, 875],
  [550, 658, 814],
  [690, 654, 828],
  [780, 689, 853],
  [930, 590, 780],
  [1024, 580, 780],
]
export function land({ x, y }: Point) {
  if (y < 160 || y > 838 || x < 82 || x > 1450) return false
  if (Math.abs(y - 277) < 17 || Math.abs(y - 697) < 17) return true
  const [west, east] = river(y)
  return x < west || x > east
}
export function river(y: number) {
  y = clamp(y, 1, 1024)
  const i = banks.findIndex((b) => b[0] >= y),
    a = banks[i - 1],
    b = banks[i]
  const t = (y - a[0]) / (b[0] - a[0])
  return [a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
}

const cell = 10

interface TerrainCache {
  cols: number
  rows: number
  size: number
  xs: Uint16Array
  ys: Uint16Array
  terrain: Uint8Array
  terrainExits: Uint8Array
  steps: Int32Array
}

// A bit per legal exit, in replay tie-break order. Diagonals require both side cells.
function exits(grid: Uint8Array, cols: number, rows: number, i: number) {
  if (!grid[i]) return 0
  const x = i % cols
  const y = (i - x) / cols
  const e = x < cols - 1 ? grid[i + 1] : 0
  const w = x > 0 ? grid[i - 1] : 0
  const s = y < rows - 1 ? grid[i + cols] : 0
  const n = y > 0 ? grid[i - cols] : 0
  const se = s && e ? grid[i + cols + 1] : 0
  const sw = s && w ? grid[i + cols - 1] : 0
  const ne = n && e ? grid[i - cols + 1] : 0
  const nw = n && w ? grid[i - cols - 1] : 0
  return (
    e |
    (w << 1) |
    (s << 2) |
    (n << 3) |
    (se << 4) |
    (sw << 5) |
    (ne << 6) |
    (nw << 7)
  )
}

const terrainCache = new Map<MapId, TerrainCache>()

function getTerrain(map: MapSpec): TerrainCache {
  const existing = terrainCache.get(map.id)
  if (existing) return existing
  const cols = Math.ceil(map.w / cell)
  const rows = Math.ceil(map.h / cell)
  const size = cols * rows
  const xs = Uint16Array.from({ length: size }, (_, i) => (i % cols) * cell + 5)
  const ys = Uint16Array.from({ length: size }, (_, i) => Math.floor(i / cols) * cell + 5)
  const landFn = map.id === 'valley' ? land : (p: Point) => map.land(p)
  const terrain = Uint8Array.from({ length: size }, (_, i) => Number(landFn({ x: xs[i], y: ys[i] })))
  const terrainExits = Uint8Array.from({ length: size }, (_, i) => exits(terrain, cols, rows, i))
  const steps = new Int32Array([1, -1, cols, -cols, cols + 1, cols - 1, -cols + 1, -cols - 1])
  const entry: TerrainCache = { cols, rows, size, xs, ys, terrain, terrainExits, steps }
  terrainCache.set(map.id, entry)
  return entry
}

export class Navigation {
  readonly map: MapSpec
  readonly w: number
  readonly h: number
  private readonly cols: number
  private readonly rows: number
  private readonly size: number
  private readonly xs: Uint16Array
  private readonly ys: Uint16Array
  private readonly steps: Int32Array
  grid: Uint8Array
  private links: Uint8Array
  private queue: Uint32Array
  private prev: Int32Array

  constructor(map: MapSpec = MAPS.valley) {
    this.map = map
    this.w = map.w
    this.h = map.h
    const base = getTerrain(map)
    this.cols = base.cols
    this.rows = base.rows
    this.size = base.size
    this.xs = base.xs
    this.ys = base.ys
    this.steps = base.steps
    this.grid = base.terrain.slice()
    this.links = base.terrainExits.slice()
    this.queue = new Uint32Array(base.size)
    this.prev = new Int32Array(base.size)
  }

  private point(i: number): Point {
    return { x: this.xs[i], y: this.ys[i] }
  }
  private index(p: Point): number {
    return (
      clamp(Math.floor(p.y / cell), 0, this.rows - 1) * this.cols +
      clamp(Math.floor(p.x / cell), 0, this.cols - 1)
    )
  }

  block(p: Point, r: number) {
    // Only the footprint and its immediate neighbours can change connectivity.
    const { cols, rows, xs, ys } = this
    const d = r + 5
    const left = Math.max(0, Math.floor((p.x - d) / cell)),
      right = Math.min(cols - 1, Math.floor((p.x + d) / cell))
    const top = Math.max(0, Math.floor((p.y - d) / cell)),
      bottom = Math.min(rows - 1, Math.floor((p.y + d) / cell))
    for (let y = top; y <= bottom; y++)
      for (let x = left; x <= right; x++) {
        const i = y * cols + x
        if (Math.hypot(xs[i] - p.x, (ys[i] - p.y) * 1.45) < d) this.grid[i] = 0
      }
    for (let y = Math.max(0, top - 1); y <= Math.min(rows - 1, bottom + 1); y++)
      for (let x = Math.max(0, left - 1); x <= Math.min(cols - 1, right + 1); x++) {
        const i = y * cols + x
        this.links[i] = exits(this.grid, cols, rows, i)
      }
  }
  free(p: Point) {
    return !!this.grid[this.index(p)]
  }
  nearest(p: Point) {
    if (this.free(p)) return { x: p.x, y: p.y }
    const { size, xs, ys } = this
    let best = Infinity,
      result = 0
    for (let i = 0; i < size; i++)
      if (this.grid[i]) {
        const d = (xs[i] - p.x) ** 2 + (ys[i] - p.y) ** 2
        if (d < best) {
          best = d
          result = i
        }
      }
    return this.point(result)
  }
  clear(a: Point, b: Point) {
    const n = Math.ceil(distance(a, b) / 4)
    for (let i = 1; i <= n; i++)
      if (!this.free({ x: a.x + ((b.x - a.x) * i) / n, y: a.y + ((b.y - a.y) * i) / n }))
        return false
    return true
  }
  route(from: Point, to: Point, reach: number) {
    // Stop at the nearest accessible edge of a target, even if its center is blocked.
    if (this.clear(from, to)) return [{ x: to.x, y: to.y }]
    const start = this.index(this.nearest(from))
    const { queue, prev, links, xs, ys, steps } = this
    prev.fill(0)
    let head = 0,
      tail = 1,
      best = start,
      min = Infinity
    queue[0] = start
    prev[start] = -1
    while (head < tail) {
      const i = queue[head++]
      const d = (xs[i] - to.x) ** 2 + (ys[i] - to.y) ** 2
      if (d < min) {
        min = d
        best = i
      }
      if (d <= reach ** 2) break
      for (let mask = links[i]; mask; mask &= mask - 1) {
        const j = i + steps[31 - Math.clz32(mask & -mask)]
        if (prev[j]) continue
        prev[j] = i
        queue[tail++] = j
      }
    }
    // Reuse the finished BFS queue as the reverse path. Only returned
    // waypoints escape this call, so orders never alias search storage.
    let length = 0
    for (let i = best; i !== start; i = prev[i]) queue[length++] = i
    if (length === 0) {
      const nearest = this.point(best)
      return distance(from, nearest) > 1 ? [nearest] : []
    }
    const candidate = { x: 0, y: 0 }
    const result: Point[] = []
    let p = from
    for (let i = length - 1; i >= 0; ) {
      let j = i
      while (j > 0) {
        const next = queue[j - 1]
        candidate.x = xs[next]
        candidate.y = ys[next]
        if (!this.clear(p, candidate)) break
        j--
      }
      p = this.point(queue[j])
      result.push(p)
      i = j - 1
    }
    return result
  }
}
