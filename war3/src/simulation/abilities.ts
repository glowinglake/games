import { wildSide } from '../factions/wild/rosters.ts'
import { castWild } from './wild.ts'
import { unitsById } from '../factions/roster.ts'
import { distance, type Point } from '../navigation.ts'
import { ritualRadius } from '../factions/undead/index.ts'
import { HERO_DEFS } from '../factions/index.ts'
import { dt, type Command, type Entity, cost, enemies, pos } from './entity.ts'
import { sendToRally } from './movement.ts'
import { type Game } from './game.ts'
export function castHeroSpell(
  game: Game,
  h: Entity,
  slot: 0 | 1 | 2 | 3,
  p: Point,
  targetId?: number,
): string {
  const def = HERO_DEFS[h.heroClass ?? 'paladin'].spells[slot]
  if (def.passive) return 'invalid'
  const rank = h.skillRanks[slot]
  if (rank <= 0) return 'invalid'
  if (h.skillCds[slot] > 0 || h.mana < def.mana) return 'cooldown'
  const target = targetId ? game.find(targetId) : undefined
  if (
    h.faction === 'human' &&
    def.range > 0 &&
    def.targeted !== 'none' &&
    distance(h, target ?? p) > def.range + (target?.r ?? 0)
  )
    return 'range'
  if (h.faction !== 'human' && (h.stunTimer > 0 || h.polyTimer > 0)) return 'invalid'
  if (h.faction !== 'human' && def.targeted === 'point' && distance(h, p) > def.range) return 'range'
  // Resolve fallbacks and all rejection paths before paying the cast cost.
  const lightTarget =
    def.id === 'holy_light'
      ? (target ?? game.units.find((v) => v.team === 0 && v.mobile && v.hp < v.max && distance(v, p) < 40))
      : undefined
  const destination =
    def.id === 'mass_teleport'
      ? (game.units.find((u) => u.team === 0 && !u.mobile && distance(u, p) < 140) ??
        game.units.find((u) => u.team === 0 && u.kind === 'keep'))
      : undefined
  if (def.id === 'holy_light' && !lightTarget) return 'invalid'
  if (def.id === 'mass_teleport' && !destination) return 'invalid'
  if (
    def.targeted === 'enemy' &&
    (!target || !enemies(h, target) || (def.id !== 'storm_bolt' && target.spellImmune))
  )
    return 'invalid'
  h.mana -= def.mana
  h.skillCds[slot] = def.cd
  if (wildSide(h.faction)) {
    castWild(game, h, def.id, def.targeted === 'none' ? h : p, rank)
    return ''
  }
  if (h.undead) {
    const center = def.targeted === 'none' ? h : p
    const radius = ritualRadius(def.id)
    const foes = game.units.filter((v) => v.hp > 0 && enemies(h, v) && distance(v, center) < radius + v.r)
    const allies = game.units.filter(
      (v) => v.team === h.team && v.hp > 0 && v.mobile && distance(v, center) < radius,
    )
    switch (def.id) {
      case 'reap':
        for (const v of foes) {
          game.damage(v, 25 + 35 * rank, 'Magic', true)
          if (v.mobile && !v.spellImmune && !v.divineTimer) h.hp = Math.min(h.max, h.hp + rank * 18)
        }
        break
      case 'ribcage':
        for (const v of allies) v.innerFireTimer = Math.max(v.innerFireTimer, 2 + rank * 3)
        break
      case 'legion':
        callShades(game, h, 5, 40)
        break
      case 'rime':
        for (const v of foes) {
          game.damage(v, 30 + rank * 35, 'Magic', true)
          if (!v.spellImmune && v.mobile) v.slowTimer = Math.max(v.slowTimer, 4)
        }
        break
      case 'fetters':
        for (const v of foes) if (v.mobile && !v.spellImmune) v.stunTimer = Math.max(v.stunTimer, rank)
        break
      case 'longnight':
        game.zones.push({
          ...pos(p),
          kind: 'blizzard',
          team: h.team,
          r: radius,
          life: 7.05,
          total: 7.05,
          dmg: 55,
          tickAcc: 0,
        })
        break
      case 'kindle':
        callShades(game, h, rank, 24 + h.skillRanks[2] * 6)
        break
      case 'lantern':
        for (const v of allies) v.hp = Math.min(v.max, v.hp + 30 + 55 * rank)
        break
      case 'titan':
        callShades(game, h, 1, 60 + h.skillRanks[2] * 6, true)
        break
      case 'volley':
        for (const v of foes) game.damage(v, 25 + 30 * rank, 'Hero', true)
        break
      case 'raven':
        game.zones.push({
          ...pos(p),
          kind: 'flare',
          team: h.team,
          r: radius,
          life: 6 + 6 * rank,
          total: 6 + 6 * rank,
          dmg: 0,
          tickAcc: 0,
        })
        break
      case 'eclipse':
        for (const v of foes) {
          game.damage(v, 180, 'Magic', true)
          if (!v.mobile) v.cloudTimer = 14
        }
        break
    }
    const kind =
      h.heroClass === 'winter'
        ? 'frost'
        : def.id === 'volley'
          ? 'volley'
          : h.heroClass === 'harrier'
            ? 'eclipse'
            : 'soul'
    game.effects.push({ ...pos(center), kind, life: 0.95, total: 0.95, radius })
    game.sound('soul')
    return ''
  }
  switch (def.id) {
    case 'holy_light': {
      const t = lightTarget!
      const amt = rank * 200
      if (t.team === 0) t.hp = Math.min(t.max, t.hp + amt)
      else game.damage(t, amt * 0.5, 'Hero', true)
      game.effect(t, 'heal', 0.85, t.team === 0 ? '+' + amt : '-' + Math.round(amt * 0.5))
      game.sound('heal')
      break
    }
    case 'divine_shield': {
      h.divineTimer = rank * 15
      game.effect(h, 'haste', 0.9, 'SHIELD')
      game.sound('heal')
      break
    }
    case 'resurrection': {
      const revived = game.deadAllies.splice(0, 6)
      for (const d of revived) {
        const u = game.spawn(d.kind, 0, h.x + (d.x % 40) - 20, h.y + (d.y % 40) - 20)
        game.effect(u, 'heal', 1.1, '↑')
      }
      for (const u of game.units) if (u.team === 0 && u.mobile && distance(u, h) < 185) u.hp = u.max
      game.effect(h, 'heal', 1.2, 'RESURRECT')
      game.sound('heal')
      break
    }
    case 'blizzard': {
      game.zones.push({
        x: p.x,
        y: p.y,
        kind: 'blizzard',
        team: 0,
        r: 82,
        life: 5,
        total: 5,
        tickAcc: 0,
        dmg: 20 + rank * 15,
      })
      game.effect(p, 'haste', 1.0, 'BLIZZARD')
      game.sound('strike')
      break
    }
    case 'water_elemental': {
      const el = game.spawn('elemental', 0, h.x + 24, h.y + 20)
      el.max = el.hp = 320 + rank * 100
      el.timedLife = 45
      el.level = rank
      game.effect(el, 'haste', 0.9, 'SUMMON')
      game.sound('ready')
      break
    }
    case 'mass_teleport': {
      const dest = destination!
      const group = game.units.filter((u) => u.team === 0 && u.mobile && distance(u, h) < 150)
      for (const u of group) {
        const spot = u.flying
          ? { x: dest.x + 22, y: dest.y + 62 }
          : game.nav.nearest({ x: dest.x + (u === h ? 0 : 28), y: dest.y + 72 })
        u.x = spot.x
        u.y = spot.y
        game.assign(u, 'idle')
        game.effect(u, 'haste', 0.7)
      }
      game.sound('haste')
      break
    }
    case 'storm_bolt': {
      const victim = target!
      const dmg = [0, 100, 210, 325][rank]
      game.damage(victim, dmg, 'Hero', true)
      if (!victim.spellImmune) victim.stunTimer = Math.max(victim.stunTimer, 3)
      game.effect(h, 'bolt', 0.25, undefined, victim, 24)
      game.effect(victim, 'strike', 0.7, 'STUN')
      game.sound('strike')
      break
    }
    case 'thunder_clap': {
      const dmg = 20 + rank * 40
      for (const u of game.units)
        if (enemies(h, u) && !u.flying && distance(u, h) < 110 + u.r) {
          game.damage(u, dmg, 'Hero', true)
          if (!u.spellImmune) u.slowTimer = Math.max(u.slowTimer, 5)
        }
      game.effect(h, 'strike', 0.85, 'CLAP')
      game.sound('strike')
      break
    }
    case 'avatar': {
      h.avatarTimer = 20
      h.spellImmune = true
      h.max += 300
      h.hp += 300
      game.effect(h, 'strike', 1.1, 'AVATAR')
      game.sound('haste')
      break
    }
    case 'flame_strike': {
      game.zones.push({
        x: p.x,
        y: p.y,
        kind: 'flame_strike',
        team: 0,
        r: 86,
        life: 5,
        total: 5,
        tickAcc: 0,
        dmg: 15 + rank * 30,
      })
      game.effect(p, 'strike', 1.1, 'FLAME')
      game.sound('strike')
      break
    }
    case 'banish': {
      const victim = target!
      victim.banishTimer = 4 + rank * 2
      victim.slowTimer = Math.max(victim.slowTimer, victim.banishTimer)
      game.effect(victim, 'haste', 0.8, 'BANISH')
      game.sound('haste')
      break
    }
    case 'siphon_mana': {
      const victim = target!
      const drain = 20 + rank * 40
      game.damage(victim, drain * 0.65, 'Magic', true)
      h.mana = Math.min(h.maxMana, h.mana + drain)
      game.effect(h, 'bolt', 0.35, '+' + drain + ' MP', victim, 24)
      game.sound('heal')
      break
    }
    case 'phoenix': {
      const ph = game.spawn('phoenix', 0, h.x + 28, h.y + 18)
      ph.timedLife = 40
      game.effect(ph, 'strike', 1.2, 'PHOENIX')
      game.sound('strike')
      break
    }
  }
  return ''
}
export function callShades(game: Game, source: Entity, count: number, duration: number, titan = false) {
  for (let i = 0; i < count; i++) {
    const a = (2 * Math.PI * i) / count + 0.6
    const r = source.r + 28
    const v = game.spawn(
      unitsById[titan ? 'bone_titan' : 'shade'].kind,
      source.team,
      source.x + Math.cos(a) * r,
      source.y + Math.sin(a) * r,
    )
    v.timedLife = duration
    if (!titan) v.level = source.level
    if (source.team === 0 && (source.rally || source.rallyTarget)) sendToRally(game, source, v)
    else if (source.rally) game.assign(v, 'march', source.rally)
    game.effect(v, 'soul', 0.7)
  }
}
export function tickZones(game: Game) {
  game.zones = game.zones.filter((z) => {
    z.life -= dt
    z.tickAcc += dt
    if (z.kind === 'cloud') {
      for (const u of game.units)
        if (u.team === 1 && !u.mobile && distance(u, z) < z.r + u.r) u.cloudTimer = 0.25
    } else if ((z.kind === 'blizzard' || z.kind === 'flame_strike') && z.tickAcc >= 1.0) {
      z.tickAcc -= 1.0
      for (const u of game.units)
        if (u.team !== z.team && u.team !== 2 && u.hp > 0 && distance(u, z) < z.r + u.r)
          game.damage(u, z.dmg, 'Magic', true)
      game.effects.push({
        ...pos(z),
        kind: z.kind === 'blizzard' ? 'frost' : 'strike',
        life: 0.65,
        total: 0.65,
        radius: z.r,
      })
    }
    return z.life > 0
  })
}

