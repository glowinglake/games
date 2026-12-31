import { atlases } from './portraitArt.ts'
import { wildSide } from '../factions/wild/rosters.ts'
import * as T from 'three'
import type { Entity } from '../game.ts'
import { shadeIndex, ids, portraitKind, sheet, type Portrait } from './portraitArt.ts'

// Coordinates are in the individual 144-sample scans, measured from the top left.
// Eyes give center, half-width and slope. The neck hinge also separates the
// moving head from pauldrons, shields, weapons and other foreground objects.
type Eye = [number, number, number, number]
type Anatomy = {
  neck: [number, number, number]
  eyes?: Eye[]
  mouth?: [number, number]
  tint: number
  metal?: boolean
  flight?: boolean
  machine?: boolean
}

const anatomy: Record<Portrait, Anatomy> = {
  worker: {
    neck: [71, 79, 65],
    eyes: [
      [79.5, 20, 6.3, -0.12],
      [100, 18.3, 3, 0.1],
    ],
    mouth: [95, 39],
    tint: 0xe29948,
  },
  guard: { neck: [76, 83, 111], metal: true, tint: 0x649cef },
  archer: {
    neck: [78, 77, 115],
    eyes: [
      [90, 26.9, 5, 0.02],
      [109, 31, 2.7, 0.43],
    ],
    mouth: [106, 53],
    tint: 0x84a4ed,
  },
  ballista: { neck: [72, 76, 134], machine: true, metal: true, tint: 0xf2833d },
  paladin: {
    neck: [72, 63, 49],
    eyes: [
      [75.6, 26, 4, -0.17],
      [91, 27, 2, 0.3],
    ],
    mouth: [85, 40],
    tint: 0xffcc72,
  },
  mountain_king: { neck: [72, 60, 80], metal: true, tint: 0xf39844 },
  archmage: { neck: [67, 73, 71], mouth: [70, 54], metal: true, tint: 0x3bffda },
  blood_mage: {
    neck: [76, 74, 69],
    eyes: [
      [65, 39, 4, -0.1],
      [84.8, 35.7, 4, -0.08],
    ],
    mouth: [78, 49],
    tint: 0xb448ff,
  },
  militia: {
    neck: [76, 102, 102],
    eyes: [
      [82.3, 45.6, 5.5, -0.07],
      [105.5, 50, 3, 0.34],
    ],
    mouth: [97, 73],
    tint: 0xef7834,
  },
  knight: {
    neck: [74, 91, 113],
    eyes: [
      [87, 48, 5, -0.1],
      [110, 51, 3, 0.25],
    ],
    metal: true,
    tint: 0xffb143,
  },
  priest: {
    neck: [78, 99, 109],
    eyes: [
      [82, 41, 5.1, 0.02],
      [105.8, 45.7, 2.7, 0.32],
    ],
    mouth: [97, 68],
    tint: 0xffdb94,
  },
  sorceress: {
    neck: [80, 103, 90],
    eyes: [
      [86.5, 42.3, 6.6, 0.01],
      [112.6, 48.8, 4, 0.32],
    ],
    mouth: [104, 71],
    tint: 0xcd62ff,
  },
  breaker: { neck: [84, 93, 121], metal: true, tint: 0xff8526 },
  copter: {
    neck: [83, 112, 107],
    eyes: [
      [95, 62, 5.4, -0.08],
      [119, 63.5, 2, 0.13],
    ],
    mouth: [103, 83],
    tint: 0xeca45a,
  },
  mortar: {
    neck: [102, 92, 114],
    eyes: [
      [105, 46, 4.6, 0.03],
      [125.5, 48, 2, 0.22],
    ],
    mouth: [113, 68],
    tint: 0xff9c46,
  },
  tank: { neck: [72, 86, 137], metal: true, machine: true, tint: 0xfd6922 },
  gryphon: {
    neck: [65, 86, 90],
    eyes: [[90, 40, 7.8, 0.43]],
    mouth: [100, 58],
    flight: true,
    tint: 0xffc15a,
  },
  dragonhawk: {
    neck: [66, 93, 132],
    eyes: [[94.5, 51.7, 6, 0.65]],
    mouth: [109, 70],
    flight: true,
    tint: 0x4caaff,
  },
  elemental: { neck: [86, 98, 103], mouth: [108, 71], flight: true, tint: 0x36e9ff },
  phoenix: { neck: [73, 86, 116], flight: true, tint: 0xff6a0f },
}

