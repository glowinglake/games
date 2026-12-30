import * as T from 'three'

export const materials: Record<string, T.MeshStandardMaterial> = {}
export const surfaces: HTMLCanvasElement[] = []

export function rng(seed: number) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647
}

// Fast deterministic integer hash in [0, 1) for procedural textures & terrain.
export function hash2(ix: number, iy: number, seed = 0): number {
  let n = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed, 1442695041)
  n = (n ^ (n >>> 13)) >>> 0
  n = Math.imul(n, 1274126177) >>> 0
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296
}

export function tileableNoise(x: number, y: number, period: number, seed = 0): number {
  const xi = Math.floor(x)
  const yi = Math.floor(y)
  const xf = x - xi
  const yf = y - yi
  const u = xf * xf * (3 - 2 * xf)
  const v = yf * yf * (3 - 2 * yf)
  const x0 = ((xi % period) + period) % period
  const y0 = ((yi % period) + period) % period
  const x1 = (x0 + 1) % period
  const y1 = (y0 + 1) % period
  const a = hash2(x0, y0, seed)
  const b = hash2(x1, y0, seed)
  const c = hash2(x0, y1, seed)
  const d = hash2(x1, y1, seed)
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
}

export function tileableFbm(x: number, y: number, basePeriod: number, octaves = 4, seed = 0): number {
  let value = 0
  let amp = 0.5
  let norm = 0
  let p = basePeriod
  for (let i = 0; i < octaves; i++) {
    value += amp * tileableNoise(x * p, y * p, p, seed + i * 31)
    norm += amp
    amp *= 0.5
    p *= 2
  }
  return value / norm
}

export function valueNoise(x: number, y: number, seed = 0): number {
  const xi = Math.floor(x)
  const yi = Math.floor(y)
  const xf = x - xi
  const yf = y - yi
  const u = xf * xf * (3 - 2 * xf)
  const v = yf * yf * (3 - 2 * yf)
  const a = hash2(xi, yi, seed)
  const b = hash2(xi + 1, yi, seed)
  const c = hash2(xi, yi + 1, seed)
  const d = hash2(xi + 1, yi + 1, seed)
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
}

export function fbm2(x: number, y: number, octaves = 4, seed = 0): number {
  let value = 0
  let amp = 0.5
  let norm = 0
  let freq = 1
  for (let i = 0; i < octaves; i++) {
    value += amp * valueNoise(x * freq, y * freq, seed + i * 19)
    norm += amp
    amp *= 0.5
    freq *= 2.02
  }
  return value / norm
}

const clamp255 = (n: number) => (n < 0 ? 0 : n > 255 ? 255 : n | 0)

function makeCanvas(size = 256): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement('canvas')
  c.width = c.height = size
  return [c, c.getContext('2d')!]
}

