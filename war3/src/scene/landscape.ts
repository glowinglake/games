import * as T from 'three'
import { clamp, river, W, H } from '../navigation.ts'
import { MAPS, type MapBridge, type MapCamp, type MapLandmark, type MapSpec } from '../maps.ts'
import { materials, Parts, rng, surfaces, fbm2, hash2 } from './mesh.ts'

const { sin, cos, abs, max, min, sqrt, hypot } = Math

let activeMap: MapSpec = MAPS.valley

export function setActiveMap(map: MapSpec) {
  activeMap = map
}

function bank(x: number, z: number) {
  const [a, b] = river(z)
  return max(a - x, x - b)
}
function border(x: number, z: number) {
  return max(0, 83 - x, x - 1455, 165 - z, z - 845)
}
export function ground(x: number, z: number) {
  // Let the channel continue through the edge hills.
  const hills = border(x, z) * clamp((bank(x, z) + 3) / 46, 0, 1)
  const base =
    2.2 * sin(x * 0.024) * cos(z * 0.019) +
    1.4 * sin((z + x) * 0.026) +
    0.8 * cos(x * 0.051 - z * 0.037)
  return base + min(86, hills * (0.59 + 0.16 * sin(x * 0.041) + 0.13 * cos(z * 0.053)))
}
export function height(x: number, z: number) {
  if (activeMap.id !== 'valley') return activeMap.elevation({ x, y: z })
  const d = bank(x, z)
  if (d < 10 && min(abs(z - 277), abs(z - 697)) < 24) return 5 + max(0, min(1, -d / 75)) * 4
  return ground(x, z) + clamp(d - 2, -26, 0)
}

function slopeAt(x: number, z: number) {
  const e = 3.5
  const hx = (height(x + e, z) - height(x - e, z)) / (2 * e)
  const hz = (height(x, z + e) - height(x, z - e)) / (2 * e)
  return hypot(hx, hz)
}

const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}

// Fast bilinear sample from a 512×512 ImageData array with wrap.
function sampleTile(
  data: Uint8ClampedArray,
  u: number,
  v: number,
): [number, number, number] {
  const px = u & 511
  const py = v & 511
  const i = ((py << 9) + px) * 4
  return [data[i], data[i + 1], data[i + 2]]
}

// Cobblestone flagstone pattern for medieval courtyard & bridge approaches.
function cobbleAt(x: number, z: number): [number, number] {
  const sx = x * 0.24
  const sz = z * 0.24
  const row = Math.floor(sz)
  const off = (row & 1) * 0.5
  const fx = sx + off - Math.floor(sx + off)
  const fz = sz - row
  const cellId = hash2(Math.floor(sx + off), row, 307)
  const dx = abs(fx - 0.5) * 2
  const dz = abs(fz - 0.5) * 2
  const rounded = Math.pow(dx, 4) + Math.pow(dz, 4)
  const stoneMask = 1 - smoothstep(0.68, 0.98, rounded)
  return [stoneMask, 0.8 + cellId * 0.34]
}

function distToSeg(px: number, pz: number, a: { x: number; y: number }, b: { x: number; y: number }) {
  const dx = b.x - a.x
  const dz = b.y - a.y
  const len2 = dx * dx + dz * dz
  if (len2 === 0) return hypot(px - a.x, pz - a.y)
  const t = clamp(((px - a.x) * dx + (pz - a.y) * dz) / len2, 0, 1)
  return hypot(px - (a.x + dx * t), pz - (a.y + dz * t))
}

function minRoadDist(x: number, z: number, roads: MapSpec['roads']) {
  let best = 1e9
  for (let i = 0; i < roads.length; i++) {
    const d = distToSeg(x, z, roads[i].from, roads[i].to)
    if (d < best) best = d
  }
  return best
}

function minDistPt(x: number, z: number, pts: { x: number; y: number }[]) {
  let best = 1e9
  for (let i = 0; i < pts.length; i++) {
    const d = hypot(x - pts[i].x, z - pts[i].y)
    if (d < best) best = d
  }
  return best
}

function bridgeEdgeDist(x: number, z: number, b: MapBridge) {
  const hl = b.length * 0.5
  const hw = b.width * 0.5
  const dx = b.orientation === 'h' ? abs(x - b.cx) - hl : abs(x - b.cx) - hw
  const dz = b.orientation === 'h' ? abs(z - b.cy) - hw : abs(z - b.cy) - hl
  return max(dx, dz)
}

function terrainBedHeight(map: MapSpec, x: number, z: number): number {
  const p = { x, y: z }
  const w = map.waterDepth(p)
  if (map.isBridge(p) && w > -6) {
    // Sink the terrain bed cleanly under 3D bridges so water flows underneath.
    return -clamp(max(w, 6) * 0.45 + 4, 8, 24)
  }
  let y = map.elevation(p)
  if (w > -5) {
    // Ensure shallow wet shoreline dips smoothly below the water plane at y = -1.1.
    y -= 2.4 * smoothstep(-5, 6, w)
  }
  return y
}

