import type { Point } from '../navigation.ts'

// Keep the last two simulation samples separate from the authoritative entity.
// Repeated rendering and picking can then use exactly the same displayed point.
export class Motion {
  private previous: Point
  private current: Point
  private tick: number
  readonly point: Point

  constructor(p: Point, tick: number) {
    this.tick = tick
    this.previous = { x: p.x, y: p.y }
    this.current = { ...this.previous }
    this.point = { ...this.previous }
  }

  observe(p: Point, tick: number) {
    if (this.tick === tick) return
    const start = tick === this.tick + 1 ? this.current : p
    this.previous.x = start.x
    this.previous.y = start.y
    this.current.x = p.x
    this.current.y = p.y
    this.tick = tick
  }

  sample(p: Point, tick: number, fraction: number) {
    this.observe(p, tick)
    this.point.x = this.previous.x + fraction * (this.current.x - this.previous.x)
    this.point.y = this.previous.y + fraction * (this.current.y - this.previous.y)
    return this.point
  }
}