function paintPixels(size: number, fn: (u: number, v: number, x: number, y: number) => [number, number, number]) {
  const [c, ctx] = makeCanvas(size)
  const img = ctx.createImageData(size, size)
  const out = img.data
  for (let y = 0; y < size; y++) {
    const v = y / size
    for (let x = 0; x < size; x++) {
      const u = x / size
      const [r, g, b] = fn(u, v, x, y)
      const i = (y * size + x) * 4
      out[i] = clamp255(r)
      out[i + 1] = clamp255(g)
      out[i + 2] = clamp255(b)
      out[i + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  return c
}

// Sobel gradient normal map in linear tangent space.
export function makeNormalMap(src: HTMLCanvasElement, strength = 2.0, tileable = true): HTMLCanvasElement {
  const w = src.width
  const h = src.height
  const sctx = src.getContext('2d')!
  const sdata = sctx.getImageData(0, 0, w, h).data
  const lum = new Float32Array(w * h)
  for (let i = 0; i < w * h; i++) {
    const j = i * 4
    lum[i] = (sdata[j] * 0.299 + sdata[j + 1] * 0.587 + sdata[j + 2] * 0.114) / 255
  }
  const at = (x: number, y: number) => {
    const cx = tileable ? ((x % w) + w) % w : x < 0 ? 0 : x >= w ? w - 1 : x
    const cy = tileable ? ((y % h) + h) % h : y < 0 ? 0 : y >= h ? h - 1 : y
    return lum[cy * w + cx]
  }
  const dst = document.createElement('canvas')
  dst.width = w
  dst.height = h
  const dctx = dst.getContext('2d')!
  const out = dctx.createImageData(w, h)
  const data = out.data
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const tl = at(x - 1, y - 1),
        t = at(x, y - 1),
        tr = at(x + 1, y - 1)
      const l = at(x - 1, y),
        r = at(x + 1, y)
      const bl = at(x - 1, y + 1),
        b = at(x, y + 1),
        br = at(x + 1, y + 1)
      const dx = (tr + 2 * r + br - (tl + 2 * l + bl)) * strength
      const dy = (bl + 2 * b + br - (tl + 2 * t + tr)) * strength
      let nx = -dx,
        ny = -dy,
        nz = 1
      const inv = 1 / Math.hypot(nx, ny, nz)
      const j = (y * w + x) * 4
      data[j] = clamp255((nx * inv * 0.5 + 0.5) * 255)
      data[j + 1] = clamp255((ny * inv * 0.5 + 0.5) * 255)
      data[j + 2] = clamp255((nz * inv * 0.5 + 0.5) * 255)
      data[j + 3] = 255
    }
  }
  dctx.putImageData(out, 0, 0)
  return dst
}

// Luminance-derived crevice roughness map (dark crevices = rougher).
export function makeRoughnessMap(src: HTMLCanvasElement, minR: number, maxR: number): HTMLCanvasElement {
  const w = src.width
  const h = src.height
  const sdata = src.getContext('2d')!.getImageData(0, 0, w, h).data
  const dst = document.createElement('canvas')
  dst.width = w
  dst.height = h
  const dctx = dst.getContext('2d')!
  const out = dctx.createImageData(w, h)
  const data = out.data
  for (let i = 0; i < w * h; i++) {
    const j = i * 4
    const lum = (sdata[j] * 0.299 + sdata[j + 1] * 0.587 + sdata[j + 2] * 0.114) / 255
    const r = clamp255((maxR - (maxR - minR) * lum) * 255)
    data[j] = r
    data[j + 1] = r
    data[j + 2] = r
    data[j + 3] = 255
  }
  dctx.putImageData(out, 0, 0)
  return dst
}

// Derive cool weathered gothic masonry from warm limestone atlas.
function deriveDarkStone(src: HTMLCanvasElement): HTMLCanvasElement {
  const w = src.width
  const h = src.height
  const [c, ctx] = makeCanvas(w)
  ctx.drawImage(src, 0, 0)
  const img = ctx.getImageData(0, 0, w, h)
  const d = img.data
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4
      const lum = (d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11) / 255
      const grime = tileableFbm(x / w, y / h, 6, 3, 71)
      const shade = 0.72 + grime * 0.38
      const moss = Math.max(0, (grime - 0.64) * 2.2) * (1 - lum * 0.7)
      d[i] = clamp255(lum * 165 * shade - moss * 25)
      d[i + 1] = clamp255(lum * 168 * shade + moss * 14)
      d[i + 2] = clamp255(lum * 195 * shade - moss * 18)
    }
  }
  ctx.putImageData(img, 0, 0)
  return c
}

// Derive dark blue-grey weathered slate shingles from terracotta tile atlas.
function deriveSlate(src: HTMLCanvasElement): HTMLCanvasElement {
  const w = src.width
  const h = src.height
  const [c, ctx] = makeCanvas(w)
  ctx.drawImage(src, 0, 0)
  const img = ctx.getImageData(0, 0, w, h)
  const d = img.data
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4
      const lum = (d[i] * 0.38 + d[i + 1] * 0.44 + d[i + 2] * 0.18) / 255
      const weather = tileableFbm(x / w, y / h, 8, 3, 103)
      const s = 0.8 + weather * 0.35
      d[i] = clamp255((lum * 175 + 22) * s)
      d[i + 1] = clamp255((lum * 185 + 28) * s)
      d[i + 2] = clamp255((lum * 228 + 44) * s)
    }
  }
  ctx.putImageData(img, 0, 0)
  return c
}

