import {
  getFaction,
  getKindCopy,
  getUpgradeDescCopy,
  getUpgradeNameCopy,
  upgradeCost,
} from '../factions/index.ts'
import { UPGRADE_DEFS, type Entity, type UpgradeId } from '../game.ts'
import type { createOrders } from '../input/targeting.ts'
import { $, options as o, sound, t } from '../preferences.ts'
import { type Session } from '../session.ts'
import { renderBuildingCard } from './cards/buildingCards.ts'
import type { CardContext, PlaceFn } from './cards/types.ts'
import {
  renderBuildCard,
  renderMobileCard,
  renderSkillCard,
  renderUnitAbilities,
} from './cards/unitCards.ts'
import { showTip } from './common.ts'
import { applyCommandIcon } from './icons.ts'
import type { createLabels } from './labels.ts'

export { isAutoCastAbility, isAutoCastOn } from './cards/unitCards.ts'
export type { AutoCastAbility } from './cards/types.ts'

const GRID_KEYS = ['q', 'w', 'e', 'r', 'a', 's', 'd', 'f', 'z', 'x', 'c', 'v']

export function createCard(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  orders: ReturnType<typeof createOrders>,
  refresh: () => void,
) {
  const { kindName, notice } = labels
  const { aim, issue } = orders

  function commands(u?: Entity) {
    app.bindings = {}
    const panel = $('commands')
    panel.replaceChildren()
    $('tip').hidden = true
    const side = app.game.faction
    const faction = getFaction(side)
    const slots: (HTMLButtonElement | null)[] = Array(12).fill(null)

    const place: PlaceFn = (slot, classicKey, titleBase, costLine, body, icon, fn, extraClass = '') => {
      const key = classicKey === 'escape' ? 'escape' : o.gridKeys ? GRID_KEYS[slot] : classicKey
      const labelKey = key === 'escape' ? 'Esc' : key.toUpperCase()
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
      applyCommandIcon(b, side, icon, app.game.history.champion)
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
        t(...getUpgradeNameCopy(side, upId)) + (def.maxLevel > 1 ? ' (' + (lv + 1) + ')' : ''),
        costText,
        t(...getUpgradeDescCopy(side, upId, (k) => getKindCopy(side, k))),
        upId === 'siegecraft' ? 11 : upId,
        () => issue({ type: 'startUpgrade', id: bld.id, upgrade: upId }),
        locked || bld.researching ? 'waiting' : '',
      )
    }

    const ctx: CardContext = {
      app,
      side,
      faction,
      u,
      place,
      placeUpgrade,
      kindName,
      notice,
      aim,
      issue,
      refresh,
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
      renderBuildCard(ctx)
    } else if (u?.mobile && u.kind === 'hero' && u.heroClass && app.cardMenu === 'skills') {
      renderSkillCard(ctx, u)
    } else if (u?.mobile) {
      renderMobileCard(ctx, u)
    } else if (u && !u.mobile) {
      renderBuildingCard(ctx, u)
    }

    if (!app.replay && u && !u.progress && app.cardMenu === 'main') {
      renderUnitAbilities(ctx, u)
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
