import { skillsFor } from '../../factions/abilities.ts'
import { getKindInfoCopy, getUpgradeNameCopy } from '../../factions/index.ts'
import { HERO_DEFS, type Entity, type Order, type Structure } from '../../game.ts'
import { sound, t } from '../../preferences.ts'
import { price } from '../common.ts'
import type { AutoCastAbility, CardContext } from './types.ts'

const AUTO_CAST_DEFAULTS: Record<AutoCastAbility, boolean> = {
  heal: true,
  slow: true,
  inner_fire: false,
}

export const isAutoCastAbility = (ability: string): ability is AutoCastAbility =>
  ability === 'heal' || ability === 'slow' || ability === 'inner_fire'

export const isAutoCastOn = (u: Entity, ability: AutoCastAbility): boolean =>
  u.autoCast?.[ability] ?? AUTO_CAST_DEFAULTS[ability]

const BUILD_GRID: readonly [number, Structure, string][] = [
  [0, 'keep', 'h'],
  [1, 'farm', 'f'],
  [2, 'barracks', 'b'],
  [3, 'mill', 'l'],
  [4, 'blacksmith', 's'],
  [5, 'scout_tower', 't'],
  [6, 'altar', 'a'],
  [7, 'vault', 'v'],
  [8, 'sanctum', 'r'],
  [9, 'workshop', 'w'],
  [10, 'aviary', 'g'],
]

export function renderBuildCard(ctx: CardContext) {
  const { app, side, place, kindName, aim, refresh } = ctx
  for (const [slot, k, hk] of BUILD_GRID) {
    const req = app.game.buildingReq(k)
    const info = getKindInfoCopy(side, k)
    place(
      slot,
      hk,
      kindName(k),
      price(k) + (req ? t(' (前置未满足)', ' (Locked)') : ''),
      info ? t(...info) : '',
      k,
      () => aim('build', k),
      req ? 'waiting' : '',
    )
  }
  place(
    11,
    'escape',
    t('返回', 'Cancel'),
    '',
    t('返回主指令面板', 'Return to main commands'),
    { sign: 'back' },
    () => {
      app.cardMenu = 'main'
      app.hudKey = ''
      refresh()
    },
  )
}

export function renderSkillCard(ctx: CardContext, u: Entity) {
  const { app, place, issue, refresh } = ctx
  if (!u.heroClass) return
  const hDef = HERO_DEFS[u.heroClass]
  hDef.spells.forEach((sp, i) => {
    const rank = u.skillRanks[i]
    const canUp = u.points > 0 && rank < sp.maxRank && (!sp.ultimate || u.level >= 6)
    place(
      i,
      sp.key,
      t(sp.zh, sp.en) + ' (' + rank + '/' + sp.maxRank + ')',
      sp.ultimate && u.level < 6
        ? t('需要 6 级解锁', 'Requires Level 6')
        : canUp
          ? t('消耗 1 技能点', '1 Skill Point')
          : t('已满级或无点数', 'Max rank or no points'),
      t(sp.descZh, sp.descEn),
      sp.id === 'phoenix' ? 'phoenix_spell' : sp.id,
      () => {
        issue({ type: 'learnSkill', heroId: u.id, slot: i as 0 | 1 | 2 | 3 })
        if (u.points === 0) app.cardMenu = 'main'
      },
      canUp ? '' : 'waiting',
    )
  })
  place(
    11,
    'escape',
    t('返回', 'Cancel'),
    '',
    t('返回英雄指令面板', 'Return to hero commands'),
    { sign: 'back' },
    () => {
      app.cardMenu = 'main'
      app.hudKey = ''
      refresh()
    },
  )
}

