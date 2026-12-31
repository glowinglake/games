import { wildSide } from '../factions/wild/rosters.ts'
import { rosters } from '../factions/roster.ts'
import type { Faction } from '../factions/types.ts'
import { wildBeast } from './wildBeasts.ts'
import { wildBuilding } from './wildBuildings.ts'
import { wildRole } from './fighter.ts'
import type { View } from '../view.ts'
import type { Entity, Game, Kind } from '../game.ts'
import * as T from 'three'
import { Motion } from './motion.ts'
import { height } from './landscape.ts'
import { clamp } from '../navigation.ts'
import { dt, stats } from '../game.ts'
import { courtBeast } from './court.ts'

import { building } from './buildings.ts'
import {
  actorRole,
  animate,
  animateBallista,
  animateSpecial,
  ballista,
  fighter,
  specialUnit,
  type ActorRole,
} from './actors.ts'

export type Actor = {
  entity: Entity
  motion: Motion
  batched: boolean
  modelKey: string
  model: T.Group
  shadow: T.Mesh
  angle: number
  role: ActorRole
  prevSwing: number
  attackCount: number
  castAnim: number
  flinch: number
  prevHp: number
  cargoKind: 'gold' | 'wood'
}

export function createModel(
  view: View,
  k: Kind,
  team: number,
  champion: number,
  tier = 1,
  heroClass?: string,
  faction: Faction = team === 1 ? 'undead' : 'human',
) {
  const undead = faction === 'undead'
  const key = [k, team, champion, tier, heroClass ?? '', faction].join('/')
  if (!view.models.has(key)) {
    let g: T.Group
    if (wildSide(faction) && k !== 'ballista') {
      if (!rosters[faction][k].mobile) g = wildBuilding(k, faction, tier)
      else if (['knight', 'tank', 'gryphon', 'dragonhawk', 'elemental', 'phoenix', 'copter'].includes(k))
        g = wildBeast(k, faction)
      else g = fighter(k, 0, 0, undefined, faction, heroClass)
    } else if (k === 'ballista') g = ballista(undead, faction)
    else if (undead && ['gryphon', 'dragonhawk', 'copter', 'mortar', 'tank', 'elemental'].includes(k))
      g = courtBeast(k)
    else if (
      undead &&
      ['worker', 'guard', 'archer', 'hero', 'priest', 'sorceress', 'breaker', 'militia', 'phoenix'].includes(
        k,
      )
    ) {
      g = fighter(k === 'phoenix' ? 'guard' : k, team, champion, heroClass ?? k)
      if (k === 'phoenix') g.scale.setScalar(1.62)
      if (k === 'breaker') g.scale.set(1.3, 1.13, 1.3)
    } else if (
      [
        'knight',
        'copter',
        'mortar',
        'tank',
        'gryphon',
        'dragonhawk',
        'elemental',
        'phoenix',
        'priest',
        'sorceress',
        'breaker',
        'militia',
      ].includes(k) ||
      (k === 'hero' && heroClass === 'archmage')
    ) {
      g = specialUnit(k, heroClass, undead)
    } else if (['worker', 'guard', 'archer', 'hero'].includes(k)) {
      const mappedChamp =
        heroClass === 'mountain_king'
          ? 1
          : heroClass === 'blood_mage'
            ? 3
            : heroClass === 'paladin'
              ? 0
              : champion
      g = fighter(k, team === 1 ? 0 : team, mappedChamp)
    } else {
      g = building(k, undead, tier)
    }
    view.models.set(key, g)
  }
  const clone = view.models.get(key)!.clone()
  const banner = clone.getObjectByName('banner') as T.Mesh | undefined
  if (banner) banner.geometry = banner.geometry.clone()
  return clone
}