const N = 144
const { smoothstep, clamp } = T.MathUtils
const maps = new Map<string, T.Texture>()
const loader = new T.TextureLoader()
const scans = fetch('/art/portrait-depth.bin')
  .then(async (response) => {
    if (!response.ok) return
    const data = new Uint8Array(await response.arrayBuffer())
    if (data.length === Object.keys(ids).length * N * N) return data
  })
  .catch(() => undefined)

// Decode each shared color atlas once; never block the game's frame loop on I/O.
const textures = new Map<string, Promise<void>>()
for (const file of [
  'orc.webp',
  'nightelf.webp',
  'undead.webp',
  ...Object.keys(ids).map((k) => sheet(k as Portrait).file),
]) {
  if (!textures.has(file))
    textures.set(
      file,
      loader
        .loadAsync('/art/' + file)
        .then((map) => {
          map.colorSpace = T.SRGBColorSpace
          map.anisotropy = 4
          maps.set(file, map)
        })
        .catch(() => undefined),
    )
}

// Small world-space embers, spray or motes of light. Fade them at both
// ends of the trajectory so individual particles never pop on or off.
function ambientEffects(root: T.Object3D, kind: Portrait) {
  const colors: Partial<Record<Portrait, number>> = {
    phoenix: 0xffad31,
    tank: 0xff8421,
    archmage: 0x5bffd9,
    blood_mage: 0xdd72ff,
    sorceress: 0xcf8bff,
    elemental: 0x9affff,
    paladin: 0xffd681,
  }
  if (!colors[kind]) return
  const count = kind === 'phoenix' ? 30 : 12
  const pos = new T.BufferAttribute(new Float32Array(count * 3), 3)
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', pos)
  const points = new T.Points(
    geo,
    new T.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: T.AdditiveBlending,
      uniforms: { tint: { value: new T.Color(colors[kind]) } },
      vertexShader: `
      varying float opacity;
      void main(){
        opacity=clamp(1.0-abs(position.y)/64.0,0.0,1.0);
        gl_PointSize=3.0+4.0*opacity;
        gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0);
      }`,
      fragmentShader: `
      uniform vec3 tint;
      varying float opacity;
      void main(){
        float falloff=max(0.0,1.0-2.0*length(gl_PointCoord-.5));
        gl_FragColor=vec4(tint,opacity*falloff*falloff);
      }`,
    }),
  )
  points.frustumCulled = false
  root.add(points)
  return (t: number) => {
    for (let i = 0; i < count; i++) {
      const speed = (kind === 'phoenix' || kind === 'tank' ? 0.26 : 0.125) * (1 + 0.5 * Math.sin(i * 4))
      const y = 130 * ((t * speed + i * 0.618) % 1) - 65
      const x = (i % 2 ? 1 : -1) * (43 + 15 * Math.sin(i * 17) + 6 * Math.cos(0.055 * y + i))
      pos.setXYZ(i, x, y, 25 + 18 * Math.sin(i))
    }
    pos.needsUpdate = true
  }
}

