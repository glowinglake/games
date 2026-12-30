import * as T from 'three'
import { Parts } from './mesh.ts'
import type { Kind } from '../game.ts'

export type ActorRole = 'melee' | 'bow' | 'staff' | 'worker' | 'ballista'

export function actorRole(kind: Kind, team: number, champion: number): ActorRole {
  if (kind === 'ballista') return 'ballista'
  if (kind === 'worker') return 'worker'
  if (kind === 'archer') return team === 1 ? 'staff' : 'bow'
  if (kind === 'hero' && champion === 3) return 'staff'
  return 'melee'
}

// Local +Z faces forward. Heroic ~1:5.5 Warcraft-3 proportions with full limb hierarchy:
// root -> hips -> (torso -> (head, cape, arm-1 -> forearm-1, arm1 -> forearm1, cargo?), leg-1 -> shin-1, leg1 -> shin1)
export function fighter(kind: Kind, team: number, champion: number, courtRole?: string) {
  const hero = kind === 'hero'
  const guard = kind === 'guard'
  const archer = kind === 'archer' || courtRole === 'harrier'
  const worker = kind === 'worker'
  const beast = team === 3
  const undead = !!courtRole || team === 1 || (hero && champion === 2)
  const sorc = hero && champion === 3 && !courtRole
  const paladin = hero && champion === 0 && !courtRole
  const crimson = hero && champion === 1 && !courtRole
  const warlock = courtRole
    ? ['priest', 'sorceress', 'winter', 'sexton'].includes(courtRole)
    : archer && team === 1

  // Material palettes tuned for realistic contrast under PBR lighting
  const clothCol =
    courtRole === 'winter' || courtRole === 'sorceress'
      ? 0x1e849b
      : courtRole === 'sexton' || courtRole === 'priest'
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
  const accentCloth = beast ? 0x523118 : undead || sorc ? 0x3b1f54 : 0x7d1616
  const skinCol = beast ? 0x638f48 : undead ? 0x8d879e : sorc ? 0xb496c2 : 0xdca178
  const plateCol = worker
    ? 0x7d5133
    : undead || sorc
      ? 0x464059
      : archer
        ? 0x5e412d
        : crimson
          ? 0xb5bcc7
          : 0x96a5b8
  const trimCol =
    courtRole && hero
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
  const glowCol = sorc ? 0xbe6bff : undead ? 0x64f0ff : 0x70d8ff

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
  const openFace = worker || (archer && !warlock) || paladin || beast || sorc
  headP.orb(openFace ? skinCol : 0x1e1a24, 0, 3.6, 0.2, 2.8, 3.3, 2.8, openFace ? 'skin' : 'cloth')
  // Eyes & brows
  for (const s of [-1, 1]) {
    headP.box(
      eyeCol,
      s * 1.05,
      3.95,
      2.78,
      0.85,
      0.42,
      0.35,
      undead || sorc ? 'light' : 'cloth',
      [0, 0, s * 0.12],
    )
    if (openFace) {
      headP.box(paladin ? 0xb58031 : 0x4b2e1e, s * 1.15, 4.5, 2.72, 1.3, 0.35, 0.4, 'cloth', [0, 0, s * 0.18])
    }
  }
  if (openFace && !sorc) {
    // Nose bridge
    headP.box(skinCol, 0, 3.3, 3.0, 0.72, 1.1, 0.7, 'skin')
  }

  if (courtRole && courtRole !== 'regent') {
    const hood = worker || warlock || archer
    headP.orb(hood ? clothCol : plateCol, 0, 5, -0.6, 3.8, 3.9, 3.55, hood ? 'cloth' : 'metal')
    if (hood) headP.round(clothCol, 0, 7, -1, 0.45, 3.71, 5, 'cloth', 7, [-0.4, 0, 0])
    headP.orb(worker ? 0x161121 : 0xe4dcc7, 0, 4, 1.65, 2.65, 2.84, 2, worker ? 'cloth' : 'bone')
    if (!worker) headP.box(0xd3c5a0, 0, 1.99, 2.4, 3, 1.75, 2, 'bone')
    for (const s of [-1, 1]) {
      headP.orb(0x170f1d, 1.12 * s, 4.12, 3.35, 1.07, 1, 0.5, 'cloth')
      headP.orb(glowCol, s * 1.12, 4.12, 3.8, 0.59, 0.47, 0.32, 'light')
      if (courtRole === 'winter' || courtRole === 'breaker')
        headP.rod(0xffedca, [s * 2, 4, 0], [s * 5, 13, -1], 0.12, 1.4, 'bone')
      if (courtRole === 'harrier') headP.rod(0x915eb1, [s * 2, 4, -1], [s * 4, 10, -6], 0.08, 1.4, 'cloth')
    }
    if (courtRole === 'sexton')
      headP.round(0xbebabc, 0, -0.1, 3.2, 1.89, 0.15, 6.6, 'cloth', 8, [-0.36, 0, 0])
    if (courtRole === 'winter') headP.orb(glowCol, 0, 8.2, 2.6, 1.1, 2.5, 1, 'light')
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
        headP.round(trimCol, i * 1.1, 7.6, 0.9 - Math.abs(i) * 0.4, 0.1, 0.45, 2.4 - Math.abs(i) * 0.3, 'metal', 5)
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
  if (courtRole === 'priest' || courtRole === 'regent')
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
    upperP.round(
      worker ? 0xc9bca2 : plateCol,
      0,
      -2.5,
      0,
      1.65,
      1.45,
      5.2,
      worker ? 'cloth' : armorMat,
      8,
    )
    const arm = upperP.build()
    arm.name = 'arm' + s
    arm.position.set(s * 5.2, 9.2, 0)
    torso.add(arm)

    // Forearm + gauntlet + equipment
    const foreP = new Parts()
    foreP.orb(plateCol, 0, 0, 0, 1.45, 1.35, 1.45, armorMat)
    foreP.round(
      worker ? skinCol : plateCol,
      0,
      -2.6,
      0,
      1.35,
      1.2,
      5.0,
      worker ? 'skin' : armorMat,
      8,
    )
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
      } else if ((guard && undead) || beast) {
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
        foreP.taperBox(bladeCol, 0, -5.2, 1.6 + len / 2, 0.55, 2.1, len, 0.65, 0.4, bladeMat, [Math.PI / 2, 0, 0])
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
    thighP.round(
      worker ? 0x4f3b2c : plateCol,
      0,
      -3.2,
      0,
      2.15,
      1.75,
      6.4,
      worker ? 'cloth' : armorMat,
      9,
    )
    const leg = thighP.build()
    leg.name = 'leg' + s
    leg.position.set(s * 2.25, 0, 0)
    hips.add(leg)

    const shinP = new Parts()
    // Knee cop
    if (!worker) shinP.orb(trimCol, 0, 0, 1.35, 1.55, 1.4, 1.1, trimMat)
    shinP.round(
      worker ? leatherCol : plateCol,
      0,
      -3.0,
      0,
      1.8,
      1.5,
      6.0,
      worker ? 'leather' : armorMat,
      9,
    )
    // Heavy medieval boot resting on y = -7.0 (hips y=13.5 => feet flush at y=0)
    shinP.taperBox(bootCol, 0, -5.9, 1.15, 3.1, 2.3, 5.2, 0.85, 0.88, 'leather')
    const shin = shinP.build()
    shin.name = 'shin' + s
    shin.position.set(0, -6.4, 0)
    leg.add(shin)
  }

  root.scale.setScalar(hero ? 1.24 : worker ? 0.86 : beast ? 1.16 : guard ? 1.04 : 1.0)
  return root
}

