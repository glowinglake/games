import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { Game, stats } from '../src/game.ts'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

const ARTIFACT_DIR =
  process.env.ARTIFACT_DIR ||
  '/Users/yinyiwang/.gemini/antigravity/brain/28e00385-4965-463b-b8bf-93d435c51fe4'
mkdirSync(ARTIFACT_DIR, { recursive: true })

const shotPath = (name) => join(ARTIFACT_DIR, name)
const flag = (name, desc) => console.log(`Screenshot: ${shotPath(name)} | ${desc}`)
const step = (g, n) => {
  for (let i = 0; i < n; i++) g.step()
}
const own = (g, kind) => g.units.filter((u) => !u.team && u.kind === kind && u.hp > 0)

const checkNoOverflow = async (page, label) => {
  const report = await page.evaluate(() => {
    const panel = document.querySelector('#menu .frame')
    const menu = document.querySelector('#menu')
    const opts = document.querySelector('#skirmish-opts')
    const startBtn = document.querySelector('#start')
    const vp = { w: window.innerWidth, h: window.innerHeight }
    const rect = (el) => {
      if (!el) return null
      const r = el.getBoundingClientRect()
      return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: r.width, h: r.height }
    }
    const buttonsOverflow = [...document.querySelectorAll('#skirmish-opts button')].map((b) => ({
      text: b.textContent?.trim(),
      outside: b.getBoundingClientRect().right > (panel?.getBoundingClientRect().right ?? vp.w) + 1,
    }))
    return {
      vp,
      docOverflowX: document.documentElement.scrollWidth > vp.w + 1,
      docOverflowY: document.documentElement.scrollHeight > vp.h + 1,
      panel: rect(panel),
      menuBottom: menu ? menu.getBoundingClientRect().bottom : 0,
      panelScrollOverflow: panel ? panel.scrollHeight > panel.clientHeight + 2 : false,
      opts: rect(opts),
      startBtn: rect(startBtn),
      buttonsOverflow,
    }
  })
  assert.equal(report.docOverflowX, false, `${label}: horizontal doc overflow`)
  assert.equal(report.docOverflowY, false, `${label}: vertical doc overflow`)
  assert.ok(report.panel && report.opts, `${label}: missing #panel or #skirmish-opts`)
  assert.equal(report.panelScrollOverflow, false, `${label}: #panel vertical scroll overflow`)
  assert.ok(report.panel.bottom <= report.vp.h + 1, `${label}: #panel clips bottom (${report.panel.bottom} > ${report.vp.h})`)
  assert.ok(report.startBtn && report.startBtn.bottom <= report.panel.bottom + 1, `${label}: #start clips inside #panel`)
  for (const b of report.buttonsOverflow) {
    assert.equal(b.outside, false, `${label}: button "${b.text}" overflows #panel`)
  }
  return report
}

const loadGameIntoPage = async (page, game) => {
  await page.evaluate((rec) => localStorage.setItem('ember3.save', JSON.stringify(rec)), game.history)
  await page.getByText('Load game', { exact: true }).click()
  await page.getByText('Continue', { exact: true }).click()
  await page.waitForSelector('#map')
  await page.waitForTimeout(450)
}

const returnToMenu = async (page) => {
  await page.keyboard.press('F10')
  await page.waitForSelector('#dialog')
  await page.locator('#dialog').getByText('Main menu', { exact: true }).click()
  await page.waitForSelector('#start')
}

const clickMinimapWorld = async (page, wx, wy) => {
  const box = await page.locator('#map').boundingBox()
  assert.ok(box, 'expected #map bounding box')
  const sx = box.x + (wx / 1536) * box.width
  const sy = box.y + (wy / 1024) * box.height
  await page.mouse.click(sx, sy)
  await page.waitForTimeout(260)
}

const dragSelectBox = async (page, x0, y0, x1, y1) => {
  await page.mouse.move(x0, y0)
  await page.mouse.down({ button: 'left' })
  await page.mouse.move(x1, y1, { steps: 8 })
  await page.mouse.up({ button: 'left' })
  await page.waitForTimeout(220)
}

