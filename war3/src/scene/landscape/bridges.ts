import type { MapBridge, MapSpec } from '../../maps.ts'
import { river } from '../../navigation.ts'
import type { Parts } from '../mesh.ts'
import { height } from './elevation.ts'

const { sin, max } = Math

export function bridge(p: Parts, z: number) {
  const [west, east] = river(z)
  const x = (west + east) / 2
  const length = east - west + 38
  for (const sign of [-1, 1]) {
    const zp = z + sign * 20
    p.box(0x8e8373, x, -10, zp, length, 28, 7, 'stone')
    for (const frac of [0.22, 0.5, 0.78]) {
      const px = west - 19 + length * frac
      p.box(0x6e665c, px, -16, zp, 14, 34, 11, 'stone')
      p.taperBox(0x7c7469, px, -2, zp + sign * 5.2, 11, 14, 5, 0.7, 0.3, 'stone')
    }
    for (const end of [-1, 1]) {
      const ax = x + end * (length * 0.48)
      p.taperBox(0x9a8f7c, ax, 2, zp, 14, 14, 11, 0.85, 0.9, 'stone')
    }
    for (let i = 0; i <= 8; i++) {
      const a = west - 19 + (length * i) / 8
      const y = 5 + 4 * sin((Math.PI * i) / 8)
      p.box(0xaaa08b, a, y + 1, zp, 6.8, 15, 8.2, 'stone')
      p.box(0x52463a, a, y + 9, zp, 9.2, 2.4, 10.2, 'stone')
      if (i % 4 === 0) {
        p.round(0x2d3039, a, y + 12, zp, 3.6, 2.2, 3.2, 'metal', 8)
        p.orb(0xffa429, a, y + 15.2, zp, 2.5, 4.2, 2.5, 'light')
      }
      if (i < 8) {
        const nextA = west - 19 + (length * (i + 1)) / 8
        const nextY = 5 + 4 * sin((Math.PI * (i + 1)) / 8)
        p.rod(0x6e4a2d, [a, y + 6.5, zp], [nextA, nextY + 6.5, zp], 1.5, 1.5, 'wood', 6)
        p.rod(0x5e3f27, [a, y + 2.5, zp], [nextA, nextY + 2.5, zp], 1.2, 1.2, 'wood', 6)
      }
    }
  }
  const planks = 38
  for (let i = 0; i < planks; i++) {
    const a = west - 19 + (length * (i + 0.5)) / planks
    const py = height(a, z) - 0.8
    const shade = i % 3 === 0 ? 0x8d633c : i % 3 === 1 ? 0x9f7447 : 0x7a5434
    p.box(shade, a, py, z, length / planks - 0.35, 3.5, 38, 'wood')
  }
  for (const dz of [-11, 11]) {
    for (let i = 0; i < 8; i++) {
      const a0 = west - 19 + (length * i) / 8
      const a1 = west - 19 + (length * (i + 1)) / 8
      p.rod(0x583c26, [a0, height(a0, z) + 0.8, z + dz], [a1, height(a1, z) + 0.8, z + dz], 1.1, 1.1, 'wood', 6)
    }
  }
}

// Orientation-aware 3D arched stone/timber bridge supporting both 'h' and 'v' spans.
export function genericBridge(p: Parts, b: MapBridge, map: MapSpec) {
  const horiz = b.orientation === 'h'
  const len = b.length + 14
  const wid = b.width
  const halfW = wid * 0.5 + 1.5
  const baseY = max(3.6, map.elevation({ x: b.cx, y: b.cy }))
  const isRuins = map.theme === 'ruins'
  const stoneWall = isRuins ? 0x7d8072 : 0x8e8373
  const stonePier = isRuins ? 0x5c6056 : 0x6e665c
  const stonePost = isRuins ? 0x9da08c : 0xaaa08b
  const lampCol = isRuins ? 0x5af0dc : 0xffa833
  const deckMat = isRuins ? 'stone' : 'wood'
  const deckColors = isRuins ? [0x8c8e7c, 0x989a88, 0x7c7e6e] : [0x8d633c, 0x9f7447, 0x7a5434]

  const toW = (lx: number, lz: number): [number, number] =>
    horiz ? [b.cx + lx, b.cy + lz] : [b.cx + lz, b.cy + lx]
  const box = (col: number, lx: number, y: number, lz: number, lw: number, h: number, ld: number, mat: string) => {
    const [wx, wz] = toW(lx, lz)
    if (horiz) p.box(col, wx, y, wz, lw, h, ld, mat)
    else p.box(col, wx, y, wz, ld, h, lw, mat)
  }
  const rod = (
    col: number,
    a: [number, number, number],
    c: [number, number, number],
    r1: number,
    r2: number,
    mat: string,
  ) => {
    const [ax, az] = toW(a[0], a[2])
    const [cx, cz] = toW(c[0], c[2])
    p.rod(col, [ax, a[1], az], [cx, c[1], cz], r1, r2, mat, 6)
  }

  for (const sign of [-1, 1]) {
    const lz = sign * halfW
    box(stoneWall, 0, baseY - 12, lz, len, 24, 6.5, 'stone')
    for (const frac of [-0.3, 0, 0.3]) {
      box(stonePier, frac * len, baseY - 18, lz, 13, 30, 10, 'stone')
    }
    const posts = Math.max(4, Math.round(len / 34))
    for (let i = 0; i <= posts; i++) {
      const u = i / posts
      const lx = (u - 0.5) * len
      const arch = 2.0 * sin(Math.PI * u)
      const py = baseY + arch
      box(stonePost, lx, py + 3, lz, 6.5, 13, 7.6, 'stone')
      box(0x52463a, lx, py + 10, lz, 8.6, 2.2, 9.4, 'stone')
      if (i === 0 || i === posts || i === Math.floor(posts / 2)) {
        const [wx, wz] = toW(lx, lz)
        p.round(0x2d3039, wx, py + 12.6, wz, 3.2, 2.0, 2.8, 'metal', 8)
        p.orb(lampCol, wx, py + 15.6, wz, 2.4, 3.6, 2.4, 'light')
      }
      if (i < posts) {
        const nu = (i + 1) / posts
        const nx = (nu - 0.5) * len
        const ny = baseY + 2.0 * sin(Math.PI * nu)
        rod(isRuins ? 0x6f7364 : 0x6e4a2d, [lx, py + 7.5, lz], [nx, ny + 7.5, lz], 1.4, 1.4, deckMat)
        rod(isRuins ? 0x5c6052 : 0x5e3f27, [lx, py + 3.2, lz], [nx, ny + 3.2, lz], 1.1, 1.1, deckMat)
      }
    }
  }

  // Sub-deck stone/timber slab to prevent any visual gaps over water
  box(isRuins ? 0x5e6054 : 0x4e3522, 0, baseY - 2.2, 0, len, 3.4, wid + 2, 'stone')

  const planks = Math.max(12, Math.round(len / 7.5))
  for (let i = 0; i < planks; i++) {
    const u = (i + 0.5) / planks
    const lx = (u - 0.5) * len
    const py = baseY + 2.0 * sin(Math.PI * u) - 0.6
    box(deckColors[i % 3], lx, py, 0, len / planks - 0.3, 2.6, wid, deckMat)
  }
}