function buildProceduralAlbedos() {
  const S = 256
  // Neutral bright-mid woven herringbone wool/linen (tinted by vertex color)
  const cloth = paintPixels(S, (u, v, x, y) => {
    const weave = Math.sin((x + y) * 1.4) * 0.5 + 0.5
    const cross = Math.sin((x - y) * 1.4) * 0.5 + 0.5
    const thread = ((x & 3) < 2 ? weave : cross) * 18
    const wear = tileableFbm(u, v, 6, 4, 17)
    const base = 188 + thread + (wear - 0.5) * 44
    return [base, base * 0.99, base * 0.97]
  })

  // Oiled grained saddle leather with subtle creases & pores
  const leather = paintPixels(S, (u, v) => {
    const f = tileableFbm(u, v, 8, 4, 41)
    const fine = tileableNoise(u * 48, v * 48, 48, 53)
    const crease = Math.abs(tileableFbm(u * 1.2, v * 1.2, 4, 3, 61) - 0.5) * 2
    const val = 172 + (f - 0.5) * 58 + (fine - 0.5) * 24 - (1 - Math.min(1, crease * 4.5)) * 45
    return [val * 1.04, val * 0.94, val * 0.86]
  })

  // Layered weathered golden straw thatch with dark bundle grooves
  const thatch = paintPixels(S, (u, v) => {
    const bundle = Math.sin(u * Math.PI * 16 + tileableNoise(u * 8, v * 12, 12, 77) * 1.6)
    const tier = (v * 5) % 1
    const tierShadow = Math.pow(tier, 0.35) * 0.35 + 0.65
    const overhang = tier < 0.09 ? 0.52 + tier * 3.5 : 1.0
    const stalk = tileableNoise(u * 64, v * 10, 64, 89)
    const patch = tileableFbm(u, v, 6, 3, 97)
    const lum = (150 + bundle * 22 + (stalk - 0.5) * 52 + (patch - 0.5) * 38) * tierShadow * overhang
    return [lum * 1.15, lum * 0.96, lum * 0.55]
  })

  // Medieval lime-washed wattle-and-daub plaster with trowel marks & weathering
  const plaster = paintPixels(S, (u, v) => {
    const f = tileableFbm(u, v, 6, 4, 113)
    const grit = tileableNoise(u * 40, v * 40, 40, 127)
    const streak = tileableFbm(u * 2, v * 0.5, 8, 3, 131)
    const damp = Math.max(0, v - 0.68) * 1.2 * (0.6 + streak * 0.6)
    const base = (206 + (f - 0.5) * 36 + (grit - 0.5) * 18 - damp * 52)
    return [base * 1.01, base * 0.98, base * 0.91]
  })

  // Deeply furrowed dark conifer bark with mossy fissures
  const bark = paintPixels(S, (u, v) => {
    const warp = tileableFbm(u, v, 5, 3, 151) * 0.14
    const ridge = Math.sin((u + warp) * Math.PI * 22)
    const plate = tileableNoise(u * 20, v * 8, 20, 163)
    const f = tileableFbm(u, v, 8, 4, 173)
    const crevice = Math.max(0, -ridge)
    const moss = Math.max(0, (f - 0.62) * 2.1) * crevice
    const lum = 135 + ridge * 38 + (plate - 0.5) * 28 + (f - 0.5) * 32
    return [lum * 0.96 - moss * 35, lum * 0.8 + moss * 40, lum * 0.66 - moss * 22]
  })

  // Aged matte ivory bone with subtle striations
  const bone = paintPixels(S, (u, v) => {
    const grain = tileableNoise(u * 32, v * 6, 32, 191)
    const f = tileableFbm(u, v, 6, 3, 197)
    const base = 205 + (grain - 0.5) * 28 + (f - 0.5) * 34
    return [base * 1.02, base * 0.98, base * 0.88]
  })

  // Warm organic skin micro-grain (tinted by vertex color for human/undead/orc)
  const skin = paintPixels(S, (u, v) => {
    const pore = tileableNoise(u * 48, v * 48, 48, 211)
    const f = tileableFbm(u, v, 5, 3, 223)
    const base = 212 + (f - 0.5) * 24 + (pore - 0.5) * 14
    return [base, base * 0.97, base * 0.94]
  })

  return { cloth, leather, thatch, plaster, bark, bone, skin }
}

