import * as T from 'three'
import type { Kind } from '../game.ts'
import { Parts } from './mesh.ts'

const basalt = 0x514664,
  slate = 0x342b46,
  gold = 0xb38a54,
  bone = 0xdcd1b8,
  fire = 0x5effd8,
  voidlight = 0xab71ff
const sides = [-1, 1]

function skull(p: Parts, x: number, y: number, z: number, s: number) {
  p.orb(bone, x, y, z, 4 * s, 4.2 * s, 3.4 * s, 'bone')
  p.box(bone, x, y - 3.6 * s, z + s, 5 * s, 3 * s, 3.2 * s, 'bone')
  for (const k of sides) {
    p.orb(0x211a2a, x + k * 1.63 * s, y, z + 2.83 * s, 1.45 * s, 1.38 * s, 0.8 * s, 'metal')
    p.orb(fire, x + k * 1.63 * s, y, z + 3.5 * s, 0.68 * s, 0.56 * s, 0.45 * s, 'light')
    p.rod(bone, [x + k * 3 * s, y + s, z], [x + k * 5.4 * s, y + 6 * s, z - s], 0.1 * s, 1.15 * s, 'bone', 6)
  }
  for (let i = -1; i <= 1; i++) p.box(slate, x + i * s, y - 4.4 * s, z + 2.64 * s, 0.3 * s, 1.6 * s, 0.25 * s)
}

function spire(p: Parts, x: number, z: number, h: number, r: number) {
  p.round(basalt, x, h * 0.5, z, r * 0.76, r, h, 'darkStone', 8)
  for (const y of [h * 0.2, h * 0.92, h]) p.round(gold, x, y, z, r * 0.92, r * 0.98, 1.5, 'metal', 8)
  p.round(0xc0afef, x, h + r * 1.22, z, 0.25, r * 1.16, r * 2.55, 'slate', 8)
  p.orb(fire, x, h + r * 2.56, z, 1.3, 2.5, 1.3, 'light')
  for (let j = 0; j < 6; j++) {
    const a = (j * Math.PI) / 3
    p.box(
      fire,
      x + Math.sin(a) * r * 0.83,
      h * 0.7,
      z + Math.cos(a) * r * 0.83,
      1.8,
      h * 0.25,
      0.9,
      'light',
      [0, a, 0],
    )
  }
}
function brazier(p: Parts, x: number, z: number, h: number) {
  p.round(slate, x, h / 2, z, 2.1, 3.4, h, 'metal', 6)
  p.round(gold, x, h, z, 5, 2.4, 4, 'gold', 8)
  p.orb(fire, x, h + 4, z, 3.5, 6, 3.5, 'light')
}

