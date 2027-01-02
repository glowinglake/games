import { wildSide } from '../factions/wild/rosters.ts'
import { HERO_DEFS, championsBySide } from '../factions/index.ts'
import { stats, type Recruit } from '../factions/shared.ts'
import { castUnitAbility } from './unitAbilities.ts'
import { distance, land, type Point } from '../navigation.ts'
import { isResource, pos, type Difficulty, type Entity } from './entity.ts'
import { callShades, castHeroSpell } from './abilities.ts'
import { type Game } from './game.ts'

const UNIT_COST = 45
const ORIGINAL_BARRACKS_POS: Point = { x: 1170, y: 578 }

const retreatingHeroes = new WeakSet<Entity>()

interface DifficultyProfile {
  raidInterval: number
  raidGoldBonus: number
  raidWoodBonus: number
  trickleGold: number
  trickleWood: number
  maxWaveBase: number
  waveGrowth: number
  heroRaid: number
  heroHp: number
  heroMana: number
  heroMaxLevel: number
  heroXpPerSec: number
  heroXpPerRaid: number
  defenseX: number
  defenseRadius: number
  rebuildBarracks: boolean
  maxRepairers: number
  castSlot1: boolean
}

const PROFILES: Record<Difficulty, DifficultyProfile> = {
  relaxed: {
    raidInterval: 2100,
    raidGoldBonus: 30,
    raidWoodBonus: 0,
    trickleGold: 0,
    trickleWood: 0,
    maxWaveBase: 6,
    waveGrowth: 1,
    heroRaid: 3,
    heroHp: 400,
    heroMana: 150,
    heroMaxLevel: 1,
    heroXpPerSec: 0,
    heroXpPerRaid: 0,
    defenseX: 960,
    defenseRadius: 480,
    rebuildBarracks: false,
    maxRepairers: 1,
    castSlot1: false,
  },
  normal: {
    raidInterval: 1500,
    raidGoldBonus: 45,
    raidWoodBonus: 0,
    trickleGold: 0,
    trickleWood: 0,
    maxWaveBase: 9,
    waveGrowth: 2,
    heroRaid: 2,
    heroHp: 450,
    heroMana: 180,
    heroMaxLevel: 3,
    heroXpPerSec: 2,
    heroXpPerRaid: 20,
    defenseX: 880,
    defenseRadius: 560,
    rebuildBarracks: true,
    maxRepairers: 2,
    castSlot1: true,
  },
  hard: {
    raidInterval: 1150,
    raidGoldBonus: 80,
    raidWoodBonus: 40,
    trickleGold: 4,
    trickleWood: 2,
    maxWaveBase: 12,
    waveGrowth: 4,
    heroRaid: 2,
    heroHp: 520,
    heroMana: 220,
    heroMaxLevel: 6,
    heroXpPerSec: 4,
    heroXpPerRaid: 35,
    defenseX: 880,
    defenseRadius: 600,
    rebuildBarracks: true,
    maxRepairers: 2,
    castSlot1: true,
  },
}

function getProfile(game: Game): DifficultyProfile {
  return PROFILES[game.difficulty ?? 'normal']
}

function enemyKeep(game: Game): Entity | undefined {
  return game.units.find((u) => u.team === 1 && u.kind === 'keep' && u.hp > 0)
}

function enemyBarracks(game: Game, finishedOnly: boolean): Entity | undefined {
  return game.units.find(
    (u) => u.team === 1 && u.kind === 'barracks' && u.hp > 0 && (!finishedOnly || !u.progress),
  )
}

function grantHeroXp(game: Game, h: Entity, amount: number, maxLevel: number) {
  if (amount <= 0 || h.hp <= 0 || h.level >= maxLevel) return
  h.xp += amount
  while (h.xp >= 100 && h.level < maxLevel) {
    h.xp -= 100
    h.level++
    h.max += 55
    h.hp = Math.min(h.max, h.hp + 55)
    h.maxMana += 25
    h.mana = Math.min(h.maxMana, h.mana + 25)
    // Unlock slots 0..2 evenly, then upgrade ranks
    const pick: 0 | 1 | 2 | -1 =
      h.skillRanks[0] === 0
        ? 0
        : h.skillRanks[1] === 0
          ? 1
          : h.skillRanks[2] === 0
            ? 2
            : h.skillRanks[0] <= h.skillRanks[1] && h.skillRanks[0] < 3
              ? 0
              : h.skillRanks[1] < 3
                ? 1
                : h.skillRanks[2] < 3
                  ? 2
                  : -1
    if (pick >= 0) {
      const idx = pick as 0 | 1 | 2
      h.skillRanks[idx] = Math.min(3, h.skillRanks[idx] + 1)
    }
    game.effect(h, 'heal', 1.0, '↑ ' + h.level)
  }
}

