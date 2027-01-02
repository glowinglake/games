import { bindLockedPointer } from './input/lockedPointer.ts'
import { View, loaded } from './view.ts'
import { LivePortrait } from './scene/portrait.ts'
import { $ } from './preferences.ts'
import { createSession } from './session.ts'
import { createLabels } from './ui/labels.ts'
import { createOrders } from './input/targeting.ts'
import { createCard } from './ui/commandCard.ts'
import { createInventory } from './ui/inventory.ts'
import { createHud } from './ui/hud.ts'
import { createMenus } from './ui/menu.ts'
import { bindPointer } from './input/pointer.ts'
import { bindKeyboard } from './input/keyboard.ts'
import { bindControls } from './ui/controls.ts'
import { startLoop } from './loop.ts'
if (
  !document
    .querySelector<HTMLCanvasElement>('#world')!
    .getContext('webgl2', { antialias: true, powerPreference: 'high-performance' })
) {
  $('loading').innerText = 'WebGL 2 required · 请开启硬件加速'
  throw new Error('WebGL 2 unavailable')
}
await loaded

const app = createSession(new View(), new LivePortrait())
const labels = createLabels(app)
const orders = createOrders(app, labels, () => display.hud())
const card = createCard(app, labels, orders, () => display.hud())
const inventory = createInventory(orders)
const display = createHud(app, labels, orders, card, inventory)
const menus = createMenus(app, labels, orders, display)
const mouse = bindPointer(app, orders)
bindKeyboard(app, menus, orders, display)
bindControls(app, menus, labels, orders)
const cursor = bindLockedPointer(app, menus.pause, labels.notice)
document.addEventListener('fullscreenchange', () => {
  if (app.view.menu) menus.menu()
})
startLoop(app, labels, display, menus, mouse, cursor)
