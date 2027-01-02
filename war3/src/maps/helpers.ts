import type { MapBridge, MapSpec, Pt } from './types.ts'

const { sin, cos, abs, max, min, hypot } = Math

export const clamp = (n: number, lo: number, hi: number) => max(lo, min(hi, n))

export const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}

export const dist = (ax: number, ay: number, bx: number, by: number) => hypot(ax - bx, ay - by)

export function inBridge(p: Pt, b: MapBridge, padLen = 0, padWid = 0): boolean {
  const hl = b.length * 0.5 + padLen
  const hw = b.width * 0.5 + padWid
  if (b.orientation === 'h') return abs(p.x - b.cx) <= hl && abs(p.y - b.cy) <= hw
  return abs(p.y - b.cy) <= hl && abs(p.x - b.cx) <= hw
}

export function anyBridge(p: Pt, bridges: readonly MapBridge[], padLen = 0, padWid = 0): boolean {
  for (let i = 0; i < bridges.length; i++) {
    if (inBridge(p, bridges[i], padLen, padWid)) return true
  }
  return false
}

export function rimDist(p: Pt, w: number, h: number, margin: number): number {
  return max(0, margin - p.x, p.x - (w - margin), margin - p.y, p.y - (h - margin))
}

export function rimHills(bd: number, x: number, y: number): number {
  if (bd <= 0) return 0
  return min(86, bd * (0.59 + 0.16 * sin(x * 0.041) + 0.13 * cos(y * 0.053)))
}

export function baseNoise(x: number, y: number): number {
  return (
    2.0 * sin(x * 0.022) * cos(y * 0.018) +
    1.2 * sin((x + y) * 0.024) +
    0.7 * cos(x * 0.047 - y * 0.035)
  )
}

export function nearAny(p: Pt, pts: readonly Pt[], r: number): boolean {
  for (let i = 0; i < pts.length; i++) {
    if (dist(p.x, p.y, pts[i].x, pts[i].y) < r) return true
  }
  return false
}

export function distToSeg(px: number, py: number, a: Pt, b: Pt): number {
  const dx = b.x - a.x
  const dy = b.y - a.y
  const len2 = dx * dx + dy * dy
  if (len2 === 0) return dist(px, py, a.x, a.y)
  const t = clamp(((px - a.x) * dx + (py - a.y) * dy) / len2, 0, 1)
  return dist(px, py, a.x + dx * t, a.y + dy * t)
}

export function nearRoad(p: Pt, roads: readonly { from: Pt; to: Pt }[], pad: number): boolean {
  for (let i = 0; i < roads.length; i++) {
    if (distToSeg(p.x, p.y, roads[i].from, roads[i].to) < pad) return true
  }
  return false
}

export function canBuildGeneric(spec: MapSpec, p: Pt, r: number): boolean {
  const margin = 14
  if (p.x < margin || p.x > spec.w - margin || p.y < margin || p.y > spec.h - margin) return false
  if (spec.isBridge(p) || spec.isCliffBlocked(p) || !spec.land(p) || spec.waterDepth(p) > 0) return false
  if (anyBridge(p, spec.bridges, 12, 14)) return false
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4
    const pt = { x: p.x + cos(a) * r, y: p.y + sin(a) * r }
    if (!spec.land(pt) || spec.isBridge(pt) || spec.isCliffBlocked(pt) || spec.waterDepth(pt) > 0)
      return false
    if (anyBridge(pt, spec.bridges, 10, 12)) return false
  }
  return true
}

export function edgeForest(p: Pt, bd: number, water: number, keepout: boolean): number {
  if (keepout || water > -6) return 0
  const thresh = 22 + sin(p.x * 0.031) * 11 + cos(p.y * 0.047) * 9
  if (bd < thresh) return 0
  return clamp(0.28 + (bd - thresh) / 55, 0, 1)
}