// A cloned skeleton keeps the same joints for its lifetime.
function bindRig(root: T.Group) {
  const hips = root.getObjectByName('hips')!
  const torso = hips.getObjectByName('torso')!
  const head = torso.getObjectByName('head')!
  const cape = torso.getObjectByName('cape')
  const armR = torso.getObjectByName('arm-1')!
  const foreR = armR.getObjectByName('forearm-1')!
  const armL = torso.getObjectByName('arm1')!
  const foreL = armL.getObjectByName('forearm1')!
  const legR = hips.getObjectByName('leg-1')!
  const shinR = legR.getObjectByName('shin-1')!
  const legL = hips.getObjectByName('leg1')!
  const shinL = legL.getObjectByName('shin1')!

  const cargoGrp = torso.getObjectByName('cargo')
  const gm = cargoGrp?.getObjectByName('goldCargo')
  const wm = cargoGrp?.getObjectByName('woodCargo')
  return {
    hips,
    torso,
    head,
    cape,
    armR,
    armL,
    foreR,
    foreL,
    legR,
    legL,
    shinR,
    shinL,
    cargoGrp,
    gm,
    wm,
  }
}
const rigs = new WeakMap<T.Group, ReturnType<typeof bindRig>>()

export function animate(
  root: T.Group,
  time: number,
  walking: boolean,
  swing: number,
  yaw: number,
  opts: {
    role: ActorRole
    delta: number
    attackCount: number
    castAnim: number
    flinch: number
    cargo: boolean
    cargoKind: 'gold' | 'wood'
  },
) {
  const diff = Math.atan2(Math.sin(yaw - root.rotation.y), Math.cos(yaw - root.rotation.y))
  root.rotation.y += diff * (1 - Math.pow(0.66, opts.delta * 60))

  let rig = rigs.get(root)
  if (!rig) {
    rig = bindRig(root)
    rigs.set(root, rig)
  }
  const {
    hips,
    torso,
    head,
    cape,
    armR,
    armL,
    foreR,
    foreL,
    legR,
    legL,
    shinR,
    shinL,
    cargoGrp,
    gm,
    wm,
  } = rig
  const walkPhase = time * 11.5
  const gait = walking ? Math.sin(walkPhase) : 0
  const strideCos = walking ? Math.cos(walkPhase) : 0
  const breath = Math.sin(time * 2.4)

  // Worker cargo visibility
  if (cargoGrp) {
    cargoGrp.visible = opts.cargo
    if (gm) gm.visible = opts.cargoKind === 'gold'
    if (wm) wm.visible = opts.cargoKind === 'wood'
  }

  // Smooth hip bounce & forward lean during run
  hips.position.y = walking ? 13.5 + Math.abs(gait) * 1.45 - 0.35 : 13.5 + breath * 0.25
  torso.rotation.x = walking ? 0.14 : 0.03 + breath * 0.015
  torso.rotation.y = walking ? -gait * 0.14 : 0
  torso.rotation.z = walking ? gait * 0.04 : 0
  head.rotation.y = walking ? gait * 0.09 : Math.sin(time * 0.9) * 0.08
  head.rotation.x = walking ? -0.08 : breath * 0.02

  // Articulated legs with knee bend on forward swing
  legR.rotation.x = gait * 0.68
  legL.rotation.x = -gait * 0.68
  shinR.rotation.x = walking ? Math.max(0, -strideCos) * 0.85 : 0.04
  shinL.rotation.x = walking ? Math.max(0, strideCos) * 0.85 : 0.04

  // Default arm poise
  armR.rotation.set(-gait * 0.38 - 0.1, 0, -0.08)
  foreR.rotation.set(walking ? -0.42 + gait * 0.15 : -0.35, 0, 0)
  armL.rotation.set(gait * 0.35 - 0.12, 0, 0.08)
  foreL.rotation.set(walking ? -0.42 - gait * 0.15 : -0.4, 0, 0)

  if (opts.role === 'worker' && opts.cargo) {
    // Carry sack/logs steadily in front
    armR.rotation.set(-0.95, 0.18, -0.1)
    foreR.rotation.set(-0.55, 0, 0)
    armL.rotation.set(-0.95, -0.18, 0.1)
    foreL.rotation.set(-0.55, 0, 0)
  } else if (opts.role === 'bow') {
    armL.rotation.set(-1.15, -0.25, 0.12)
    foreL.rotation.set(-0.1, 0, 0)
  } else if (opts.role === 'melee' && !walking) {
    // Defensive shield-up stance at idle
    armL.rotation.set(-0.55, -0.22, 0.14)
    foreL.rotation.set(-0.65, 0.2, 0)
  }

  // 3-phase combat & work animations driven by swing timer
  const sNorm = swing > 0 ? Math.min(1, swing / 0.32) : 0
  if (sNorm > 0) {
    // Note: swing counts DOWN from 0.32 -> 0, so p goes 0 -> 1
    const p = 1 - sNorm
    if (opts.role === 'melee') {
      const wind = p < 0.3 ? p / 0.3 : 1
      const snap = p >= 0.3 ? Math.min(1, (p - 0.3) / 0.32) : 0
      const rec = p > 0.62 ? (p - 0.62) / 0.38 : 0
      const slash = opts.attackCount % 2 === 1
      const strikePower = Math.sin(snap * Math.PI * 0.5) * (1 - rec)
      const back = Math.sin(wind * Math.PI * 0.5) * (1 - snap)
      // Wind-up pulls shoulder back & twists chest; slash drives arm across & forward
      torso.rotation.y = back * -0.55 + strikePower * (slash ? 0.68 : 0.45)
      torso.rotation.x = 0.08 + strikePower * 0.28 - back * 0.12
      armR.rotation.x = -back * 1.95 + strikePower * (slash ? -0.3 : 0.95) - 0.35
      armR.rotation.z = slash ? back * -0.65 + strikePower * 0.75 : -0.15
      foreR.rotation.x = -0.35 - back * 0.5 + strikePower * 0.15
      // Raise shield defensively while attacking
      armL.rotation.x = -0.78
      foreL.rotation.x = -0.62
    } else if (opts.role === 'bow') {
      const draw = Math.sin(p * Math.PI)
      torso.rotation.y = -0.55 * draw
      armL.rotation.set(-1.55, 0.35 * draw, 0)
      foreL.rotation.set(-0.08, 0, 0)
      armR.rotation.set(-1.45, -0.3 * draw, -0.25)
      foreR.rotation.set(-0.9 * draw, 0, 0)
    } else if (opts.role === 'staff') {
      const thrust = Math.sin(p * Math.PI)
      torso.rotation.x = 0.06 + thrust * 0.24
      armR.rotation.set(-1.95 * thrust - 0.3, 0, -0.12)
      foreR.rotation.set(-0.35 + thrust * 0.25, 0, 0)
    } else if (opts.role === 'worker') {
      const chop = Math.sin(p * Math.PI)
      torso.rotation.x = 0.12 + chop * 0.32
      armR.rotation.set(-1.85 + chop * 1.95, 0.15, -0.06)
      armL.rotation.set(-1.65 + chop * 1.65, -0.22, 0.08)
    }
  }

  // Hero spell-cast pose (arms raised skyward)
  if (opts.castAnim > 0) {
    const k = Math.sin(Math.min(1, opts.castAnim / 0.45) * Math.PI)
    torso.rotation.x = -0.18 * k
    armR.rotation.set(-2.35 * k, 0, -0.35 * k)
    armL.rotation.set(-2.15 * k, 0, 0.35 * k)
    foreR.rotation.set(-0.2, 0, 0)
    foreL.rotation.set(-0.2, 0, 0)
  }

  // Crisp subtle hit flinch (replaces the old upward hop)
  if (opts.flinch > 0) {
    const f = Math.min(1, opts.flinch / 0.18)
    torso.rotation.x -= 0.28 * f
    head.rotation.x -= 0.18 * f
  }

  // Trailing cape billow
  if (cape) {
    const billow = walking
      ? 0.58 + Math.sin(walkPhase * 1.1) * 0.14
      : 0.16 + Math.sin(time * 2.1) * 0.07
    cape.rotation.x = billow + (sNorm > 0 ? 0.2 : 0)
  }
}

