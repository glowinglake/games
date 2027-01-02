import type { Session } from '../session.ts'
import type { createOrders } from '../input/targeting.ts'
import { staticPortrait } from '../scene/portraitArt.ts'
import { $, options, sound, t } from '../preferences.ts'
import type { createLabels } from './labels.ts'
import { addMembers, groupKeys, sortSelection } from './selection.ts'
import { showTip } from './common.ts'

type Modifiers = Pick<KeyboardEvent, 'ctrlKey' | 'altKey' | 'metaKey' | 'shiftKey'>

export function createControlGroups(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  select: ReturnType<typeof createOrders>['select'],
) {
  const { view } = app
  const bar = $('control-groups')
  const buttons = new Map<string, HTMLButtonElement>()
  let lastRecall: { members: number[]; time: number } | undefined

  function clear(key: string) {
    delete app.groups[key]
    lastRecall = undefined
    $('tip').hidden = true
    render()
  }

  function group(key: string, event: Modifiers) {
    const saved = app.groups[key]
    if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) {
      lastRecall = undefined
      const replace = event.ctrlKey || event.altKey || event.metaKey
      const { members, error } = replace
        ? { members: sortSelection(app.game, view.selection), error: '' }
        : addMembers(app.game, saved ?? [], view.selection)
      if (error === 'type')
        return labels.notice(t('请分开编组部队和不同类型的建筑', 'Group troops or buildings of one type.'))
      if (error === 'full') labels.notice(t('每队最多 12 个单位', 'Group limit reached (12)'))
      if (!members.length) return clear(key)
      app.groups[key] = members
      render()
      return
    }
    if (!saved) return
    const members = sortSelection(app.game, saved)
    if (!members.length) return clear(key)
    const now = performance.now()
    const center = lastRecall?.members === saved && now - lastRecall.time < 340
    lastRecall = center ? undefined : { members: saved, time: now }
    select(members)
    if (center) {
      let x = 0, y = 0
      for (const id of members) {
        const u = app.game.find(id)!
        x += u.x
        y += u.y
      }
      view.panTo({ x: x / members.length, y: y / members.length })
    }
  }

  for (const key of groupKeys) {
    const button = document.createElement('button')
    button.dataset.group = key
    button.hidden = true
    button.onclick = (e) => {
      sound('click')
      group(key, e)
    }
    button.oncontextmenu = (e) => {
      e.preventDefault()
      clear(key)
    }
    button.onmouseenter = () => {
      const names = new Map<string, number>()
      for (const id of app.groups[key] ?? []) {
        const u = app.game.find(id)
        if (!u) continue
        const name = labels.kindName(u.kind, u.tier, u.heroClass)
        names.set(name, (names.get(name) ?? 0) + 1)
      }
      showTip(
        t('编队 ', 'Group ') + key,
        [...names].map(([name, n]) => name + ' × ' + n).join(' · '),
        t('双击定位 · Shift 添加 · Ctrl 或 Option 替换 · 右键清除',
          'Double-click to center. Shift adds, Ctrl or Option replaces. Right-click to clear.'),
      )
    }
    button.onmouseleave = () => ($('tip').hidden = true)
    buttons.set(key, button)
    bar.append(button)
  }

  function render() {
    let count = 0
    for (const [key, button] of buttons) {
      let ids = app.groups[key]
      if (ids && ids.some((id) => !app.game.find(id))) {
        ids = ids.filter((id) => app.game.find(id))
        if (ids.length) app.groups[key] = ids
        else delete app.groups[key]
      }
      if (!ids?.length) {
        if (!button.hidden) button.hidden = true
        continue
      }
      count++
      const lead = app.game.find(ids[0])!
      const sig = [app.game.faction, lead.kind, lead.heroClass, lead.tier, ids.length, options.english].join('/')
      if (button.dataset.sig !== sig) {
        button.dataset.sig = sig
        const portrait = document.createElement('span')
        if (lead.heroClass) staticPortrait(portrait, lead.heroClass)
        else labels.portrait(portrait, lead.kind)
        const digit = document.createElement('kbd')
        digit.textContent = key
        const size = document.createElement('b')
        size.textContent = String(ids.length)
        button.replaceChildren(portrait, digit, size)
        button.setAttribute('aria-label', t('编队 ', 'Group ') + key + ' · ' +
          labels.kindName(lead.kind, lead.tier, lead.heroClass) + ' × ' + ids.length)
      }
      if (button.hidden) button.hidden = false
      const active = ids.length === view.selection.length && ids.every((id) => view.selection.includes(id))
      if (button.ariaPressed !== String(active)) button.ariaPressed = String(active)
    }
    if (bar.hidden !== !count) bar.hidden = !count
  }

  return { group, render }
}
