import { clamp } from './helpers.ts'
import type { MapBridge, MapSpec, Pt } from './types.ts'

const { sin, cos, abs, max, min } = Math

// Emberfall Valley (烬落河谷) — 100% legacy parity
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

export const valley: MapSpec = {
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
