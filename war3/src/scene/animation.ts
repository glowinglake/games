import * as T from 'three'

import type { Kind } from '../game.ts'
export type ActorRole = 'melee' | 'bow' | 'staff' | 'worker' | 'ballista'

export function actorRole(kind: Kind, team: number, champion: number): ActorRole {
  if (kind === 'ballista') return 'ballista'
  if (kind === 'worker') return 'worker'
  if (kind === 'archer') return team === 1 ? 'staff' : 'bow'
  if (kind === 'hero' && champion === 3) return 'staff'
  return 'melee'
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
  const { hips, torso, head, cape, armR, armL, foreR, foreL, legR, legL, shinR, shinL, cargoGrp, gm, wm } =
    rig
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
    const billow = walking ? 0.58 + Math.sin(walkPhase * 1.1) * 0.14 : 0.16 + Math.sin(time * 2.1) * 0.07
    cape.rotation.x = billow + (sNorm > 0 ? 0.2 : 0)
  }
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
