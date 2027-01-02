import { checkCursor } from './cursor-browser.mjs'
import { checkCommandSigns } from './command-signs.mjs'
import { wildBattle } from './wild-browser.mjs'
import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { undeadBattle } from './undead-browser.mjs'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

async function humanHeroCheck(p, shot) {
  await p.locator('button[data-faction=human]').click()
  await p.locator('#lords button').nth(2).click()
  await p.locator('#start').click()
  await p.waitForSelector('#map')
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Save game', { exact: true }).click()
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
  const saved = await p.evaluate(() => localStorage.getItem('ember3.save'))
  const game = restoreGame(parseRecord(saved))
  const worker = game.units.find((u) => !u.team && u.kind === 'worker')
  assert.equal(game.issue({ type: 'place', kind: 'altar', id: worker.id, p: { x: 488, y: 362 } }), '')
  for (let i = 0; i < 420; i++) game.step()
  const altar = game.units.find((u) => !u.team && u.kind === 'altar')
  assert.ok(altar && !altar.progress, 'expected altar built')
  assert.equal(game.issue({ type: 'summonHero', id: altar.id, heroClass: 'paladin' }), '')
  for (let i = 0; i < 300; i++) game.step()
  assert.ok(game.hero, 'expected hero summoned')
  await p.evaluate((rec) => localStorage.setItem('ember3.save', JSON.stringify(rec)), game.history)
  await p.getByText('Load game', { exact: true }).click()
  await p.getByText('Continue', { exact: true }).click()
  await p.waitForSelector('#hero-rail:not([hidden])')
  await p.keyboard.press('F1')
  await p.waitForSelector('#commands [data-slot="8"]')
  const heroSpells = await p.locator('#commands button[data-slot="8"], #commands button[data-slot="9"], #commands button[data-slot="10"], #commands button[data-slot="11"]').evaluateAll((btns) =>
    btns.map((b) => {
      const s = getComputedStyle(b)
      return [s.backgroundImage, s.backgroundSize, s.backgroundPosition]
    }),
  )
  assert.equal(heroSpells.length, 4)
  assert.ok(heroSpells.every(([img, size]) => img.includes('human-spells.webp') && size === '400% 400%'))
  assert.equal(new Set(heroSpells.map((x) => x[2])).size, 4)
  await shot('human-hero')
  // Check [O] skills submenu also uses human-spells.webp
  await p.keyboard.press('o')
  await p.waitForSelector('#commands [data-slot="0"]')
  const skillBtns = await p.locator('#commands button[data-slot="0"], #commands button[data-slot="1"], #commands button[data-slot="2"], #commands button[data-slot="3"]').evaluateAll((btns) =>
    btns.map((b) => {
      const s = getComputedStyle(b)
      return [s.backgroundImage, s.backgroundPosition]
    }),
  )
  assert.equal(skillBtns.length, 4)
  assert.ok(skillBtns.every(([img]) => img.includes('human-spells.webp')))
  assert.equal(new Set(skillBtns.map((x) => x[1])).size, 4)
  await p.keyboard.press('Escape')
  // Select Town Hall and right-click top-left Hero portrait to set rally point to Hero
  await p.keyboard.press('Space')
  await p.waitForTimeout(150)
  await p.mouse.click(720, 450)
  await p.waitForSelector('#selected .name:text("Town Hall")')
  await p.locator('#hero-btn').click({ button: 'right' })
  await p.waitForSelector('#toast:text("Rally point set to")')
  assert.match(await p.locator('#selected .name').innerText(), /Town Hall/)
  await shot('hero-rally')
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
}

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
  const artwork = (selector) =>
    p
      .locator(selector)
      .first()
      .evaluate((element) => {
        const style = getComputedStyle(element)
        return [style.backgroundImage, style.backgroundSize, style.backgroundPosition]
      })
  await shot('menu')
  await p.getByText('English', { exact: true }).click()
  await p.locator('#lords button').nth(2).click()
  await shot('east')
  await p.waitForFunction(() => document.querySelector('audio').currentTime > 0)
  await p.getByText('Sound on', { exact: false }).click()
  assert.equal(await p.locator('audio').evaluate((a) => a.paused), true)
  await p.getByText('Sound off', { exact: false }).click()
  await p.locator('#lords button').first().click()
  const champion = await artwork('#lords button.active')
  await p.locator('#start').click()
  await p.waitForSelector('#map')
  assert.deepEqual(await artwork('#hero-art'), champion)
  assert.ok(await p.locator('#world').evaluate((canvas) => !!canvas.getContext('webgl2')))

  // Verify authentic WC3 Human starting state: 1 Town Hall + 5 idle Peasants, 500 gold, 150 wood, 5 / 12 food, NO hero yet
  assert.equal(await p.locator('#gold').innerText(), '500')
  assert.equal(await p.locator('#wood').innerText(), '150')
  assert.equal(await p.locator('#food').innerText(), '5 / 12')
  assert.equal(await p.locator('#idle-count').innerText(), '5')
  assert.equal(await p.locator('#hero-rail').isHidden(), true)
  assert.equal(await p.locator('#inventory .inv-slot').count(), 6)
  const invBoxes = await p
    .locator('#inventory .inv-slot')
    .evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()))
  assert.ok(
    invBoxes.every((r) => r.width >= 40 && Math.abs(r.width - r.height) <= 10),
    'expected roughly square inventory slots: ' + JSON.stringify(invBoxes),
  )
  const panelBoxes = await p
    .locator('#bottom > *')
    .evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()))
  assert.equal(panelBoxes.length, 4)
  for (let i = 1; i < panelBoxes.length; i++) {
    assert.ok(
      panelBoxes[i].left - panelBoxes[i - 1].right <= 8,
      `expected packed HUD panels (${i - 1} -> ${i}): ${JSON.stringify(panelBoxes)}`,
    )
  }
  assert.ok(panelBoxes[0].left >= 40, `expected left edge margin: ${panelBoxes[0].left}`)
  assert.ok(1440 - panelBoxes[3].right >= 40, `expected right edge margin: ${1440 - panelBoxes[3].right}`)
  assert.ok(
    Math.abs(panelBoxes[0].left - (1440 - panelBoxes[3].right)) <= 4,
    `expected centered HUD panels: left=${panelBoxes[0].left}, right=${1440 - panelBoxes[3].right}`,
  )
  await shot('game')

  // Verify mouse screen-edge auto-scrolling shifts the camera rectangle on the minimap
  const camX = (context = p) =>
    context.locator('#map').evaluate((c) => {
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
  await p.waitForSelector('[data-key="u"]')
  // Right-click the Gold Mine (west of Town Hall) to set the rally flag with no dotted line
  await p.mouse.click(310, 255, { button: 'right' })
  await shot('rally')
  const peasant = await artwork('[data-key="p"]')
  assert.deepEqual(await artwork('#idle-art'), peasant)
  await p.locator('[data-key="p"]').click()
  await p.locator('[data-key="p"]').click()
  await p.waitForSelector('.wc3-queue')
  await p.waitForFunction(() => document.querySelector('#food').innerText.startsWith('7'))
  assert.deepEqual(await artwork('.q-cur'), peasant)
  assert.deepEqual(await artwork('.q-row .qslot'), peasant)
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

  // Box-select the workers. Portraits stay square and close together on wide HUDs.
  await p.mouse.move(360, 250)
  await p.mouse.down()
  await p.mouse.move(1000, 670, { steps: 4 })
  await p.mouse.up()
  await p.waitForSelector('.sel-card')
  assert.equal(await p.locator('#selected canvas').count(), 0)
  assert.deepEqual(await artwork('.sel-ico'), peasant)
  const portraits = await p
    .locator('.sel-ico')
    .evaluateAll((icons) => icons.map((icon) => icon.getBoundingClientRect().toJSON()))
  assert.ok(portraits.length >= 2)
  assert.ok(portraits.every((r) => r.width === r.height && r.width > 0))
  assert.ok(portraits[1].left - portraits[0].right <= 10)

  // Moving-unit selection checks: empty box preserves selection, grazing marquee box selects moving worker
  await p.keyboard.press('F8')
  await p.waitForSelector('#selected .name:text("Peasant")')
  await p.mouse.click(1020, 560, { button: 'right' })
  await p.waitForTimeout(300)
  // Re-center on Town Hall so (720, 450) hits it, then verify an empty marquee box preserves Town Hall
  await p.keyboard.press('Space')
  await p.waitForTimeout(150)
  await p.mouse.click(720, 450)
  await p.waitForSelector('#selected .name:text("Town Hall")')
  await p.mouse.move(1100, 200)
  await p.mouse.down()
  await p.mouse.move(1240, 310, { steps: 4 })
  await p.mouse.up()
  assert.match(await p.locator('#selected .name').innerText(), /Town Hall/)

  // Drag a grazing marquee box over the western settlement lane to re-select moving Peasant(s)
  await p.mouse.move(500, 330)
  await p.mouse.down()
  await p.mouse.move(1080, 620, { steps: 6 })
  await p.mouse.up()
  await p.waitForSelector('#selected .portrait, #selected .sel-card')
  const pickedText = await p.locator('#selected').innerText()
  assert.ok(!pickedText.includes('Town Hall'), 'expected box drag over moving workers to select worker(s)')

  // Select idle Peasant via F8 -> verify WC3 Row 3 slots (Build B, Repair R, Gather G) -> Build submenu (B -> A)
  await p.keyboard.press('F8')
  await p.waitForSelector('#commands [data-slot="8"][data-key="b"]')
  const livePortrait = p.locator('#selected .portrait canvas')
  await livePortrait.waitFor({ state: 'visible' })
  assert.ok(await livePortrait.evaluate((canvas) => !!canvas.getContext('webgl2')))
  const firstFrame = await livePortrait.screenshot()
  await p.waitForTimeout(450)
  assert.notDeepEqual(await livePortrait.screenshot(), firstFrame)
  assert.equal(await p.locator('#commands canvas, .wc3-queue canvas').count(), 0)
  await p.waitForSelector('#commands [data-slot="9"][data-key="r"]')
  await p.waitForSelector('#commands [data-slot="10"][data-key="g"]')
  await checkCommandSigns(p, 'worker')
  await p.keyboard.press('b')
  await p.waitForSelector('[data-key="a"]')
  await p.waitForSelector('[data-key="f"]')
  const buildingIcons = await p.locator('#commands button').evaluateAll((buttons) =>
    buttons
      .filter((b) => b.dataset.key !== 'escape')
      .map((button) => {
        const style = getComputedStyle(button)
        return style.backgroundImage + '|' + style.backgroundPosition
      }),
  )
  assert.equal(buildingIcons.length, 11)
  assert.equal(new Set(buildingIcons).size, 11)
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

  await undeadBattle(p, shot)
  await wildBattle(p, shot)
  await humanHeroCheck(p, shot)

  // Compact 1024x600 layout check
  await p.setViewportSize({ width: 1024, height: 600 })
  await p.locator('#start').click()
  await p.waitForSelector('#map')
  const compactPanels = await p
    .locator('#bottom > *')
    .evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()))
  assert.ok(compactPanels[0].left >= 0, `compact left overflow: ${compactPanels[0].left}`)
  assert.ok(compactPanels[3].right <= 1024, `compact right overflow: ${compactPanels[3].right}`)
  await shot('compact')

  await checkCursor(p, camX)
  console.log('Browser errors', errors)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
