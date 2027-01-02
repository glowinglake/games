import { pan, project, world, setupCamera, vec } from './scene/camera.ts'
import { unitScreenBounds, enclosedBox, enclosed, hit, type ScreenBox } from './scene/picking.ts'
import { createModel, updateActor, type Actor } from './scene/models.ts'
import { hud } from './scene/overlays.ts'
export type { ScreenBox } from './scene/picking.ts'
import * as T from 'three'

import { UnitInstances } from './scene/instances.ts'
import { Atmosphere } from './scene/atmosphere.ts'
import { LockedFrameBudget } from './scene/frameBudget.ts'
import { Optics } from './scene/optics.ts'
import { createEnvironment, materials } from './scene/mesh.ts'
import { Vision } from './scene/vision.ts'
import { Game, dt, type Entity, type Kind, type Recruit, type Structure } from './game.ts'
import { clamp, H, W, type Point, river } from './navigation.ts'
import { MAPS, type MapSpec } from './maps.ts'

import { landscape, setActiveMap } from './scene/landscape.ts'
export { loaded } from './scene/mesh.ts'

// These crops are for command cards only. The world is rendered entirely as meshes.
export function sprite(k: Exclude<Kind, Recruit>): [string, number] {
  if (k === 'tower' || k === 'farm' || k === 'mine' || k === 'grove')
    return ['structures', { tower: 2, farm: 3, mine: 4, grove: 5 }[k]]
  return ['citadels', k === 'keep' ? 0 : k === 'barracks' ? 1 : 2]
}

function contact() {
  const c = document.createElement('canvas')
  c.width = c.height = 96
  const ctx = c.getContext('2d')!,
    r = ctx.createRadialGradient(48, 48, 0, 48, 48, 48)
  r.addColorStop(0, '#0d0904ee')
  r.addColorStop(0.5, '#0d090478')
  r.addColorStop(1, '#0d090400')
  ctx.fillStyle = r
  ctx.fillRect(0, 0, 96, 96)
  return new T.Mesh(
    new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2),
    new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, depthWrite: false }),
  )
}

