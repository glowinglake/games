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

const { max, min, hypot } = Math

// Echo Isles (回音岛) — 2P 96×96 (1440×1440)
const EI_SIZE = 1440
const EI_MARGIN = 80
const EI_ISLAND_CX = 720
const EI_ISLAND_CY = 1123 // 0.78 * 1440
const EI_ISLAND_RX = 320
const EI_ISLAND_RY = 175
const EI_OUTER_RX = 425
const EI_OUTER_RY = 260

const eiBridges: MapBridge[] = [
  { cx: 346, cy: 1051, width: 66, length: 196, orientation: 'h' },
  { cx: 1094, cy: 1051, width: 66, length: 196, orientation: 'h' },
]

const eiPlayerBase = { x: 259, y: 302 }
const eiRivalBase = { x: 1181, y: 302 }
const eiMines = [
  { x: 150, y: 165 }, // NW main
  { x: 1290, y: 165 }, // NE main
  { x: 216, y: 720 }, // W natural (0.15, 0.50)
  { x: 1224, y: 720 }, // E natural (0.85, 0.50)
  { x: 533, y: 1138 }, // SW island (0.37, 0.79)
  { x: 907, y: 1138 }, // SE island (0.63, 0.79)
]
const eiGroves = [
  { x: 375, y: 160 },
  { x: 1065, y: 160 },
  { x: 160, y: 520 },
  { x: 1280, y: 520 },
]
const eiCamps: MapCamp[] = [
  { x: 320, y: 745, tier: 'green' },
  { x: 1120, y: 745, tier: 'green' },
  { x: 720, y: 270, tier: 'orange' },
  { x: 720, y: 540, tier: 'orange' },
  { x: 655, y: 1090, tier: 'red' },
  { x: 785, y: 1090, tier: 'red' },
]
const eiRoads = [
  { from: { x: 259, y: 302 }, to: { x: 720, y: 317 } },
  { from: { x: 720, y: 317 }, to: { x: 1181, y: 302 } },
  { from: { x: 259, y: 302 }, to: { x: 216, y: 720 } },
  { from: { x: 1181, y: 302 }, to: { x: 1224, y: 720 } },
  { from: { x: 216, y: 720 }, to: { x: 720, y: 619 } },
  { from: { x: 1224, y: 720 }, to: { x: 720, y: 619 } },
  { from: { x: 216, y: 720 }, to: { x: 346, y: 1051 } },
  { from: { x: 1224, y: 720 }, to: { x: 1094, y: 1051 } },
  { from: { x: 346, y: 1051 }, to: { x: 533, y: 1138 } },
  { from: { x: 1094, y: 1051 }, to: { x: 907, y: 1138 } },
]
const eiKeepout = [eiPlayerBase, eiRivalBase, ...eiMines, ...eiGroves, ...eiCamps]

export const echoIsles: MapSpec = {
  id: 'echo_isles',
  zh: '回音岛',
  en: 'Echo Isles',
  players: '2P',
  wc3Size: '96×96',
  w: EI_SIZE,
  h: EI_SIZE,
  theme: 'coastal',
  sandShore: true,
  playerBase: eiPlayerBase,
  rivalBase: eiRivalBase,
  extraBases: [],
  mines: eiMines,
  groves: eiGroves,
  camps: eiCamps,
  bridges: eiBridges,
  roads: eiRoads,
  landmarks: [{ kind: 'merchant', x: 720, y: 619, r: 85 }],
  waterDepth(p) {
    const dx = p.x - EI_ISLAND_CX
    const dy = p.y - EI_ISLAND_CY
    // Approximate signed distances (px): positive inside lagoon channel.
    const dInner = (hypot(dx / EI_ISLAND_RX, dy / EI_ISLAND_RY) - 1) * 235
    const dOuter = (1 - hypot(dx / EI_OUTER_RX, dy / EI_OUTER_RY)) * 330
    return min(dInner, dOuter)
  },
  isBridge(p) {
    return anyBridge(p, eiBridges)
  },
  elevation(p) {
    const bd = rimDist(p, EI_SIZE, EI_SIZE, EI_MARGIN)
    const w = this.waterDepth(p)
    const merchH = 6 * (1 - smoothstep(75, 130, dist(p.x, p.y, 720, 619)))
    const bridgeH = this.isBridge(p) ? 4.5 : 0
    const bed = this.isBridge(p) ? 0 : w > 0 ? -clamp(w * 0.4, 1.5, 22) : 0
    return baseNoise(p.x, p.y) * 0.75 + max(merchH, bridgeH) + bed + rimHills(bd, p.x, p.y)
  },
  isCliffBlocked() {
    return false
  },
  borderDist(p) {
    return rimDist(p, EI_SIZE, EI_SIZE, EI_MARGIN)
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
      nearAny(p, eiKeepout, 60) || nearRoad(p, eiRoads, 36) || dist(p.x, p.y, 720, 619) < 110
    return edgeForest(p, bd, w, keep)
  },
}