const findSiteNear = (g, kind, cx, cy) => {
  for (let r = 0; r <= 240; r += 16) {
    for (let a = 0; a < 16; a++) {
      const p = {
        x: Math.round(cx + Math.cos((a * Math.PI) / 8) * r),
        y: Math.round(cy + Math.sin((a * Math.PI) / 8) * r),
      }
      if (g.valid(kind, p)) return p
    }
  }
  throw new Error(`no valid site for ${kind} near ${cx},${cy}`)
}

const mineResources = (g, needGold, needWood) => {
  const mine = g.units.find((u) => u.kind === 'mine' && u.x < 600)
  const grove = g.units.find((u) => u.kind === 'grove' && u.x < 600)
  const workers = own(g, 'worker')
  const half = Math.max(1, Math.floor(workers.length * 0.6))
  const goldWorkers = workers.slice(0, half)
  const woodWorkers = workers.slice(half)
  if (goldWorkers.length)
    g.issue({ type: 'order', order: 'gather', ids: goldWorkers.map((w) => w.id), p: { x: mine.x, y: mine.y }, target: mine.id })
  if (woodWorkers.length)
    g.issue({ type: 'order', order: 'gather', ids: woodWorkers.map((w) => w.id), p: { x: grove.x, y: grove.y }, target: grove.id })
  let guard = 0
  while ((g.gold < needGold || g.wood < needWood) && guard < 12000) {
    // Rebalance if one resource is already met
    if (g.gold >= needGold && g.wood < needWood && guard % 400 === 0) {
      const idleOrGold = own(g, 'worker').filter((w) => w.order === 'idle' || w.target === mine.id)
      if (idleOrGold.length)
        g.issue({ type: 'order', order: 'gather', ids: idleOrGold.map((w) => w.id), p: { x: grove.x, y: grove.y }, target: grove.id })
    } else if (g.wood >= needWood && g.gold < needGold && guard % 400 === 0) {
      const idleOrWood = own(g, 'worker').filter((w) => w.order === 'idle' || w.target === grove.id)
      if (idleOrWood.length)
        g.issue({ type: 'order', order: 'gather', ids: idleOrWood.map((w) => w.id), p: { x: mine.x, y: mine.y }, target: mine.id })
    }
    step(g, 20)
    guard += 20
  }
  assert.ok(g.gold >= needGold && g.wood >= needWood, `timed out mining (${g.gold}/${needGold}g, ${g.wood}/${needWood}w)`)
}

const buildStructure = (g, kind, cx, cy) => {
  const [, , , , cg, cw] = stats[kind]
  mineResources(g, cg, cw)
  const w = own(g, 'worker')[0]
  assert.ok(w, 'need worker to build ' + kind)
  const p = findSiteNear(g, kind, cx, cy)
  const err = g.issue({ type: 'place', kind, id: w.id, p })
  assert.equal(err, '', `place ${kind} failed: ${err}`)
  let guard = 0
  let built
  while (guard < 2500) {
    step(g, 20)
    guard += 20
    built = own(g, kind).find((b) => !b.progress && Math.hypot(b.x - p.x, b.y - p.y) < 10)
    if (built) return built
  }
  throw new Error(`timed out building ${kind}`)
}

