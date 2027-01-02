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
  const { help, pause, allies, logDialog } = menus
  const { notice, portrait } = labels
  const { idleWorker, army, hero, rallyToHero } = orders
  let campPingIdx = 0
  $('pause').onclick = pause
  $('help').onclick = help
  $('allies').onclick = allies
  $('log').onclick = logDialog
  $('hero-btn').onclick = () => {
    if (app.mode === 'rally' && rallyToHero(app.game.hero)) return
    sound('click')
    hero()
  }
  $('hero-btn').oncontextmenu = (e) => {
    e.preventDefault()
    rallyToHero(app.game.hero)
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
    const keep = app.game.units.find((u) => u.team === 0 && u.kind === 'keep' && u.hp > 0)
    view.panTo(keep ?? app.game.map.playerBase)
  }
  $('btn-ping').onclick = () => {
    sound('click')
    const mapCamps = app.game.map.camps
    if (!mapCamps.length) return
    const p = mapCamps[campPingIdx++ % mapCamps.length]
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
