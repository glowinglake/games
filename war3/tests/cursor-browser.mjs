import assert from 'node:assert/strict'

export async function checkCursor(page, camX) {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('http://127.0.0.1:5173/')
  await page.getByText('English', { exact: true }).click()
  await page.locator('#lock-cursor').check()
  await page.locator('#start').click()
  await page.waitForFunction(() => document.pointerLockElement === document.body)
  await page.keyboard.press('F10')
  await page.waitForFunction(() => !document.pointerLockElement)
  await page.locator('#dialog').getByText('Main menu', { exact: true }).click()
  await page.getByText('Play in frame', { exact: true }).click()
  await page.waitForURL('**/frame.html')
  const frame = await (await page.waitForSelector('iframe')).contentFrame()
  await frame.waitForSelector('#start')
  assert.ok(await frame.locator('#lock-cursor').isChecked())
  const rect = await page.locator('main').boundingBox()
  await page.mouse.move(rect.x + rect.width - 4, rect.y + rect.height - 4)
  await page.mouse.down()
  await page.mouse.move(rect.x + rect.width - 100, rect.y + rect.height - 90, { steps: 5 })
  await page.mouse.up()
  assert.ok((await page.locator('main').boundingBox()).width < rect.width)
  await frame.locator('#start').click()
  const locked = async () =>
    frame.waitForFunction(
      () => document.pointerLockElement === document.body && !document.querySelector('#game-cursor').hidden,
    )
  await locked()
  const [w, h] = await frame.evaluate(() => [innerWidth, innerHeight])
  assert.ok(w < 1440 && h < 900)
  const push = async (dx, dy) =>
    frame.evaluate(
      ([movementX, movementY]) => {
        document.body.dispatchEvent(
          new PointerEvent('pointerrawupdate', { movementX, movementY, bubbles: true }),
        )
        const m = new DOMMatrix(document.querySelector('#game-cursor').style.transform)
        return [m.m41, m.m42]
      },
      [dx, dy],
    )
  // The browser owns the physical pointer. Exercise real input, then inject
  // large relative deltas to test overshoot independent of monitor layout.
  await push(-4000, -4000)
  const burst = await frame.evaluate(() => {
    const hit = document.elementFromPoint
    let lookups = 0
    document.elementFromPoint = function (x, y) {
      lookups++
      return hit.call(this, x, y)
    }
    try {
      // Raw samples precede a single compatibility mouse event. All samples
      // should be visible immediately, with no double counting or hit tests.
      for (let i = 0; i < 50; i++)
        document.body.dispatchEvent(new PointerEvent('pointerrawupdate', { movementX: 4, movementY: 3 }))
      for (let i = 0; i < 2; i++)
        document.body.dispatchEvent(new MouseEvent('mousemove', { movementX: 100, movementY: 75 }))
      const m = new DOMMatrix(document.querySelector('#game-cursor').style.transform)
      return [m.m41, m.m42, lookups]
    } finally {
      document.elementFromPoint = hit
    }
  })
  assert.deepEqual(burst, [200, 150, 0])
  await page.mouse.move(600, 400)
  await push(-4000, -4000)
  await page.mouse.move(700, 460)
  assert.deepEqual(await push(0, 0), [100, 60])
  await push(-4000, -4000)
  await push(4000, Math.floor(h / 2))
  const x = await camX(frame)
  await page.waitForTimeout(650)
  assert.ok((await camX(frame)) > x + 8, 'camera should keep moving along the frame edge')
  assert.deepEqual(await push(4000, 4000), [w - 1, h - 1])
  assert.deepEqual(await push(-1, -2), [w - 2, h - 3])
  assert.deepEqual(await push(-4000, -4000), [0, 0])
  await page.keyboard.press('F8')
  const build = frame.locator('#commands [data-sign=build]')
  const aimAt = async (locator) => {
    const [x, y] = await locator.evaluate((el) => {
      const rect = el.getBoundingClientRect()
      return [Math.round(rect.x + rect.width / 2), Math.round(rect.y + rect.height / 2)]
    })
    await push(-4000, -4000)
    await push(x, y)
  }
  await aimAt(build)
  await frame.waitForSelector('#tip:not([hidden])')
  await page.mouse.down()
  await page.mouse.up()
  await frame.waitForSelector('#commands [data-sign=back]')
  await page.keyboard.press('Escape')
  await frame.waitForFunction(() => !document.pointerLockElement)
  await frame.waitForSelector('#dialog')
  await frame.locator('#dialog').getByText('Back', { exact: true }).click()
  await locked()
  await page.keyboard.press('F10')
  await frame.waitForSelector('#dialog')
  await frame.locator('#dialog').getByText('Settings', { exact: true }).click()
  await frame.locator('#dialog-lock-cursor').uncheck()
  await frame.locator('#dialog').getByText('Back', { exact: true }).click()
  await frame.waitForSelector('#overlay', { state: 'hidden' })
  assert.equal(await frame.evaluate(() => document.pointerLockElement), null)
}
