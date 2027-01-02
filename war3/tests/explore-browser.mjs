import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser = await chromium.launch({
  channel: 'chrome',
  headless: true,
  args: ['--mute-audio'],
})
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  p.setDefaultTimeout(9000)
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  p.on('response', (r) => {
    if (r.status() >= 400) errors.push(`${r.status()} ${r.url()}`)
  })
  p.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  await p.addInitScript(() => {
    localStorage.setItem(
      'ember.settings',
      JSON.stringify({
        english: true,
        sound: false,
        music: 0,
        fx: 0,
        quality: 3,
        bars: true,
        fps: false,
        champion: 0,
        faction: 'human',
        gridKeys: false,
        edgeScroll: 0.55,
        lockCursor: false,
        rival: 'auto',
        difficulty: 'normal',
        map: 'valley',
      }),
    )
  })
  await p.goto('http://127.0.0.1:5173/')
  await p.waitForSelector('#explore-btn')

  // Check menu fits at 1440x900 and 1024x600 in English & Chinese
  for (const [w, h, lang] of [
    [1440, 900, 'en'],
    [1024, 600, 'en'],
    [1024, 600, 'zh'],
  ]) {
    await p.setViewportSize({ width: w, height: h })
    if (lang === 'zh') await p.getByText('中文', { exact: true }).click()
    await p.waitForTimeout(150)
    const box = await p.locator('#menu').boundingBox()
    assert.ok(box && box.y >= 0 && box.y + box.height <= h + 1, `menu overflow at ${w}x${h} ${lang}: ${JSON.stringify(box)}`)
  }
  await p.setViewportSize({ width: 1440, height: 900 })
  await p.getByText('English', { exact: true }).click()
  await p.waitForTimeout(200)
  await p.screenshot({ path: '/tmp/ember-menu-explore.jpg', quality: 89 })

  // Open Explore Factions
  await p.locator('#explore-btn').click()
  await p.waitForSelector('#dialog.explore-dialog')

  for (const side of ['human', 'undead', 'orc', 'nightelf']) {
    await p.locator(`button[data-explore-faction="${side}"]`).click()
    await p.waitForSelector(`#dialog.explore-dialog[data-explore-faction="${side}"]`)

    // Overview
    await p.locator('[data-explore-tab="overview"]').click()
    await p.waitForSelector('.ex-overview-hero')
    assert.equal(await p.locator('.ex-tier-card').count(), 3)

    // Heroes & Spells (4 heroes, 16 spell icons)
    await p.locator('[data-explore-tab="heroes"]').click()
    await p.waitForSelector('.ex-hero-card')
    assert.equal(await p.locator('.ex-hero-card').count(), 4)
    assert.equal(await p.locator('.ex-spell-row').count(), 16)
    await p.waitForTimeout(300)
    const missingSpellArt = await p.locator('.ex-spell-ico').evaluateAll((els) =>
      els.filter((e) => getComputedStyle(e).backgroundImage === 'none').length,
    )
    assert.equal(missingSpellArt, 0, `${side}: missing spell icons`)
    // Also verify all background-image URLs actually loaded (decoded) with no "undefined" text
    const badText = await p.locator('.explore-body').innerText()
    assert.ok(!badText.includes('undefined'), `${side} heroes contains undefined`)
    if (side === 'human') await p.screenshot({ path: '/tmp/ember-explore-heroes.jpg', quality: 89 })
    if (side === 'undead') await p.screenshot({ path: '/tmp/ember-explore-undead.jpg', quality: 89 })

    // Units (16 units, all portraits loaded)
    await p.locator('[data-explore-tab="units"]').click()
    await p.waitForSelector('.ex-card')
    assert.equal(await p.locator('.explore-body .ex-card').count(), 16)
    assert.ok(!(await p.locator('.explore-body').innerText()).includes('undefined'), `${side} units contains undefined`)
    const missingUnitArt = await p.locator('.explore-body .ex-ico').evaluateAll((els) =>
      els.filter((e) => getComputedStyle(e).backgroundImage === 'none').length,
    )
    assert.equal(missingUnitArt, 0, `${side}: missing unit icons`)
    if (side === 'human') await p.screenshot({ path: '/tmp/ember-explore-units.jpg', quality: 89 })

    // Buildings (14 buildings, all icons loaded)
    await p.locator('[data-explore-tab="buildings"]').click()
    assert.equal(await p.locator('.explore-body .ex-card').count(), 14)
    await p.waitForTimeout(200)
    if (side === 'human') {
      const keepSize = await p.locator('.explore-body .ex-ico.art').first().evaluate((e) => getComputedStyle(e).backgroundSize)
      assert.equal(keepSize, '300% 200%', `expected .ex-ico.art backgroundSize 300% 200%, got ${keepSize}`)
    }
    const missingBldArt = await p.locator('.explore-body .ex-ico').evaluateAll((els) =>
      els.filter((e) => getComputedStyle(e).backgroundImage === 'none').length,
    )
    assert.equal(missingBldArt, 0, `${side}: missing building icons`)
    if (side === 'human') await p.screenshot({ path: '/tmp/ember-explore-buildings.jpg', quality: 89 })

    // Tech & Items (16 upgrades + 6 or 7 items)
    await p.locator('[data-explore-tab="tech"]').click()
    const techCount = await p.locator('.explore-body .ex-card').count()
    assert.equal(techCount, side === 'human' ? 22 : 23, `${side}: expected tech+item count`)
  }

  // Close with Escape
  await p.keyboard.press('Escape')
  assert.equal(await p.locator('#overlay').isHidden(), true)

  console.log('Explore browser errors:', errors)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
