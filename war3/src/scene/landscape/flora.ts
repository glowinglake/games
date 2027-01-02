import * as T from 'three'
import type { MapSpec } from '../../maps.ts'
import { clamp, H, W } from '../../navigation.ts'
import { materials, Parts, rng } from '../mesh.ts'
import { bank, border, bridgeEdgeDist, ground, height, minDistPt, minRoadDist } from './elevation.ts'

const { sin, cos, abs, max, min, hypot } = Math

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

export function palm(seed: number) {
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

export function forest(scene: T.Scene, added: T.Object3D[], ownGeos: Set<T.BufferGeometry>) {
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

export function genericForest(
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
export function buildGrassTuftGeometry(distant = false) {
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

export function makeGrassMat(grassTime: { value: number }) {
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

export function meadows(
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

export function genericMeadows(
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