// Build the camera-facing surface from the per-character geometry, with a
// curved profile and local orbital recesses. Keep the sky out of the topology.
// The court uses broad sculpted head and shoulder surfaces with custom neck pivots.
const pivots = [
  [74, 91],
  [85, 88],
  [91, 89],
  [84, 93],
  [82, 92],
  [78, 91],
  [83, 90],
  [80, 88],
  [73, 94],
  [87, 91],
  [80, 89],
  [72, 87],
  [72, 94],
  [88, 91],
  [72, 90],
  [84, 83],
  [75, 90],
  [89, 87],
  [94, 83],
  [79, 92],
]
function courtProfile(i: number): Anatomy {
  const [x, y] = pivots[i]
  return {
    neck: [x, y, 108],
    tint: 0x62ebd1,
    machine: i === 12 || i === 14,
    metal: [0, 5, 7, 10, 12, 14].includes(i),
    flight: [11, 15, 16, 18].includes(i),
  }
}
function relief(i: number) {
  const [cx, cy] = pivots[i]
  return Uint8Array.from({ length: N * N }, (_, index) => {
    const x = index % N,
      y = Math.floor(index / N)
    const face = Math.exp(-(((x - cx) / 48) ** 2 + ((y - cy + 39) / 52) ** 2))
    const shoulders = Math.exp(-(((x - 72) / 94) ** 2 + ((y - 135) / 40) ** 2))
    return Math.min(253, 28 + 166 * face + 96 * shoulders)
  })
}
function buildRig(kind: Portrait, data: Uint8Array, shade = -1, atlas = 'undead.webp') {
  const profile = shade >= 0 ? courtProfile(shade) : anatomy[kind]
  const [nx, ny, nz] = profile.neck
  const [mx, my] = profile.mouth ?? [nx, ny]
  const { file, col, row, cols, rows } =
    shade >= 0 ? { file: atlas, col: shade % 4, row: Math.floor(shade / 4), cols: 4, rows: 5 } : sheet(kind)
  const map = maps.get(file)!
  const scan = shade >= 0 ? relief(shade) : data.subarray(ids[kind] * N * N, (ids[kind] + 1) * N * N)
  const geo = new T.BufferGeometry()
  const pos = new Float32Array(N * N * 3),
    uv = new Float32Array(N * N * 2)
  const joints = new Uint16Array(N * N * 4),
    weights = new Float32Array(N * N * 4)
  const faces: number[] = []
  const threshold = kind === 'ballista' ? 32 : kind === 'archmage' ? 10 : kind === 'phoenix' ? 22 : 16
  const xUV = (x: number) => (col + (x + 0.5) / N) / cols
  const yUV = (y: number) => 1 - (row + (y + 0.5) / N) / rows
  const zAt = (x: number, y: number) => pos[(Math.round(y) * N + Math.round(x)) * 3 + 2]
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      const i = y * N + x
      const sample = scan[i]
      // Samples at a silhouette can include the distant backdrop. Carry the
      // depth of the adjacent surface into the rim to prevent long edge spikes.
      const nearby = Math.max(scan[i - 1] ?? 0, scan[i + 1] ?? 0, scan[i - N] ?? 0, scan[i + N] ?? 0)
      const surfaceDepth = sample > threshold && x > 0 && x < N - 1 ? Math.max(sample, nearby - 7) : sample
      let z = 46 * Math.tanh((surfaceDepth - nz) / 98)
      // Rebuild the orbital rim, lids and brow ridge at portrait scale.
      for (const [ex, ey, r] of profile.eyes ?? []) {
        const d = ((x - ex) / r) ** 2
        z +=
          1.4 * Math.exp(-d - ((y - ey) / (0.44 * r)) ** 2) - 2.4 * Math.exp(-0.6 * d - ((y - ey) / r) ** 2)
      }
      pos[i * 3] = x - 71.5
      pos[i * 3 + 1] = 71.5 - y
      pos[i * 3 + 2] = z
      uv[i * 2] = xUV(x)
      uv[i * 2 + 1] = yUV(y)

      const lateral = Math.abs(x - nx)
      let head = profile.machine ? 0 : 1 - smoothstep(y + Math.max(0, lateral - 17) * 0.38, ny - 15, ny + 17)
      if (kind === 'mortar') head *= smoothstep(x, 46, 77)
      if (kind === 'copter') head *= smoothstep(x, 26, 58) * smoothstep(y, 15, 38)
      if (kind === 'paladin' || kind === 'archmage') head *= smoothstep(x, 25, 53)
      if (kind === 'blood_mage') head *= smoothstep(x, 30, 55)
      const jaw = profile.mouth
        ? head * smoothstep(y, my - 1, my + 6) * (1 - smoothstep(Math.abs(x - mx), 6, 22))
        : 0
      joints[4 * i + 1] = 1
      joints[4 * i + 2] = 2
      weights[4 * i] = 1 - head
      weights[4 * i + 1] = head - jaw
      weights[4 * i + 2] = jaw
      if (x && y && sample > threshold && scan[i - N - 1] > threshold) {
        if (scan[i - N] > threshold) faces.push(i - N - 1, i, i - N)
        if (scan[i - 1] > threshold) faces.push(i - N - 1, i - 1, i)
      }
    }
  geo.setIndex(faces)
  geo.setAttribute('position', new T.BufferAttribute(pos, 3))
  geo.setAttribute('uv', new T.BufferAttribute(uv, 2))
  geo.setAttribute('skinIndex', new T.BufferAttribute(joints, 4))
  geo.setAttribute('skinWeight', new T.BufferAttribute(weights, 4))
  geo.computeVertexNormals()
  const surface = new T.MeshStandardMaterial({
    map,
    emissiveMap: map,
    emissive: 0xffffff,
    emissiveIntensity: 0.39,
    bumpMap: map,
    bumpScale: profile.metal ? 0.6 : 0.24,
    metalness: profile.metal ? 0.22 : 0.02,
    roughness: profile.metal ? 0.45 : 0.73,
    side: T.DoubleSide,
  })
  const root = new T.SkinnedMesh(geo, surface)
  const chest = new T.Bone(),
    head = new T.Bone(),
    jaw = new T.Bone()
  root.add(chest)
  chest.add(head)
  head.position.set(nx - 71.5, 71.5 - ny, 0)
  head.add(jaw)
  jaw.position.set(mx - nx, ny - my, zAt(mx, my) - 8)
  root.bind(new T.Skeleton([chest, head, jaw]))
  root.frustumCulled = false

  // A curved upper lid closes across each eye. Its leading edge follows the
  // profile of the socket, with a strip of skin from just above the lash line.
  const lids = profile.eyes?.map(([x, y, r, slope]) => {
    const lid = new T.PlaneGeometry(1, 1, 12, 3)
    const points = lid.getAttribute('position'),
      tex = lid.getAttribute('uv')
    const mesh = new T.Mesh(lid, new T.MeshBasicMaterial({ map, color: 0xbfafa8, side: T.DoubleSide }))
    mesh.frustumCulled = false
    head.add(mesh)
    return (closed: number) => {
      mesh.visible = closed > 0.02
      if (!mesh.visible) return
      for (let i = 0; i < points.count; i++) {
        const a = (i % 13) / 6 - 1,
          b = Math.floor(i / 13) / 3
        const px = x + a * r,
          py = y + slope * a * r
        const height = Math.sqrt(1 - a * a) * r * (profile.flight ? 0.8 : 0.48)
        const v = py - height + 2 * height * closed * b
        points.setXYZ(i, px - nx, ny - v, zAt(px, v) + 1.2)
        tex.setXY(i, xUV(px), yUV(py - height - 1.4 + b))
      }
      points.needsUpdate = tex.needsUpdate = true
    }
  })

  // Stagger glances and blinks by character. A glance settles, holds, and
  // returns; breathing, eye closures and movement cues run independently.
  const effects = ambientEffects(root, kind)
  const phase = ids[kind] * 1.73
  return {
    root,
    animate(t: number, u: Entity) {
      effects?.(t)
      const beat = t * (profile.flight ? 2.6 : 1.63) + phase
      const breath = Math.sin(beat) + 0.16 * Math.sin(beat * 1.9)
      const intro = Math.exp(-t * 4.2)
      const cycle = (t + 0.22 * phase) % 8.9
      const glance = smoothstep(cycle, 0.45, 1.03) - smoothstep(cycle, 2.3, 3.5)
      const check = smoothstep(cycle, 5, 5.77) - smoothstep(cycle, 6.2, 6.93)
      const action = Math.sin(Math.PI * clamp(u.swing / 0.3, 0, 1))
      const blink = cycle - (cycle < 3 ? 1.43 : cycle < 7 ? 4.95 : 8.07)
      lids?.forEach((close) => close(1 - smoothstep(Math.abs(blink), 0.012, blink < 0 ? 0.08 : 0.145)))
      if (profile.machine) {
        chest.rotation.set(0.018 * breath - action * 0.05, 0.082 * Math.sin(0.87 * t) + intro * 0.082, 0)
        chest.position.y = kind === 'tank' ? Math.sin(t * 19) * 0.21 : Math.sin(beat) * 0.36
        return
      }
      chest.position.y = breath * (profile.flight ? 1.42 : 0.77)
      chest.rotation.y = 0.022 * Math.sin(beat * 0.78)
      head.rotation.set(
        0.029 * breath + 0.049 * check + 0.095 * intro + 0.09 * action,
        -0.175 * glance + 0.108 * check + 0.028 * Math.sin(beat * 0.6) - 0.14 * intro,
        0.017 * Math.cos(beat * 0.92) + 0.032 * glance - 0.029 * check,
      )
      jaw.rotation.x = 0.012 * breath + 0.084 * action + intro * 0.1 * Math.sin(19 * t)
      jaw.position.y = ny - my - 0.23 * breath - 0.93 * action
    },
  }
}

