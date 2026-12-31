import { camps } from '../game.ts'
import { $, options as o, t, persist, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import type { createMenus } from './menu.ts'
import type { createLabels } from './labels.ts'
import type { createOrders } from '../input/targeting.ts'
export function bindControls(
  app: Session,
  menus: ReturnType<typeof createMenus>,
  labels: ReturnType<typeof createLabels>,
  orders: ReturnType<typeof createOrders>,
) {
  const { view } = app
  const { help, menu, pause, allies, logDialog } = menus
  const { notice, portrait } = labels
  const { idleWorker, army, hero } = orders
  let campPingIdx = 0
  document.onfullscreenchange = menu
  $('pause').onclick = pause
  $('help').onclick = help
  $('allies').onclick = allies
  $('log').onclick = logDialog
  $('hero-btn').onclick = () => {
    sound('click')
    hero()
  }
  portrait($('idle-art'), 'worker')
  $('idle-btn').onclick = () => {
    sound('click')
    idleWorker()
  }
  $('btn-home').onclick = () => {
    sound('click')
    view.yaw = 0
    app.targetZoom = view.zoom = 1
    view.panTo({ x: 361, y: 424 })
  }
  $('btn-ping').onclick = () => {
    sound('click')
    const p = camps[campPingIdx++ % camps.length]
    view.pingAt(p)
    notice(t('已在小地图标记中立营地', 'Neutral camp pinged on minimap'))
  }
  $('btn-fog').onclick = () => {
    sound('click')
    view.fogTint = !view.fogTint
    $('btn-fog').classList.toggle('active', view.fogTint)
  }
  $('btn-army').onclick = () => {
    sound('click')
    army()
  }
  $('btn-bars').onclick = () => {
    sound('click')
    o.bars = !o.bars
    persist()
    $('btn-bars').classList.toggle('active', o.bars)
  }
}
