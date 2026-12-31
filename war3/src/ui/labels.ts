import { wildSide, house, wildHalls, wildUnits } from '../factions/wild/rosters.ts'
import { wildArt } from '../scene/portraitArt.ts'
import { court, halls, tombNames } from '../factions/undead/index.ts'
import { HERO_DEFS, type HeroClass, type Kind } from '../game.ts'
import { sprite } from '../view.ts'
import { courtArt, champions, staticPortrait } from '../scene/portraitArt.ts'
import { applyCustomIcon } from '../icons.ts'
import { $, t } from '../preferences.ts'
import { type Session } from '../session.ts'
import { fmt, tile } from './common.ts'
export function createLabels(app: Session) {
  let toastTimer = 0
  const names = (side = app.game.faction) =>
    wildSide(side)
      ? house(side).map((id) => t(HERO_DEFS[id].zh, HERO_DEFS[id].en))
      : side === 'undead'
        ? court.map((id) => t(HERO_DEFS[id].zh, HERO_DEFS[id].en))
        : [
            t('曙光骑士', 'Dawn Knight'),
            t('赤盾卫士', 'Crimson Guard'),
            t('幽冥领主', 'Wraith Lord'),
            t('夜影女王', 'Night Queen'),
          ]
  const traits = () =>
    wildSide(app.game.faction)
      ? house(app.game.faction).map((id) => t(HERO_DEFS[id].traitZh, HERO_DEFS[id].traitEn))
      : app.game.undead
        ? court.map((id) => t(HERO_DEFS[id].traitZh, HERO_DEFS[id].traitEn))
        : [
            t('法力回复加快', 'Faster mana regeneration'),
            t('额外 170 生命', '170 extra health'),
            t('额外 8 攻击', '8 extra damage'),
            t('远程攻击', 'Ranged attacks'),
          ]
  const kindName = (k: Kind, tier = 1, heroClass?: HeroClass, side = app.game.faction): string => {
    if (k === 'hero' && heroClass) return t(HERO_DEFS[heroClass].zh, HERO_DEFS[heroClass].en)
    if (wildSide(side)) {
      if (k === 'keep') return t(...wildHalls[side][tier - 1])
      const [, zh, en] = wildUnits[side][k]
      return t(zh, en)
    }
    const undead = side === 'undead'
    if (undead && k === 'keep') return t(...halls[tier - 1])
    if (undead && tombNames[k]) return t(...tombNames[k]!)
    if (k === 'keep')
      return tier === 3 ? t('城堡', 'Castle') : tier === 2 ? t('要塞', 'Keep') : t('王城', 'Town Hall')

    return (
      {
        keep: t('王城', 'Town Hall'),
        altar: t('国王祭坛', 'Altar of Kings'),
        barracks: t('兵营', 'Barracks'),
        mill: t('伐木场', 'Lumber Mill'),
        blacksmith: t('铁匠铺', 'Blacksmith'),
        scout_tower: t('侦察塔', 'Scout Tower'),
        tower: t('箭塔', 'Guard Tower'),
        cannon_tower: t('炮塔', 'Cannon Tower'),
        arcane_tower: t('奥术塔', 'Arcane Tower'),
        vault: t('神秘藏宝室', 'Arcane Vault'),
        sanctum: t('神秘圣地', 'Arcane Sanctum'),
        workshop: t('车间', 'Workshop'),
        aviary: t('狮鹫笼', 'Gryphon Aviary'),
        farm: t('农舍', 'Farm'),
        mine: t('金矿', 'Gold Mine'),
        grove: t('林场', 'Timber Grove'),
        worker: t('农民', 'Peasant'),
        militia: t('民兵', 'Militia'),
        guard: t('步兵', 'Footman'),
        archer: t('火枪手', 'Rifleman'),
        knight: t('骑士', 'Knight'),
        priest: t('牧师', 'Priest'),
        sorceress: t('女巫', 'Sorceress'),
        breaker: t('破法者', 'Spell Breaker'),
        copter: t('飞行机器', 'Flying Machine'),
        mortar: t('迫击炮小队', 'Mortar Team'),
        tank: t('蒸汽坦克', 'Siege Engine'),
        ballista: t('弩炮', 'Ballista'),
        gryphon: t('狮鹫骑士', 'Gryphon Rider'),
        dragonhawk: t('龙鹰骑士', 'Dragonhawk Rider'),
        elemental: t('水元素', 'Water Elemental'),
        phoenix: t('凤凰', 'Phoenix'),
        hero: names()[app.game.history.champion],
      } as Record<Kind, string>
    )[k]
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
    const side = app.game.faction
    if (wildSide(side) && wildArt(el, side, kind === 'hero' ? house(side)[champion] : kind)) return
    if (app.game.undead && courtArt(el, kind === 'hero' ? court[champion] : kind)) return
    if (staticPortrait(el, kind === 'hero' ? champions[champion] : kind)) return
    if (
      kind === 'keep' ||
      kind === 'barracks' ||
      kind === 'altar' ||
      kind === 'tower' ||
      kind === 'farm' ||
      kind === 'mine' ||
      kind === 'grove'
    )
      tile(el, ...sprite(kind))
    else applyCustomIcon(el, kind)
  }

  return { names, traits, kindName, notice, fmt, portrait }
}
