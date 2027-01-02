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

const { sin, cos, abs, max, min, hypot } = Math

// Lost Temple (失落的神庙) — 4P 128×128 (1920×1920)
const LT_SIZE = 1920
const LT_MARGIN = 90
const LT_CENTER = { x: 960, y: 960 }
const LT_ISLANDS: readonly Pt[] = [
  { x: 230, y: 672 }, // (0.12, 0.35) — flyer/teleport only
  { x: 1690, y: 1248 }, // (0.88, 0.65) — flyer/teleport only
]
const LT_PLATEAU_EXTENT = 485
const LT_PLATEAU_CORNER_R = 130
const LT_CLIFF_HALF = 20

// Single clear ramp per plateau pointing toward its natural expansion / center.
// NW -> East (toward N natural), NE -> South (toward E natural),
// SE -> West (toward S natural), SW -> North (toward W natural).
function ltRampBlend(p: Pt): number {
  const { x, y } = p
  const nw = abs(y - 315) < 58 && x >= 425 && x <= 565 ? clamp((x - 425) / 140, 0, 1) : -1
  if (nw >= 0) return 1 - nw
  const ne = abs(x - 1605) < 58 && y >= 425 && y <= 565 ? clamp((y - 425) / 140, 0, 1) : -1
  if (ne >= 0) return 1 - ne
  const se = abs(y - 1605) < 58 && x >= 1355 && x <= 1495 ? clamp((1495 - x) / 140, 0, 1) : -1
  if (se >= 0) return 1 - se
  const sw = abs(x - 315) < 58 && y >= 1355 && y <= 1495 ? clamp((1495 - y) / 140, 0, 1) : -1
  if (sw >= 0) return 1 - sw
  return -1
}

// Signed distance to nearest corner plateau edge: < 0 inside plateau, > 0 outside.
function ltPlateauSdf(p: Pt): number {
  const u = min(p.x, LT_SIZE - p.x)
  const v = min(p.y, LT_SIZE - p.y)
  const inner = LT_PLATEAU_EXTENT - LT_PLATEAU_CORNER_R
  const qx = u - inner
  const qy = v - inner
  if (qx <= 0 || qy <= 0) return max(u, v) - LT_PLATEAU_EXTENT
  return hypot(qx, qy) - LT_PLATEAU_CORNER_R
}

const ltBridges: MapBridge[] = [
  { cx: 960, cy: 710, width: 64, length: 136, orientation: 'v' },
  { cx: 960, cy: 1210, width: 64, length: 136, orientation: 'v' },
  { cx: 710, cy: 960, width: 64, length: 136, orientation: 'h' },
  { cx: 1210, cy: 960, width: 64, length: 136, orientation: 'h' },
]

const ltPlayerBase = { x: 326, y: 1594 }
const ltRivalBase = { x: 1594, y: 326 }
const ltExtraBases = [
  { x: 326, y: 326 },
  { x: 1594, y: 1594 },
]
const ltMines = [
  { x: 185, y: 195 }, // NW main
  { x: 1725, y: 185 }, // NE main
  { x: 195, y: 1735 }, // SW main
  { x: 1735, y: 1725 }, // SE main
  { x: 269, y: 1075 }, // W natural (0.14, 0.56)
  { x: 1651, y: 845 }, // E natural (0.86, 0.44)
  { x: 845, y: 269 }, // N natural (0.44, 0.14)
  { x: 1075, y: 1651 }, // S natural (0.56, 0.86)
  { x: 230, y: 672 }, // W isolated island (0.12, 0.35)
  { x: 1690, y: 1248 }, // E isolated island (0.88, 0.65)
]
const ltGroves = [
  { x: 170, y: 385 },
  { x: 1535, y: 170 },
  { x: 1750, y: 1535 },
  { x: 385, y: 1750 },
  { x: 620, y: 620 },
  { x: 1300, y: 1300 },
]
const ltCamps: MapCamp[] = [
  { x: 350, y: 1020, tier: 'green' },
  { x: 1570, y: 900, tier: 'green' },
  { x: 895, y: 355, tier: 'orange' },
  { x: 1025, y: 1565, tier: 'orange' },
  { x: 895, y: 895, tier: 'red' },
  { x: 1025, y: 1025, tier: 'red' },
]
const ltRoads = [
  { from: { x: 326, y: 326 }, to: { x: 565, y: 315 } },
  { from: { x: 565, y: 315 }, to: { x: 845, y: 269 } },
  { from: { x: 1594, y: 326 }, to: { x: 1605, y: 565 } },
  { from: { x: 1605, y: 565 }, to: { x: 1651, y: 845 } },
  { from: { x: 1594, y: 1594 }, to: { x: 1355, y: 1605 } },
  { from: { x: 1355, y: 1605 }, to: { x: 1075, y: 1651 } },
  { from: { x: 326, y: 1594 }, to: { x: 315, y: 1355 } },
  { from: { x: 315, y: 1355 }, to: { x: 269, y: 1075 } },
  { from: { x: 845, y: 269 }, to: { x: 960, y: 710 } },
  { from: { x: 1651, y: 845 }, to: { x: 1210, y: 960 } },
  { from: { x: 1075, y: 1651 }, to: { x: 960, y: 1210 } },
  { from: { x: 269, y: 1075 }, to: { x: 710, y: 960 } },
]
const ltKeepout = [ltPlayerBase, ltRivalBase, ...ltExtraBases, ...ltMines, ...ltGroves, ...ltCamps]

