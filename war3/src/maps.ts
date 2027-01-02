export type MapId = 'valley' | 'lost_temple' | 'turtle_rock' | 'echo_isles' | 'twisted_meadows'
export const MAP_IDS: readonly MapId[] = [
  'valley',
  'lost_temple',
  'turtle_rock',
  'echo_isles',
  'twisted_meadows',
]

export interface MapBridge {
  cx: number
  cy: number
  width: number
  length: number
  orientation: 'h' | 'v'
}

export interface MapCamp {
  x: number
  y: number
  tier: 'green' | 'orange' | 'red'
}

export interface MapLandmark {
  kind: 'temple' | 'turtle_rock' | 'tavern' | 'merchant'
  x: number
  y: number
  r: number
}

type Pt = { x: number; y: number }

export interface MapSpec {
  id: MapId
  zh: string
  en: string
  players: '2P' | '4P'
  wc3Size: '3:2' | '96×96' | '128×128'
  w: number
  h: number
  theme: 'valley' | 'ruins' | 'summer' | 'coastal' | 'meadow'
  sandShore: boolean
  playerBase: Pt
  rivalBase: Pt
  extraBases: Pt[]
  mines: Pt[]
  groves: Pt[]
  camps: MapCamp[]
  bridges: MapBridge[]
  roads: { from: Pt; to: Pt }[]
  landmarks: MapLandmark[]
  waterDepth(p: Pt): number
  isBridge(p: Pt): boolean
  elevation(p: Pt): number
  isCliffBlocked(p: Pt): boolean
  borderDist(p: Pt): number
  land(p: Pt): boolean
  canBuild(p: Pt, r: number): boolean
  forestDensity(p: Pt): number
}

const { sin, cos, abs, max, min, hypot } = Math
const clamp = (n: number, lo: number, hi: number) => max(lo, min(hi, n))
const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}
const dist = (ax: number, ay: number, bx: number, by: number) => hypot(ax - bx, ay - by)

function inBridge(p: Pt, b: MapBridge, padLen = 0, padWid = 0): boolean {
  const hl = b.length * 0.5 + padLen
  const hw = b.width * 0.5 + padWid
  if (b.orientation === 'h') return abs(p.x - b.cx) <= hl && abs(p.y - b.cy) <= hw
  return abs(p.y - b.cy) <= hl && abs(p.x - b.cx) <= hw
}

function anyBridge(p: Pt, bridges: readonly MapBridge[], padLen = 0, padWid = 0): boolean {
  for (let i = 0; i < bridges.length; i++) {
    if (inBridge(p, bridges[i], padLen, padWid)) return true
  }
  return false
}

function rimDist(p: Pt, w: number, h: number, margin: number): number {
  return max(0, margin - p.x, p.x - (w - margin), margin - p.y, p.y - (h - margin))
}

function rimHills(bd: number, x: number, y: number): number {
  if (bd <= 0) return 0
  return min(86, bd * (0.59 + 0.16 * sin(x * 0.041) + 0.13 * cos(y * 0.053)))
}

function baseNoise(x: number, y: number): number {
  return (
    2.0 * sin(x * 0.022) * cos(y * 0.018) +
    1.2 * sin((x + y) * 0.024) +
    0.7 * cos(x * 0.047 - y * 0.035)
  )
}

function nearAny(p: Pt, pts: readonly Pt[], r: number): boolean {
  for (let i = 0; i < pts.length; i++) {
    if (dist(p.x, p.y, pts[i].x, pts[i].y) < r) return true
  }
  return false
}

function distToSeg(px: number, py: number, a: Pt, b: Pt): number {
  const dx = b.x - a.x
  const dy = b.y - a.y
  const len2 = dx * dx + dy * dy
  if (len2 === 0) return dist(px, py, a.x, a.y)
  const t = clamp(((px - a.x) * dx + (py - a.y) * dy) / len2, 0, 1)
  return dist(px, py, a.x + dx * t, a.y + dy * t)
}

function nearRoad(p: Pt, roads: readonly { from: Pt; to: Pt }[], pad: number): boolean {
  for (let i = 0; i < roads.length; i++) {
    if (distToSeg(p.x, p.y, roads[i].from, roads[i].to) < pad) return true
  }
  return false
}