function makeNormalFromMicroH(
  microH: Float32Array,
  rw: number,
  rh: number,
  strength = 3.2,
): HTMLCanvasElement {
  const norm = document.createElement('canvas')
  norm.width = rw
  norm.height = rh
  const nctx = norm.getContext('2d')!
  const nImg = nctx.createImageData(rw, rh)
  const nOut = nImg.data
  for (let y = 0; y < rh; y++) {
    const ym = y > 0 ? y - 1 : 0
    const yp = y < rh - 1 ? y + 1 : rh - 1
    for (let x = 0; x < rw; x++) {
      const xm = x > 0 ? x - 1 : 0
      const xp = x < rw - 1 ? x + 1 : rw - 1
      const dx = (microH[y * rw + xp] - microH[y * rw + xm]) * strength
      const dz = (microH[yp * rw + x] - microH[ym * rw + x]) * strength
      const inv = 1 / Math.hypot(dx, dz, 1)
      const i = (y * rw + x) * 4
      nOut[i] = clamp((-dx * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 1] = clamp((-dz * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 2] = clamp((inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 3] = 255
    }
  }
  nctx.putImageData(nImg, 0, 0)
  return norm
}

function buildNoiseGrid(nw: number, nh: number, seedOff = 0) {
  const nMacro = new Float32Array(nw * nh)
  const nDetail = new Float32Array(nw * nh)
  const nMoisture = new Float32Array(nw * nh)
  for (let j = 0; j < nh; j++) {
    for (let i = 0; i < nw; i++) {
      const idx = j * nw + i
      nMacro[idx] = fbm2(i * 0.045, j * 0.045, 4, 17 + seedOff)
      nDetail[idx] = fbm2(i * 0.14, j * 0.14, 3, 53 + seedOff)
      nMoisture[idx] = fbm2(i * 0.075, j * 0.075, 3, 97 + seedOff)
    }
  }
  const bilerp = (arr: Float32Array, u: number, v: number) => {
    const fx = clamp(u * (nw - 1), 0, nw - 1.001)
    const fy = clamp(v * (nh - 1), 0, nh - 1.001)
    const xi = fx | 0,
      yi = fy | 0
    const tx = fx - xi,
      ty = fy - yi
    const i0 = yi * nw + xi
    const a = arr[i0],
      b = arr[i0 + 1],
      c = arr[i0 + nw],
      d = arr[i0 + nw + 1]
    return a + (b - a) * tx + (c - a) * ty + (a - b - c + d) * tx * ty
  }
  return { nMacro, nDetail, nMoisture, bilerp }
}

function terrainMaps() {
  const grass = surfaces[0].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const dirt = surfaces[1].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const rock = surfaces[5].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const { nMacro, nDetail, nMoisture, bilerp } = buildNoiseGrid(256, 171, 0)

  const aw = W * 2,
    ah = H * 2
  const albedo = document.createElement('canvas')
  albedo.width = aw
  albedo.height = ah
  const actx = albedo.getContext('2d')!
  const aImg = actx.createImageData(aw, ah)
  const out = aImg.data

  const microH = new Float32Array(W * H)
  const rough = document.createElement('canvas')
  rough.width = W
  rough.height = H
  const rctx = rough.getContext('2d')!
  const rImg = rctx.createImageData(W, H)
  const rOut = rImg.data

  const cs = 0.7986,
    sn = 0.6018

  for (let j = 0; j < ah; j++) {
    const z = j * 0.5
    const v = j / ah
    const [rWest, rEast] = river(z)
    const distBridge = min(abs(z - 277), abs(z - 697))
    for (let i = 0; i < aw; i++) {
      const x = i * 0.5
      const u = i / aw
      const idx = (j * aw + i) * 4

      const mac = bilerp(nMacro, u, v)
      const det = bilerp(nDetail, u, v)
      const moi = bilerp(nMoisture, u, v)
      const edgeNoise = (det - 0.5) * 26 + (mac - 0.5) * 18

      const g1 = sampleTile(grass, (x * 2.1) | 0, (z * 2.1) | 0)
      const rx = ((x * cs - z * sn) * 3.15 + 140) | 0
      const rz = ((x * sn + z * cs) * 3.15 + 88) | 0
      const g2 = sampleTile(grass, rx, rz)
      const d1 = sampleTile(dirt, (x * 2.7 + 40) | 0, (z * 2.7 + 19) | 0)
      const d2 = sampleTile(dirt, ((x * cs + z * sn) * 1.45) | 0, ((z * cs - x * sn) * 1.45) | 0)
      const k1 = sampleTile(rock, (x * 2.2) | 0, (z * 2.2) | 0)

      const grMix = 0.42 + 0.36 * mac
      const gR = g1[0] * (1 - grMix) + g2[0] * grMix
      const gG = g1[1] * (1 - grMix) + g2[1] * grMix
      const gB = g1[2] * (1 - grMix) + g2[2] * grMix
      const dry = smoothstep(0.56, 0.82, moi) * 0.42
      const moss = smoothstep(0.45, 0.2, moi) * 0.35
      let r = gR * (0.86 + dry * 0.32 - moss * 0.16)
      let g = gG * (0.82 + dry * 0.06 - moss * 0.08)
      let b = gB * (0.78 - dry * 0.14 + moss * 0.1)

      const bd = border(x, z)
      const duffMask = smoothstep(-8, 60, bd + edgeNoise * 0.8) * 0.65
      if (duffMask > 0.01) {
        const dr = 84 * (0.8 + det * 0.35)
        const dg = 70 * (0.8 + det * 0.32)
        const db = 48 * (0.8 + det * 0.28)
        r = r * (1 - duffMask) + dr * duffMask
        g = g * (1 - duffMask) + dg * duffMask
        b = b * (1 - duffMask) + db * duffMask
      }

      const home = x < 780 ? 361 : 1218
      const dist = abs(x - home)
      const ru = clamp((dist - 66) / 200, 0, 1)
      const route = ru * ru * (3 - 2 * ru) + 0.045 * sin(dist * 0.05) * sin(ru * Math.PI)
      const roadDist = min(abs(z - (450 - 173 * route)), abs(z - (463 + 234 * route)))
      const yard = sqrt((x - home) ** 2 + ((z - 445) * 1.2) ** 2)
      const roadMask =
        x > 290 && x < 1265 ? smoothstep(28, 8, roadDist + edgeNoise * 0.38) : 0
      const yardMask = smoothstep(148, 62, yard + edgeNoise * 0.9)
      const dirtWear = max(roadMask * 0.92, yardMask * 0.9)

      const dR = d1[0] * 0.58 + d2[0] * 0.42
      const dG = d1[1] * 0.58 + d2[1] * 0.42
      const dB = d1[2] * 0.58 + d2[2] * 0.42
      const rut = roadMask * (1 - smoothstep(1.5, 4.5, abs(roadDist - 7))) * 0.14
      r = r * (1 - dirtWear) + dR * (0.86 - rut) * dirtWear
      g = g * (1 - dirtWear) + dG * (0.82 - rut) * dirtWear
      b = b * (1 - dirtWear) + dB * (0.78 - rut) * dirtWear

      let cobbleAmt = 0
      if (x < 780) {
        const wCob = smoothstep(92, 42, yard + edgeNoise * 0.65)
        const bCob =
          distBridge < 34 && abs(x - rWest) < 42
            ? smoothstep(42, 10, abs(x - rWest) + edgeNoise * 0.25) * smoothstep(34, 14, distBridge)
            : 0
        cobbleAmt = max(wCob, bCob * 0.85)
      } else if (distBridge < 34 && abs(x - rEast) < 42) {
        cobbleAmt =
          smoothstep(42, 10, abs(x - rEast) + edgeNoise * 0.25) *
          smoothstep(34, 14, distBridge) *
          0.7
      }
      let cobHeight = 0
      if (cobbleAmt > 0.01) {
        const [stoneMask, tone] = cobbleAt(x, z)
        const csR = 132 * tone * stoneMask + 78 * (1 - stoneMask)
        const csG = 124 * tone * stoneMask + 71 * (1 - stoneMask)
        const csB = 109 * tone * stoneMask + 58 * (1 - stoneMask)
        const blend = cobbleAmt * (0.55 + stoneMask * 0.38)
        r = r * (1 - blend) + csR * blend
        g = g * (1 - blend) + csG * blend
        b = b * (1 - blend) + csB * blend
        cobHeight = cobbleAmt * stoneMask * 0.7
      }

      const bankDist = max(rWest - x, x - rEast)
      const wetMask = smoothstep(18, -4, bankDist + edgeNoise * 0.25)
      const riverRock = smoothstep(6, -12, bankDist)
      if (wetMask > 0.01) {
        const sR = (d1[0] * 0.45 + k1[0] * 0.55) * (0.68 - riverRock * 0.28)
        const sG = (d1[1] * 0.45 + k1[1] * 0.55) * (0.66 - riverRock * 0.26)
        const sB = (d1[2] * 0.45 + k1[2] * 0.55) * (0.62 - riverRock * 0.2)
        r = r * (1 - wetMask) + sR * wetMask
        g = g * (1 - wetMask) + sG * wetMask
        b = b * (1 - wetMask) + sB * wetMask
      }

      let slopeRock = 0
      if (bd > 0 || bankDist < 12) {
        const sl = slopeAt(x, z)
        slopeRock = smoothstep(0.32, 0.78, sl + (det - 0.5) * 0.12)
        if (slopeRock > 0.01) {
          r = r * (1 - slopeRock) + k1[0] * 0.88 * slopeRock
          g = g * (1 - slopeRock) + k1[1] * 0.88 * slopeRock
          b = b * (1 - slopeRock) + k1[2] * 0.9 * slopeRock
        }
      }

      if (x > 840) {
        const blight = smoothstep(285, 95, yard + edgeNoise * 1.9) * smoothstep(840, 910, x)
        if (blight > 0.01) {
          const crack = abs(fbm2(x * 0.09, z * 0.09, 2, 241) - 0.5)
          const vein = 1 - smoothstep(0.01, 0.07, crack)
          const blR = 62 + k1[0] * 0.18 + vein * 18
          const blG = 54 + k1[1] * 0.16 + vein * 12
          const blB = 82 + k1[2] * 0.24 + vein * 34
          r = r * (1 - blight * 0.92) + blR * blight * 0.92
          g = g * (1 - blight * 0.92) + blG * blight * 0.92
          b = b * (1 - blight * 0.92) + blB * blight * 0.92
        }
      }

      const macroShade = clamp(0.84 + mac * 0.26 - border(x, z) * 0.0042, 0.52, 1.12)
      out[idx] = clamp(r * macroShade, 0, 255)
      out[idx + 1] = clamp(g * macroShade, 0, 255)
      out[idx + 2] = clamp(b * macroShade, 0, 255)
      out[idx + 3] = 255

      if ((i & 1) === 0 && (j & 1) === 0) {
        const hi = (j >> 1) * W + (i >> 1)
        const grassLum = (g1[0] + g1[1] + g1[2]) / 765
        const dirtLum = (d1[0] + d1[1] + d1[2]) / 765
        const rockLum = (k1[0] + k1[1] + k1[2]) / 765
        microH[hi] =
          grassLum * (1 - dirtWear) * (1 - slopeRock) * 0.45 +
          dirtLum * dirtWear * 0.6 +
          rockLum * slopeRock * 1.15 +
          cobHeight
        const rVal =
          (0.93 * (1 - dirtWear) + 0.86 * dirtWear) * (1 - cobbleAmt) +
          0.7 * cobbleAmt
        const finalR = rVal * (1 - wetMask * 0.58) + 0.34 * wetMask * 0.58
        const rByte = clamp(finalR * 255, 65, 250) | 0
        const ri = hi * 4
        rOut[ri] = rByte
        rOut[ri + 1] = rByte
        rOut[ri + 2] = rByte
        rOut[ri + 3] = 255
      }
    }
  }
  actx.putImageData(aImg, 0, 0)
  rctx.putImageData(rImg, 0, 0)
  const norm = makeNormalFromMicroH(microH, W, H, 3.2)
  return { albedo, norm, rough }
}

function terrainMapsGeneric(map: MapSpec) {
  const grass = surfaces[0].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const dirt = surfaces[1].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const rock = surfaces[5].getContext('2d')!.getImageData(0, 0, 512, 512).data

  const seedOff =
    map.id === 'lost_temple' ? 11 : map.id === 'turtle_rock' ? 29 : map.id === 'echo_isles' ? 47 : 71
  const { nMacro, nDetail, nMoisture, bilerp } = buildNoiseGrid(208, 208, seedOff)

  // Cap albedo at max 1440×1440 (<= 2048) and normal/roughness at <= 1024 for fast crisp startup.
  const aScale = min(1, 1440 / max(map.w, map.h))
  const aw = Math.round(map.w * aScale)
  const ah = Math.round(map.h * aScale)
  const rScale = min(1, 960 / max(map.w, map.h))
  const rw = Math.round(map.w * rScale)
  const rh = Math.round(map.h * rScale)

  const albedo = document.createElement('canvas')
  albedo.width = aw
  albedo.height = ah
  const actx = albedo.getContext('2d')!
  const aImg = actx.createImageData(aw, ah)
  const out = aImg.data

  const microH = new Float32Array(rw * rh)
  const rough = document.createElement('canvas')
  rough.width = rw
  rough.height = rh
  const rctx = rough.getContext('2d')!
  const rImg = rctx.createImageData(rw, rh)
  const rOut = rImg.data

  const allBases = [map.playerBase, map.rivalBase, ...map.extraBases]
  const cs = 0.7986,
    sn = 0.6018

  // Distinct authentic WC3 tileset palettes.
  const palette =
    map.theme === 'ruins'
      ? {
          gMul: [0.78, 0.84, 0.72] as const,
          dryShift: [0.16, 0.02, -0.06] as const,
          mossShift: [-0.14, -0.02, 0.14] as const,
          duff: [68, 66, 52] as const,
          roadTint: [0.76, 0.74, 0.66] as const,
          cobble: [132, 130, 114] as const,
          mortar: [64, 70, 56] as const,
          sand: [148, 136, 108] as const,
          wetSand: [90, 92, 78] as const,
          slopeTint: [0.78, 0.82, 0.76] as const,
        }
      : map.theme === 'summer'
        ? {
            gMul: [0.95, 0.94, 0.74] as const,
            dryShift: [0.28, 0.12, -0.14] as const,
            mossShift: [-0.14, 0.02, 0.08] as const,
            duff: [88, 70, 44] as const,
            roadTint: [0.94, 0.84, 0.68] as const,
            cobble: [146, 134, 110] as const,
            mortar: [88, 76, 56] as const,
            sand: [218, 192, 132] as const,
            wetSand: [152, 128, 82] as const,
            slopeTint: [0.92, 0.88, 0.80] as const,
          }
        : map.theme === 'coastal'
          ? {
              gMul: [0.84, 0.98, 0.72] as const,
              dryShift: [0.26, 0.14, -0.12] as const,
              mossShift: [-0.12, 0.05, 0.12] as const,
              duff: [74, 78, 48] as const,
              roadTint: [0.96, 0.88, 0.70] as const,
              cobble: [164, 152, 128] as const,
              mortar: [104, 92, 70] as const,
              sand: [232, 208, 152] as const,
              wetSand: [168, 146, 98] as const,
              slopeTint: [0.90, 0.88, 0.78] as const,
            }
          : {
              // 'meadow' — Twisted Meadows spring emerald
              gMul: [0.82, 0.96, 0.70] as const,
              dryShift: [0.22, 0.10, -0.12] as const,
              mossShift: [-0.16, 0.02, 0.10] as const,
              duff: [72, 68, 44] as const,
              roadTint: [0.92, 0.80, 0.62] as const,
              cobble: [152, 136, 112] as const,
              mortar: [86, 72, 54] as const,
              sand: [176, 158, 114] as const,
              wetSand: [110, 102, 76] as const,
              slopeTint: [0.86, 0.86, 0.80] as const,
            }

  // Precompute road segments once per row block for fast distance lookup.
  for (let j = 0; j < ah; j++) {
    const z = ((j + 0.5) / ah) * map.h
    const v = j / ah
    for (let i = 0; i < aw; i++) {
      const x = ((i + 0.5) / aw) * map.w
      const u = i / aw
      const idx = (j * aw + i) * 4

      const mac = bilerp(nMacro, u, v)
      const det = bilerp(nDetail, u, v)
      const moi = bilerp(nMoisture, u, v)
      const edgeNoise = (det - 0.5) * 26 + (mac - 0.5) * 18

      const g1 = sampleTile(grass, (x * 2.1) | 0, (z * 2.1) | 0)
      const g2 = sampleTile(grass, ((x * cs - z * sn) * 3.1 + 140) | 0, ((x * sn + z * cs) * 3.1 + 88) | 0)
      const d1 = sampleTile(dirt, (x * 2.6 + 40) | 0, (z * 2.6 + 19) | 0)
      const d2 = sampleTile(dirt, ((x * cs + z * sn) * 1.45) | 0, ((z * cs - x * sn) * 1.45) | 0)
      const k1 = sampleTile(rock, (x * 2.2) | 0, (z * 2.2) | 0)

      const grMix = 0.42 + 0.36 * mac
      const gR = g1[0] * (1 - grMix) + g2[0] * grMix
      const gG = g1[1] * (1 - grMix) + g2[1] * grMix
      const gB = g1[2] * (1 - grMix) + g2[2] * grMix
      const dry = smoothstep(0.56, 0.84, moi) * 0.42
      const moss = smoothstep(0.44, 0.18, moi) * 0.36
      let r = gR * (palette.gMul[0] + dry * palette.dryShift[0] + moss * palette.mossShift[0])
      let g = gG * (palette.gMul[1] + dry * palette.dryShift[1] + moss * palette.mossShift[1])
      let b = gB * (palette.gMul[2] + dry * palette.dryShift[2] + moss * palette.mossShift[2])

      const pt = { x, y: z }
      const bd = map.borderDist(pt)
      const duffMask = smoothstep(-10, 62, bd + edgeNoise * 0.8) * 0.65
      if (duffMask > 0.01) {
        r = r * (1 - duffMask) + palette.duff[0] * (0.8 + det * 0.35) * duffMask
        g = g * (1 - duffMask) + palette.duff[1] * (0.8 + det * 0.32) * duffMask
        b = b * (1 - duffMask) + palette.duff[2] * (0.8 + det * 0.28) * duffMask
      }

      // Roads & base courtyard aprons
      const roadDist = minRoadDist(x, z, map.roads)
      const baseDist = minDistPt(x, z, allBases)
      const roadMask = smoothstep(30, 8, roadDist + edgeNoise * 0.35)
      const yardMask = smoothstep(138, 60, baseDist + edgeNoise * 0.85)
      const dirtWear = max(roadMask * 0.88, yardMask * 0.86)
      if (dirtWear > 0.01) {
        const dR = (d1[0] * 0.58 + d2[0] * 0.42) * palette.roadTint[0]
        const dG = (d1[1] * 0.58 + d2[1] * 0.42) * palette.roadTint[1]
        const dB = (d1[2] * 0.58 + d2[2] * 0.42) * palette.roadTint[2]
        const rut = roadMask * (1 - smoothstep(1.5, 4.5, abs(roadDist - 7))) * 0.14
        r = r * (1 - dirtWear) + dR * (1 - rut) * dirtWear
        g = g * (1 - dirtWear) + dG * (1 - rut) * dirtWear
        b = b * (1 - dirtWear) + dB * (1 - rut) * dirtWear
      }

      // Carved stone / cobblestone plazas for landmarks, ruins bases, and bridge approaches
      let cobbleAmt = 0
      if (map.theme === 'ruins') {
        cobbleAmt = max(cobbleAmt, smoothstep(106, 48, baseDist + edgeNoise * 0.6) * 0.88)
      } else {
        cobbleAmt = max(cobbleAmt, smoothstep(82, 42, baseDist + edgeNoise * 0.6) * 0.55)
      }
      for (const lm of map.landmarks) {
        const dl = hypot(x - lm.x, z - lm.y)
        if (lm.kind === 'temple') {
          cobbleAmt = max(cobbleAmt, smoothstep(lm.r + 74, lm.r - 12, dl + edgeNoise * 0.5) * 0.96)
        } else if (lm.kind === 'tavern') {
          cobbleAmt = max(cobbleAmt, smoothstep(lm.r + 58, lm.r - 18, dl + edgeNoise * 0.55) * 0.95)
        } else if (lm.kind === 'merchant') {
          cobbleAmt = max(cobbleAmt, smoothstep(lm.r + 22, lm.r - 22, dl + edgeNoise * 0.5) * 0.72)
        } else if (lm.kind === 'turtle_rock') {
          const turtleStone = smoothstep(lm.r + 36, lm.r - 45, dl + edgeNoise * 0.8) * 0.78
          if (turtleStone > 0.01) {
            r = r * (1 - turtleStone) + (k1[0] * 0.62 + 44) * turtleStone
            g = g * (1 - turtleStone) + (k1[1] * 0.68 + 48) * turtleStone
            b = b * (1 - turtleStone) + (k1[2] * 0.56 + 38) * turtleStone
          }
        }
      }
      for (const br of map.bridges) {
        const bd2 = bridgeEdgeDist(x, z, br)
        if (bd2 < 34) {
          cobbleAmt = max(cobbleAmt, smoothstep(34, 4, bd2 + edgeNoise * 0.25) * 0.78)
        }
      }

      if (cobbleAmt > 0.01) {
        const [stoneMask, tone] = cobbleAt(x, z)
        const csR = palette.cobble[0] * tone * stoneMask + palette.mortar[0] * (1 - stoneMask)
        const csG = palette.cobble[1] * tone * stoneMask + palette.mortar[1] * (1 - stoneMask)
        const csB = palette.cobble[2] * tone * stoneMask + palette.mortar[2] * (1 - stoneMask)
        const blend = cobbleAmt * (0.58 + stoneMask * 0.36)
        r = r * (1 - blend) + csR * blend
        g = g * (1 - blend) + csG * blend
        b = b * (1 - blend) + csB * blend
      }

      // Shoreline beaches (golden sand for Turtle Rock & Echo Isles; mossy stone banks elsewhere)
      const wd = map.waterDepth(pt)
      const sandBand = map.sandShore ? (map.theme === 'coastal' ? -58 : -44) : -18
      const shoreMask = smoothstep(sandBand, 4, wd + edgeNoise * 0.35)
      if (shoreMask > 0.01) {
        const wet = smoothstep(-8, 12, wd)
        const grain = 0.88 + det * 0.24
        const sR = (palette.sand[0] * (1 - wet) + palette.wetSand[0] * wet) * grain
        const sG = (palette.sand[1] * (1 - wet) + palette.wetSand[1] * wet) * grain
        const sB = (palette.sand[2] * (1 - wet) + palette.wetSand[2] * wet) * grain
        r = r * (1 - shoreMask) + sR * shoreMask
        g = g * (1 - shoreMask) + sG * shoreMask
        b = b * (1 - shoreMask) + sB * shoreMask
      }

      // Soft, organic cliff walls & steep rim slopes (avoid razor-sharp SDF stripes)
      let slopeRock = 0
      if (bd > 0 || (map.theme === 'ruins' && map.isCliffBlocked(pt)) || wd > -10) {
        const e = 7
        const hx = (map.elevation({ x: x + e, y: z }) - map.elevation({ x: x - e, y: z })) / (2 * e)
        const hz = (map.elevation({ x, y: z + e }) - map.elevation({ x, y: z - e })) / (2 * e)
        const sl = hypot(hx, hz)
        const noise = (det - 0.5) * 0.24 + (mac - 0.5) * 0.14
        slopeRock = smoothstep(0.22, 0.72, sl + noise)
        if (map.theme === 'ruins' && bd <= 0) {
          // Softly blend mossy stone bluff without creating a flat hard stripe
          slopeRock *= 0.52 + 0.28 * (1 - moi)
        }
        if (slopeRock > 0.01) {
          r = r * (1 - slopeRock) + k1[0] * palette.slopeTint[0] * slopeRock
          g = g * (1 - slopeRock) + k1[1] * palette.slopeTint[1] * slopeRock
          b = b * (1 - slopeRock) + k1[2] * palette.slopeTint[2] * slopeRock
        }
      }

      const macroShade = clamp(0.86 + mac * 0.24 - bd * 0.004, 0.54, 1.12)
      out[idx] = clamp(r * macroShade, 0, 255)
      out[idx + 1] = clamp(g * macroShade, 0, 255)
      out[idx + 2] = clamp(b * macroShade, 0, 255)
      out[idx + 3] = 255
    }
  }
  actx.putImageData(aImg, 0, 0)

  // Fast 1x-capped roughness & normal pass
  for (let y = 0; y < rh; y++) {
    const z = ((y + 0.5) / rh) * map.h
    for (let x0 = 0; x0 < rw; x0++) {
      const x = ((x0 + 0.5) / rw) * map.w
      const pt = { x, y: z }
      const wd = map.waterDepth(pt)
      const g1 = sampleTile(grass, (x * 2.1) | 0, (z * 2.1) | 0)
      const k1 = sampleTile(rock, (x * 2.2) | 0, (z * 2.2) | 0)
      const e = 7
      const sl = hypot(
        (map.elevation({ x: x + e, y: z }) - map.elevation({ x: x - e, y: z })) / (2 * e),
        (map.elevation({ x, y: z + e }) - map.elevation({ x, y: z - e })) / (2 * e),
      )
      const cliff = smoothstep(0.22, 0.72, sl)
      const wet = smoothstep(-8, 8, wd)
      const hi = y * rw + x0
      microH[hi] =
        ((g1[0] + g1[1] + g1[2]) / 765) * 0.45 * (1 - cliff) +
        ((k1[0] + k1[1] + k1[2]) / 765) * (0.45 + 0.7 * cliff)
      const rVal = (map.sandShore && wd > -40 ? 0.88 : 0.92) * (1 - wet * 0.5) + 0.34 * wet * 0.5
      const rByte = clamp(rVal * 255, 65, 250) | 0
      const ri = hi * 4
      rOut[ri] = rByte
      rOut[ri + 1] = rByte
      rOut[ri + 2] = rByte
      rOut[ri + 3] = 255
    }
  }
  rctx.putImageData(rImg, 0, 0)
  const norm = makeNormalFromMicroH(microH, rw, rh, 2.8)
  return { albedo, norm, rough }
}

// Detailed multi-layered conifer pine with furrowed bark trunk & fuller needle boughs.
export function pine(seed: number) {
  const spraysByLevel: number[][] = []
  const p = new Parts(),
    random = rng(seed)
  p.round(0x6b4730, 0, 14, 0, 1.8, 4.4, 28, 'bark', 8)
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + random() * 0.5
    p.rod(
      0x5c3c28,
      [sin(a) * 1.4, 8, cos(a) * 1.4],
      [sin(a) * 5.2, -1, cos(a) * 5.2],
      1.1,
      2.2,
      'bark',
      6,
    )
  }
  const palette = [
    [0x1a3f2f, 0x245539, 0x356d42, 0x4f8444, 0x6c9c4a],
    [0x1e3b28, 0x2c5632, 0x416e34, 0x5d8739, 0x7da041],
    [0x193f3b, 0x24594e, 0x347158, 0x4d8a5e, 0x6ea060],
  ][seed % 3]
  for (let level = 0; level < 5; level++) {
    const r = 23.5 - level * 3.35
    const y = 9 + level * 10.5
    const geo = new T.CylinderGeometry(0.05, 1, 1, 22, 2, true)
    const v = geo.attributes.position
    const color = palette[level]
    for (let i = 0; i < v.count; i++) {
      const ring = Math.floor(i / 23)
      const col = i % 23
      const tip = ring === 2 && col % 2 === 1
      const factor = (tip ? 1.14 : 0.72) + random() * 0.34
      v.setXYZ(
        i,
        v.getX(i) * factor,
        v.getY(i) + (tip ? -0.14 : 0.02) + random() * 0.14,
        v.getZ(i) * factor,
      )
    }
    for (let j = 0; j < 69; j += 23) v.setXYZ(j + 22, v.getX(j), v.getY(j), v.getZ(j))
    geo.computeVertexNormals()
    p.add(geo, color, [0, y + 13.5, 0], [r, 31, r], [0, level * 1.37, 0], 'needles')
    geo.dispose()
    p.round(0x162b21, 0, y + 2.5, 0, r * 0.86, 3.2, 7, 'needles', 9)
    const indices = p.batches.get('needles')!.faces
    const start = indices.length
    const sprays = 7 - Math.floor(level / 3)
    for (let j = 0; j < sprays; j++) {
      const a = ((j + random() * 0.52) * Math.PI * 2) / sprays
      p.round(
        palette[min(level + 1, 4)],
        sin(a) * r * 0.7,
        y + 6.5 + random() * 3.8,
        cos(a) * r * 0.7,
        0.1,
        r * 0.38,
        14 + random() * 6,
        'needles',
        6,
        [-cos(a) * 0.62, 0, sin(a) * 0.62],
      )
    }
    spraysByLevel.push(indices.splice(start))
  }
  const faces = p.batches.get('needles')!.faces
  const tierEnds = [faces.length]
  for (const tier of spraysByLevel) {
    faces.push(...tier)
    tierEnds.push(faces.length)
  }
  const tree = p.build()
  for (const child of tree.children as T.Mesh[]) {
    if (child.material === materials.needles) child.geometry.userData.tierEnds = tierEnds
  }
  return tree
}

function palm(seed: number) {
  const p = new Parts(),
    rand = rng(seed)
  const h = 44 + rand() * 14
  const leanX = 8 + rand() * 7
  let px = 0,
    py = -2,
    pz = 0
  const segs = 6
  for (let i = 1; i <= segs; i++) {
    const t = i / segs
    const nx = leanX * t * t
    const ny = h * t
    const nz = sin(t * 2) * 2
    p.rod(i % 2 ? 0x8b6745 : 0x765637, [px, py, pz], [nx, ny, nz], 1.7 + (1 - t) * 1.6, 2.0 + (1 - t) * 1.8, 'bark', 6)
    px = nx
    py = ny
    pz = nz
  }
  for (let i = 0; i < 3; i++) {
    const a = (i * Math.PI * 2) / 3 + rand()
    p.orb(0x52391d, px + cos(a) * 2.4, py - 2.2, pz + sin(a) * 2.4, 2.2, 2.4, 2.2, 'bark')
  }
  const fronds = 7
  for (let i = 0; i < fronds; i++) {
    const a = (i / fronds) * Math.PI * 2 + rand() * 0.25
    const col = i % 2 ? 0x3b8a3e : 0x52a346
    const len = 24 + rand() * 7
    const mx = px + cos(a) * len * 0.55
    const mz = pz + sin(a) * len * 0.55
    const ex = px + cos(a) * len
    const ez = pz + sin(a) * len
    p.rod(col, [px, py + 1, pz], [mx, py + 7, mz], 3.2, 1.8, 'cloth', 5)
    p.rod(col, [mx, py + 7, mz], [ex, py - 4, ez], 0.4, 3.0, 'cloth', 5)
  }
  return p.build()
}

function trackMesh(
  scene: T.Scene,
  obj: T.Object3D,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
) {
  scene.add(obj)
  added.push(obj)
  obj.traverse((child) => {
    const mesh = child as T.Mesh
    if (mesh.geometry) ownGeos.add(mesh.geometry)
  })
}

function forest(scene: T.Scene, added: T.Object3D[], ownGeos: Set<T.BufferGeometry>) {
  const rand = rng(128)
  for (let i = 0; i < 3; i++) {
    const template = pine(i + 3).children as T.Mesh[]
    for (const child of template) ownGeos.add(child.geometry)
    const tiles = new Map<string, T.Matrix4[]>()
    const o = new T.Object3D()
    for (let x = -70; x < 1640; x += 28)
      for (let z = -110; z < 1160; z += 26) {
        if (
          border(x, z) < 26 + sin(x * 0.033) * 12 + cos(z * 0.05) * 10 ||
          bank(x, z) < 0 ||
          rand() > 0.32
        )
          continue
        o.position.set(x + rand() * 16, ground(x, z) - 5, z + rand() * 19)
        const s = 0.68 + rand() * 0.74
        o.scale.set(s, s * (0.82 + rand() * 0.38), s)
        o.rotation.y = rand() * Math.PI * 2
        o.updateMatrix()
        const cell = [Math.floor(x / 300), Math.floor(z / 300)].join('/')
        if (!tiles.has(cell)) tiles.set(cell, [])
        tiles.get(cell)!.push(o.matrix.clone())
      }
    for (const matrices of tiles.values())
      for (const { geometry, material } of template) {
        const mesh = new T.InstancedMesh(geometry, material, matrices.length)
        matrices.forEach((m, j) => mesh.setMatrixAt(j, m))
        mesh.castShadow = true
        mesh.receiveShadow = true
        const tierEnds: number[] | undefined = geometry.userData.tierEnds
        if (tierEnds) {
          mesh.computeBoundingSphere()
          const center = mesh.boundingSphere!.center
          mesh.onBeforeRender = (_renderer, _scene, camera) => {
            const dist = center.distanceTo(camera.position)
            const tier = clamp(Math.floor((940 - dist) / 56), 0, tierEnds.length - 1)
            geometry.setDrawRange(0, tierEnds[tier])
          }
          mesh.onAfterRender = () => geometry.setDrawRange(0, Infinity)
        }
        scene.add(mesh)
        added.push(mesh)
      }
  }
}

function genericForest(
  scene: T.Scene,
  map: MapSpec,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
) {
  const rand = rng(map.id === 'lost_temple' ? 301 : map.id === 'turtle_rock' ? 409 : map.id === 'echo_isles' ? 503 : 617)
  const step = max(map.w, map.h) > 1600 ? 32 : 28
  for (let i = 0; i < 3; i++) {
    const template = pine(i + 3).children as T.Mesh[]
    for (const child of template) ownGeos.add(child.geometry)
    const tiles = new Map<string, T.Matrix4[]>()
    const o = new T.Object3D()
    for (let x = -110; x < map.w + 120; x += step) {
      for (let z = -110; z < map.h + 120; z += step) {
        const density = map.forestDensity({ x, y: z })
        const bd = map.borderDist({ x, y: z })
        const chance = bd > 30 ? max(density * 0.56, 0.42) : density * 0.36
        if (density <= 0 || rand() > chance) continue
        const px = x + rand() * 14
        const pz = z + rand() * 14
        if (map.waterDepth({ x: px, y: pz }) > -6 || map.isCliffBlocked({ x: px, y: pz })) continue
        o.position.set(px, map.elevation({ x: px, y: pz }) - 5, pz)
        const s = 0.68 + rand() * 0.66
        o.scale.set(s, s * (0.82 + rand() * 0.36), s)
        o.rotation.y = rand() * Math.PI * 2
        o.updateMatrix()
        const cell = [Math.floor(px / 340), Math.floor(pz / 340)].join('/')
        if (!tiles.has(cell)) tiles.set(cell, [])
        tiles.get(cell)!.push(o.matrix.clone())
      }
    }
    for (const matrices of tiles.values()) {
      for (const { geometry, material } of template) {
        const mesh = new T.InstancedMesh(geometry, material, matrices.length)
        matrices.forEach((m, j) => mesh.setMatrixAt(j, m))
        mesh.castShadow = true
        mesh.receiveShadow = true
        const tierEnds: number[] | undefined = geometry.userData.tierEnds
        if (tierEnds) {
          mesh.computeBoundingSphere()
          const center = mesh.boundingSphere!.center
          mesh.onBeforeRender = (_renderer, _scene, camera) => {
            const dist = center.distanceTo(camera.position)
            const tier = clamp(Math.floor((940 - dist) / 56), 0, tierEnds.length - 1)
            geometry.setDrawRange(0, tierEnds[tier])
          }
          mesh.onAfterRender = () => geometry.setDrawRange(0, Infinity)
        }
        scene.add(mesh)
        added.push(mesh)
      }
    }
  }
  // Tropical palms accenting Echo Isles sandy beaches!
  if (map.id === 'echo_isles') {
    const palmTpl = palm(77).children as T.Mesh[]
    for (const child of palmTpl) ownGeos.add(child.geometry)
    const mats: T.Matrix4[] = []
    const o = new T.Object3D()
    for (let i = 0; i < 650 && mats.length < 48; i++) {
      const px = 120 + rand() * (map.w - 240)
      const pz = 140 + rand() * (map.h - 240)
      const wd = map.waterDepth({ x: px, y: pz })
      if (wd < -52 || wd > -14) continue
      if (minRoadDist(px, pz, map.roads) < 38) continue
      if (minDistPt(px, pz, [...map.mines, ...map.groves, ...map.camps]) < 62) continue
      if (map.bridges.some((b) => bridgeEdgeDist(px, pz, b) < 32)) continue
      o.position.set(px, map.elevation({ x: px, y: pz }) - 1.5, pz)
      const s = 0.72 + rand() * 0.42
      o.scale.set(s, s, s)
      o.rotation.y = rand() * Math.PI * 2
      o.updateMatrix()
      mats.push(o.matrix.clone())
    }
    if (mats.length) {
      for (const { geometry, material } of palmTpl) {
        const mesh = new T.InstancedMesh(geometry, material, mats.length)
        mats.forEach((m, j) => mesh.setMatrixAt(j, m))
        mesh.castShadow = true
        mesh.receiveShadow = true
        scene.add(mesh)
        added.push(mesh)
      }
    }
  }
}

// Multi-blade curved meadow grass tuft geometry (6 blades per tuft) with root-to-tip vertex color AO.
function buildGrassTuftGeometry(distant = false) {
  const positions: number[] = []
  const normals: number[] = []
  const colors: number[] = []
  const rand = rng(4242)
  const blades = 6
  const rootCol = new T.Color(0x2d441d)
  const tipCol = new T.Color(0x7c973e)
  const c = new T.Color()
  for (let i = 0; i < blades; i++) {
    const angle = (i / blades) * Math.PI * 2 + (rand() - 0.5) * 0.45
    const ox = cos(angle) * (0.7 + rand() * 1.1)
    const oz = sin(angle) * (0.7 + rand() * 1.1)
    const h = 4.4 + rand() * 3.8
    const w = 0.75 + rand() * 0.42
    const lean = 1.6 + rand() * 2.2
    const dirX = cos(angle)
    const dirZ = sin(angle)
    const sideX = -dirZ * w
    const sideZ = dirX * w
    const nx = dirX * 0.35
    const nz = dirZ * 0.35
    const nl = Math.hypot(nx, 0.9, nz)
    const b0 = [ox - sideX, 0, oz - sideZ]
    const b1 = [ox + sideX, 0, oz + sideZ]
    const m0 = [
      ox - sideX * 0.58 + dirX * lean * 0.42,
      h * 0.54,
      oz - sideZ * 0.58 + dirZ * lean * 0.42,
    ]
    const m1 = [
      ox + sideX * 0.58 + dirX * lean * 0.42,
      h * 0.54,
      oz + sideZ * 0.58 + dirZ * lean * 0.42,
    ]
    const tip = [ox + dirX * lean, h, oz + dirZ * lean]
    const pushV = (p: number[], t: number) => {
      positions.push(p[0], p[1], p[2])
      normals.push(nx / nl, 0.9 / nl, nz / nl)
      c.copy(rootCol).lerp(tipCol, t)
      colors.push(c.r, c.g, c.b)
    }
    pushV(b0, 0)
    pushV(b1, 0)
    if (!distant) {
      pushV(m1, 0.55)
      pushV(b0, 0)
      pushV(m1, 0.55)
      pushV(m0, 0.55)
      pushV(m0, 0.55)
      pushV(m1, 0.55)
    }
    pushV(tip, 1)
  }
  const g = new T.BufferGeometry()
  g.setAttribute('position', new T.Float32BufferAttribute(positions, 3))
  g.setAttribute('normal', new T.Float32BufferAttribute(normals, 3))
  g.setAttribute('color', new T.Float32BufferAttribute(colors, 3))
  return g
}

function makeGrassMat(grassTime: { value: number }) {
  const mat = new T.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.9,
    metalness: 0.0,
    side: T.DoubleSide,
  })
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.grassTime = grassTime
    shader.vertexShader =
      'uniform float grassTime;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vec4 wp = modelMatrix * instanceMatrix * vec4(0.,0.,0.,1.);
        float sway = sin(grassTime * 1.85 + wp.x * 0.065 + wp.z * 0.045) * 0.95
                   + sin(grassTime * 3.1 + wp.x * 0.13 - wp.z * 0.09) * 0.32;
        float hMask = smoothstep(0.5, 6.0, position.y);
        transformed.x += sway * hMask * 1.1;
        transformed.z += sway * hMask * 0.55;`,
      )
  }
  return mat
}

function meadows(
  scene: T.Scene,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
) {
  const geo = buildGrassTuftGeometry(),
    far = buildGrassTuftGeometry(true)
  ownGeos.add(geo)
  ownGeos.add(far)
  const grassTime = { value: 0 }
  const mat = makeGrassMat(grassTime)
  ownMats.add(mat)
  const rand = rng(9081)
  const matrices: T.Matrix4[] = []
  const colors: T.Color[] = []
  const o = new T.Object3D()
  const col = new T.Color()
  for (let i = 0; i < 6500 && matrices.length < 4400; i++) {
    const x = 60 + rand() * (W - 120)
    const z = 140 + rand() * (H - 280)
    const b = bank(x, z)
    if (b < 11 || border(x, z) > 46) continue
    const home = x < 780 ? 361 : 1218
    const yard = Math.hypot(x - home, (z - 445) * 1.2)
    if (yard < 118) continue
    if (x > 890 && yard < 210) continue
    const dist = abs(x - home)
    const ru = clamp((dist - 66) / 200, 0, 1)
    const route = ru * ru * (3 - 2 * ru) + 0.045 * sin(dist * 0.05) * sin(ru * Math.PI)
    const roadDist = min(abs(z - (450 - 173 * route)), abs(z - (463 + 234 * route)))
    if (x > 300 && x < 1260 && roadDist < 20) continue
    const y = height(x, z)
    o.position.set(x, y - 0.5, z)
    const s = 0.72 + rand() * 0.56
    o.scale.set(s, s * (0.56 + rand() * 0.42), s)
    o.rotation.y = rand() * Math.PI * 2
    o.updateMatrix()
    matrices.push(o.matrix.clone())
    const dry = rand() > 0.74 ? 0.14 : 0
    const tone = 0.76 + rand() * 0.34
    col.setRGB(tone * (0.95 + dry), tone * (1.02 - dry * 0.15), tone * (0.82 - dry * 0.2))
    colors.push(col.clone())
  }
  const tiles = new Map<number, number[]>()
  matrices.forEach((m, i) => {
    const key = Math.floor(m.elements[12] / 256) + Math.floor(m.elements[14] / 256) * 8
    if (!tiles.has(key)) tiles.set(key, [])
    tiles.get(key)!.push(i)
  })
  for (const [key, indices] of tiles) {
    const patch = new T.LOD()
    patch.position.set((key % 8) * 256 + 128, 0, Math.floor(key / 8) * 256 + 128)
    const nearMesh = new T.InstancedMesh(geo, mat, indices.length)
    const farMesh = new T.InstancedMesh(far, mat, indices.length)
    indices.forEach((index, i) => {
      const m = matrices[index]
      m.elements[12] -= patch.position.x
      m.elements[14] -= patch.position.z
      nearMesh.setMatrixAt(i, m)
      nearMesh.setColorAt(i, colors[index])
    })
    farMesh.instanceMatrix = nearMesh.instanceMatrix
    farMesh.instanceColor = nearMesh.instanceColor
    nearMesh.receiveShadow = farMesh.receiveShadow = true
    patch.addLevel(nearMesh, 0)
    patch.addLevel(farMesh, 760, 0.1)
    scene.add(patch)
    added.push(patch)
  }
  return grassTime
}

function genericMeadows(
  scene: T.Scene,
  map: MapSpec,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
) {
  const geo = buildGrassTuftGeometry(),
    far = buildGrassTuftGeometry(true)
  ownGeos.add(geo)
  ownGeos.add(far)
  const grassTime = { value: 0 }
  const mat = makeGrassMat(grassTime)
  ownMats.add(mat)
  const rand = rng(map.id === 'lost_temple' ? 8101 : map.id === 'turtle_rock' ? 8209 : map.id === 'echo_isles' ? 8317 : 8423)
  const bases = [map.playerBase, map.rivalBase, ...map.extraBases]
  const matrices: T.Matrix4[] = []
  const colors: T.Color[] = []
  const o = new T.Object3D()
  const col = new T.Color()
  const sandCutoff = map.sandShore ? -34 : -10
  for (let i = 0; i < 8200 && matrices.length < 4600; i++) {
    const x = 90 + rand() * (map.w - 180)
    const z = 90 + rand() * (map.h - 180)
    const pt = { x, y: z }
    if (map.waterDepth(pt) > sandCutoff || map.isCliffBlocked(pt) || map.borderDist(pt) > 36) continue
    if (minDistPt(x, z, bases) < 108) continue
    if (minRoadDist(x, z, map.roads) < 22) continue
    if (map.landmarks.some((lm) => hypot(x - lm.x, z - lm.y) < lm.r + 32)) continue
    if (map.bridges.some((b) => bridgeEdgeDist(x, z, b) < 26)) continue
    const y = map.elevation(pt)
    o.position.set(x, y - 0.5, z)
    const s = 0.72 + rand() * 0.56
    o.scale.set(s, s * (0.56 + rand() * 0.42), s)
    o.rotation.y = rand() * Math.PI * 2
    o.updateMatrix()
    matrices.push(o.matrix.clone())
    const dry = rand() > 0.72 ? 0.14 : 0
    const tone = 0.76 + rand() * 0.34
    if (map.theme === 'ruins') col.setRGB(tone * (0.86 + dry * 0.6), tone * 0.96, tone * 0.80)
    else if (map.theme === 'coastal') col.setRGB(tone * (0.88 + dry), tone * 1.1, tone * 0.76)
    else if (map.theme === 'meadow') col.setRGB(tone * (0.86 + dry), tone * 1.08, tone * 0.74)
    else col.setRGB(tone * (0.98 + dry), tone * 1.02, tone * 0.78)
    colors.push(col.clone())
  }
  const cols = Math.ceil(map.w / 256)
  const tiles = new Map<number, number[]>()
  matrices.forEach((m, i) => {
    const key = Math.floor(m.elements[12] / 256) + Math.floor(m.elements[14] / 256) * cols
    if (!tiles.has(key)) tiles.set(key, [])
    tiles.get(key)!.push(i)
  })
  for (const [key, indices] of tiles) {
    const patch = new T.LOD()
    patch.position.set((key % cols) * 256 + 128, 0, Math.floor(key / cols) * 256 + 128)
    const nearMesh = new T.InstancedMesh(geo, mat, indices.length)
    const farMesh = new T.InstancedMesh(far, mat, indices.length)
    indices.forEach((index, i) => {
      const m = matrices[index]
      m.elements[12] -= patch.position.x
      m.elements[14] -= patch.position.z
      nearMesh.setMatrixAt(i, m)
      nearMesh.setColorAt(i, colors[index])
    })
    farMesh.instanceMatrix = nearMesh.instanceMatrix
    farMesh.instanceColor = nearMesh.instanceColor
    nearMesh.receiveShadow = farMesh.receiveShadow = true
    patch.addLevel(nearMesh, 0)
    patch.addLevel(farMesh, 760, 0.1)
    scene.add(patch)
    added.push(patch)
  }
  return grassTime
}

function bridge(p: Parts, z: number) {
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
function genericBridge(p: Parts, b: MapBridge, map: MapSpec) {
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

function campProps(p: Parts, cx: number, cz: number, tier: MapCamp['tier'] = 'orange') {
  const cy = height(cx, cz)
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2
    p.orb(0x6e6c66, cx + cos(a) * 9, cy + 0.4, cz + sin(a) * 9, 2.6, 2.0, 2.4, 'rock')
  }
  p.round(0x4a2f1d, cx, cy + 0.5, cz, 0.9, 1.1, 9, 'bark', 6, [1.45, 0.6, 0.2])
  p.round(0x4a2f1d, cx, cy + 0.5, cz, 0.9, 1.1, 9, 'bark', 6, [1.45, -0.5, -0.3])
  p.orb(tier === 'green' ? 0xffae3d : tier === 'red' ? 0xff4c24 : 0xff7f1e, cx, cy + 3.2, cz, 3.2, 4.8, 3.2, 'light')
  const flagCol = tier === 'green' ? 0x2f8f45 : tier === 'red' ? 0x9c1f1a : 0x8c2f1b
  for (const s of [-1, 1]) {
    const tx = cx + s * 36
    const tz = cz - 26
    const ty = height(tx, tz)
    p.round(0x5a3a22, tx, ty + 11, tz, 1.3, 1.9, 24, 'bark', 6)
    p.box(flagCol, tx, ty + 17, tz + 1.8, 7, 1.8, 1.2, 'cloth', [0, 0, s * 0.25])
    p.orb(0xd9ccb2, tx, ty + 23.5, tz, 2.3, 2.5, 2.2, 'bone')
  }
}

function buildLandmark(
  scene: T.Scene,
  p: Parts,
  lm: MapLandmark,
  map: MapSpec,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
) {
  const { x, y: z } = lm
  const baseY = map.elevation({ x, y: z })
  if (lm.kind === 'temple') {
    // Lost Temple: stepped ruined ziggurat/dais, cracked pillars, glowing ancient rune braziers & crystal
    p.round(0x6e7366, x, baseY - 2, z, 72, 76, 12, 'stone', 12)
    p.box(0x7c8070, x, baseY + 6, z, 114, 10, 114, 'stone')
    p.box(0x8e9280, x, baseY + 14, z, 84, 9, 84, 'stone')
    p.box(0x9ca08e, x, baseY + 21, z, 52, 7, 52, 'stone')
    // Mossy corner stone stairs pointing toward the 4 causeways
    for (const [dx, dz, rw, rd] of [
      [0, -60, 26, 20],
      [0, 60, 26, 20],
      [-60, 0, 20, 26],
      [60, 0, 20, 26],
    ] as const) {
      p.box(0x8a8c7a, x + dx, baseY + 2, z + dz, rw, 9, rd, 'stone')
      p.box(0x9c9e8b, x + dx * 0.72, baseY + 9, z + dz * 0.72, rw * 0.9, 8, rd * 0.9, 'stone')
    }
    // 4 ruined corner obelisk pillars (varied heights/tilts for ancient ruin silhouette)
    const pillars: [number, number, number, number, number][] = [
      [-48, -48, 56, 0.04, 0.03],
      [48, -48, 28, -0.06, 0.08],
      [-48, 48, 46, 0.05, -0.04],
      [48, 48, 62, -0.02, -0.03],
    ]
    for (const [ox, oz, ph, rx, rz] of pillars) {
      p.box(0x8a8d7a, x + ox, baseY + ph * 0.5 + 8, z + oz, 12, ph, 12, 'stone', [rx, 0, rz])
      p.box(0x5f6457, x + ox, baseY + 12, z + oz, 16, 8, 16, 'stone')
      if (ph > 40) p.taperBox(0x9ca08a, x + ox, baseY + ph + 11, z + oz, 13, 9, 13, 0.2, 0.2, 'stone', [rx, 0, rz])
    }
    // Toppled broken pillar chunk
    p.round(0x848774, x + 64, baseY + 4, z - 36, 4.8, 5.2, 24, 'stone', 6, [1.5, 0.4, 0.6])
    // Central glowing rune pedestal + hovering turquoise ancient crystal
    p.round(0x4b534c, x, baseY + 28, z, 11, 14, 8, 'darkStone', 8)
    p.round(0x48ebd8, x, baseY + 25.5, z, 21, 21, 1.4, 'light', 16)
    p.taperBox(0x63fff0, x, baseY + 44, z, 11, 22, 11, 0.15, 0.15, 'light', [0, 0.78, 0])
    p.taperBox(0x4de6d5, x, baseY + 34, z, 11, 11, 11, 1.0, 1.0, 'light', [Math.PI, 0.78, 0])
    // 4 glowing fire/rune braziers flanking the stairs
    for (const [bx, bz] of [
      [-26, -68],
      [26, -68],
      [-26, 68],
      [26, 68],
    ]) {
      p.box(0x595e54, x + bx, baseY + 6, z + bz, 10, 12, 10, 'stone')
      p.round(0x2d3039, x + bx, baseY + 13, z + bz, 5, 3, 4, 'metal', 8)
      p.orb(0x66fff0, x + bx, baseY + 17.5, z + bz, 3.8, 6.2, 3.8, 'light')
    }
  } else if (lm.kind === 'turtle_rock') {
    // Turtle Rock: sculpted mossy carapace boulder archipelago + glowing pools + ancient island pines
    p.orb(0x6f7868, x, baseY + 4, z, 68, 28, 56, 'rock', [0, 0.4, 0])
    // Segmented domed turtle-shell scute plates
    const scutes: [number, number, number, number, number, number][] = [
      [0, 26, 0, 28, 12, 24],
      [-26, 20, -14, 21, 10, 18],
      [26, 20, -14, 21, 10, 18],
      [-26, 20, 14, 21, 10, 18],
      [26, 20, 14, 21, 10, 18],
      [0, 21, -24, 20, 9, 14],
      [0, 21, 24, 20, 9, 14],
    ]
    for (const [ox, oy, oz, sx, sy, sz] of scutes) {
      p.orb(0x596b4d, x + ox, baseY + oy, z + oz, sx, sy, sz, 'rock')
    }
    // Weathered stone turtle head ridge (pointing north-east) and 4 flipper rocks
    p.orb(0x7c7f70, x + 66, baseY + 7, z - 44, 20, 12, 16, 'rock', [0, -0.5, 0.15])
    for (const [fx, fz, rotY] of [
      [-62, -46, 0.7],
      [62, 46, 0.7],
      [-68, 38, -0.5],
      [18, -72, 0.2],
    ]) {
      p.orb(0x6d7464, x + fx, baseY + 1, z + fz, 26, 7, 13, 'rock', [0, rotY, 0])
    }
    // Glowing turquoise spring pools beside the ancient shell
    for (const [px, pz, r] of [
      [-48, -12, 16],
      [48, 22, 14],
    ]) {
      p.round(0x46e8e0, x + px, baseY + 2.2, z + pz, r, r * 0.85, 1.8, 'light', 14)
      p.orb(0x6e766b, x + px + r * 0.75, baseY + 3, z + pz + 4, 6, 4, 5, 'rock')
    }
    // 3 ancient wind-swept pines perched around the island rim
    const tTree = pine(19)
    for (const [tx, tz, sc] of [
      [-82, 54, 0.82],
      [84, -68, 0.9],
      [-28, 86, 0.72],
    ]) {
      const clone = tTree.clone()
      clone.position.set(x + tx, map.elevation({ x: x + tx, y: z + tz }) - 3, z + tz)
      clone.scale.setScalar(sc)
      clone.rotation.y = tx * 0.13
      trackMesh(scene, clone, added, ownGeos)
    }
  } else if (lm.kind === 'tavern') {
    // Twisted Meadows: cozy timber-and-stone crossroads Tavern with skirted courtyard plinth (zero clipping!)
    let minY = baseY
    let maxY = baseY
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2
      const sy = map.elevation({ x: x + cos(a) * 62, y: z + sin(a) * 62 })
      if (sy < minY) minY = sy
      if (sy > maxY) maxY = sy
    }
    const deckTop = maxY + 1.0
    const skirtH = deckTop - (minY - 8)
    const innY = deckTop + 1.2
    p.round(0x7c7465, x, deckTop - skirtH * 0.5, z, 62, 66, skirtH, 'stone', 24)
    p.round(0x645d50, x, deckTop + 0.6, z, 49, 52, 1.4, 'stone', 24)
    // Stone foundation + warm plaster walls + dark oak timber beams
    p.box(0x7c7468, x, innY + 7, z, 76, 16, 54, 'stone')
    p.box(0xe2d2b0, x, innY + 28, z, 70, 28, 48, 'plaster')
    for (const cx of [-34, 0, 34]) {
      for (const cz of [-23, 23]) {
        p.box(0x4a311e, x + cx, innY + 28, z + cz, 4.5, 30, 4.5, 'wood')
      }
    }
    p.box(0x4a311e, x, innY + 15, z, 73, 3.6, 51, 'wood')
    p.box(0x4a311e, x, innY + 41, z, 73, 3.6, 51, 'wood')
    // Pitched warm terracotta gable roof
    p.poly(
      0x9e3d28,
      [
        [-32, 0],
        [32, 0],
        [0, 28],
      ],
      84,
      [x, innY + 42, z],
      [0, Math.PI / 2, 0],
      'tile',
      0.6,
    )
    // Roof ridge beam & cozy stone chimney
    p.box(0x4d3320, x, innY + 70, z, 86, 3.5, 4.2, 'wood')
    p.box(0x6d685e, x + 22, innY + 62, z - 12, 11, 26, 11, 'stone')
    p.box(0x524c44, x + 22, innY + 76, z - 12, 14, 3, 14, 'stone')
    // Glowing amber hearth windows on both sides
    for (const wz of [-24.4, 24.4]) {
      for (const wx of [-18, 18]) {
        p.box(0xffb647, x + wx, innY + 29, z + wz, 11, 10, 1.4, 'light')
        p.box(0x422b18, x + wx, innY + 29, z + wz + (wz > 0 ? 0.5 : -0.5), 1.4, 11, 1.4, 'wood')
        p.box(0x422b18, x + wx, innY + 29, z + wz + (wz > 0 ? 0.5 : -0.5), 12, 1.4, 1.4, 'wood')
      }
    }
    // Front arched timber entrance door & awning
    p.box(0x4d321c, x, innY + 12, z + 25.5, 14, 19, 3, 'wood')
    p.box(0x8c3926, x, innY + 24, z + 30, 24, 3.2, 12, 'tile', [0.22, 0, 0])
    // Tavern hanging lantern signpost & oak barrels
    p.round(0x4f3420, x - 34, innY + 18, z + 38, 1.4, 2.0, 36, 'wood', 6)
    p.box(0x4f3420, x - 26, innY + 34, z + 38, 18, 2.0, 2.0, 'wood')
    p.box(0xd9b36c, x - 22, innY + 28, z + 38, 10, 9, 1.4, 'cloth')
    p.orb(0xffb845, x - 30, innY + 29, z + 38, 2.6, 3.4, 2.6, 'light')
    for (const [bx, bz] of [
      [28, 32],
      [36, 30],
      [31, 38],
    ]) {
      p.round(0x7c502b, x + bx, innY + 4, z + bz, 4.2, 4.5, 9, 'wood', 8)
    }
  } else if (lm.kind === 'merchant') {
    // Echo Isles: colorful striped canvas market pavilion, potion crates, lantern pole & merchant cart
    p.box(0x8d633c, x, baseY + 1.5, z, 86, 4, 62, 'wood')
    // 4 corner tent poles
    for (const [px, pz] of [
      [-36, -24],
      [36, -24],
      [-36, 24],
      [36, 24],
    ]) {
      p.round(0x5c3c22, x + px, baseY + 22, z + pz, 1.7, 2.1, 42, 'wood', 6)
      p.orb(0xe6be5c, x + px, baseY + 44, z + pz, 2.5, 2.5, 2.5, 'gold')
    }
    // Striped crimson & sunlit cream canopy roof
    for (let i = -3; i <= 3; i++) {
      const col = Math.abs(i) % 2 === 0 ? 0xb8382c : 0xf2e4c2
      p.box(col, x + i * 11, baseY + 41, z, 11.2, 2.5, 58, 'cloth', [0, 0, i * 0.04])
      // Valance flap
      p.box(col, x + i * 11, baseY + 37, z + 29.5, 11.2, 7.5, 1.2, 'cloth')
      p.box(col, x + i * 11, baseY + 37, z - 29.5, 11.2, 7.5, 1.2, 'cloth')
    }
    // Woven carpet + counter + glowing potion crates
    p.box(0x9e322a, x, baseY + 3.8, z + 6, 46, 0.8, 28, 'cloth')
    p.box(0x6e4726, x, baseY + 9.5, z - 10, 48, 12, 12, 'wood')
    for (const [gx, gz, col] of [
      [-14, -10, 0x4df5e2],
      [-4, -10, 0xffaa33],
      [8, -10, 0x73ff7a],
      [18, -10, 0xd88cff],
    ]) {
      p.orb(col, x + gx, baseY + 17.5, z + gz, 2.8, 3.8, 2.8, 'light')
    }
    // Parked wooden merchant cart beside stall
    p.box(0x7c532e, x + 54, baseY + 9, z + 8, 26, 10, 18, 'wood')
    for (const wz of [-10, 10]) {
      p.round(0x4c3018, x + 54, baseY + 6, z + 8 + wz, 6.5, 6.5, 2.4, 'wood', 10, [Math.PI / 2, 0, 0])
    }
    p.box(0xd9b36c, x + 54, baseY + 16, z + 8, 18, 7, 13, 'cloth')
    // Warm standing market lantern pole
    p.round(0x4f3420, x - 48, baseY + 18, z + 16, 1.3, 1.8, 36, 'wood', 6)
    p.orb(0xffbe4a, x - 44, baseY + 32, z + 16, 3.0, 4.0, 3.0, 'light')
  }
}

function stream(
  scene: T.Scene,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
) {
  const geo = new T.PlaneGeometry(380, H, 52, 148)
  geo.rotateX(-Math.PI / 2)
  geo.translate(750, -6, H / 2)
  const pos = geo.attributes.position
  const depths = new Float32Array(pos.count)
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i),
      z = pos.getZ(i)
    depths[i] = -bank(x, z) - 4 - ground(x, z)
  }
  geo.setAttribute('shore', new T.BufferAttribute(depths, 1))
  const time = { value: 0 }
  const water = new T.MeshPhongMaterial({ specular: 0xc2d9e8, shininess: 68 })
  water.onBeforeCompile = (shader) => {
    shader.uniforms.flowTime = time
    shader.vertexShader =
      'attribute float shore; varying vec3 stream;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\nstream=vec3(position.xz,shore);',
      )
    shader.fragmentShader =
      'uniform float flowTime; varying vec3 stream;\n' +
      shader.fragmentShader
        .replace(
          '#include <color_fragment>',
          `
      vec2 p=stream.xy;
      float t=flowTime;
      float swell=sin(p.x*.073+sin(p.y*.081-t*.6)*2.);
      float wave=sin(p.y*.39-t*2.3+swell*2.3+p.x*.063);
      float curl=sin(p.y*.81+p.x*.17-t*3.4+wave*1.2);
      float ripple=sin(p.x*.31+p.y*.56-t*2.+swell+curl*.8);
      float edge=stream.z+wave*1.25+ripple*.5;
      float shallows=1.-smoothstep(0.,36.,edge+5.*swell);
      vec3 deep=mix(vec3(.008,.062,.108),vec3(.021,.185,.226),
                    .5+.22*swell+.1*wave+.06*curl+.08*ripple);
      vec3 lagoon=mix(deep,vec3(.085,.34,.28),shallows);
      float caust=smoothstep(0.55,1.,sin(p.x*.42+t*1.2)*sin(p.y*.38-t*1.6));
      lagoon += shallows*caust*vec3(.06,.11,.09);
      float foam=(1.-smoothstep(.1,4.6,abs(edge-2.)))*smoothstep(-.65,1.,wave+ripple);
      float chop=sin(p.x*.89+sin(p.y*.5+t)*2.3+t)+sin(p.y*1.35-t*3.+p.x*.49);
      float glitter=smoothstep(2.35,3.3,wave+curl+ripple+.45*chop);
      float bridge=min(abs(p.y-277.),abs(p.y-697.));
      float fresnel=pow(1.-clamp(dot(normalize(vViewPosition),vec3(0.,1.,0.)),0.,1.),3.);
      vec3 skyRef=vec3(.22,.36,.48)*fresnel*.48;
      diffuseColor.rgb=(lagoon+skyRef+foam*vec3(.34,.47,.46)+glitter*vec3(.45,.62,.66))*
        mix(.32,1.,smoothstep(16.,36.,bridge+wave*1.4));`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `
        vec3 waterNormal=vec3(.13*ripple+.06*swell,1.,.13*curl+.1*wave);
        normal=normalize(mat3(viewMatrix)*waterNormal);`,
        )
  }
  const mesh = new T.Mesh(geo, water)
  mesh.receiveShadow = true
  scene.add(mesh)
  added.push(mesh)
  ownGeos.add(geo)
  ownMats.add(water)
  return time
}

// Shoreline-aware animated water plane driven by a DataTexture baked from map.waterDepth().
function genericWater(
  scene: T.Scene,
  map: MapSpec,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
  ownMats: Set<T.Material>,
  ownTexs: Set<T.Texture>,
) {
  const N = 256
  const data = new Uint8Array(N * N * 4)
  for (let j = 0; j < N; j++) {
    const z = ((j + 0.5) / N) * map.h
    for (let i = 0; i < N; i++) {
      const x = ((i + 0.5) / N) * map.w
      const wd = map.waterDepth({ x, y: z })
      const dNorm = clamp((wd + 64) / 192, 0, 1)
      let bShadow = 1
      for (const b of map.bridges) {
        const bd = bridgeEdgeDist(x, z, b)
        if (bd < 18) {
          bShadow = min(bShadow, smoothstep(-4, 18, bd) * 0.62 + 0.38)
        }
      }
      const idx = (j * N + i) * 4
      data[idx] = Math.round(dNorm * 255)
      data[idx + 1] = Math.round(bShadow * 255)
      data[idx + 2] = 0
      data[idx + 3] = 255
    }
  }
  const shoreTex = new T.DataTexture(data, N, N, T.RGBAFormat)
  shoreTex.flipY = false
  shoreTex.magFilter = T.LinearFilter
  shoreTex.minFilter = T.LinearFilter
  shoreTex.wrapS = T.ClampToEdgeWrapping
  shoreTex.wrapT = T.ClampToEdgeWrapping
  shoreTex.needsUpdate = true
  ownTexs.add(shoreTex)

  const geo = new T.PlaneGeometry(map.w, map.h, 1, 1)
  geo.rotateX(-Math.PI / 2)
  geo.translate(map.w / 2, -1.1, map.h / 2)

  const palette =
    map.theme === 'coastal'
      ? {
          deep: new T.Vector3(0.012, 0.16, 0.27),
          mid: new T.Vector3(0.032, 0.28, 0.36),
          shallow: new T.Vector3(0.095, 0.44, 0.42),
        }
      : map.theme === 'summer'
        ? {
            deep: new T.Vector3(0.010, 0.11, 0.20),
            mid: new T.Vector3(0.025, 0.21, 0.29),
            shallow: new T.Vector3(0.075, 0.35, 0.31),
          }
        : map.theme === 'ruins'
          ? {
              deep: new T.Vector3(0.008, 0.078, 0.12),
              mid: new T.Vector3(0.020, 0.155, 0.18),
              shallow: new T.Vector3(0.06, 0.25, 0.22),
            }
          : {
              deep: new T.Vector3(0.014, 0.13, 0.22),
              mid: new T.Vector3(0.028, 0.23, 0.30),
              shallow: new T.Vector3(0.08, 0.33, 0.33),
            }

  const time = { value: 0 }
  const water = new T.MeshPhongMaterial({
    specular: 0x243e48,
    shininess: 38,
    transparent: true,
    depthWrite: true,
  })
  water.onBeforeCompile = (shader) => {
    shader.uniforms.flowTime = time
    shader.uniforms.shoreMap = { value: shoreTex }
    shader.uniforms.uMapSize = { value: new T.Vector2(map.w, map.h) }
    shader.uniforms.uDeep = { value: palette.deep }
    shader.uniforms.uMid = { value: palette.mid }
    shader.uniforms.uShallow = { value: palette.shallow }
    shader.vertexShader =
      'varying vec2 vWaterXZ; varying vec2 vWaterUv;\nuniform vec2 uMapSize;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        vec4 wPos = modelMatrix * vec4(transformed, 1.0);
        vWaterXZ = wPos.xz;
        vWaterUv = clamp(wPos.xz / uMapSize, 0.0, 1.0);`,
      )
    shader.fragmentShader =
      `uniform float flowTime;
       uniform sampler2D shoreMap;
       uniform vec3 uDeep;
       uniform vec3 uMid;
       uniform vec3 uShallow;
       varying vec2 vWaterXZ;
       varying vec2 vWaterUv;\n` +
      shader.fragmentShader
        .replace(
          '#include <color_fragment>',
          `
      vec2 sd = texture2D(shoreMap, vWaterUv).rg;
      float depth = sd.r * 192.0 - 64.0;
      if (depth < -1.4) discard;
      float bridgeShade = sd.g;
      vec2 p = vWaterXZ;
      float t = flowTime;
      float swell = sin(p.x * 0.068 + sin(p.y * 0.075 - t * 0.55) * 2.0);
      float wave = sin(p.y * 0.34 - t * 2.1 + swell * 2.0 + p.x * 0.09);
      float curl = sin(p.y * 0.72 + p.x * 0.21 - t * 3.1 + wave * 1.1);
      float ripple = sin(p.x * 0.29 + p.y * 0.52 - t * 1.9 + swell + curl * 0.7);
      float edge = depth + wave * 1.4 + ripple * 0.55;
      float shallows = 1.0 - smoothstep(0.0, 44.0, edge + 4.5 * swell);
      vec3 deepCol = mix(uDeep, uMid, clamp(0.5 + 0.22 * swell + 0.1 * wave + 0.08 * ripple, 0.0, 1.0));
      vec3 col = mix(deepCol, uShallow, shallows);
      float caust = smoothstep(0.54, 1.0, sin(p.x * 0.38 + t * 1.2) * sin(p.y * 0.35 - t * 1.5));
      col += shallows * caust * vec3(0.055, 0.095, 0.085);
      float foam = (1.0 - smoothstep(0.2, 5.0, abs(edge - 2.2))) * smoothstep(-0.55, 1.0, wave + ripple);
      float chop = sin(p.x * 0.85 + sin(p.y * 0.48 + t) * 2.2 + t) + sin(p.y * 1.28 - t * 2.8 + p.x * 0.46);
      float glitter = smoothstep(2.45, 3.35, wave + curl + ripple + 0.45 * chop);
      float fresnel = pow(1.0 - clamp(dot(normalize(vViewPosition), vec3(0.0, 1.0, 0.0)), 0.0, 1.0), 3.2);
      vec3 skyRef = vec3(0.16, 0.28, 0.36) * fresnel * 0.26;
      diffuseColor.rgb = (col + skyRef + foam * vec3(0.25, 0.33, 0.33) + glitter * vec3(0.16, 0.24, 0.26)) * bridgeShade;
      diffuseColor.a = smoothstep(-1.2, 2.6, depth);`,
        )
        .replace(
          '#include <normal_fragment_maps>',
          `
      vec3 waterNormal = vec3(0.12 * ripple + 0.06 * swell, 1.0, 0.12 * curl + 0.09 * wave);
      normal = normalize(mat3(viewMatrix) * waterNormal);`,
        )
  }
  const mesh = new T.Mesh(geo, water)
  mesh.receiveShadow = true
  scene.add(mesh)
  added.push(mesh)
  ownGeos.add(geo)
  ownMats.add(water)
  return time
}

