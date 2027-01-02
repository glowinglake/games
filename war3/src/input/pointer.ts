import { clamp, distance } from '../navigation.ts'
import { $, options as o, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import { modal } from '../ui/common.ts'
import { compatible, subgroup } from '../ui/selection.ts'
import type { createOrders } from './targeting.ts'
export function bindPointer(app: Session, orders: ReturnType<typeof createOrders>) {
  const { view } = app
  const { resetMode, selected, select, order } = orders
  let lastClickTime = 0,
    lastClickUnitId = -1
  function miniPoint(e: PointerEvent | MouseEvent) {
    const r = view.mini.getBoundingClientRect()
    return {
      x: ((e.clientX - r.left) / r.width) * app.game.map.w,
      y: ((e.clientY - r.top) / r.height) * app.game.map.h,
    }
  }
  view.mini.onpointerdown = (e) => {
    if (e.button === 2 && app.mode) {
      resetMode()
      return
    }
    if (e.button === 2 || app.mode) {
      if (!app.replay) order(miniPoint(e), e.button === 2, e.shiftKey)
      return
    }
    view.panTo(miniPoint(e))
  }
  view.mini.onpointermove = (e) => {
    if (e.buttons === 1 && !app.mode) view.panTo(miniPoint(e))
  }
  window.oncontextmenu = (e) => e.preventDefault()

  window.addEventListener('pointermove', (e) => {
    if (document.pointerLockElement && e.isTrusted) return
    app.pointer = { x: e.clientX, y: e.clientY }
    app.pointerInside = true
    const el = e.target as HTMLElement | null
    app.pointerOverControl = !!el?.closest('button, input, #map, #dialog')
  })
  document.addEventListener('mouseleave', () => {
    if (!document.pointerLockElement) app.pointerInside = false
  })

  function cursor(e: PointerEvent) {
    app.pointer = { x: e.clientX, y: e.clientY }
    app.pointerInside = true
    view.cursor = view.world(app.pointer.x, app.pointer.y)
    view.hover = view.hit(app.game, view.cursor, app.pointer)
  }
  const field = view.canvas
  field.onpointerdown = (e) => {
    if (view.menu || modal()) return
    cursor(e)
    if (e.isTrusted) field.setPointerCapture(e.pointerId)
    if (e.button === 1) {
      app.pan = app.pointer
      return
    }
    if (e.button === 2) {
      if (app.mode) resetMode()
      else if (!app.replay) order(view.cursor, true, e.shiftKey)
      return
    }
    if (app.mode) order(view.cursor, false, e.shiftKey)
    else if (e.button === 0) app.drag = { x: e.clientX, y: e.clientY }
  }
  field.onpointermove = (e) => {
    if (view.menu || modal()) return
    // Pointer events may arrive much faster than the display. Only clicks
    // need a synchronous mesh pick. Hover is resolved once in the frame loop.
    if (!app.pan && !app.drag) return
    app.pointer = { x: e.clientX, y: e.clientY }
    if (app.pan) {
      view.pan((app.pan.x - app.pointer.x) / view.scale, (app.pan.y - app.pointer.y) / view.scale)
      app.pan = app.pointer
    }
    if (app.drag && (view.box || distance(app.drag, app.pointer) >= 8))
      view.box = { x0: app.drag.x, y0: app.drag.y, x1: app.pointer.x, y1: app.pointer.y }
  }
  field.onpointerup = (e) => {
    if (e.button === 1) {
      app.pan = undefined
      return
    }
    if (e.button !== 0 || !app.drag || view.menu || modal()) return
    app.pan = undefined
    cursor(e)
    const box = view.box
    if (box) {
      box.x1 = app.pointer.x
      box.y1 = app.pointer.y
    }
    let ids = e.shiftKey ? view.selection : []
    if (box) {
      const units = app.game.units.filter(
        (u) => !u.team && u.mobile && view.actors.get(u.id)?.model.visible && view.enclosedBox(u, box),
      )
      if (units.length === 0) {
        if (Math.hypot(box.x1 - box.x0, box.y1 - box.y0) < 24 && view.hover && !view.hover.team) {
          ids = ids.concat(view.hover.id)
        } else {
          resetMode()
          return
        }
      } else {
        const army = units.filter((u) => u.kind !== 'worker')
        if (!selected()?.mobile) ids = []
        ids = ids.concat((army.length ? army : units).map((u) => u.id))
      }
    } else if (view.hover && !view.hover.team) {
      const u = view.hover
      const now = performance.now()
      const current = selected()
      const extend = e.shiftKey && current && compatible(current, u)
      if (e.ctrlKey || e.altKey || (!e.shiftKey && u.id === lastClickUnitId && now - lastClickTime < 340)) {
        const bottom = $('bottom').offsetTop
        const same = app.game.units
          .filter((v) => {
            if (v.team !== 0 || subgroup(v) !== subgroup(u) || v.id === u.id) return false
            const sp = view.project(v, 14)
            return sp.x >= 0 && sp.x <= innerWidth && sp.y >= 44 && sp.y <= bottom + 20
          })
          .map((v) => v.id)
        ids = (extend ? ids : []).concat(u.id, same)
        lastClickUnitId = -1
      } else {
        lastClickUnitId = e.shiftKey ? -1 : u.id
        lastClickTime = now
        ids =
          extend
            ? ids.includes(u.id)
              ? ids.filter((id) => id !== u.id)
              : ids.concat(u.id)
            : [u.id]
      }
    }
    select(ids)
    sound('click')
  }
  field.onpointerleave = () => {
    view.hover = undefined
  }
  field.onwheel = (e) => {
    if (view.menu || modal()) return
    app.targetZoom = clamp(app.targetZoom * Math.exp(-e.deltaY * 0.001), 0.65, 2)
  }

  function edgeVector(): [number, number] {
    const speedSetting = o.edgeScroll ?? 0.55
    if (
      speedSetting <= 0 ||
      !app.pointerInside ||
      app.pan ||
      app.drag ||
      app.pointer.x < 0 ||
      app.pointer.y < 0
    )
      return [0, 0]
    const margin = app.pointerOverControl ? 6 : 18
    const w = innerWidth
    const h = innerHeight
    let ex = 0
    let ey = 0
    if (app.pointer.x < margin) ex = -(0.35 + 0.65 * (1 - clamp(app.pointer.x / margin, 0, 1)))
    else if (app.pointer.x > w - margin) ex = 0.35 + 0.65 * (1 - clamp((w - app.pointer.x) / margin, 0, 1))
    if (app.pointer.y < margin) ey = -(0.35 + 0.65 * (1 - clamp(app.pointer.y / margin, 0, 1)))
    else if (app.pointer.y > h - margin) ey = 0.35 + 0.65 * (1 - clamp((h - app.pointer.y) / margin, 0, 1))
    return [ex, ey]
  }

  return { edgeVector }
}