export class LivePortrait {
  private scene = new T.Scene()
  private camera = new T.OrthographicCamera(-65, 65, 65, -65, 1, 400)
  private renderer?: T.WebGLRenderer
  private rigs = new Map<string, ReturnType<typeof buildRig>>()
  private active?: ReturnType<typeof buildRig>
  private subject?: Entity
  private geometry?: Uint8Array
  private selectedAt = 0
  private lastFrame = -Infinity
  private rim = new T.DirectionalLight(0xffffff, 0.9)
  private key = new T.DirectionalLight(0xffeedb, 1.56)

  constructor() {
    scans.then((data) => {
      this.geometry = data
    })
  }
  private init() {
    const renderer = new T.WebGLRenderer({ alpha: true, antialias: true })
    renderer.setSize(256, 256, false)
    renderer.domElement.className = 'live-portrait'
    renderer.domElement.setAttribute('aria-hidden', 'true')
    this.camera.position.z = 180
    this.key.position.set(-0.68, 0.75, 1)
    this.rim.position.set(1, 0.55, -0.18)
    this.scene.add(this.key, this.rim, new T.HemisphereLight(0xd8e4ff, 0xffcfbf, 1))
    this.renderer = renderer
  }

  attach(button: HTMLButtonElement, unit: Entity, champion: number) {
    const kind = portraitKind(unit, champion)
    const side = unit.faction
    const shade = wildSide(side) ? atlases[side].portraits.indexOf(kind) : unit.undead ? shadeIndex(kind) : -1
    if (shade < 0 && !Object.hasOwn(ids, kind)) return
    const id = (Object.hasOwn(ids, kind) ? kind : 'guard') as Portrait
    const key = shade < 0 ? id : side + shade
    const file = shade >= 0 ? side + '.webp' : sheet(id).file
    if (!this.geometry || !maps.has(file)) {
      // Leave the matching static card visible on slow or unavailable connections.
      Promise.all([scans, textures.get(file)]).then(() => {
        if (button.isConnected && this.geometry && maps.has(file)) this.attach(button, unit, champion)
      })
      return
    }
    if (!this.renderer) this.init()
    let rig = this.rigs.get(key)
    if (!rig) {
      rig = buildRig(id, this.geometry, shade, file)
      this.rigs.set(key, rig)
    }
    if (this.active !== rig || this.subject !== unit) {
      if (this.active) this.scene.remove(this.active.root)
      this.subject = unit
      this.active = rig
      this.scene.add(rig.root)
      this.rim.color.setHex(
        side === 'orc' ? 0xff9742 : side === 'nightelf' ? 0x83ffd8 : shade >= 0 ? 0x62ebd1 : anatomy[id].tint,
      )
      this.selectedAt = performance.now()
    }
    button.style.setProperty('--aura', this.rim.color.clone().multiplyScalar(0.34).getStyle())
    button.append(this.renderer!.domElement)
    this.lastFrame = -Infinity
  }

  render(now: number) {
    if (
      !this.renderer?.domElement.isConnected ||
      !this.active ||
      !this.subject ||
      now - this.lastFrame < 1000 / 30 - 0.5
    )
      return
    const t = Math.max(0, now - this.selectedAt) / 1000
    this.active.animate(t, this.subject)
    this.key.position.x = -0.68 + 0.19 * Math.sin(t * 0.92)
    this.rim.intensity = 0.94 + 0.27 * Math.sin(t * 2.3) + 0.17 * Math.sin(t * 3.34)
    this.renderer.render(this.scene, this.camera)
    this.lastFrame = now
  }
}