export class View {
  canvas = document.querySelector<HTMLCanvasElement>('#world')!
  overlay = document.querySelector<HTMLCanvasElement>('#labels')!
  ctx = this.overlay.getContext('2d')!
  mini = document.querySelector<HTMLCanvasElement>('#map')!
  renderer = new T.WebGLRenderer({
    canvas: this.canvas,
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
  })
  optics = new Optics(this.renderer)
  frameBudget = new LockedFrameBudget(this.renderer.getContext() as WebGL2RenderingContext)
  scene = new T.Scene()
  instances = new UnitInstances(this.scene)
  skylight = new T.DirectionalLight(0xffdab6, 0.58)
  mist = new T.FogExp2(0x94b2c4, 0.00038)
  atmosphere = new Atmosphere(this.scene)
  camera = new T.PerspectiveCamera(37, 1, 8, 2450)
  sun = new T.DirectionalLight(0xffe6bd, 2.25)
  map: MapSpec = MAPS.valley
  landscape = landscape(this.scene, this.map)
  vision = new Vision(this.landscape.land, this.map)
  ambient = new T.HemisphereLight(0xeef4ff, 0x7d8078, 1.05)
  shadow = contact()
  miniGround = document.createElement('canvas')
  models = new Map<string, T.Group>()
  actors = new Map<number, Actor>()
  private live = new Set<Entity>()
  seenSpells = new WeakSet<object>()
  lastTime = 0
  center = { x: 382, y: 430 }
  scale = 1
  zoom = 1
  yaw = 0
  angle = 0
  menu = true
  bars = true
  fogTint = true
  pingTime = 0
  pingPoint?: Point
  alertPoint?: Point
  alertTime = 0
  quality = 3
  private shadowSize = 2048
  private sunDayColor = new T.Color(0xffdfaa)
  private skyDayColor = new T.Color(0xffd1a2)
  private mistDayColor = new T.Color(0x91a9c2)
  private groundDayColor = new T.Color(0x7c745c)
  private ambientDayColor = new T.Color(0xbad6ff)
  selection: number[] = []
  hover?: Entity
  cursor: Point = { x: 0, y: 0 }
  placing?: Structure
  strike = false
  ritual?: { caster: Entity; range: number; radius: number }
  box?: ScreenBox
  preview?: T.Group
  ray = new T.Raycaster()
  constructor() {
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = T.PCFShadowMap
    this.sun.shadow.radius = 2.45
    this.scene.background = new T.Color(0x73919c)
    this.scene.fog = this.mist
    // Attach procedural sky/meadow IBL environment map for PBR metallic & armor reflections
    this.scene.environment = createEnvironment(this.renderer)
    this.scene.environmentIntensity = 0.65
    this.skylight.position.set(380, 230, 490)
    this.scene.add(this.skylight)
    this.scene.add(this.ambient, this.sun, this.sun.target)
    this.sun.castShadow = true
    this.sun.shadow.mapSize.set(2048, 2048)
    Object.assign(this.sun.shadow.camera, {
      left: -530,
      right: 530,
      bottom: -530,
      top: 530,
      near: 30,
      far: 1730,
    })
    this.sun.shadow.camera.updateProjectionMatrix()
    this.sun.shadow.normalBias = 0.62
    this.sun.shadow.bias = -0.0003
    this.buildMiniGround()
  }
  private buildMiniGround() {
    const map = this.map
    const maxDim = 420
    const scale = maxDim / Math.max(map.w, map.h)
    const gw = Math.round(map.w * scale)
    const gh = Math.round(map.h * scale)
    this.miniGround.width = gw
    this.miniGround.height = gh
    this.mini.width = gw
    this.mini.height = gh
    this.mini.style.aspectRatio = `${map.w} / ${map.h}`
    const m = this.miniGround.getContext('2d')!
    if (map.id === 'valley') {
      m.scale(gw / W, gh / H)
      m.drawImage(this.landscape.canvas, 0, 0, W, H)
      for (let z = 0; z < H; z++) {
        const [a, b] = river(z)
        m.fillStyle = Math.min(Math.abs(z - 277), Math.abs(z - 697)) < 21 ? '#a87d52' : '#266c8a'
        m.fillRect(a, z, b - a, 4)
      }
      return
    }
    m.drawImage(this.landscape.canvas, 0, 0, gw, gh)
    // Crisp water overlay matching shallow/deep gradients for readability
    const img = m.getImageData(0, 0, gw, gh)
    const data = img.data
    const deep: [number, number, number] =
      map.theme === 'coastal'
        ? [18, 92, 134]
        : map.theme === 'summer'
          ? [22, 88, 120]
          : map.theme === 'ruins'
            ? [18, 66, 82]
            : [26, 86, 122]
    const shallow: [number, number, number] =
      map.theme === 'coastal'
        ? [52, 168, 174]
        : map.theme === 'summer'
          ? [44, 146, 148]
          : map.theme === 'ruins'
            ? [36, 110, 108]
            : [46, 134, 148]
    for (let j = 0; j < gh; j++) {
      const wy = ((j + 0.5) / gh) * map.h
      for (let i = 0; i < gw; i++) {
        const wx = ((i + 0.5) / gw) * map.w
        const wd = map.waterDepth({ x: wx, y: wy })
        if (wd > 0) {
          const t = clamp(wd / 38, 0, 1)
          const idx = (j * gw + i) * 4
          data[idx] = Math.round(shallow[0] + (deep[0] - shallow[0]) * t)
          data[idx + 1] = Math.round(shallow[1] + (deep[1] - shallow[1]) * t)
          data[idx + 2] = Math.round(shallow[2] + (deep[2] - shallow[2]) * t)
        }
      }
    }
    m.putImageData(img, 0, 0)
    // Crisp bridge decks on top of water
    m.save()
    m.scale(gw / map.w, gh / map.h)
    for (const b of map.bridges) {
      const bw = b.orientation === 'h' ? b.length : b.width
      const bh = b.orientation === 'h' ? b.width : b.length
      m.fillStyle = map.theme === 'ruins' ? '#9c9580' : '#a87d52'
      m.fillRect(b.cx - bw / 2, b.cy - bh / 2, bw, bh)
      m.strokeStyle = '#382a1a'
      m.lineWidth = 6
      m.strokeRect(b.cx - bw / 2, b.cy - bh / 2, bw, bh)
    }
    for (const lm of map.landmarks) {
      m.fillStyle =
        lm.kind === 'temple'
          ? '#6ee7d8aa'
          : lm.kind === 'turtle_rock'
            ? '#7f986caa'
            : lm.kind === 'tavern'
              ? '#e6a856bb'
              : '#e85d52bb'
      m.beginPath()
      m.arc(lm.x, lm.y, Math.min(lm.r * 0.42, 42), 0, Math.PI * 2)
      m.fill()
    }
    m.restore()
  }
  setMap(map: MapSpec) {
    if (map.id === this.map.id) return
    this.landscape.dispose()
    this.map = map
    setActiveMap(map)
    this.landscape = landscape(this.scene, map)
    this.vision.setMap(map, this.landscape.land)
    for (const a of this.actors.values()) this.scene.remove(a.model, a.shadow)
    this.actors.clear()
    if (this.preview) {
      this.scene.remove(this.preview)
      this.preview = undefined
    }
    this.lastPick.tick = -1
    this.camera.far = map.w > 1600 || map.h > 1600 ? 3200 : 2450
    this.camera.updateProjectionMatrix()
    this.buildMiniGround()
    this.center = { x: map.playerBase.x, y: map.playerBase.y }
  }
  panTo(p: Point) {
    this.center = { x: p.x, y: p.y }
  }
  pingAt(p: Point) {
    this.pingPoint = { x: p.x, y: p.y }
    this.pingTime = 2.6
  }
  alertAt(p: Point) {
    this.alertPoint = { x: p.x, y: p.y }
    this.alertTime = 3.2
  }