export function ballista(undead = false) {
  const root = new T.Group()
  const p = new Parts()
  const wood = undead ? 0x453155 : 0x7c5330
  const darkWood = 0x52351e
  const steel = undead ? 0xe5d5bc : 0x8d99a8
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
    if (undead) p.rod(steel, [s * 6, 20, 13], [s * 10, 28, 18], 0.1, 1.8, 'bone')
    p.box(undead ? 0x6e4592 : 0x9a1e1e, s * 7.4, 10.5, 0, 0.9, 6.2, 12, 'cloth')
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

export function animateBallista(
  root: T.Group,
  time: number,
  walking: boolean,
  swing: number,
  yaw: number,
  delta: number,
) {
  const diff = Math.atan2(Math.sin(yaw - root.rotation.y), Math.cos(yaw - root.rotation.y))
  root.rotation.y += diff * (1 - Math.pow(0.75, delta * 60))
  for (const child of root.children) {
    if (child.name === 'wheel' && walking) child.rotation.x = time * 5.2
  }
  const sNorm = swing > 0 ? Math.min(1, swing / 0.32) : 0
  const bowL = root.getObjectByName('bow1')
  const bowR = root.getObjectByName('bow-1')
  const bolt = root.getObjectByName('bolt')
  if (bowL && bowR) {
    const flex = sNorm > 0 ? Math.sin(sNorm * Math.PI) * 0.35 : 0
    bowL.rotation.y = flex
    bowR.rotation.y = -flex
  }
  if (bolt) {
    // Disappear briefly on launch and slide back into place during reload
    bolt.visible = sNorm === 0 || sNorm < 0.55
    bolt.position.z = sNorm > 0 ? -5 + (1 - sNorm) * 7 : 2
  }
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
    p.taperBox(isArch ? 0x26548a : 0x9eaaba, 0, 22.5, -1, 7.2, 8.6, 4.8, 1.15, 1.0, isArch ? 'cloth' : 'metal')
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
      kind === 'priest' || kind === 'sorceress'
        ? fighter('archer', team, 0)
        : fighter('guard', team, 0)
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

export function animateSpecial(
  root: T.Group,
  kind: Kind,
  time: number,
  walking: boolean,
  yaw: number,
  delta: number,
) {
  const diff = Math.atan2(Math.sin(yaw - root.rotation.y), Math.cos(yaw - root.rotation.y))
  root.rotation.y += diff * (1 - Math.pow(0.7, delta * 60))
  const rotor = root.getObjectByName('rotor')
  if (rotor) rotor.rotation.y = time * 24
  const wingL = root.getObjectByName('wing1')
  const wingR = root.getObjectByName('wing-1')
  if (wingL && wingR) {
    const flap = Math.sin(time * (walking ? 9.5 : 5.5)) * 0.55
    wingL.rotation.z = flap
    wingR.rotation.z = -flap
  }
  for (const child of root.children) {
    if (child.name === 'wheel' && walking) child.rotation.x = time * 6
    if (child.name.startsWith('f') || child.name.startsWith('b')) {
      const s = child.name.endsWith('1') ? 1 : -1
      child.rotation.x = walking ? Math.sin(time * 12 + (child.name[0] === 'b' ? Math.PI : 0)) * 0.55 * s : 0
    }
  }
  if (kind === 'elemental') root.rotation.y += Math.sin(time * 2) * 0.01
}
