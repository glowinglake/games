import assert from 'node:assert/strict'

const shared = ['move', 'stop', 'hold', 'attack', 'patrol']
const artwork = new Map()

export async function checkCommandSigns(page, role) {
  const extra = role === 'worker' ? ['build', 'repair', 'gather'] : ['skills']
  await page.waitForSelector('#commands [data-sign="' + extra[0] + '"]')
  const signs = await page.locator('#commands [data-sign]').evaluateAll((buttons) =>
    buttons.map((b) => ({
      name: b.dataset.sign,
      path: b.querySelector('svg path')?.getAttribute('d'),
      fill: b.querySelector('svg path')?.getAttribute('fill'),
      background: getComputedStyle(b).backgroundImage,
    })),
  )
  assert.deepEqual(
    signs.map((s) => s.name),
    [...shared, ...extra],
  )
  for (const sign of signs) {
    assert.ok(sign.path && sign.fill)
    assert.equal(sign.background, 'none')
    if (artwork.has(sign.name)) assert.deepEqual(sign, artwork.get(sign.name))
    else artwork.set(sign.name, sign)
  }
  assert.equal(new Set(signs.map((s) => s.path)).size, signs.length)
}
