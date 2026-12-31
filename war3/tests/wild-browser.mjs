import { checkCommandSigns } from './command-signs.mjs'
import assert from 'node:assert/strict'
import { opening } from './wild-opening.mjs'

export async function wildBattle(p, shot) {
  const click = (name) => p.getByText(name, { exact: true }).click()
  const exit = async () => {
    await p.keyboard.press('F10')
    await p.locator('#dialog').getByText('Main menu', { exact: true }).click()
  }
  for (const side of ['orc', 'nightelf']) {
    const orc = side === 'orc'
    await p.locator('[data-faction=' + side + ']').click()
    assert.equal(await p.locator('#lords button').count(), 4)
    await p
      .locator('#lords button')
      .nth(orc ? 2 : 0)
      .click()
    await shot(side)
    await p.locator('#start').click()
    await p.waitForSelector('#map')
    assert.match(await p.locator('#souls').innerText(), orc ? /Fury/ : /Dew/)
    await p.keyboard.press('F9')
    await p.waitForSelector('#dialog h2')
    assert.match(await p.locator('#dialog').innerText(), orc ? /War Drums/ : /Dew Pools/)
    await p.keyboard.press('Escape')
    await p.keyboard.press('F8')
    await p.waitForSelector('#selected .portrait canvas')
    await checkCommandSigns(p, 'worker')
    await p.keyboard.press('b')
    await p.waitForSelector('[aria-label*="' + (orc ? 'Oath Pyre' : 'Moon Dais') + '"]')
    const art = await p
      .locator('#commands button:not([data-key=escape])')
      .evaluateAll((btns) => btns.map((b) => b.style.backgroundPosition))
    assert.equal(new Set(art).size, 11)
    await p.keyboard.press('a')
    await p.mouse.click(1145, 500)
    await p.waitForFunction(() => document.querySelector('#gold').innerText === '320')
    await exit()
    // Load a legal opening while a different faction is selected.
    await p.locator('[data-faction=human]').click()
    await p.evaluate((rec) => localStorage.setItem('ember3.save', JSON.stringify(rec)), opening(side).history)
    await click('Load game')
    await click('Continue')
    await p.waitForSelector('#map')
    assert.equal(await p.locator('body').getAttribute('data-faction'), side)
    await p.keyboard.press('v')
    await p.waitForSelector('#commands [data-slot="6"].waiting strong')
    await p.keyboard.press('F1')
    await checkCommandSigns(p, 'hero')
    await p.waitForSelector('#selected .portrait canvas')
    const q = p.locator('#commands [data-slot="8"]')
    assert.match(await q.getAttribute('aria-label'), orc ? /Ember Howl/ : /Starfall Arrows/)
    assert.match(await q.evaluate((b) => b.style.backgroundImage), new RegExp(side + '-icons'))
    await p.keyboard.press('q')
    if (!orc) {
      await p.waitForSelector('#hint:text("Left-click to confirm")')
      await p.mouse.click(972, 473)
    }
    await p.waitForSelector('#commands [data-slot="8"].waiting')
    await shot(side + '-hero')
    await p.locator('#commands [data-sign=skills]').click()
    await p.waitForSelector('#commands [data-sign=back] svg')
    await p.waitForSelector('[aria-label*="' + (orc ? 'Fang Trap' : 'Tailwind') + '"]')
    await p.keyboard.press('w')
    await p.waitForSelector('#commands [data-slot="9"]:not(.waiting)')
    await exit()
    await click('Replays')
    await click('Play')
    await p.waitForSelector('#hint:text("Replay")')
    assert.equal(await p.locator('body').getAttribute('data-faction'), side)
    await exit()
  }
}