// Create a soft sunlit sky-horizon-meadow IBL environment map for metallic & PBR reflections.
export function createEnvironment(renderer: T.WebGLRenderer): T.Texture {
  const c = document.createElement('canvas')
  c.width = 256
  c.height = 128
  const ctx = c.getContext('2d')!
  const sky = ctx.createLinearGradient(0, 0, 0, 128)
  sky.addColorStop(0.0, '#2e4e82')
  sky.addColorStop(0.32, '#6f9ec9')
  sky.addColorStop(0.49, '#d8cfb8')
  sky.addColorStop(0.54, '#6d6b52')
  sky.addColorStop(0.76, '#39432d')
  sky.addColorStop(1.0, '#1c2119')
  ctx.fillStyle = sky
  ctx.fillRect(0, 0, 256, 128)
  // Warm sun lobe matching scene sun direction
  const sun = ctx.createRadialGradient(84, 34, 2, 84, 34, 46)
  sun.addColorStop(0, 'rgba(255,244,210,1)')
  sun.addColorStop(0.25, 'rgba(255,220,165,0.65)')
  sun.addColorStop(1, 'rgba(255,200,140,0)')
  ctx.fillStyle = sun
  ctx.fillRect(0, 0, 256, 128)
  // Soft cool fill lobe opposite sun
  const fill = ctx.createRadialGradient(210, 48, 4, 210, 48, 52)
  fill.addColorStop(0, 'rgba(170,205,245,0.45)')
  fill.addColorStop(1, 'rgba(170,205,245,0)')
  ctx.fillStyle = fill
  ctx.fillRect(0, 0, 256, 128)
  const equirect = new T.CanvasTexture(c)
  equirect.colorSpace = T.SRGBColorSpace
  equirect.mapping = T.EquirectangularReflectionMapping
  const pmrem = new T.PMREMGenerator(renderer)
  pmrem.compileEquirectangularShader()
  const rt = pmrem.fromEquirectangular(equirect)
  equirect.dispose()
  pmrem.dispose()
  return rt.texture
}

function makeTex(canvas: HTMLCanvasElement, isColor: boolean, repeatX = 1, repeatY = 1) {
  const tex = new T.CanvasTexture(canvas)
  tex.colorSpace = isColor ? T.SRGBColorSpace : T.NoColorSpace
  tex.wrapS = tex.wrapT = T.RepeatWrapping
  tex.repeat.set(repeatX, repeatY)
  tex.anisotropy = 4
  return tex
}

function buildPbrMat(
  albedoCanvas: HTMLCanvasElement,
  opts: {
    roughness?: number
    metalness?: number
    minR?: number
    maxR?: number
    normalStrength?: number
    tint?: [number, number, number]
    repeat?: [number, number]
    flatShading?: boolean
    fresnel?: boolean
    side?: T.Side
  } = {},
): T.MeshStandardMaterial {
  const [rx, ry] = opts.repeat ?? [1, 1]
  const map = makeTex(albedoCanvas, true, rx, ry)
  const normalMap = makeTex(makeNormalMap(albedoCanvas, opts.normalStrength ?? 2.2, true), false, rx, ry)
  const roughnessMap =
    opts.minR !== undefined && opts.maxR !== undefined
      ? makeTex(makeRoughnessMap(albedoCanvas, opts.minR, opts.maxR), false, rx, ry)
      : undefined
  const m = new T.MeshStandardMaterial({
    vertexColors: true,
    map,
    normalMap,
    normalScale: new T.Vector2(1.0, 1.0),
    roughnessMap,
    roughness: roughnessMap ? 1.0 : (opts.roughness ?? 0.85),
    metalness: opts.metalness ?? 0.0,
    flatShading: opts.flatShading ?? false,
    side: opts.side ?? T.FrontSide,
  })
  if (opts.tint) m.color.setRGB(...opts.tint)
  if (opts.fresnel) {
    m.onBeforeCompile = (shader) => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <opaque_fragment>',
        `float edge = pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),2.8);
        float sky = smoothstep(-.6,.8,inverseTransformDirection(normal,viewMatrix).y);
        outgoingLight += (vec3(.028,.055,.11)+diffuseColor.rgb*.22)*(.35+sky)*(.08+edge);
        #include <opaque_fragment>`,
      )
    }
  }
  return m
}

