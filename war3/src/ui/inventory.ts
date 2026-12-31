import { type Entity } from '../game.ts'
import { $, t, sound } from '../preferences.ts'
import { itemInfo, showTip } from './common.ts'
import type { createOrders } from '../input/targeting.ts'
export function createInventory(orders: ReturnType<typeof createOrders>) {
  const { issue } = orders
  const NUMPAD_BADGES = ['N7', 'N8', 'N4', 'N5', 'N1', 'N2']

  function renderInventory(u?: Entity) {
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
        b.className = 'inv-slot filled'
        b.title = meta.name + ' [' + badge + '] · ' + meta.desc
        b.innerHTML = meta.icon + '<em>' + slot.charges + '</em><kbd>' + badge + '</kbd>'
        b.onmouseenter = () =>
          showTip(meta.name + ' [' + badge + ']', t('剩余次数: ', 'Charges: ') + slot.charges, meta.desc)
        b.onmouseleave = () => ($('tip').hidden = true)
        b.onclick = () => {
          sound('click')
          issue({ type: 'useItem', slot: i, heroId: u!.id })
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
