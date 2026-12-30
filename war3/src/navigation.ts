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
const point = (i: number) => ({ x: (i % cols) * cell + 5, y: Math.floor(i / cols) * cell + 5 })
const index = (p: Point) =>
  clamp(Math.floor(p.y / cell), 0, rows - 1) * cols + clamp(Math.floor(p.x / cell), 0, cols - 1)
const terrain = Uint8Array.from({ length: size }, (_, i) => Number(land(point(i))))
const steps = [1, -1, cols, -cols, cols + 1, cols - 1, -cols + 1, -cols - 1]

export class Navigation {
  grid = terrain.slice()
  block(p: Point, r: number) {
    for (let i = 0; i < size; i++) {
      if (!this.grid[i]) continue
      const q = point(i)
      if (Math.hypot(q.x - p.x, (q.y - p.y) * 1.45) < r + 5) this.grid[i] = 0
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
        const q = point(i),
          d = (q.x - p.x) ** 2 + (q.y - p.y) ** 2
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
      if (!this.free({ x: a.x + ((b.x - a.x) * i) / n, y: a.y + ((b.y - a.y) * i) / n })) return false
    return true
  }
  route(from: Point, to: Point, reach: number) {
    // Stop at the nearest accessible edge of a target, even if its center is blocked.
    if (this.clear(from, to)) return [{ x: to.x, y: to.y }]
    const start = index(this.nearest(from))
    const queue = new Int32Array(size),
      prev = new Int32Array(size)
    let head = 0,
      tail = 1,
      best = start,
      min = Infinity
    queue[0] = start
    prev[start] = -1
    while (head < tail) {
      const i = queue[head++],
        p = point(i)
      const d = (p.x - to.x) ** 2 + (p.y - to.y) ** 2
      if (d < min) {
        min = d
        best = i
      }
      if (d <= reach ** 2) break
      for (const step of steps) {
        const j = i + step
        if (!this.grid[j] || prev[j]) continue
        if (Math.abs(step) > cols - 2 && Math.abs(step) !== cols) {
          const vertical = Math.sign(step) * cols
          if (!this.grid[i + vertical] || !this.grid[j - vertical]) continue
        }
        prev[j] = i
        queue[tail++] = j
      }
    }
    const path = []
    for (let i = best; i !== start; i = prev[i]) path.push(point(i))
    const result: Point[] = []
    let p = from
    for (let i = path.length - 1; i >= 0; ) {
      let j = i
      while (j > 0 && this.clear(p, path[j - 1])) j--
      p = path[j]
      result.push(p)
      i = j - 1
    }
    return result
  }
}