export function learn(game: Game, a: Extract<Command, { type: 'talent' | 'learnSkill' }>): string {
  if (a.type === 'talent') {
    const h = game.hero
    const idx = a.skill === 'strike' ? 0 : a.skill === 'heal' ? 1 : 2
    if (!h || !h.points || h.skillRanks[idx] >= 3) return 'invalid'
    h.skillRanks[idx]++
    h.points--
    game.effect(h, 'heal', 0.85, '★')
  } else if (a.type === 'learnSkill') {
    const h = game.find(a.heroId)
    if (!h || h.team !== 0 || h.kind !== 'hero' || !h.points) return 'invalid'
    const def = HERO_DEFS[h.heroClass ?? 'paladin'].spells[a.slot]
    if (def.ultimate && h.level < 6) return 'level'
    if (h.skillRanks[a.slot] >= def.maxRank) return 'invalid'
    h.skillRanks[a.slot]++
    h.points--
    game.effect(h, 'heal', 0.85, '★')
  }
  return ''
}

export function legacyCast(game: Game, a: Extract<Command, { type: 'cast' }>): string {
  const h = game.hero,
    s = a.skill
  if (!h || game.cds[s] > 0 || h.mana < cost[s]) return 'cooldown'
  if (s === 'strike' && distance(h, a.p) > 215) return 'range'
  h.mana -= cost[s]
  const idx = s === 'strike' ? 0 : s === 'heal' ? 1 : 2
  h.skillCds[idx] = { strike: 7, heal: 15, haste: 21 }[s]
  game.effect(s === 'strike' ? a.p : h, s, 0.85)
  game.sound(s)
  if (s === 'haste') game.haste = 10 + 4 * (h.skillRanks[2] - 1)
  for (const u of game.units) {
    if (s === 'strike' && enemies(h, u) && distance(u, a.p) < 76 + u.r)
      game.damage(u, 80 + h.level * 12 + 40 * (h.skillRanks[0] - 1), 'Hero', true)
    if (s === 'heal' && u.team === 0 && u.mobile && distance(u, h) < 145)
      u.hp = Math.min(u.max, u.hp + 115 + 55 * (h.skillRanks[1] - 1))
  }
  return ''
}
