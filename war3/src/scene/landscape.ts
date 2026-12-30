import * as T from 'three'
import { clamp, river, W, H } from '../navigation.ts'
import { materials, Parts, rng, surfaces, fbm2, hash2 } from './mesh.ts'

const { sin, cos, abs, max, min, sqrt } = Math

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
  const d = bank(x, z)
  if (d < 10 && min(abs(z - 277), abs(z - 697)) < 24) return 5 + max(0, min(1, -d / 75)) * 4
  return ground(x, z) + clamp(d - 2, -26, 0)
}

function slopeAt(x: number, z: number) {
  const e = 3.5
  const hx = (height(x + e, z) - height(x - e, z)) / (2 * e)
  const hz = (height(x, z + e) - height(x, z - e)) / (2 * e)
  return Math.hypot(hx, hz)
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
  const px = (u & 511)
  const py = (v & 511)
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

function terrainMaps() {
  const grass = surfaces[0].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const dirt = surfaces[1].getContext('2d')!.getImageData(0, 0, 512, 512).data
  const rock = surfaces[5].getContext('2d')!.getImageData(0, 0, 512, 512).data

  // Precompute macro FBM noise on a compact grid for organic biome masks & fast startup.
  const nw = 256,
    nh = 171
  const nMacro = new Float32Array(nw * nh)
  const nDetail = new Float32Array(nw * nh)
  const nMoisture = new Float32Array(nw * nh)
  for (let j = 0; j < nh; j++) {
    for (let i = 0; i < nw; i++) {
      const idx = j * nw + i
      nMacro[idx] = fbm2(i * 0.045, j * 0.045, 4, 17)
      nDetail[idx] = fbm2(i * 0.14, j * 0.14, 3, 53)
      nMoisture[idx] = fbm2(i * 0.075, j * 0.075, 3, 97)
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

  // Albedo at 2x resolution for crisp zoomed-in detail & minimap backdrop.
  const aw = W * 2,
    ah = H * 2
  const albedo = document.createElement('canvas')
  albedo.width = aw
  albedo.height = ah
  const actx = albedo.getContext('2d')!
  const aImg = actx.createImageData(aw, ah)
  const out = aImg.data

  // Normal & roughness maps at 1x world resolution.
  const microH = new Float32Array(W * H)
  const rough = document.createElement('canvas')
  rough.width = W
  rough.height = H
  const rctx = rough.getContext('2d')!
  const rImg = rctx.createImageData(W, H)
  const rOut = rImg.data

  // Rotate second grass sample by ~37° to break any tile repetition completely.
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

      // Two non-aligned grass samples + dirt & rock
      const g1 = sampleTile(grass, (x * 2.1) | 0, (z * 2.1) | 0)
      const rx = ((x * cs - z * sn) * 3.15 + 140) | 0
      const rz = ((x * sn + z * cs) * 3.15 + 88) | 0
      const g2 = sampleTile(grass, rx, rz)
      const d1 = sampleTile(dirt, (x * 2.7 + 40) | 0, (z * 2.7 + 19) | 0)
      const d2 = sampleTile(dirt, ((x * cs + z * sn) * 1.45) | 0, ((z * cs - x * sn) * 1.45) | 0)
      const k1 = sampleTile(rock, (x * 2.2) | 0, (z * 2.2) | 0)

      // Grounded olive/emerald Warcraft-3-style meadow grass (less neon than raw atlas)
      const grMix = 0.42 + 0.36 * mac
      const gR = g1[0] * (1 - grMix) + g2[0] * grMix
      const gG = g1[1] * (1 - grMix) + g2[1] * grMix
      const gB = g1[2] * (1 - grMix) + g2[2] * grMix
      // Warm dry meadow patches & cool mossy hollows
      const dry = smoothstep(0.56, 0.82, moi) * 0.42
      const moss = smoothstep(0.45, 0.2, moi) * 0.35
      let r = gR * (0.86 + dry * 0.32 - moss * 0.16)
      let g = gG * (0.82 + dry * 0.06 - moss * 0.08)
      let b = gB * (0.78 - dry * 0.14 + moss * 0.1)

      // Forest duff (dark pine needles & rich earth near border hills)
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

      // Roads, courtyards, and cobble aprons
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

      // Blend rutted cart-track dirt
      const dR = d1[0] * 0.58 + d2[0] * 0.42
      const dG = d1[1] * 0.58 + d2[1] * 0.42
      const dB = d1[2] * 0.58 + d2[2] * 0.42
      // Subtle wheel ruts along the main roads
      const rut = roadMask * (1 - smoothstep(1.5, 4.5, abs(roadDist - 7))) * 0.14
      r = r * (1 - dirtWear) + dR * (0.86 - rut) * dirtWear
      g = g * (1 - dirtWear) + dG * (0.82 - rut) * dirtWear
      b = b * (1 - dirtWear) + dB * (0.78 - rut) * dirtWear

      // Worn cobblestone courtyard around western citadel and bridge approaches
      let cobbleAmt = 0
      if (x < 780) {
        const wCob = smoothstep(92, 42, yard + edgeNoise * 0.65)
        const bCob =
          distBridge < 34 && abs(x - rWest) < 42
            ? smoothstep(42, 10, abs(x - rWest) + edgeNoise * 0.25) * smoothstep(34, 14, distBridge)
            : 0
        cobbleAmt = max(wCob, bCob * 0.85)
      } else if (distBridge < 34 && abs(x - rEast) < 42) {
        cobbleAmt = smoothstep(42, 10, abs(x - rEast) + edgeNoise * 0.25) * smoothstep(34, 14, distBridge) * 0.7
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

      // Wet riverbanks & rocky channel bed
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

      // Steep cliff/slope rock blend using real terrain gradient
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

      // Undead creeping blight around eastern Dusk Keep
      let blight = 0
      if (x > 840) {
        blight = smoothstep(285, 95, yard + edgeNoise * 1.9) * smoothstep(840, 910, x)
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

      // Subtle global tonal depth & AO near outer borders
      const macroShade = clamp(0.84 + mac * 0.26 - border(x, z) * 0.0042, 0.52, 1.12)
      out[idx] = clamp(r * macroShade, 0, 255)
      out[idx + 1] = clamp(g * macroShade, 0, 255)
      out[idx + 2] = clamp(b * macroShade, 0, 255)
      out[idx + 3] = 255

      // Populate 1x micro-height & roughness buffer from even samples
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

  // Compute tangent-space normal map from micro-height array.
  const norm = document.createElement('canvas')
  norm.width = W
  norm.height = H
  const nctx = norm.getContext('2d')!
  const nImg = nctx.createImageData(W, H)
  const nOut = nImg.data
  const strength = 3.2
  for (let y = 0; y < H; y++) {
    const ym = y > 0 ? y - 1 : 0
    const yp = y < H - 1 ? y + 1 : H - 1
    for (let x = 0; x < W; x++) {
      const xm = x > 0 ? x - 1 : 0
      const xp = x < W - 1 ? x + 1 : W - 1
      const dx = (microH[y * W + xp] - microH[y * W + xm]) * strength
      const dz = (microH[yp * W + x] - microH[ym * W + x]) * strength
      const inv = 1 / Math.hypot(dx, dz, 1)
      const i = (y * W + x) * 4
      nOut[i] = clamp((-dx * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 1] = clamp((-dz * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 2] = clamp((inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 3] = 255
    }
  }
  nctx.putImageData(nImg, 0, 0)
  return { albedo, norm, rough }
}

// Detailed multi-layered conifer pine with furrowed bark trunk & fuller needle boughs.
export function pine(seed: number) {
  const spraysByLevel: number[][] = []
  const p = new Parts(),
    random = rng(seed)
  // Flared root buttresses + bark trunk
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
    // Dark underside shadow volume for bough massing
    p.round(0x162b21, 0, y + 2.5, 0, r * 0.86, 3.2, 7, 'needles', 9)
    // Radial protruding branch sprays breaking up the cone silhouette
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
  // Place branch tips after the full canopy in the shared index buffer.
  // Drawing a shorter prefix omits just the fine detail, one tier at a time.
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

function forest(scene: T.Scene) {
  const rand = rng(128)
  for (let i = 0; i < 3; i++) {
    const template = pine(i + 3).children as T.Mesh[]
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
          // Scope the distance adjustment to the camera draw. Other passes,
          // including shadows, always get the complete original index buffer.
          mesh.onBeforeRender = (_renderer, _scene, camera) => {
            const dist = center.distanceTo(camera.position)
            const tier = clamp(Math.floor((940 - dist) / 56), 0, tierEnds.length - 1)
            geometry.setDrawRange(0, tierEnds[tier])
          }
          mesh.onAfterRender = () => geometry.setDrawRange(0, Infinity)
        }
        scene.add(mesh)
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
    // Lower quad (2 triangles) + upper tip triangle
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
    // At distance the bend is smaller than a pixel. Retain every tip,
    // its colour and the wind animation with a single triangle per blade.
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

function meadows(scene: T.Scene) {
  const geo = buildGrassTuftGeometry(),
    far = buildGrassTuftGeometry(true)
  const grassTime = { value: 0 }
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
    // Keep base courtyards, roads, and undead keep center relatively clear
    const home = x < 780 ? 361 : 1218
    const yard = Math.hypot(x - home, (z - 445) * 1.2)
    if (yard < 118) continue
    if (x > 890 && yard < 210) continue // sparse grass on undead blight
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
    // Organic tint variation across dry/lush grass & muted near eastern blight
    const dry = rand() > 0.74 ? 0.14 : 0
    const tone = 0.76 + rand() * 0.34
    col.setRGB(tone * (0.95 + dry), tone * (1.02 - dry * 0.15), tone * (0.82 - dry * 0.2))
    colors.push(col.clone())
  }
  // Spatial batches let the renderer reject whole patches beyond the view.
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
  }
  return grassTime
}

function bridge(p: Parts, z: number) {
  const [west, east] = river(z)
  const x = (west + east) / 2
  const length = east - west + 38
  // Arched stone masonry side parapets & abutments extending deep into riverbed
  for (const sign of [-1, 1]) {
    const zp = z + sign * 20
    p.box(0x8e8373, x, -10, zp, length, 28, 7, 'stone')
    // Support stone piers reaching underwater
    for (const frac of [0.22, 0.5, 0.78]) {
      const px = west - 19 + length * frac
      p.box(0x6e665c, px, -16, zp, 14, 34, 11, 'stone')
      p.taperBox(0x7c7469, px, -2, zp + sign * 5.2, 11, 14, 5, 0.7, 0.3, 'stone')
    }
    // Stone ramp abutments at both riverbanks
    for (const end of [-1, 1]) {
      const ax = x + end * (length * 0.48)
      p.taperBox(0x9a8f7c, ax, 2, zp, 14, 14, 11, 0.85, 0.9, 'stone')
    }
    // Parapet posts, timber rails & iron flame braziers
    for (let i = 0; i <= 8; i++) {
      const a = west - 19 + (length * i) / 8
      const y = 5 + 4 * sin((Math.PI * i) / 8)
      p.box(0xaaa08b, a, y + 1, zp, 6.8, 15, 8.2, 'stone')
      p.box(0x52463a, a, y + 9, zp, 9.2, 2.4, 10.2, 'stone')
      if (i % 4 === 0) {
        // Wrought-iron brazier cup & glowing flame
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
  // Heavy weathered oak cross-planks & lengthwise iron-studded wheel beams
  const planks = 38
  for (let i = 0; i < planks; i++) {
    const a = west - 19 + (length * (i + 0.5)) / planks
    const py = height(a, z) - 0.8
    const shade = i % 3 === 0 ? 0x8d633c : i % 3 === 1 ? 0x9f7447 : 0x7a5434
    p.box(shade, a, py, z, length / planks - 0.35, 3.5, 38, 'wood')
  }
  // Longitudinal timber deck runners
  for (const dz of [-11, 11]) {
    for (let i = 0; i < 8; i++) {
      const a0 = west - 19 + (length * i) / 8
      const a1 = west - 19 + (length * (i + 1)) / 8
      p.rod(0x583c26, [a0, height(a0, z) + 0.8, z + dz], [a1, height(a1, z) + 0.8, z + dz], 1.1, 1.1, 'wood', 6)
    }
  }
}

function campProps(p: Parts, cx: number, cz: number) {
  // Neutral camp stone fire ring, glowing embers, wooden totems & supply crate
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2
    p.orb(0x6e6c66, cx + cos(a) * 9, height(cx, cz) + 0.4, cz + sin(a) * 9, 2.6, 2.0, 2.4, 'rock')
  }
  p.round(0x4a2f1d, cx, height(cx, cz) + 0.5, cz, 0.9, 1.1, 9, 'bark', 6, [1.45, 0.6, 0.2])
  p.round(0x4a2f1d, cx, height(cx, cz) + 0.5, cz, 0.9, 1.1, 9, 'bark', 6, [1.45, -0.5, -0.3])
  p.orb(0xff7f1e, cx, height(cx, cz) + 3.2, cz, 3.2, 4.8, 3.2, 'light')
  // Pair of weathered camp totem stakes
  for (const s of [-1, 1]) {
    const tx = cx + s * 36
    const tz = cz - 26
    const ty = height(tx, tz)
    p.round(0x5a3a22, tx, ty + 11, tz, 1.3, 1.9, 24, 'bark', 6)
    p.box(0x8c2f1b, tx, ty + 17, tz + 1.8, 7, 1.8, 1.2, 'cloth', [0, 0, s * 0.25])
    p.orb(0xd9ccb2, tx, ty + 23.5, tz, 2.3, 2.5, 2.2, 'bone')
  }
}

function stream(scene: T.Scene) {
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
      // Subtle caustic shimmer in shallow water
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
  return time
}

export function landscape(scene: T.Scene) {
  const { albedo, norm, rough } = terrainMaps()
  const tex = new T.CanvasTexture(albedo)
  tex.colorSpace = T.SRGBColorSpace
  tex.anisotropy = 8
  const normalMap = new T.CanvasTexture(norm)
  normalMap.colorSpace = T.NoColorSpace
  normalMap.anisotropy = 4
  const roughnessMap = new T.CanvasTexture(rough)
  roughnessMap.colorSpace = T.NoColorSpace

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
  const landMat = new T.MeshStandardMaterial({
    map: tex,
    normalMap,
    normalScale: new T.Vector2(1.15, 1.15),
    roughnessMap,
    roughness: 1.0,
    metalness: 0.0,
  })
  // Inject subtle world-space micro-detail perturbation so zoomed-in ground stays crisp.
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
  const land = new T.Mesh(geo, landMat)
  land.receiveShadow = true
  scene.add(land)

  const rand = rng(576)
  const p = new Parts()
  // Small landscape props used to share one map-wide bounding volume.
  const patches = new Map<number,Parts>()
  function patchAt(x:number,z:number){
    const key=Math.floor(x/384)+Math.floor(z/342)*4
    if (!patches.has(key)) patches.set(key,new Parts())
    return patches.get(key)!
  }
  // Natural mossy riverbank boulders
  for (let z = 0; z < H; z += 5.5) {
    if (abs(z - 277) < 28 || abs(z - 697) < 28) continue
    for (const edge of river(z)) {
      const x = edge + rand() * 20 - 10
      const r = 3.2 + rand() * 7.2
      patchAt(x,z).orb(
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
  // Clumps of river rushes & cattails along wet banks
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
      patchAt(x,z).round(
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
  // Scattered mossy meadow boulders, wildflowers & ferns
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
      patchAt(x,z).orb(rand() < 0.6 ? 0x7a786e : 0x676b5e, x, y - 0.4, z, r * 1.35, r * 0.72, r, 'rock', [
        rand() * 0.3,
        rand() * 3,
        rand() * 0.3,
      ])
    } else {
      // Tiny wildflower cluster
      const col = rand() > 0.5 ? 0xeed264 : rand() > 0.5 ? 0xd9c2f5 : 0xf4eee0
      for (let f = 0; f < 3; f++) {
        patchAt(x,z).orb(col, x + (rand() - 0.5) * 6, y + 1.8, z + (rand() - 0.5) * 6, 1.0, 0.75, 1.0, 'cloth')
      }
    }
  }
  for(const patch of patches.values()) scene.add(patch.build())
  // Road-marker stone lantern posts near bridge approaches
  for (const bz of [277, 697]) {
    const [rw, re] = river(bz)
    for (const lx of [rw - 30, re + 30]) {
      const ly = height(lx, bz + 26)
      p.round(0x5b4a36, lx, ly + 8, bz + 26, 1.2, 1.8, 17, 'wood', 6)
      p.box(0x5b4a36, lx + (lx < 750 ? 2 : -2), ly + 16, bz + 26, 5, 1.5, 1.5, 'wood')
      p.orb(0xffb43d, lx + (lx < 750 ? 4 : -4), ly + 14.3, bz + 26, 1.8, 2.2, 1.8, 'light')
    }
  }
  // Neutral camp props matching game.ts camp coords
  campProps(p, 310, 212)
  campProps(p, 404, 721)

  bridge(p, 277)
  bridge(p, 697)
  scene.add(p.build())
  forest(scene)
  const grassTime = meadows(scene)
  return { canvas: albedo, water: stream(scene), grassTime, land }
}