function chooseRaidUnit(
  game: Game,
  profile: DifficultyProfile,
  barracks: Entity | undefined,
  i: number,
  ranged: boolean,
  hasHero: boolean,
): Recruit {
  if (game.legacy || !barracks) return ranged ? 'archer' : 'guard'
  if (i === 0 && game.raids >= profile.heroRaid && !hasHero) return 'hero'
  if (game.difficulty === 'relaxed') return ranged ? 'archer' : 'guard'
  if (game.difficulty === 'hard') {
    if (game.raids >= 6 && i === 5) return 'gryphon'
    if (game.raids >= 5 && i === 4) return 'mortar'
    if (game.raids >= 4 && i === 3) return 'sorceress'
    if (game.raids >= 3 && i === 2) return 'priest'
    if (game.raids >= 2 && i === 1) return 'knight'
    return ranged ? 'archer' : 'guard'
  }
  // normal
  if (game.raids >= 3 && i === 1) return 'knight'
  if (game.raids >= 4 && i === 3) return 'priest'
  return ranged ? 'archer' : 'guard'
}

export function raid(game: Game) {
  const profile = getProfile(game)
  game.raids++
  const barracks = enemyBarracks(game, true)
  const keep = enemyKeep(game)
  const origin = barracks ?? keep
  game.enemyGold += profile.raidGoldBonus
  game.enemyWood += profile.raidWoodBonus

  if (!origin) {
    game.nextRaid = game.tick + profile.raidInterval
    return
  }

  const budget = Math.floor(game.enemyGold / UNIT_COST)
  const n = barracks
    ? Math.min(profile.maxWaveBase, game.raids + profile.waveGrowth, budget)
    : Math.min(2, budget)
  game.enemyGold -= n * UNIT_COST

  const isValley = game.map.id === 'valley'
  const keepPos = keep ? pos(keep) : pos(game.map.rivalBase)
  const playerBase = pos(game.map.playerBase)
  const intruders = game.army.filter((u) =>
    isValley ? u.x > 910 : distance(u, keepPos) < 560,
  )
  const threat = intruders.sort((a, b) => distance(a, keepPos) - distance(b, keepPos))[0]

  const center = { x: game.map.w / 2, y: game.map.h / 2 }
  const cd = distance(origin, center) || 1
  const dirX = (center.x - origin.x) / cd
  const dirY = (center.y - origin.y) / cd
  const baseX = isValley ? origin.x - (origin.r + 22) : origin.x + dirX * (origin.r + 26)
  const baseY = isValley
    ? origin.y + (origin.kind === 'barracks' ? -10 : 42)
    : origin.y + dirY * (origin.r + 26)
  let hasHero = game.units.some((v) => v.team === 1 && v.kind === 'hero' && v.hp > 0)

  for (let i = 0; i < n; i++) {
    const ranged = game.enemyWood >= 30 && i % 3 === 2
    if (ranged) game.enemyWood -= 30
    const kind = chooseRaidUnit(game, profile, barracks, i, ranged, hasHero)
    const sx = baseX + (i % 4) * 18 - 18
    const sy = baseY + Math.floor(i / 4) * 18 - 9
    const u = game.spawn(kind, 1, sx, sy)
    if (kind === 'hero') {
      hasHero = true
      u.heroClass = championsBySide[game.rival][0]
      u.maxMana = u.mana = profile.heroMana
      u.skillRanks = [1, 0, 0, 0]
      u.hp = u.max = profile.heroHp
    }
    if (u.undead && !game.legacy && i === 0 && game.souls[1] >= 2) {
      game.souls[1] -= 2
      u.rally = threat ? pos(threat) : playerBase
      callShades(game, u, 2, 30)
      u.rally = undefined
    }
    game.assign(u, 'march', threat ?? playerBase)
  }

  // Surviving rival hero earns modest XP per raid on normal/hard
  if (!game.legacy && profile.heroXpPerRaid > 0) {
    const hero = game.units.find((v) => v.team === 1 && v.kind === 'hero' && v.hp > 0)
    if (hero) grantHeroXp(game, hero, profile.heroXpPerRaid, profile.heroMaxLevel)
  }

  game.message = threat ? 'defend' : 'raid'
  const speedUp = game.difficulty === 'hard' && game.enemyGold >= 500 ? 0.82 : 1
  game.nextRaid = game.tick + Math.round(profile.raidInterval * speedUp)
}

