import { options as o, persist, t } from '../preferences.ts'
import type { Session } from '../session.ts'
import { button } from './common.ts'

function syncSlider(a: HTMLInputElement) {
  a.style.setProperty('--attr-min', a.min || '0')
  a.style.setProperty('--attr-max', a.max || '100')
  a.style.setProperty('--control-value', a.value)
}

export function renderSettings(
  parent: HTMLElement,
  app: Session,
  onMenuRefresh: () => void,
  refresh: () => void,
) {
  const { view } = app
  parent.replaceChildren()
  const row = (label = '') => {
    const r = document.createElement('div')
    r.className = 'row'
    if (label) r.innerHTML = '<span>' + label + '</span>'
    parent.append(r)
    return r
  }
  for (const k of ['music', 'fx'] as const) {
    const r = row(k === 'music' ? t('音乐', 'Music') : t('音效', 'Effects'))
    const a = document.createElement('input')
    a.type = 'range'
    a.min = '0'
    a.max = '100'
    a.step = '1'
    a.value = String(Math.round(o[k] * 100))
    a.setAttribute('aria-label', k)
    a.setAttribute('aria-valuetext', a.value + '%')
    const val = document.createElement('span')
    val.className = 'val'
    val.textContent = a.value + '%'
    syncSlider(a)
    a.oninput = () => {
      o[k] = Number(a.value) / 100
      val.textContent = a.value + '%'
      a.setAttribute('aria-valuetext', val.textContent)
      syncSlider(a)
      persist()
    }
    r.append(a, val)
  }
  const er = row(t('边缘滚屏', 'Edge scroll'))
  const ea = document.createElement('input')
  ea.type = 'range'
  ea.min = '0'
  ea.max = '100'
  ea.step = '5'
  ea.value = String(Math.round((o.edgeScroll ?? 0.55) * 100))
  ea.setAttribute('aria-label', 'edgeScroll')
  const evalEl = document.createElement('span')
  evalEl.className = 'val'
  const fmtEdge = (v: number) => (v === 0 ? t('关', 'Off') : v + '%')
  evalEl.textContent = fmtEdge(Number(ea.value))
  ea.setAttribute('aria-valuetext', evalEl.textContent)
  syncSlider(ea)
  ea.oninput = () => {
    const v = Number(ea.value)
    o.edgeScroll = v / 100
    evalEl.textContent = fmtEdge(v)
    ea.setAttribute('aria-valuetext', evalEl.textContent)
    syncSlider(ea)
    persist()
  }
  er.append(ea, evalEl)

  const q = row(t('画质', 'Quality'))
  ;[t('自动', 'Auto'), t('低', 'Low'), t('中', 'Med'), t('高', 'High'), t('极致', 'Ultra')].forEach(
    (s, i) =>
      button(
        q,
        s,
        () => {
          o.quality = i
          persist()
          refresh()
        },
        i === o.quality,
      ),
  )
  const desc = document.createElement('div')
  desc.className = 'desc'
  desc.innerText =
    o.quality === 1
      ? t('精简光效，优先帧率', 'Reduced lighting for speed')
      : t('边缘平滑，环境光遮蔽，更多动态灯光', 'Smooth edges, soft shadows and dynamic light')
  parent.append(desc)
  const hk = row(t('热键模式', 'Hotkeys'))
  for (const grid of [false, true])
    button(
      hk,
      grid ? t('网格 (QWER)', 'Grid (QWER)') : t('经典', 'Classic'),
      () => {
        o.gridKeys = grid
        persist()
        refresh()
        app.hudKey = ''
      },
      !!o.gridKeys === grid,
    )
  const checks = row()
  for (const k of ['bars', 'fps'] as const) {
    const label = document.createElement('label'),
      check = document.createElement('input')
    check.type = 'checkbox'
    check.checked = o[k]
    check.onchange = () => {
      o[k] = check.checked
      persist()
    }
    label.append(
      check,
      k === 'bars' ? t('显示血条和法力条', 'Health & mana bars') : t('显示帧率', 'Show FPS'),
    )
    checks.append(label)
  }
  if (typeof document.body.requestPointerLock === 'function') {
    const label = document.createElement('label')
    const enabled = document.createElement('input')
    enabled.type = 'checkbox'
    enabled.checked = o.lockCursor
    enabled.onchange = () => {
      o.lockCursor = enabled.checked
      persist()
      if (view.menu && parent.id !== 'settings') onMenuRefresh()
    }
    enabled.id = parent.id === 'settings' ? 'lock-cursor' : 'dialog-lock-cursor'
    label.append(enabled, t('锁定鼠标 · Esc 释放', 'Lock cursor · Esc to release'))
    const r = row()
    r.append(label)
    if (parent.id === 'settings' && window === window.top)
      button(r, t('小窗口', 'Play in frame'), () => location.assign('./frame.html'))
    else if (parent.id === 'settings' && window.frameElement?.id === 'emberfall-frame')
      button(r, t('铺满标签页', 'Fill tab'), () => window.parent.location.assign('./'))
  }
  const lang = row('语言 / Language')
  lang.classList.add('small')
  for (const en of [false, true])
    button(
      lang,
      en ? 'English' : '中文',
      () => {
        o.english = en
        persist()
        onMenuRefresh()
        refresh()
        app.hudKey = ''
      },
      o.english === en,
    )
}
