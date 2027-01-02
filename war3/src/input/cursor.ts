import type { Point } from '../navigation.ts'

// Work entirely in viewport CSS pixels. Drop overshoot so reversing at a
// shared monitor edge takes effect on the very next mouse movement.
export function moveCursor(p: Point, dx: number, dy: number, width: number, height: number) {
  return {
    x: Math.max(0, Math.min(width - 1, p.x + dx)),
    y: Math.max(0, Math.min(height - 1, p.y + dy)),
  }
}