function findBarracksSite(game: Game, keep: Entity): Point | undefined {
  if (game.map.id !== 'valley') {
    const center = { x: game.map.w / 2, y: game.map.h / 2 }
    const base = pos(keep)
    const cd = distance(base, center) || 1
    const dirX = (center.x - base.x) / cd
    const dirY = (center.y - base.y) / cd
    const candidates: { p: Point; score: number }[] = []
    for (const dist of [120, 150, 185, 220]) {
      for (let i = 0; i < 12; i++) {
        const a = (i * Math.PI) / 6
        const dx = Math.cos(a)
        const dy = Math.sin(a)
        candidates.push({
          p: { x: Math.round(base.x + dx * dist), y: Math.round(base.y + dy * dist) },
          score: (dx * dirX + dy * dirY) * 60 - dist * 0.15,
        })
      }
    }
    candidates.sort((a, b) => b.score - a.score)
    for (const c of candidates) {
      if (game.valid('barracks', c.p)) return c.p
    }
    return undefined
  }
  const r = stats.barracks[3]
  const candidates: Point[] = [ORIGINAL_BARRACKS_POS]
  for (const dist of [125, 155, 185]) {
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4
      candidates.push({
        x: Math.round(keep.x + Math.cos(a) * dist),
        y: Math.round(keep.y + Math.sin(a) * dist),
      })
    }
  }
  for (const p of candidates) {
    if (p.x < 960 || p.x > 1410 || p.y < 140 || p.y > 760) continue
    const onLand = [0, 1, 2, 3, 4, 5, 6, 7].every((i) =>
      land({ x: p.x + Math.cos((i * Math.PI) / 4) * r, y: p.y + Math.sin((i * Math.PI) / 4) * r }),
    )
    if (!onLand) continue
    if (game.units.every((u) => u.hp <= 0 || distance(p, u) > r + u.r + (u.mobile ? 4 : 18))) {
      return p
    }
  }
  return undefined
}

function pickAvailableWorker(workers: Entity[], allowGatherers: boolean): Entity | undefined {
  const idle = workers.find((w) => w.order === 'idle')
  if (idle) return idle
  if (allowGatherers) return workers.find((w) => w.order === 'gather')
  return undefined
}