export function courtBuilding(g: T.Group, p: Parts, k: Kind, tier: number) {
  if (k === 'keep') {
    for (const s of sides) {
      p.box(gold, s * 20, 39, 38, 8, 1.5, 1.5, 'gold')
      for (let i = 0; i < 3; i++) p.box(fire, s * (9 + i * 6), 60, -8 + 24.5, 2.5, 16 - i * 2, 1, 'light')
      if (tier > 1) spire(p, s * 49, 1, 85, 9)
      if (tier > 2) spire(p, s * 30, -32, 108, 13)
    }
    if (tier > 2) skull(p, 0, 87, 21, 2.7)
    return
  }
  const narrow = k.includes('tower')
  const r = narrow ? 24 : k === 'farm' ? 28 : 37
  for (let i = 0; i < 3; i++)
    p.round(i === 1 ? slate : basalt, 0, 1.5 + i * 3, 0, r - i * 2 - 1, r - i * 2 + 1, 3, 'darkStone', 8)
  p.round(fire, 0, 6, 0, r - 3, r - 2, 0.82, 'light', 8)
  if (k === 'farm') {
    for (const x of [-16, 0, 16])
      for (const z of [-10, 8]) {
        const h = x ? 10 : 16
        p.box(0x93879a, x, h / 2 + 9, z, 8, h, 4, 'darkStone', [0, 0, 0.01 * x])
        p.round(0xb5adb4, x, h + 9, z, 4, 4, 4, 'stone', 8, [Math.PI / 2, 0, 0])
        p.box(fire, x, h / 2 + 11, z + 2.1, 1, 6, 0.5, 'light')
        p.box(fire, x, h / 2 + 12, z + 2.1, 4, 1, 0.5, 'light')
      }
    for (const s of sides) {
      brazier(p, 16 * s, 17, 13)
      spire(p, s * 10, -18, 26, 4)
    }
  } else if (k === 'altar') {
    p.round(gold, 0, 15, 0, 18, 12, 12, 'gold', 10)
    p.round(fire, 0, 21, 0, 16, 16, 1.5, 'light', 12)
    for (const s of sides) {
      spire(p, s * 22, -14, 43, 7)
      for (const z of [-1, 1]) p.rod(bone, [s * 21, 10, z * 13], [s * 12, 42, z * 8], 0.25, 3, 'bone', 6)
      brazier(p, s * 19, 18, 18)
    }
    const relic = new Parts()
    skull(relic, 0, 0, 0, 2.5)
    const mesh = relic.build()
    mesh.name = 'relic'
    mesh.position.y = 45
    g.add(mesh)
  } else if (narrow) {
    if (k === 'scout_tower') spire(p, 0, 0, 36, 11)
    else {
      p.round(basalt, 0, 24, 0, 12, 16, 34, 'darkStone', 8)
      p.round(gold, 0, 42, 0, 17, 12, 5, 'metal', 8)
      for (const s of sides) p.rod(bone, [s * 14, 20, 3], [s * 10, 56, 3], 0.25, 2.5, 'bone')
      if (k === 'arcane_tower') {
        p.orb(voidlight, 0, 56, 0, 10, 9, 9, 'light')
        p.orb(0x211223, 0, 56, 8, 2, 7, 2, 'metal')
        for (const s of sides) p.rod(bone, [s * 11, 47, 0], [s * 15, 71, 0], 0.15, 3.1, 'bone')
      } else {
        p.rod(gold, [0, 47, -7], [0, 59, 18], 7, 9, 'metal', 10)
        p.rod(slate, [0, 59, 18], [0, 60, 20], 6, 6, 'metal', 10)
        skull(p, 0, 35, 14, 1.6)
      }
    }
  } else {
    const cathedral = k === 'sanctum'
    const h = cathedral ? 49 : k === 'vault' ? 23 : 29
    p.box(basalt, 0, 9 + h / 2, -2, 45, h, 39, 'darkStone')
    p.box(gold, 0, h + 9, -2, 48, 2, 43, 'gold')
    p.taperBox(
      k === 'vault' ? 0x933765 : 0x8977ae,
      0,
      h + 18,
      -2,
      53,
      19,
      48,
      0.82,
      0.06,
      k === 'vault' ? 'cloth' : 'slate',
    )
    for (const s of sides) {
      spire(p, s * 20, -16, cathedral ? 65 : 34, 7)
      p.taperBox(0x332943, s * 20, 19, 17, 8, 25, 10, 0.72, 0.5, 'darkStone')
      p.rod(bone, [s * 18, 10, 21], [s * 15, h + 13, 18], 0.3, 2.5, 'bone', 6)
      p.box(voidlight, s * 12, h / 2 + 9, 18, 2, h * 0.6, 1, 'light')
    }
    p.box(slate, 0, 18, 18, 16, 21, 2, 'metal')
    p.box(k === 'blacksmith' ? 0xff983f : fire, 0, 17, 19, 10, 16, 1.2, 'light')
    skull(p, 0, 30, 20, 1.18)
    if (k === 'mill') {
      // Face the sails towards the approach road so the turning wheel reads at a distance.
      const blades = new Parts()
      for (let i = 0; i < 4; i++) {
        const a = (i * Math.PI) / 2
        blades.box(0xac7891, -15 * Math.sin(a), 15 * Math.cos(a), 0, 7, 20, 1.4, 'cloth', [0, 0, a])
        blades.rod(bone, [0, 0, 1], [-26 * Math.sin(a), 26 * Math.cos(a), 1], 0.65, 1, 'bone', 5)
      }
      blades.orb(gold, 0, 0, 1, 5, 5, 3, 'gold')
      const wheel = blades.build()
      wheel.name = 'courtWheel'
      wheel.position.set(0, 47, 24)
      g.add(wheel)
      for (let i = 0; i < 3; i++)
        p.round(0x98705d, -25, 10 + i * 4, -1, 2.6, 2.6, 28, 'wood', 8, [Math.PI / 2, 0, 0])
    } else if (k === 'blacksmith') {
      for (const s of sides) {
        p.round(slate, s * 14, 49, -9, 6, 8, 53, 'metal', 8)
        p.round(gold, s * 14, 75, -9, 8, 7, 4, 'gold', 8)
        p.orb(0xff7726, s * 14, 79, -9, 5, 10, 5, 'light')
        p.rod(bone, [s * 21, 13, 26], [s * 23, 39, 22], 0.2, 3.7, 'bone')
      }
      for (let i = -2; i <= 2; i++) p.box(0xff6c27, i * 4, 23, 23, 2, 21 - i * i * 2, 4, 'light')
    } else if (k === 'workshop') {
      // A ribcage over the assembly hall, with a glowing central spine.
      for (let i = -2; i <= 2; i++) {
        const z = i * 9
        const top = 62 - 3 * Math.abs(i)
        for (const side of sides) {
          p.rod(bone, [0, top, z], [side * 27, top - 16, z], 2.8, 4, 'bone', 7)
          p.rod(bone, [side * 27, top - 16, z], [side * 31, 11, z], 0.65, 3, 'bone', 7)
        }
        p.orb(fire, 0, top, z, 2.5, 3.5, 3, 'light')
      }
      skull(p, 0, 47, 22, 2.5)
    } else if (k === 'sanctum') {
      spire(p, 0, -4, 75, 12)
      p.orb(voidlight, 0, 46, 18, 8, 8, 2, 'light')
      for (let i = 0; i < 8; i++) p.box(gold, 0, 46, 20, 1, 16, 1, 'metal', [0, 0, i * 0.39])
    } else if (k === 'aviary') {
      p.round(slate, 0, 51, -2, 15, 19, 19, 'darkStone', 10)
      skull(p, 0, 63, 10, 3.7)
      for (const s of sides) {
        p.poly(
          0x963c84,
          [
            [0, 0],
            [19 * s, 32],
            [28 * s, 42],
            [25 * s, 1],
            [17 * s, 10],
            [10 * s, -3],
          ],
          2,
          [s * 11, 49, 7],
          [0, 0, 0],
          'cloth',
        )
        p.rod(bone, [s * 36, 50, 7], [s * 39, 91, 7], 0.25, 1.6, 'bone')
        p.rod(bone, [s * 11, 49, 7], [s * 39, 91, 7], 0.5, 3, 'bone')
      }
    } else for (const s of sides) brazier(p, 16 * s, 22, 15)
  }
}