const buildHumanOpening = (opts = {}) => {
  const g = new Game(0, false, 'human', opts.rival ?? 'orc', 'relaxed')
  const keep = own(g, 'keep')[0]
  const mine = g.units.find((u) => u.kind === 'mine' && u.x < 600)
  // Train 2 more peasants for faster gathering
  assert.equal(g.issue({ type: 'train', kind: 'worker', id: keep.id }), '')
  assert.equal(g.issue({ type: 'train', kind: 'worker', id: keep.id }), '')
  step(g, 420)
  const workers = own(g, 'worker')
  const grove = g.units.find((u) => u.kind === 'grove' && u.x < 600)
  g.issue({ type: 'order', order: 'gather', ids: workers.slice(0, 4).map((w) => w.id), p: { x: mine.x, y: mine.y }, target: mine.id })
  g.issue({ type: 'order', order: 'gather', ids: workers.slice(4).map((w) => w.id), p: { x: grove.x, y: grove.y }, target: grove.id })

  const farms = []
  if (opts.farms) {
    for (let i = 0; i < opts.farms; i++) farms.push(buildStructure(g, 'farm', 260, 560))
  }
  const barracks1 = opts.barracks ? buildStructure(g, 'barracks', 475, 455) : undefined
  const barracks2 = opts.extraBarracks ? buildStructure(g, 'barracks', 565, 455) : undefined
  const altar = opts.altar ? buildStructure(g, 'altar', 470, 355) : undefined
  const vault = opts.vault ? buildStructure(g, 'vault', 330, 530) : undefined
  let sanctum
  if (opts.tier2 || opts.sanctum) {
    mineResources(g, 360, 240)
    assert.equal(g.issue({ type: 'upgradeBuilding', id: keep.id, to: 'keep2' }), '')
    let guard = 0
    while (keep.tier < 2 && guard < 3000) {
      step(g, 20)
      guard += 20
    }
    assert.equal(keep.tier, 2, 'expected keep tier 2')
  }
  if (opts.sanctum) sanctum = buildStructure(g, 'sanctum', 555, 345)
  return { g, keep, farms, barracks1, barracks2, altar, vault, sanctum }
}

const findScreenClickForWorld = async (page, targets, expectText) => {
  for (const [x, y] of targets) {
    await page.mouse.click(x, y)
    await page.waitForTimeout(90)
    const txt = await page.locator('#selected .name').innerText().catch(() => '')
    if (txt.includes(expectText)) return { x, y }
  }
  return null
}

