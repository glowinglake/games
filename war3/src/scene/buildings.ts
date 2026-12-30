import { courtBuilding } from './court.ts'
import * as T from 'three'
import type { Kind } from '../game.ts'
import { Parts, rng } from './mesh.ts'
import { pine } from './landscape.ts'

const gold = 0xd6a43e
const iron = 0x3b414d
const oak = 0x4f2e1c
const crimson = 0x9b1c1b
const cream = 0xded3be
const darkStoneCol = 0x676178
const undeadTrim = 0x8675a6

function flags(group: T.Group, x: number, y: number, z: number, evil: boolean) {
  const geo = new T.PlaneGeometry(24, 12, 8, 2)
  geo.translate(12, 0, 0)
  const flag = new T.Mesh(
    geo,
    new T.MeshStandardMaterial({
      color: evil ? 0x7b2fb5 : 0xb81e1c,
      roughness: 0.85,
      metalness: 0.0,
      side: T.DoubleSide,
    }),
  )
  flag.position.set(x, y, z)
  flag.name = 'banner'
  flag.castShadow = true
  group.add(flag)
}

function humanKeep(p: Parts) {
  // Stepped ashlar foundation plinth
  p.box(0x6e685e, 0, 2.5, 0, 102, 8, 84, 'stone')
  p.box(0x887f72, 0, 6.5, 0, 96, 4, 78, 'stone')
  // Main lower fortress bailey wall
  p.box(cream, 0, 26, 0, 88, 38, 70, 'stone')
  // Heavy corner & front buttresses
  for (const sx of [-1, 1]) {
    p.taperBox(0xc2b59e, sx * 25, 22, 36.5, 8, 34, 6, 0.72, 0.6, 'stone')
    p.taperBox(0xc2b59e, sx * 45.5, 20, 0, 6, 32, 10, 0.65, 0.8, 'stone')
  }
  // Crenellated perimeter battlements & machicolation corbels
  p.box(0x8a8070, 0, 44.5, 0, 92, 3.2, 74, 'stone')
  for (let i = -4; i <= 4; i++) {
    if (Math.abs(i) === 4) continue
    for (const sz of [-1, 1]) {
      p.box(cream, i * 9.5, 48.2, sz * 35.5, 5.2, 4.8, 3.4, 'stone')
      p.box(0x9a8f7c, i * 9.5, 42.4, sz * 35.8, 3.0, 2.8, 2.4, 'stone')
    }
  }
  // Beveled stone entry staircase with crimson royal carpet
  for (let i = 0; i < 6; i++) {
    p.box(0x9c9180, 0, i * 1.45, 52 - i * 2.8, 32 - i * 1.4, 2.8, 4.8, 'stone')
  }
  p.box(crimson, 0, 4.8, 45.5, 13.5, 0.8, 21, 'cloth', [0.38, 0, 0])
  p.box(gold, 0, 5.05, 45.5, 15.0, 0.4, 21, 'gold', [0.38, 0, 0])

  // Central tall donjon keep
  p.box(cream, 0, 60, -8, 56, 44, 48, 'stone')
  p.box(0x887e6e, 0, 81, -8, 60, 3.4, 52, 'stone')
  // Pitched terracotta hipped roof on central keep
  p.round(0xffffff, 0, 99, -8, 7, 45, 34, 'tile', 4, [0, Math.PI / 4, 0])
  p.round(gold, 0, 117, -8, 6, 8.5, 3.2, 'gold', 8)
  p.round(iron, 0, 130, -8, 0.7, 1.15, 28, 'metal')
  p.orb(gold, 0, 145, -8, 2.2, 3.2, 2.2, 'gold')

  // Glowing gothic mullioned windows across keep face
  for (const sx of [-1, 1]) {
    for (let i = 0; i < 2; i++) {
      const wx = sx * (8.5 + i * 11.5)
      p.box(iron, wx, 64, 16.4, 6.8, 12.5, 1.8, 'metal')
      p.box(0xffc34d, wx, 64, 17.0, 4.4, 10.2, 0.8, 'light')
      p.box(oak, wx, 64, 17.5, 0.8, 11, 0.6, 'wood')
      p.box(oak, wx, 64, 17.5, 4.8, 0.8, 0.6, 'wood')
    }
    // Lower bailey banners
    p.box(crimson, sx * 20, 27, 36.4, 7.6, 22, 0.9, 'cloth')
    p.box(gold, sx * 20, 26.5, 37.0, 3.6, 3.6, 0.7, 'gold', [0, 0, Math.PI / 4])
  }

  // 4 staggered cylindrical corner turrets with timber upper bands & conical tile roofs
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const tx = sx * 40
      const tz = sz * 31
      const th = sz < 0 ? 72 : 54
      p.round(0x6e685e, tx, 5, tz, 14.5, 16.8, 11, 'stone', 12)
      p.round(cream, tx, th / 2, tz, 12.2, 13.4, th, 'stone', 12)
      // Decorative stone collars & upper plaster timber-framed drum
      p.round(0x887f70, tx, 12, tz, 14.2, 14.2, 2.2, 'stone', 12)
      p.round(0x887f70, tx, th - 11, tz, 14.6, 13.2, 2.6, 'stone', 12)
      p.round(0xd6c8b0, tx, th - 5, tz, 14.2, 14.2, 10, 'plaster', 12)
      for (let i = 0; i < 6; i++) {
        const a = (i * Math.PI) / 3
        p.box(oak, tx + 14.1 * Math.sin(a), th - 5, tz + 14.1 * Math.cos(a), 1.6, 10, 1.4, 'wood', [0, a, 0])
        p.box(0x231d21, tx + 12.2 * Math.sin(a), th - 22, tz + 12.2 * Math.cos(a), 3.0, 9.5, 1.8, 'metal', [0, a, 0])
        p.box(0xffbe42, tx + 12.8 * Math.sin(a), th - 22, tz + 12.8 * Math.cos(a), 1.5, 7.2, 0.8, 'light', [0, a, 0])
      }
      p.round(0xffffff, tx, th + 14, tz, 0.8, 18.2, 30, 'tile', 12)
      p.round(gold, tx, th - 0.5, tz, 18.6, 18.2, 2.2, 'gold', 12)
      p.round(gold, tx, th + 29, tz, 0.25, 2.8, 9, 'gold', 8)
      p.orb(gold, tx, th + 34.5, tz, 1.4, 1.9, 1.4, 'gold')
    }
  }

  // Recessed arched portcullis gatehouse & studded oak double doors
  p.box(0x21181c, 0, 18, 35.5, 22, 23, 3.0, 'metal')
  for (let i = -4; i <= 4; i++) {
    const a = (i * Math.PI) / 9
    p.box(cream, 13 * Math.sin(a), 24.5 + 13 * Math.cos(a), 37.5, 4.6, 5.2, 6.0, 'stone', [0, 0, -a])
  }
  for (let i = -3; i <= 3; i++) p.box(0x643b24, i * 2.8, 17, 36.6, 2.5, 22, 1.8, 'wood')
  for (let i = -3; i <= 3; i++) p.box(iron, i * 3.0, 22, 37.6, 0.75, 14, 0.8, 'metal')
  for (const h of [15, 22, 27]) p.box(iron, 0, h, 37.6, 21, 1.0, 0.9, 'metal')
  p.box(gold, 0, 41, 39.5, 6.5, 6.5, 1.6, 'gold', [0, 0, Math.PI / 4])

  // Flanking wrought-iron fire braziers
  for (const sx of [-1, 1]) {
    p.round(iron, sx * 17, 9, 44.5, 2.3, 3.1, 13, 'metal', 8)
    p.round(gold, sx * 17, 16, 44.5, 4.1, 2.4, 3.2, 'gold', 8)
    p.orb(0xff9b1f, sx * 17, 20.5, 44.5, 2.8, 5.4, 2.8, 'light')
  }
}

