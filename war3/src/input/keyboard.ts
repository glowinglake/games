import { clamp, distance } from '../navigation.ts'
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
  const { hud, group } = display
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
      // A locked Escape must never also cancel queued units or construction.
      if (document.pointerLockElement) {
        document.exitPointerLock()
        return
      }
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
    // Shift and macOS Option turn digits into symbols in event.key.
    const digit = /^Digit[0-9]$/.test(e.code) ? e.code[5] : !e.code && /^[0-9]$/.test(k) ? k : ''
    if (digit) {
      e.preventDefault()
      if (!e.repeat) group(digit, e)
      return
    }
    if (k === 'pageup' || k === 'pagedown') {
      app.targetZoom = clamp(app.targetZoom + (k === 'pageup' ? 0.15 : -0.15), 0.65, 2)
      e.preventDefault()
    }
    if (['f1', 'f2', 'f3', 'f4', 'f8', 'tab', ' '].includes(k))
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
    else if (k === 'tab') cycleSubgroup(e.shiftKey)
    else if (k === ' ') {
      view.yaw = 0
      app.targetZoom = view.zoom = 1
      const alert = app.game.lastAlert
      if (alert && app.game.tick - alert.tick <= 200 && distance(view.center, alert) >= 60) {
        view.panTo(alert)
      } else {
        const keep = app.game.units.find((u) => u.team === 0 && u.kind === 'keep' && u.hp > 0)
        view.panTo(keep ?? app.game.map.playerBase)
      }
    } else if (e.code in NUMPAD_SLOT && selected()?.kind === 'hero') {
      if (!app.replay) issue({ type: 'useItem', slot: NUMPAD_SLOT[e.code], heroId: selected()!.id })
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