  pan(dx: number, dy: number) {
    return pan(this, dx, dy)
  }
  project(p: Point, h = 0) {
    return project(this, p, h)
  }
  world(x: number, y: number) {
    return world(this, x, y)
  }
  unitScreenBounds(u: Entity) {
    return unitScreenBounds(this, u)
  }
  enclosedBox(u: Entity, box: ScreenBox) {
    return enclosedBox(this, u, box)
  }
  enclosed(u: Entity, a: Point, b: Point) {
    return enclosed(this, u, a, b)
  }
  hit(game: Game, p: Point, screen?: Point) {
    return hit(this, game, p, screen)
  }
  // When one browser frame spans several ticks, retain the penultimate state.
  beforeStep(game: Game) {
    for (const actor of this.actors.values())
      if (actor.entity.mobile) actor.motion.observe(actor.entity, game.tick)
  }

  private lastPick = { x: NaN, y: NaN, tick: -1 }
  render(game: Game, time: number, pointer?: Point) {
    if (game.map && game.map.id !== this.map.id) this.setMap(game.map)
    const delta = clamp(time - this.lastTime, 0, 0.2)
    this.lastTime = time
    if (this.pingTime > 0) this.pingTime = Math.max(0, this.pingTime - delta)
    if (this.alertTime > 0) this.alertTime = Math.max(0, this.alertTime - delta)
    const targetShadow = this.quality <= 2 ? 1024 : 2048
    if (targetShadow !== this.shadowSize) {
      this.shadowSize = targetShadow
      this.sun.shadow.mapSize.set(targetShadow, targetShadow)
      if (this.sun.shadow.map) {
        this.sun.shadow.map.dispose()
        this.sun.shadow.map = null
      }
    }
    this.vision.update(game, this.menu)
    const day = this.menu ? (time % 38 > 19 ? 0.37 : 1) : game.daylight
    this.sun.color.setHex(0x90bcff).lerp(this.sunDayColor, day)
    this.sun.intensity = 1.65 + 2.25 * day
    this.skylight.intensity = 0.24 + day * 0.45
    this.skylight.color.setHex(0x9488ff).lerp(this.skyDayColor, day)
    this.mist.color.setHex(0x30427a).lerp(this.mistDayColor, day)
    this.mist.density = this.menu ? 0.0004 : 0.0003
    this.ambient.intensity = 0.9 + day * 0.28
    this.ambient.groundColor.setHex(0x4b4368).lerp(this.groundDayColor, day)
    this.ambient.color.setHex(0x7b85cc).lerp(this.ambientDayColor, day)
    this.scene.environmentIntensity = 0.38 + day * 0.42
    materials.light.emissiveIntensity = 3.5 - 1.6 * day
    setupCamera(this, time)
    this.landscape.water.value = time
    this.landscape.grassTime.value = time
    let heroCast = false
    for (const e of game.effects) {
      if (
        (e.radius || e.kind === 'strike' || e.kind === 'heal' || e.kind === 'haste') &&
        !this.seenSpells.has(e)
      ) {
        this.seenSpells.add(e)
        heroCast = true
      }
    }
    this.live.clear()
    for (const u of game.units) this.live.add(u)
    // IDs repeat when loading a game. Compare entities by identity so a
    // new match cannot inherit the old pose or movement history.
    for (const [id, a] of this.actors)
      if (!this.live.has(a.entity)) {
        this.scene.remove(a.model, a.shadow)
        this.actors.delete(id)
      }
    this.instances.begin()
    for (const u of game.units) updateActor(this, game, u, time, delta, heroCast)
    this.instances.finish()
    if (pointer) {
      const p = this.world(pointer.x, pointer.y)
      // Refresh once per tick under a stationary pointer, or immediately on
      // pointer/camera movement. Click handlers always test the live pose.
      if (p.x !== this.lastPick.x || p.y !== this.lastPick.y || this.lastPick.tick !== game.tick) {
        this.cursor = p
        this.hover = this.hit(game, p, pointer)
        this.lastPick = { ...p, tick: game.tick }
      }
    } else {
      this.lastPick.tick = -1
      this.hover = undefined
    }
    if (this.preview?.name !== this.placing) {
      if (this.preview) this.scene.remove(this.preview)
      this.preview = undefined
      if (this.placing) {
        this.preview = createModel(this, this.placing, 0, 0, 1, undefined, game.faction)
        this.preview.name = this.placing
        this.scene.add(this.preview)
      }
    }
    this.preview?.position.copy(vec(this.cursor))
    this.atmosphere.update(
      game,
      this.center,
      time,
      day,
      (this.canvas.height * this.camera.projectionMatrix.elements[5]) / 2,
      this.quality,
      this.menu,
    )
    this.optics.render(this.renderer, this.scene, this.camera, this.sun, day, this.quality, this.menu, time)
    this.ctx.clearRect(0, 0, innerWidth, innerHeight)
    if (!this.menu) hud(this, game, clamp(time - game.time, 0, dt), time)
    else {
      const fade = 1 - Math.min(1, Math.abs((time % 19) - 19) * 2, time < 1 ? 1 : (time % 19) * 2)
      if (fade > 0) {
        this.ctx.fillStyle = 'rgba(12,13,20,' + fade + ')'
        this.ctx.fillRect(0, 0, innerWidth, innerHeight)
      }
    }
  }
}