function undeadKeep(p: Parts) {
  // Stepped obsidian/darkStone necropolis base
  p.box(0x3a3448, 0, 2.5, 0, 102, 8, 84, 'darkStone')
  p.box(darkStoneCol, 0, 25, 0, 88, 40, 70, 'darkStone')
  // Flying gothic buttresses
  for (const sx of [-1, 1]) {
    p.taperBox(0x4c465e, sx * 26, 26, 36.5, 7, 42, 6, 0.65, 0.55, 'darkStone')
    p.rod(0x5a5270, [sx * 26, 38, 36], [sx * 16, 56, 18], 2.2, 2.8, 'darkStone', 6)
    p.box(0x632d96, sx * 20, 26, 37.2, 7.2, 23, 0.9, 'cloth')
  }
  // Pointed central citadel tower
  p.box(darkStoneCol, 0, 56, -8, 56, 42, 48, 'darkStone')
  p.round(0xffffff, 0, 96, -8, 5, 44, 38, 'slate', 4, [0, Math.PI / 4, 0])
  p.round(iron, 0, 126, -8, 0.65, 1.8, 32, 'metal', 6)
  p.orb(0x64f2ff, 0, 144, -8, 2.5, 3.8, 2.5, 'light')

  // Towering bone & iron gothic pinnacles
  for (const sx of [-1, 1]) {
    p.round(0x3b334a, sx * 24, 96, 0, 0.2, 7.5, 68, 'metal', 5, [0, 0, -sx * 0.16])
    p.round(0x6b5f82, sx * 16, 102, -16, 0.2, 8.2, 72, 'metal', 5)
    for (const sz of [-1, 1]) {
      const tx = sx * 40
      const tz = sz * 31
      const th = sz < 0 ? 74 : 55
      p.round(darkStoneCol, tx, th / 2, tz, 11.5, 14.0, th, 'darkStone', 8)
      p.round(0xffffff, tx, th + 16, tz, 0.4, 16.8, 34, 'slate', 8)
      p.round(undeadTrim, tx, th + 35, tz, 0.15, 2.2, 11, 'metal', 5)
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2
        p.box(0x52ebff, tx + 11.8 * Math.sin(a), th - 20, tz + 11.8 * Math.cos(a), 1.6, 8.2, 0.9, 'light', [0, a, 0])
      }
    }
    // Cold cyan portal braziers
    p.round(iron, sx * 17, 9, 44.5, 2.4, 3.2, 13, 'metal', 8)
    p.round(undeadTrim, sx * 17, 16, 44.5, 4.0, 2.5, 3.0, 'metal', 8)
    p.orb(0x4bf4ff, sx * 17, 20.5, 44.5, 2.8, 5.4, 2.8, 'light')
  }
  // Glowing cyan runed portal & sculpted skull relief above doorway
  p.box(0x161224, 0, 18, 36.2, 22, 24, 2.5, 'metal')
  p.box(0x48efff, 0, 17, 37.2, 13, 19, 1.0, 'light')
  p.orb(0xcfc3b4, 0, 46, 37.5, 10.5, 11.2, 5.2, 'bone')
  p.box(0xb5a99c, 0, 38, 39.8, 11.5, 7.6, 4.8, 'bone')
  for (const sx of [-1, 1]) p.orb(0x46f0ff, sx * 3.6, 47, 42.2, 3.1, 2.6, 1.8, 'light')
  for (let i = -2; i <= 2; i++) p.box(0x211a30, i * 2.1, 38, 42.4, 0.85, 5.2, 1.0, 'metal')
  // Entry steps
  for (let i = 0; i < 5; i++) {
    p.box(0x524b63, 0, i * 1.6, 51 - i * 3.0, 32 - i * 1.5, 2.8, 4.8, 'darkStone')
  }
  p.box(0x5e2e88, 0, 4.8, 45.5, 13, 0.8, 21, 'cloth', [0.38, 0, 0])
}

