import { test } from 'node:test'
import assert from 'node:assert/strict'
import * as T from 'three'
import { Vision } from '../src/scene/vision.ts'
import { hit, unitScreenBounds } from '../src/scene/picking.ts'
import { placeHealthBar } from '../src/scene/overlays.ts'
import { createAudio } from '../src/audio/playback.ts'

function stubCanvas2D() {
  let draws = 0
  const ctx = {
    fillStyle: '',
    strokeStyle: '',
    lineWidth: 0,
    globalCompositeOperation: 'source-over',
    fillRect() {
      draws++
    },
    drawImage() {
      draws++
    },
    createRadialGradient() {
      return { addColorStop() {} }
    },
  }
  return {
    get draws() {
      return draws
    },
    reset() {
      draws = 0
    },
    canvas: {
      width: 0,
      height: 0,
      getContext() {
        return ctx
      },
    },
  }
}

test('View.prototype.alertAt sets alertPoint copy and alertTime = 3.2', async () => {
  const prevLoadAsync = T.TextureLoader.prototype.loadAsync
  T.TextureLoader.prototype.loadAsync = () => new Promise(() => {})
  try {
    const { View } = await import('../src/view.ts')
    const src = { x: 420, y: 310 }
    const mock = { alertPoint: undefined, alertTime: 0 }
    View.prototype.alertAt.call(mock, src)
    src.x = 999
    assert.deepEqual(mock.alertPoint, { x: 420, y: 310 })
    assert.equal(mock.alertTime, 3.2)
  } finally {
    T.TextureLoader.prototype.loadAsync = prevLoadAsync
  }
})

test('Vision skips redundant canvas redraws and texture uploads when signature is unchanged', () => {
  const prevDocument = globalThis.document
  const canvases = []
  globalThis.document = {
    createElement() {
      const stub = stubCanvas2D()
      canvases.push(stub)
      return stub.canvas
    },
  }
  try {
    const land = { material: { onBeforeCompile() {}, customProgramCacheKey: () => '' } }
    const vision = new Vision(land)
    const fieldStub = canvases[0]
    const memStub = canvases[1]
    const unit = { id: 1, team: 0, unitId: 'worker', x: 120, y: 240, progress: 0 }
    const game = {
      tick: 0,
      units: [unit],
      zones: [],
      sight: () => 200,
    }
    let uploads = 0
    Object.defineProperty(vision.texture, 'needsUpdate', {
      set(v) {
        if (v) uploads++
      },
    })

    vision.update(game, false)
    assert.equal(uploads, 1)
    assert.ok(fieldStub.draws > 0)

    fieldStub.reset()
    memStub.reset()
    game.tick = 10
    vision.update(game, false)
    assert.equal(uploads, 1, 'should not re-upload texture when nothing moved')
    assert.equal(fieldStub.draws, 0, 'should skip field redraw when signature is unchanged')
    assert.equal(memStub.draws, 0, 'should skip memory redraw when signature is unchanged')

    unit.x = 145
    game.tick = 14
    vision.update(game, false)
    assert.equal(uploads, 2, 'should re-upload texture after unit moves')
    assert.ok(fieldStub.draws > 0)
  } finally {
    globalThis.document = prevDocument
  }
})

test('picking hit() matches mobile units via screen capsule without calling ray.intersectObject', () => {
  const prevW = globalThis.innerWidth
  const prevH = globalThis.innerHeight
  globalThis.innerWidth = 1280
  globalThis.innerHeight = 720
  try {
    let intersectCalls = 0
    const camera = new T.PerspectiveCamera(37, 1280 / 720, 8, 2450)
    camera.position.set(0, 300, 300)
    const unit = { id: 7, kind: 'guard', mobile: true, flying: false, r: 14, progress: 0, x: 100, y: 100 }
    const actor = {
      entity: unit,
      batched: true,
      motion: { point: { x: 100, y: 100 } },
      model: { visible: true, position: new T.Vector3(100, 0, 100), updateMatrixWorld() {} },
    }
    const view = {
      scale: 1,
      camera,
      actors: new Map([[7, actor]]),
      ray: {
        setFromCamera() {},
        intersectObject() {
          intersectCalls++
          return []
        },
      },
      project(p, h = 0) {
        return { x: 400 + (p.x - 100), y: 400 - h }
      },
    }
    view.unitScreenBounds = (u) => unitScreenBounds(view, u)
    const game = { units: [unit] }

    const picked = hit(view, game, { x: 100, y: 100 }, { x: 402, y: 382 })
    assert.equal(picked, unit)
    assert.equal(intersectCalls, 0, 'mobile unit pick must skip ray.intersectObject')

    const missed = hit(view, game, { x: 200, y: 200 }, { x: 600, y: 200 })
    assert.equal(missed, undefined)
    assert.equal(intersectCalls, 0)
  } finally {
    globalThis.innerWidth = prevW
    globalThis.innerHeight = prevH
  }
})

