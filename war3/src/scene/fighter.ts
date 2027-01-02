import type { WildSide } from '../factions/wild/rosters.ts'
import * as T from 'three'
import { Parts } from './mesh.ts'
import type { Kind } from '../game.ts'

// Local +Z faces forward. Heroic ~1:5.5 Warcraft-3 proportions with full limb hierarchy:
// root -> hips -> (torso -> (head, cape, arm-1 -> forearm-1, arm1 -> forearm1, cargo?), leg-1 -> shin-1, leg1 -> shin1)
export function wildRole(kind: Kind, id?: string) {
  if (kind === 'worker') return 'worker'
  if (
    kind === 'priest' ||
    kind === 'sorceress' ||
    id === 'keeper_of_the_grove' ||
    id === 'far_seer' ||
    id === 'shadow_hunter'
  )
    return 'staff'
  if (kind === 'archer' || id === 'priestess_of_the_moon' || kind === 'mortar') return 'bow'
  return 'melee'
}
export function fighter(
  kind: Kind,
  team: number,
  champion: number,
  courtRole?: string,
  side?: WildSide,
  id?: string,
) {
  const orc = side === 'orc',
    elf = side === 'nightelf'
  const role = side ? wildRole(kind, id) : undefined
  const hero = kind === 'hero'
  const guard = kind === 'guard'
  const archer = role === 'bow' || kind === 'archer'
  const worker = kind === 'worker'
  const beast = team === 3
  const undead = !!courtRole || team === 1 || (hero && champion === 2)
  const sorc = hero && champion === 3 && !courtRole
  const paladin = !side && hero && champion === 0 && !courtRole
  const crimson = hero && champion === 1 && !courtRole
  const warlock =
    role === 'staff' ||
    (courtRole ? ['priest', 'sorceress', 'lich'].includes(courtRole) : archer && team === 1)

  // Material palettes tuned for realistic contrast under PBR lighting
  const clothCol = orc
    ? 0xc42f16
    : elf
      ? archer
        ? 0x126944
        : 0x5338a0
      : courtRole === 'lich' || courtRole === 'sorceress'
        ? 0x1e849b
        : courtRole === 'dreadlord' || courtRole === 'priest'
          ? 0x392860
          : beast
            ? 0x7c4522
            : team === 1 || sorc
              ? 0x622699
              : undead
                ? 0x4b2170
                : archer
                  ? 0x2d5e39
                  : 0x9c1e1e
  const accentCloth = orc
    ? 0x602414
    : elf
      ? 0x136762
      : beast
        ? 0x523118
        : undead || sorc
          ? 0x3b1f54
          : 0x7d1616
  const skinCol = orc
    ? 0x81974a
    : elf
      ? 0xad8dce
      : beast
        ? 0x638f48
        : undead
          ? 0x8d879e
          : sorc
            ? 0xb496c2
            : 0xdca178
  const plateCol = orc
    ? 0x974634
    : elf
      ? 0x368a89
      : worker
        ? 0x7d5133
        : undead || sorc
          ? 0x464059
          : archer
            ? 0x5e412d
            : crimson
              ? 0xb5bcc7
              : 0x96a5b8
  const trimCol = orc
    ? 0xf1a449
    : elf
      ? 0xc6e6ea
      : courtRole && hero
        ? 0xe0bf78
        : paladin
          ? 0xd9a841
          : crimson
            ? 0xcfa14b
            : undead || sorc
              ? 0x8b7aa8
              : hero
                ? 0xd6a742
                : guard
                  ? 0xc49f52
                  : 0x9c8b6d
  const trimMat = undead || sorc ? 'metal' : 'gold'
  const armorMat = worker ? 'leather' : archer && !undead ? 'leather' : 'metal'
  const leatherCol = 0x4a2f20
  const bootCol = 0x2c201b
  const eyeCol = undead || sorc ? 0x7df5ff : 0x1a1518
  const glowCol = orc ? 0xff7d23 : elf ? 0x79ffe0 : sorc ? 0xbe6bff : undead ? 0x64f0ff : 0x70d8ff

  const root = new T.Group()
  const hips = new T.Group()
  hips.name = 'hips'
  hips.position.set(0, 13.5, 0)
  root.add(hips)

  // --- TORSO ---
  const torsoP = new Parts()
  // Pelvis & armored belt
  torsoP.round(leatherCol, 0, 1.0, 0, 3.6, 3.9, 3.0, 'leather', 10)
  torsoP.box(trimCol, 0, 1.2, 3.4, 2.2, 2.0, 0.9, trimMat)
  // Front & back waist tabards / tassets
  if (!worker) {
    torsoP.box(clothCol, 0, -2.5, 3.3, 3.4, 6.2, 0.65, 'cloth', [0.06, 0, 0])
    torsoP.box(trimCol, 0, -5.2, 3.55, 3.6, 0.7, 0.7, trimMat)
    torsoP.box(accentCloth, 0, -2.6, -3.2, 3.8, 5.8, 0.65, 'cloth', [-0.08, 0, 0])
    // Side armored tassets
    for (const s of [-1, 1]) {
      torsoP.taperBox(plateCol, s * 3.8, -1.6, 0.2, 1.0, 4.4, 3.8, 0.85, 0.92, armorMat, [0, 0, s * 0.18])
      torsoP.box(trimCol, s * 4.05, -3.4, 0.2, 0.7, 0.6, 3.8, trimMat, [0, 0, s * 0.18])
    }
  } else {
    torsoP.box(0x8e6b44, 0, -1.4, 3.1, 3.2, 3.8, 0.55, 'leather')
    // Belt pouches & hammer loop
    torsoP.box(leatherCol, -3.8, 0.6, 1.2, 1.4, 2.2, 1.8, 'leather')
    torsoP.box(0x6b4f33, 3.7, 0.4, 0.4, 1.3, 2.0, 2.2, 'leather')
  }
  // Ribcage / upper chest cuirass (broad heroic V-taper)
  if (courtRole && worker) {
    torsoP.round(0x492867, 0, 3, 0, 4.5, 5.8, 13, 'cloth', 9)
    torsoP.round(0xbaa170, 0, 1, 0, 5, 5, 0.8, 'gold', 10)
  } else if (worker) {
    torsoP.taperBox(0xc9bca2, 0, 5.6, 0, 7.8, 7.2, 5.0, 1.12, 1.04, 'cloth')
    // Leather vest front panels
    for (const s of [-1, 1]) {
      torsoP.box(0x69422a, s * 2.1, 5.5, 2.3, 3.1, 6.8, 1.0, 'leather')
    }
    torsoP.box(0x69422a, 0, 5.5, -2.3, 7.6, 6.8, 0.9, 'leather')
  } else if (warlock || sorc) {
    // Layered armored bodice & gothic mantle
    torsoP.round(clothCol, 0, 5.8, 0, 4.8, 3.4, 8.2, 'cloth', 10)
    torsoP.taperBox(plateCol, 0, 7.6, 0.3, 7.8, 4.4, 4.6, 1.18, 1.05, 'metal')
    torsoP.round(trimCol, 0, 10.1, 0, 3.6, 5.0, 1.8, trimMat, 10)
    // Flowing lower robe skirt
    torsoP.round(accentCloth, 0, -3.4, 0, 4.2, 6.2, 9.0, 'cloth', 10)
    if (sorc) {
      torsoP.orb(glowCol, 0, 7.8, 3.0, 1.2, 1.6, 0.8, 'light')
    }
  } else {
    torsoP.taperBox(plateCol, 0, 6.2, 0, 8.0, 8.2, 5.2, 1.2, 1.08, armorMat)
    // Sculpted breastplate center ridge & chest emblem
    torsoP.taperBox(plateCol, 0, 6.8, 2.6, 5.2, 6.2, 1.5, 1.15, 0.7, armorMat)
    torsoP.box(clothCol, 0, 6.2, 3.25, 3.4, 6.4, 0.55, 'cloth')
    torsoP.box(trimCol, 0, 7.1, 3.55, 1.7, 1.7, 0.5, trimMat, [0, 0, 0.785])
    // Collar gorget
    torsoP.round(trimCol, 0, 10.5, 0, 3.3, 4.9, 1.9, trimMat, 10)
    if (beast) {
      // Diagonal leather harness strap & bone trophy
      torsoP.rod(leatherCol, [-4.2, 9.6, 2.8], [3.6, 2.0, 2.8], 0.8, 0.8, 'leather', 6)
      torsoP.orb(0xdccbb0, -2.5, 8.2, 3.3, 1.2, 1.4, 0.9, 'bone')
    }
  }

  // Archer back-mounted leather quiver with fletched arrows
  if (archer && !warlock) {
    torsoP.round(leatherCol, -1.6, 6.8, -3.5, 1.45, 1.15, 8.8, 'leather', 8, [0.18, 0, -0.35])
    torsoP.round(trimCol, -1.6, 10.6, -3.8, 1.55, 1.55, 0.8, trimMat, 8, [0.18, 0, -0.35])
    for (let i = -1; i <= 1; i++) {
      torsoP.rod(0x8c6338, [-2.7 + i * 0.45, 9.5, -3.7], [-3.4 + i * 0.65, 13.8, -4.4], 0.2, 0.2, 'wood', 5)
      torsoP.box(0xd9d2c0, -3.4 + i * 0.65, 13.6, -4.4, 0.85, 1.6, 0.2, 'cloth', [0.18, 0.3 * i, -0.35])
    }
  }

  if (courtRole && !worker) {
    for (const s of [-1, 1])
      for (let i = 0; i < 3; i++)
        torsoP.rod(
          0xe4d6ad,
          [s * 0.15, 5 + i * 1.4, 3.25],
          [s * 4.1, 6.9 + i * 1.3, 2.35],
          0.24,
          0.46,
          'bone',
        )
    torsoP.orb(glowCol, 0, 8.8, 3.7, 1, 1.45, 0.75, 'light')
  }
  const torso = torsoP.build()
  torso.name = 'torso'
  hips.add(torso)

  // --- CAPE (hinged at upper back) ---
  if (!worker) {
    const capeP = new Parts()
    const cLen = hero ? 16.5 : warlock ? 15.0 : 12.8
    const cW = hero ? 9.8 : 8.4
    capeP.taperBox(clothCol, 0, -cLen / 2, -0.4, cW, cLen, 0.75, 0.72, 1.0, 'cloth')
    capeP.box(trimCol, 0, -cLen + 0.5, -0.45, cW * 0.98, 1.0, 0.85, trimMat)
    // Shoulder mantle drape
    capeP.box(accentCloth, 0, -0.3, 0.1, cW * 0.9, 2.2, 1.6, 'cloth')
    const cape = capeP.build()
    cape.name = 'cape'
    cape.position.set(0, 10.2, -3.2)
    cape.rotation.x = 0.2
    torso.add(cape)
  }

  // --- HEAD ---
  const headP = new Parts()
  // Neck
  headP.round(skinCol, 0, 0.5, 0, 1.55, 1.75, 2.2, 'skin', 8)
  const openFace = !!side || worker || (archer && !warlock) || paladin || beast || sorc
  headP.orb(openFace ? skinCol : 0x1e1a24, 0, 3.6, 0.2, 2.8, 3.3, 2.8, openFace ? 'skin' : 'cloth')
  // Eyes & brows
  for (const s of [-1, 1]) {
    headP.box(eyeCol, s * 1.05, 3.95, 2.78, 0.85, 0.42, 0.35, undead || sorc ? 'light' : 'cloth', [
      0,
      0,
      s * 0.12,
    ])
    if (openFace) {
      headP.box(paladin ? 0xb58031 : 0x4b2e1e, s * 1.15, 4.5, 2.72, 1.3, 0.35, 0.4, 'cloth', [0, 0, s * 0.18])
    }
  }
  if (openFace && !sorc) {
    // Nose bridge
    headP.box(skinCol, 0, 3.3, 3.0, 0.72, 1.1, 0.7, 'skin')
  }

  if (side) {
    const hair =
      id === 'far_seer' || id === 'keeper_of_the_grove' || id === 'demon_hunter'
        ? 0xe9ddca
        : orc
          ? 0x99251a
          : 0x163c51
    headP.orb(hair, 0, 5.4, -1, 3.5, 3.3, 3.1, 'cloth')
    headP.round(clothCol, 0, 5, 0, 3.45, 3.35, 1.55, 'cloth', 10)
    for (const s of [-1, 1]) {
      if (orc) {
        if (s === 1) headP.orb(skinCol, 0, 2, 2, 2.5, 1.6, 1.9, 'skin')
        headP.rod(0xffebb2, [s * 1.6, 1.4, 3.5], [s * 2.1, 4.3, 4], 0, 0.72, 'bone')
      } else {
        headP.rod(skinCol, [s * 2, 4, 0], [s * 7, 7, -2], 0, 1.2, 'skin')
        headP.orb(glowCol, s * 1.2, 4, 2.84, 0.72, 0.32, 0.26, 'light')
        headP.rod(hair, [s * 1.5, 5, -2], [s * 3, -5, -5], 0.4, 2, 'cloth')
      }
      if (guard || kind === 'breaker' || id === 'tauren_chieftain' || id === 'keeper_of_the_grove') {
        headP.rod(trimCol, [s * 2, 5, 0], [s * 6, 10, -1], 0.55, 1.38, 'metal')
        headP.rod(0xffeac5, [s * 6, 10, -1], [s * 5, 13, 0], 0, 0.65, 'bone')
      }
      if (hero || warlock) headP.rod(trimCol, [s * 1.5, 5, 2], [s * 3, 9, 1], 0.2, 0.8, 'metal')
    }
    if (hero) headP.orb(glowCol, 0, 6, 3, 1, 1.5, 1, 'light')
    if (id === 'warden' || id === 'blademaster') headP.box(plateCol, 0, 2.2, 3.4, 4.5, 2, 1, 'metal')
    if (id === 'priestess_of_the_moon' || id === 'shadow_hunter')
      headP.orb(id === 'priestess_of_the_moon' ? clothCol : 0x473122, 0, 6, -0.7, 4, 3.35, 4, 'leather')
  } else if (courtRole && courtRole !== 'death_knight') {
    const hood = worker || warlock || archer
    headP.orb(hood ? clothCol : plateCol, 0, 5, -0.6, 3.8, 3.9, 3.55, hood ? 'cloth' : 'metal')
    if (hood) headP.round(clothCol, 0, 7, -1, 0.45, 3.71, 5, 'cloth', 7, [-0.4, 0, 0])
    headP.orb(worker ? 0x161121 : 0xe4dcc7, 0, 4, 1.65, 2.65, 2.84, 2, worker ? 'cloth' : 'bone')
    if (!worker) headP.box(0xd3c5a0, 0, 1.99, 2.4, 3, 1.75, 2, 'bone')
    for (const s of [-1, 1]) {
      headP.orb(0x170f1d, 1.12 * s, 4.12, 3.35, 1.07, 1, 0.5, 'cloth')
      headP.orb(glowCol, s * 1.12, 4.12, 3.8, 0.59, 0.47, 0.32, 'light')
      if (courtRole === 'lich' || courtRole === 'breaker')
        headP.rod(0xffedca, [s * 2, 4, 0], [s * 5, 13, -1], 0.12, 1.4, 'bone')
      if (courtRole === 'dreadlord') headP.rod(0x915eb1, [s * 2, 4, -1], [s * 4, 10, -6], 0.08, 1.4, 'cloth')
    }
    if (courtRole === 'crypt_lord')
      headP.round(0xbebabc, 0, -0.1, 3.2, 1.89, 0.15, 6.6, 'cloth', 8, [-0.36, 0, 0])
    if (courtRole === 'lich') headP.orb(glowCol, 0, 8.2, 2.6, 1.1, 2.5, 1, 'light')
  } else if (paladin) {
    // Swept golden hair & noble short beard
    headP.orb(0xd99b38, 0, 5.5, -0.3, 3.25, 2.1, 3.35, 'cloth')
    for (let i = -2; i <= 2; i++) {
      headP.taperBox(0xc98827, i * 1.15, 3.2, -1.9, 1.25, 4.4, 1.5, 0.6, 0.6, 'cloth', [0.35, 0, -i * 0.14])
    }
    headP.orb(0xc4862d, 0, 1.8, 1.5, 2.1, 1.4, 1.4, 'cloth')
    headP.box(trimCol, 0, 6.2, 1.9, 4.2, 0.75, 1.2, 'gold')
  } else if (crimson) {
    // Closed great helm with cross visor & sweeping crimson plume
    headP.round(plateCol, 0, 4.0, 0.1, 3.0, 3.3, 5.4, 'metal', 10)
    headP.orb(plateCol, 0, 6.6, 0.1, 3.1, 1.7, 3.2, 'metal')
    headP.box(trimCol, 0, 4.1, 3.2, 0.85, 4.4, 0.5, 'gold')
    headP.box(trimCol, 0, 4.4, 3.15, 4.6, 0.8, 0.5, 'gold')
    headP.box(0x141118, 0, 4.45, 3.3, 3.8, 0.48, 0.35, 'cloth')
    // Sweeping plume
    headP.orb(0xa81818, 0, 8.6, -0.8, 1.0, 2.0, 3.6, 'cloth', [0.22, 0, 0])
    headP.taperBox(0x8c1212, 0, 6.8, -4.1, 1.1, 4.6, 2.0, 0.65, 0.6, 'cloth', [-0.4, 0, 0])
  } else if (undead) {
    // Dread horned gothic helm with dark iron cheek plates & glowing eyes
    headP.orb(plateCol, 0, 4.8, -0.1, 3.35, 2.8, 3.45, 'metal')
    headP.box(trimCol, 0, 4.1, 2.9, 0.9, 3.8, 0.8, 'metal')
    headP.round(0x231f2e, 0, 2.6, 1.4, 3.1, 2.7, 2.4, 'metal', 8)
    for (const s of [-1, 1]) {
      headP.rod(0xd2c4aa, [s * 2.8, 5.2, 0], [s * 6.0, 9.0, 1.4], 0.3, 1.35, 'bone', 7)
      headP.rod(0xc9b99c, [s * 6.0, 9.0, 1.4], [s * 5.2, 11.4, 2.0], 0.1, 0.35, 'bone', 6)
    }
    if (hero) {
      // Crown spikes for Wraith Lord
      for (let i = -2; i <= 2; i++) {
        headP.round(
          trimCol,
          i * 1.1,
          7.6,
          0.9 - Math.abs(i) * 0.4,
          0.1,
          0.45,
          2.4 - Math.abs(i) * 0.3,
          'metal',
          5,
        )
      }
    }
  } else if (sorc) {
    // Sweeping black horns & violet circlet
    headP.round(0x22192e, 0, 5.5, -0.4, 2.9, 3.2, 2.0, 'cloth', 10)
    for (const s of [-1, 1]) {
      headP.rod(0x1f1829, [s * 2.2, 5.4, 0.2], [s * 4.8, 9.8, -1.2], 0.25, 1.1, 'bone', 7)
      headP.rod(0x2e2340, [s * 4.8, 9.8, -1.2], [s * 4.0, 12.0, 0.5], 0.08, 0.28, 'bone', 6)
    }
    headP.orb(glowCol, 0, 5.8, 2.8, 0.7, 0.95, 0.5, 'light')
  } else if (guard && !beast) {
    // Classic WC3 Footman closed sallet/barbute helm with crimson crest
    headP.orb(plateCol, 0, 5.0, -0.1, 3.25, 2.65, 3.4, 'metal')
    headP.box(plateCol, 0, 2.9, 1.7, 4.8, 2.3, 2.2, 'metal')
    headP.box(trimCol, 0, 4.5, 2.9, 5.0, 0.55, 0.9, 'gold')
    headP.box(trimCol, 0, 4.5, 3.1, 0.7, 2.4, 0.5, 'gold')
    headP.box(0x141418, 0, 3.6, 2.85, 3.8, 0.45, 0.35, 'cloth')
    headP.box(0x141418, 0, 2.6, 2.85, 2.6, 0.45, 0.35, 'cloth')
    // Crest & horsehair plume
    headP.taperBox(clothCol, 0, 8.2, -0.6, 1.1, 2.6, 4.8, 0.65, 0.85, 'cloth', [0.16, 0, 0])
    headP.taperBox(accentCloth, 0, 6.2, -3.9, 1.0, 4.4, 1.8, 0.55, 0.55, 'cloth', [-0.36, 0, 0])
  } else if (archer) {
    // Hooded cloak cowl
    headP.orb(clothCol, 0, 4.7, -0.4, 3.55, 3.2, 3.8, 'cloth')
    headP.taperBox(clothCol, 0, 5.6, -3.0, 3.2, 3.0, 3.0, 0.35, 0.35, 'cloth', [-0.45, 0, 0])
    if (!warlock) headP.orb(0x694225, 0, 1.8, -2.5, 1.2, 2.8, 1.1, 'cloth')
  } else if (worker) {
    // Peasant cloth cap & short beard
    headP.orb(0x2d4b75, 0, 5.6, -0.3, 3.4, 2.0, 3.5, 'cloth', [-0.15, 0, 0])
    headP.orb(0x5b3b24, 0, 1.9, 1.5, 2.2, 1.6, 1.5, 'cloth')
  } else if (beast) {
    // Wild orcish brow ridge, tusks & horned band
    headP.round(leatherCol, 0, 5.4, 0, 3.0, 3.2, 1.2, 'leather', 10)
    for (const s of [-1, 1]) {
      headP.rod(0xdcd0b6, [s * 2.5, 5.5, 0.5], [s * 4.5, 8.2, 1.6], 0.15, 0.8, 'bone', 6)
      headP.round(0xefe6d0, s * 1.1, 2.1, 2.7, 0.1, 0.42, 1.4, 'bone', 5, [0.3, 0, -s * 0.25])
    }
  }
  if (courtRole === 'priest' || courtRole === 'death_knight')
    for (let i = -2; i <= 2; i++)
      headP.rod(0xe4bf7d, [i * 1.5, 6, 2], [i * 2.5, 12 - Math.abs(i), 1], 0.13, 0.68, 'gold')
  const head = headP.build()
  head.name = 'head'
  head.position.set(0, 11.4, 0)
  torso.add(head)

  // --- ARMS (shoulder -> upper arm -> forearm/hand -> weapon or shield/bow) ---
  for (const s of [-1, 1]) {
    const upperP = new Parts()
    // Layered pauldron on outer shoulder
    if (!worker) {
      const pSize = hero ? 3.3 : guard || beast ? 2.9 : 2.35
      upperP.orb(plateCol, s * 0.8, 0.8, 0, pSize, pSize * 0.78, pSize * 0.95, armorMat, [0, 0, -s * 0.2])
      upperP.orb(trimCol, s * 0.95, 1.25, 0, pSize * 0.95, 0.65, pSize * 0.92, trimMat, [0, 0, -s * 0.2])
      if (undead || beast || hero) {
        upperP.round(
          undead ? 0x706385 : trimCol,
          s * (pSize * 0.75),
          2.6,
          0,
          0.12,
          0.85,
          hero ? 2.6 : 2.2,
          'metal',
          5,
          [0, 0, -s * 0.75],
        )
      }
    } else {
      upperP.orb(0xc9bca2, s * 0.2, 0.2, 0, 2.1, 2.0, 2.1, 'cloth')
    }
    // Upper arm cylinder
    upperP.round(worker ? 0xc9bca2 : plateCol, 0, -2.5, 0, 1.65, 1.45, 5.2, worker ? 'cloth' : armorMat, 8)
    const arm = upperP.build()
    arm.name = 'arm' + s
    arm.position.set(s * 5.2, 9.2, 0)
    torso.add(arm)

    // Forearm + gauntlet + equipment
    const foreP = new Parts()
    foreP.orb(plateCol, 0, 0, 0, 1.45, 1.35, 1.45, armorMat)
    foreP.round(worker ? skinCol : plateCol, 0, -2.6, 0, 1.35, 1.2, 5.0, worker ? 'skin' : armorMat, 8)
    foreP.orb(leatherCol, 0, -5.2, 0, 1.4, 1.35, 1.4, 'leather')

    // RIGHT HAND (s === -1): Primary weapon (sword, axe, staff, tool)
    if (s === -1) {
      if (worker) {
        // Woodcutter axe / pickaxe
        foreP.rod(0x6e4a2b, [0, -5.2, -2.5], [0, -5.2, 9.5], 0.55, 0.55, 'wood', 6)
        foreP.box(0x88939e, 0, -3.5, 8.6, 0.9, 3.6, 2.8, 'metal')
        foreP.taperBox(0xcfd8e2, 0, -1.6, 9.2, 0.6, 1.4, 3.8, 0.25, 0.85, 'metal')
      } else if (warlock || sorc) {
        // Ornate magic staff with glowing orb/crystal & iron claws
        foreP.rod(0x3a2b42, [0, -5.2, -6.5], [0, -5.2, 13.5], 0.65, 0.8, 'wood', 8)
        foreP.round(trimCol, 0, -5.2, 12.6, 1.5, 0.9, 2.0, 'metal', 6, [Math.PI / 2, 0, 0])
        foreP.orb(glowCol, 0, -5.2, 15.2, 1.75, 2.3, 1.75, 'light')
        for (const cs of [-1, 1]) {
          foreP.rod(trimCol, [cs * 1.4, -5.2, 13.0], [cs * 2.1, -5.2, 16.0], 0.15, 0.45, 'metal', 5)
        }
      } else if (archer && !warlock) {
        // Draw hand holding feathered arrow
        foreP.rod(0x8c6338, [0, -5.0, -1.0], [0, -5.0, 9.0], 0.2, 0.2, 'wood', 5)
        foreP.round(0xcfd8e2, 0, -5.0, 9.6, 0.08, 0.55, 1.4, 'metal', 4, [Math.PI / 2, 0, 0])
      } else if (id === 'blademaster') {
        foreP.rod(0x6f4428, [0, -5, -3], [0, -5, 14], 0.8, 0.9, 'wood')
        foreP.box(trimCol, 0, -5, 12, 5, 10, 5, 'metal')
        foreP.box(glowCol, 0, -5, 12, 5.2, 3, 5.2, 'light')
      } else if ((guard && undead) || beast || orc) {
        // Heavy notched iron battleaxe
        foreP.rod(0x523622, [0, -5.2, -3.5], [0, -5.2, 12.5], 0.68, 0.68, 'wood', 7)
        foreP.box(0x3b3d4a, 0, -5.2, 11.2, 1.2, 2.2, 3.0, 'metal')
        for (const bs of beast ? [-1, 1] : [1]) {
          foreP.poly(
            0x9ea8b5,
            [
              [0, 0],
              [4.2 * bs, 2.6],
              [5.4 * bs, 0],
              [4.2 * bs, -2.8],
              [0, -1.4],
            ],
            0.75,
            [0, -5.2 + bs * 0.2, 11.4],
            [0, Math.PI / 2, Math.PI / 2],
            'metal',
            0.12,
          )
        }
      } else {
        // Detailed knightly / footman broadsword (or runed frost/light hero blade)
        const bladeCol = paladin ? 0xe8f6ff : undead && hero ? 0x72f2ff : 0xcbd4e0
        const bladeMat = undead && hero ? 'light' : 'metal'
        const len = hero ? 16.5 : 12.5
        // Grip + pommel + ornate crossguard
        foreP.rod(leatherCol, [0, -5.2, -2.6], [0, -5.2, 0.6], 0.55, 0.55, 'leather', 6)
        foreP.orb(trimCol, 0, -5.2, -3.1, 0.95, 0.95, 0.95, trimMat)
        foreP.box(trimCol, 0, -5.2, 1.1, 5.2, 0.95, 1.2, trimMat)
        // Tapered double-edged blade with fuller groove
        foreP.taperBox(bladeCol, 0, -5.2, 1.6 + len / 2, 0.55, 2.1, len, 0.65, 0.4, bladeMat, [
          Math.PI / 2,
          0,
          0,
        ])
        foreP.round(bladeCol, 0, -5.2, 1.6 + len + 1.4, 0.08, 0.85, 2.8, bladeMat, 4, [Math.PI / 2, 0, 0])
        if (paladin) {
          foreP.box(0x70dfff, 0, -5.2, 1.6 + len * 0.45, 0.72, 0.55, len * 0.72, 'light')
        }
      }
    }

    // LEFT HAND (s === 1): Shield or recurve longbow
    if (s === 1) {
      if (archer && !warlock) {
        // Laminated recurve wooden longbow & taut bowstring
        foreP.rod(0x8e5326, [0, -5.2, 1.4], [0, 2.2, -0.8], 0.55, 0.78, 'wood', 7)
        foreP.rod(0x8e5326, [0, 2.2, -0.8], [0, 6.8, -2.8], 0.35, 0.55, 'wood', 6)
        foreP.rod(0x8e5326, [0, -5.2, 1.4], [0, -12.4, -0.8], 0.55, 0.78, 'wood', 7)
        foreP.rod(0x8e5326, [0, -12.4, -0.8], [0, -17.0, -2.8], 0.35, 0.55, 'wood', 6)
        // Bowstring
        foreP.rod(0xded9cb, [0, 6.7, -2.9], [0, -16.9, -2.9], 0.14, 0.14, 'cloth', 4)
      } else if (!worker && !warlock && !sorc) {
        // Extruded kite / heater shield with trim rim & central emblem
        const sW = hero ? 4.4 : 3.9
        const sH = hero ? 6.6 : 5.6
        foreP.poly(
          trimCol,
          [
            [-sW, sH * 0.52],
            [sW, sH * 0.52],
            [sW * 0.88, -sH * 0.2],
            [0, -sH * 0.88],
            [-sW * 0.88, -sH * 0.2],
          ],
          1.1,
          [0.9, -5.0, 2.3],
          [0, Math.PI / 2, 0],
          trimMat,
          0.18,
        )
        foreP.poly(
          clothCol,
          [
            [-sW * 0.82, sH * 0.42],
            [sW * 0.82, sH * 0.42],
            [sW * 0.72, -sH * 0.16],
            [0, -sH * 0.72],
            [-sW * 0.72, -sH * 0.16],
          ],
          1.35,
          [1.05, -5.0, 2.3],
          [0, Math.PI / 2, 0],
          'cloth',
        )
        // Center boss / sun emblem
        foreP.orb(trimCol, 1.85, -4.8, 2.3, 0.8, 1.5, 1.5, trimMat)
      }
    }

    if (kind === 'mortar' && s === -1) {
      foreP.orb(plateCol, 0, -5, 6, 4, 4, 4, 'metal')
      foreP.orb(glowCol, 0, -1, 6, 1, 2, 1, 'light')
    }
    const fore = foreP.build()
    fore.name = 'forearm' + s
    fore.position.set(0, -5.0, 0)
    arm.add(fore)
  }

  // --- WORKER CARGO (toggled when u.cargo === true) ---
  if (worker) {
    const cargo = new T.Group()
    cargo.name = 'cargo'
    cargo.visible = false
    cargo.position.set(0, 7.2, 4.3)
    const goldP = new Parts()
    goldP.orb(0x9a7542, 0, 0, 0, 3.0, 2.4, 2.5, 'cloth')
    goldP.orb(0xf0bd38, 0, 1.6, 0.3, 1.5, 1.1, 1.3, 'gold')
    goldP.orb(0xdba528, -1.2, 1.2, 0.6, 1.0, 0.9, 1.0, 'gold')
    const goldMesh = goldP.build()
    goldMesh.name = 'goldCargo'
    cargo.add(goldMesh)
    const woodP = new Parts()
    for (const [ox, oy] of [
      [-1.3, -0.6],
      [1.3, -0.6],
      [0, 1.1],
    ]) {
      woodP.round(0x7c502d, ox, oy, 0, 1.15, 1.15, 7.2, 'bark', 7, [0, 0, Math.PI / 2])
    }
    woodP.box(0x473322, 0, 0.1, 0, 1.0, 4.0, 4.2, 'leather')
    const woodMesh = woodP.build()
    woodMesh.name = 'woodCargo'
    woodMesh.visible = false
    cargo.add(woodMesh)
    torso.add(cargo)
  }

  // --- LEGS (hip -> thigh -> shin -> greave/boot) ---
  for (const s of [-1, 1]) {
    const thighP = new Parts()
    thighP.round(worker ? 0x4f3b2c : plateCol, 0, -3.2, 0, 2.15, 1.75, 6.4, worker ? 'cloth' : armorMat, 9)
    const leg = thighP.build()
    leg.name = 'leg' + s
    leg.position.set(s * 2.25, 0, 0)
    hips.add(leg)

    const shinP = new Parts()
    // Knee cop
    if (!worker) shinP.orb(trimCol, 0, 0, 1.35, 1.55, 1.4, 1.1, trimMat)
    shinP.round(worker ? leatherCol : plateCol, 0, -3.0, 0, 1.8, 1.5, 6.0, worker ? 'leather' : armorMat, 9)
    // Heavy medieval boot resting on y = -7.0 (hips y=13.5 => feet flush at y=0)
    shinP.taperBox(bootCol, 0, -5.9, 1.15, 3.1, 2.3, 5.2, 0.85, 0.88, 'leather')
    const shin = shinP.build()
    shin.name = 'shin' + s
    shin.position.set(0, -6.4, 0)
    leg.add(shin)
  }

  root.scale.setScalar(hero ? 1.24 : worker ? 0.86 : beast ? 1.16 : guard ? 1.04 : 1.0)
  if (orc) hips.scale.x = 1.2
  if (kind === 'breaker') hips.scale.set(1.23, 1.1, 1.22)

  return root
}