// Non-humanoid creatures share animated wing and leg pivots with the standard rigs.
export function courtBeast(k: Kind) {
  const g = new T.Group(),
    p = new Parts()
  if (k === 'tank') {
    p.orb(slate, 0, 12, -2, 12, 10, 16, 'metal')
    for (let j = -2; j <= 2; j++)
      p.round(j % 2 ? basalt : bone, 0, 13, j * 5, 11 - Math.abs(j), 11 - Math.abs(j), 3, 'bone', 10, [
        Math.PI / 2,
        0,
        0,
      ])
    skull(p, 0, 13, 14, 1.6)
    for (const s of sides)
      for (let i = -1; i <= 1; i++) {
        const part = new Parts()
        part.rod(bone, [0, 0, 0], [s * 8, 3, i * 3], 1.5, 2.4, 'bone')
        part.rod(bone, [s * 8, 3, i * 3], [s * 12, -10, i * 4], 0.1, 1.7, 'bone')
        const leg = part.build()
        leg.name = (i === 0 ? 'b' : 'f') + s
        leg.position.set(s * 6, 10, i * 7)
        g.add(leg)
      }
  } else if (k === 'mortar') {
    p.box(basalt, 0, 7, 0, 17, 8, 20, 'metal')
    p.rod(gold, [0, 8, -5], [0, 24, 7], 8, 6, 'metal', 12)
    p.orb(fire, 0, 24, 7, 6, 5, 6, 'light')
    skull(p, 0, 14, 8, 1.2)
    for (const s of sides)
      for (const z of [-6, 6]) p.round(bone, 10 * s, 6, z, 6, 6, 3, 'bone', 9, [0, 0, Math.PI / 2])
  } else if (k === 'elemental') {
    p.round(0x278985, 0, 12, 0, 6, 0.3, 20, 'cloth')
    skull(p, 0, 22, 0, 1.15)
    for (const s of sides) p.rod(fire, [5 * s, 20, 0], [8 * s, 8, 3], 0.1, 1.5, 'light')
  } else {
    const drake = k === 'gryphon',
      bat = k === 'copter'
    const body = drake ? bone : bat ? 0x65425c : 0x31204b
    p.orb(slate, 0, 9, 0, 6, 5, 11, 'metal')
    for (let i = -2; i <= 2; i++) p.round(body, 0, 9, i * 3, 5.8, 5.8, 1.4, 'bone', 8, [Math.PI / 2, 0, 0])
    p.rod(body, [0, 10, 6], [0, 17, 13], 2.4, 3.7, 'bone')
    skull(p, 0, 18, 14, 1)
    p.rod(body, [0, 10, -7], [0, 3, -26], 0.1, 3.5, 'bone')
    for (const s of sides) {
      const wing = new Parts()
      wing.poly(
        bat ? 0x84355f : 0x614180,
        [
          [0, 0],
          [s * 12, 8],
          [s * 27, 11],
          [s * 20, -3],
          [s * 19, -9],
          [s * 14, -5],
          [s * 9, -12],
          [s * 6, -8],
          [0, -8],
        ],
        0.7,
        [0, 0, 0],
        [Math.PI / 2, 0, 0],
        'cloth',
      )
      for (const [x, z] of [
        [27, 11],
        [19, -9],
        [9, -12],
      ])
        wing.rod(body, [0, 1, 0], [s * x, 1, z], 0.23, 1.55, 'bone')
      const w = wing.build()
      w.name = 'wing' + s
      w.position.set(s * 4, 12, 0)
      g.add(w)
    }
    if (!drake) g.scale.setScalar(bat ? 0.66 : 0.85)
  }
  g.add(p.build())
  return g
}
