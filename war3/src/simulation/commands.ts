import { type Command, type Entity } from './entity.ts'
import { orderSquad } from './movement.ts'
import { castHeroSpell, learn } from './abilities.ts'
import { legacyCast } from './legacy.ts'
import { castUnitAbility } from './unitAbilities.ts'
import { upgrade, produce } from './production.ts'
import { purchase, consume, transferItem, sellItem, dropItem } from './inventory.ts'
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
    case 'transferItem':
      return transferItem(game, a)
    case 'sellItem':
      return sellItem(game, a)
    case 'dropItem':
      return dropItem(game, a)
    case 'toggleAutocast': {
      const role = a.ability === 'slow' ? 'sorceress' : 'priest'
      const matching = [...new Set(a.ids)]
        .map((id) => game.find(id))
        .filter((u): u is Entity => !!u && u.team === 0 && u.kind === role)
      if (!matching.length) return 'invalid'
      const fallback = a.ability !== 'inner_fire'
      const next = !matching.every((u) => u.autoCast?.[a.ability] ?? fallback)
      for (const u of matching) {
        u.autoCast ??= {}
        u.autoCast[a.ability] = next
      }
      return ''
    }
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