export function updateActor(
  view: View,
  game: Game,
  u: Entity,
  time: number,
  delta: number,
  heroCast: boolean,
) {
  const champion = u.kind === 'hero' ? game.history.champion : 0
  const modelKey = [u.kind, u.team, champion, u.tier, u.heroClass ?? '', u.faction].join('/')
  let a = view.actors.get(u.id)
  if (!a || a.modelKey !== modelKey) {
    if (a) {
      view.scene.remove(a.model, a.shadow)
      if (a.entity.kind === 'keep') {
        const flag = a.model.getObjectByName('banner') as T.Mesh | undefined
        flag?.geometry.dispose()
      }
    }
    const model = createModel(view, u.kind, u.team, champion, u.tier, u.heroClass, u.faction)
    const angle = u.team === 1 ? -0.85 : 0.56
    const batched = u.kind === 'worker' || u.kind === 'guard' || u.kind === 'archer'
    a = {
      model,
      entity: u,
      modelKey,
      motion: a?.motion ?? new Motion(u, game.tick),
      batched,
      shadow: view.shadow.clone(),
      angle,
      role: wildSide(u.faction)
        ? wildRole(u.kind, u.heroClass)
        : u.undead && ['priest', 'sorceress', 'winter', 'sexton'].includes(u.heroClass ?? u.kind)
          ? 'staff'
          : u.heroClass === 'harrier'
            ? 'bow'
            : actorRole(u.kind, u.team === 3 ? 3 : 0, champion),
      prevSwing: 0,
      attackCount: 0,
      castAnim: 0,
      flinch: 0,
      prevHp: u.hp,
      cargoKind: 'gold',
    }
    model.rotation.y = u.mobile ? angle : 0
    view.actors.set(u.id, a)
    if (!a.batched) view.scene.add(model)
    view.scene.add(a.shadow)
  }
  const { model, shadow } = a
  model.visible = shadow.visible = view.menu || game.visible(u)
  if (!model.visible) return
  const elapsed = view.menu ? 0 : clamp(time - game.time, 0, dt)
  const sample = a.motion.sample(u, game.tick, elapsed / dt)
  let x = sample.x,
    z = sample.y
  const t = time + u.id * 2.3
  if (view.menu && u.kind === 'worker') {
    const node = game.find(u.target)!,
      keep = game.units.find((v) => v.kind === 'keep' && v.team === u.team)!
    const travel = 0.51 + 0.24 * Math.sin(t * 0.84)
    x = keep.x + (node.x - keep.x) * travel
    z = keep.y + (node.y - keep.y) * travel + Math.cos(u.id) * 11
    a.angle = Math.atan2(node.x - keep.x, node.y - keep.y) + (Math.cos(t * 0.84) < 0 ? Math.PI : 0)
  }
  const baseY = height(x, z)
  const flyLift = u.flying ? 46 + Math.sin(t * 2.8) * 2.8 : -0.3
  model.position.set(x, baseY + flyLift, z)
  shadow.position.set(x, baseY + 0.8, z)
  shadow.scale.set(u.r * (u.flying ? 2.8 : 3.35), 1, u.r * (u.flying ? 2.2 : 2.65))
  if (u.kind === 'hero' && u.avatarTimer > 0) model.scale.setScalar(1.62)
  else if (u.kind === 'hero') model.scale.setScalar(u.heroClass === 'archmage' ? 1.0 : 1.24)
  if (u.mobile) {
    if (u.swing > a.prevSwing + 0.1) a.attackCount++
    a.prevSwing = u.swing
    if (u.hp < a.prevHp) a.flinch = 0.18
    a.prevHp = u.hp
    a.flinch = Math.max(0, a.flinch - delta)
    if (u.kind === 'hero' && heroCast) a.castAnim = 0.45
    a.castAnim = Math.max(0, a.castAnim - delta)
    if (u.kind === 'worker' && u.order === 'gather') {
      const node = game.find(u.target)
      if (node) a.cargoKind = node.kind === 'grove' ? 'wood' : 'gold'
    }
    const target = u.moving ? u.route[0] : game.find(u.focus ?? u.target)
    if (!view.menu && target) a.angle = Math.atan2(target.x - u.x, target.y - u.y)
    const swing = u.kind === 'worker' ? u.swing : u.swing - elapsed
    if (u.kind === 'ballista') {
      animateBallista(model, t, u.moving, swing, a.angle, delta)
    } else if (
      (u.kind === 'phoenix' && !u.undead) ||
      ['knight', 'copter', 'tank', 'gryphon', 'dragonhawk', 'elemental'].includes(u.kind) ||
      (u.kind === 'mortar' && !wildSide(u.faction)) ||
      (u.kind === 'hero' && u.heroClass === 'archmage')
    ) {
      animateSpecial(model, u.kind, t, u.moving, a.angle, delta)
    } else {
      animate(model, t, u.moving || (view.menu && u.kind === 'worker'), swing, a.angle, {
        delta,
        role: a.role,
        attackCount: a.attackCount,
        castAnim: a.castAnim,
        flinch: a.flinch,
        cargo: u.cargo,
        cargoKind: a.cargoKind,
      })
    }
    if (a.batched) view.instances.add(model)
  } else {
    model.scale.y = u.progress ? 1 - (0.85 * u.progress) / stats[u.kind][6] : 1
    if (u.kind === 'keep') {
      const flag = model.getObjectByName('banner') as T.Mesh | undefined
      if (flag) {
        const v = flag.geometry.attributes.position
        for (let i = 0; i < v.count; i++) v.setZ(i, 0.21 * v.getX(i) * Math.sin(t * 4 + v.getX(i) * 0.33))
        v.needsUpdate = true
        flag.geometry.computeVertexNormals()
      }
    }
    if (u.kind === 'mill') {
      const wheel = model.getObjectByName(u.undead ? 'courtWheel' : 'wheel')
      if (wheel) wheel.rotation[u.undead ? 'z' : 'x'] = t * 1.4
    }
    if ((u.undead || wildSide(u.faction)) && (u.kind === 'altar' || u.kind === 'farm')) {
      const relic = model.getObjectByName('relic')
      if (relic) {
        relic.position.y = (u.kind === 'farm' ? 27 : 46) + Math.sin(t * 2.4) * 3
        relic.rotation.y = Math.sin(t) * 0.42
      }
    }
    if ((u.kind === 'tower' && u.undead) || u.kind === 'arcane_tower') {
      const crystal = model.getObjectByName('crystal')
      if (crystal) {
        crystal.position.y = (u.kind === 'arcane_tower' ? 66 : 74) + Math.sin(t * 2.2) * 3.0
        crystal.rotation.y = t * 1.1
      }
    }
  }
}