function humanBarracks(p: Parts) {
  const w = 58,
    d = 42,
    h = 31
  // Stone foundation & lower walls
  p.box(0x7c7468, 0, 3, -2, w + 10, 7, d + 10, 'stone')
  p.box(cream, 0, 9, -2, w, 13, d, 'stone')
  // Upper timber-framed plaster garrison hall
  p.box(0xdfd3bc, 0, 23, -2, w - 1, 17, d - 1, 'plaster')
  // Dark oak vertical/horizontal beams
  for (const sz of [-1, 1]) {
    for (const ax of [-0.49, -0.18, 0.18, 0.49]) {
      p.box(oak, w * ax, 23, -2 + sz * (d / 2), 2.5, 17, 2.6, 'wood')
    }
    p.box(oak, 0, 15.5, -2 + sz * (d / 2), w + 2, 2.4, 2.8, 'wood')
    p.box(oak, 0, 31, -2 + sz * (d / 2), w + 2, 2.4, 2.8, 'wood')
  }
  // Pitched terracotta tile roof
  const r = (d / 2 + 5) / Math.cos(0.72)
  for (const sz of [-1, 1]) {
    p.box(0xffffff, 0, h + r * 0.34, -2 + sz * r * 0.36, w + 9, 3.2, r, 'tile', [sz * 0.72, 0, 0])
    p.box(oak, 0, h + 1, -2 + sz * (d / 2 + 4.5), w + 10, 2.6, 2.6, 'wood')
    // Glowing recessed garrison windows
    p.box(0x281f1b, sz * w * 0.34, 21, -2 + d / 2 + 0.6, 7.6, 8.2, 1.8, 'wood')
    p.box(0xffc34d, sz * w * 0.34, 21, -2 + d / 2 + 1.2, 5.4, 6.2, 0.8, 'light')
    p.box(oak, sz * w * 0.34, 21, -2 + d / 2 + 1.7, 0.8, 7.4, 0.8, 'wood')
  }
  p.box(oak, 0, h + (d / 2 + 5) * 0.88, -2, w + 12, 3.0, 3.8, 'wood')
  // Roof dormer
  p.box(0xdfd3bc, -12, h + 13, 8, 12, 10, 10, 'plaster')
  p.round(0xffffff, -12, h + 19, 8, 0.4, 9.5, 9, 'tile', 4, [0, Math.PI / 4, 0])
  // Stone chimney
  p.box(0x887f72, 16, h + 12, -13, 9, 28, 9, 'stone')
  p.box(iron, 16, h + 27, -13, 11, 2.5, 11, 'metal')

  // Arched iron-bound gate & crossed broadsword emblem
  p.box(0x291a16, 0, 11, d / 2 - 1, 16, 19, 2.2, 'wood')
  for (const sx of [-1, 1]) {
    p.box(0x9ea8b6, 0, 29, d / 2 + 1.6, 2.4, 21, 1.3, 'metal', [0, 0, sx * 0.82])
    p.box(gold, sx * 4.8, 25.5, d / 2 + 1.8, 7.6, 1.4, 1.8, 'gold', [0, 0, sx * 0.82])
    // Banners flanking door
    p.box(crimson, sx * 12, 15, d / 2 + 1.2, 4.4, 11, 0.7, 'cloth')
  }

  // Attached timber-fenced training courtyard (right front)
  p.box(0x6e604f, 0, 1.2, 26, 56, 2.4, 18, 'stone')
  for (let i = 0; i < 6; i++) {
    const fx = -26 + i * 10.4
    if (i !== 2 && i !== 3) p.box(oak, fx, 5.2, 34, 1.6, 8.2, 1.6, 'wood')
  }
  p.box(oak, -21, 7.2, 34, 12, 1.2, 1.2, 'wood')
  p.box(oak, 21, 7.2, 34, 12, 1.2, 1.2, 'wood')
  // Wooden weapon rack with upright swords
  p.box(0x6b4728, -20, 6.2, 26, 9, 1.2, 2.2, 'wood')
  for (const sx of [-23, -20, -17]) {
    p.box(0xb5bfcc, sx, 8.5, 26, 0.9, 8.5, 0.5, 'metal')
    p.box(gold, sx, 6.2, 26, 2.6, 0.6, 0.9, 'gold')
  }
  // Straw sparring dummy
  p.round(0x6b4728, 19, 6, 26, 0.8, 0.9, 12, 'wood', 6)
  p.box(0xc79e4a, 19, 9, 26, 7.5, 2.8, 2.6, 'thatch')
  p.orb(0xd1ab54, 19, 12.2, 26, 2.0, 2.2, 2.0, 'thatch')
  // Blacksmith anvil & barrels
  p.taperBox(0x3a3f4a, 24, 3.8, 23, 3.5, 4.2, 2.6, 1.35, 0.85, 'metal')
  for (let i = 0; i < 2; i++) {
    p.round(0x8c5f36, 29 - i * 6.2, 6, 16, 3.4, 3.6, 9.5, 'wood', 9)
    p.round(iron, 29 - i * 6.2, 3.6, 16, 3.8, 3.8, 0.9, 'metal', 9)
    p.round(iron, 29 - i * 6.2, 8.6, 16, 3.8, 3.8, 0.9, 'metal', 9)
  }
}