function canBuildGeneric(spec: MapSpec, p: Pt, r: number): boolean {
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

function edgeForest(p: Pt, bd: number, water: number, keepout: boolean): number {
  if (keepout || water > -6) return 0
  const thresh = 22 + sin(p.x * 0.031) * 11 + cos(p.y * 0.047) * 9
  if (bd < thresh) return 0
  return clamp(0.28 + (bd - thresh) / 55, 0, 1)
}

// ============================================================================
// 1. Emberfall Valley (烬落河谷) — 100% legacy parity
// ============================================================================
const VALLEY_BANKS = [
  [0, 625, 915],
  [235, 656, 843],
  [290, 655, 834],
  [417, 715, 875],
  [550, 658, 814],
  [690, 654, 828],
  [780, 689, 853],
  [930, 590, 780],
  [1024, 580, 780],
] as const

function valleyRiver(y: number): [number, number] {
  const cy = clamp(y, 1, 1024)
  const i = VALLEY_BANKS.findIndex((b) => b[0] >= cy)
  const a = VALLEY_BANKS[i - 1]
  const b = VALLEY_BANKS[i]
  const t = (cy - a[0]) / (b[0] - a[0])
  return [a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
}

function valleyBank(x: number, y: number): number {
  const [a, b] = valleyRiver(y)
  return max(a - x, x - b)
}

function valleyBorder(x: number, y: number): number {
  return max(0, 83 - x, x - 1455, 165 - y, y - 845)
}

function valleyGround(x: number, y: number): number {
  const hills = valleyBorder(x, y) * clamp((valleyBank(x, y) + 3) / 46, 0, 1)
  const base =
    2.2 * sin(x * 0.024) * cos(y * 0.019) +
    1.4 * sin((y + x) * 0.026) +
    0.8 * cos(x * 0.051 - y * 0.037)
  return base + min(86, hills * (0.59 + 0.16 * sin(x * 0.041) + 0.13 * cos(y * 0.053)))
}

function valleyLand({ x, y }: Pt): boolean {
  if (y < 160 || y > 838 || x < 82 || x > 1450) return false
  if (abs(y - 277) < 17 || abs(y - 697) < 17) return true
  const [west, east] = valleyRiver(y)
  return x < west || x > east
}

const valleyBridges: MapBridge[] = [
  { cx: 746, cy: 277, width: 34, length: 220, orientation: 'h' },
  { cx: 746, cy: 697, width: 34, length: 215, orientation: 'h' },
]

const valley: MapSpec = {
  id: 'valley',
  zh: '烬落河谷',
  en: 'Emberfall Valley',
  players: '2P',
  wc3Size: '3:2',
  w: 1536,
  h: 1024,
  theme: 'valley',
  sandShore: false,
  playerBase: { x: 361, y: 424 },
  rivalBase: { x: 1218, y: 444 },
  extraBases: [],
  mines: [
    { x: 145, y: 313 },
    { x: 492, y: 778 },
    { x: 985, y: 295 },
  ],
  groves: [
    { x: 189, y: 568 },
    { x: 547, y: 210 },
    { x: 1050, y: 774 },
  ],
  camps: [
    { x: 310, y: 212, tier: 'orange' },
    { x: 404, y: 721, tier: 'orange' },
  ],
  bridges: valleyBridges,
  roads: [
    { from: { x: 361, y: 424 }, to: { x: 746, y: 277 } },
    { from: { x: 746, y: 277 }, to: { x: 1218, y: 444 } },
    { from: { x: 361, y: 424 }, to: { x: 746, y: 697 } },
    { from: { x: 746, y: 697 }, to: { x: 1218, y: 444 } },
  ],
  landmarks: [],
  waterDepth(p) {
    return -valleyBank(p.x, p.y)
  },
  isBridge(p) {
    return (
      (abs(p.y - 277) < 17 && abs(p.x - 746) <= 110) ||
      (abs(p.y - 697) < 17 && abs(p.x - 746) <= 107.5)
    )
  },
  elevation(p) {
    const d = valleyBank(p.x, p.y)
    if (d < 10 && min(abs(p.y - 277), abs(p.y - 697)) < 24) {
      return 5 + max(0, min(1, -d / 75)) * 4
    }
    return valleyGround(p.x, p.y) + clamp(d - 2, -26, 0)
  },
  isCliffBlocked() {
    return false
  },
  borderDist(p) {
    return valleyBorder(p.x, p.y)
  },
  land: valleyLand,
  canBuild(p, r) {
    const onBridge = (pt: Pt) =>
      abs(pt.x - 746) < 105 && (abs(pt.y - 277) < 35 || abs(pt.y - 697) < 35)
    if (p.x < 96 || p.x > 1440 || onBridge(p) || !valleyLand(p)) return false
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4
      const pt = { x: p.x + cos(a) * r, y: p.y + sin(a) * r }
      if (!valleyLand(pt) || onBridge(pt)) return false
    }
    return true
  },
  forestDensity(p) {
    const bd = valleyBorder(p.x, p.y)
    const b = valleyBank(p.x, p.y)
    const thresh = 26 + sin(p.x * 0.033) * 12 + cos(p.y * 0.05) * 10
    if (bd < thresh || b < 0) return 0
    return clamp(0.32 + (bd - thresh) / 52, 0, 1)
  },
}

// ============================================================================
// 2. Lost Temple (失落的神庙) — 4P 128×128 (1920×1920)
// ============================================================================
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

const lostTemple: MapSpec = {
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

// ============================================================================
// 3. Turtle Rock (龟岩岛) — 4P 128×128 (1920×1920)
// ============================================================================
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

const turtleRock: MapSpec = {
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

// ============================================================================
// 4. Echo Isles (回音岛) — 2P 96×96 (1440×1440)
// ============================================================================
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

const echoIsles: MapSpec = {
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

// ============================================================================
// 5. Twisted Meadows (扭曲草地) — 4P 128×128 (1920×1920)
// ============================================================================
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

const twistedMeadows: MapSpec = {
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

export const MAPS: Record<MapId, MapSpec> = {
  valley,
  lost_temple: lostTemple,
  turtle_rock: turtleRock,
  echo_isles: echoIsles,
  twisted_meadows: twistedMeadows,
}

export function getMap(id?: string): MapSpec {
  if (id && Object.prototype.hasOwnProperty.call(MAPS, id)) return MAPS[id as MapId]
  return MAPS.valley
}
