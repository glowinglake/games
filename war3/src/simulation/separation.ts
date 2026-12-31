import type { Entity } from './entity.ts'
import { W, H, clamp, distance, type Navigation } from '../navigation.ts'

// One cell covers the maximum possible interaction distance. The direct
// path also handles custom units with larger radii.
const size = 32
const cols = Math.ceil(W / size) + 2,
  rows = Math.ceil(H / size) + 2
const offsets = [-cols - 1, -cols, -cols + 1, -1, 0, 1, cols - 1, cols, cols + 1]
const fixed = (u: Entity) => !u.moving && (u.order === 'hold' || !!u.focus || u.order === 'attack')
const ascending = (a: number, b: number) => a - b
function cell(u: Entity) {
  return (
    (1 + clamp(Math.floor(u.y / size), 0, rows - 3)) * cols + 1 + clamp(Math.floor(u.x / size), 0, cols - 3)
  )
}

export class Separation {
  private moving: Entity[] = []
  private dx = new Float32Array(0)
  private dy = new Float32Array(0)
  private heads = new Int32Array(rows * cols)
  private next = new Int32Array(0)
  private candidates: number[] = []
  private point = { x: 0, y: 0 }

  resolve(units: readonly Entity[], nav: Navigation) {
    const { moving, heads, candidates } = this
    moving.length = 0
    let maxRadius = 0
    for (const u of units)
      if (u.mobile && !u.flying) {
        moving.push(u)
        maxRadius = Math.max(maxRadius, u.r)
      }
    const n = moving.length
    if (n < 2) return
    if (this.dx.length < n) {
      const capacity = Math.max(64, n * 2)
      this.dx = new Float32Array(capacity)
      this.dy = new Float32Array(capacity)
      this.next = new Int32Array(capacity)
    }
    const { dx, dy, next } = this
    dx.fill(0, 0, n)
    dy.fill(0, 0, n)
    const grid = n >= 48 && 2 * maxRadius + 1 <= size
    if (grid) {
      heads.fill(-1)
      for (let i = 0; i < n; i++) {
        const key = cell(moving[i])
        next[i] = heads[key]
        heads[key] = i
      }
    }
    for (let i = 0; i < n; i++) {
      const u = moving[i],
        uFixed = fixed(u)
      if (grid) {
        candidates.length = 0
        const key = cell(u)
        for (const off of offsets) {
          // Chains descend by index, so stop at the first already processed pair.
          for (let j = heads[key + off]; j > i; j = next[j]) {
            const v = moving[j]
            const r = u.r + v.r + 1
            if (Math.abs(u.x - v.x) < r && Math.abs(u.y - v.y) < r) candidates.push(j)
          }
        }
        // Accumulate Float32 pushes in original entity order for exact replay.
        if (candidates.length > 1) candidates.sort(ascending)
      }
      const count = grid ? candidates.length : n - i - 1
      for (let k = 0; k < count; k++) {
        const j = grid ? candidates[k] : i + 1 + k
        const v = moving[j]
        const vFixed = fixed(v)
        const minDist = uFixed && vFixed ? (u.r + v.r) * 0.85 : u.r + v.r + 1
        if (Math.abs(u.x - v.x) >= minDist || Math.abs(u.y - v.y) >= minDist) continue
        const d = distance(u, v)
        if (d >= minDist) continue
        const push = (minDist - d) * 0.18
        const nx = d ? (u.x - v.x) / d : u.id > v.id ? 1 : -1
        const ny = d ? (u.y - v.y) / d : 0
        const wu = uFixed && !vFixed ? 0 : !uFixed && vFixed ? 1 : 0.5
        const wv = 1 - wu
        dx[i] += nx * push * wu
        dy[i] += ny * push * wu
        dx[j] -= nx * push * wv
        dy[j] -= ny * push * wv
      }
    }
    for (let i = 0; i < moving.length; i++) {
      const ox = dx[i],
        oy = dy[i]
      const mag = Math.hypot(ox, oy)
      if (mag < 0.0001) continue
      const scale = mag > 3.5 ? 3.5 / mag : 1
      const u = moving[i]
      const p = this.point
      p.x = u.x + ox * scale
      p.y = u.y + oy * scale
      if (nav.free(p)) {
        u.x = p.x
        u.y = p.y
      }
    }
  }
}