function undeadCrypt(p: Parts) {
  const w = 56,
    d = 42,
    h = 28
  p.box(0x3c354c, 0, 3, 0, w + 10, 7, d + 10, 'darkStone')
  p.box(darkStoneCol, 0, h / 2 + 2, 0, w, h, d, 'darkStone')
  // Gothic ribbed slate vault roof
  const r = (d / 2 + 5) / Math.cos(0.76)
  for (const sz of [-1, 1]) {
    p.box(0xffffff, 0, h + r * 0.36, sz * r * 0.34, w + 10, 3.2, r, 'slate', [sz * 0.76, 0, 0])
    for (const ax of [-22, -7, 7, 22]) {
      p.box(0x4a435c, ax, h + r * 0.37, sz * r * 0.34, 2.2, 4.2, r + 1.5, 'darkStone', [sz * 0.76, 0, 0])
    }
    p.box(0x63f0ff, sz * 18, 17, d / 2 + 1.4, 5.0, 6.2, 0.9, 'light')
  }
  p.box(0x433b54, 0, h + (d / 2 + 5) * 0.92, 0, w + 12, 3.2, 4.2, 'darkStone')
  // Skull & bone doorway with eerie cyan mist glow
  p.box(0x161221, 0, 12, d / 2 + 0.8, 16, 19, 2.4, 'metal')
  p.box(0x48f2ff, 0, 11, d / 2 + 1.6, 10, 15, 0.9, 'light')
  p.orb(0xd4c6b5, 0, 24.5, d / 2 + 2.2, 4.5, 4.8, 3.0, 'bone')
  for (const sx of [-1, 1]) {
    p.orb(0x4ff5ff, sx * 1.6, 25, d / 2 + 4.4, 1.1, 0.9, 0.6, 'light')
    // Bone corner spikes & wrought-iron fence posts
    p.round(0xd4c6b5, sx * 26, 26, d / 2 + 2, 0.2, 1.8, 12, 'bone', 5)
    p.round(iron, sx * 16, 7, d / 2 + 10, 0.5, 1.2, 13, 'metal', 5)
    p.round(iron, sx * 25, 7, d / 2 + 10, 0.5, 1.2, 13, 'metal', 5)
    p.box(iron, sx * 20.5, 9, d / 2 + 10, 9.5, 1.0, 0.9, 'metal')
  }
}

function humanTower(p: Parts) {
  // Battered stone base & shaft with buttresses
  p.round(0x6e685e, 0, 4, 0, 21.5, 25.5, 9, 'stone', 12)
  p.round(cream, 0, 26, 0, 13.5, 19.5, 38, 'stone', 12)
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + Math.PI / 4
    p.taperBox(0x9a9080, 17.5 * Math.sin(a), 19, 17.5 * Math.cos(a), 5.0, 28, 6.2, 0.65, 0.55, 'stone', [0, a, 0])
  }
  // Arrow loops
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2
    p.box(0x211b19, 16.5 * Math.sin(a), 27, 16.5 * Math.cos(a), 1.8, 8.5, 2.0, 'metal', [0, a, 0])
  }
  // Overhanging corbeled timber-and-stone hoarding gallery
  p.round(0x7c7366, 0, 45.5, 0, 21.0, 14.5, 5, 'stone', 10)
  p.round(0xd8cbb4, 0, 54.5, 0, 20.0, 20.0, 13, 'plaster', 10)
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4
    p.box(oak, 19.8 * Math.sin(a), 54.5, 19.8 * Math.cos(a), 2.4, 13.5, 2.2, 'wood', [0, a, 0])
    p.box(0x251c1a, 19.6 * Math.sin(a), 54.5, 19.6 * Math.cos(a), 6.2, 7.2, 1.5, 'wood', [0, a + Math.PI / 8, 0])
    // Banners hanging from gallery
    p.box(crimson, 21.0 * Math.sin(a), 40.5, 21.0 * Math.cos(a), 5.6, 11.5, 0.8, 'cloth', [0, a, 0])
    p.box(gold, 21.4 * Math.sin(a), 40.5, 21.4 * Math.cos(a), 2.2, 2.2, 0.6, 'gold', [0, a, Math.PI / 4])
  }
  // Warm beacon hearth glowing inside upper lantern ring
  p.orb(0xffca42, 0, 55.5, 0, 10.5, 10.5, 10.5, 'light')
  // Octagonal terracotta spire & finial
  p.round(gold, 0, 62, 0, 23.8, 23.2, 2.2, 'gold', 8)
  p.round(0xffffff, 0, 75, 0, 0.8, 24.5, 25, 'tile', 8)
  p.round(gold, 0, 91, 0, 0.2, 2.6, 10, 'gold', 6)
}