function manageEnemyWorkers(game: Game, profile: DifficultyProfile) {
  const workers = game.units.filter((u) => u.team === 1 && u.kind === 'worker' && u.hp > 0)
  if (!workers.length) return

  // 1. Resume any unfinished enemy building without an active builder
  const unfinished = game.units.filter(
    (u) => u.team === 1 && !u.mobile && !isResource(u) && u.hp > 0 && u.progress > 0 && !u.manifesting,
  )
  for (const b of unfinished) {
    if (workers.some((w) => w.order === 'build' && w.target === b.id)) continue
    const w = pickAvailableWorker(workers, true)
    if (w) game.assign(w, 'build', b, b.id)
  }

  // 2. Repair critically damaged keep first (< 75%)
  const keep = enemyKeep(game)
  const repairers = workers.filter((w) => w.order === 'repair')
  const repairCap = Math.min(profile.maxRepairers, workers.length)

  if (keep && !keep.progress && keep.hp < keep.max * 0.75 && repairers.length < repairCap) {
    if (!repairers.some((w) => w.target === keep.id)) {
      const w = pickAvailableWorker(workers, true)
      if (w) {
        game.assign(w, 'repair', keep, keep.id)
        repairers.push(w)
      }
    }
  }

  // 3. Rebuild barracks if destroyed and affordable (normal/hard only)
  if (
    profile.rebuildBarracks &&
    keep &&
    !keep.progress &&
    !enemyBarracks(game, false) &&
    game.enemyGold >= stats.barracks[4] &&
    game.enemyWood >= stats.barracks[5]
  ) {
    const site = findBarracksSite(game, keep)
    const builder = site ? pickAvailableWorker(workers, true) : undefined
    if (site && builder) {
      game.enemyGold -= stats.barracks[4]
      game.enemyWood -= stats.barracks[5]
      const b = game.spawn('barracks', 1, site.x, site.y)
      b.progress = stats.barracks[6]
      b.hp = Math.max(1, Math.round(b.max * 0.2))
      game.assign(builder, 'build', b, b.id)
    }
  }

  // 3b. Hard AI spends surplus resources on extra defensive towers near keep (up to 4)
  if (
    game.difficulty === 'hard' &&
    keep &&
    !keep.progress &&
    game.enemyGold >= 420 &&
    game.enemyWood >= 160 &&
    game.units.filter((u) => u.team === 1 && (u.kind === 'tower' || u.kind === 'scout_tower') && u.hp > 0).length < 4
  ) {
    const center = { x: game.map.w / 2, y: game.map.h / 2 }
    const d = distance(keep, center) || 1
    const baseAngle = Math.atan2((center.y - keep.y) / d, (center.x - keep.x) / d)
    let site: Point | undefined
    for (const dist of [100, 130, 165, 200]) {
      for (const off of [0, -0.6, 0.6, -1.2, 1.2, 2.0, -2.0]) {
        const p = {
          x: Math.round(keep.x + Math.cos(baseAngle + off) * dist),
          y: Math.round(keep.y + Math.sin(baseAngle + off) * dist),
        }
        if (game.valid('tower', p)) {
          site = p
          break
        }
      }
      if (site) break
    }
    const builder = site ? pickAvailableWorker(workers, true) : undefined
    if (site && builder) {
      game.enemyGold -= stats.tower[4]
      game.enemyWood -= stats.tower[5]
      const t = game.spawn('tower', 1, site.x, site.y)
      t.progress = stats.tower[6]
      t.hp = Math.max(1, Math.round(t.max * 0.2))
      game.assign(builder, 'build', t, t.id)
    }
  }

  // 4. Repair damaged enemy buildings (hp < max * 0.95)
  const damaged = game.units
    .filter(
      (u) =>
        u.team === 1 &&
        !u.mobile &&
        !isResource(u) &&
        u.hp > 0 &&
        !u.progress &&
        u.hp < u.max * 0.95,
    )
    .sort((a, b) => a.hp / a.max - b.hp / b.max)

  for (const b of damaged) {
    if (repairers.length >= repairCap) break
    if (repairers.some((w) => w.target === b.id)) continue
    // Allow idle workers on all difficulties; allow borrowing a gatherer when multiple workers exist or hp < 85%
    const allowGather = workers.length > 1 || b.hp < b.max * 0.85
    const w = pickAvailableWorker(workers, allowGather)
    if (!w) break
    game.assign(w, 'repair', b, b.id)
    repairers.push(w)
  }
}

function rallyDefenders(game: Game, profile: DifficultyProfile) {
  const isValley = game.map.id === 'valley'
  const keep = enemyKeep(game)
  const keepPos = keep ? pos(keep) : pos(game.map.rivalBase)
  const intruders = game.units
    .filter(
      (u) =>
        u.team === 0 &&
        u.hp > 0 &&
        (isValley ? u.x > profile.defenseX : distance(u, keepPos) < profile.defenseRadius),
    )
    .sort((a, b) => distance(a, keepPos) - distance(b, keepPos))
  const threat = intruders[0]
  if (!threat) return

  for (const u of game.units) {
    if (u.team !== 1 || !u.mobile || u.kind === 'worker' || u.hp <= 0) continue
    // Never pull retreating rival hero off retreat
    if (u.kind === 'hero' && (retreatingHeroes.has(u) || u.hp < u.max * 0.28)) continue
    if (u.focus && game.find(u.focus)) continue
    const nearBase = isValley ? u.x > 880 : distance(u, keepPos) < profile.defenseRadius
    const shouldRally =
      u.order === 'idle' ||
      u.order === 'patrol' ||
      (u.order === 'march' && nearBase && (!u.goal || distance(u.goal, threat) > 55))
    if (shouldRally && distance(u, threat) > 45) {
      game.assign(u, 'march', threat)
    }
  }
}