function makeTerrainMaterial(
  albedo: HTMLCanvasElement,
  norm: HTMLCanvasElement,
  rough: HTMLCanvasElement,
  ownTexs: Set<T.Texture>,
  ownMats: Set<T.Material>,
) {
  const tex = new T.CanvasTexture(albedo)
  tex.colorSpace = T.SRGBColorSpace
  tex.anisotropy = 8
  const normalMap = new T.CanvasTexture(norm)
  normalMap.colorSpace = T.NoColorSpace
  normalMap.anisotropy = 4
  const roughnessMap = new T.CanvasTexture(rough)
  roughnessMap.colorSpace = T.NoColorSpace
  ownTexs.add(tex)
  ownTexs.add(normalMap)
  ownTexs.add(roughnessMap)

  const landMat = new T.MeshStandardMaterial({
    map: tex,
    normalMap,
    normalScale: new T.Vector2(1.15, 1.15),
    roughnessMap,
    roughness: 1.0,
    metalness: 0.0,
  })
  // Vision chains onto this onBeforeCompile hook rather than replacing it.
  landMat.onBeforeCompile = (shader) => {
    shader.vertexShader =
      'varying vec3 vTerrainWorld;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\nvTerrainWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;',
      )
    shader.fragmentShader =
      'varying vec3 vTerrainWorld;\n' +
      shader.fragmentShader.replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        float micro = sin(vTerrainWorld.x * 1.9 + sin(vTerrainWorld.z * 2.1)) *
                      cos(vTerrainWorld.z * 1.7 + sin(vTerrainWorld.x * 1.6));
        diffuseColor.rgb *= (0.97 + 0.045 * micro);`,
      )
  }
  ownMats.add(landMat)
  return landMat
}

export function landscape(scene: T.Scene, map: MapSpec = MAPS.valley) {
  setActiveMap(map)
  const added: T.Object3D[] = []
  const ownGeos = new Set<T.BufferGeometry>()
  const ownMats = new Set<T.Material>()
  const ownTexs = new Set<T.Texture>()
  const dispose = () => {
    for (const obj of added) scene.remove(obj)
    for (const g of ownGeos) g.dispose()
    for (const m of ownMats) m.dispose()
    for (const t of ownTexs) t.dispose()
    added.length = 0
    ownGeos.clear()
    ownMats.clear()
    ownTexs.clear()
  }

  if (map.id === 'valley') {
    const { albedo, norm, rough } = terrainMaps()
    const landMat = makeTerrainMaterial(albedo, norm, rough, ownTexs, ownMats)
    const geo = new T.PlaneGeometry(W, H, 256, 170)
    geo.rotateX(-Math.PI / 2)
    geo.translate(W / 2, 0, H / 2)
    const v = geo.attributes.position
    for (let i = 0; i < v.count; i++) {
      const x = v.getX(i),
        z = v.getZ(i)
      v.setY(i, ground(x, z) + clamp(bank(x, z) - 2, -26, 0))
    }
    geo.computeVertexNormals()
    ownGeos.add(geo)
    const land = new T.Mesh(geo, landMat)
    land.receiveShadow = true
    scene.add(land)
    added.push(land)

    const rand = rng(576)
    const p = new Parts()
    const patches = new Map<number, Parts>()
    function patchAt(x: number, z: number) {
      const key = Math.floor(x / 384) + Math.floor(z / 342) * 4
      if (!patches.has(key)) patches.set(key, new Parts())
      return patches.get(key)!
    }
    for (let z = 0; z < H; z += 5.5) {
      if (abs(z - 277) < 28 || abs(z - 697) < 28) continue
      for (const edge of river(z)) {
        const x = edge + rand() * 20 - 10
        const r = 3.2 + rand() * 7.2
        patchAt(x, z).orb(
          rand() < 0.5 ? 0x767b78 : 0x6c6556,
          x,
          height(x, z) - 2.1,
          z,
          r * 1.32,
          r * 0.92,
          r,
          'rock',
          [rand() * 0.4, rand() * 3, rand() * 0.4],
        )
      }
    }
    const reeds = rng(914)
    for (let i = 0; i < 160; i++) {
      const z = reeds() * H
      if (min(abs(z - 277), abs(z - 697)) < 40) continue
      const side = i % 2
      const x = river(z)[side] + (2 * side - 1) * (3 + reeds() * 11)
      for (let j = 0; j < 7; j++) {
        const a = x + reeds() * 6
        const b = z + reeds() * 8
        const h = 6 + reeds() * 9
        patchAt(x, z).round(
          j % 2 ? 0x7f9a3e : 0x456638,
          a,
          height(a, b) + h * 0.36,
          b,
          0.1,
          0.75,
          h,
          'cloth',
          4,
          [reeds() * 0.6 - 0.3, 0, reeds() * 0.6 - 0.3],
        )
      }
    }
    for (let i = 0; i < 420; i++) {
      const x = rand() * W
      const z = rand() * H
      if (
        bank(x, z) < 12 ||
        border(x, z) > 48 ||
        (abs(z - 445) < 140 && min(abs(x - 361), abs(x - 1218)) < 160)
      )
        continue
      const y = height(x, z)
      if (i < 130) {
        const r = 2.4 + rand() * 4.8
        patchAt(x, z).orb(rand() < 0.6 ? 0x7a786e : 0x676b5e, x, y - 0.4, z, r * 1.35, r * 0.72, r, 'rock', [
          rand() * 0.3,
          rand() * 3,
          rand() * 0.3,
        ])
      } else {
        const col = rand() > 0.5 ? 0xeed264 : rand() > 0.5 ? 0xd9c2f5 : 0xf4eee0
        for (let f = 0; f < 3; f++) {
          patchAt(x, z).orb(col, x + (rand() - 0.5) * 6, y + 1.8, z + (rand() - 0.5) * 6, 1.0, 0.75, 1.0, 'cloth')
        }
      }
    }
    for (const patch of patches.values()) trackMesh(scene, patch.build(), added, ownGeos)
    for (const bz of [277, 697]) {
      const [rw, re] = river(bz)
      for (const lx of [rw - 30, re + 30]) {
        const ly = height(lx, bz + 26)
        p.round(0x5b4a36, lx, ly + 8, bz + 26, 1.2, 1.8, 17, 'wood', 6)
        p.box(0x5b4a36, lx + (lx < 750 ? 2 : -2), ly + 16, bz + 26, 5, 1.5, 1.5, 'wood')
        p.orb(0xffb43d, lx + (lx < 750 ? 4 : -4), ly + 14.3, bz + 26, 1.8, 2.2, 1.8, 'light')
      }
    }
    campProps(p, 310, 212, 'orange')
    campProps(p, 404, 721, 'orange')
    bridge(p, 277)
    bridge(p, 697)
    trackMesh(scene, p.build(), added, ownGeos)
    forest(scene, added, ownGeos)
    const grassTime = meadows(scene, added, ownGeos, ownMats)
    const water = stream(scene, added, ownGeos, ownMats)
    return { canvas: albedo, water, grassTime, land, dispose }
  }

  // Generic WC3 map path (lost_temple, turtle_rock, echo_isles, twisted_meadows)
  const { albedo, norm, rough } = terrainMapsGeneric(map)
  const landMat = makeTerrainMaterial(albedo, norm, rough, ownTexs, ownMats)
  const geo = new T.PlaneGeometry(map.w, map.h, 192, 192)
  geo.rotateX(-Math.PI / 2)
  geo.translate(map.w / 2, 0, map.h / 2)
  const v = geo.attributes.position
  for (let i = 0; i < v.count; i++) {
    const x = v.getX(i),
      z = v.getZ(i)
    v.setY(i, terrainBedHeight(map, x, z))
  }
  geo.computeVertexNormals()
  ownGeos.add(geo)
  const land = new T.Mesh(geo, landMat)
  land.receiveShadow = true
  scene.add(land)
  added.push(land)

  // Seamless outer border skirt so camera views never glimpse background sky behind rim trees.
  const pad = 480
  const skirtMat = new T.MeshStandardMaterial({
    color: map.theme === 'ruins' ? 0x262f23 : 0x28321e,
    roughness: 1.0,
    metalness: 0.0,
  })
  ownMats.add(skirtMat)
  const addSkirt = (x0: number, z0: number, x1: number, z1: number, ox: number, oz: number, segs = 24) => {
    const pos: number[] = []
    const idx: number[] = []
    for (let i = 0; i <= segs; i++) {
      const t = i / segs
      const ix = x0 + (x1 - x0) * t
      const iz = z0 + (z1 - z0) * t
      const iy = terrainBedHeight(map, ix, iz) - 0.6
      pos.push(ix, iy, iz, ix + ox, iy + 22, iz + oz)
      if (i < segs) {
        const a = i * 2
        idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3)
      }
    }
    const sg = new T.BufferGeometry()
    sg.setAttribute('position', new T.Float32BufferAttribute(pos, 3))
    sg.setIndex(idx)
    sg.computeVertexNormals()
    ownGeos.add(sg)
    const sm = new T.Mesh(sg, skirtMat)
    sm.material.side = T.DoubleSide
    sm.receiveShadow = true
    scene.add(sm)
    added.push(sm)
  }
  addSkirt(-pad, 0, map.w + pad, 0, 0, -pad, 32)
  addSkirt(-pad, map.h, map.w + pad, map.h, 0, pad, 32)
  addSkirt(0, 0, 0, map.h, -pad, 0, 24)
  addSkirt(map.w, 0, map.w, map.h, pad, 0, 24)

  const rand = rng(map.id === 'lost_temple' ? 1201 : map.id === 'turtle_rock' ? 2207 : map.id === 'echo_isles' ? 3209 : 4211)
  const p = new Parts()
  const patches = new Map<number, Parts>()
  const patchCols = Math.ceil(map.w / 420)
  function patchAt(x: number, z: number) {
    const key = Math.floor(x / 420) + Math.floor(z / 420) * patchCols
    if (!patches.has(key)) patches.set(key, new Parts())
    return patches.get(key)!
  }

  const allBases = [map.playerBase, map.rivalBase, ...map.extraBases]
  // Shoreline boulders & mossy rocks / beach pebbles
  for (let i = 0; i < 2400; i++) {
    const x = rand() * map.w
    const z = rand() * map.h
    const pt = { x, y: z }
    const wd = map.waterDepth(pt)
    if (wd < -14 || wd > 10) continue
    if (map.bridges.some((b) => bridgeEdgeDist(x, z, b) < 20)) continue
    const r = 3.0 + rand() * 6.8
    const rockCol = map.sandShore
      ? rand() < 0.5
        ? 0x9b927f
        : 0x7e7a6d
      : rand() < 0.5
        ? 0x767b78
        : 0x6c6556
    patchAt(x, z).orb(rockCol, x, map.elevation(pt) - 2.0, z, r * 1.32, r * 0.88, r, 'rock', [
      rand() * 0.4,
      rand() * 3,
      rand() * 0.4,
    ])
  }
  // Wildflowers & scattered boulders on dry playable terrain
  for (let i = 0; i < 520; i++) {
    const x = rand() * map.w
    const z = rand() * map.h
    const pt = { x, y: z }
    if (map.waterDepth(pt) > -18 || map.borderDist(pt) > 40 || map.isCliffBlocked(pt)) continue
    if (minDistPt(x, z, allBases) < 130) continue
    if (minRoadDist(x, z, map.roads) < 32) continue
    if (map.landmarks.some((lm) => hypot(x - lm.x, z - lm.y) < lm.r + 40)) continue
    const y = map.elevation(pt)
    if (i < 160) {
      const r = 2.6 + rand() * 5.0
      patchAt(x, z).orb(rand() < 0.6 ? 0x7a786e : 0x676b5e, x, y - 0.5, z, r * 1.35, r * 0.72, r, 'rock', [
        rand() * 0.3,
        rand() * 3,
        rand() * 0.3,
      ])
    } else {
      const col = rand() > 0.5 ? 0xeed264 : rand() > 0.5 ? 0xd9c2f5 : 0xf4eee0
      for (let f = 0; f < 3; f++) {
        patchAt(x, z).orb(col, x + (rand() - 0.5) * 6, y + 1.8, z + (rand() - 0.5) * 6, 1.0, 0.75, 1.0, 'cloth')
      }
    }
  }
  for (const patch of patches.values()) trackMesh(scene, patch.build(), added, ownGeos)

  // Bridges (horizontal & vertical)
  for (const b of map.bridges) genericBridge(p, b, map)
  // Camp props scaled/tinted by tier
  for (const c of map.camps) campProps(p, c.x, c.y, c.tier)
  // Iconic 3D Landmarks
  for (const lm of map.landmarks) buildLandmark(scene, p, lm, map, added, ownGeos)

  trackMesh(scene, p.build(), added, ownGeos)
  genericForest(scene, map, added, ownGeos)
  const grassTime = genericMeadows(scene, map, added, ownGeos, ownMats)
  const water = genericWater(scene, map, added, ownGeos, ownMats, ownTexs)
  return { canvas: albedo, water, grassTime, land, dispose }
}