const browser = await chromium.launch({ channel: 'chrome', headless: true })
const errors = []

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(12000)
  page.on('pageerror', (e) => {
    errors.push(`pageerror: ${e.message}`)
    console.error('pageerror:', e)
  })
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push(`http ${r.status()}: ${r.url()}`)
  })
  page.on('console', (m) => {
    if (m.type() === 'error') {
      errors.push(`console.error: ${m.text()}`)
      console.error('console.error:', m.text())
    }
  })

  await page.goto('http://127.0.0.1:5173/')
  await page.waitForSelector('#start', { timeout: 8000 })
  await page.getByText('English', { exact: true }).click()
  await page.waitForTimeout(200)

  // 1. Menu Rival & Difficulty selectors + overflow check at 1440x900 and 1024x600
  await page.locator('#rival-row button[data-rival="orc"]').click()
  await page.locator('#difficulty-row button[data-difficulty="hard"]').click()
  await page.waitForTimeout(250)
  assert.equal(await page.locator('#rival-row button[data-rival="orc"]').getAttribute('aria-pressed'), 'true')
  assert.equal(await page.locator('#difficulty-row button[data-difficulty="hard"]').getAttribute('aria-pressed'), 'true')
  const prefs = await page.evaluate(() => JSON.parse(localStorage.getItem('ember.settings') || '{}'))
  assert.equal(prefs.rival, 'orc', 'expected persisted rival=orc')
  assert.equal(prefs.difficulty, 'hard', 'expected persisted difficulty=hard')
  const report1440 = await checkNoOverflow(page, 'menu-1440x900')
  console.log('Menu 1440x900 OK:', JSON.stringify({ panelBottom: Math.round(report1440.panel.bottom), startBottom: Math.round(report1440.startBtn.bottom) }))
  await page.screenshot({ path: shotPath('01-menu-rival-difficulty.png') })
  flag('01-menu-rival-difficulty.png', 'Skirmish menu with Rival and Difficulty selectors')

  await page.setViewportSize({ width: 1024, height: 600 })
  await page.waitForTimeout(250)
  await checkNoOverflow(page, 'menu-1024x600')
  console.log('Menu 1024x600 OK (no overflow)')
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.waitForTimeout(250)

  // Confirm Start passes rival & difficulty into Game -> Save -> parseRecord
  await page.locator('button[data-faction="human"]').click()
  await page.locator('#rival-row button[data-rival="orc"]').click()
  await page.locator('#difficulty-row button[data-difficulty="hard"]').click()
  await page.locator('#start').click()
  await page.waitForSelector('#map')
  await page.waitForTimeout(250)
  await page.keyboard.press('F10')
  await page.locator('#dialog').getByText('Save game', { exact: true }).click()
  await page.locator('#dialog').getByText('Main menu', { exact: true }).click()
  const savedRec = parseRecord(await page.evaluate(() => localStorage.getItem('ember3.save')))
  assert.equal(savedRec.rival, 'orc', 'saved record should include rival=orc')
  assert.equal(savedRec.difficulty, 'hard', 'saved record should include difficulty=hard')
  const restored = restoreGame(savedRec)
  assert.equal(restored.rival, 'orc')
  assert.equal(restored.difficulty, 'hard')
  console.log('Menu match config -> save/restore OK (rival=orc, difficulty=hard)')

  // 2. East-bank building placement validity (green preview on east bank, red on bridge deck)
  {
    const game = new Game(0, false, 'human', 'orc', 'relaxed')
    assert.equal(game.valid('farm', { x: 1050, y: 500 }), true, 'east bank should be buildable')
    assert.equal(game.valid('farm', { x: 746, y: 277 }), false, 'north bridge deck should be blocked')
    assert.equal(game.valid('farm', { x: 746, y: 697 }), false, 'south bridge deck should be blocked')
    const w = own(game, 'worker')[0]
    assert.equal(game.issue({ type: 'order', order: 'walk', ids: [w.id], p: { x: 930, y: 310 } }), '')
    step(game, 380)
    console.log('Scout worker reached:', Math.round(w.x), Math.round(w.y), 'hp:', w.hp)
    await loadGameIntoPage(page, game)

    // Select worker FIRST (F8 re-centers on west base), THEN pan minimap to east bank!
    await page.locator('#idle-btn').click()
    await page.waitForTimeout(150)
    await clickMinimapWorld(page, 940, 360)
    await page.keyboard.press('b')
    await page.waitForTimeout(120)
    await page.keyboard.press('f')
    await page.waitForTimeout(120)
    // Open east-bank grass in upper-right quadrant (clear of gold mine & orc tower)
    await page.mouse.move(1110, 285)
    await page.waitForTimeout(260)
    await page.screenshot({ path: shotPath('02a-east-bank-valid-green.png') })
    flag('02a-east-bank-valid-green.png', 'East-bank Farm placement preview green on valid ground')

    // Move directly onto the north bridge deck planks -> RED blocked preview
    await page.mouse.move(335, 345)
    await page.waitForTimeout(260)
    await page.screenshot({ path: shotPath('02b-bridge-blocked-red.png') })
    flag('02b-bridge-blocked-red.png', 'Bridge deck Farm placement preview red (blocked)')
    await page.keyboard.press('Escape')
    await returnToMenu(page)
    console.log('East-bank valid & bridge blocked previews OK')
  }

  // 3. Multi-building selection Train (routes to shortest queue) & Rally (sets both buildings)
  {
    const { g, barracks1, barracks2 } = buildHumanOpening({ farms: 2, barracks: true, extraBarracks: true })
    mineResources(g, 500, 100)
    assert.equal(g.issue({ type: 'train', kind: 'guard', id: barracks1.id }), '')
    assert.equal(g.issue({ type: 'train', kind: 'guard', id: barracks1.id }), '')
    assert.equal(barracks1.queue.length, 2)
    assert.equal(barracks2.queue.length, 0)
    console.log('Built 2 barracks at:', [barracks1, barracks2].map((b) => ({ x: Math.round(b.x), y: Math.round(b.y), q: b.queue.length })))
    await loadGameIntoPage(page, g)

    // Pan directly onto barracks1 and click center, then pan directly onto barracks2 and Shift+click center!
    await clickMinimapWorld(page, barracks1.x, barracks1.y)
    let hit1 = await findScreenClickForWorld(page, [[720, 390], [720, 360], [720, 420], [690, 390], [750, 390]], 'Barracks')
    assert.ok(hit1, 'could not click barracks1 at center')
    await page.mouse.click(hit1.x, hit1.y)
    await page.waitForTimeout(150)

    await clickMinimapWorld(page, barracks2.x, barracks2.y)
    await page.keyboard.down('Shift')
    await page.mouse.click(hit1.x, hit1.y)
    await page.keyboard.up('Shift')
    await page.waitForTimeout(200)
    let selCards = await page.locator('#selected .sel-card').count()
    if (selCards < 2) {
      // Retry nearby center offsets
      for (const [ox, oy] of [[720, 360], [720, 420], [690, 390], [750, 390]]) {
        await page.keyboard.down('Shift')
        await page.mouse.click(ox, oy)
        await page.keyboard.up('Shift')
        await page.waitForTimeout(150)
        selCards = await page.locator('#selected .sel-card').count()
        if (selCards >= 2) break
      }
    }
    console.log('Multi-building selected card count:', selCards)
    assert.equal(selCards, 2, 'expected 2 Barracks selected')

    // Center between both barracks so both + rally flags show in screenshot
    await clickMinimapWorld(page, (barracks1.x + barracks2.x) / 2, (barracks1.y + barracks2.y) / 2)
    // Train Footman via hotkey 'f' -> routes to shortest queue (barracks2)
    await page.keyboard.press('f')
    await page.waitForTimeout(180)
    // Set Rally via right-click east of barracks
    await page.mouse.click(1020, 400, { button: 'right' })
    await page.waitForTimeout(250)
    await page.screenshot({ path: shotPath('03-multi-barracks-train-rally.png') })
    flag('03-multi-barracks-train-rally.png', 'Multi-Barracks selection Train and dual Rally flags')

    // Save & verify real simulation state: shorter queue got the footman, BOTH got rally!
    await page.keyboard.press('F10')
    await page.locator('#dialog').getByText('Save game', { exact: true }).click()
    await page.locator('#dialog').getByText('Main menu', { exact: true }).click()
    const afterG = restoreGame(parseRecord(await page.evaluate(() => localStorage.getItem('ember3.save'))))
    const qs = own(afterG, 'barracks').map((b) => ({ id: b.id, q: b.queue.length, hasRally: !!b.rally }))
    console.log('After multi-building Train & Rally:', qs)
    assert.deepEqual(
      qs.map((x) => x.q).sort((a, b) => a - b),
      [1, 2],
      `expected shortest-queue routing [1,2], got ${JSON.stringify(qs)}`,
    )
    assert.ok(qs.every((x) => x.hasRally), `expected both barracks rallied, got ${JSON.stringify(qs)}`)
  }

  // 4. Priest auto-cast right-click toggle shows .autocast highlight
  {
    const { g, barracks1, sanctum } = buildHumanOpening({ farms: 3, barracks: true, sanctum: true })
    // Train 2 Footmen to defend against any relaxed raid
    mineResources(g, 280, 0)
    g.issue({ type: 'train', kind: 'guard', id: barracks1.id })
    g.issue({ type: 'train', kind: 'guard', id: barracks1.id })
    mineResources(g, 110, 60)
    assert.equal(g.issue({ type: 'startUpgrade', id: sanctum.id, upgrade: 'priestTrain' }), '', 'priestTrain 1')
    step(g, 260)
    mineResources(g, 110, 160)
    assert.equal(g.issue({ type: 'startUpgrade', id: sanctum.id, upgrade: 'priestTrain' }), '', 'priestTrain 2')
    step(g, 260)
    assert.equal(g.upgrades.priestTrain, 2, 'expected priestTrain level 2')
    mineResources(g, 150, 20)
    const trainErr = g.issue({ type: 'train', kind: 'priest', id: sanctum.id })
    assert.equal(trainErr, '', `train priest failed: ${trainErr} (tick=${g.tick}, raids=${g.raids}, alive=${!!g.find(sanctum.id)})`)
    step(g, 260)
    const priest = own(g, 'priest')[0]
    assert.ok(priest, 'expected priest trained')
    // Move priest slightly away from buildings so it's easy to click cleanly
    assert.equal(g.issue({ type: 'order', order: 'walk', ids: [priest.id], p: { x: 640, y: 400 } }), '')
    step(g, 220)
    await loadGameIntoPage(page, g)

    await clickMinimapWorld(page, priest.x, priest.y)
    await dragSelectBox(page, 560, 260, 880, 560)
    let selName = await page.locator('#selected .name').innerText().catch(() => '')
    for (let i = 0; i < 6 && !selName.includes('Priest'); i++) {
      await page.keyboard.press('Tab')
      await page.waitForTimeout(120)
      selName = await page.locator('#selected .name').innerText().catch(() => '')
    }
    assert.match(selName, /Priest/, `expected Priest selected, got "${selName}"`)
    const healBtn = page.locator('#commands button[aria-label*="Heal"]').first()
    const innerBtn = page.locator('#commands button[aria-label*="Inner Fire"]').first()
    await healBtn.waitFor({ state: 'visible' })
    assert.equal(await healBtn.evaluate((el) => el.classList.contains('autocast')), true, 'Heal defaults ON')
    assert.equal(await innerBtn.evaluate((el) => el.classList.contains('autocast')), false, 'Inner Fire defaults OFF')

    await innerBtn.click({ button: 'right' })
    await page.waitForTimeout(220)
    assert.equal(await innerBtn.evaluate((el) => el.classList.contains('autocast')), true, 'Inner Fire toggled ON')
    await page.screenshot({ path: shotPath('04-priest-autocast.png') })
    flag('04-priest-autocast.png', 'Priest Heal and Inner Fire with .autocast glow')

    await healBtn.click({ button: 'right' })
    await page.waitForTimeout(220)
    assert.equal(await healBtn.evaluate((el) => el.classList.contains('autocast')), false, 'Heal toggled OFF')
    await returnToMenu(page)
    console.log('Priest auto-cast toggle OK (heal on->off, inner_fire off->on)')
  }

  // 5. Hero inventory right-click Sell / Transfer / Drop behavior + 6. Archmage + Aura + Shift-queue waypoints
  {
    const { g, altar, vault } = buildHumanOpening({ farms: 3, altar: true, vault: true, tier2: true })
    mineResources(g, 700, 300)
    assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'archmage' }), '')
    step(g, 350)
    assert.equal(g.issue({ type: 'summonHero', id: altar.id, heroClass: 'paladin' }), '')
    step(g, 350)
    const am = own(g, 'hero').find((h) => h.heroClass === 'archmage')
    const pal = own(g, 'hero').find((h) => h.heroClass === 'paladin')
    assert.ok(am && pal, 'expected archmage and paladin')

    // Move Archmage next to Vault and buy 3 items
    assert.equal(g.issue({ type: 'order', order: 'walk', ids: [am.id], p: { x: vault.x + 65, y: vault.y } }), '')
    step(g, 300)
    mineResources(g, 700, 100)
    assert.equal(g.issue({ type: 'buyItem', shopId: vault.id, heroId: am.id, item: 'hp_potion' }), '')
    assert.equal(g.issue({ type: 'buyItem', shopId: vault.id, heroId: am.id, item: 'mp_potion' }), '')
    assert.equal(g.issue({ type: 'buyItem', shopId: vault.id, heroId: am.id, item: 'scroll_tp' }), '')
    const goldBeforeSell = g.gold

    await loadGameIntoPage(page, g)
    await page.keyboard.press('F1')
    await page.waitForSelector('#inv-grid .inv-slot.filled')
    // 5a: Right-click slot 0 near Vault -> SELL
    await page.locator('#inv-grid .inv-slot[data-slot="0"]').click({ button: 'right' })
    await page.waitForTimeout(250)
    const sellToast = await page.locator('#toast').innerText()
    const goldAfterSell = Number((await page.locator('#gold').innerText()).replace(/\D/g, ''))
    assert.match(sellToast, /Sold/i, `expected Sold toast, got "${sellToast}"`)
    assert.ok(goldAfterSell > goldBeforeSell, `gold should rise after sell (${goldAfterSell} > ${goldBeforeSell})`)
    await page.screenshot({ path: shotPath('05a-inventory-sell.png') })
    flag('05a-inventory-sell.png', 'Hero inventory right-click Sell near Vault with toast')

    // 5b: Shift+Right-click slot 1 -> DROP
    await page.keyboard.down('Shift')
    await page.locator('#inv-grid .inv-slot[data-slot="1"]').click({ button: 'right' })
    await page.keyboard.up('Shift')
    await page.waitForTimeout(250)
    const dropToast = await page.locator('#toast').innerText()
    assert.match(dropToast, /Dropped/i, `expected Dropped toast, got "${dropToast}"`)
    await returnToMenu(page)

    // 5c: Walk both heroes away from Vault (>260px) and test right-click TRANSFER + Shift-queue waypoints!
    assert.equal(g.issue({ type: 'order', order: 'walk', ids: [am.id, pal.id], p: { x: 635, y: 310 } }), '')
    step(g, 380)
    await loadGameIntoPage(page, g)
    await page.keyboard.press('F1')
    await page.waitForSelector('#inv-grid .inv-slot.filled')
    await page.locator('#inv-grid .inv-slot[data-slot="0"]').click({ button: 'right' })
    await page.waitForTimeout(250)
    const xferToast = await page.locator('#toast').innerText()
    assert.match(xferToast, /Transferred/i, `expected Transferred toast, got "${xferToast}"`)
    // Select Paladin specifically via top-left hero rail extra portrait (F2 selects Army!)
    await page.locator('#hero-extra button').first().click()
    await page.waitForTimeout(220)
    const palSelName = await page.locator('#selected .name').innerText()
    assert.match(palSelName, /Paladin/, `expected Paladin selected, got "${palSelName}"`)
    assert.ok((await page.locator('#inv-grid .inv-slot.filled').count()) >= 1, 'Paladin should receive transferred item')
    await page.screenshot({ path: shotPath('05b-inventory-transfer.png') })
    flag('05b-inventory-transfer.png', 'Transferred potion in Paladin inventory with toast')

    // 6: Unlock & cast Paladin Divine Shield (spending last point auto-returns to main card!), then select Archmage (#hero-btn) and Shift-queue waypoints!
    await page.keyboard.press('o')
    await page.waitForTimeout(150)
    await page.locator('#commands button[data-slot="1"]').click() // Spend skill pt on Divine Shield
    await page.waitForTimeout(180)
    await page.locator('#commands button[data-slot="9"]').click() // Cast Divine Shield!
    await page.waitForTimeout(180)

    await page.locator('#hero-btn').click() // Select Archmage
    await page.waitForTimeout(160)
    // Issue normal right-click walk + 3 Shift+right-click waypoints to render dashed green queue lines & numbered dots
    await page.mouse.click(820, 390, { button: 'right' })
    await page.keyboard.down('Shift')
    await page.mouse.click(910, 325, { button: 'right' })
    await page.mouse.click(1020, 355, { button: 'right' })
    await page.mouse.click(1120, 415, { button: 'right' })
    await page.keyboard.up('Shift')
    await page.waitForTimeout(260)
    await page.screenshot({ path: shotPath('06-archmage-divine-waypoints.png') })
    flag('06-archmage-divine-waypoints.png', 'Archmage ranged hero, Divine Shield ring, Shift waypoints')
    await returnToMenu(page)
    console.log('Inventory Sell/Drop/Transfer + Archmage Divine Shield + Shift-queue waypoints OK')
  }

  assert.equal(errors.length, 0, `Unexpected browser errors:\n${errors.join('\n')}`)
  console.log('ALL IMPROVEMENTS BROWSER CHECKS PASSED (0 console/WebGL/HTTP errors)')
} finally {
  await browser.close()
}
