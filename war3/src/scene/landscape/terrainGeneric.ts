import type { MapSpec } from '../../maps.ts'
import { clamp } from '../../navigation.ts'
import { surfaces } from '../mesh.ts'
import { bridgeEdgeDist, minDistPt, minRoadDist, smoothstep } from './elevation.ts'
import { buildNoiseGrid, cobbleAt, makeNormalFromMicroH, sampleTile } from './terrainHelpers.ts'

const { abs, max, min, hypot } = Math

export function terrainMapsGeneric(map: MapSpec) {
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
