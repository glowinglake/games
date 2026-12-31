import { stats, type Kind } from '../game.ts'
import { Parts } from './mesh.ts'
import type { WildSide } from '../factions/wild/rosters.ts'

const ivory = 0xffedc1,
  bark = 0x805038,
  copper = 0xf3aa53,
  silver = 0xb6dedb
const signs = [-1, 1]
function ring(count: number, fn: (x: number, z: number, a: number, i: number) => void) {
  for (let i = 0; i < count; i++) {
    const a = (i * 2 * Math.PI) / count
    fn(Math.sin(a), Math.cos(a), a, i)
  }
}

function tusks(p: Parts, x: number, y: number, z: number, h: number, s: number) {
  const b = x + s * h * 0.16
  p.rod(ivory, [x, y, z], [b, y + h * 0.56, z + 3], h * 0.08, h * 0.133, 'bone')
  p.rod(ivory, [b, y + h * 0.56, z + 3], [x - s * h * 0.04, y + h, z + 4], 0.17, h * 0.08, 'bone')
  p.round(copper, x + s * h * 0.05, y + h * 0.19, z + 1, h * 0.13, h * 0.14, h * 0.09, 'gold')
}
function moon(p: Parts, x: number, y: number, z: number, size: number) {
  // Crescent in the upper branches.
  const arc = (r: number, a: number): [number, number] => [r * Math.cos(a), r * Math.sin(a)]
  const points: [number, number][] = []
  for (let i = 0; i <= 18; i++) points.push(arc(size, Math.PI * (0.33 + (i * 1.34) / 18)))
  for (let i = 18; i >= 0; i--) {
    const [dx, dy] = arc(size * 0.87, Math.PI * (0.44 + (i * 1.12) / 18))
    points.push([dx + size * 0.34, dy])
  }
  p.poly(0xa9ffef, points, 1.4, [x, y, z], [0, 0, -0.27], 'light')
  p.orb(0x83fcee, x + size * 0.3, y, z, 1.4, 2.6, 1.4, 'light')
}
function pavilion(p: Parts, orc: boolean, x: number, z: number, r: number, y: number, h: number) {
  const trim = orc ? copper : silver
  const roof = orc ? 0xc2371b : 0x147c68
  p.round(orc ? 0x925435 : 0x54638a, x, y + h * 0.5, z, r * 0.8, r * 0.9, h, 'wood', 12)
  p.round(0x493425, x, y + h, z, r * 1.07, r * 0.87, 4, 'wood', 12)
  p.round(trim, x, y + h + 2, z, r * 1.09, r * 1.09, 1.6, 'metal', 12)
  p.round(roof, x, y + h + r * 0.32 + 2, z, r * 0.56, r * 1.1, r * 0.64, orc ? 'leather' : 'slate', 12)
  p.round(orc ? 0xe24a20 : 0x27ad89, x, y + h + r * 0.86 + 2, z, r * 0.12, r * 0.7, r * 0.61, 'cloth', 12)
  p.round(trim, x, y + h + r * 1.17 + 2, z, r * 0.13, r * 0.18, 3, 'gold')
  ring(12, (dx, dz, a, i) => {
    p.rod(
      bark,
      [x + dx * r * 0.9, y, z + dz * r * 0.9],
      [x + dx * r * 0.83, y + h, z + dz * r * 0.83],
      r * 0.052,
      r * 0.072,
      'bark',
      7,
    )
    if (i % 2 === 0) {
      p.rod(
        orc ? 0xf58137 : 0x92d6c4,
        [x + dx * r * 1.1, y + h + 2, z + dz * r * 1.1],
        [x + dx * r * 0.55, y + h + r * 0.65 + 2, z + dz * r * 0.55],
        0.72,
        1.15,
        'gold',
        6,
      )
      if (orc) {
        p.rod(
          0xfdaf58,
          [x + dx * r * 0.71, y + h + r * 0.555 + 2, z + dz * r * 0.71],
          [x + dx * r * 0.13, y + h + r * 1.17 + 2, z + dz * r * 0.13],
          0.54,
          1.1,
          'gold',
          6,
        )
        p.rod(
          ivory,
          [x + dx * r * 1.04, y + h + 1, z + dz * r * 1.04],
          [x + dx * r * 1.21, y + h + 8, z + dz * r * 1.21],
          0.07,
          1.34,
          'bone',
          6,
        )
        p.box(copper, x + dx * r * 0.96, y + h - 4, z + dz * r * 0.96, 4.5, 8, 1, 'gold', [0, a, 0])
      }
      if (!orc)
        p.orb(
          0x338f60,
          x + dx * r * 0.6,
          y + h + r * 0.57,
          z + dz * r * 0.6,
          r * 0.32,
          r * 0.14,
          r * 0.55,
          'needles',
          [-0.45, a, 0],
        )
    } else {
      p.box(
        orc ? 0xff9431 : 0x84ffde,
        x + dx * r * 0.86,
        y + h * 0.59,
        z + dz * r * 0.86,
        3,
        h * 0.39,
        2,
        'light',
        [0, a, 0],
      )
    }
  })
  p.box(0x241925, x, y + h * 0.46, z + r * 0.91, r * 0.61, h * 0.89, 3, 'wood')
  for (const s of signs) {
    p.beam(
      trim,
      [x + s * r * 0.34, y, z + r * 0.94],
      [x + s * r * 0.21, y + h * 0.85, z + r * 0.94],
      1.6,
      'metal',
    )
    p.beam(trim, [x + s * r * 0.21, y + h * 0.85, z + r * 0.94], [x, y + h + 1, z + r * 0.94], 1.6, 'metal')
  }
}
function crown(p: Parts, x: number, y: number, z: number, r: number) {
  for (let i = 0; i < 8; i++) {
    const a = i * 2.4
    const d = i === 0 ? 0 : r * (0.55 + i * 0.04)
    p.orb(
      [0x52cf99, 0x23a689, 0x87d375, 0x30b997][i % 4],
      x + Math.cos(a) * d,
      y - i * r * 0.047,
      z + Math.sin(a) * d,
      r * 0.76,
      r * 0.42,
      r * 0.72,
      'needles',
      [0, a, 0.13],
    )
  }
}