export const loaded = Promise.all(
  ['surfaces', 'details'].map((name) => new T.TextureLoader().loadAsync('/art/' + name + '.png')),
).then((textures) => {
  for (const { image } of textures) {
    for (let i = 0; i < 4; i++) {
      const c = document.createElement('canvas')
      c.width = c.height = 512
      const half = image.width / 2
      c.getContext('2d')!.drawImage(
        image,
        (i % 2) * half + 2,
        Math.floor(i / 2) * half + 2,
        half - 4,
        half - 4,
        0,
        0,
        512,
        512,
      )
      surfaces.push(c)
    }
  }
  const proc = buildProceduralAlbedos()
  const darkStoneCanvas = deriveDarkStone(surfaces[2])
  const slateCanvas = deriveSlate(surfaces[3])

  // Calibrated atlas materials (balanced multipliers so textures stay detailed, not blown out)
  materials.stone = buildPbrMat(surfaces[2], {
    minR: 0.78,
    maxR: 0.96,
    normalStrength: 2.8,
    tint: [1.18, 1.15, 1.12],
  })
  materials.darkStone = buildPbrMat(darkStoneCanvas, {
    minR: 0.76,
    maxR: 0.96,
    normalStrength: 3.1,
    tint: [1.22, 1.2, 1.25],
  })
  materials.tile = buildPbrMat(surfaces[3], {
    minR: 0.64,
    maxR: 0.88,
    normalStrength: 3.0,
    tint: [0.95, 0.86, 0.82],
  })
  materials.slate = buildPbrMat(slateCanvas, {
    minR: 0.52,
    maxR: 0.78,
    metalness: 0.08,
    normalStrength: 3.0,
    tint: [1.1, 1.12, 1.18],
  })
  materials.wood = buildPbrMat(surfaces[6], {
    minR: 0.7,
    maxR: 0.92,
    normalStrength: 2.6,
    tint: [1.18, 1.14, 1.12],
  })
  materials.needles = buildPbrMat(surfaces[4], {
    minR: 0.8,
    maxR: 0.96,
    normalStrength: 2.4,
    repeat: [3, 1],
    tint: [1.45, 1.38, 1.28],
    side: T.DoubleSide,
  })
  materials.rock = buildPbrMat(surfaces[5], {
    minR: 0.8,
    maxR: 0.98,
    normalStrength: 3.0,
    tint: [1.55, 1.54, 1.5],
    flatShading: true,
  })
  materials.metal = buildPbrMat(surfaces[7], {
    minR: 0.22,
    maxR: 0.39,
    metalness: 0.82,
    normalStrength: 1.8,
    tint: [1.82, 1.84, 1.88],
    fresnel: true,
  })
  materials.gold = buildPbrMat(surfaces[7], {
    minR: 0.2,
    maxR: 0.36,
    metalness: 0.88,
    normalStrength: 1.5,
    tint: [1.65, 1.52, 1.28],
    fresnel: true,
  })

  // Procedural matte/organic materials so no mesh uses flat untextured plastic
  materials.cloth = buildPbrMat(proc.cloth, {
    minR: 0.84,
    maxR: 0.97,
    normalStrength: 1.8,
    side: T.DoubleSide,
  })
  materials.leather = buildPbrMat(proc.leather, {
    minR: 0.54,
    maxR: 0.78,
    metalness: 0.04,
    normalStrength: 2.2,
  })
  materials.thatch = buildPbrMat(proc.thatch, {
    minR: 0.88,
    maxR: 0.99,
    normalStrength: 3.4,
  })
  materials.plaster = buildPbrMat(proc.plaster, {
    minR: 0.85,
    maxR: 0.97,
    normalStrength: 1.9,
  })
  materials.bark = buildPbrMat(proc.bark, {
    minR: 0.88,
    maxR: 0.99,
    normalStrength: 3.6,
  })
  materials.bone = buildPbrMat(proc.bone, {
    minR: 0.62,
    maxR: 0.84,
    normalStrength: 1.6,
  })
  materials.skin = buildPbrMat(proc.skin, {
    minR: 0.68,
    maxR: 0.86,
    normalStrength: 1.0,
  })

  // Legacy alias mapped to fine woven matte texture
  materials.paint = materials.cloth

  // Self-lit emissive material preserving fire/crystal/magic hues in HDR buffer
  materials.light = new T.MeshStandardMaterial({
    vertexColors: true,
    emissive: new T.Color(0xffffff),
    emissiveIntensity: 2.2,
    roughness: 0.3,
    metalness: 0.0,
  })
  materials.light.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <emissivemap_fragment>',
      'totalEmissiveRadiance *= vColor.rgb;',
    )
  }
})

