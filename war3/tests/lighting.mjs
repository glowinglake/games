import { chromium } from 'playwright'
import assert from 'node:assert/strict'

// Freeze the camera and simulation for repeatable comparisons across graphics settings.
const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  await page.route('http://127.0.0.1:5173/', (route) =>
    route.fulfill({
      contentType: 'text/html',
      body: '<canvas id="world"></canvas><canvas id="labels"></canvas><canvas id="map"></canvas><div id="bottom"></div>',
    }),
  )
  await page.goto('http://127.0.0.1:5173/')
  await page.evaluate(async () => {
    const { View, loaded } = await import('/src/view.ts')
    const { Game, dt } = await import('/src/game.ts')
    await loaded
    const { shades } = await import('/src/scene/portraitArt.ts')
    const { court, tombNames } = await import('/src/factions/undead/index.ts')
    const { atlases } = await import('/src/scene/portraitArt.ts')
    const { house } = await import('/src/factions/wild/rosters.ts')
    const view = new View()
    window.capture = (time, quality, x, y, zoom, yaw, spell) => {
      const faction = spell === 'orc' || spell === 'nightelf' ? spell : spell === 'court' ? 'undead' : 'human'
      const roster = faction !== 'human'
      const game = new Game(0, true, faction)
      if (roster) {
        // Keep the entire tech tree on screen, including transformed units and summons.
        game.units = []
        const buildings = Object.keys(tombNames).filter((k) => !shades.includes(k))
        buildings.forEach((kind, i) => {
          const b = game.spawn(kind, 0, 130 + (i % 7) * 84, 265 + Math.floor(i / 7) * 110)
          if (kind === 'keep') b.tier = 3
        })
        const heroes = faction === 'undead' ? court : house(faction)
        const units = faction === 'undead' ? shades : atlases[faction].portraits
        units.forEach((kind, i) => {
          const x = 149 + (i % 10) * 51
          const y = 469 + Math.floor(i / 10) * 70
          if (heroes.includes(kind)) game.spawnHeroEntity(kind, x, y)
          else game.spawn(kind, 0, x, y)
        })
      }
      view.quality = quality
      view.menu = x == null
      if (!view.menu) {
        view.center = { x, y }
        view.zoom = zoom
        view.yaw = yaw
        game.tick = Math.round(time / dt)
      }
      if (spell && !roster) {
        game.effect({ x: 457, y: 458 }, 'strike', 0.85)
        game.effects[0].life = 0.59
      }
      view.render(game, time)
      const ctx = document.createElement('canvas').getContext('2d')
      ctx.canvas.width = innerWidth
      ctx.canvas.height = innerHeight
      ctx.drawImage(view.canvas, 0, 0, innerWidth, innerHeight)
      ctx.drawImage(view.overlay, 0, 0, innerWidth, innerHeight)
      const pixels = ctx.getImageData(0, 0, innerWidth, innerHeight).data
      let light = 0
      for (let i = 0; i < pixels.length; i += 64) light += pixels[i] + pixels[i + 1] + pixels[i + 2]
      const gl = view.renderer.getContext()
      return {
        error: gl.getError(),
        light: (light * 64) / (pixels.length * 3),
        url: ctx.canvas.toDataURL('image/jpeg', 0.94),
      }
    }
  })
  const { writeFile } = await import('node:fs/promises')
  const frames = {}
  for (const [name, args] of Object.entries({
    west: [1, 3],
    east: [21, 3],
    day: [1, 3, 382, 430, 1, 0],
    night: [100, 3, 382, 430, 1, 0],
    strike: [1, 3, 382, 430, 1, 0, true],
    close: [1, 3, 419, 462, 1.59, 0.47],
    closeStrike: [1, 3, 419, 462, 1.59, 0.47, true],
    river: [3, 3, 729, 321, 1.4, -0.3],
    court: [15, 3, 382, 410, 0.84, 0, 'court'],
    orc: [15, 3, 382, 410, 0.84, 0, 'orc'],
    nightelf: [15, 3, 382, 410, 0.84, 0, 'nightelf'],
    low: [1, 1, 382, 430, 1, 0],
    ultra: [1, 4, 382, 430, 1, 0.7],
    auto: [1, 0],
    medium: [1, 2],
  })) {
    const { light, url, error } = await page.evaluate((args) => window.capture(...args), args)
    assert.deepEqual(errors, [])
    assert.ok(light > 8 && light < 230, name + ' exposure ' + light)
    frames[name] = light
    await writeFile('/tmp/ember-light-' + name + '.jpg', Buffer.from(url.split(',')[1], 'base64'))
    assert.equal(error, 0)
    console.log(name, Math.round(light))
  }
  assert.ok(frames.strike > frames.day + 1)
  assert.ok(frames.closeStrike > frames.close + 1)
  assert.ok(frames.day > frames.night)
  assert.ok(Math.abs(frames.auto - frames.west) < 5)
} finally {
  await browser.close()
}
