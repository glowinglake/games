import { type Command } from './entity.ts'
import { orderSquad } from './movement.ts'
import { castHeroSpell, learn, legacyCast } from './abilities.ts'
import { castUnitAbility } from './unitAbilities.ts'
import { upgrade, produce } from './production.ts'
import { purchase, consume } from './inventory.ts'
import { type Game } from './game.ts'
export function issue(game: Game, a: Command, record = true): string {
  if (game.result) return 'ended'
  if (game.faction !== 'human' && (a.type === 'research' || a.type === 'talent' || a.type === 'cast'))
    return 'invalid'

  if (a.type === 'summonHero')
    return issue(game, { type: 'train', kind: 'hero', id: a.id, heroClass: a.heroClass }, record)
  if (a.type === 'potion') {
    const slot = game.items.findIndex((s) => s?.id === 'hp_potion' && s.charges > 0)
    if (slot < 0) return 'potion'
    return issue(game, { type: 'useItem', slot }, record)
  }
  const error = dispatch(game, a)
  if (!error && record) game.history.commands.push({ tick: game.tick, action: structuredClone(a) })
  return error
}

function dispatch(game: Game, a: Exclude<Command, { type: 'summonHero' | 'potion' }>): string {
  switch (a.type) {
    case 'research':
    case 'startUpgrade':
    case 'upgradeBuilding':
      return upgrade(game, a)
    case 'buyItem':
      return purchase(game, a)
    case 'talent':
    case 'learnSkill':
      return learn(game, a)
    case 'useItem':
      return consume(game, a)
    case 'cast':
      return legacyCast(game, a)
    case 'order':
      return orderSquad(game, a)
    case 'cancelBuild':
    case 'place':
    case 'train':
    case 'rally':
    case 'cancel':
      return produce(game, a)
    case 'heroSpell': {
      const hero = game.find(a.heroId)
      if (!hero || hero.team !== 0 || hero.kind !== 'hero' || !hero.heroClass) return 'invalid'
      return castHeroSpell(game, hero, a.slot, a.p, a.target)
    }
    case 'unitAbility':
      return castUnitAbility(game, a.ids, a.ability, a.p, a.target)
    default:
      return 'invalid'
  }
}
