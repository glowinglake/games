// Frozen pre-refactor solver. Use as a behavioral oracle and timing baseline.
import { distance } from '../src/navigation.ts'
export function reference(units, nav) {
  const moving = units.filter((u) => u.mobile && !u.flying)
  const dx = new Float32Array(moving.length)
  const dy = new Float32Array(moving.length)
  const isFixed = (u) => !u.moving && (u.order === 'hold' || !!u.focus || u.order === 'attack')
  for (let i = 0; i < moving.length; i++) {
    const u = moving[i]
    const uFixed = isFixed(u)
    for (let j = i + 1; j < moving.length; j++) {
      const v = moving[j]
      const vFixed = isFixed(v)
      const minDist = uFixed && vFixed ? (u.r + v.r) * 0.85 : u.r + v.r + 1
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
    const p = { x: u.x + ox * scale, y: u.y + oy * scale }
    if (nav.free(p)) {
      u.x = p.x
      u.y = p.y
    }
  }
}