function undeadSpire(g: T.Group, p: Parts) {
  // Stepped darkStone ziggurat base
  for (let i = 0; i < 4; i++) {
    p.box(
      i === 3 ? 0x3b324a : darkStoneCol,
      0,
      i * 4.5 + 2,
      0,
      46 - i * 6.5,
      5.2,
      46 - i * 6.5,
      'darkStone',
    )
  }
  // Central obsidian plinth with glowing cyan rune bands
  p.round(0x2f2a42, 0, 36, 0, 7.5, 15.5, 42, 'metal', 4, [0, Math.PI / 4, 0])
  for (const y of [22, 34, 48]) {
    p.round(0x4bf4ff, 0, y, 0, 14 - y * 0.12, 14.5 - y * 0.12, 1.4, 'light', 4, [0, Math.PI / 4, 0])
  }
  // Four curved obsidian & bone cradling ribs
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      p.rod(0x524869, [sx * 16, 16, sz * 16], [sx * 10, 48, sz * 10], 2.1, 3.6, 'darkStone', 6)
      p.rod(0xc9bdae, [sx * 10, 48, sz * 10], [sx * 6.2, 72, sz * 6.2], 0.3, 1.9, 'bone', 5)
    }
  }
  // Separate levitating glowing crystal group animated in View.updateActor
  const cp = new Parts()
  cp.round(0x3ff0ff, 0, -5, 0, 6.2, 0.9, 13, 'light', 6)
  cp.round(0xc4fcff, 0, 8, 0, 0.15, 6.2, 14, 'light', 6)
  const crystal = cp.build()
  crystal.name = 'crystal'
  crystal.position.set(0, 74, 0)
  g.add(crystal)
}

function farm(p: Parts) {
  const w = 40,
    d = 30,
    h = 20
  // Fieldstone base
  p.box(0x7c7468, 0, 2.5, -2, w + 8, 6, d + 8, 'stone')
  // Plaster & dark oak cottage walls
  p.box(0xe2d4ba, 0, h / 2 + 2, -2, w, h, d, 'plaster')
  for (const sz of [-1, 1]) {
    for (const ax of [-0.49, -0.15, 0.15, 0.49]) {
      p.box(oak, w * ax, h / 2 + 2, -2 + sz * (d / 2), 2.2, h, 2.4, 'wood')
    }
    p.box(oak, 0, h, -2 + sz * (d / 2), w + 2, 2.4, 2.6, 'wood')
    // Warm cottage window
    p.box(0x281e1a, sz * 13, 12, -2 + d / 2 + 0.7, 6.2, 6.8, 1.5, 'wood')
    p.box(0xffc957, sz * 13, 12, -2 + d / 2 + 1.3, 4.4, 5.0, 0.7, 'light')
  }
  // Thick layered golden thatch roof
  const r = (d / 2 + 5) / Math.cos(0.75)
  for (const sz of [-1, 1]) {
    p.box(0xf0cd7d, 0, h + 1 + r * 0.34, -2 + sz * r * 0.35, w + 10, 4.6, r, 'thatch', [sz * 0.75, 0, 0])
  }
  // Crossed timber gable poles
  for (const sx of [-1, 1]) {
    for (const ang of [-0.68, 0.68]) {
      p.box(oak, sx * (w / 2 + 4), h + 16, -2, 1.8, 12, 1.8, 'wood', [ang, 0, 0])
    }
  }
  p.box(oak, 0, h + 15.5, -2, w + 12, 2.6, 3.2, 'wood')
  // Stone chimney & front porch awning
  p.box(0x887f72, 11, h + 10, -10, 8, 28, 8, 'stone')
  p.box(0x3a241b, 0, 8.5, -2 + d / 2 + 0.6, 10, 14, 1.8, 'wood')
  p.box(0x8c5f36, 0, 16.5, -2 + d / 2 + 4.2, 14, 1.4, 7.5, 'wood', [0.22, 0, 0])

  // Split-rail wooden fence enclosing vegetable garden
  p.box(0x523e2a, -1, 1.0, 22, 52, 1.8, 16, 'wood')
  for (let i = 0; i < 8; i++) {
    const fx = -26 + i * 7.4
    p.box(0x7d5733, fx, 5.2, 29.5, 1.6, 9.5, 1.6, 'wood')
    // Pumpkins & cabbages in garden rows
    p.orb(i % 2 ? 0x4c782c : 0xcf6d24, fx, 3.5, 22.5, 3.4, 2.8, 3.2, 'cloth')
  }
  p.box(0x6e4a2b, 0, 7.2, 29.5, 53, 1.2, 1.2, 'wood')
  p.box(0x6e4a2b, 0, 4.2, 29.5, 53, 1.2, 1.2, 'wood')
  // Stacked golden hay bales & wooden trough
  p.round(0xd8a846, -24, 5, 3, 3.8, 3.8, 8.5, 'thatch', 10, [0, 0.3, Math.PI / 2])
  p.round(0xcfa03e, -24, 10, 0, 3.5, 3.5, 8.0, 'thatch', 10, [0, -0.2, Math.PI / 2])
  p.box(0x6e4a2b, 24, 3.5, 6, 4.2, 4.2, 10, 'wood')
}

