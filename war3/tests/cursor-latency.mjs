// Chrome trace estimate, not physical mouse-to-photon latency. Pair each cursor
// transform with the next submitted animation frame and its presentation event.
// Keep timings informational: GPU load and the display refresh rate vary.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'

function summarize(events) {
  events.sort((a, b) => a.ts - b.ts)
  const presented = new Map()
  const frames = []
  const moves = []
  for (const e of events) {
    if (e.name === 'cursorMoved') moves.push(e.ts)
    if (e.name !== 'AnimationFrame') continue
    if (e.ph === 's') frames.push(e)
    if (e.ph === 'f') presented.set(e.id, e.ts)
  }
  const samples = []
  let index = 0
  for (const ts of moves) {
    while (index < frames.length && frames[index].ts < ts) index++
    const end = presented.get(frames[index]?.id)
    if (end > ts) samples.push((end - ts) / 1000)
  }
  assert.ok(samples.length > 90, 'Too few paired Chrome presentation events')
  samples.sort((a, b) => a - b)
  const percentile = (p) => Number(samples[Math.floor(samples.length * p)].toFixed(1))
  return { samples: samples.length, medianMs: percentile(0.5), p95Ms: percentile(0.95) }
}

const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 2048, height: 1152 }, deviceScaleFactor: 2 })
  const session = await page.context().newCDPSession(page)
  await page.goto('http://127.0.0.1:5173/')
  await page.locator('#lock-cursor').check()
  await page.locator('#start').click()
  await page.waitForFunction(() => !!document.pointerLockElement)
  await page.evaluate(() => {
    const cursor = document.getElementById('game-cursor')
    new MutationObserver(() => performance.mark('cursorMoved')).observe(cursor, {
      attributes: true,
      attributeFilter: ['style'],
    })
  })
  const results = []
  const events = []
  session.on('Tracing.dataCollected', ({ value }) => {
    for (const e of value) if (e.name === 'AnimationFrame' || e.name === 'cursorMoved') events.push(e)
  })
  for (const [width, height] of [
    [2048, 1152],
    [1440, 900],
  ]) {
    await page.setViewportSize({ width, height })
    await page.waitForTimeout(3200)
    events.length = 0
    await session.send('Tracing.start', { categories: 'blink.user_timing,devtools.timeline' })
    for (let i = 0; i < 170; i++) {
      await page.mouse.move(
        950 + Math.round(Math.sin(i / 27) * 300),
        520 + Math.round(Math.cos(i / 27) * 180),
      )
      await page.waitForTimeout(4)
    }
    await page.waitForTimeout(150)
    const done = new Promise((resolve) => session.once('Tracing.tracingComplete', resolve))
    await session.send('Tracing.end')
    await done
    const renderWidth = await page.locator('#world').evaluate((el) => el.width)
    results.push({ width, height, renderWidth, ...summarize(events) })
  }
  console.table(results)
} finally {
  await browser.close()
}
