import { Parts } from './mesh.ts'
import type { Kind } from '../game.ts'
import type { WildSide } from '../factions/wild/rosters.ts'
const signs = [-1, 1]
export function wildBeast(k: Kind, side: WildSide) {
  const orc = side === 'orc',
    p = new Parts()
  const flying = ['gryphon', 'dragonhawk', 'copter'].includes(k)
  const titan = k === 'phoenix',
    tank = k === 'tank',
    rider = k === 'knight',
    wolf = k === 'elemental'
  const fur = orc
    ? titan
      ? 0x39292a
      : wolf
        ? 0xec5717
        : 0x794536
    : titan
      ? 0xe4f4fd
      : tank
        ? 0x795440
        : wolf
          ? 0x8344c2
          : 0x403663
  const trim = orc ? 0xd18a4b : 0xbadad2,
    glow = orc ? 0xff7124 : 0x74ffde,
    cloth = orc ? 0xc22e1d : 0x1f937a
  const mat = tank || (titan && orc) ? 'rock' : 'leather'
  if (flying) {
    const c = k === 'copter',
      dragon = k === 'gryphon'
    const wing = dragon
      ? orc
        ? 0xb64921
        : 0x00816d
      : c
        ? orc
          ? 0x973c22
          : 0xbdbbec
        : orc
          ? 0x493b33
          : 0x965be9
    p.orb(wing, 0, 1, 0, 5, 5, 11, 'leather')
    for (let j = 0; j < 6; j++)
      p.orb(wing, 0, 3 + j * 0.65, -7 - j * 3, 3 - j * 0.36, 3 - j * 0.38, 4, 'leather')
    p.orb(fur, 0, 5, 10, c ? 5 : 4, 4, 5, 'leather')
    p.rod(trim, [0, 5, 13], [0, 3, 19], 0.1, 2.2, 'bone')
    for (const s of signs) {
      p.orb(glow, s * 2.6, 6, 13, 1, 1, 1, 'light')
      p.rod(trim, [s * 2, 7, 10], [s * 5, dragon ? 16 : 11, 6], 0, 1.5, 'bone')
      p.rod(trim, [s * 2, -1, 4], [s * 3, -6, 8], 0.25, 1.1, 'bone')
    }
    const root = p.build()
    for (const s of signs) {
      const wings = new Parts()
      wings.rod(trim, [0, 0, 1], [s * 22, 7, 6], 0.7, 1.6, 'metal')
      for (let i = 0; i < 9; i++) {
        const x = 4 + i * 2.1,
          z = -11 + i * 1.95
        wings.rod(
          i % 2 ? wing : cloth,
          [s * x, x * 0.3, 1],
          [s * (x + 5 + i * 0.75), 3, z - 8],
          0.1,
          3.3,
          'cloth',
          6,
        )
      }
      const part = wings.build()
      part.name = 'wing' + s
      part.position.set(s * 2, 2, 0)
      root.add(part)
    }
    root.scale.setScalar(c ? 0.73 : dragon ? 1.18 : 1)
    return root
  }
  const y = tank ? 13 : 12
  p.orb(fur, 0, y, 0, tank ? 10 : 7, tank ? 9 : 7, 14, mat)
  p.orb(fur, 0, y + 5, 11, 6, 6, 6, mat)
  p.orb(fur, 0, y + 3, 16, 4, 3, 5, mat)
  p.orb(0x211c29, 0, y + 4, 20, 2, 1.5, 1.2, 'leather')
  p.rod(fur, [0, y + 1, -10], [1, y + 6, -23], 1, 2.6, 'leather')
  for (const s of signs) {
    p.orb(glow, s * 3.6, y + 6, 15.8, 1.3, 0.8, 1, 'light')
    p.rod(fur, [s * 3, y + 8, 10], [s * 6, y + 14, 8], 0, 2, mat)
    p.rod(0xffffcc, [s * 2, y + 3, 18], [s * 2, y - 0.2, 18], 0.1, 0.75, 'bone')
    p.orb(trim, s * 5, y + 2, 6, 3.6, 5.3, 5, 'metal')
    p.orb(cloth, s * 7, y + 3, 6, 2, 3.7, 4, 'cloth')
    if (titan && !orc)
      for (let i = 0; i < 4; i++) {
        p.rod(
          0xfff1b9,
          [s * (3 + 2 * i), 20 + i * 3, 10 - i * 2],
          [s * (5 + 2 * i), 23 + i * 3, 8 - i * 2],
          0.75,
          1.2,
          'bone',
        )
        p.rod(
          glow,
          [s * (4 + 2 * i), 21 + i * 3, 9 - i * 2],
          [s * (6 + 2 * i), 26 + i * 3, 10 - i * 2],
          0,
          0.67,
          'light',
        )
      }
    if ((titan && orc) || (tank && !orc)) {
      for (let i = 0; i < 4; i++) {
        p.rod(fur, [s * 4, 15, i * 5 - 8], [s * 10, 27 - i, i * 5 - 12], 1, 4, 'rock')
        p.orb(glow, s * 6, 20, i * 5 - 10, 2, 2, 1, 'light')
      }
    }
  }
  if (tank && orc) p.rod(0xffe6bb, [0, 16, 16], [0, 26, 26], 0, 3, 'bone')
  if (rider) {
    p.round(cloth, 0, 23, 0, 5.6, 4, 11, 'cloth', 9)
    p.orb(orc ? 0x7b973f : 0xb8a0ee, 0, 30, 0, 3.5, 4, 3.5, 'skin')
    p.orb(trim, 0, 32, -0.6, 4, 2.4, 4, 'metal')
    for (const s of signs) {
      p.rod(0x453128, [s * 4, 20, 0], [s * 8, 11, 3], 1.7, 2, 'leather')
      p.rod(trim, [s * 4, 26, 0], [s * 6, 21, 7], 1.2, 2, 'metal')
    }
    p.rod(0x653f27, [6, 11, 0], [6, 36, 16], 0.65, 0.8, 'wood')
    p.rod(trim, [6, 36, 16], [6, 42, 20], 0, 2, 'metal')
  }
  const root = p.build()
  for (const x of signs)
    for (const z of signs) {
      const leg = new Parts()
      leg.rod(fur, [0, 0, 0], [0, -10, z], 1.35, tank ? 3.9 : 2.7, mat)
      leg.orb(trim, 0, -10, z + 1, 2.1, 1.6, 3, 'metal')
      const part = leg.build()
      part.name = (z === 1 ? 'f' : 'b') + (x === 1 ? '1' : '0')
      part.position.set(x * (tank ? 6 : 4), 11, z * 8)
      root.add(part)
    }
  root.scale.setScalar(titan ? 1.43 : tank ? 1.23 : wolf ? 0.89 : 1)
  return root
}