function handleHeroRetreat(game: Game, u: Entity): boolean {
  if (u.hp < u.max * 0.28) retreatingHeroes.add(u)
  else if (retreatingHeroes.has(u) && u.hp >= u.max * 0.6) retreatingHeroes.delete(u)

  if (!retreatingHeroes.has(u)) return false

  // Cast self-protection before running if available
  if (
    u.faction === 'human' &&
    u.heroClass === 'paladin' &&
    u.skillRanks[1] > 0 &&
    u.skillCds[1] <= 0 &&
    u.mana >= 25
  ) {
    castHeroSpell(game, u, 1, u)
  } else if (
    u.faction === 'nightelf' &&
    u.heroClass === 'warden' &&
    u.skillRanks[1] > 0 &&
    u.skillCds[1] <= 0
  ) {
    castHeroSpell(game, u, 1, u)
  }

  const keep = enemyKeep(game)
  let retreatPos: Point
  if (game.map.id === 'valley') {
    retreatPos = keep ? { x: keep.x + 20, y: keep.y + 30 } : pos(game.map.rivalBase)
  } else {
    const base = keep ? pos(keep) : pos(game.map.rivalBase)
    const center = { x: game.map.w / 2, y: game.map.h / 2 }
    const d = distance(base, center) || 1
    retreatPos = game.nav.nearest({
      x: base.x - ((center.x - base.x) / d) * 32,
      y: base.y - ((center.y - base.y) / d) * 32,
    })
  }
  if (distance(u, retreatPos) > 75) {
    game.assign(u, 'walk', retreatPos)
  }
  return true
}

function tryCastSlot1(game: Game, u: Entity, foe: Entity | undefined) {
  const hc = u.heroClass
  if (!hc || u.skillRanks[1] <= 0 || u.skillCds[1] > 0) return
  const def1 = HERO_DEFS[hc].spells[1]
  if (def1.passive || u.mana < def1.mana) return

  if (wildSide(u.faction)) {
    if (def1.targeted === 'none' && foe && distance(u, foe) < 160) {
      castHeroSpell(game, u, 1, u)
    } else if (def1.id === 'rain' || def1.id === 'blooming') {
      const hurt = game.units.find(
        (v) => v.team === 1 && v.mobile && v.hp > 0 && v.hp < v.max * 0.7 && distance(u, v) <= def1.range,
      )
      if (hurt) castHeroSpell(game, u, 1, hurt)
    } else if (foe && distance(u, foe) <= def1.range) {
      castHeroSpell(game, u, 1, foe)
    }
    return
  }

  if (u.undead) {
    if (def1.id === 'ribcage' && foe && distance(u, foe) < 120) {
      castHeroSpell(game, u, 1, u)
    } else if (def1.id === 'fetters' && foe && distance(u, foe) <= def1.range) {
      castHeroSpell(game, u, 1, foe)
    } else if (def1.id === 'lantern') {
      const hurt = game.units.find(
        (v) => v.team === 1 && v.mobile && v.hp > 0 && v.hp < v.max * 0.7 && distance(u, v) <= def1.range,
      )
      if (hurt) castHeroSpell(game, u, 1, hurt)
    }
    return
  }

  // Human rival hero spells safe for team 1 (skip spells hardcoded to team 0 in abilities.ts)
  if (hc === 'paladin' && u.hp < u.max * 0.45) {
    castHeroSpell(game, u, 1, u)
  } else if (hc === 'mountain_king' && foe && distance(u, foe) < 105) {
    castHeroSpell(game, u, 1, u)
  } else if (hc === 'blood_mage' && foe && distance(u, foe) <= def1.range) {
    castHeroSpell(game, u, 1, foe, foe.id)
  }
}

