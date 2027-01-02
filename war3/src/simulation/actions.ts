import { changeRole } from '../factions/roster.ts'
import { distance } from '../navigation.ts'
import { stats } from '../factions/shared.ts'
import { dt, type Entity, enemies, isResource, pos } from './entity.ts'
import { engage } from './combat.ts'
import { bridgeFor } from './movement.ts'
import { tickBuildingProgress, tickQueue } from './production.ts'
import { type Game } from './game.ts'
export function act(game: Game, u: Entity) {
  u.moving = false
  u.cooldown -= dt
  u.frenzy = Math.max(0, u.frenzy - dt)
  if (u.hp > 0 && u.heroClass === 'keeper_of_the_grove')
    u.hp = Math.min(u.max, u.hp + 3 * dt * u.skillRanks[2])
  if (u.hp > 0 && u.undead && u.mobile) {
    for (const h of game.units) {
      if (
        h.team === u.team &&
        h.hp > 0 &&
        h.heroClass === 'death_knight' &&
        h.skillRanks[2] > 0 &&
        distance(h, u) < 200
      ) {
        u.hp = Math.min(u.max, u.hp + 2 * dt * h.skillRanks[2])
        break
      }
    }
  }
  u.flash -= dt
  u.swing -= dt
  for (let i = 0; i < 4; i++) u.skillCds[i] = Math.max(0, u.skillCds[i] - dt)
  u.stunTimer = Math.max(0, u.stunTimer - dt)
  u.slowTimer = Math.max(0, u.slowTimer - dt)
  u.banishTimer = Math.max(0, u.banishTimer - dt)
  u.divineTimer = Math.max(0, u.divineTimer - dt)
  u.innerFireTimer = Math.max(0, u.innerFireTimer - dt)
  u.invisTimer = Math.max(0, u.invisTimer - dt)
  u.polyTimer = Math.max(0, u.polyTimer - dt)
  u.cloudTimer = Math.max(0, u.cloudTimer - dt)
  if (u.avatarTimer > 0 && (u.avatarTimer -= dt) <= 0) {
    u.spellImmune = false
    u.max = Math.max(400, u.max - 300)
    u.hp = Math.min(u.hp, u.max)
  }
  if (u.timedLife > 0 && (u.timedLife -= dt) <= 0) {
    if (u.kind === 'militia') {
      changeRole(u, 'worker')
      u.max = stats.worker[0]
      u.hp = Math.min(u.hp, u.max)
    } else {
      u.hp = 0
      game.effect(u, 'burst', 0.45)
      return
    }
  }
  // Mana regeneration (with Brilliance Aura bonus from nearby Archmage)
  if (u.maxMana > 0) {
    let regen = u.kind === 'hero' ? 1.8 : 1.6
    if (u.team === 0) {
      for (const h of game.heroes) {
        if (h.heroClass === 'archmage' && h.skillRanks[2] > 0 && distance(h, u) < 215) {
          regen += 1.0 * h.skillRanks[2]
          break
        }
      }
    }
    if (u.heroClass === 'lich' || u.heroClass === 'far_seer') regen += 1.5 * u.skillRanks[2]
    u.mana = Math.min(u.maxMana, u.mana + dt * regen)
  }
  if (u.hp <= 0) return
  if (u.manifesting && u.progress > 0) {
    u.hp = Math.min(u.max, u.hp + (dt * 0.8 * u.max) / stats[u.kind][6])
    u.progress = Math.max(0, u.progress - dt)
    if (!u.progress) {
      u.manifesting = false
      game.effect(u, 'soul')
      game.sound('ready')
    }
    return
  }
  if (u.progress || isResource(u)) return
  if (!u.mobile) tickBuildingProgress(game, u)
  if (u.queue.length) tickQueue(game, u)
  if (u.stunTimer > 0 || u.cloudTimer > 0) return
  // Priest auto-Heal / auto-Inner-Fire & Sorceress auto-Slow
  if ((u.team === 0 || (!game.legacy && u.team === 1)) && u.kind === 'priest' && u.cooldown <= 0) {
    if ((u.autoCast?.heal ?? true) && u.mana >= 5) {
      const injured = game.units.find(
        (v) => v.team === u.team && v.mobile && v.hp > 0 && v.hp < v.max && distance(v, u) < 155,
      )
      if (injured) {
        u.mana -= 5
        u.cooldown = 1.25
        injured.hp = Math.min(injured.max, injured.hp + 25)
        game.effect(injured, 'heal', 0.45, '+25')
        return
      }
    }
    if (
      (u.autoCast?.inner_fire ?? false) &&
      u.mana >= 35 &&
      (u.team !== 0 || game.upgrades.priestTrain >= 2)
    ) {
      const isValidTarget = (v: Entity) =>
        v.team === u.team &&
        v.mobile &&
        v.hp > 0 &&
        v.kind !== 'worker' &&
        v.innerFireTimer <= 0 &&
        distance(v, u) < 165
      const ally =
        game.units.find((v) => isValidTarget(v) && v.kind !== 'priest' && v.kind !== 'sorceress') ??
        game.units.find(isValidTarget)
      if (ally) {
        u.mana -= 35
        u.cooldown = 1.25
        ally.innerFireTimer = 60
        game.effect(ally, 'strike', 0.45, 'INNER FIRE')
        return
      }
    }
  }
  if (
    (u.team === 0 || (!game.legacy && u.team === 1)) &&
    u.kind === 'sorceress' &&
    (u.autoCast?.slow ?? true) &&
    u.mana >= 50 &&
    u.cooldown <= 0
  ) {
    const foe = game.units.find(
      (v) => enemies(u, v) && v.mobile && !v.spellImmune && v.slowTimer <= 0 && distance(v, u) < 160,
    )
    if (foe) {
      u.mana -= 50
      u.cooldown = 1.5
      foe.slowTimer = 10
      game.effect(foe, 'haste', 0.45, 'SLOW')
    }
  }
  if (!game.power(u)) return
  if (u.order === 'idle' && u.pending.length) {
    const next = u.pending.shift()!
    if (next.order === 'patrol') u.home = pos(u)
    game.assign(u, next.order, next.p, next.target)
    u.bridge = next.bridge
  }
  if (u.team === 3 && u.order !== 'walk' && distance(u, u.home) > 108) {
    u.focus = undefined
    game.assign(u, 'walk', u.home)
  }
  if (['gather', 'build', 'repair'].includes(u.order)) return game.labor(u)
  if (u.bridge && distance(u, u.bridge) < 28) {
    u.bridge = undefined
    u.dest = undefined
  }
  if (u.order === 'walk') {
    if (u.target) {
      const ally = game.find(u.target)
      if (ally && ally.team === u.team && ally.mobile && ally.id !== u.id) {
        u.goal = pos(ally)
        if (distance(u, ally) > u.r + ally.r + 36) {
          if (!u.bridge) u.bridge = bridgeFor(u, ally)
          game.move(u, u.bridge ?? ally, u.r + ally.r + 28)
        }
        return
      }
      u.target = undefined
    }
    if (game.move(u, u.bridge ?? u.goal!, 7) && !u.bridge) game.assign(u, 'idle')
    return
  }
  engage(game, u)
}
