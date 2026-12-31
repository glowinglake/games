import type { Faction } from '../factions/types.ts'
import * as T from 'three'
import { Parts } from './mesh.ts'
import type { Kind } from '../game.ts'

import { fighter } from './fighter.ts'
export function ballista(undead = false, faction: Faction = 'human') {
  const root = new T.Group()
  const p = new Parts()
  const wood = faction === 'nightelf' ? 0x28776a : faction === 'orc' ? 0x742d12 : undead ? 0x453155 : 0x7c5330
  const darkWood = 0x52351e
  const steel =
    faction === 'nightelf' ? 0xb8eacc : faction === 'orc' ? 0xbb7544 : undead ? 0xe5d5bc : 0x8d99a8
  const gold = 0xc99c42

  // Heavy iron-strapped oak chassis & axles
  p.box(wood, 0, 9.5, 0, 14, 6, 30, 'wood')
  for (const z of [-10, 10]) {
    p.box(steel, 0, 9.5, z, 16.5, 6.8, 3.2, 'metal')
    p.round(darkWood, 0, 6.5, z, 1.5, 1.5, 22, 'wood', 8, [0, 0, Math.PI / 2])
  }
  // Braced A-frame turntable & iron ring
  p.round(steel, 0, 13.5, 0, 7.5, 9.2, 3.2, 'metal', 10)
  p.box(darkWood, 0, 16.2, 0, 7.0, 3.8, 34, 'wood')
  // Grooved firing rail side guards
  for (const s of [-1, 1]) {
    p.box(steel, s * 2.4, 18.8, 2, 1.1, 1.6, 30, 'metal')
    // Heraldic side skirts
    if (faction === 'nightelf') p.rod(0x67ffce, [s * 5, 18, 9], [s * 9, 24, 15], 0.2, 1.2, 'light')
    if (undead || faction === 'orc') p.rod(steel, [s * 6, 20, 13], [s * 10, 28, 18], 0.1, 1.8, 'bone')
    p.box(
      faction === 'nightelf' ? 0x376e9e : undead ? 0x6e4592 : 0x9a1e1e,
      s * 7.4,
      10.5,
      0,
      0.9,
      6.2,
      12,
      'cloth',
    )
    p.box(gold, s * 7.85, 10.5, 0, 0.35, 2.2, 2.2, 'gold', [Math.PI / 4, 0, 0])
    // Twin vertical torsion rope coils
    p.round(0xa68959, s * 6.5, 18.0, 10.5, 2.6, 2.6, 7.5, 'cloth', 10)
    p.round(steel, s * 6.5, 22.0, 10.5, 3.0, 3.0, 1.2, 'metal', 10)
    p.round(steel, s * 6.5, 14.0, 10.5, 3.0, 3.0, 1.2, 'metal', 10)
  }
  // Rear winch drum with wooden crank handles
  p.round(darkWood, 0, 17.5, -14.5, 2.0, 2.0, 13, 'wood', 8, [0, 0, Math.PI / 2])
  for (const s of [-1, 1]) {
    p.rod(steel, [s * 7.0, 17.5, -14.5], [s * 7.0, 21.5, -14.5], 0.55, 0.55, 'metal', 6)
    p.rod(wood, [s * 7.0, 21.5, -14.5], [s * 9.5, 21.5, -14.5], 0.65, 0.65, 'wood', 6)
  }
  root.add(p.build())

  // Articulated composite bow arms (flex on shot)
  for (const s of [-1, 1]) {
    const bp = new Parts()
    bp.rod(wood, [0, 0, 0], [s * 12.5, 0, -4.5], 1.1, 1.65, 'wood', 7)
    bp.rod(steel, [s * 12.5, 0, -4.5], [s * 16.5, 0, -8.5], 0.55, 1.0, 'metal', 6)
    bp.rod(0xd8d2c3, [s * 16.2, 0, -8.4], [0, 0, -21], 0.25, 0.25, 'cloth', 5)
    const arm = bp.build()
    arm.name = 'bow' + s
    arm.position.set(s * 6.5, 18.2, 10.5)
    root.add(arm)
  }

  // Sliding heavy iron-tipped siege bolt
  const boltP = new Parts()
  boltP.rod(0xc29552, [0, 0, -14], [0, 0, 15], 0.72, 0.72, 'wood', 7)
  boltP.round(steel, 0, 0, 17.6, 0.12, 2.2, 6.4, 'metal', 4, [Math.PI / 2, 0, 0])
  for (const s of [-1, 1]) boltP.box(0x9a1e1e, s * 1.4, 0, -12, 2.2, 0.3, 4.2, 'cloth')
  const bolt = boltP.build()
  bolt.name = 'bolt'
  bolt.position.set(0, 19.6, 2)
  root.add(bolt)

  // 4 detailed iron-rimmed spoked wheels
  for (const x of [-9.4, 9.4]) {
    for (const z of [-10, 10]) {
      const w = new Parts()
      w.round(steel, 0, 0, 0, 6.5, 6.5, 2.8, 'metal', 14, [0, 0, Math.PI / 2])
      w.round(wood, 0, 0, 0, 5.5, 5.5, 3.2, 'wood', 14, [0, 0, Math.PI / 2])
      for (let i = 0; i < 4; i++) {
        w.box(darkWood, 0, 0, 0, 3.6, 1.0, 10.6, 'wood', [(i * Math.PI) / 4, 0, 0])
      }
      w.round(steel, 0, 0, 0, 2.0, 2.0, 4.8, 'metal', 8, [0, 0, Math.PI / 2])
      const wheel = w.build()
      wheel.name = 'wheel'
      wheel.position.set(x, 6.5, z)
      root.add(wheel)
    }
  }
  return root
}