export function updateRivalHero(game: Game, u: Entity) {
  if (u.hp <= 0) {
    retreatingHeroes.delete(u)
    return
  }
  if (u.stunTimer > 0 || u.polyTimer > 0) return

  const profile = getProfile(game)
  if (handleHeroRetreat(game, u)) return

  if (wildSide(u.faction)) {
    const orc = u.faction === 'orc'
    const foe = game.units.find(
      (v) => !v.team && v.mobile && v.hp > 0 && distance(u, v) < (orc ? 85 : 195),
    )
    if (u.skillCds[0] <= 0 && foe) {
      const escorts = game.units.filter((v) => v.team === 1 && v.mobile && distance(u, v) < 135)
      castUnitAbility(
        game,
        escorts.map((v) => v.id),
        orc ? 'drums' : 'thorns',
        foe,
        undefined,
        1,
      )
      castHeroSpell(game, u, 0, foe)
      return
    }
    if (profile.castSlot1) tryCastSlot1(game, u, foe)
    return
  }

  if (u.undead) {
    const def0 = HERO_DEFS[u.heroClass ?? 'death_knight'].spells[0]
    const searchRange = def0.range > 0 ? def0.range : u.heroClass === 'dreadlord' ? 160 : 80
    let foe: Entity | undefined
    let bestD = Infinity
    for (const v of game.units) {
      if (v.team !== 0 || !v.mobile || v.hp <= 0) continue
      const d = distance(v, u)
      if (d < searchRange && d < bestD) {
        bestD = d
        foe = v
      }
    }
    if (foe && u.skillCds[0] <= 0 && u.mana >= def0.mana) {
      castHeroSpell(game, u, 0, def0.targeted === 'none' ? u : foe)
      return
    }
    if (profile.castSlot1) tryCastSlot1(game, u, foe)
    return
  }

  // Human rival heroes
  const foe = game.units.find((v) => v.team === 0 && v.mobile && v.hp > 0 && distance(v, u) < 185)
  const hc = u.heroClass ?? 'paladin'
  if (hc === 'paladin') {
    if (foe && distance(foe, u) < 140 && u.skillCds[0] <= 0 && u.mana >= 50) {
      const ally = game.units.find(
        (v) => v.team === 1 && v.mobile && v.hp > 0 && v.hp < v.max * 0.65 && distance(v, u) < 150,
      )
      if (ally) {
        const healAmt = game.difficulty === 'relaxed' ? 75 : 75 * Math.max(1, u.skillRanks[0])
        ally.hp = Math.min(ally.max, ally.hp + healAmt)
        u.mana -= 50
        u.skillCds[0] = 10
        game.effect(ally, 'heal')
        return
      }
    }
    if (profile.castSlot1) tryCastSlot1(game, u, foe)
  } else if (hc === 'mountain_king') {
    if (foe && distance(foe, u) <= 175 && u.skillCds[0] <= 0) {
      castHeroSpell(game, u, 0, foe, foe.id)
      return
    }
    if (profile.castSlot1) tryCastSlot1(game, u, foe)
  } else if (hc === 'blood_mage') {
    if (profile.castSlot1) tryCastSlot1(game, u, foe)
    if (foe && distance(foe, u) <= 185 && u.mana < u.maxMana * 0.7 && u.skillRanks[2] > 0 && u.skillCds[2] <= 0) {
      castHeroSpell(game, u, 2, foe, foe.id)
    }
  }
}

export function stepRival(game: Game) {
  if (game.legacy || game.result) return
  const profile = getProfile(game)

  if (profile.trickleGold > 0) game.enemyGold += profile.trickleGold
  if (profile.trickleWood > 0) game.enemyWood += profile.trickleWood

  manageEnemyWorkers(game, profile)
  rallyDefenders(game, profile)

  if (profile.heroXpPerSec > 0) {
    for (const u of game.units) {
      if (u.team === 1 && u.kind === 'hero' && u.hp > 0) {
        grantHeroXp(game, u, profile.heroXpPerSec, profile.heroMaxLevel)
      }
    }
  }
}