export type XYZ = [number, number, number]
const cube = new T.BoxGeometry()
const sphere = new T.SphereGeometry(1, 14, 10)
const rock = new T.IcosahedronGeometry(1, 1)
const shapes = new Map<string, T.BufferGeometry>()
const taperCache = new Map<string, T.BufferGeometry>()

function getTaperBox(topScaleX: number, topScaleZ: number): T.BufferGeometry {
  const key = `${topScaleX.toFixed(2)}/${topScaleZ.toFixed(2)}`
  let g = taperCache.get(key)
  if (!g) {
    g = new T.BoxGeometry(1, 1, 1)
    const p = g.attributes.position
    for (let i = 0; i < p.count; i++) {
      if (p.getY(i) > 0) {
        p.setX(i, p.getX(i) * topScaleX)
        p.setZ(i, p.getZ(i) * topScaleZ)
      }
    }
    g.computeVertexNormals()
    taperCache.set(key, g)
  }
  return g
}

function uvScale(mat: string, w: number, h: number, d: number, round = false, radius = 1): [number, number] {
  if (mat === 'stone' || mat === 'darkStone')
    return [round ? Math.max(1, radius * 0.14) : Math.max(0.5, Math.max(w, d) / 42), Math.max(0.5, h / 40)]
  if (mat === 'plaster') return [Math.max(0.6, Math.max(w, d) / 36), Math.max(0.6, h / 36)]
  if (mat === 'tile' || mat === 'slate')
    return [round ? Math.max(2, radius * 0.15) : Math.max(1, Math.max(w, d) / 30), Math.max(1, h / 22)]
  if (mat === 'thatch') return [Math.max(1, Math.max(w, d) / 22), Math.max(1, h / 20)]
  if (mat === 'wood' || mat === 'bark') return [Math.max(0.5, Math.max(w, d) / 24), Math.max(0.5, h / 26)]
  if (mat === 'needles') return [1.2, 1]
  return [1, 1]
}

