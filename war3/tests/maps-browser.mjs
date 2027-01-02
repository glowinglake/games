import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { MAPS, MAP_IDS } from '../src/maps.ts'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

const ARTIFACT_DIR =
  process.env.ARTIFACT_DIR ||
  '/Users/yinyiwang/.gemini/antigravity/brain/7a687a71-da44-487a-8556-5841d7d8f62f'
mkdirSync(ARTIFACT_DIR, { recursive: true })

const shotPath = (name) => join(ARTIFACT_DIR, name)
const flag = (name, desc) => console.log(`Screenshot: ${shotPath(name)} | ${desc}`)

const WC3_MAPS = [
  { id: 'lost_temple', centerMinimap: [0.5, 0.5], centerDesc: 'Lost Temple central temple landmark' },
  { id: 'turtle_rock', centerMinimap: [0.5, 0.5], centerDesc: 'Turtle Rock lagoon ring center' },
  { id: 'echo_isles', centerMinimap: [0.5, 0.72], centerDesc: 'Echo Isles southern island lagoon' },
  { id: 'twisted_meadows', centerMinimap: [0.5, 0.5], centerDesc: 'Twisted Meadows central tavern crossroads' },
]

const checkMenuOverflow = async (page, label) => {
  const report = await page.evaluate(() => {
    const panel = document.querySelector('#menu .frame')
    const opts = document.querySelector('#skirmish-opts')
    const mapRow = document.querySelector('#map-row')
    const startBtn = document.querySelector('#start')
    const vp = { w: window.innerWidth, h: window.innerHeight }
    const rect = (el) => {
      if (!el) return null
      const r = el.getBoundingClientRect()
      return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height }
    }
    const buttonsOverflow = [...document.querySelectorAll('#skirmish-opts button')].map((b) => {
      const r = b.getBoundingClientRect()
      const pr = panel?.getBoundingClientRect()
      return {
        text: b.textContent?.trim(),
        rightOut: pr ? r.right > pr.right + 1.5 : r.right > vp.w + 1.5,
        bottomOut: pr ? r.bottom > pr.bottom + 1.5 : r.bottom > vp.h + 1.5,
        leftOut: pr ? r.left < pr.left - 1.5 : r.left < -1.5,
      }
    })
    return {
      vp,
      docOverflowX: document.documentElement.scrollWidth > vp.w + 1,
      docOverflowY: document.documentElement.scrollHeight > vp.h + 1,
      panel: rect(panel),
      panelScrollOverflow: panel ? panel.scrollHeight > panel.clientHeight + 2 : false,
      opts: rect(opts),
      mapRow: rect(mapRow),
      startBtn: rect(startBtn),
      buttonsOverflow,
    }
  })
  assert.equal(report.docOverflowX, false, `${label}: horizontal doc overflow`)
  assert.equal(report.docOverflowY, false, `${label}: vertical doc overflow`)
  assert.ok(report.panel && report.opts && report.mapRow, `${label}: missing menu elements`)
  assert.equal(report.panelScrollOverflow, false, `${label}: #menu .frame scroll overflow`)
  assert.ok(
    report.panel.bottom <= report.vp.h + 1,
    `${label}: #menu .frame clips bottom (${report.panel.bottom.toFixed(1)} > ${report.vp.h})`,
  )
  assert.ok(
    report.panel.top >= -1,
    `${label}: #menu .frame clips top (${report.panel.top.toFixed(1)})`,
  )
  assert.ok(
    report.startBtn && report.startBtn.bottom <= report.panel.bottom + 1,
    `${label}: #start clips inside #menu .frame`,
  )
  for (const b of report.buttonsOverflow) {
    assert.equal(b.rightOut, false, `${label}: button "${b.text}" overflows right`)
    assert.equal(b.leftOut, false, `${label}: button "${b.text}" overflows left`)
    assert.equal(b.bottomOut, false, `${label}: button "${b.text}" overflows bottom`)
  }
  return report
}

