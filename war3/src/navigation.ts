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

const cell = 10,
  cols = 154,
  rows = 103,
  size = cols * rows
const xs = Uint16Array.from({ length: size }, (_, i) => (i % cols) * cell + 5)
const ys = Uint16Array.from({ length: size }, (_, i) => Math.floor(i / cols) * cell + 5)
const point = (i: number) => ({ x: xs[i], y: ys[i] })
const index = (p: Point) =>
  clamp(Math.floor(p.y / cell), 0, rows - 1) * cols + clamp(Math.floor(p.x / cell), 0, cols - 1)
const terrain = Uint8Array.from({ length: size }, (_, i) => Number(land(point(i))))
const steps = [1, -1, cols, -cols, cols + 1, cols - 1, -cols + 1, -cols - 1]

// A bit per legal exit, in replay tie-break order. Diagonals require both side cells.
function exits(grid: Uint8Array, i: number) {
  if (!grid[i]) return 0
  const e = grid[i + 1],
    w = grid[i - 1],
    s = grid[i + cols],
    n = grid[i - cols]
  return (
    e |
    (w << 1) |
    (s << 2) |
    (n << 3) |
    ((s & e & grid[i + cols + 1]) << 4) |
    ((s & w & grid[i + cols - 1]) << 5) |
    ((n & e & grid[i - cols + 1]) << 6) |
    ((n & w & grid[i - cols - 1]) << 7)
  )
}
const terrainExits = terrain.map((_, i) => exits(terrain, i))

export class Navigation {
  grid = terrain.slice()
  private links = terrainExits.slice()
  private queue = new Uint16Array(size)
  private prev = new Int16Array(size)

  block(p: Point, r: number) {
    // Only the footprint and its immediate neighbours can change connectivity.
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
        this.links[i] = exits(this.grid, i)
      }
  }
  free(p: Point) {
    return !!this.grid[index(p)]
  }
  nearest(p: Point) {
    if (this.free(p)) return { x: p.x, y: p.y }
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
    return point(result)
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
    const start = index(this.nearest(from))
    const { queue, prev, links } = this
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
      const nearest = point(best)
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
      p = point(queue[j])
      result.push(p)
      i = j - 1
    }
    return result
  }
}
