import { ITEM_DEFS, foodCost, stats, type ItemId, type Kind } from '../game.ts'
import { $, t, sound } from '../preferences.ts'
export const modal = () => !$('overlay').hidden

export const itemInfo = (id: ItemId) => {
  const def = ITEM_DEFS[id]
  const icons: Record<ItemId, string> = {
    war_horn: '⚔',
    dew_vial: '☾',
    soul_jar: '✦',
    hp_potion: '🧪',
    mp_potion: '💧',
    scroll_regen: '💚',
    scroll_speed: '📜',
    scroll_tp: '🌀',
    orb_fire: '🔥',
  }
  return { icon: icons[id], name: t(def.zh, def.en), desc: t(def.descZh, def.descEn) }
}

export const fmt = (n: number) =>
  [Math.floor(n / 60), Math.floor(n % 60)].map((x) => String(x).padStart(2, '0')).join(':')
export function button(parent: HTMLElement, text: string, action: () => void, active = false) {
  const b = document.createElement('button')
  b.textContent = text
  b.onclick = () => {
    sound('click')
    action()
  }
  if (active) b.className = 'active'
  parent.append(b)
  return b
}
export function tile(el: HTMLElement, atlas: string, i: number) {
  const n = atlas === 'icons' ? 4 : 3
  el.classList.add(n === 4 ? 'icon' : 'art')
  el.style.setProperty('--x', ((i % n) * 100) / (n - 1) + '%')
  el.style.setProperty('--y', (Math.floor(i / n) * 100) / (n === 4 ? 3 : 1) + '%')
  el.style.setProperty('--img', 'url(/art/' + atlas + '.png)')
}

export function showTip(title: string, costLine: string, body: string) {
  const tip = $('tip')
  tip.replaceChildren()
  const b = document.createElement('b')
  b.textContent = title
  tip.append(b)
  if (costLine) {
    const c = document.createElement('div')
    c.className = 'tip-cost'
    c.textContent = costLine
    tip.append(c)
  }
  if (body) tip.append(document.createTextNode(body))
  tip.hidden = false
}
export function price(k: Kind) {
  const fc = foodCost[k]
  return (
    stats[k][4] +
    t(' 金 · ', ' gold · ') +
    stats[k][5] +
    t(' 木', ' lumber') +
    (fc ? ' · ' + fc + t(' 人口', ' food') : '') +
    ' · ' +
    stats[k][6] +
    's'
  )
}

// Authentic 4x3 (12-slot) Warcraft 3 command card with Classic & Grid (QWER/ASDF/ZXCV) hotkeys

export function setText(el: Element | null, text: string) {
  if (el && el.textContent !== text) el.textContent = text
}