export function renderMobileCard(ctx: CardContext, u: Entity) {
  const { app, faction, place, aim, issue, refresh } = ctx
  const { view } = app
  const immediate = (order: Order) =>
    issue({ type: 'order', order, ids: view.selection, p: { x: 0, y: 0 } })
  place(0, 'm', t('移动', 'Move'), '', t('前往目标位置', 'Move to target location'), { sign: 'move' }, () =>
    aim('walk'),
  )
  place(1, 's', t('停止', 'Stop'), '', t('停止当前动作', 'Cancel current action'), { sign: 'stop' }, () =>
    immediate('idle'),
  )
  place(
    2,
    'h',
    t('坚守', 'Hold Position'),
    '',
    t('原地防御，不追击', 'Hold ground without chasing'),
    { sign: 'hold' },
    () => immediate('hold'),
  )
  place(
    3,
    'a',
    t('攻击移动', 'Attack'),
    '',
    t('沿途攻击任何敌人', 'Attack target or advance'),
    { sign: 'attack' },
    () => aim('march'),
  )
  place(
    4,
    'p',
    t('巡逻', 'Patrol'),
    '',
    t('在当前点与目标点之间往返巡逻', 'Patrol between two points'),
    { sign: 'patrol' },
    () => aim('patrol'),
  )
  if (u.kind === 'worker') {
    place(8, 'b', t('建造建筑', 'Build Structure'), '', t('打开建筑菜单', 'Open build menu'), { sign: 'build' }, () => {
      app.cardMenu = 'build'
      app.hudKey = ''
      refresh()
    })
    place(9, 'r', t('维修', 'Repair'), '', t(...faction.abilities.repairBody), { sign: 'repair' }, () =>
      aim('repair'),
    )
    place(
      10,
      'g',
      t('采集', 'Gather'),
      '',
      t('点击金矿或林场采集资源', 'Harvest gold or lumber'),
      { sign: 'gather' },
      () => aim('gather'),
    )
  } else if (u.kind === 'hero' && u.heroClass) {
    const hDef = HERO_DEFS[u.heroClass]
    place(
      7,
      'o',
      t('英雄技能', 'Hero Abilities'),
      u.points ? t('可用技能点: ' + u.points, 'Skill points: ' + u.points) : '',
      t('打开技能升级菜单', 'Open skill upgrade menu'),
      { sign: 'skills' },
      () => {
        app.cardMenu = 'skills'
        app.hudKey = ''
        refresh()
      },
      u.points > 0 ? 'glow-pts' : '',
    )
    hDef.spells.forEach((sp, i) => {
      const rank = u.skillRanks[i]
      const iconKey = sp.id === 'phoenix' ? 'phoenix_spell' : sp.id
      const costText = sp.passive
        ? t('被动光环 / 特技', 'Passive')
        : sp.mana + t(' 法力 · 冷却 ', ' mana · ') + sp.cd + 's'
      place(
        8 + i,
        sp.key,
        t(sp.zh, sp.en) + (rank ? ' (Lv ' + rank + ')' : ''),
        costText,
        t(sp.descZh, sp.descEn),
        iconKey,
        () => {
          if (sp.passive || rank <= 0) return
          if (sp.targeted === 'none') {
            issue({ type: 'heroSpell', heroId: u.id, slot: i as 0 | 1 | 2 | 3, p: { x: u.x, y: u.y } })
          } else {
            aim({ type: 'heroSpell', heroId: u.id, slot: sp.slot })
            const rad = faction.spellRadius(sp.id)
            if (rad !== undefined) view.ritual = { caster: u, range: sp.range, radius: rad }
          }
        },
        rank <= 0 ? 'waiting' : '',
      )
    })
  }
}

export function renderUnitAbilities(ctx: CardContext, u: Entity) {
  const { app, side, faction, place, aim, issue } = ctx
  const { view } = app
  for (const [ability, spec] of skillsFor(u)) {
    const { slot, key, mana, souls, range, cd, research } = spec
    let title = t(...spec.name)
    let body = t(...spec.help)
    const details: string[] = []
    if (ability === 'call_to_arms') {
      title = t(...faction.abilities.callToArms.title)
      body = t(...faction.abilities.callToArms.body)
    } else if (ability === 'back_to_work') {
      title = t(...faction.abilities.backToWork.title)
      body = t(...faction.abilities.backToWork.body)
    } else if (ability === 'defend' && u.mobile && faction.abilities.defendTitle) {
      title = t(...faction.abilities.defendTitle)
    }
    if (ability === 'defend' && u.mobile && faction.abilities.defendCost) {
      details.push(u.defending ? t('已开启', 'Active') : t(...faction.abilities.defendCost))
    } else {
      if (spec.reserve && faction.resource.cap) details.push(spec.reserve + ' ' + t(...faction.resource.label))
      if (souls) details.push(souls + t(' 灵魂', souls === 1 ? ' soul' : ' souls'))
      if (mana) details.push(mana + t(' 法力', ' mana'))
      if (range) details.push(t('射程 ', 'Range ') + range)
      if (cd) details.push(t('冷却 ', 'Cooldown ') + cd + 's')
      if (research) {
        const [id, rank] = research
        details.push(t(...getUpgradeNameCopy(side, id)) + ' ' + rank)
      }
    }
    const locked = research && app.game.upgrades[research[0]] < research[1]
    const toggleable = isAutoCastAbility(ability)
    const autoOn = toggleable ? isAutoCastOn(u, ability) : false
    const helpText = toggleable
      ? body +
        ' · ' +
        (autoOn ? t('自动施法：开', 'Auto-cast: On') : t('自动施法：关', 'Auto-cast: Off')) +
        t('（右键开关自动施法）', ' (Right-click to toggle auto-cast)')
      : body
    const btn = place(
      slot,
      key,
      title,
      details.join(' · '),
      helpText,
      ability,
      () => {
        if (spec.target === 'self')
          issue({ type: 'unitAbility', ids: ability === 'raise' ? [u.id] : view.selection, ability })
        else aim({ type: 'ability', ability })
      },
      locked ? 'waiting' : ability === 'defend' && u.defending ? 'active' : '',
    )
    if (toggleable) {
      btn.classList.toggle('autocast', autoOn)
      btn.oncontextmenu = (e) => {
        e.preventDefault()
        sound('click')
        issue({ type: 'toggleAutocast', ids: view.selection, ability })
      }
    }
  }
}
