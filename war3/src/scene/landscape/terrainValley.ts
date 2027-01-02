import { clamp, H, river, W } from '../../navigation.ts'
import { fbm2, surfaces } from '../mesh.ts'
import { border, slopeAt, smoothstep } from './elevation.ts'
import { buildNoiseGrid, cobbleAt, makeNormalFromMicroH, sampleTile } from './terrainHelpers.ts'

const { sin, abs, max, min, sqrt } = Math

export function terrainMaps() {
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
