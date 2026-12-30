import { chromium } from 'playwright'
import assert from 'node:assert/strict'

// Fixed High/Retina scenes. Timings vary by GPU, so only functional
// invariants are assertions. Sample browser frame intervals separately
// from JS submission time, which doesn't include all GPU work.
const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  p.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  await p.route('http://127.0.0.1:5173/', (route) =>
    route.fulfill({
      contentType: 'text/html',
      body: '<canvas id="world"></canvas><canvas id="labels"></canvas><canvas id="map"></canvas><div id="bottom"></div>',
    }),
  )
  await p.goto('http://127.0.0.1:5173/')
  const results = await p.evaluate(async () => {
    const { View, loaded } = await import('/src/view.ts')
    const { Game, dt } = await import('/src/game.ts')
    await loaded
    const view = new View(),
      game = new Game()
    view.menu = false
    view.quality = 3
    const renderer = view.renderer
    renderer.info.autoReset = false
    const gl = renderer.getContext()
    const debug = gl.getExtension('WEBGL_debug_renderer_info')
    const gpu = debug
      ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL)
      : gl.getParameter(gl.RENDERER)
    const percentile = (a, p) => +a.sort((a, b) => a - b)[Math.ceil(a.length * p) - 1].toFixed(2)
    const scenes = []
    async function run(name) {
      const intervals = [],
        submit = [],
        picks = []
      let last
      for (let i = 0; i < 114; i++) {
        const now = await new Promise((r) => requestAnimationFrame(r))
        if (i >= 14) intervals.push(now - last)
        last = now
        if (i % 3 === 0) {
          view.beforeStep(game)
          game.step()
        }
        const start = performance.now()
        view.hit(game, { x: 361, y: 424 })
        const draw = performance.now()
        renderer.info.reset()
        view.render(game, game.time + ((i % 3) * dt) / 3)
        if (i >= 14) {
          submit.push(performance.now() - draw)
          picks.push(draw - start)
        }
      }
      const { calls, triangles } = renderer.info.render
      scenes.push({
        name,
        calls,
        triangles,
        medianMs: percentile(intervals, 0.5),
        p95Ms: percentile(intervals, 0.95),
        over25ms: intervals.filter((t) => t > 25).length,
        submitMs: percentile(submit, 0.5),
        pickMs: percentile(picks, 0.5),
      })
    }
    view.render(game, 0)
    await run('Opening')
    for (let i = 0; i < 24; i++)
      game.spawn(i % 2 ? 'archer' : 'guard', 0, 420 + (i % 6) * 28, 385 + Math.floor(i / 6) * 30)
    await run('24 soldiers')
    view.center.x = 1160
    await run('Army offscreen')
    view.center.x = 382
    view.zoom = 0.7
    await run('Zoomed out')

    const walking = new Game()
    const unit = walking.units.find((u) => u.kind === 'worker' && u.team === 0)
    // Fly across open ground south of Town Hall (height 148) so the ray isn't occluded by its roof.
    const flyer = walking.spawn('gryphon', 0, 390, 525)
    walking.assign(unit, 'walk', { x: 105, y: 425 })
    walking.assign(flyer, 'walk', { x: 160, y: 525 })
    view.zoom = 1
    view.render(walking, 0)
    let still = 0,
      picked = 0,
      flyPicked = 0,
      flyBoxed = 0
    for (let i = 0; i < 64; i++) {
      const actor = view.actors.get(unit.id)
      const previous = actor.model.position.clone()
      if (i % 3 === 0) {
        view.beforeStep(walking)
        walking.step()
      }
      view.render(walking, walking.time + ((i % 3) * dt) / 3)
      const pos = actor.model.position
      if (i > 0 && previous.distanceTo(pos) < 0.00001) still++
      const screen = view.project({ x: pos.x, y: pos.z }, 13)
      if (view.hit(walking, view.world(screen.x, screen.y), screen) === unit) picked++
      const fb = view.unitScreenBounds(flyer)
      const fmid = { x: (fb.head.x + fb.feet.x) * 0.5, y: (fb.head.y + fb.feet.y) * 0.5 }
      if (view.hit(walking, view.world(fmid.x, fmid.y), fmid) === flyer) flyPicked++
      // Grazing box touching only the upper right edge of the moving flying unit
      if (view.enclosedBox(flyer, { x0: fb.right - 2, y0: fb.top - 12, x1: fb.right + 40, y1: fb.top + 8 }))
        flyBoxed++
      await new Promise((r) => requestAnimationFrame(r))
    }

    const orders = []
    for (let j = 0; j < 14; j++) {
      const g = new Game(),
        ids = []
      for (let i = 0; i < 12; i++)
        ids.push(g.spawn('guard', 0, 412 + 25 * (i % 4), 390 + Math.floor(i / 4) * 27).id)
      for (let i = 0; i < 18; i++) g.step()
      const t = performance.now()
      g.issue({ type: 'order', order: 'march', ids, p: { x: 1040, y: 433 } })
      g.step()
      if (j > 2) orders.push(performance.now() - t)
    }
    return {
      gpu,
      scenes,
      still,
      picked,
      flyPicked,
      flyBoxed,
      orderMs: percentile(orders, 0.5),
      glError: gl.getError(),
    }
  })
  console.log(results.gpu)
  console.table(results.scenes)
  console.log(
    '12-unit march median (ms)',
    results.orderMs,
    'Stationary intervals / 63',
    results.still,
    'Successful picks / 64',
    results.picked,
    'Flyer picks / 64',
    results.flyPicked,
    'Flyer grazing boxes / 64',
    results.flyBoxed,
  )
  assert.deepEqual(errors, [])
  assert.equal(results.glError, 0)
  assert.equal(results.still, 0)
  assert.equal(results.picked, 64)
  assert.equal(results.flyPicked, 64)
  assert.equal(results.flyBoxed, 64)
} finally {
  await browser.close()
}