test('picking hit() still uses ray.intersectObject for non-mobile buildings', () => {
  const prevW = globalThis.innerWidth
  const prevH = globalThis.innerHeight
  globalThis.innerWidth = 1280
  globalThis.innerHeight = 720
  try {
    let intersectCalls = 0
    const camera = new T.PerspectiveCamera(37, 1280 / 720, 8, 2450)
    camera.position.set(0, 300, 300)
    const keep = { id: 1, kind: 'keep', mobile: false, flying: false, r: 46, progress: 0, x: 100, y: 100 }
    const actor = {
      entity: keep,
      batched: false,
      motion: { point: { x: 100, y: 100 } },
      model: { visible: true, position: new T.Vector3(100, 0, 100), updateMatrixWorld() {} },
    }
    const view = {
      scale: 1,
      camera,
      actors: new Map([[1, actor]]),
      ray: {
        setFromCamera() {},
        intersectObject() {
          intersectCalls++
          return [{ distance: 120 }]
        },
      },
      project(p, h = 0) {
        return { x: 400 + (p.x - 100), y: 400 - h }
      },
    }
    view.unitScreenBounds = (u) => unitScreenBounds(view, u)
    const picked = hit(view, { units: [keep] }, { x: 100, y: 100 }, { x: 400, y: 340 })
    assert.equal(picked, keep)
    assert.equal(intersectCalls, 1)
  } finally {
    globalThis.innerWidth = prevW
    globalThis.innerHeight = prevH
  }
})

test('createAudio supports all legacy and new sound keys with throttling and cached noise buffer', () => {
  const prevAudio = globalThis.Audio
  const prevDoc = globalThis.document
  const prevWin = globalThis.window
  const prevCtx = globalThis.AudioContext
  let listeners = {}
  let createdBuffers = 0
  let starts = 0
  let fakeTime = 1
  class FakeParam {
    setValueAtTime() {}
    linearRampToValueAtTime() {}
    exponentialRampToValueAtTime() {}
  }
  class FakeNode {
    connect(n) {
      return n
    }
  }
  class FakeCtx {
    sampleRate = 48000
    state = 'running'
    destination = new FakeNode()
    get currentTime() {
      return fakeTime
    }
    createBuffer(ch, len, sr) {
      createdBuffers++
      const data = new Float32Array(len)
      return { getChannelData: () => data, length: len, sampleRate: sr, numberOfChannels: ch }
    }
    createOscillator() {
      const n = new FakeNode()
      n.type = 'sine'
      n.frequency = new FakeParam()
      n.start = () => starts++
      n.stop = () => {}
      return n
    }
    createGain() {
      const n = new FakeNode()
      n.gain = new FakeParam()
      return n
    }
    createBiquadFilter() {
      const n = new FakeNode()
      n.type = 'lowpass'
      n.frequency = new FakeParam()
      n.Q = { value: 1 }
      return n
    }
    createBufferSource() {
      const n = new FakeNode()
      n.buffer = null
      n.start = () => starts++
      n.stop = () => {}
      return n
    }
    resume() {
      return Promise.resolve()
    }
  }
  globalThis.Audio = class {
    loop = false
    volume = 1
    paused = true
    play() {
      this.paused = false
      return Promise.resolve()
    }
    pause() {
      this.paused = true
    }
  }
  globalThis.document = { body: { append() {} } }
  globalThis.window = {
    addEventListener(evt, fn) {
      listeners[evt] = fn
    },
  }
  globalThis.AudioContext = FakeCtx
  try {
    const { sound } = createAudio({ sound: true, music: 0.5, fx: 0.8 })
    listeners.pointerdown()
    assert.equal(createdBuffers, 1)
    const keys = [
      'hit',
      'click',
      'order',
      'ready',
      'strike',
      'heal',
      'haste',
      'soul',
      'alert',
      'error',
      'bow',
      'siege',
    ]
    for (const k of keys) {
      const before = starts
      sound(k)
      assert.ok(starts > before, `sound('${k}') should trigger audio nodes`)
      fakeTime += 2
    }
    const beforeHit = starts
    sound('hit')
    const afterFirstHit = starts
    assert.ok(afterFirstHit > beforeHit)
    sound('hit')
    assert.equal(starts, afterFirstHit, 'rapid duplicate hit cues should be throttled')

    const beforeAlert = starts
    sound('alert')
    const afterFirstAlert = starts
    assert.ok(afterFirstAlert > beforeAlert)
    fakeTime += 0.5
    sound('alert')
    assert.equal(starts, afterFirstAlert, 'rapid duplicate alert cues should be throttled')
    assert.equal(createdBuffers, 1, 'noise buffer should be created once and reused')
  } finally {
    globalThis.Audio = prevAudio
    globalThis.document = prevDoc
    globalThis.window = prevWin
    globalThis.AudioContext = prevCtx
  }
})

test('overlays placeHealthBar invariant remains intact', () => {
  const bars = []
  const a = placeHealthBar(bars, { x: 100, y: 100 }, 36, 7)
  const b = placeHealthBar(bars, { x: 105, y: 101 }, 36, 7)
  assert.equal(b.y, a.y - 7 - 2)
  assert.equal(bars.length, 2)
})
