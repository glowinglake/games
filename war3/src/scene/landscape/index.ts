import * as T from 'three'
import { MAPS, type MapSpec } from '../../maps.ts'
import { clamp, H, river, W } from '../../navigation.ts'
import { Parts, rng } from '../mesh.ts'
import { bridge, genericBridge } from './bridges.ts'
import {
  bank,
  border,
  bridgeEdgeDist,
  ground,
  height,
  minDistPt,
  minRoadDist,
  setActiveMap,
  terrainBedHeight,
  trackMesh,
} from './elevation.ts'
import { forest, genericForest, genericMeadows, meadows, pine } from './flora.ts'
import { buildLandmark, campProps } from './landmarks.ts'
import { terrainMapsGeneric } from './terrainGeneric.ts'
import { makeTerrainMaterial } from './terrainHelpers.ts'
import { terrainMaps } from './terrainValley.ts'
import { genericWater, stream } from './water.ts'

export { ground, height, pine, setActiveMap }

const { abs, min, hypot } = Math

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