function mine(p: Parts, random: () => number) {
  // Stratified mossy rock hillside outcrop
  for (let i = 0; i < 34; i++) {
    const a = i * 2.4
    const r = 11 + random() * 21
    p.orb(
      i % 3 === 0 ? 0x6f6c64 : i % 2 ? 0x5c5b60 : 0x6b6257,
      Math.sin(a) * r,
      9 + random() * 12,
      Math.cos(a) * r,
      16 + random() * 5,
      16 + random() * 14,
      15 + random() * 4,
      'rock',
      [random() * 0.4, random() * 2, random() * 0.4],
    )
  }
  // Natural gleaming gold-vein crystal seams jutting from rock crown
  for (let i = 0; i < 16; i++) {
    const a = i * 1.9 + random() * 0.4
    const rad = 8 + random() * 16
    p.round(0xe5ad2e, Math.sin(a) * rad, 34 + random() * 8, Math.cos(a) * rad, 1.0, 5.5 + random() * 2.5, 16 + random() * 18, 'gold', 5, [
      0.38 * Math.sin(i),
      a,
      0.42 * Math.cos(i),
    ])
  }
  // Heavy timber-braced dark mine tunnel portal & hanging lantern
  p.box(0x141016, 0, 12, 42, 23, 24, 7, 'darkStone')
  for (const sx of [-12, 12]) {
    p.box(0x7d532f, sx, 12, 44.5, 4.8, 25, 5.5, 'wood')
  }
  p.box(0x96683c, 0, 24.5, 45.5, 34, 4.6, 6.8, 'wood')
  p.orb(0xffbd3c, 0, 20.5, 47.2, 2.2, 2.8, 2.2, 'light')
  // Wooden ties & iron rails extending outward
  for (let i = 0; i < 7; i++) {
    p.box(0x5b3c25, 0, 1.6, 46 + i * 3.4, 15, 1.2, 2.0, 'wood')
  }
  for (const sx of [-5.2, 5.2]) {
    p.box(iron, sx, 2.8, 56, 1.2, 1.2, 24, 'metal')
  }
  // Wooden minecart brimming with gleaming gold ore
  p.box(0x6e4728, 0, 7.6, 56, 12, 6.8, 15, 'wood')
  for (const sx of [-6.2, 6.2]) {
    p.box(iron, sx, 7.6, 56, 0.8, 7.2, 15.6, 'metal')
    for (const sz of [51, 61]) {
      p.round(iron, sx, 4.2, sz, 2.3, 2.3, 1.2, 'metal', 10, [0, 0, Math.PI / 2])
    }
  }
  for (let i = 0; i < 8; i++) {
    p.orb(0xf2bd38, (random() - 0.5) * 8.5, 11.4 + random() * 2.2, 56 + (random() - 0.5) * 10, 2.5, 2.0, 2.3, 'gold')
  }
  // Stacked timber ore crate beside tunnel
  p.box(0x8c6239, 21, 5.5, 44, 8, 8, 8, 'wood')
}

function altar(p: Parts) {
  // Stepped octagonal cream marble dais
  p.round(0x887f72, 0, 2.5, 0, 34, 38, 6, 'stone', 8)
  p.round(cream, 0, 7.0, 0, 28, 32, 4.5, 'stone', 8)
  // Front stone approach steps with gold edge trim
  for (let i = 0; i < 3; i++) {
    p.box(0xb5a892, 0, 1.5 + i * 2.2, 34 - i * 3.5, 18 - i * 1.6, 2.6, 5, 'stone')
  }
  p.box(crimson, 0, 4.6, 31, 9, 0.7, 13, 'cloth', [0.35, 0, 0])
  // Four fluted stone pillars with gilded capitals & bases
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + Math.PI / 4
    const px = 21 * Math.sin(a)
    const pz = 21 * Math.cos(a)
    p.box(0x8a8172, px, 10.5, pz, 7.5, 3.5, 7.5, 'stone', [0, a, 0])
    p.round(cream, px, 29, pz, 3.0, 3.6, 34, 'stone', 10)
    p.round(gold, px, 46.5, pz, 4.8, 3.2, 3.2, 'gold', 8)
    p.round(gold, px, 13.0, pz, 3.8, 4.4, 2.2, 'gold', 8)
    // Corner heraldic crimson banner
    p.box(crimson, 25.5 * Math.sin(a), 33, 25.5 * Math.cos(a), 4.6, 13, 0.7, 'cloth', [0, a, 0])
    p.box(gold, 26.0 * Math.sin(a), 33, 26.0 * Math.cos(a), 2.0, 2.0, 0.6, 'gold', [0, a, Math.PI / 4])
  }
  // Open octagonal stone architrave rim & gilded dome ribs (reveals glowing sacred hearth inside)
  for (let i = 0; i < 8; i++) {
    const a0 = (i * Math.PI) / 4 + Math.PI / 8
    const a1 = ((i + 1) * Math.PI) / 4 + Math.PI / 8
    const rRim = 22.5
    p.rod(
      cream,
      [rRim * Math.sin(a0), 49.5, rRim * Math.cos(a0)],
      [rRim * Math.sin(a1), 49.5, rRim * Math.cos(a1)],
      2.6,
      2.6,
      'stone',
      6,
    )
    p.rod(
      gold,
      [rRim * Math.sin(a0), 52.2, rRim * Math.cos(a0)],
      [rRim * Math.sin(a1), 52.2, rRim * Math.cos(a1)],
      1.1,
      1.1,
      'gold',
      6,
    )
  }
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2 + Math.PI / 4
    p.rod(gold, [21 * Math.sin(a), 52, 21 * Math.cos(a)], [0, 68, 0], 0.9, 1.5, 'gold', 6)
  }
  p.orb(0xffc942, 0, 70.5, 0, 3.8, 4.8, 3.8, 'light')
  // Raised central heroic altar plinth with sacred golden flame & greatsword monument
  p.round(0x887f72, 0, 13.5, 0, 10, 13, 8, 'stone', 8)
  p.round(gold, 0, 18.2, 0, 11.2, 9.5, 2.2, 'gold', 8)
  p.orb(0xffad29, 0, 22.8, 0, 5.2, 7.6, 5.2, 'light')
  // Upright gilded monumental sword behind the sacred flame
  p.box(0xd9e4f0, 0, 34, -4, 2.4, 24, 0.9, 'metal')
  p.box(gold, 0, 28, -4, 9.2, 1.6, 1.5, 'gold')
  p.round(0xd9e4f0, 0, 47.5, -4, 0.12, 1.6, 4.8, 'metal', 4)
}