const muteAudio = async (page) => {
  await page.evaluate(() => {
    const a = document.querySelector('audio')
    if (a) {
      a.muted = true
      a.volume = 0
    }
  })
}

const waitFrames = async (page, ms = 650) => {
  await page.waitForTimeout(ms)
  await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))))
}

const returnToMenu = async (page) => {
  await page.keyboard.press('F10')
  await page.waitForSelector('#dialog')
  await page.locator('#dialog').getByText('Main menu', { exact: true }).click()
  await page.waitForSelector('#start')
  await waitFrames(page, 400)
}

const browser = await chromium.launch({ channel: 'chrome', headless: true })
const errors = []

try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  const page = await context.newPage()
  page.setDefaultTimeout(12000)

  page.on('pageerror', (e) => {
    errors.push(`pageerror: ${e.message}`)
    console.error('PAGEERROR:', e.message)
  })
  page.on('response', (r) => {
    if (r.status() >= 400) {
      errors.push(`http ${r.status()}: ${r.url()}`)
      console.error('HTTP:', r.status(), r.url())
    }
  })
  page.on('console', (m) => {
    if (m.type() === 'error') {
      errors.push(`console.error: ${m.text()}`)
      console.error('CONSOLE ERROR:', m.text())
    } else if (/webgl/i.test(m.text()) && m.type() === 'warning') {
      errors.push(`webgl warning: ${m.text()}`)
      console.error('WEBGL WARN:', m.text())
    }
  })

  await page.goto('http://127.0.0.1:5173/')
  await page.waitForSelector('#start')
  await muteAudio(page)
  await waitFrames(page, 700)

  // Check all 5 map buttons exist in Chinese default mode & no overflow at 1440x900
  const mapButtonsZh = await page.locator('#map-row button[data-map]').evaluateAll((btns) =>
    btns.map((b) => ({ map: b.dataset.map, text: b.textContent?.trim(), title: b.getAttribute('title') })),
  )
  assert.deepEqual(
    mapButtonsZh.map((b) => b.map),
    [...MAP_IDS],
    `expected all 5 map buttons in #map-row, got: ${JSON.stringify(mapButtonsZh)}`,
  )
  await checkMenuOverflow(page, 'menu-zh-1440x900')
  console.log('Menu zh 1440x900 OK:', mapButtonsZh.map((b) => `${b.map}:${b.text}`).join(', '))

  // Check Chinese 1024x600 overflow
  await page.setViewportSize({ width: 1024, height: 600 })
  await waitFrames(page, 350)
  await checkMenuOverflow(page, 'menu-zh-1024x600')
  console.log('Menu zh 1024x600 OK')

  // Switch back to 1440x900, switch to English, check overflow + capture menu previewing Lost Temple
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.getByText('English', { exact: true }).click()
  await muteAudio(page)
  await waitFrames(page, 350)
  await checkMenuOverflow(page, 'menu-en-1440x900')
  await page.locator('#map-row button[data-map="lost_temple"]').click()
  await waitFrames(page, 900)
  await page.screenshot({ path: shotPath('menu-maps.jpg'), type: 'jpeg', quality: 88 })
  flag('menu-maps.jpg', 'Menu with 5 maps and live preview')

  // Check English 1024x600 overflow & capture compact menu
  await page.setViewportSize({ width: 1024, height: 600 })
  await waitFrames(page, 350)
  await checkMenuOverflow(page, 'menu-en-1024x600')
  await page.screenshot({ path: shotPath('menu-maps-1024.jpg'), type: 'jpeg', quality: 88 })
  console.log('Menu en 1024x600 OK')

  // Back to 1440x900 for full WC3 map checks
  await page.setViewportSize({ width: 1440, height: 900 })
  await waitFrames(page, 300)

  for (const cfg of WC3_MAPS) {
    const spec = MAPS[cfg.id]
    await page.locator(`#map-row button[data-map="${cfg.id}"]`).click()
    await waitFrames(page, 500)
    await page.locator('#start').click()
    await page.waitForSelector('#map')
    await muteAudio(page)
    await waitFrames(page, 850)

    // Verify WebGL2 context alive
    const hasWebgl = await page.locator('#world').evaluate((c) => !!c.getContext('webgl2'))
    assert.equal(hasWebgl, true, `${cfg.id}: expected webgl2 context`)

    // Verify starting HUD resources & counts
    const gold = await page.locator('#gold').innerText()
    const wood = await page.locator('#wood').innerText()
    const food = await page.locator('#food').innerText()
    const idle = await page.locator('#idle-count').innerText()
    assert.equal(gold, '500', `${cfg.id}: expected 500 gold, got ${gold}`)
    assert.equal(wood, '150', `${cfg.id}: expected 150 wood, got ${wood}`)
    assert.equal(food, '5 / 12', `${cfg.id}: expected 5 / 12 food, got ${food}`)
    assert.equal(idle, '5', `${cfg.id}: expected 5 idle workers, got ${idle}`)

    // Verify square minimap aspect ratio
    const mapRect = await page.locator('#map').boundingBox()
    assert.ok(mapRect && mapRect.width >= 100 && mapRect.height >= 100, `${cfg.id}: invalid minimap size`)
    const aspectDiff = Math.abs(mapRect.width - mapRect.height)
    assert.ok(
      aspectDiff <= 4,
      `${cfg.id}: expected square minimap, got ${mapRect.width.toFixed(1)}x${mapRect.height.toFixed(1)}`,
    )

    // Verify 1 Keep + 5 idle workers via save snapshot round-trip
    await page.keyboard.press('F10')
    await page.waitForSelector('#dialog')
    await page.locator('#dialog').getByText('Save game', { exact: true }).click()
    await page.waitForSelector('#dialog', { state: 'hidden' }).catch(() => {})
    await page.keyboard.press('Escape')
    const saved = await page.evaluate(() => localStorage.getItem('ember3.save'))
    assert.ok(saved, `${cfg.id}: expected saved record`)
    const rec = parseRecord(saved)
    assert.equal(rec.map, cfg.id, `${cfg.id}: expected saved record map=${cfg.id}, got ${rec.map}`)
    const g = restoreGame(rec)
    const keeps = g.units.filter((u) => !u.team && u.kind === 'keep' && u.hp > 0)
    const workers = g.units.filter((u) => !u.team && u.kind === 'worker' && u.hp > 0)
    const idleWorkers = workers.filter((u) => u.order === 'idle')
    assert.equal(keeps.length, 1, `${cfg.id}: expected 1 Keep, got ${keeps.length}`)
    assert.equal(workers.length, 5, `${cfg.id}: expected 5 workers, got ${workers.length}`)
    assert.equal(idleWorkers.length, 5, `${cfg.id}: expected 5 idle workers, got ${idleWorkers.length}`)

    // Center on Keep with Space and capture base screenshot
    await page.keyboard.press('Space')
    await waitFrames(page, 600)
    await page.screenshot({ path: shotPath(`${cfg.id}-base.jpg`), type: 'jpeg', quality: 88 })
    flag(`${cfg.id}-base.jpg`, `${spec.en} starting base and minimap`)

    // On Lost Temple, also verify worker Farm placement near base + gather gold
    if (cfg.id === 'lost_temple') {
      await page.keyboard.press('F8')
      await waitFrames(page, 180)
      const selName = await page.locator('#selected .name').innerText().catch(() => '')
      assert.match(selName, /Peasant|Worker/i, `lost_temple: expected idle worker selected, got "${selName}"`)
      await page.keyboard.press('b')
      await page.waitForSelector('#commands [data-key="f"]')
      await page.keyboard.press('f')
      await waitFrames(page, 150)

      // Try several open ground positions near the starting Town Hall to place a Farm
      const offsets = [
        [880, 390],
        [910, 460],
        [850, 320],
        [600, 320],
        [560, 420],
        [760, 290],
        [940, 350],
        [620, 290],
        [820, 520],
        [640, 520],
        [520, 360],
        [450, 480],
        [600, 230],
        [780, 230],
        [920, 260],
        [480, 290],
        [520, 580],
        [760, 580],
      ]
      let placed = false
      let lastHint = ''
      let lastToast = ''
      for (const [cx, cy] of offsets) {
        await page.mouse.move(cx, cy)
        await waitFrames(page, 90)
        await page.mouse.click(cx, cy)
        await waitFrames(page, 250)
        lastHint = await page.locator('#hint').innerText().catch(() => '')
        lastToast = await page.locator('#toast').innerText().catch(() => '')
        const gNow = Number(await page.locator('#gold').innerText())
        if (gNow < 500) {
          placed = true
          break
        }
        // Re-select farm placement if previous click was invalid and cleared mode
        if (!/place|farm|click/i.test(lastHint)) {
          await page.keyboard.press('b')
          await page.keyboard.press('f')
        }
      }
      if (!placed) {
        await page.screenshot({ path: shotPath('lost_temple-farm-debug.jpg'), type: 'jpeg', quality: 88 })
        console.error(`lost_temple Farm placement FAILED (hint="${lastHint}", toast="${lastToast}")`)
        errors.push(`lost_temple Farm placement failed (hint="${lastHint}", toast="${lastToast}")`)
      } else {
        await waitFrames(page, 900)
        const goldAfter = Number(await page.locator('#gold').innerText())
        const woodAfter = Number(await page.locator('#wood').innerText())
        assert.ok(goldAfter < 500 && woodAfter < 150, `lost_temple: expected gold/wood spent (${goldAfter}g, ${woodAfter}w)`)
        await page.screenshot({ path: shotPath('lost_temple-farm.jpg'), type: 'jpeg', quality: 88 })
        flag('lost_temple-farm.jpg', 'Lost Temple worker placing Farm near base')
        console.log(`lost_temple Farm placement OK (gold ${goldAfter}, wood ${woodAfter})`)
      }
    }

    // Pan camera via minimap click to center landmark / island
    const freshBox = await page.locator('#map').boundingBox()
    assert.ok(freshBox)
    const [nx, ny] = cfg.centerMinimap
    await page.mouse.click(freshBox.x + nx * freshBox.width, freshBox.y + ny * freshBox.height)
    await waitFrames(page, 750)
    await page.screenshot({ path: shotPath(`${cfg.id}-center.jpg`), type: 'jpeg', quality: 88 })
    flag(`${cfg.id}-center.jpg`, cfg.centerDesc)

    console.log(
      `${cfg.id} OK | minimap=${mapRect.width.toFixed(1)}x${mapRect.height.toFixed(1)} | gold=${gold} wood=${wood} food=${food} idle=${idle}`,
    )

    await returnToMenu(page)
  }

  // On Echo Isles, also capture Merchant center (0.5, 0.43) quickly to visually inspect landmark
  await page.locator('#map-row button[data-map="echo_isles"]').click()
  await waitFrames(page, 400)
  await page.locator('#start').click()
  await page.waitForSelector('#map')
  await muteAudio(page)
  await waitFrames(page, 700)
  const echoBox = await page.locator('#map').boundingBox()
  await page.mouse.click(echoBox.x + 0.5 * echoBox.width, echoBox.y + 0.43 * echoBox.height)
  await waitFrames(page, 750)
  await page.screenshot({ path: shotPath('echo_isles-merchant.jpg'), type: 'jpeg', quality: 88 })
  flag('echo_isles-merchant.jpg', 'Echo Isles central merchant landmark')
  await returnToMenu(page)

  // Also switch back to valley on menu to leave clean preview and confirm no errors
  await page.locator('#map-row button[data-map="valley"]').click()
  await waitFrames(page, 450)
  console.log('Total errors:', errors.length)
  assert.deepEqual(errors, [])
  console.log('ALL MAPS BROWSER CHECKS PASSED')
} finally {
  await browser.close()
}
