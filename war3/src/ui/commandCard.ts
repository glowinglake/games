import { itemsFor } from '../factions/technology.ts'
import { house, wildSide, resource, techLabel } from '../factions/wild/rosters.ts'
import { wildInfo, researchInfo } from './wild.ts'
import { wildArt } from '../scene/portraitArt.ts'
import { radii } from '../factions/wild/heroes.ts'
import { upgradeCost } from '../factions/technology.ts'
import { producer } from '../factions/roles.ts'
import { skillsFor } from '../factions/abilities.ts'
import { court, ritualRadius, tombInfo, tombNames, tombResearch, tombTech } from '../factions/undead/index.ts'
import {
  HERO_CLASSES,
  HERO_DEFS,
  ITEM_DEFS,
  UPGRADE_DEFS,
  stats,
  type Entity,
  type ItemId,
  type Kind,
  type Structure,
  type UpgradeId,
  type Order,
} from '../game.ts'

import { courtArt, humanSpellArt, staticPortrait } from '../scene/portraitArt.ts'
import { applyCustomIcon } from '../icons.ts'
import { $, options as o, t, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import { appendSign, type CommandSign } from './commandSigns.ts'
import { tile, showTip, price } from './common.ts'
import type { createLabels } from './labels.ts'
import type { createOrders } from '../input/targeting.ts'
export type AutoCastAbility = 'heal' | 'slow' | 'inner_fire'
const AUTO_CAST_DEFAULTS: Record<AutoCastAbility, boolean> = {
  heal: true,
  slow: true,
  inner_fire: false,
}
export const isAutoCastAbility = (ability: string): ability is AutoCastAbility =>
  ability === 'heal' || ability === 'slow' || ability === 'inner_fire'
export const isAutoCastOn = (u: Entity, ability: AutoCastAbility): boolean =>
  u.autoCast?.[ability] ?? AUTO_CAST_DEFAULTS[ability]

export function createCard(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  orders: ReturnType<typeof createOrders>,
  refresh: () => void,
) {
  const { view } = app
  const { kindName, notice, portrait } = labels
  const { aim, issue } = orders
  const GRID_KEYS = ['q', 'w', 'e', 'r', 'a', 's', 'd', 'f', 'z', 'x', 'c', 'v']

  function commands(u?: Entity) {
    app.bindings = {}
    const panel = $('commands')
    panel.replaceChildren()
    $('tip').hidden = true
    const side = app.game.faction
    const slots: (HTMLButtonElement | null)[] = Array(12).fill(null)

    function place(
      slot: number,
      classicKey: string,
      titleBase: string,
      costLine: string,
      body: string,
      icon: string | number | { sign: CommandSign },
      fn: () => void,
      extraClass = '',
    ) {
      const key = classicKey === 'escape' ? 'escape' : o.gridKeys ? GRID_KEYS[slot] : classicKey
      const labelKey = key === 'escape' ? 'Esc' : key.toUpperCase()
      if (app.game.undead && typeof icon === 'string') {
        if (tombInfo[icon as Kind] && !u?.mobile) body = t(...tombInfo[icon as Kind]!)
        if (tombNames[icon as Kind] && !u?.mobile && icon !== 'keep') {
          titleBase =
            icon !== 'hero' && Object.hasOwn(producer, icon)
              ? t('训练 ', 'Train ') + kindName(icon as Kind)
              : kindName(icon as Kind)
        }
        if (icon === 'call_to_arms') {
          titleBase = t('化身收割者', 'Become Reaper')
          body = t('变身近战部队 45 秒', 'Fight as a Reaper for 45s.')
        }
        if (icon === 'back_to_work') {
          titleBase = t('回归守墓', 'Return to Gravetender')
          body = t('变回守墓人', 'Return to Gravetender form.')
        }
        if (icon === 'defend' && u?.mobile) {
          titleBase = t('骨盾', 'Bone Shield')
          costLine = u?.defending ? t('已开启', 'Active') : t('白骨地宫研究', 'Research at the Ossuary')
        }
        if (icon === 'keep_up') {
          titleBase = t('升级至 ', 'Upgrade to ') + kindName('keep', (u?.tier ?? 1) + 1)
          body =
            u?.tier === 1
              ? t('解锁哀歌教堂、缝骨工坊和第二位英雄', 'Unlock Chapel, Boneworks and a second hero.')
              : t(
                  '解锁龙墓、冥骑士、甲冢虫和第三位英雄',
                  'Unlock Dragon Tomb, Riders, Beetles and a third hero.',
                )
        }
      }
      if (wildSide(side) && typeof icon === 'string') {
        if (!u?.mobile && Object.hasOwn(stats, icon)) {
          const role = icon as Kind
          titleBase = (Object.hasOwn(producer, role) ? t('训练 ', 'Train ') : '') + kindName(role)
          body = wildInfo(side, role) || body
        }
        if (icon === 'keep_up') {
          titleBase = t('升级至 ', 'Upgrade to ') + kindName('keep', (u?.tier ?? 1) + 1)
          body = t('解锁高阶建筑、兵种与另一位英雄', 'Unlock advanced production and another hero slot.')
        }
        if (icon === 'scroll_tp')
          body = t('将英雄和附近友军传送回主城', 'Teleport your hero and nearby allies home.')
        if (icon === 'defend') titleBase = t(...techLabel(side, 'defend'))
        if (icon === 'call_to_arms' || icon === 'back_to_work') {
          titleBase = kindName(icon === 'call_to_arms' ? 'militia' : 'worker')
          body =
            icon === 'call_to_arms'
              ? t('战斗形态持续45秒', 'Fight for 45s.')
              : t('恢复采集和建造', 'Resume gathering and construction.')
        }
      }
      const title = titleBase + ' [' + labelKey + ']'
      app.bindings[key] = fn
      const b = document.createElement('button')
      b.onclick = () => {
        sound('click')
        fn()
      }
      b.dataset.slot = String(slot)
      b.dataset.key = key
      if (extraClass) b.classList.add(extraClass)
      b.setAttribute('aria-label', title)
      b.innerHTML = '<strong></strong><kbd>' + labelKey + '</kbd>'
      if (typeof icon === 'object') appendSign(b, icon.sign)
      else if (typeof icon === 'number') tile(b, 'icons', icon)
      else if (icon in stats) portrait(b, icon as Kind)
      else if (!wildSide(side) && !app.game.undead && (icon === 'call_to_arms' || icon === 'back_to_work'))
        staticPortrait(b, icon === 'call_to_arms' ? 'militia' : 'worker')
      else if (
        !(wildSide(side) && wildArt(b, side, icon)) &&
        !(app.game.undead && courtArt(b, icon)) &&
        !staticPortrait(b, icon) &&
        !humanSpellArt(b, icon)
      )
        applyCustomIcon(b, icon)
      b.onmouseenter = () => showTip(title, costLine, body)
      b.onmouseleave = () => {
        $('tip').hidden = true
      }
      slots[slot] = b
      return b
    }

    const placeUpgrade = (slot: number, upId: UpgradeId, bld: Entity) => {
      const def = UPGRADE_DEFS[upId]
      const lv = app.game.upgrades[upId]
      if (lv >= def.maxLevel) return
      const locked = !!def.reqTier && app.game.maxTier < def.reqTier
      const [g, w] = upgradeCost(upId, lv)
      const costText =
        g +
        t(' 金 · ', ' gold · ') +
        w +
        t(' 木 · ', ' lumber · ') +
        def.time +
        's' +
        (locked ? t(' (需升本)', ' (Need Tier ' + def.reqTier + ')') : '')
      place(
        slot,
        def.key,
        (wildSide(side)
          ? t(...techLabel(side, upId))
          : app.game.undead
            ? t(...tombTech[upId])
            : t(def.zh, def.en)) + (def.maxLevel > 1 ? ' (' + (lv + 1) + ')' : ''),
        costText,
        wildSide(side)
          ? researchInfo(side, upId, kindName)
          : app.game.undead && tombResearch[upId]
            ? t(...tombResearch[upId]!)
            : t(def.descZh, def.descEn),
        upId === 'siegecraft' ? 11 : upId,
        () => issue({ type: 'startUpgrade', id: bld.id, upgrade: upId }),
        locked || bld.researching ? 'waiting' : '',
      )
    }

    if (app.replay) {
      place(
        0,
        'x',
        t('播放速度', 'Playback speed'),
        app.speed + '×',
        t('切换 1× / 2× / 4×', 'Cycle 1× / 2× / 4×'),
        { sign: 'speed' },
        () => {
          app.speed = app.speed === 1 ? 2 : app.speed === 2 ? 4 : 1
        },
      )
    } else if (u && u.progress > 0) {
      place(
        11,
        'escape',
        t('取消建造', 'Cancel Construction'),
        t('返还 75% 资源', 'Refund 75% cost'),
        t('拆除施工中的建筑', 'Cancel building under construction'),
        { sign: 'cancel' },
        () => issue({ type: 'cancelBuild', id: u.id }),
      )
    } else if (u?.mobile && u.kind === 'worker' && app.cardMenu === 'build') {
      // Eleven structures plus the return command.
      const buildGrid: [number, Structure, string, string][] = [
        [0, 'keep', 'h', t('基地与农民训练', 'Main hall & Peasant drop-off')],
        [1, 'farm', 'f', t('人口上限 +6', '+6 Food cap')],
        [
          2,
          'barracks',
          'b',
          t('训练步兵、火枪手、骑士与弩炮', 'Train Footmen, Riflemen, Knights & Ballistas'),
        ],
        [3, 'mill', 'l', t('木材交回与强化伐木/石工', 'Lumber drop-off & upgrades')],
        [4, 'blacksmith', 's', t('武器与护甲升级', 'Weapon & armor upgrades')],
        [5, 'scout_tower', 't', t('可升级为箭塔/炮塔/奥术塔', 'Upgrades to Guard/Cannon/Arcane Tower')],
        [6, 'altar', 'a', t('召唤并复活 4 位人族英雄', 'Summon & revive all 4 Human Heroes')],
        [7, 'vault', 'v', t('购买人族英雄装备与卷轴', 'Human Item Shop')],
        [8, 'sanctum', 'r', t('训练牧师、女巫与破法者 (需 2 本)', 'Train casters (Requires Keep)')],
        [
          9,
          'workshop',
          'w',
          t('制造飞行器、迫击炮与坦克 (需 2 本+铁匠)', 'Mechanical units (Requires Keep + Blacksmith)'),
        ],
        [
          10,
          'aviary',
          'g',
          t('训练狮鹫与龙鹰 (需 3 本+伐木场)', 'Air units (Requires Castle + Lumber Mill)'),
        ],
      ]
      for (const [slot, k, hk, info] of buildGrid) {
        const req = app.game.buildingReq(k)
        place(
          slot,
          hk,
          kindName(k),
          price(k) + (req ? t(' (前置未满足)', ' (Locked)') : ''),
          wildSide(side) ? wildInfo(side, k) : app.game.undead && tombInfo[k] ? t(...tombInfo[k]!) : info,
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
    } else if (u?.mobile && u.kind === 'hero' && u.heroClass && app.cardMenu === 'skills') {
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
    } else if (u?.mobile) {
      const immediate = (order: Order) =>
        issue({ type: 'order', order, ids: view.selection, p: { x: 0, y: 0 } })
      place(
        0,
        'm',
        t('移动', 'Move'),
        '',
        t('前往目标位置', 'Move to target location'),
        { sign: 'move' },
        () => aim('walk'),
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
        place(
          8,
          'b',
          t('建造建筑', 'Build Structure'),
          '',
          t('打开建筑菜单', 'Open build menu'),
          { sign: 'build' },
          () => {
            app.cardMenu = 'build'
            app.hudKey = ''
            refresh()
          },
        )
        place(
          9,
          'r',
          t('维修', 'Repair'),
          '',
          app.game.undead
            ? t('修复建筑或启动仪式', 'Repair or start a ritual')
            : t('修复或加速建造建筑', 'Repair or power-build structures'),
          { sign: 'repair' },
          () => aim('repair'),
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
                if (wildSide(side)) view.ritual = { caster: u, range: sp.range, radius: radii[sp.id] }
                else if (u.undead) view.ritual = { caster: u, range: sp.range, radius: ritualRadius(sp.id) }
              }
            },
            rank <= 0 ? 'waiting' : '',
          )
        })
      }
    } else if (u && !u.mobile) {
      if (u.kind === 'keep') {
        place(
          0,
          'p',
          t('训练农民', 'Train Peasant'),
          price('worker'),
          t('采集资源与建造建筑', 'Gathers resources and builds'),
          'worker',
          () => issue({ type: 'train', kind: 'worker', id: u.id }),
        )
        if (u.tier < 3) {
          const nextTier = u.tier === 1 ? 'keep2' : 'keep3'
          place(
            8,
            'u',
            u.tier === 1 ? t('升级为要塞', 'Upgrade to Keep') : t('升级为城堡', 'Upgrade to Castle'),
            u.tier === 1
              ? t('320 金 · 210 木 · 22s', '320 gold · 210 lumber · 22s')
              : t('360 金 · 210 木 · 25s', '360 gold · 210 lumber · 25s'),
            u.tier === 1
              ? t('解锁圣地、车间与第 2 位英雄', 'Unlocks Sanctum, Workshop & 2nd Hero')
              : t('解锁狮鹫笼、骑士、坦克与第 3 位英雄', 'Unlocks Aviary, Knights, Tanks & 3rd Hero'),
            'keep_up',
            () => issue({ type: 'upgradeBuilding', id: u.id, to: nextTier }),
            u.upgradingTo ? 'waiting' : '',
          )
        }
        place(
          7,
          'y',
          t('设置集结点', 'Set Rally Point'),
          '',
          t(
            '可指向空地、金矿/林场、建筑或友军/英雄，新单位将自动前往并工作或跟随',
            'Target ground, Gold Mine/Grove, buildings, or allied units/Heroes',
          ),
          { sign: 'rally' },
          () => aim('rally'),
        )
        if (u.queue.length)
          place(
            11,
            'escape',
            t('取消队尾', 'Cancel Last'),
            t('全额退款', 'Full refund'),
            t('取消最后一个排队的单位', 'Refund last queued unit'),
            { sign: 'cancel' },
            () => issue({ type: 'cancel', id: u.id }),
          )
      } else if (u.kind === 'barracks') {
        const bUnits: [number, 'guard' | 'archer' | 'knight' | 'ballista', string][] = [
          [0, 'guard', 'f'],
          [1, 'archer', 'r'],
          [2, 'knight', 'k'],
          [3, 'ballista', 'b'],
        ]
        for (const [slot, k, hk] of bUnits) {
          const req = app.game.recruitReq(k)
          place(
            slot,
            hk,
            t('训练 ', 'Train ') + kindName(k),
            price(k) + (req ? t(' (前置未满足)', ' (Locked)') : ''),
            k === 'ballista'
              ? t('对建筑造成 4 倍伤害', 'Deals 4× vs buildings')
              : k === 'knight'
                ? t('需 3 本 + 铁匠铺', 'Requires Castle + Blacksmith')
                : '',
            k,
            () => issue({ type: 'train', kind: k, id: u.id }),
            req ? 'waiting' : '',
          )
        }
        placeUpgrade(8, 'defend', u)
        placeUpgrade(9, 'longRifles', u)
        placeUpgrade(10, 'animalWar', u)
        place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', { sign: 'rally' }, () => aim('rally'))
        if (u.queue.length)
          place(
            11,
            'escape',
            t('取消队尾', 'Cancel Last'),
            t('全额退款', 'Full refund'),
            '',
            { sign: 'cancel' },
            () => issue({ type: 'cancel', id: u.id }),
          )
      } else if (u.kind === 'altar') {
        const available = wildSide(side)
          ? [app.game.chosenHero, ...house(side).filter((k) => k !== app.game.chosenHero)]
          : app.game.undead
            ? [app.game.chosenHero, ...court.filter((k) => k !== app.game.chosenHero)]
            : HERO_CLASSES
        available.forEach((hc, idx) => {
          const def = HERO_DEFS[hc]
          const rec = app.game.heroRecords.get(hc)
          const alive = app.game.heroes.some((h) => h.heroClass === hc)
          const queued = app.game.units.some(
            (v) => v.team === 0 && v.kind === 'altar' && v.queue.some((entry) => entry.heroClass === hc),
          )
          const isRevive = !!rec?.dead
          const price = app.game.heroPrice(hc)
          const costStr = isRevive
            ? price.gold + t(' 金 · 5 人口 · 12s', ' gold · 5 food · 12s')
            : !price.gold
              ? t('免费 (首位英雄) · 5 人口 · 10s', 'Free (1st Hero) · 5 food · 10s')
              : price.gold + t(' 金 · ', ' gold · ') + price.wood + t(' 木 · 5 人口', ' lumber · 5 food')
          const locked = !isRevive && !alive && !queued && app.game.heroCountAll() >= app.game.maxTier
          place(
            idx,
            def.hotkey,
            (isRevive ? t('复活 ', 'Revive ') : t('召唤 ', 'Summon ')) + t(def.zh, def.en),
            costStr + (locked ? t(' (需升本)', ' (Upgrade base)') : ''),
            t(def.traitZh, def.traitEn),
            hc,
            () => issue({ type: 'summonHero', id: u.id, heroClass: hc }),
            alive || queued || locked ? 'waiting' : '',
          )
        })
        place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', { sign: 'rally' }, () => aim('rally'))
        if (u.queue.length)
          place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', { sign: 'cancel' }, () =>
            issue({ type: 'cancel', id: u.id }),
          )
      } else if (u.kind === 'mill') {
        placeUpgrade(0, 'lumber', u)
        placeUpgrade(1, 'masonry', u)
      } else if (u.kind === 'blacksmith') {
        placeUpgrade(0, 'meleeAtk', u)
        placeUpgrade(1, 'rangedAtk', u)
        placeUpgrade(4, 'plateArmor', u)
        placeUpgrade(5, 'leatherArmor', u)
      } else if (u.kind === 'scout_tower') {
        place(
          0,
          'g',
          t('升级为箭塔', 'Guard Tower'),
          t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'),
          t('对空对地穿刺防御', 'Anti-ground & anti-air tower'),
          'tower',
          () => issue({ type: 'upgradeBuilding', id: u.id, to: 'tower' }),
        )
        place(
          1,
          'c',
          t('升级为炮塔', 'Cannon Tower'),
          t('170 金 · 100 木 · 10s', '170 gold · 100 lumber · 10s'),
          t('重型溅射攻城塔 (需车间)', 'Splash siege tower (Requires Workshop)'),
          'cannon_tower',
          () => issue({ type: 'upgradeBuilding', id: u.id, to: 'cannon_tower' }),
          app.game.hasFinished('workshop') ? '' : 'waiting',
        )
        place(
          2,
          'n',
          t('升级为奥术塔', 'Arcane Tower'),
          t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'),
          t('削蓝、克制召唤物并反隐', 'Feedback, anti-summon & true sight'),
          'arcane_tower',
          () => issue({ type: 'upgradeBuilding', id: u.id, to: 'arcane_tower' }),
        )
      } else if (u.kind === 'vault') {
        const shop: ItemId[] = itemsFor(side)
        shop.forEach((itemId, idx) => {
          const def = ITEM_DEFS[itemId]
          const locked = app.game.maxTier < def.reqTier || !app.game.hero
          place(
            idx,
            def.key,
            t(def.zh, def.en),
            def.gold +
              t(' 金', ' gold') +
              (locked ? t(' (需英雄/升本)', ' (Need Hero / Tier ' + def.reqTier + ')') : ''),
            t(def.descZh, def.descEn),
            itemId,
            () => {
              if (!app.game.hero) return notice(t('请先召唤英雄以购买物品', 'Summon a Hero to buy items'))
              issue({ type: 'buyItem', shopId: u.id, heroId: app.game.hero.id, item: itemId })
            },
            locked ? 'waiting' : '',
          )
        })
      } else if (u.kind === 'sanctum') {
        place(
          0,
          'p',
          t('训练牧师', 'Train Priest'),
          price('priest'),
          t('治疗、驱散与心灵之火', 'Heal, Dispel & Inner Fire'),
          'priest',
          () => issue({ type: 'train', kind: 'priest', id: u.id }),
        )
        place(
          1,
          's',
          t('训练女巫', 'Train Sorceress'),
          price('sorceress'),
          t('减速、隐身与变形术', 'Slow, Invisibility & Polymorph'),
          'sorceress',
          () => issue({ type: 'train', kind: 'sorceress', id: u.id }),
        )
        place(
          2,
          'b',
          t('训练破法者', 'Train Spell Breaker'),
          price('breaker'),
          t('魔免、反馈与法术窃取', 'Spell Immune, Feedback & Steal'),
          'breaker',
          () => issue({ type: 'train', kind: 'breaker', id: u.id }),
        )
        placeUpgrade(8, 'priestTrain', u)
        placeUpgrade(9, 'sorcTrain', u)
        placeUpgrade(10, 'controlMagic', u)
        place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', { sign: 'rally' }, () => aim('rally'))
        if (u.queue.length)
          place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', { sign: 'cancel' }, () =>
            issue({ type: 'cancel', id: u.id }),
          )
      } else if (u.kind === 'workshop') {
        place(
          0,
          'f',
          t('飞行机器', 'Flying Machine'),
          price('copter'),
          t('高速对空侦察飞行器', 'Fast anti-air scout'),
          'copter',
          () => issue({ type: 'train', kind: 'copter', id: u.id }),
        )
        place(
          1,
          'm',
          t('迫击炮小队', 'Mortar Team'),
          price('mortar'),
          t('超远溅射攻城与照明弹', 'Long-range splash & Flare'),
          'mortar',
          () => issue({ type: 'train', kind: 'mortar', id: u.id }),
        )
        place(
          2,
          'e',
          t('蒸汽坦克', 'Siege Engine'),
          price('tank') + (app.game.maxTier < 3 ? t(' (需三阶主城)', ' (Tier 3)') : ''),
          t('重甲魔免拆楼坦克 (需 3 本)', 'Heavy siege tank (Requires Castle)'),
          'tank',
          () => issue({ type: 'train', kind: 'tank', id: u.id }),
          app.game.maxTier >= 3 ? '' : 'waiting',
        )
        placeUpgrade(8, 'flak', u)
        placeUpgrade(9, 'barrage', u)
        placeUpgrade(10, 'siegecraft', u)
        place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', { sign: 'rally' }, () => aim('rally'))
        if (u.queue.length)
          place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', { sign: 'cancel' }, () =>
            issue({ type: 'cancel', id: u.id }),
          )
      } else if (u.kind === 'aviary') {
        place(
          0,
          'g',
          t('狮鹫骑士', 'Gryphon Rider'),
          price('gryphon'),
          t('重型魔法攻击飞行单位', 'Heavy magic air unit'),
          'gryphon',
          () => issue({ type: 'train', kind: 'gryphon', id: u.id }),
        )
        place(
          1,
          'd',
          t('龙鹰骑士', 'Dragonhawk Rider'),
          price('dragonhawk'),
          t('迷雾之云与空中锁链', 'Cloud & Aerial Shackles'),
          'dragonhawk',
          () => issue({ type: 'train', kind: 'dragonhawk', id: u.id }),
        )
        placeUpgrade(8, 'stormHammers', u)
        place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', { sign: 'rally' }, () => aim('rally'))
        if (u.queue.length)
          place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', { sign: 'cancel' }, () =>
            issue({ type: 'cancel', id: u.id }),
          )
      }
    }

    if (!app.replay && u && !u.progress && app.cardMenu === 'main') {
      for (const [ability, spec] of skillsFor(u)) {
        const { slot, key, name, help, mana, souls, range, cd, research } = spec
        const details: string[] = []
        if (spec.reserve && wildSide(side)) details.push(spec.reserve + ' ' + t(...resource[side]))
        if (souls) details.push(souls + t(' 灵魂', souls === 1 ? ' soul' : ' souls'))
        if (mana) details.push(mana + t(' 法力', ' mana'))
        if (range) details.push(t('射程 ', 'Range ') + range)
        if (cd) details.push(t('冷却 ', 'Cooldown ') + cd + 's')
        if (research) {
          const [id, rank] = research
          const tech = UPGRADE_DEFS[id]
          details.push(
            (wildSide(side)
              ? t(...techLabel(side, id))
              : app.game.undead
                ? t(...tombTech[id])
                : t(tech.zh, tech.en)) +
              ' ' +
              rank,
          )
        }
        const locked = research && app.game.upgrades[research[0]] < research[1]
        const toggleable = isAutoCastAbility(ability)
        const autoOn = toggleable ? isAutoCastOn(u, ability) : false
        const helpText = toggleable
          ? t(...help) +
            ' · ' +
            (autoOn ? t('自动施法：开', 'Auto-cast: On') : t('自动施法：关', 'Auto-cast: Off')) +
            t('（右键开关自动施法）', ' (Right-click to toggle auto-cast)')
          : t(...help)
        const btn = place(
          slot,
          key,
          t(...name),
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
    for (let i = 0; i < 12; i++) {
      if (slots[i]) panel.append(slots[i]!)
      else {
        const empty = document.createElement('div')
        empty.className = 'slot empty'
        panel.append(empty)
      }
    }
  }

  return { commands }
}
