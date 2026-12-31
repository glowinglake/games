import { clamp } from '../navigation.ts'
import { type Session } from '../session.ts'
import { modal } from '../ui/common.ts'
import type { createMenus } from '../ui/menu.ts'
import type { createOrders } from './targeting.ts'
import type { createHud } from '../ui/hud.ts'
export function bindKeyboard(
  app: Session,
  menus: ReturnType<typeof createMenus>,
  orders: ReturnType<typeof createOrders>,
  display: ReturnType<typeof createHud>,
) {
  const { view } = app
  const { help, closeDialog, pause, allies, logDialog } = menus
  const { resetMode, issue, selected, select, cycleSubgroup, idleWorker, army, hero } = orders
  const { hud } = display
  let lastGroupKey = '',
    lastGroupTime = 0
  const NUMPAD_SLOT: Record<string, number> = {
    Numpad7: 0,
    Numpad8: 1,
    Numpad4: 2,
    Numpad5: 3,
    Numpad1: 4,
    Numpad2: 5,
  }

  window.onkeydown = (e) => {
    const k = e.key.toLowerCase()
    if (k === 'escape') {
      if (modal()) closeDialog()
      else if (app.mode) resetMode()
      else if (app.cardMenu !== 'main') {
        app.cardMenu = 'main'
        app.hudKey = ''
        hud()
      } else if (selected()?.progress && !app.replay) {
        issue({ type: 'cancelBuild', id: selected()!.id })
      } else if (selected() && !selected()!.mobile && selected()!.queue.length > 0 && !app.replay) {
        issue({ type: 'cancel', id: selected()!.id })
      } else if (!view.menu) pause()
      return
    }
    if (k === 'f10' && !view.menu) {
      e.preventDefault()
      if (modal()) closeDialog()
      else pause()
      return
    }
    if (k === 'f9' && !view.menu) {
      e.preventDefault()
      help()
      return
    }
    if (k === 'f11' && !view.menu) {
      e.preventDefault()
      allies()
      return
    }
    if (k === 'f12' && !view.menu) {
      e.preventDefault()
      logDialog()
      return
    }
    if (modal() || view.menu) return
    if (k === 'pageup' || k === 'pagedown') {
      app.targetZoom = clamp(app.targetZoom + (k === 'pageup' ? 0.15 : -0.15), 0.65, 2)
      e.preventDefault()
    }
    if (['f1', 'f2', 'f3', 'f4', 'f8', 'tab', ' '].includes(k) || (e.ctrlKey && /^\d$/.test(k)))
      e.preventDefault()
    app.held.add(k)
    if (e.repeat) return
    if (k === 'f1') hero()
    else if (k === 'f2') army()
    else if (k === 'f3' || k === 'f4') {
      const lord = app.game.heroes[k === 'f3' ? 1 : 2]
      if (lord) {
        select([lord.id])
        view.panTo(lord)
      }
    } else if (k === 'f8' || k === '.') idleWorker()
    else if (k === 'tab') cycleSubgroup()
    else if (k === ' ') {
      view.yaw = 0
      app.targetZoom = view.zoom = 1
      view.panTo({ x: 361, y: 424 })
    } else if (e.code in NUMPAD_SLOT && selected()?.kind === 'hero') {
      if (!app.replay) issue({ type: 'useItem', slot: NUMPAD_SLOT[e.code], heroId: selected()!.id })
    } else if (/^\d$/.test(k)) {
      if (e.ctrlKey || e.metaKey) app.groups[k] = [...view.selection]
      else if (app.groups[k]) {
        select(app.groups[k])
        const now = performance.now()
        if (lastGroupKey === k && now - lastGroupTime < 340) {
          const lead = app.game.find(app.groups[k][0])
          if (lead) view.panTo(lead)
        }
        lastGroupKey = k
        lastGroupTime = now
      }
    } else app.bindings[k]?.()
  }
  window.onkeyup = (e) => {
    app.held.delete(e.key.toLowerCase())
  }
  window.onblur = () => {
    app.held.clear()
    app.pointerInside = false
    app.drag = app.pan = view.box = undefined
  }
}
