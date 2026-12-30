import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  p.setDefaultTimeout(9000)
  const errors = []
  p.on('pageerror', (e) => {
    errors.push(e.message)
    console.error(e)
  })
  p.on('response', (r) => {
    if (r.status() >= 400) errors.push(r.url())
  })
  p.on('console', (m) => {
    if (m.type() === 'error') {
      errors.push(m.text())
      console.error(m.text())
    }
  })
  await p.goto('http://127.0.0.1:5173/')
  await p.waitForSelector('#start', { timeout: 8000 })
  const shot = async (name) => {
    await p.waitForTimeout(350)
    await p.screenshot({ path: '/tmp/ember-' + name + '.jpg', quality: 89 })
  }
  await shot('menu')
  await p.getByText('English', { exact: true }).click()
  await p.locator('#lords button').nth(2).click()
  await shot('east')
  await p.waitForFunction(() => document.querySelector('audio').currentTime > 0)
  await p.getByText('Sound on', { exact: false }).click()
  assert.equal(await p.locator('audio').evaluate((a) => a.paused), true)
  await p.getByText('Sound off', { exact: false }).click()
  await p.locator('#lords button').first().click()
  await p.locator('#start').click()
  await p.waitForSelector('#map')
  assert.ok(await p.locator('#world').evaluate((canvas) => !!canvas.getContext('webgl2')))

  // Verify authentic WC3 Human starting state: 1 Town Hall + 5 idle Peasants, 500 gold, 150 wood, 5 / 12 food, NO hero yet
  assert.equal(await p.locator('#gold').innerText(), '500')
  assert.equal(await p.locator('#wood').innerText(), '150')
  assert.equal(await p.locator('#food').innerText(), '5 / 12')
  assert.equal(await p.locator('#idle-count').innerText(), '5')
  assert.equal(await p.locator('#hero-rail').isHidden(), true)
  assert.equal(await p.locator('#inventory .inv-slot').count(), 6)
  await shot('game')

  // Verify mouse screen-edge auto-scrolling shifts the camera rectangle on the minimap
  const camX = () =>
    p.locator('#map').evaluate((c) => {
      const ctx = c.getContext('2d')
      const d = ctx.getImageData(0, 0, c.width, c.height).data
      let sum = 0,
        cnt = 0
      for (let i = 0; i < d.length; i += 4)
        if (d[i] > 245 && d[i + 1] > 245 && d[i + 2] > 245) {
          sum += (i / 4) % c.width
          cnt++
        }
      return cnt ? sum / cnt : 0
    })
  const x0 = await camX()
  await p.mouse.move(1438, 450)
  await p.waitForTimeout(700)
  const x1 = await camX()
  assert.ok(x1 > x0 + 18, `expected edge scroll right (${x0} -> ${x1})`)
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Settings', { exact: true }).click()
  const edgeSlider = p.locator('#dialog input[aria-label="edgeScroll"]')
  await edgeSlider.fill('0')
  await edgeSlider.dispatchEvent('input')
  assert.equal(await edgeSlider.getAttribute('aria-valuetext'), 'Off')
  await p.keyboard.press('Escape')
  await p.mouse.move(2, 450)
  await p.waitForTimeout(600)
  const x2 = await camX()
  assert.ok(Math.abs(x2 - x1) < 3, `expected edge scroll disabled (${x1} -> ${x2})`)
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Settings', { exact: true }).click()
  await edgeSlider.fill('55')
  await edgeSlider.dispatchEvent('input')
  await p.keyboard.press('Escape')
  await p.keyboard.press('Space')
  await p.waitForTimeout(200)
  await p.mouse.move(700, 450)

  // Queue Peasants at Town Hall using Classic WC3 hotkey [P] and verify 7-slot production queue
  await p.locator('[data-key="p"]').click()
  await p.locator('[data-key="p"]').click()
  await p.waitForSelector('.wc3-queue')
  await p.waitForFunction(() => document.querySelector('#food').innerText.startsWith('7'))
  await shot('queue')
  // Cancel last queued peasant via Esc (authentic WC3 Cancel Training)
  await p.keyboard.press('Escape')
  await p.waitForFunction(() => document.querySelector('#food').innerText.startsWith('6'))

  // Verify Classic <-> Grid (QWER/ASDF/ZXCV) hotkey toggle in Settings
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Settings', { exact: true }).click()
  await p.locator('#dialog').getByText('Grid (QWER)', { exact: true }).click()
  await p.keyboard.press('Escape')
  await p.waitForSelector('#commands [data-slot="0"][data-key="q"]')
  await p.waitForSelector('#commands [data-slot="7"][data-key="f"]')
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Settings', { exact: true }).click()
  await p.locator('#dialog').getByText('Classic', { exact: true }).click()
  await p.keyboard.press('Escape')
  await p.waitForSelector('#commands [data-slot="0"][data-key="p"]')
  await p.waitForSelector('#commands [data-slot="7"][data-key="y"]')

  // Select idle Peasant via F8 -> verify WC3 Row 3 slots (Build B, Repair R, Gather G) -> Build submenu (B -> A)
  await p.keyboard.press('F8')
  await p.waitForSelector('#commands [data-slot="8"][data-key="b"]')
  await p.waitForSelector('#commands [data-slot="9"][data-key="r"]')
  await p.waitForSelector('#commands [data-slot="10"][data-key="g"]')
  await p.keyboard.press('b')
  await p.waitForSelector('[data-key="a"]')
  await p.waitForSelector('[data-key="f"]')
  await shot('build')
  await p.keyboard.press('a')
  await p.mouse.click(1145, 500)
  await p.waitForFunction(() => Number(document.querySelector('#gold').innerText) < 425)

  // Verify F11 Allies & F12 Log dialogs
  await p.keyboard.press('F11')
  await p.waitForSelector('#dialog h2:text("Allies")')
  await p.keyboard.press('Escape')
  await p.keyboard.press('F12')
  await p.waitForSelector('#dialog h2:text("Log")')
  await p.keyboard.press('Escape')

  // Save / Load / Replay
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Save game', { exact: true }).click()
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
  await p.getByText('Load game', { exact: true }).click()
  await p.getByText('Continue', { exact: true }).click()
  await p.waitForFunction(() => Number(document.querySelector('#gold').innerText) < 425)
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
  await p.getByText('Replays', { exact: true }).click()
  await p.getByText('Play', { exact: true }).click()
  await p.waitForSelector('#hint:text("Replay")', { timeout: 3000 })
  await p.keyboard.press('x')
  await p.keyboard.press('x')
  await p.waitForSelector('#dialog h2:text("Replay finished")', { timeout: 25000 })
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()

  // Compact 1024x600 layout check
  await p.setViewportSize({ width: 1024, height: 600 })
  await p.locator('#start').click()
  await p.waitForSelector('#map')
  await shot('compact')

  console.log('Browser errors', errors)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
