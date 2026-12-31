import { wildSide } from '../factions/wild/rosters.ts'
import { championsBySide } from '../factions/index.ts'
import { castUnitAbility } from './unitAbilities.ts'
import { distance } from '../navigation.ts'
import { pos, type Entity } from './entity.ts'
import { callShades, castHeroSpell } from './abilities.ts'
import { type Game } from './game.ts'
export function raid(game: Game) {
  game.raids++
  const barracks = game.units.find((u) => u.team === 1 && u.kind === 'barracks')
  game.enemyGold += 45
  const budget = Math.floor(game.enemyGold / 45)
  const n = barracks ? Math.min(9, game.raids + 2, budget) : Math.min(2, budget)
  game.enemyGold -= n * 45
  const intruders = game.army.filter((u) => u.x > 910)
  const threat = intruders.sort(
    (a, b) => distance(a, { x: 1218, y: 444 }) - distance(b, { x: 1218, y: 444 }),
  )[0]
  for (let i = 0; i < n; i++) {
    const ranged = game.enemyWood >= 30 && i % 3 === 2
    if (ranged) game.enemyWood -= 30
    const kind =
      !game.legacy &&
      i === 0 &&
      barracks &&
      game.raids >= 2 &&
      !game.units.some((v) => v.team === 1 && v.kind === 'hero')
        ? 'hero'
        : !game.legacy && barracks && game.raids >= 3 && i === 1
          ? 'knight'
          : !game.legacy && barracks && game.raids >= 4 && i === 3
            ? 'priest'
            : ranged
              ? 'archer'
              : 'guard'
    const u = game.spawn(kind, 1, 1090 + i * 17, 535)
    if (kind === 'hero') {
      u.heroClass = championsBySide[game.rival][0]
      u.maxMana = u.mana = 180
      u.skillRanks = [1, 0, 0, 0]
      u.hp = u.max = 450
    }
    if (u.undead && !game.legacy && i === 0 && game.souls[1] >= 2) {
      game.souls[1] -= 2
      u.rally = threat ? pos(threat) : { x: 361, y: 424 }
      callShades(game, u, 2, 30)
      u.rally = undefined
    }
    game.assign(u, 'march', threat ?? { x: 361, y: 424 })
  }
  game.message = threat ? 'defend' : 'raid'
  game.nextRaid = game.tick + 1500
}

export function updateRivalHero(game: Game, u: Entity) {
  if (u.hp <= 0 || u.stunTimer || u.skillCds[0] > 0) return
  if (wildSide(u.faction)) {
    const orc = u.faction === 'orc'
    const foe = game.units.find((v) => !v.team && v.mobile && v.hp > 0 && distance(u, v) < (orc ? 85 : 195))
    if (foe) {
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
    }
    return
  }
  const foe = game.units.find(
    (v) => v.team === 0 && v.mobile && v.hp > 0 && distance(v, u) < (u.undead ? 80 : 140),
  )
  if (foe && u.undead) castHeroSpell(game, u, 0, u)
  if (foe && !u.undead && u.mana >= 50) {
    const ally = game.units.find(
      (v) => v.team === 1 && v.mobile && v.hp > 0 && v.hp < v.max * 0.65 && distance(v, u) < 150,
    )
    if (ally) {
      ally.hp = Math.min(ally.max, ally.hp + 75)
      u.mana -= 50
      u.skillCds[0] = 10
      game.effect(ally, 'heal')
    }
  }
}
