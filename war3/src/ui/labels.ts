import { getFaction, getKindCopy } from '../factions/index.ts'
import { type HeroClass, type Kind } from '../game.ts'
import { $, t } from '../preferences.ts'
import { type Session } from '../session.ts'
import { fmt } from './common.ts'
import { resolveIcon } from './icons.ts'

export function createLabels(app: Session) {
  let toastTimer = 0
  const names = (side = app.game.faction) => getFaction(side).menuHeroNames.map((c) => t(...c))
  const traits = (side = app.game.faction) => getFaction(side).menuHeroTraits.map((c) => t(...c))
  const kindName = (k: Kind, tier = 1, heroClass?: HeroClass, side = app.game.faction): string => {
    if (k === 'hero' && !heroClass) return names(side)[app.game.history.champion] ?? t(...getKindCopy(side, k))
    return t(...getKindCopy(side, k, tier, heroClass))
  }

  function notice(str: string) {
    app.battleLog.unshift(fmt(app.game.time) + ' · ' + str)
    if (app.battleLog.length > 24) app.battleLog.pop()
    $('toast').innerText = str
    $('toast').hidden = false
    clearTimeout(toastTimer)
    toastTimer = window.setTimeout(() => ($('toast').hidden = true), 2600)
  }

  function portrait(el: HTMLElement, kind: Kind, champion = app.game.history.champion) {
    resolveIcon(el, app.game.faction, kind, champion)
  }

  return { names, traits, kindName, notice, fmt, portrait }
}
