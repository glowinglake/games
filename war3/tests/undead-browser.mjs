import { checkCommandSigns } from './command-signs.mjs'
import assert from 'node:assert/strict'
import { parseRecord, restoreGame } from '../src/simulation/replay.ts'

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
  await p.locator('#lords button').nth(3).click()
  await p.waitForSelector('#toast', { state: 'hidden' })
  await shot('undead')
  await p.locator('#start').click()
  await p.waitForSelector('#souls')
  assert.match(await p.locator('#selected .name').innerText(), /Necropolis/)
  await p.keyboard.press('F9')
  await p.waitForSelector('#dialog h2:text("Undead · Scourge")')
  await p.keyboard.press('Escape')
  await p.keyboard.press('F8')
  await p.waitForSelector('#selected .portrait canvas')
  await checkCommandSigns(p, 'worker')
  await p.keyboard.press('Space')
  await p.keyboard.press('b')
  await p.waitForSelector('[aria-label="Altar of Darkness [A]"]')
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
  await p.waitForSelector('[aria-label*="Summon Crypt Lord"]')
  await p.locator('#commands [data-slot="0"]').click()
  await p.waitForFunction(() => document.querySelector('#food').innerText.startsWith('10'))
  await leave()
  // Add a third subgroup to the saved opening using ordinary simulation commands.
  const saved = await p.evaluate(() => localStorage.getItem('ember3.save'))
  const game = restoreGame(parseRecord(saved))
  const worker = game.units.find((u) => !u.team && u.kind === 'worker' && u.order === 'idle')
  assert.equal(game.issue({ type: 'place', kind: 'barracks', id: worker.id, p: { x: 488, y: 362 } }), '')
  for (let i = 0; i < 380; i++) game.step()
  const barracks = game.units.find((u) => !u.team && u.kind === 'barracks')
  assert.equal(game.issue({ type: 'train', kind: 'guard', id: barracks.id }), '')
  await p.evaluate((rec) => localStorage.setItem('ember3.save', JSON.stringify(rec)), game.history)
  await load(240)
  await p.keyboard.press('F1')
  await checkCommandSigns(p, 'hero')
  await p.waitForSelector('[aria-label*="Impale"]')
  await p.keyboard.press('o')
  await p.waitForSelector('[aria-label*="Carrion Beetles"]')
  await p.keyboard.press('w')
  await p.waitForSelector('#commands [data-slot="9"][data-key="w"]')
  await p.keyboard.press('w')
  await p.waitForFunction(() =>
    document.querySelector('#commands [data-slot="9"]').classList.contains('waiting'),
  )
  await p.waitForFunction(() =>
    /^\d+$/.test(document.querySelector('#commands [data-slot="9"] strong').innerText),
  )
  await p.keyboard.press('q')
  await p.waitForFunction(() => getComputedStyle(document.querySelector('#world')).cursor === 'crosshair')
  await p.waitForSelector('#hint:text("Left-click to confirm")')
  await p.keyboard.press('Escape')
  await p.waitForFunction(() => getComputedStyle(document.querySelector('#world')).cursor !== 'crosshair')
  // Multi-select combat units (Ghoul + Skeleton Warrior + Crypt Lord): HUD must lead with the first Hero's menu & inventory
  await p.keyboard.press('F2')
  await p.waitForSelector('.sel-card')
  await p.waitForSelector('#commands [data-slot="7"][data-key="o"]')
  await p.waitForSelector('#commands [data-slot="8"][data-key="q"]')
  assert.ok((await p.locator('#inventory .inv-slot.filled').count()) >= 1)
  await p.waitForSelector('.sel-card.active-sub[title^="Crypt Lord"]')
  for (const name of ['Ghoul', 'Skeleton Warrior', 'Crypt Lord']) {
    await p.keyboard.press('Tab')
    await p.waitForSelector(`.sel-card.active-sub[title^="${name}"]`)
    assert.equal(await p.locator('.sel-card').count(), 3)
    assert.equal(
      await p.locator('#commands [data-slot="7"][data-key="o"]').count(),
      Number(name === 'Crypt Lord'),
    )
  }
  await p.waitForSelector('#commands [data-slot="7"][data-key="o"]')
  await shot('undead-lord')
  await leave()
  await click('Replays')
  await click('Play')
  await p.waitForSelector('#souls')
  await p.waitForSelector('#hint:text("Replay")')
  await p.keyboard.press('F10')
  await p.locator('#dialog').getByText('Main menu', { exact: true }).click()

  // An unversioned save must not silently load or get replaced on rejection.
  const oldSave = await p.evaluate(() => {
    const rec = JSON.parse(localStorage.getItem('ember3.save'))
    delete rec.version
    const raw = JSON.stringify(rec)
    localStorage.setItem('ember3.save', raw)
    return raw
  })
  await click('Load game')
  await p.waitForSelector('#dialog h2:text("Cannot open match")')
  assert.match(await p.locator('#dialog p').innerText(), /version/i)
  assert.equal(await p.evaluate(() => localStorage.getItem('ember3.save')), oldSave)
  await click('Back')
}