export function mill(g: T.Group, p: Parts) {
  p.box(0x7c7468, 0, 2.5, 0, 56, 6, 40, 'stone')
  p.box(0xdfd3bc, 0, 16, 0, 48, 22, 32, 'plaster')
  p.box(0xffffff, 0, 34, 8, 54, 3, 24, 'tile', [0.65, 0, 0])
  p.box(0xffffff, 0, 34, -8, 54, 3, 24, 'tile', [-0.65, 0, 0])
  // Stacked timber logs
  for (let i = 0; i < 3; i++)
    p.round(0x7c502c, -18, 4 + i * 3.2, 22, 2.0, 2.0, 14, 'bark', 7, [0, 0, Math.PI / 2])
  // Spinning wooden water/saw wheel
  const wp = new Parts()
  wp.round(0x6e4728, 0, 0, 0, 11, 11, 2.8, 'wood', 12, [0, 0, Math.PI / 2])
  for (let i = 0; i < 6; i++)
    wp.box(0x4f3018, 0, 0, 0, 4.2, 1.4, 21, 'wood', [(i * Math.PI) / 6, 0, 0])
  const wheel = wp.build()
  wheel.name = 'wheel'
  wheel.position.set(27, 13, 0)
  g.add(wheel)
}

export function blacksmith(p: Parts) {
  p.box(0x6e685e, 0, 2.5, 0, 54, 6, 44, 'stone')
  p.box(0xc9bca4, -8, 16, -2, 36, 22, 34, 'stone')
  p.round(0x454140, -8, 34, -2, 2, 27, 16, 'slate', 4, [0, Math.PI / 4, 0])
  // Glowing forge hearth & chimney
  p.box(0x28211f, 16, 13, -4, 16, 22, 16, 'stone')
  p.orb(0xff8c24, 16, 10, 5, 5.5, 6.2, 4.2, 'light')
  p.box(0x524c48, 16, 33, -4, 10, 22, 10, 'stone')
  // Anvil outside
  p.taperBox(0x3a3f4a, 14, 5.2, 14, 5.0, 5.5, 3.6, 1.4, 0.85, 'metal')
}

export function scoutTower(p: Parts) {
  p.round(0x72695e, 0, 3, 0, 14, 17, 7, 'stone', 8)
  p.box(0x825934, 0, 24, 0, 16, 38, 16, 'wood')
  p.box(0xdfd3bc, 0, 48, 0, 24, 12, 24, 'plaster')
  p.round(0xffffff, 0, 62, 0, 0.6, 21, 18, 'tile', 4, [0, Math.PI / 4, 0])
}

export function cannonTower(p: Parts) {
  p.round(0x6e685e, 0, 4, 0, 24, 28, 9, 'stone', 10)
  p.round(cream, 0, 24, 0, 19, 23, 34, 'stone', 10)
  p.round(0x40444d, 0, 44, 0, 21, 21, 6, 'metal', 10)
  for (let i = 0; i < 4; i++) {
    const a = (i * Math.PI) / 2
    p.round(0x2d323a, 19 * Math.sin(a), 41, 19 * Math.cos(a), 2.2, 2.8, 14, 'metal', 8, [
      Math.cos(a) * Math.PI * 0.45,
      0,
      -Math.sin(a) * Math.PI * 0.45,
    ])
  }
  p.round(0xffffff, 0, 58, 0, 1, 21, 20, 'slate', 8)
}

export function arcaneTower(g: T.Group, p: Parts) {
  p.round(0x7d7687, 0, 4, 0, 18, 22, 8, 'stone', 8)
  p.round(0xebe4d8, 0, 28, 0, 10, 16, 42, 'plaster', 8)
  p.round(gold, 0, 50, 0, 14, 12, 3, 'gold', 8)
  const cp = new Parts()
  cp.round(0x52eaff, 0, -5, 0, 5.5, 0.8, 12, 'light', 6)
  cp.round(0xd1fcff, 0, 7, 0, 0.15, 5.5, 13, 'light', 6)
  const crystal = cp.build()
  crystal.name = 'crystal'
  crystal.position.set(0, 66, 0)
  g.add(crystal)
}

export function vault(p: Parts) {
  p.round(0x7c7468, 0, 3, 0, 32, 36, 6, 'stone', 8)
  p.round(cream, 0, 16, 0, 26, 26, 22, 'plaster', 8)
  p.orb(0x3a6ba8, 0, 34, 0, 22, 16, 22, 'cloth')
  p.round(gold, 0, 28, 0, 26.5, 26.5, 2.2, 'gold', 8)
  p.orb(0xffd24c, 0, 50, 0, 4.5, 5.8, 4.5, 'light')
}

