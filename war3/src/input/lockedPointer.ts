import { $, options, t } from '../preferences.ts'
import type { Session } from '../session.ts'
import { modal } from '../ui/common.ts'
import { moveCursor } from './cursor.ts'

// Chromium holds the system pointer stationary. Route the visible cursor to the
// same battlefield, minimap and HUD handlers used by the browser.
export function bindLockedPointer(app: Session, pause: () => void, notice: (text: string) => void) {
  const { view } = app
  const cursor = document.createElement('div')
  cursor.id = 'game-cursor'
  cursor.hidden = true
  cursor.setAttribute('aria-hidden', 'true')
  document.body.append(cursor)
  let position = { x: 0, y: 0 }
  let hover: Element | null = null
  let pressed: Element | null = null
  let pending = false
  let width = innerWidth
  let height = innerHeight
  let moved = false
  let usingRaw = false
  let buttons = 0
  const active = () => !view.menu && !modal()
  const wanted = () =>
    options.lockCursor &&
    active() &&
    document.hasFocus() &&
    typeof document.body.requestPointerLock === 'function'
  const locked = () => document.pointerLockElement === document.body

  function hit() {
    const element = document.elementFromPoint(position.x, position.y)
    return element?.closest('button') ?? element
  }

  function updateHover(next: Element | null) {
    if (next === hover) return
    hover?.classList.remove('cursor-hover')
    hover?.dispatchEvent(new MouseEvent('mouseleave'))
    hover = next
    app.pointerOverControl = next === view.mini || next instanceof HTMLButtonElement
    if (hover instanceof HTMLButtonElement) {
      hover.classList.add('cursor-hover')
      hover.dispatchEvent(new MouseEvent('mouseenter'))
    }
  }

  // Only relative input and a compositor transform belong on the high-rate
  // path. Never wait for the world render or read layout to move the arrow.
  function move(dx: number, dy: number, held: number) {
    position = moveCursor(position, dx, dy, width, height)
    app.pointer = position
    app.pointerInside = true
    moved = true
    buttons = held
    const x = position.x > width - 25 ? -1 : 1
    const y = position.y > height - 30 ? -1 : 1
    cursor.style.transform = `translate3d(${position.x}px,${position.y}px,0) scale(${x},${y})`
  }

  // Raw and compatibility mouse events can be coalesced into different
  // groups. Once raw deltas are available, stick to that stream until unlock.
  // Keep mousemove as a fallback for browsers that don't deliver raw input.
  function raw(event: Event) {
    const e = event as PointerEvent
    if (e.target !== document.body || (!e.movementX && !e.movementY)) return
    if (!usingRaw) {
      usingRaw = true
      document.body.removeEventListener('mousemove', motion)
    }
    move(e.movementX, e.movementY, e.buttons)
  }
  function motion(e: MouseEvent) {
    if (e.target !== document.body) return
    move(e.movementX, e.movementY, e.buttons)
  }

  function draw() {
    cursor.classList.toggle(
      'action',
      hover instanceof HTMLButtonElement || (hover === view.canvas && !!view.hover),
    )
    cursor.classList.toggle('target', !!app.mode && (hover === view.canvas || hover === view.mini))
  }

  // Sample the HUD once before camera movement. Flush a captured drag before
  // mouseup too, so even a press, drag and release within one frame works.
  function flush() {
    if (!moved && hover?.isConnected) return
    const captured = pressed instanceof HTMLCanvasElement ? pressed : null
    const target = captured ?? hit()
    updateHover(target)
    if (captured && moved) {
      captured.dispatchEvent(
        new PointerEvent('pointermove', {
          clientX: position.x,
          clientY: position.y,
          buttons,
          pointerType: 'mouse',
        }),
      )
    }
    moved = false
  }

  function route(e: MouseEvent) {
    if (e.target !== document.body || !locked() || !active()) return
    const down = e.type === 'mousedown'
    if (pressed instanceof HTMLCanvasElement && moved) flush()
    const under = hit()
    if (down) pressed = under
    const target = pressed instanceof HTMLCanvasElement ? pressed : under
    updateHover(target)
    const init: MouseEventInit = {
      bubbles: true,
      cancelable: true,
      clientX: position.x,
      clientY: position.y,
      button: e.button,
      buttons: e.buttons,
      shiftKey: e.shiftKey,
      ctrlKey: e.ctrlKey,
      altKey: e.altKey,
      metaKey: e.metaKey,
    }
    if (e instanceof WheelEvent) {
      if (target === view.canvas) target.dispatchEvent(new WheelEvent('wheel', { ...init, deltaY: e.deltaY }))
      return
    }
    target?.dispatchEvent(
      new PointerEvent(down ? 'pointerdown' : 'pointerup', {
        ...init,
        pointerType: 'mouse',
        isPrimary: true,
      }),
    )
    if (down && e.button === 2 && target instanceof HTMLButtonElement)
      target.dispatchEvent(new MouseEvent('contextmenu', init))
    if (!down) {
      if (e.button === 0 && pressed === under && under instanceof HTMLButtonElement && !under.disabled)
        under.dispatchEvent(new MouseEvent('click', init))
      pressed = null
      updateHover(under)
    }
    draw()
  }

  for (const name of ['mousedown', 'mouseup', 'wheel'] as const)
    document.body.addEventListener(name, route, { passive: true })

  function clear() {
    document.body.removeEventListener('pointerrawupdate', raw)
    document.body.removeEventListener('mousemove', motion)
    usingRaw = moved = false
    cursor.hidden = true
    pressed = null
    updateHover(null)
    app.pointerInside = false
    app.drag = app.pan = view.box = undefined
  }
  function sync() {
    if (!wanted()) {
      if (locked()) document.exitPointerLock()
      if (!cursor.hidden) clear()
      return
    }
    if (locked() || pending) return
    pending = true
    // Request during the Start or Back gesture. Some browsers only signal
    // failure via pointerlockerror, others also return a rejected promise.
    document.body.requestPointerLock()?.catch(failed)
  }

  function failed() {
    if (!pending) return
    pending = false
    if (!wanted()) return
    pause()
    notice(
      t(
        '鼠标锁定失败，请点击返回重试或在设置中关闭锁定',
        'Mouse lock failed. Click Back to retry or disable it in Settings.',
      ),
    )
  }
  document.addEventListener('pointerlockerror', failed)
  document.addEventListener('pointerlockchange', () => {
    pending = false
    if (!locked()) {
      const lost = !cursor.hidden
      clear()
      if (lost && active()) pause()
      return
    }
    if (!wanted()) return sync()
    position = app.pointerInside
      ? moveCursor(app.pointer, 0, 0, innerWidth, innerHeight)
      : { x: innerWidth / 2, y: innerHeight / 2 }
    cursor.hidden = false
    document.body.addEventListener('pointerrawupdate', raw, { passive: true })
    document.body.addEventListener('mousemove', motion, { passive: true })
    move(0, 0, 0)
  })
  window.addEventListener('resize', () => {
    width = innerWidth
    height = innerHeight
    if (locked()) move(0, 0, buttons)
  })
  window.addEventListener('blur', () => {
    if (active() && (locked() || pending)) pause()
  })
  // The existing menu, replay and pause flows all change these two flags.
  const visibility = new MutationObserver(() => sync())
  for (const id of ['overlay', 'play'])
    visibility.observe($(id), { attributes: true, attributeFilter: ['hidden'] })
  return { draw, flush }
}