// === EXTENDED WARCRAFT III HUMAN ALLIANCE 3D UNITS ===

function wingedMount(
  bodyCol: number,
  wingCol: number,
  riderArmor: number,
  riderCloth: number,
  isDragonhawk: boolean,
) {
  const root = new T.Group()
  const p = new Parts()
  // Muscular aerial mount torso & arched neck
  p.orb(bodyCol, 0, 10, 0, 6.2, 5.2, 11.5, 'leather')
  p.rod(bodyCol, [0, 11, 7], [0, 16, 13.5], 3.2, 4.4, 'leather', 8)
  p.orb(isDragonhawk ? 0xc23c26 : 0xe3d6bd, 0, 17, 15.5, 3.0, 2.8, 3.8, 'cloth')
  // Beak
  p.round(0xd99e32, 0, 16.5, 19.6, 0.2, 1.8, 4.2, 'gold', 5, [Math.PI / 2, 0, 0])
  // Sweeping tail feathers
  p.taperBox(wingCol, 0, 9, -15, 5.2, 1.4, 11, 0.5, 1.0, 'cloth', [-0.25, 0, 0])
  // Mounted rider torso + helm + weapon
  p.taperBox(riderArmor, 0, 18.5, 0.5, 6.8, 7.6, 4.6, 1.15, 1.0, 'metal')
  p.box(riderCloth, 0, 18.5, 3.0, 3.2, 5.5, 0.6, 'cloth')
  p.orb(0xdca178, 0, 24.5, 0.8, 2.3, 2.5, 2.3, 'skin')
  p.orb(riderArmor, 0, 26.2, 0.6, 2.7, 2.0, 2.8, 'metal')
  if (isDragonhawk) {
    // Elven double-glaive / lance
    p.rod(0x8c5a2d, [-4.8, 17, -6], [-4.8, 19, 17], 0.55, 0.55, 'wood', 6)
    p.round(0xd9e4f0, -4.8, 19.5, 19.5, 0.1, 1.4, 5.2, 'metal', 4, [Math.PI / 2, 0, 0])
  } else {
    // Dwarf storm hammer
    p.rod(0x6e4728, [-4.8, 17, -2], [-4.8, 22, 8], 0.6, 0.6, 'wood', 6)
    p.box(0x8ee2ff, -4.8, 23, 9.2, 2.8, 4.2, 2.8, 'light')
  }
  root.add(p.build())
  // Articulated flapping wings
  for (const s of [-1, 1]) {
    const wp = new Parts()
    wp.taperBox(bodyCol, s * 6.5, 0.5, -1, 12, 1.6, 6.2, 0.85, 0.7, 'cloth', [0, -s * 0.18, 0])
    wp.taperBox(wingCol, s * 16.5, 0.8, -2.5, 11.5, 1.2, 8.2, 0.55, 0.85, 'cloth', [0, -s * 0.28, 0])
    const wing = wp.build()
    wing.name = 'wing' + s
    wing.position.set(s * 4.5, 13.0, 2.0)
    root.add(wing)
  }
  return root
}

