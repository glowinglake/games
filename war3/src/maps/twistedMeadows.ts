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
import type { MapBridge, MapCamp, MapSpec, Pt } from './types.ts'

const { sin, max } = Math

// Twisted Meadows (扭曲草地) — 4P 128×128 (1920×1920)
const TM_SIZE = 1920
const TM_MARGIN = 90
const TM_CENTER = { x: 960, y: 960 }
const TM_BRIDGES: MapBridge[] = [
  { cx: 665, cy: 770, width: 64, length: 120, orientation: 'v' }, // NW brook
  { cx: 1150, cy: 665, width: 64, length: 120, orientation: 'h' }, // NE brook
  { cx: 1255, cy: 1150, width: 64, length: 120, orientation: 'v' }, // SE brook
  { cx: 770, cy: 1255, width: 64, length: 120, orientation: 'h' }, // SW brook
]

// 4 pinwheel-symmetric gently curved brooks separating quadrant clearings from the tavern.
function tmBrookDepth(p: Pt): number {
  const halfW = 28
  let best = -1e9
  // NW horizontal curved brook: x in [540..790], y = 770 + curve
  {
    const cx = clamp(p.x, 540, 790)
    const cy = 770 + 16 * sin(((cx - 540) / 250) * Math.PI)
    const d = halfW - dist(p.x, p.y, cx, cy)
    if (d > best) best = d
  }
  // NE vertical curved brook (90° CW): y in [540..790], x = 1150 - curve
  {
    const cy = clamp(p.y, 540, 790)
    const cx = 1150 - 16 * sin(((cy - 540) / 250) * Math.PI)
    const d = halfW - dist(p.x, p.y, cx, cy)
    if (d > best) best = d
  }
  // SE horizontal curved brook (180°): x in [1130..1380], y = 1150 - curve
  {
    const cx = clamp(p.x, 1130, 1380)
    const cy = 1150 - 16 * sin(((1380 - cx) / 250) * Math.PI)
    const d = halfW - dist(p.x, p.y, cx, cy)
    if (d > best) best = d
  }
  // SW vertical curved brook (270° CW): y in [1130..1380], x = 770 + curve
  {
    const cy = clamp(p.y, 1130, 1380)
    const cx = 770 + 16 * sin(((1380 - cy) / 250) * Math.PI)
    const d = halfW - dist(p.x, p.y, cx, cy)
    if (d > best) best = d
  }
  return best
}

const tmPlayerBase = { x: 288, y: 1632 }
const tmRivalBase = { x: 1632, y: 288 }
const tmExtraBases = [
  { x: 288, y: 288 },
  { x: 1632, y: 1632 },
]
const tmMines = [
  { x: 175, y: 175 }, // NW main
  { x: 1745, y: 175 }, // NE main
  { x: 175, y: 1745 }, // SW main
  { x: 1745, y: 1745 }, // SE main
  { x: 960, y: 211 }, // N outer (0.50, 0.11)
  { x: 960, y: 1709 }, // S outer (0.50, 0.89)
  { x: 211, y: 960 }, // W outer (0.11, 0.50)
  { x: 1709, y: 960 }, // E outer (0.89, 0.50)
]
const tmGroves = [
  { x: 410, y: 170 },
  { x: 1750, y: 410 },
  { x: 1510, y: 1750 },
  { x: 170, y: 1510 },
  { x: 430, y: 560 },
  { x: 1360, y: 430 },
  { x: 1490, y: 1360 },
  { x: 560, y: 1490 },
]
const tmCamps: MapCamp[] = [
  { x: 960, y: 315, tier: 'green' },
  { x: 960, y: 1605, tier: 'green' },
  { x: 315, y: 960, tier: 'green' },
  { x: 1605, y: 960, tier: 'green' },
  { x: 614, y: 614, tier: 'orange' },
  { x: 1306, y: 614, tier: 'orange' },
  { x: 614, y: 1306, tier: 'orange' },
  { x: 1306, y: 1306, tier: 'orange' },
]
const tmRoads = [
  { from: { x: 288, y: 288 }, to: { x: 960, y: 211 } },
  { from: { x: 288, y: 288 }, to: { x: 211, y: 960 } },
  { from: { x: 1632, y: 288 }, to: { x: 960, y: 211 } },
  { from: { x: 1632, y: 288 }, to: { x: 1709, y: 960 } },
  { from: { x: 1632, y: 1632 }, to: { x: 1709, y: 960 } },
  { from: { x: 1632, y: 1632 }, to: { x: 960, y: 1709 } },
  { from: { x: 288, y: 1632 }, to: { x: 960, y: 1709 } },
  { from: { x: 288, y: 1632 }, to: { x: 211, y: 960 } },
  { from: { x: 960, y: 211 }, to: { x: 960, y: 960 } },
  { from: { x: 960, y: 1709 }, to: { x: 960, y: 960 } },
  { from: { x: 211, y: 960 }, to: { x: 960, y: 960 } },
  { from: { x: 1709, y: 960 }, to: { x: 960, y: 960 } },
]
const tmKeepout = [tmPlayerBase, tmRivalBase, ...tmExtraBases, ...tmMines, ...tmGroves, ...tmCamps]

export const twistedMeadows: MapSpec = {
  id: 'twisted_meadows',
  zh: '扭曲草地',
  en: 'Twisted Meadows',
  players: '4P',
  wc3Size: '128×128',
  w: TM_SIZE,
  h: TM_SIZE,
  theme: 'meadow',
  sandShore: false,
  playerBase: tmPlayerBase,
  rivalBase: tmRivalBase,
  extraBases: tmExtraBases,
  mines: tmMines,
  groves: tmGroves,
  camps: tmCamps,
  bridges: TM_BRIDGES,
  roads: tmRoads,
  landmarks: [{ kind: 'tavern', x: 960, y: 960, r: 110 }],
  waterDepth: tmBrookDepth,
  isBridge(p) {
    return anyBridge(p, TM_BRIDGES)
  },
  elevation(p) {
    const bd = rimDist(p, TM_SIZE, TM_SIZE, TM_MARGIN)
    const w = this.waterDepth(p)
    const tavernH = 3 * (1 - smoothstep(100, 180, dist(p.x, p.y, TM_CENTER.x, TM_CENTER.y)))
    const bridgeH = this.isBridge(p) ? 4 : 0
    const bed = this.isBridge(p) ? 0 : w > 0 ? -clamp(w * 0.5, 1.5, 16) : 0
    return baseNoise(p.x, p.y) * 0.9 + max(tavernH, bridgeH) + bed + rimHills(bd, p.x, p.y)
  },
  isCliffBlocked() {
    return false
  },
  borderDist(p) {
    return rimDist(p, TM_SIZE, TM_SIZE, TM_MARGIN)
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
      nearAny(p, tmKeepout, 65) ||
      nearRoad(p, tmRoads, 38) ||
      dist(p.x, p.y, TM_CENTER.x, TM_CENTER.y) < 160
    return edgeForest(p, bd, w, keep)
  },
}
