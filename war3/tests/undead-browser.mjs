import assert from 'node:assert/strict'

// Enter through the normal UI. Advance a saved command log to skip the
// construction and recruitment waits without modifying the running simulation.
export async function undeadBattle(p, shot) {
  const click = (text) => p.getByText(text, { exact: true }).click()
  const leave = async () => {
    await p.keyboard.press('F10')
    await p.locator('#dialog').getByText('Save game', { exact: true }).click()
    await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
  }
  const load = async (ticks) => {
    await p.evaluate((ticks) => {
      const rec = JSON.parse(localStorage.getItem('ember3.save'))
      if (rec.faction !== 'undead') throw Error('Save lost the faction')
      rec.length += ticks
      localStorage.setItem('ember3.save', JSON.stringify(rec))
    }, ticks)
    await click('Load game')
    await click('Continue')
    await p.waitForSelector('#map')
  }
  await p.locator('[data-faction=undead]').click()
  await p.locator('#lords button').nth(2).click()
  await p.waitForSelector('#toast', { state: 'hidden' })
  await shot('undead')
  await p.locator('#start').click()
  await p.waitForSelector('#souls')
  assert.match(await p.locator('#selected .name').innerText(), /Night Court/)
  await p.keyboard.press('F9')
  await p.waitForSelector('#dialog h2:text("Night Court")')
  await p.keyboard.press('Escape')
  await p.keyboard.press('F8')
  await p.waitForSelector('#selected .portrait canvas')
  await p.keyboard.press('Space')
  await p.keyboard.press('b')
  await p.waitForSelector('[aria-label="Altar of Echoes [A]"]')
  const art = await p
    .locator('#commands button:not([data-key=escape])')
    .evaluateAll((buttons) => buttons.map((b) => b.style.backgroundPosition))
  assert.equal(new Set(art).size, 11)
  await shot('undead-build')
  await p.keyboard.press('a')
  await p.mouse.click(1145, 500)
  await p.waitForFunction(() => document.querySelector('#gold').innerText === '320')
  await leave()
  await p.locator('[data-faction=human]').click()
  await load(450)
  await p.waitForSelector('#souls')
  // After loading the camera is centered on the same keep as during placement.
  await shot('undead-altar')
  await p.mouse.click(1145, 482)
  await p.waitForSelector('[aria-label*="Summon Lamplighter"]')
  await p.locator('#commands [data-slot="0"]').click()
  await p.waitForFunction(() => document.querySelector('#food').innerText.startsWith('10'))
  await leave()
  await load(240)
  await p.keyboard.press('F1')
  await p.waitForSelector('[aria-label*="Kindle"]')
  await p.keyboard.press('q')
  await p.waitForFunction(() =>
    document.querySelector('#commands [data-slot="8"]').classList.contains('waiting'),
  )
  await p.waitForFunction(() => /^\d+$/.test(document.querySelector('#commands [data-slot="8"] strong').innerText))
  await p.keyboard.press('o')
  await p.waitForSelector('[aria-label*="Beacon"]')
  await p.keyboard.press('w')
  await p.waitForSelector('#commands [data-slot="9"][data-key="w"]')
  await p.keyboard.press('w')
  await p.waitForFunction(() => getComputedStyle(document.querySelector('#world')).cursor === 'crosshair')
  await p.waitForSelector('#hint:text("Left-click to confirm")')
  await p.keyboard.press('Escape')
  await p.waitForFunction(() => getComputedStyle(document.querySelector('#world')).cursor !== 'crosshair')
  await shot('undead-lord')
  await leave()
  await click('Replays')
  await click('Play')
  await p.waitForSelector('#souls')
  await p.waitForSelector('#hint:text("Replay")')
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
}