export function sanctum(p: Parts) {
  p.box(0x7c7468, 0, 3, 0, 60, 7, 46, 'stone')
  p.box(0xebe2d0, 0, 19, 0, 50, 28, 36, 'plaster')
  p.round(0x9b1e1e, 0, 40, 0, 4, 29, 20, 'tile', 8)
  p.round(gold, 0, 33, 0, 26, 26, 2.2, 'gold', 8)
  p.orb(0xdf7cff, 0, 56, 0, 5.2, 6.4, 5.2, 'light')
  for (const sx of [-1, 1]) p.box(0xffc952, sx * 14, 18, 18.8, 6.5, 11, 1.0, 'light')
}

export function workshop(p: Parts) {
  p.box(0x6e685e, 0, 3, 0, 58, 7, 46, 'stone')
  p.box(0xc9bda4, 0, 18, 0, 52, 26, 38, 'stone')
  p.box(0xffffff, 0, 36, 9, 58, 3.2, 26, 'slate', [0.6, 0, 0])
  p.box(0xffffff, 0, 36, -9, 58, 3.2, 26, 'slate', [-0.6, 0, 0])
  // Twin iron smokestacks & front brass gear emblem
  for (const sx of [-15, 15]) p.round(0x3a3f4a, sx, 44, -10, 3.5, 4.4, 28, 'metal', 8)
  p.round(gold, 0, 20, 20, 9.5, 9.5, 2.2, 'gold', 10, [Math.PI / 2, 0, 0])
}

export function aviary(p: Parts) {
  p.round(0x696764, 0, 14, 0, 22, 34, 30, 'rock', 9)
  p.round(cream, 0, 38, 0, 16, 22, 24, 'stone', 8)
  p.round(0xffffff, 0, 56, 0, 0.8, 22, 20, 'tile', 8)
  // Wooden aerial roost perches
  for (const sx of [-1, 1]) p.rod(0x6e4728, [sx * 14, 42, 0], [sx * 30, 46, 6], 1.6, 1.6, 'wood', 6)
}

export function building(kind: Kind, evil = false, tier = 1) {
  const p = new Parts()
  const random = rng(101)
  const g = new T.Group()

  if (evil && !['keep', 'barracks', 'tower'].includes(kind)) courtBuilding(g, p, kind, tier)
  else if (kind === 'keep') {
    if (evil) {
      undeadKeep(p)
      courtBuilding(g, p, kind, tier)
    } else {
      humanKeep(p)
      // Tier 2 Keep & Tier 3 Castle add taller gilded spires
      if (tier >= 2) {
        p.round(gold, 0, 118, -8, 12, 16, 22, 'stone', 8)
        p.round(0xffffff, 0, 140, -8, 1, 18, 28, 'tile', 8)
      }
      if (tier >= 3) {
        for (const sx of [-1, 1]) {
          p.round(gold, sx * 24, 108, -8, 0.8, 9, 36, 'gold', 8)
          p.orb(0xffd24c, sx * 24, 128, -8, 3.0, 4.0, 3.0, 'light')
        }
      }
    }
  } else if (kind === 'altar') {
    altar(p)
  } else if (kind === 'mill') {
    mill(g, p)
  } else if (kind === 'blacksmith') {
    blacksmith(p)
  } else if (kind === 'scout_tower') {
    scoutTower(p)
  } else if (kind === 'cannon_tower') {
    cannonTower(p)
  } else if (kind === 'arcane_tower') {
    arcaneTower(g, p)
  } else if (kind === 'vault') {
    vault(p)
  } else if (kind === 'sanctum') {
    sanctum(p)
  } else if (kind === 'workshop') {
    workshop(p)
  } else if (kind === 'aviary') {
    aviary(p)
  } else if (kind === 'barracks') {
    if (evil) undeadCrypt(p)
    else humanBarracks(p)
  } else if (kind === 'farm') {
    farm(p)
  } else if (kind === 'tower') {
    if (evil) undeadSpire(g, p)
    else humanTower(p)
  } else if (kind === 'mine') {
    mine(p, random)
  } else if (kind === 'grove') {
    // Freshly cut stumps & stacked felled lumber logs marking harvestable timber grove
    for (const [sx, sz] of [
      [-8, 22],
      [14, 18],
    ]) {
      p.round(0x6b472d, sx, 3.5, sz, 4.4, 5.6, 8, 'bark', 9)
      p.round(0xc9a06b, sx, 7.6, sz, 4.3, 4.3, 0.5, 'wood', 9)
    }
    for (let row = 0; row < 2; row++) {
      for (let i = 0; i < 3 - row; i++) {
        p.round(0x7c502c, 4 + i * 3.8 + row * 1.9, 2.0 + row * 3.2, 26, 1.9, 1.9, 13, 'bark', 7, [0, 0.15, Math.PI / 2])
      }
    }
    p.orb(0x72746c, -16, 4, 8, 8, 5, 7, 'rock')
  }

  g.add(p.build())

  if (kind === 'grove') {
    for (let i = 0; i < 6; i++) {
      const tree = pine(i + 3)
      tree.position.set(24 * Math.sin(i * 2.4), -3, 22 * Math.cos(i * 2.4))
      tree.scale.setScalar(0.72 + random() * 0.48)
      g.add(tree)
    }
  }
  if (kind === 'keep') flags(g, 0, 134, -8, evil)
  return g
}
