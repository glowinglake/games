import * as T from 'three'
import type { MapCamp, MapLandmark, MapSpec } from '../../maps.ts'
import type { Parts } from '../mesh.ts'
import { height, trackMesh } from './elevation.ts'
import { pine } from './flora.ts'

const { cos, sin } = Math

export function campProps(p: Parts, cx: number, cz: number, tier: MapCamp['tier'] = 'orange') {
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

export function buildLandmark(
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
