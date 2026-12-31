import { battleRite } from './wild.ts'
import { skillsFor, type AbilityId } from '../factions/abilities.ts'
import { changeRole } from '../factions/roster.ts'
import { distance, type Point } from '../navigation.ts'
import { stats } from '../factions/shared.ts'
import { type Entity, enemies } from './entity.ts'
import { callShades } from './abilities.ts'
import { type Game } from './game.ts'
export function castUnitAbility(
  game: Game,
  ids: number[],
  ability: AbilityId,
  p?: Point,
  targetId?: number,
  team: 0 | 1 = 0,
): string {
  const units = [...new Set(ids)]
    .map((id) => game.find(id))
    .filter(
      (u): u is Entity =>
        !!u && u.team === team && !u.progress && !u.stunTimer && !u.polyTimer && skillsFor(u).has(ability),
    )
  if (!units.length) return 'invalid'
  const spec = skillsFor(units[0]).get(ability)!
  const { research, range, cd, index, mana, souls, radius } = spec
  if (team && !spec.reserve) return 'invalid'
  if (research && game.upgrades[research[0]] < research[1]) return 'research'
  const ready = units.filter((u) => u.mana >= mana && (!cd || !u.skillCds[index]))
  if (!ready.length) return 'cooldown'
  if (game.reserve[team] < spec.reserve) return 'reserve'
  if (game.souls[team] < souls) return 'souls'
  const target = game.find(targetId)
  if (spec.target === 'point' && !p) return 'invalid'
  if (
    spec.target === 'enemy' &&
    (!target || !enemies(ready[0], target) || (!target.mobile && ability !== 'spell_steal'))
  )
    return 'invalid'
  if (spec.target === 'ally' && (!target || target.team !== team || !target.mobile)) return 'invalid'
  const aim = spec.target === 'point' ? p : target
  const caster = ready.find((u) => !range || !aim || distance(u, aim) <= range)
  if (!caster) return 'range'
  if (target?.spellImmune && ['slow', 'polymorph'].includes(ability)) return 'invalid'
  if (ability === 'feast') {
    const injured = ready.filter((u) => u.hp < u.max)
    if (!injured.length) return 'invalid'
    for (const u of injured) {
      if (game.souls[team] < souls) break
      game.souls[team] -= souls
      u.skillCds[index] = cd
      u.hp = Math.min(u.max, u.hp + 100)
      game.effect(u, 'soul', 0.6, '+')
    }
    game.sound('soul')
    return ''
  }
  game.souls[team] -= souls
  game.reserve[team] -= spec.reserve
  caster.mana -= mana
  if (cd) caster.skillCds[index] = cd
  switch (ability) {
    case 'drums':
    case 'totem':
    case 'dew':
    case 'thorns':
      battleRite(game, caster, ability, p ?? caster, radius)
      break
    case 'wail': {
      for (const foe of game.units)
        if (
          enemies(caster, foe) &&
          foe.mobile &&
          !foe.spellImmune &&
          !foe.divineTimer &&
          distance(foe, caster) < radius
        ) {
          foe.stunTimer = Math.max(foe.stunTimer, 2)
          game.damage(foe, 45, 'Magic', true)
        }
      game.effect(caster, 'soul', 0.8)
      game.sound('soul')

      break
    }
    case 'raise':
      callShades(game, caster, 2, 30)
      game.sound('soul')
      break
    case 'call_to_arms':
      for (const u of units) {
        if (u.kind !== 'worker') continue
        changeRole(u, 'militia')
        u.max = stats.militia[0]
        u.hp = Math.min(u.max, u.hp + 124)
        u.timedLife = 45
        u.cargo = false
        game.assign(u, 'idle')
        game.effect(u, u.undead ? 'soul' : 'haste', 0.6, u.undead ? '✦' : 'MILITIA')
      }
      game.sound('haste')
      break
    case 'back_to_work':
      for (const u of units) {
        if (u.kind !== 'militia') continue
        changeRole(u, 'worker')
        u.max = stats.worker[0]
        u.hp = Math.min(u.hp, u.max)
        u.timedLife = 0
        game.assign(u, 'idle')
      }
      break
    case 'defend':
      for (const u of units) if (u.kind === 'guard') u.defending = !u.defending

      break
    case 'heal':
      target!.hp = Math.min(target!.max, target!.hp + 25)
      game.effect(target!, 'heal', 0.55, '+25')
      game.sound('heal')
      break
    case 'dispel':
      for (const u of game.units)
        if (distance(u, p!) < radius) {
          u.slowTimer = u.banishTimer = u.polyTimer = 0
          if (enemies(caster, u) && u.timedLife > 0) game.damage(u, 200, 'Magic', true)
        }
      game.effect(p!, 'heal', 0.75, 'DISPEL')
      game.sound('heal')
      break
    case 'inner_fire':
      target!.innerFireTimer = 60
      game.effect(target!, 'strike', 0.65, 'INNER FIRE')
      game.sound('haste')
      break
    case 'slow':
      target!.slowTimer = 15
      game.effect(target!, 'haste', 0.6, 'SLOW')
      break
    case 'invis':
      target!.invisTimer = 30
      game.effect(target!, 'haste', 0.7, 'INVIS')
      break
    case 'polymorph':
      target!.polyTimer = 15
      target!.stunTimer = Math.max(target!.stunTimer, 15)
      game.effect(target!, 'haste', 0.8, 'SHEEP')
      break
    case 'spell_steal':
      game.damage(target!, 35 + game.upgrades.controlMagic * 25, 'Magic', true)
      caster.innerFireTimer = 25
      game.effect(caster, 'haste', 0.65, 'STEAL')
      break
    case 'flare':
    case 'cloud':
      game.zones.push({
        x: p!.x,
        y: p!.y,
        kind: ability,
        team: 0,
        r: radius,
        life: 15,
        total: 15,
        tickAcc: 0,
        dmg: 0,
      })
      game.effect(p!, ability === 'flare' ? 'heal' : 'haste', 0.9, ability.toUpperCase())
      game.sound(ability === 'flare' ? 'ready' : 'haste')
      break
    case 'shackles':
      target!.stunTimer = Math.max(target!.stunTimer, 6)
      game.damage(target!, 120, 'Magic', true)
      game.effect(caster, 'bolt', 0.4, 'SHACKLE', target, 46)
      break
  }
  return ''
}