export function wildBuilding(k: Kind, side: WildSide, tier: number) {
  const p = new Parts(),
    orc = side === 'orc',
    r = stats[k][3]
  const trim = orc ? copper : silver,
    light = orc ? 0xff8022 : 0x65ffdc,
    stone = orc ? 0x925943 : 0x8e8fa9
  const hall = k === 'keep'
  const tower = k.includes('tower')
  p.round(stone, 0, 1, 0, r * 0.94, r * 1.05, 6, 'stone', 14)
  p.round(trim, 0, 4, 0, r * 0.93, r * 0.94, 1.6, 'metal', 14)
  p.round(0x6c5b57, 0, 5, 0, r * 0.9, r * 0.93, 2, 'stone', 14)
  for (let i = 0; i < 3; i++) p.box(stone, 0, 4 - i * 2, r * (0.82 + i * 0.1), r * 0.71, 3, 8, 'stone')
  if (k === 'altar' || (!orc && k === 'farm')) {
    const pool = k === 'farm'
    for (let j = 0; j < 3; j++)
      p.round(
        j === 1 ? trim : stone,
        0,
        7 + j * 3,
        0,
        r * (0.72 - 0.08 * j),
        r * (0.77 - 0.08 * j),
        3,
        'stone',
        14,
      )
    p.round(light, 0, 14, 0, r * 0.49, r * 0.49, 1, 'light', 16)
    ring(8, (x, z, a, i) => {
      const h = (pool ? 14 : 39) * (1 - z * 0.45)
      if (orc) tusks(p, x * r * 0.71, 7, z * r * 0.71, h, x >= 0 ? 1 : -1)
      else {
        p.rod(
          silver,
          [x * r * 0.76, 6, z * r * 0.76],
          [x * r * 0.53, h + 10, z * r * 0.53],
          0.15,
          3.8,
          'metal',
        )
        p.orb(i % 2 ? 0x905ce1 : 0x25b79a, x * r * 0.68, 11, z * r * 0.68, 3, 2, 8, 'needles', [0.4, a, 0])
      }
    })
    if (orc) {
      p.round(0x332326, 0, 21, 0, 14, 7, 11, 'metal', 10)
      for (let j = 0; j < 9; j++)
        p.round(
          j % 2 ? 0xff5820 : 0xffad28,
          8 * Math.cos(3 * j),
          32 + (j % 3),
          8 * Math.sin(3 * j),
          0,
          4,
          16 + 3 * (j % 4),
          'light',
          5,
          [0.1, j, 0.22],
        )
    } else if (!pool) moon(p, 0, 64, 0, 12)
    const root = p.build()
    const jewel = new Parts()
    for (const s of signs) jewel.round(light, 0, s * 5, 0, s > 0 ? 0 : 6, s > 0 ? 6 : 0, 10, 'light', 5)
    const gem = jewel.build()
    gem.name = 'relic'
    gem.position.y = pool ? 27 : 46
    root.add(gem)
    return root
  }
  if (tower) {
    const h = k === 'scout_tower' ? 42 : k === 'cannon_tower' ? 46 : 56
    p.round(stone, 0, h * 0.5, 0, 10, 17, h, orc ? 'wood' : 'stone', 9)
    for (const y of [10, h * 0.56, h - 4]) p.round(trim, 0, y, 0, 16, 16, 2, 'metal')
    ring(8, (x, z) => {
      p.rod(orc ? bark : 0x867868, [x * 20, 3, z * 20], [x * 10, h * 0.65, z * 10], 2.3, 3.6, 'bark')
      p.rod(trim, [x * 10, h * 0.65, z * 10], [x * 21, h, z * 21], 2, 2.7, 'metal')
      p.round(stone, x * 19, h + 5, z * 19, 3, 4, 8, 'stone', 6)
      if (orc) p.round(ivory, x * 19, h + 12, z * 19, 0, 2.4, 9, 'bone', 6)
    })
    p.round(stone, 0, h, 0, 22, 18, 5, 'stone', 10)
    if (k === 'cannon_tower') {
      p.round(0x393642, 0, h + 11, 8, 7, 9, 32, 'metal', 12, [1.21, 0, 0])
      p.round(trim, 0, h + 16, 21, 8, 8, 3, 'metal', 12, [1.21, 0, 0])
      p.orb(0x181526, 0, h + 17, 23, 5, 5, 1.5, 'darkStone')
    } else if (k === 'arcane_tower') {
      p.orb(light, 0, h + 16, 0, 8, 10, 8, 'light')
      for (const s of signs) p.rod(trim, [s * 12, h, 0], [s * 8, h + 31, 0], 0.3, 3, 'metal')
    } else pavilion(p, orc, 0, 0, k === 'tower' ? 16 : 11, h + 2, 11)
    return p.build()
  }
  if (hall && !orc) {
    // Buttressed trunk, two branch tiers, suspended lights and a vaulted entrance.
    p.round(0x917560, 0, 39, -4, 15, 34, 78, 'bark', 11)
    ring(10, (x, z, a, i) => {
      const h = 66 + 18 * (i % 2) + tier * 4
      p.rod(0x74543c, [x * 51, 3, z * 51], [x * 20, 35, z * 20], 6, 11, 'bark')
      p.rod(0xa2856a, [x * 20, 35, z * 20], [x * 40, h, z * 40], 5, 8, 'bark')
      p.rod(trim, [x * 23, 24, z * 23], [x * 45, h - 4, z * 45], 0.6, 2.1, 'metal')
      crown(p, x * 37, h, z * 37, 19)
      p.rod(trim, [x * 41, h, z * 41], [x * 41, h - 24, z * 41], 0.55, 0.6, 'metal')
      p.orb(light, x * 41, h - 24, z * 41, 2, 5.8, 2, 'light')
      if (i % 2) p.box(0x5d39a3, x * 38, h - 21, z * 38, 9, 29, 1, 'cloth', [0, a, 0])
    })
    crown(p, 0, 90 + tier * 6, 0, 31)
    moon(p, 0, 111 + tier * 6, 0, 14)
    ring(12, (x, z, a, i) => {
      p.rod(silver, [x * 38, 51, z * 38], [x * 52, 76, z * 52], 0.25, 2.1, 'metal')
      p.orb(i % 2 ? 0xc9a9ff : light, x * 50, 73 + 4 * Math.sin(a * 3), z * 50, 1.3, 2.6, 1.3, 'light')
    })
    pavilion(p, false, 0, 28, 18, 5, 26)
  } else {
    const radius = hall ? 36 : k === 'farm' ? 20 : k === 'barracks' ? 28 : 23
    const h = hall ? 32 + tier * 5 : k === 'aviary' ? 37 : k === 'farm' ? 13 : 23
    pavilion(p, orc, 0, hall ? -5 : 0, radius, 5, h)
    if (hall) {
      p.round(bark, 0, h + 59, -5, 1.6, 2.2, 42, 'wood')
      p.box(0xcc2f14, 12, h + 70, -5, 24, 16, 1, 'cloth')
      p.box(ivory, 12, h + 70, -4, 8, 8, 1, 'bone', [0, 0, 0.785])
      for (const s of signs) {
        pavilion(p, true, s * 36, 6, 16, 4, 23)
        tusks(p, s * 19, 3, 37, 50, s)
      }
    }
    if (!orc) {
      for (const s of signs) {
        p.rod(bark, [s * r * 0.68, 3, -6], [s * r * 0.53, h + 25, -9], 2.7, 6, 'bark')
        crown(p, s * r * 0.54, h + 27, -9, 12)
      }
      moon(p, 0, h + radius + 14, 0, 7)
    }
  }
  if (hall || k === 'barracks') {
    ring(28, (x, z, _a, i) => {
      if (z > 0.87) return
      const h = 13 + (i % 3) * 3 + tier * 2
      p.round(
        orc ? 0x803a22 : 0x627284,
        x * r * 0.88,
        h * 0.5,
        z * r * 0.88,
        2.9,
        3.9,
        h,
        orc ? 'wood' : 'stone',
        6,
      )
      p.round(trim, x * r * 0.88, h + 2, z * r * 0.88, 0.05, 3, 7, 'metal', 6)
    })
    for (const s of signs) {
      if (k === 'barracks') {
        p.rod(trim, [s * 15, 16, 31], [-s * 14, 48, 31], 2.6, 1.7, 'metal')
        p.box(ivory, -s * 12, 46, 31, 6, 16, 2, 'metal', [0, 0, s * 0.7])
      } else if (tier >= 2) pavilion(p, orc, s * 37, -23, 14, 4, tier * 21)
    }
  }
  if (k === 'blacksmith' || k === 'workshop') {
    for (const x of k === 'workshop' ? [-22, 22] : [-20]) {
      p.round(stone, x, 29, -10, 6, 10, 58, 'darkStone', 8)
      p.round(trim, x, 55, -10, 8, 8, 4, 'metal', 8)
      p.orb(0xff7723, x, 59, -10, 5, 3, 5, 'light')
    }
    p.round(0x30283c, 14, 10, 22, 9, 6, 12, 'metal')
    p.orb(0xff6723, 14, 17, 22, 8, 2, 8, 'light')
  }
  if (k === 'vault')
    for (let j = -2; j <= 2; j++)
      p.box(j % 2 ? trim : 0x752175, j * 7, 23, 24, 7, 2, 18, 'cloth', [0.33, 0, 0])
  if (k === 'sanctum' || k === 'aviary') {
    for (const s of signs)
      for (let j = 0; j < 5; j++)
        p.rod(j % 2 ? trim : ivory, [s * 5, 40, 12], [s * (29 - j * 3), 48 + j * 5, 10], 0, 2.8, 'bone')
    p.orb(light, 0, 54, 14, 4, 9, 4, 'light')
  }
  const root = p.build()
  if (k === 'mill') {
    const saw = new Parts()
    for (let j = 0; j < 10; j++) saw.box(silver, 0, 0, 0, 2, 34, 3, 'metal', [(j * Math.PI) / 10, 0, 0])
    saw.round(bark, 0, 0, 0, 14, 14, 2, 'wood', 18, [0, 0, Math.PI * 0.5])
    const wheel = saw.build()
    wheel.position.set(23, 21, 10)
    wheel.name = 'wheel'
    root.add(wheel)
  }
  return root
}
