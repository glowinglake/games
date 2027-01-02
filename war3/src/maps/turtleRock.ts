import {
  anyBridge,
  baseNoise,
  canBuildGeneric,
  clamp,
  dist,
  edgeForest,
  nearAny,
  nearRoad,
  rimDist,
  rimHills,
  smoothstep,
} from './helpers.ts'
import type { MapBridge, MapCamp, MapSpec } from './types.ts'

const { sin, cos, max, min } = Math

// Turtle Rock (龟岩岛) — 4P 128×128 (1920×1920)
const TR_SIZE = 1920
const TR_MARGIN = 90
const TR_CENTER = { x: 960, y: 960 }
const TR_BRIDGES: MapBridge[] = [
  { cx: 960, cy: 652, width: 86, length: 198, orientation: 'v' },
  { cx: 960, cy: 1268, width: 86, length: 198, orientation: 'v' },
  { cx: 652, cy: 960, width: 86, length: 198, orientation: 'h' },
  { cx: 1268, cy: 960, width: 86, length: 198, orientation: 'h' },
]

const trPlayerBase = { x: 307, y: 1613 }
const trRivalBase = { x: 1613, y: 307 }
const trExtraBases = [
  { x: 307, y: 307 },
  { x: 1613, y: 1613 },
]
const trMines = [
  { x: 175, y: 180 }, // NW main
  { x: 1740, y: 175 }, // NE main
  { x: 180, y: 1745 }, // SW main
  { x: 1745, y: 1740 }, // SE main
  { x: 269, y: 826 }, // W natural (0.14, 0.43)
  { x: 1651, y: 1094 }, // E natural (0.86, 0.57)
  { x: 826, y: 269 }, // N natural (0.43, 0.14)
  { x: 1094, y: 1651 }, // S natural (0.57, 0.86)
]
const trGroves = [
  { x: 165, y: 390 },
  { x: 1530, y: 165 },
  { x: 1755, y: 1530 },
  { x: 390, y: 1755 },
  { x: 180, y: 1180 },
  { x: 1740, y: 740 },
]
const trCamps: MapCamp[] = [
  { x: 365, y: 865, tier: 'green' },
  { x: 1555, y: 1055, tier: 'green' },
  { x: 865, y: 365, tier: 'green' },
  { x: 1055, y: 1555, tier: 'green' },
  { x: 465, y: 520, tier: 'orange' },
  { x: 1455, y: 1400, tier: 'orange' },
  { x: 855, y: 855, tier: 'red' },
  { x: 1065, y: 1065, tier: 'red' },
]
const trRoads = [
  { from: { x: 307, y: 307 }, to: { x: 269, y: 826 } },
  { from: { x: 307, y: 307 }, to: { x: 826, y: 269 } },
  { from: { x: 1613, y: 307 }, to: { x: 826, y: 269 } },
  { from: { x: 1613, y: 307 }, to: { x: 1651, y: 1094 } },
  { from: { x: 1613, y: 1613 }, to: { x: 1651, y: 1094 } },
  { from: { x: 1613, y: 1613 }, to: { x: 1094, y: 1651 } },
  { from: { x: 307, y: 1613 }, to: { x: 1094, y: 1651 } },
  { from: { x: 307, y: 1613 }, to: { x: 269, y: 826 } },
  { from: { x: 826, y: 269 }, to: { x: 960, y: 652 } },
  { from: { x: 1094, y: 1651 }, to: { x: 960, y: 1268 } },
  { from: { x: 269, y: 826 }, to: { x: 652, y: 960 } },
  { from: { x: 1651, y: 1094 }, to: { x: 1268, y: 960 } },
]
const trKeepout = [trPlayerBase, trRivalBase, ...trExtraBases, ...trMines, ...trGroves, ...trCamps]

export const turtleRock: MapSpec = {
  id: 'turtle_rock',
  zh: '龟岩岛',
  en: 'Turtle Rock',
  players: '4P',
  wc3Size: '128×128',
  w: TR_SIZE,
  h: TR_SIZE,
  theme: 'summer',
  sandShore: true,
  playerBase: trPlayerBase,
  rivalBase: trRivalBase,
  extraBases: trExtraBases,
  mines: trMines,
  groves: trGroves,
  camps: trCamps,
  bridges: TR_BRIDGES,
  roads: trRoads,
  landmarks: [{ kind: 'turtle_rock', x: 960, y: 960, r: 145 }],
  waterDepth(p) {
    // Central Turtle Lagoon ring: inner r ≈ 225, outer r ≈ 390 with organic shoreline wobble.
    const a = Math.atan2(p.y - TR_CENTER.y, p.x - TR_CENTER.x)
    const wIn = sin(a * 4 + 0.3) * 8 + cos(a * 6 - 0.7) * 5
    const wOut = sin(a * 4 - 0.5) * 11 + cos(a * 7 + 1.1) * 7
    const dr = dist(p.x, p.y, TR_CENTER.x, TR_CENTER.y)
    return min(dr - (225 + wIn), (390 + wOut) - dr)
  },
  isBridge(p) {
    return anyBridge(p, TR_BRIDGES)
  },
  elevation(p) {
    const bd = rimDist(p, TR_SIZE, TR_SIZE, TR_MARGIN)
    const w = this.waterDepth(p)
    const dr = dist(p.x, p.y, TR_CENTER.x, TR_CENTER.y)
    const turtleH = 12 * (1 - smoothstep(100, 225, dr))
    const bridgeH = this.isBridge(p) ? 4 : 0
    const bed = this.isBridge(p) ? 0 : w > 0 ? -clamp(w * 0.35, 1.5, 22) : 0
    return baseNoise(p.x, p.y) * 0.8 + max(turtleH, bridgeH) + bed + rimHills(bd, p.x, p.y)
  },
  isCliffBlocked() {
    return false
  },
  borderDist(p) {
    return rimDist(p, TR_SIZE, TR_SIZE, TR_MARGIN)
  },
  land(p) {
    if (this.borderDist(p) > 0) return false
    if (this.isBridge(p)) return true
    return this.waterDepth(p) <= 0
  },
  canBuild(p, r) {
    return canBuildGeneric(this, p, r)
  },
  forestDensity(p) {
    const bd = this.borderDist(p)
    const w = this.waterDepth(p)
    const keep =
      nearAny(p, trKeepout, 65) ||
      nearRoad(p, trRoads, 38) ||
      dist(p.x, p.y, TR_CENTER.x, TR_CENTER.y) < 175
    return edgeForest(p, bd, w, keep)
  },
}