export const lostTemple: MapSpec = {
  id: 'lost_temple',
  zh: '失落的神庙',
  en: 'Lost Temple',
  players: '4P',
  wc3Size: '128×128',
  w: LT_SIZE,
  h: LT_SIZE,
  theme: 'ruins',
  sandShore: false,
  playerBase: ltPlayerBase,
  rivalBase: ltRivalBase,
  extraBases: ltExtraBases,
  mines: ltMines,
  groves: ltGroves,
  camps: ltCamps,
  bridges: ltBridges,
  roads: ltRoads,
  landmarks: [{ kind: 'temple', x: 960, y: 960, r: 120 }],
  waterDepth(p) {
    // Central temple moat: inner r = 200, outer r = 300 with subtle organic shoreline wobble.
    const ac = Math.atan2(p.y - LT_CENTER.y, p.x - LT_CENTER.x)
    const cw = sin(ac * 4 + 0.6) * 7 + cos(ac * 7 - 0.9) * 5
    const dc = dist(p.x, p.y, LT_CENTER.x, LT_CENTER.y)
    let depth = min(dc - (200 + cw * 0.7), (300 + cw) - dc)
    // Two isolated island bays: dry island r ≈ 92, moat channel r ≈ 92..165 with organic wobble.
    for (let i = 0; i < LT_ISLANDS.length; i++) {
      const isl = LT_ISLANDS[i]
      const ai = Math.atan2(p.y - isl.y, p.x - isl.x)
      const wIn = sin(ai * 3 + i * 1.4) * 6 + cos(ai * 5 - 0.5) * 4
      const wOut = sin(ai * 4 + i * 2.1 + 0.8) * 11 + cos(ai * 7 + i) * 7 + sin(ai * 2 - 0.7) * 8
      const di = dist(p.x, p.y, isl.x, isl.y)
      const bayDepth = min(di - (90 + wIn), (166 + wOut) - di)
      if (bayDepth > depth) depth = bayDepth
    }
    return depth
  },
  isBridge(p) {
    return anyBridge(p, ltBridges)
  },
  elevation(p) {
    const bd = rimDist(p, LT_SIZE, LT_SIZE, LT_MARGIN)
    const w = this.waterDepth(p)
    const ramp = ltRampBlend(p)
    const psdf = ltPlateauSdf(p)
    let platH = 0
    if (ramp >= 0) {
      platH = 20 * ramp
    } else {
      platH = 20 * (1 - smoothstep(-LT_CLIFF_HALF, LT_CLIFF_HALF, psdf))
    }
    const dc = dist(p.x, p.y, LT_CENTER.x, LT_CENTER.y)
    const daisH = 6 * (1 - smoothstep(145, 200, dc))
    const bridgeH = this.isBridge(p) ? 5 : 0
    const bed = this.isBridge(p) ? 0 : w > 0 ? -clamp(w * 0.45, 2, 24) : 0
    return (
      baseNoise(p.x, p.y) * 0.7 +
      max(platH + daisH, bridgeH) +
      bed +
      rimHills(bd, p.x, p.y)
    )
  },
  isCliffBlocked(p) {
    if (ltRampBlend(p) >= 0) return false
    return abs(ltPlateauSdf(p)) <= LT_CLIFF_HALF
  },
  borderDist(p) {
    return rimDist(p, LT_SIZE, LT_SIZE, LT_MARGIN)
  },
  land(p) {
    if (this.borderDist(p) > 0) return false
    if (this.isCliffBlocked(p)) return false
    if (this.isBridge(p)) return true
    return this.waterDepth(p) <= 0
  },
  canBuild(p, r) {
    if (!canBuildGeneric(this, p, r)) return false
    if (ltRampBlend(p) >= 0) return false
    return true
  },
  forestDensity(p) {
    const bd = this.borderDist(p)
    const w = this.waterDepth(p)
    const keep =
      nearAny(p, ltKeepout, 65) ||
      nearRoad(p, ltRoads, 38) ||
      this.isCliffBlocked(p) ||
      ltRampBlend(p) >= 0 ||
      dist(p.x, p.y, LT_CENTER.x, LT_CENTER.y) < 190
    if (keep || w > -8) return 0
    const ridge =
      !nearAny(p, ltKeepout, 90) &&
      (abs(p.x - p.y) < 70 || abs(p.x + p.y - LT_SIZE) < 70) &&
      dist(p.x, p.y, LT_CENTER.x, LT_CENTER.y) > 360 &&
      dist(p.x, p.y, LT_CENTER.x, LT_CENTER.y) < 560
        ? 0.45
        : 0
    return max(edgeForest(p, bd, w, keep), ridge)
  },
}