export function specialUnit(kind: Kind, heroClass?: string, undead = false) {
  if (kind === 'gryphon') return wingedMount(0x7c5432, 0xded4bf, 0x456080, 0x26548a, false)
  if (kind === 'dragonhawk') return wingedMount(0x8c231c, 0xd46b2a, 0xc7a246, 0x8f1d1d, true)
  if (kind === 'phoenix') return wingedMount(0xd9611a, 0xffd23f, 0xff8c22, 0xffe26b, true)

  if (kind === 'copter') {
    const root = new T.Group()
    const p = new Parts()
    p.taperBox(0x6e4728, 0, 8, 0, 9, 6.5, 18, 0.75, 0.9, 'wood')
    p.box(0x8c9aa8, 0, 9.5, 10, 6.5, 5.5, 4.5, 'metal')
    p.box(0x9e1e1e, 0, 10, -10.5, 1.5, 7.2, 6.5, 'cloth')
    // Pilot dwarven head & goggles
    p.orb(0xdca178, 0, 14, -1, 2.8, 2.6, 2.8, 'skin')
    p.box(0xc9a042, 0, 14.5, 1.5, 4.2, 1.2, 1.2, 'gold')
    // Side wing stubs & landing skids
    for (const s of [-1, 1]) {
      p.box(0x7c5330, s * 8.5, 8.5, 1, 9, 1.2, 4.8, 'wood')
      p.rod(0x3a3f4a, [s * 5.2, 4.5, -7], [s * 5.2, 4.5, 8], 0.7, 0.7, 'metal', 6)
    }
    root.add(p.build())
    // Spinning overhead rotor
    const rp = new Parts()
    rp.round(0xc99c42, 0, 1.2, 0, 1.5, 1.8, 3.0, 'gold', 8)
    rp.box(0x52351e, 0, 2.8, 0, 29, 0.7, 2.4, 'wood')
    rp.box(0x52351e, 0, 2.8, 0, 2.4, 0.7, 29, 'wood')
    const rotor = rp.build()
    rotor.name = 'rotor'
    rotor.position.set(0, 14.5, 1)
    root.add(rotor)
    return root
  }

  if (kind === 'tank') {
    const root = new T.Group()
    const p = new Parts()
    // Heavy sloped steel siege engine hull
    p.box(0x4b5260, 0, 8, 0, 19, 10, 28, 'metal')
    p.taperBox(0x636b78, 0, 15.5, -1, 16, 6.5, 21, 0.78, 0.72, 'metal')
    p.box(0x9b1e1e, 0, 13, 0, 20.2, 2.6, 12, 'cloth')
    // Front iron plow ram
    p.taperBox(0x3a3f4a, 0, 5.5, 16, 20, 6.5, 5.5, 0.85, 0.35, 'metal')
    // Twin smokestacks
    for (const s of [-1, 1]) {
      p.round(0x2e323c, s * 6.5, 22, -8, 1.6, 2.0, 9.5, 'metal', 8)
      p.orb(0xffaa33, s * 6.5, 27, -8, 1.3, 1.5, 1.3, 'light')
    }
    root.add(p.build())
    for (const sx of [-10.5, 10.5])
      for (const sz of [-9, 0, 9]) {
        const wp = new Parts()
        wp.round(0x32353d, 0, 0, 0, 4.8, 4.8, 3.0, 'metal', 10, [0, 0, Math.PI / 2])
        const w = wp.build()
        w.name = 'wheel'
        w.position.set(sx, 4.8, sz)
        root.add(w)
      }
    return root
  }

  if (kind === 'mortar') {
    const root = new T.Group()
    const p = new Parts()
    // Brass wheeled mortar tube + crewman
    p.box(0x6e4728, 0, 6.5, 2, 11, 4.2, 17, 'wood')
    p.round(0xd4a442, 0, 11.5, 3, 2.6, 3.4, 11, 'gold', 10, [0.55, 0, 0])
    p.round(0x2a241f, 0, 16.0, 6.2, 2.0, 2.0, 1.4, 'metal', 8, [0.55, 0, 0])
    // Gunner behind mortar
    p.taperBox(0x9b1e1e, -4.5, 12, -8, 6.4, 8.2, 4.5, 1.1, 1.0, 'cloth')
    p.orb(0xdca178, -4.5, 18.2, -8, 2.4, 2.6, 2.4, 'skin')
    p.orb(0x6b4728, -4.5, 19.6, -8, 2.8, 1.6, 2.8, 'leather')
    root.add(p.build())
    for (const sx of [-6.8, 6.8]) {
      const wp = new Parts()
      wp.round(0x473322, 0, 0, 0, 5.2, 5.2, 2.4, 'wood', 10, [0, 0, Math.PI / 2])
      const w = wp.build()
      w.name = 'wheel'
      w.position.set(sx, 5.2, 2)
      root.add(w)
    }
    return root
  }

  if (kind === 'knight' || (kind === 'hero' && heroClass === 'archmage')) {
    const isArch = kind === 'hero'
    const root = new T.Group()
    const p = new Parts()
    // Armored warhorse
    const horseCol = undead ? 0xb0a998 : isArch ? 0xe6e1d4 : 0x5c402c
    const barding = undead ? 0x462856 : isArch ? 0x26548a : 0x9b1e1e
    p.orb(horseCol, 0, 12.5, 0, 5.8, 5.2, 12.8, 'leather')
    p.box(barding, 0, 12.8, 0, 11.8, 6.5, 15, 'cloth')
    p.rod(horseCol, [0, 14, 8], [0, 21.5, 13.5], 2.7, 3.8, 'leather', 8)
    p.orb(horseCol, 0, 22.8, 15.8, 2.5, 2.6, 4.4, 'leather')
    p.taperBox(0xc9a042, 0, 23.6, 17.5, 2.6, 3.0, 2.8, 0.7, 0.7, 'gold')
    if (undead)
      for (const s of [-1, 1]) {
        p.rod(0xeee1c4, [s * 2, 30, -1], [s * 6, 36, -2], 0.1, 1.2, 'bone')
        p.orb(0x75fafa, s * 2.3, 23, 17, 0.7, 0.7, 0.7, 'light')
      }
    // Rider
    p.taperBox(
      isArch ? 0x26548a : 0x9eaaba,
      0,
      22.5,
      -1,
      7.2,
      8.6,
      4.8,
      1.15,
      1.0,
      isArch ? 'cloth' : 'metal',
    )
    p.orb(isArch ? 0xdca178 : 0x9eaaba, 0, 29.2, -1, 2.5, 2.8, 2.5, isArch ? 'skin' : 'metal')
    if (isArch) {
      // Wizard beard + pointed cap + arcane staff
      p.orb(0xebe6dc, 0, 27.6, 1.1, 2.0, 2.4, 1.2, 'cloth')
      p.round(0x26548a, 0, 33.2, -1, 0.25, 3.8, 6.2, 'cloth', 8)
      p.rod(0x6e4728, [-5.2, 20, -4], [-5.2, 27, 13], 0.65, 0.65, 'wood', 6)
      p.orb(0x6ee4ff, -5.2, 28.5, 14.5, 1.8, 2.3, 1.8, 'light')
    } else {
      // Knight crest + jousting lance + heater shield
      p.taperBox(barding, 0, 32.5, -1.6, 1.2, 3.2, 4.5, 0.6, 0.8, 'cloth')
      p.rod(0xd8e0eb, [-5.2, 20, -6], [-5.2, 22, 22], 0.3, 1.2, 'metal', 7)
      p.box(barding, 5.2, 21.5, 2, 1.2, 9.5, 7.2, 'cloth')
    }
    root.add(p.build())
    for (const sx of [-3.4, 3.4])
      for (const sz of [-8, 8]) {
        const lp = new Parts()
        lp.round(horseCol, 0, -5, 0, 1.6, 1.2, 10, 'leather', 6)
        const leg = lp.build()
        leg.name = (sz > 0 ? 'f' : 'b') + (sx > 0 ? '1' : '-1')
        leg.position.set(sx, 10, sz)
        root.add(leg)
      }
    return root
  }

  if (kind === 'elemental') {
    const root = new T.Group()
    const p = new Parts()
    p.round(0x2fa8d8, 0, 12, 0, 8.5, 11.5, 20, 'light', 10)
    p.orb(0x6de6ff, 0, 24, 0, 7.2, 6.2, 6.8, 'light')
    for (const s of [-1, 1]) {
      p.orb(0x4fc8f0, s * 9.5, 20, 3, 3.6, 6.5, 3.8, 'light')
    }
    root.add(p.build())
    return root
  }

  // Fallback detailed caster / infantry variants using fighter()
  if (kind === 'priest' || kind === 'sorceress' || kind === 'breaker' || kind === 'militia') {
    const team = 0
    const mapped =
      kind === 'priest' || kind === 'sorceress' ? fighter('archer', team, 0) : fighter('guard', team, 0)
    // Distinct tint overlay via scale/emissive accessories
    const acc = new Parts()
    if (kind === 'priest') {
      acc.round(0xfff0a6, 0, 31, 0, 3.8, 3.8, 1.0, 'gold', 10)
      acc.orb(0xfff2a6, -5.5, 24, 9.5, 1.8, 2.4, 1.8, 'light')
    } else if (kind === 'sorceress') {
      acc.orb(0xe08cff, -5.5, 24, 9.5, 1.8, 2.4, 1.8, 'light')
    } else if (kind === 'breaker') {
      acc.round(0xffa43b, 0, 24, 8, 0.2, 1.6, 10, 'gold', 5, [Math.PI / 2, 0, 0])
    }
    if (acc.batches.size > 0) mapped.add(acc.build())
    if (kind === 'militia') mapped.scale.setScalar(0.92)
    return mapped
  }
  return fighter(kind, 0, heroClass === 'mountain_king' ? 1 : heroClass === 'blood_mage' ? 3 : 0)
}