// Bake small details into indexed meshes per material, leaving only articulated joints as scene nodes.
export class Parts {
  batches = new Map<
    string,
    { points: number[]; uv: number[]; normals: number[]; colors: number[]; faces: number[] }
  >()
  add(
    g: T.BufferGeometry,
    col: number,
    at: XYZ,
    scale: XYZ,
    rot: XYZ = [0, 0, 0],
    mat = 'paint',
    uv: [number, number] = [1, 1],
  ) {
    if (!this.batches.has(mat))
      this.batches.set(mat, { points: [], uv: [], normals: [], colors: [], faces: [] })
    const b = this.batches.get(mat)!,
      start = b.points.length / 3
    const m = new T.Matrix4().compose(
      new T.Vector3(...at),
      new T.Quaternion().setFromEuler(new T.Euler(...rot)),
      new T.Vector3(...scale),
    )
    const n = new T.Matrix3().getNormalMatrix(m),
      v = new T.Vector3(),
      color = new T.Color(col)
    const { position, normal, uv: tex } = g.attributes
    for (let i = 0; i < position.count; i++) {
      v.fromBufferAttribute(position, i).applyMatrix4(m)
      b.points.push(v.x, v.y, v.z)
      v.fromBufferAttribute(normal, i).applyNormalMatrix(n).normalize()
      b.normals.push(v.x, v.y, v.z)
      b.uv.push(tex.getX(i) * uv[0], tex.getY(i) * uv[1])
      // Gentle vertical AO gradient baked into vertices for richer contact depth
      const ao = mat === 'metal' || mat === 'gold' || mat === 'light' ? 1 : 0.85 + 0.15 * (position.getY(i) + 0.5)
      const light = Math.min(1.06, ao)
      b.colors.push(color.r * light, color.g * light, color.b * light)
    }
    const idx = g.index
    const count = idx ? idx.count : position.count
    for (let i = 0; i < count; i++) b.faces.push(start + (idx ? idx.getX(i) : i))
  }
  box(
    c: number,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    mat = 'paint',
    rot: XYZ = [0, 0, 0],
  ) {
    this.add(cube, c, [x, y, z], [w, h, d], rot, mat, uvScale(mat, w, h, d))
  }
  taperBox(
    c: number,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    topScaleX: number,
    topScaleZ: number,
    mat = 'paint',
    rot: XYZ = [0, 0, 0],
  ) {
    this.add(
      getTaperBox(topScaleX, topScaleZ),
      c,
      [x, y, z],
      [w, h, d],
      rot,
      mat,
      uvScale(mat, w, h, d),
    )
  }
  round(
    c: number,
    x: number,
    y: number,
    z: number,
    top: number,
    bottom: number,
    h: number,
    mat = 'paint',
    sides = 14,
    rot: XYZ = [0, 0, 0],
  ) {
    const safeBot = Math.max(0.001, bottom)
    const ratio = top / safeBot
    const key = `${ratio.toFixed(3)}/${sides}`
    if (!shapes.has(key)) shapes.set(key, new T.CylinderGeometry(ratio, 1, 1, sides))
    this.add(
      shapes.get(key)!,
      c,
      [x, y, z],
      [safeBot, h, safeBot],
      rot,
      mat,
      uvScale(mat, safeBot * 2, h, safeBot * 2, true, safeBot),
    )
  }
  orb(
    c: number,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    d: number,
    mat = 'paint',
    rot: XYZ = [0, 0, 0],
  ) {
    this.add(mat === 'rock' ? rock : sphere, c, [x, y, z], [w, h, d], rot, mat)
  }
  beam(c: number, a: XYZ, b: XYZ, r: number, mat = 'paint') {
    const va = new T.Vector3(...a)
    const vb = new T.Vector3(...b)
    const v = vb.clone().sub(va)
    const len = v.length()
    if (len < 0.001) return
    const q = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), v.normalize())
    const e = new T.Euler().setFromQuaternion(q)
    this.box(c, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2, r, len, r, mat, [
      e.x,
      e.y,
      e.z,
    ])
  }
  // Cylindrical beam for smoother limbs, poles, ropes, and shafts.
  rod(c: number, a: XYZ, b: XYZ, rTop: number, rBot: number, mat = 'paint', sides = 10) {
    const va = new T.Vector3(...a)
    const vb = new T.Vector3(...b)
    const v = vb.clone().sub(va)
    const len = v.length()
    if (len < 0.001) return
    const q = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), v.normalize())
    const e = new T.Euler().setFromQuaternion(q)
    this.round(c, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2, rTop, rBot, len, mat, sides, [
      e.x,
      e.y,
      e.z,
    ])
  }
  // Sculpted shield/roof plate extruded linearly with thickness.
  poly(
    c: number,
    pts: [number, number][],
    depth: number,
    at: XYZ,
    rot: XYZ = [0, 0, 0],
    mat = 'paint',
    bevel = 0,
  ) {
    const shape = new T.Shape()
    pts.forEach(([px, py], i) => {
      if (i === 0) shape.moveTo(px, py)
      else shape.lineTo(px, py)
    })
    shape.closePath()
    const g = new T.ExtrudeGeometry(shape, {
      depth,
      bevelEnabled: bevel > 0,
      bevelThickness: bevel,
      bevelSize: bevel,
      bevelSegments: 2,
    })
    g.translate(0, 0, -depth / 2)
    this.add(g, c, at, [1, 1, 1], rot, mat, [0.06, 0.06])
    g.dispose()
  }
  build() {
    const out = new T.Group()
    for (const [key, b] of this.batches) {
      const g = new T.BufferGeometry()
      g.setAttribute('position', new T.Float32BufferAttribute(b.points, 3))
      g.setAttribute('normal', new T.Float32BufferAttribute(b.normals, 3))
      g.setAttribute('uv', new T.Float32BufferAttribute(b.uv, 2))
      g.setAttribute('color', new T.Float32BufferAttribute(b.colors, 3))
      g.setIndex(b.faces)
      const mesh = new T.Mesh(g, materials[key] ?? materials.cloth)
      mesh.castShadow = key !== 'light'
      mesh.receiveShadow = true
      out.add(mesh)
    }
    return out
  }
}
