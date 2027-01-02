import { type Entity } from '../game.ts'
import { distance } from '../navigation.ts'
import { $, t, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import { itemInfo, showTip } from './common.ts'
import type { createLabels } from './labels.ts'
import type { createOrders } from '../input/targeting.ts'
export function createInventory(orders: ReturnType<typeof createOrders>) {
  const { issue } = orders
  const NUMPAD_BADGES = ['N7', 'N8', 'N4', 'N5', 'N1', 'N2']

  function renderInventory(u?: Entity, app?: Session, labels?: ReturnType<typeof createLabels>) {
    const grid = $('inv-grid')
    grid.replaceChildren()
    const showItems = !!u && u.kind === 'hero'
    for (let i = 0; i < 6; i++) {
      const slot = showItems ? u.items[i] : null
      const b = document.createElement('button')
      b.dataset.slot = String(i)
      if (slot) {
        const meta = itemInfo(slot.id)
        const badge = NUMPAD_BADGES[i]
        const actionHint = t(
          '右键出售/转移 · Shift+右键丢弃',
          'Right-click: sell/transfer · Shift+Right-click: drop',
        )
        b.className = 'inv-slot filled'
        b.title = meta.name + ' [' + badge + '] · ' + meta.desc + ' · ' + actionHint
        b.innerHTML = meta.icon + '<em>' + slot.charges + '</em><kbd>' + badge + '</kbd>'
        b.onmouseenter = () =>
          showTip(
            meta.name + ' [' + badge + ']',
            t('剩余次数: ', 'Charges: ') + slot.charges,
            meta.desc + ' · ' + actionHint,
          )
        b.onmouseleave = () => ($('tip').hidden = true)
        b.onclick = () => {
          sound('click')
          issue({ type: 'useItem', slot: i, heroId: u!.id })
        }
        b.oncontextmenu = (e) => {
          e.preventDefault()
          if (!app || !labels || app.replay || u!.hp <= 0) return
          const { notice, kindName } = labels
          if (e.shiftKey) {
            issue({ type: 'dropItem', heroId: u!.id, slot: i })
            if (!u!.items[i]) notice(t('已丢弃 ', 'Dropped ') + meta.name)
            return
          }
          const vault = app.game.units
            .filter(
              (v) =>
                v.team === 0 &&
                v.kind === 'vault' &&
                !v.progress &&
                v.hp > 0 &&
                distance(u!, v) <= 260,
            )
            .sort((a, b) => distance(u!, a) - distance(u!, b))[0]
          if (vault) {
            const before = app.game.gold
            issue({ type: 'sellItem', shopId: vault.id, heroId: u!.id, slot: i })
            const gained = app.game.gold - before
            if (gained > 0 || !u!.items[i])
              notice(t('已出售 ', 'Sold ') + meta.name + (gained > 0 ? t(' (+' + gained + ' 金)', ' (+' + gained + 'g)') : ''))
            return
          }
          const other = app.game.units
            .filter(
              (v) =>
                v.team === 0 &&
                v.kind === 'hero' &&
                v.hp > 0 &&
                v.id !== u!.id &&
                distance(u!, v) <= 200,
            )
            .sort((a, b) => distance(u!, a) - distance(u!, b))[0]
          if (other) {
            const prevCharges = slot.charges
            const prevId = slot.id
            issue({ type: 'transferItem', fromHeroId: u!.id, toHeroId: other.id, slot: i })
            const after = u!.items[i]
            if (!after || after.id !== prevId || after.charges < prevCharges) {
              notice(
                t('已转移 ', 'Transferred ') +
                  meta.name +
                  t(' → ', ' to ') +
                  kindName('hero', 1, other.heroClass),
              )
            }
            return
          }
          sound('error')
          notice(
            t(
              '右键：靠近商店出售 / 靠近友方英雄转移 · Shift+右键丢弃',
              'Right-click near Shop to sell or Hero to transfer · Shift+Right-click to drop',
            ),
          )
        }
      } else {
        b.className = 'inv-slot empty'
        b.disabled = true
      }
      grid.append(b)
    }
  }

  return { renderInventory }
}
