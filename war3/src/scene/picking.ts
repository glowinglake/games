import type { View } from '../view.ts'
import type { Entity, Game, Kind } from '../game.ts'
import * as T from 'three'
import { type Point, distance, clamp } from '../navigation.ts'
export const tall: Record<Kind, number> = {
  keep: 148,
  altar: 82,
  barracks: 74,
  mill: 54,
  blacksmith: 58,
  scout_tower: 76,
  tower: 98,
  cannon_tower: 72,
  arcane_tower: 86,
  vault: 64,
  sanctum: 68,
  workshop: 66,
  aviary: 76,
  farm: 52,
  mine: 58,
  grove: 76,
  hero: 50,
  worker: 31,
  militia: 36,
  guard: 38,
  archer: 37,
  knight: 46,
  priest: 38,
  sorceress: 38,
  breaker: 40,
  copter: 28,
  mortar: 30,
  tank: 34,
  ballista: 28,
  gryphon: 40,
  dragonhawk: 40,
  elemental: 38,
  phoenix: 42,
}

export type ScreenBox = { x0: number; y0: number; x1: number; y1: number }

function pointToSegDist(px: number, py: number, ax: number, ay: number, bx: number, by: number) {
  const dx = bx - ax,
    dy = by - ay
  const lenSq = dx * dx + dy * dy
  const t = lenSq > 0 ? clamp(((px - ax) * dx + (py - ay) * dy) / lenSq, 0, 1) : 0
  return Math.hypot(px - (ax + dx * t), py - (ay + dy * t))
}

export function unitScreenBounds(view: View, u: Entity) {
  const pos = view.actors.get(u.id)?.motion.point ?? u
  const lift = u.flying ? 46 : 0
  const feet = view.project(pos, lift)
  const head = view.project(pos, lift + tall[u.kind])
  const hw = Math.max(10, view.scale * Math.max(u.r * 1.05, 11))
  const cx = (feet.x + head.x) * 0.5
  const top = Math.min(head.y, feet.y) - 4
  const bottom = Math.max(head.y, feet.y) + 6
  return { left: cx - hw, right: cx + hw, top, bottom, feet, head }
}
export function enclosedBox(view: View, u: Entity, box: ScreenBox) {
  const minX = Math.min(box.x0, box.x1)
  const maxX = Math.max(box.x0, box.x1)
  const minY = Math.min(box.y0, box.y1)
  const maxY = Math.max(box.y0, box.y1)
  const b = view.unitScreenBounds(u)
  return b.right + 4 >= minX && b.left - 4 <= maxX && b.bottom + 4 >= minY && b.top - 4 <= maxY
}
export function enclosed(view: View, u: Entity, a: Point, b: Point) {
  const p = view.project(a),
    r = view.project(b)
  return view.enclosedBox(u, { x0: p.x, y0: p.y, x1: r.x, y1: r.y })
}
const pickNdc = new T.Vector2()

export function hit(view: View, game: Game, p: Point, screen?: Point) {
  const q = screen ?? view.project(p)
  let rayReady = false
  let near = Infinity,
    best: Entity | undefined
  for (const u of game.units) {
    const a = view.actors.get(u.id)
    if (!a?.model.visible) continue
    const b = view.unitScreenBounds(u)
    const segDist = pointToSegDist(q.x, q.y, b.head.x, b.head.y, b.feet.x, b.feet.y)
    if (u.mobile) {
      const hitR = Math.max(16, view.scale * Math.max(u.r * 1.15, 14))
      if (segDist > hitR) continue
      const d = view.camera.position.distanceTo(a.model.position) + segDist * 0.5
      if (d < near) {
        near = d
        best = u
      }
      continue
    }
    const onFoundation = u.progress > 0 && distance(p, u) <= u.r + 8
    if (!onFoundation && segDist > Math.max(26, view.scale * (u.r + tall[u.kind] * 0.65))) continue
    if (!rayReady) {
      pickNdc.set((q.x / innerWidth) * 2 - 1, 1 - (q.y / innerHeight) * 2)
      view.ray.setFromCamera(pickNdc, view.camera)
      rayReady = true
    }
    if (!a.batched) a.model.updateMatrixWorld()
    const inter = view.ray.intersectObject(a.model, true)[0]
    const fallbackDist = onFoundation ? view.camera.position.distanceTo(a.model.position) + 5 : Infinity
    const d = inter?.distance ?? fallbackDist
    if (d < near) {
      near = d
      best = u
    }
  }
  return best
}
