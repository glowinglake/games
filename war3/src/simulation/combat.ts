import { earn } from './wild.ts'
import { unitsById } from '../factions/roster.ts'
import { distance } from '../navigation.ts'
import { soulCap } from '../factions/undead/index.ts'
import { HERO_DEFS, armorFactor, damageMultiplier, type AttackType } from '../factions/index.ts'
import { stats, unitMeta } from '../factions/shared.ts'
import { type Entity, enemies, pos } from './entity.ts'
import { bridgeFor } from './movement.ts'
import { type Game } from './game.ts'
export function canAttack(u: Entity, v: Entity) {
  if (!v.flying) return true
  if (u.heroClass && HERO_DEFS[u.heroClass].ranged) return true
  return unitsById[u.unitId].hitsAir || (u.kind === 'hero' && u.items.some((s) => s?.id === 'orb_fire'))
}
export function reach(game: Game, u: Entity) {
  if (u.kind === 'hero') {
    if (u.heroClass === 'priestess_of_the_moon')
      return HERO_DEFS.priestess_of_the_moon.reach + 20 * u.skillRanks[2]
    if (u.heroClass) return HERO_DEFS[u.heroClass].reach
    return game.history.champion === 3 ? 115 : stats.hero[2]
  }
  if (u.kind === 'archer' && u.team === 0 && game.upgrades.longRifles > 0)
    return unitsById[u.unitId].reach + 45
  return unitsById[u.unitId].reach
}
export function power(game: Game, u: Entity): number {
  let base: number = game.legacy ? stats[u.kind][1] : unitsById[u.unitId].damage
  if (u.kind === 'hero') {
    const def = HERO_DEFS[u.heroClass ?? 'paladin']
    base =
      (u.heroClass ? def.dmg : stats.hero[1]) +
      (u.level - 1) * Math.round(def.strPerLv + 2) +
      (u.avatarTimer > 0 ? 20 : 0) +
      (u.items.some((s) => s?.id === 'orb_fire') ? 10 : 0)
    if (!u.heroClass && game.history.champion === 2) base += 8
  } else if (u.team === 0) {
    if (['guard', 'knight', 'militia'].includes(u.kind)) base += game.upgrades.meleeAtk * 3
    if (['archer', 'mortar', 'copter', 'tank'].includes(u.kind)) base += game.upgrades.rangedAtk * 3
    if (u.kind === 'elemental') base += (u.level - 1) * 8
  }
  if (u.undead && !game.legacy) {
    if (u.unitId === 'skeleton_warrior') base = unitsById[u.unitId].damage + Math.min(7, u.level)
    if (u.kind === 'breaker' && !u.team) base += game.upgrades.controlMagic * 7
  }
  if (u.heroClass === 'shadow_hunter') base += 6 * u.skillRanks[2]
  // Trueshot Aura from nearby allied Priestess of the Moon
  if (u.mobile && unitsById[u.unitId].reach > 45) {
    for (const h of game.units) {
      if (
        h.team === u.team &&
        h.hp > 0 &&
        h.heroClass === 'priestess_of_the_moon' &&
        h.skillRanks[2] > 0 &&
        distance(h, u) < 200
      ) {
        base += h.skillRanks[2] * 3
        break
      }
    }
  }
  if (u.innerFireTimer > 0) base = Math.round(base * 1.1)
  return base
}
export function armorOf(game: Game, u: Entity) {
  let a = unitMeta[u.kind].armor
  if (u.kind === 'hero') {
    if (u.heroClass) a = HERO_DEFS[u.heroClass].armor
    a += Math.floor((u.level - 1) * 0.5)
    if (u.avatarTimer > 0) a += 5
  } else if (u.team === 0) {
    if (!u.mobile) a += game.upgrades.masonry
    else if (['guard', 'knight', 'copter', 'tank', 'militia'].includes(u.kind))
      a += game.upgrades.plateArmor * 2
    else if (['archer', 'mortar', 'gryphon', 'dragonhawk'].includes(u.kind))
      a += game.upgrades.leatherArmor * 2
  }
  if (u.heroClass === 'crypt_lord' || u.heroClass === 'demon_hunter') {
    if (u.skillRanks[2] > 0) a += 2 * u.skillRanks[2] + 1
  }
  if (u.innerFireTimer > 0) a += 5
  // Devotion Aura from nearby allied Paladins
  if (u.team === 0 && u.mobile) {
    for (const h of game.heroes) {
      if (h.heroClass === 'paladin' && h.skillRanks[2] > 0 && distance(h, u) < 200) {
        a += h.skillRanks[2] * 2
        break
      }
    }
  }
  return a
}
export function damage(game: Game, u: Entity, n: number, attackType: AttackType = '', isSpell = false) {
  if (u.hp <= 0 || u.divineTimer > 0) return
  if (isSpell && u.spellImmune) return
  let mult = 1
  if (!isSpell && attackType) {
    mult = damageMultiplier(attackType, unitMeta[u.kind].armorType) * armorFactor(game.armorOf(u))
    if (u.defending && attackType === 'Piercing') mult *= 0.5
  }
  if (u.banishTimer > 0 && (attackType === 'Magic' || isSpell)) mult *= 1.66
  const dealt = Math.max(1, n * mult)
  u.hp -= dealt
  u.flash = 0.15
  if (u.team === 0 && (!game.lastAlert || game.tick - game.lastAlert.tick >= 160)) {
    game.lastAlert = { x: u.x, y: u.y, tick: game.tick, kind: 'attack' }
    game.message = 'underAttack'
  }
  if (u.hp > 0) return
  game.effect(u, 'burst', 0.65)
  if (
    (game.undead || game.rival === 'undead') &&
    !game.legacy &&
    u.mobile &&
    !u.flying &&
    !u.timedLife &&
    !unitsById[u.unitId].summoned
  ) {
    const side = game.undead ? 0 : 1
    if (
      game.souls[side] < soulCap &&
      game.units.some((v) => v.team === side && v.hp > 0 && !v.progress && distance(v, u) < 240)
    ) {
      game.souls[side]++
      if (side === 0) game.effect(u, 'soul', 0.7, '+1 ✦')
    }
  }
  if (u.team === 0 && u.mobile && u.kind !== 'hero' && u.timedLife === 0) {
    game.deadAllies.unshift({ kind: u.kind, x: u.x, y: u.y })
    if (game.deadAllies.length > 24) game.deadAllies.pop()
  }
  if (u.team === 1 || u.team === 3) {
    game.kills++
    const xpGain = u.team === 3 ? 35 : u.mobile ? 25 : 50
    game.awardXp(xpGain)
    if (u.team === 3 && !game.units.some((v) => v.camp === u.camp && v.hp > 0)) {
      game.gold += 120
      game.addItem('hp_potion', 1)
      game.addItem('mp_potion', 1)
      game.message = 'camp'
      game.effect(u, 'mine', 1.8, '+120')
    }
  }
  if (u.kind === 'hero' && u.team === 0) {
    const hc = u.heroClass ?? game.chosenHero
    game.heroRecords.set(hc, {
      level: u.level,
      xp: u.xp,
      points: u.points,
      skillRanks: [...u.skillRanks] as [number, number, number, number],
      items: u.items.map((s) => (s ? { ...s } : null)),
      dead: true,
      maxMana: u.maxMana,
      maxHp: u.max - (u.avatarTimer > 0 ? 300 : 0),
    })
    game.heroDead = game.heroes.length <= (game.legacy ? 1 : 0)
    game.message = 'heroDead'
  }
  if (u.kind === 'keep') game.result = u.team ? 'win' : 'loss'
}
export function engage(game: Game, u: Entity) {
  let t = game.find(u.order === 'attack' ? u.target : u.focus)
  if (t && !game.canAttack(u, t)) t = undefined
  if (u.order === 'attack' && !t) {
    game.assign(u, 'idle')
    return
  }
  const reach = game.reach(u)
  const sight = u.team === 3 ? 87 : u.order === 'hold' || !u.mobile ? reach : Math.max(110, reach + 16)
  if (t && u.order !== 'attack' && distance(u, t) > sight + t.r + 20) t = undefined
  if (!t) {
    let min = Infinity
    for (const v of game.units)
      if (enemies(u, v) && v.hp > 0 && game.canAttack(u, v)) {
        const d = distance(u, v) - v.r
        const priority = d + (v.mobile ? 0 : 45)
        if (d <= sight && priority < min) {
          min = priority
          t = v
        }
      }
    u.focus = t?.id
  }
  if (t) {
    if (distance(u, t) <= reach + t.r) {
      u.facing = t.x >= u.x ? 1 : -1
      if (u.cooldown <= 0) {
        const interval =
          u.kind === 'hero' && u.heroClass
            ? HERO_DEFS[u.heroClass].attackInterval
            : u.kind === 'ballista' || u.kind === 'mortar'
              ? 2.4
              : u.kind === 'cannon_tower'
                ? 2.0
                : 1.25
        u.cooldown =
          interval * (u.frenzy > 0 || (!u.team && game.haste > 0) ? 0.6 : 1) * (u.slowTimer > 0 ? 1.45 : 1)
        u.swing = 0.3
        u.invisTimer = 0
        const atkType = unitMeta[u.kind].attackType
        let dmg = game.power(u) * (u.kind === 'ballista' && !t.mobile ? 4 : 1)
        if (
          u.heroClass === 'blademaster' &&
          u.skillRanks[2] > 0 &&
          (game.tick * 13 + u.id * 29) % 100 < 20
        ) {
          dmg *= 1 + u.skillRanks[2]
          game.effect(t, 'strike', 0.45, 'CRIT!')
        }
        game.effect(
          u,
          u.undead && reach > 80 ? 'soul' : reach > 80 ? 'bolt' : 'hit',
          0.21,
          undefined,
          t,
          u.flying ? 48 : u.mobile ? 19 : u.team === 1 ? 70 : 50,
        )
        if (u.faction === 'orc' && u.mobile && enemies(u, t) && !t.mobile && !t.divineTimer) {
          if (u.team) game.enemyGold += 2
          else game.gold += 2
          earn(game, u.team)
        }
        if (u.heroClass === 'tauren_chieftain' && t.mobile && !t.divineTimer)
          u.hp = Math.min(u.max, u.hp + 6 * u.skillRanks[2])
        if (u.heroClass === 'warden' && t.mobile && !t.divineTimer && !t.spellImmune)
          t.slowTimer = Math.max(t.slowTimer, 1.5 * u.skillRanks[2])
        game.damage(t, dmg, atkType)
        // Spiked Carapace / Thorns Aura melee damage reflection
        if (
          u.mobile &&
          reach <= 45 &&
          t.mobile &&
          (t.heroClass === 'crypt_lord' || t.heroClass === 'keeper_of_the_grove') &&
          t.skillRanks[2] > 0
        ) {
          game.damage(u, 8 * t.skillRanks[2], 'Magic', true)
        }
        if (u.undead && !game.legacy && t.mobile && !t.divineTimer) {
          if (u.heroClass === 'dreadlord' && u.skillRanks[2] > 0) {
            u.hp = Math.min(u.max, u.hp + 6 * u.skillRanks[2])
          } else if (u.mobile && reach <= 45) {
            const aura = game.units.find(
              (h) =>
                h.team === u.team &&
                h.hp > 0 &&
                h.heroClass === 'dreadlord' &&
                h.skillRanks[2] > 0 &&
                distance(h, u) < 200,
            )
            if (aura) u.hp = Math.min(u.max, u.hp + 6 * aura.skillRanks[2])
          }
          const { drain, frost } = unitsById[u.unitId]
          if (drain) u.hp = Math.min(u.max, u.hp + drain)
          if (frost && !t.spellImmune) t.slowTimer = Math.max(t.slowTimer, frost)
        }
        // Special on-hit mechanics
        if (unitsById[u.unitId].splash) {
          for (const s of game.units)
            if (s !== t && enemies(u, s) && !s.flying && distance(s, t) < 52)
              game.damage(s, dmg * 0.45, atkType)
        }
        if (u.team === 0 && u.kind === 'copter' && game.upgrades.flak > 0 && t.flying) {
          for (const s of game.units)
            if (s !== t && enemies(u, s) && s.flying && distance(s, t) < 60)
              game.damage(s, dmg * 0.5, atkType)
        }
        if (u.team === 0 && u.kind === 'tank' && game.upgrades.barrage > 0) {
          for (const s of game.units)
            if (s !== t && enemies(u, s) && distance(s, u) < 120) game.damage(s, 14, 'Piercing')
        }
        if (u.team === 0 && u.kind === 'gryphon' && game.upgrades.stormHammers > 0) {
          const bounce = game.units.find((s) => s !== t && enemies(u, s) && distance(s, t) < 75)
          if (bounce) game.damage(bounce, dmg * 0.5, 'Magic')
        }
        if (u.kind === 'breaker' || u.kind === 'arcane_tower') {
          if (t.maxMana > 0) t.mana = Math.max(0, t.mana - 20)
          if (t.timedLife > 0) game.damage(t, 20, 'Magic', true)
        }
        if (u.kind === 'hero' && u.heroClass === 'mountain_king' && u.skillRanks[2] > 0) {
          const chance = 15 + u.skillRanks[2] * 10
          if ((game.tick * 17 + u.id * 31) % 100 < chance) {
            game.damage(t, 25, 'Hero', true)
            if (!t.spellImmune) t.stunTimer = Math.max(t.stunTimer, 1.5)
            game.effect(t, 'strike', 0.45, 'BASH')
          }
        }
        if (u.kind === 'hero' && u.items.some((s) => s?.id === 'orb_fire')) {
          for (const s of game.units)
            if (s !== t && enemies(u, s) && distance(s, t) < 55) game.damage(s, 10, 'Magic', true)
        }
        game.sound('hit')
      }
    } else if (u.mobile && u.order !== 'hold') game.move(u, t, reach + t.r)
  } else if (u.order === 'march') {
    if (u.target) {
      const ally = game.find(u.target)
      if (ally && ally.team === u.team && ally.mobile && ally.id !== u.id) {
        u.goal = pos(ally)
        if (distance(u, ally) <= u.r + ally.r + 36) game.assign(u, 'idle')
        else {
          if (!u.bridge) u.bridge = bridgeFor(u, ally)
          game.move(u, u.bridge ?? ally, u.r + ally.r + 28)
        }
        return
      }
      u.target = undefined
    }
    if (game.move(u, u.bridge ?? u.goal!, 9) && !u.bridge) game.assign(u, 'idle')
  } else if (u.order === 'patrol') {
    if (game.move(u, u.bridge ?? u.goal!, 9) && !u.bridge) {
      const oldGoal = u.goal!
      u.goal = pos(u.home)
      u.home = pos(oldGoal)
      u.dest = undefined
    }
  } else if ((u.team === 1 || u.team === 3) && u.mobile && distance(u, u.home) > 50) game.move(u, u.home, 12)
}
