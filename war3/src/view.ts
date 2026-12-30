import {courtBeast} from './scene/court.ts'
import * as T from 'three'
import { Motion } from './scene/motion.ts'
import { UnitInstances } from './scene/instances.ts'
import { Atmosphere } from './scene/atmosphere.ts'
import { Optics } from './scene/optics.ts'
import { createEnvironment, materials } from './scene/mesh.ts'
import { Vision } from './scene/vision.ts'
import {
  Game,
  dt,
  camps,
  type Entity,
  type Kind,
  type Recruit,
  type Structure,
  isResource,
  stats,
} from './game.ts'
import { clamp, distance, H, W, type Point, river } from './navigation.ts'
import { building } from './scene/buildings.ts'
import {
  actorRole,
  animate,
  animateBallista,
  animateSpecial,
  ballista,
  fighter,
  specialUnit,
  type ActorRole,
} from './scene/actors.ts'
import { height, landscape } from './scene/landscape.ts'
export { loaded } from './scene/mesh.ts'

// These crops are for command cards only. The world is rendered entirely as meshes.
export function sprite(k: Exclude<Kind, Recruit>): [string, number] {
  if (k === 'tower' || k === 'farm' || k === 'mine' || k === 'grove')
    return ['structures', { tower: 2, farm: 3, mine: 4, grove: 5 }[k]]
  return ['citadels', k === 'keep' ? 0 : k === 'barracks' ? 1 : 2]
}
const tall: Record<Kind, number> = {
  keep: 148,
  altar: 82,
  barracks: 74,
  mill: 54,
  blacksmith: 58,
  scout_tower: 76,
  tower: 98,
  cannon_tower: 72,
  arcane_tower: 86,
  vault: 64,
  sanctum: 68,
  workshop: 66,
  aviary: 76,
  farm: 52,
  mine: 58,
  grove: 76,
  hero: 50,
  worker: 31,
  militia: 36,
  guard: 38,
  archer: 37,
  knight: 46,
  priest: 38,
  sorceress: 38,
  breaker: 40,
  copter: 28,
  mortar: 30,
  tank: 34,
  ballista: 28,
  gryphon: 40,
  dragonhawk: 40,
  elemental: 38,
  phoenix: 42,
}
const vec = (p: Point, h = 0) => new T.Vector3(p.x, height(p.x, p.y) + h, p.y)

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
const sunOffset = new T.Vector3(-575, 680, -385)
const lightAxes = new T.Quaternion().setFromRotationMatrix(
  new T.Matrix4().lookAt(sunOffset, new T.Vector3(), new T.Vector3(0, 1, 0)),
)
const toLight = lightAxes.clone().invert()

type Actor = {
  entity: Entity
  motion: Motion
  batched: boolean
  modelKey: string
  model: T.Group
  shadow: T.Mesh
  angle: number
  role: ActorRole
  prevSwing: number
  attackCount: number
  castAnim: number
  flinch: number
  prevHp: number
  cargoKind: 'gold' | 'wood'
}

export type ScreenBox = { x0: number; y0: number; x1: number; y1: number }

function pointToSegDist(px: number, py: number, ax: number, ay: number, bx: number, by: number) {
  const dx = bx - ax,
    dy = by - ay
  const lenSq = dx * dx + dy * dy
  const t = lenSq > 0 ? clamp(((px - ax) * dx + (py - ay) * dy) / lenSq, 0, 1) : 0
  return Math.hypot(px - (ax + dx * t), py - (ay + dy * t))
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
  scene = new T.Scene()
  instances = new UnitInstances(this.scene)
  skylight = new T.DirectionalLight(0xffdab6, 0.58)
  mist = new T.FogExp2(0x94b2c4, 0.00038)
  atmosphere = new Atmosphere(this.scene)
  camera = new T.PerspectiveCamera(37, 1, 8, 2450)
  sun = new T.DirectionalLight(0xffe6bd, 2.25)
  landscape = landscape(this.scene)
  vision = new Vision(this.landscape.land)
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
  quality = 3
  selection: number[] = []
  hover?: Entity
  cursor: Point = { x: 0, y: 0 }
  placing?: Structure
  strike = false
  ritual?:{caster:Entity,range:number,radius:number}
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
    this.miniGround.width = 420
    this.miniGround.height = 280
    const m = this.miniGround.getContext('2d')!
    m.scale(420 / W, 280 / H)
    m.drawImage(this.landscape.canvas, 0, 0, W, H)
    for (let z = 0; z < H; z++) {
      const [a, b] = river(z)
      m.fillStyle = Math.min(Math.abs(z - 277), Math.abs(z - 697)) < 21 ? '#a87d52' : '#266c8a'
      m.fillRect(a, z, b - a, 4)
    }
  }
  panTo(p: Point) {
    this.center = { x: p.x, y: p.y }
  }
  pingAt(p: Point) {
    this.pingPoint = { x: p.x, y: p.y }
    this.pingTime = 2.6
  }
  pan(dx: number, dy: number) {
    const s = Math.sin(this.angle),
      c = Math.cos(this.angle)
    this.center.x += c * dx + s * dy
    this.center.y += c * dy - s * dx
  }
  project(p: Point, h = 0) {
    const v = vec(p, h).project(this.camera)
    return { x: (v.x + 1) * innerWidth * 0.5, y: (1 - v.y) * innerHeight * 0.5 }
  }
  world(x: number, y: number) {
    this.ray.setFromCamera(
      new T.Vector2((x / innerWidth) * 2 - 1, 1 - (y / innerHeight) * 2),
      this.camera,
    )
    const { origin, direction } = this.ray.ray
    const v = new T.Vector3()
    let h = 0
    for (let i = 0; i < 4; i++) {
      this.ray.ray.at((h - origin.y) / Math.min(-0.05, direction.y), v)
      h = height(v.x, v.z)
    }
    return { x: v.x, y: v.z }
  }
  unitScreenBounds(u: Entity) {
    const pos = this.actors.get(u.id)?.motion.point ?? u
    const lift = u.flying ? 46 : 0
    const feet = this.project(pos, lift)
    const head = this.project(pos, lift + tall[u.kind])
    const hw = Math.max(10, this.scale * Math.max(u.r * 1.05, 11))
    const cx = (feet.x + head.x) * 0.5
    const top = Math.min(head.y, feet.y) - 4
    const bottom = Math.max(head.y, feet.y) + 6
    return { left: cx - hw, right: cx + hw, top, bottom, feet, head }
  }
  enclosedBox(u: Entity, box: ScreenBox) {
    const minX = Math.min(box.x0, box.x1)
    const maxX = Math.max(box.x0, box.x1)
    const minY = Math.min(box.y0, box.y1)
    const maxY = Math.max(box.y0, box.y1)
    const b = this.unitScreenBounds(u)
    return b.right + 4 >= minX && b.left - 4 <= maxX && b.bottom + 4 >= minY && b.top - 4 <= maxY
  }
  enclosed(u: Entity, a: Point, b: Point) {
    const p = this.project(a),
      r = this.project(b)
    return this.enclosedBox(u, { x0: p.x, y0: p.y, x1: r.x, y1: r.y })
  }
  hit(game: Game, p: Point, screen?: Point) {
    const q = screen ?? this.project(p)
    this.ray.setFromCamera(
      new T.Vector2((q.x / innerWidth) * 2 - 1, 1 - (q.y / innerHeight) * 2),
      this.camera,
    )
    let near = Infinity,
      hit: Entity | undefined
    for (const u of game.units) {
      const a = this.actors.get(u.id)
      if (!a?.model.visible) continue
      const b = this.unitScreenBounds(u)
      const segDist = pointToSegDist(q.x, q.y, b.head.x, b.head.y, b.feet.x, b.feet.y)
      if (segDist > Math.max(26, this.scale * (u.r + tall[u.kind] * 0.65))) continue
      if (!a.batched) a.model.updateMatrixWorld()
      const inter = this.ray.intersectObject(a.model, true)[0]
      const fallbackR = Math.max(16, this.scale * Math.max(u.r * 1.15, 14))
      const fallbackDist =
        u.mobile && segDist <= fallbackR
          ? this.camera.position.distanceTo(a.model.position) + segDist * 0.5
          : Infinity
      const d = inter?.distance ?? fallbackDist
      if (d < near) {
        near = d
        hit = u
      }
    }
    return hit
  }
  setupCamera(time: number) {
    const w = innerWidth,
      h = innerHeight
    const pixelRatio = Math.min(devicePixelRatio, [1.35, 0.77, 1, 1.5, 2][this.quality])
    if (
      this.overlay.width !== Math.round(w * pixelRatio) ||
      this.overlay.height !== Math.round(h * pixelRatio)
    ) {
      this.renderer.setPixelRatio(pixelRatio)
      this.renderer.setSize(w, h, false)
      this.overlay.width = Math.round(w * pixelRatio)
      this.overlay.height = Math.round(h * pixelRatio)
      this.ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0)
    }
    const phase = time % 38
    const east = phase > 19
    const zoom = this.menu ? 1.18 + 0.1 * Math.cos(time * 0.28) : this.zoom
    const pitch = this.menu
      ? 0.71 + Math.sin(time * 0.17) * 0.08
      : clamp(0.95 - (zoom - 1) * 0.41, 0.54, 1.15)
    this.angle = this.menu ? 0.28 * Math.cos(time * 0.22) - 0.48 : this.yaw
    if (this.menu) {
      this.center = {
        x: (east ? 1218 : 361) - Math.cos(this.angle) * 77 + Math.sin(time * 0.27) * 26,
        y: (east ? 462 : 435) + Math.sin(this.angle) * 77,
      }
    } else {
      this.center.x = clamp(this.center.x, 175, W - 175)
      this.center.y = clamp(this.center.y, 205, H - 192)
    }
    const radius = Math.max(638, (955 * h) / w) / zoom
    this.scale = h / (2 * Math.tan((this.camera.fov * Math.PI) / 360) * radius)
    const target = new T.Vector3(this.center.x, this.menu ? 23 : 2, this.center.y)
    this.camera.aspect = w / h
    this.camera.position
      .copy(target)
      .add(
        new T.Vector3(
          Math.sin(this.angle) * Math.cos(pitch) * radius,
          Math.sin(pitch) * radius,
          Math.cos(this.angle) * Math.cos(pitch) * radius,
        ),
      )
    this.camera.lookAt(target)
    this.camera.updateProjectionMatrix()
    this.camera.updateMatrixWorld()
    // Keep shadow texels fixed against the ground as the camera scrolls.
    const texel =
      (this.sun.shadow.camera.right - this.sun.shadow.camera.left) / this.sun.shadow.mapSize.x
    const snapped = this.sun.target.position.copy(target).applyQuaternion(toLight)
    snapped.x = Math.round(snapped.x / texel) * texel
    snapped.y = Math.round(snapped.y / texel) * texel
    snapped.applyQuaternion(lightAxes)
    this.sun.position.copy(snapped).add(sunOffset)
    this.sun.castShadow = this.quality !== 1
  }
  model(k: Kind, team: number, champion: number, tier = 1, heroClass?: string,undead=team===1) {
    const key = [k, team, champion, tier, heroClass ?? '',undead].join('/')
    if (!this.models.has(key)) {
      let g: T.Group
      if(k==='ballista')g=ballista(undead)
      else if(undead && ['gryphon','dragonhawk','copter','mortar','tank','elemental'].includes(k))g=courtBeast(k)
      else if(undead && ['worker','guard','archer','hero','priest','sorceress','breaker','militia','phoenix'].includes(k)){
        g=fighter(k==='phoenix'?'guard':k,team,champion,heroClass??k)
        if(k==='phoenix')g.scale.setScalar(1.62)
        if(k==='breaker')g.scale.set(1.3,1.13,1.3)
      }
      else if (
        [
          'knight',
          'copter',
          'mortar',
          'tank',
          'gryphon',
          'dragonhawk',
          'elemental',
          'phoenix',
          'priest',
          'sorceress',
          'breaker',
          'militia',
        ].includes(k) ||
        (k === 'hero' && heroClass === 'archmage')
      ) {
        g = specialUnit(k, heroClass,undead)
      } else if (['worker', 'guard', 'archer', 'hero'].includes(k)) {
        const mappedChamp =
          heroClass === 'mountain_king'
            ? 1
            : heroClass === 'blood_mage'
              ? 3
              : heroClass === 'paladin'
                ? 0
                : champion
        g = fighter(k, team===1?0:team, mappedChamp)
      } else {
        g = building(k, undead, tier)
      }
      this.models.set(key, g)
    }
    const clone = this.models.get(key)!.clone()
    const banner = clone.getObjectByName('banner') as T.Mesh | undefined
    if (banner) banner.geometry = banner.geometry.clone()
    return clone
  }
  // When one browser frame spans several ticks, retain the penultimate state.
  beforeStep(game: Game) {
    for (const actor of this.actors.values())
      if (actor.entity.mobile) actor.motion.observe(actor.entity, game.tick)
  }
  updateActor(game: Game, u: Entity, time: number, delta: number, heroCast: boolean) {
    const champion = u.kind === 'hero' ? game.history.champion : 0
    const modelKey = [u.kind, u.team, champion, u.tier, u.heroClass ?? '',u.undead].join('/')
    let a = this.actors.get(u.id)
    if (!a || a.modelKey !== modelKey) {
      if (a) {
        this.scene.remove(a.model, a.shadow)
        if (a.entity.kind === 'keep') {
          const flag = a.model.getObjectByName('banner') as T.Mesh | undefined
          flag?.geometry.dispose()
        }
      }
      const model = this.model(u.kind, u.team, champion, u.tier,u.heroClass,u.undead)
      const angle = u.team === 1 ? -0.85 : 0.56
      const batched = u.kind === 'worker' || u.kind === 'guard' || u.kind === 'archer'
      a = {
        model,
        entity: u,
        modelKey,
        motion: a?.motion ?? new Motion(u, game.tick),
        batched,
        shadow: this.shadow.clone(),
        angle,
        role: u.undead && ['priest','sorceress','winter','sexton'].includes(u.heroClass??u.kind)?'staff':u.heroClass==='harrier'?'bow':actorRole(u.kind, u.team===3?3:0, champion),
        prevSwing: 0,
        attackCount: 0,
        castAnim: 0,
        flinch: 0,
        prevHp: u.hp,
        cargoKind: 'gold',
      }
      model.rotation.y = u.mobile ? angle : 0
      this.actors.set(u.id, a)
      if (!a.batched) this.scene.add(model)
      this.scene.add(a.shadow)
    }
    const { model, shadow } = a
    model.visible = shadow.visible = this.menu || game.visible(u)
    if (!model.visible) return
    const elapsed = this.menu ? 0 : clamp(time - game.time, 0, dt)
    const sample = a.motion.sample(u, game.tick, elapsed / dt)
    let x = sample.x,
      z = sample.y
    const t = time + u.id * 2.3
    if (this.menu && u.kind === 'worker') {
      const node = game.find(u.target)!,
        keep = game.units.find((v) => v.kind === 'keep' && v.team === u.team)!
      const travel = 0.51 + 0.24 * Math.sin(t * 0.84)
      x = keep.x + (node.x - keep.x) * travel
      z = keep.y + (node.y - keep.y) * travel + Math.cos(u.id) * 11
      a.angle =
        Math.atan2(node.x - keep.x, node.y - keep.y) + (Math.cos(t * 0.84) < 0 ? Math.PI : 0)
    }
    const baseY = height(x, z)
    const flyLift = u.flying ? 46 + Math.sin(t * 2.8) * 2.8 : -0.3
    model.position.set(x, baseY + flyLift, z)
    shadow.position.set(x, baseY + 0.8, z)
    shadow.scale.set(u.r * (u.flying ? 2.8 : 3.35), 1, u.r * (u.flying ? 2.2 : 2.65))
    if (u.kind === 'hero' && u.avatarTimer > 0) model.scale.setScalar(1.62)
    else if (u.kind === 'hero') model.scale.setScalar(u.heroClass === 'archmage' ? 1.0 : 1.24)
    if (u.mobile) {
      if (u.swing > a.prevSwing + 0.1) a.attackCount++
      a.prevSwing = u.swing
      if (u.hp < a.prevHp) a.flinch = 0.18
      a.prevHp = u.hp
      a.flinch = Math.max(0, a.flinch - delta)
      if (u.kind === 'hero' && heroCast) a.castAnim = 0.45
      a.castAnim = Math.max(0, a.castAnim - delta)
      if (u.kind === 'worker' && u.order === 'gather') {
        const node = game.find(u.target)
        if (node) a.cargoKind = node.kind === 'grove' ? 'wood' : 'gold'
      }
      const target = u.moving ? u.route[0] : game.find(u.focus ?? u.target)
      if (!this.menu && target) a.angle = Math.atan2(target.x - u.x, target.y - u.y)
      const swing = u.kind === 'worker' ? u.swing : u.swing - elapsed
      if (u.kind === 'ballista') {
        animateBallista(model, t, u.moving, swing, a.angle, delta)
      } else if (
        (u.kind==='phoenix'&&!u.undead)||['knight', 'copter', 'mortar', 'tank', 'gryphon', 'dragonhawk', 'elemental'].includes(
          u.kind,
        ) ||
        (u.kind === 'hero' && u.heroClass === 'archmage')
      ) {
        animateSpecial(model, u.kind, t, u.moving, a.angle, delta)
      } else {
        animate(model, t, u.moving || (this.menu && u.kind === 'worker'), swing, a.angle, {
          delta,
          role: a.role,
          attackCount: a.attackCount,
          castAnim: a.castAnim,
          flinch: a.flinch,
          cargo: u.cargo,
          cargoKind: a.cargoKind,
        })
      }
      if (a.batched) this.instances.add(model)
    } else {
      model.scale.y = u.progress ? 1 - (0.85 * u.progress) / stats[u.kind][6] : 1
      if (u.kind === 'keep') {
        const flag = model.getObjectByName('banner') as T.Mesh | undefined
        if (flag) {
          const v = flag.geometry.attributes.position
          for (let i = 0; i < v.count; i++)
            v.setZ(i, 0.21 * v.getX(i) * Math.sin(t * 4 + v.getX(i) * 0.33))
          v.needsUpdate = true
          flag.geometry.computeVertexNormals()
        }
      }
      if (u.kind === 'mill') {
        const wheel = model.getObjectByName(u.undead?'courtWheel':'wheel')
        if (wheel) wheel.rotation[u.undead?'z':'x'] = t * 1.4
      }
      if(u.undead&&u.kind==='altar'){
        const relic=model.getObjectByName('relic')
        if(relic){relic.position.y=46+Math.sin(t*2.4)*3;relic.rotation.y=Math.sin(t)*.42}
      }
      if ((u.kind === 'tower' && u.undead) || u.kind === 'arcane_tower') {
        const crystal = model.getObjectByName('crystal')
        if (crystal) {
          crystal.position.y = (u.kind === 'arcane_tower' ? 66 : 74) + Math.sin(t * 2.2) * 3.0
          crystal.rotation.y = t * 1.1
        }
      }
    }
  }
  circle(p: Point, r: number, color: string, weight = 2) {
    const c = this.ctx
    c.beginPath()
    c.strokeStyle = color
    c.lineWidth = weight
    for (let i = 0; i <= 48; i++) {
      const a = (i * Math.PI) / 24,
        q = this.project({ x: p.x + Math.sin(a) * r, y: p.y + Math.cos(a) * r }, 2)
      if (!i) c.moveTo(q.x, q.y)
      else c.lineTo(q.x, q.y)
    }
    c.stroke()
  }
  text(p: Point, label: string, color: string) {
    const c = this.ctx
    c.font = 'bold 15px Georgia,serif'
    c.textAlign = 'center'
    c.strokeStyle = '#151720'
    c.lineWidth = 3
    c.strokeText(label, p.x, p.y)
    c.fillStyle = color
    c.fillText(label, p.x, p.y)
  }
  drawRallyFlag(game: Game, source: Entity, time: number) {
    const c = this.ctx,
      m = this.mini.getContext('2d')!
    const rallyEnt = source.rallyTarget ? game.find(source.rallyTarget) : undefined
    const dest = rallyEnt ? (this.actors.get(rallyEnt.id)?.motion.point ?? rallyEnt) : source.rally
    if (!dest) return
    const isEnemy = rallyEnt && (rallyEnt.team === 1 || rallyEnt.team === 3)
    const color =
      rallyEnt?.kind === 'mine'
        ? '#ffd452'
        : rallyEnt?.kind === 'grove'
          ? '#66e878'
          : isEnemy
            ? '#ff5c5c'
            : source.undead
              ? '#6bffe2'
              : '#ffe078'
    // Subtle pulsing ground ring around the rally target or point
    const pulse = 1 + 0.06 * Math.sin(time * 4.5)
    const ringR = rallyEnt ? rallyEnt.r * 1.18 * pulse : 12 * pulse
    this.circle(dest, ringR, '#0a0e1488', 4)
    this.circle(dest, ringR, color, 2)
    // Project flagpole base above ground, resource/building, or moving unit/Hero
    const lift = !rallyEnt
      ? 1
      : rallyEnt.mobile
        ? (rallyEnt.flying ? 46 : 0) + tall[rallyEnt.kind] + 14
        : tall[rallyEnt.kind] * 0.72
    const base = this.project(dest, lift)
    const poleH = 28
    const topY = base.y - poleH
    const wave = Math.sin(time * 5.2) * 2.5
    c.save()
    // Ground contact tick when rallying to terrain
    if (!rallyEnt) {
      c.fillStyle = '#070a10aa'
      c.beginPath()
      c.ellipse(base.x, base.y, 5, 2.6, 0, 0, Math.PI * 2)
      c.fill()
    }
    // Pole shadow & metallic shaft
    c.lineCap = 'round'
    c.strokeStyle = '#090b12bb'
    c.lineWidth = 4
    c.beginPath()
    c.moveTo(base.x, base.y)
    c.lineTo(base.x, topY)
    c.stroke()
    c.strokeStyle = '#d8c38c'
    c.lineWidth = 2
    c.beginPath()
    c.moveTo(base.x, base.y)
    c.lineTo(base.x, topY)
    c.stroke()
    // Fluttering swallowtail pennant banner
    c.beginPath()
    c.moveTo(base.x, topY + 1)
    c.quadraticCurveTo(base.x + 10, topY + 1 + wave * 0.5, base.x + 21, topY + 3 + wave)
    c.lineTo(base.x + 15, topY + 7.5 + wave * 0.75)
    c.lineTo(base.x + 21, topY + 12 + wave)
    c.quadraticCurveTo(base.x + 10, topY + 13 + wave * 0.45, base.x, topY + 13)
    c.closePath()
    c.fillStyle = color
    c.shadowColor = color
    c.shadowBlur = 6
    c.fill()
    c.shadowBlur = 0
    c.strokeStyle = '#24190e'
    c.lineWidth = 1.4
    c.stroke()
    // Golden finial orb on top of flagpole
    c.fillStyle = '#fff0b2'
    c.strokeStyle = '#3d2a0d'
    c.lineWidth = 1.2
    c.beginPath()
    c.arc(base.x, topY, 2.8, 0, Math.PI * 2)
    c.fill()
    c.stroke()
    c.restore()
    // Mini flag marker on minimap
    m.save()
    m.fillStyle = color
    m.strokeStyle = '#0e1018'
    m.lineWidth = 4
    m.beginPath()
    m.moveTo(dest.x, dest.y + 4)
    m.lineTo(dest.x, dest.y - 38)
    m.lineTo(dest.x + 32, dest.y - 26)
    m.lineTo(dest.x, dest.y - 14)
    m.closePath()
    m.stroke()
    m.fill()
    m.restore()
  }
  hud(game: Game, elapsed: number, time = game.time) {
    const c = this.ctx,
      m = this.mini.getContext('2d')!
    m.setTransform(1, 0, 0, 1, 0, 0)
    m.drawImage(this.miniGround, 0, 0)
    m.setTransform(this.mini.width / W, 0, 0, this.mini.height / H, 0, 0)
    m.fillStyle = '#10172277'
    m.fillRect(0, 0, W, H)
    m.save()
    m.globalCompositeOperation = 'multiply'
    m.globalAlpha = this.fogTint ? 0.66 : 0.2
    m.drawImage(this.vision.field, 0, 0, W, H)
    m.restore()
    if (this.pingPoint && this.pingTime > 0) {
      const pulse = 24 + 38 * ((this.pingTime * 2) % 1)
      m.beginPath()
      m.arc(this.pingPoint.x, this.pingPoint.y, pulse, 0, Math.PI * 2)
      m.strokeStyle = '#ffdf6e'
      m.lineWidth = 10
      m.stroke()
    }
    camps.forEach((p, i) => {
      if (!game.units.some((u) => u.camp === i)) return
      m.beginPath()
      m.arc(p.x, p.y, 30, 0, Math.PI * 2)
      m.fillStyle = '#ff9c24'
      m.fill()
      m.strokeStyle = '#451d0c'
      m.lineWidth = 7
      m.stroke()
    })
    const occupied: { x: number; y: number; width: number; h: number }[] = []
    let boxSet: Set<number> | undefined
    if (this.box) {
      const boxUnits = game.units.filter(
        (u) =>
          !u.team &&
          u.mobile &&
          this.actors.get(u.id)?.model.visible &&
          this.enclosedBox(u, this.box!),
      )
      const boxArmy = boxUnits.filter((u) => u.kind !== 'worker')
      boxSet = new Set((boxArmy.length ? boxArmy : boxUnits).map((u) => u.id))
    }
    for (const u of game.units) {
      const actor = this.actors.get(u.id)
      if (!actor?.model.visible) continue
      const display = actor.motion.point
      const hero = u.kind === 'hero',
        selected = this.selection.includes(u.id),
        hover = u === this.hover,
        preSelected = !!boxSet?.has(u.id)
      const r = u.kind === 'keep' ? 35 : u.mobile ? 14 : 20
      const color = !u.team
        ? '#79fa69'
        : u.team === 1
          ? '#ff5151'
          : u.team === 3
            ? '#ff9e38'
            : '#ffda68'
      m.fillStyle = selected ? 'white' : color
      m.strokeStyle = '#191725'
      m.lineWidth = 6
      m.strokeRect(display.x - r, display.y - r, r * 2, r * 2)
      m.fillRect(display.x - r, display.y - r, r * 2, r * 2)
      if (selected || hero || hover || preSelected) {
        const rad = u.r * (u.mobile ? 1.24 : 1.08)
        this.circle(display, rad, '#1823168c', 4)
        if(selected&&u.undead&&!u.progress&&(u.kind==='keep'||u.kind==='farm'))this.circle(display,u.kind==='keep'?180:125,'#76f5dd77',1.5)
        this.circle(display, rad, preSelected ? '#aaff70' : hero ? '#ffdb57' : color)
        if (hero && selected) this.circle(display, rad + 3, '#fff8b3a1', 1.5)
      }
      if (selected && (u.rally || u.rallyTarget)) this.drawRallyFlag(game, u, time)
      if (
        !isResource(u) &&
        (selected || hover || u.progress || (this.bars && (u.mobile || u.hp < u.max)))
      ) {
        const q = this.project(display, tall[u.kind] + 3),
          w = hero ? 66 : u.mobile ? clamp(16 * this.scale, 24, 38) : 75
        const h = hero || u.progress ? 13 : 7
        let obstacle
        while (
          (obstacle = occupied.find(
            (b) =>
              Math.abs(b.x - q.x) < (w + b.width) / 2 + 3 &&
              b.y < q.y + h + 2 &&
              q.y < b.y + b.h + 2,
          ))
        ) {
          q.y = obstacle.y - h - 2
        }
        occupied.push({ ...q, width: w, h })
        c.fillStyle = '#0b0b0e'
        c.fillRect(q.x - w / 2 - 1, q.y - 1, w + 2, h)
        c.fillStyle = color
        c.fillRect(q.x - w / 2, q.y, (w * u.hp) / u.max, 5)
        if (hero) {
          c.fillStyle = '#459aff'
          c.fillRect(q.x - w / 2, q.y + 6, (w*u.mana)/Math.max(1,u.maxMana), 5)
          this.text({ x: q.x - w / 2 - 9, y: q.y + 10 }, String(u.level), '#ffdf86')
        }
        if (u.progress) {
          c.fillStyle = '#ffc345'
          c.fillRect(q.x - w / 2, q.y + 6, w * (1 - u.progress / stats[u.kind][6]), 5)
        }
      }
      if (u.cargo) this.text(this.project(display, 22), '♦', '#ffd250')
    }
    const bottomEl = document.getElementById('bottom')
    const bottomTop = bottomEl?.offsetTop || innerHeight
    const corners = [
      [0, 49],
      [innerWidth, 49],
      [innerWidth, bottomTop],
      [0, bottomTop],
    ]
    m.beginPath()
    for (const [x, y] of corners) {
      const p = this.world(x, y)
      m.lineTo(clamp(p.x, 5, W - 5), clamp(p.y, 5, H - 5))
    }
    m.closePath()
    m.lineWidth = 7
    m.strokeStyle = 'white'
    m.stroke()
    for (const e of game.effects) {
      const f = 1 - Math.max(0, e.life - elapsed) / e.total,
        k = e.kind
      const color =
        k==='frost'?'#96edff':k==='eclipse'||k==='volley'?'#c297ff':k==='soul'?'#6bffe2':k === 'heal'
          ? '#74ffa2'
          : k === 'haste'
            ? '#a7c3ff'
            : k === 'red'
              ? '#ff5040'
              : k === 'point'
                ? '#7dff67'
                : '#ffdb61'
      c.save()
      c.globalAlpha = 1 - f * f
      if (e.label) this.text(this.project(e, 35 + f * 29), e.label, color)
      else if (e.end) {
        const a = this.project(e, e.launch ?? 19),
          b = this.project(e.end, 16)
        const x = a.x + (b.x - a.x) * f,
          y = a.y + (b.y - a.y) * f - Math.sin(Math.PI * f) * 12
        c.beginPath()
        c.moveTo(x, y)
        c.lineTo(x + (a.x - b.x) * 0.12, y + (a.y - b.y) * 0.12)
        c.shadowColor = color
        c.shadowBlur = 7
        c.strokeStyle = k==='soul'?color:'#fff5bd'
        c.lineWidth = 3
        c.stroke()
      } else if (k === 'point' || k === 'red') this.circle(e, 25 - 20 * f, color, 3)
      else {
        const r = e.radius ?? (k === 'heal' ? 140 : k === 'burst' ? 23 : 76)
        c.shadowColor = color
        c.shadowBlur = 12
        this.circle(e, r * f, color, 2)
        if (this.quality === 1 && k === 'strike') {
          const q = this.project(e)
          c.fillStyle = '#fff5ac'
          c.fillRect(q.x - 3, q.y - 180, 6, 180)
        }
      }
      c.restore()
    }
    if(this.ritual){
      const {caster,range,radius}=this.ritual
      this.circle(this.actors.get(caster.id)?.motion.point ?? caster,range,'#94eed998')
      this.circle(this.cursor,radius,distance(this.cursor,caster)<=range?'#86ffdc':'#ff5656',2)
    }
    if (this.strike && game.hero) {
      this.circle(this.actors.get(game.hero.id)?.motion.point ?? game.hero, 215, '#ffeaa3a1')
      this.circle(this.cursor, 76, distance(this.cursor, game.hero) <= 215 ? '#ffdc6a' : '#ff5656')
    }
    if (this.placing)
      this.circle(
        this.cursor,
        stats[this.placing][3],
        game.valid(this.placing, this.cursor) ? '#67ff69' : '#ff4833',
        4,
      )
    if (this.box) {
      const { x0, y0, x1, y1 } = this.box
      c.fillStyle = '#7bff882c'
      c.strokeStyle = '#aaff70'
      c.lineWidth = 1.5
      c.fillRect(x0, y0, x1 - x0, y1 - y0)
      c.strokeRect(x0, y0, x1 - x0, y1 - y0)
    }
  }
  private lastPick = { x: NaN, y: NaN, tick: -1 }
  render(game: Game, time: number, pointer?: Point) {
    const delta = clamp(time - this.lastTime, 0, 0.2)
    this.lastTime = time
    if (this.pingTime > 0) this.pingTime = Math.max(0, this.pingTime - delta)
    this.vision.update(game, this.menu)
    const day = this.menu ? (time % 38 > 19 ? 0.37 : 1) : game.daylight
    this.sun.color.setHex(0x90bcff).lerp(new T.Color(0xffdfaa), day)
    this.sun.intensity = 1.65 + 2.25 * day
    this.skylight.intensity = 0.24 + day * 0.45
    this.skylight.color.setHex(0x9488ff).lerp(new T.Color(0xffd1a2), day)
    this.mist.color.setHex(0x30427a).lerp(new T.Color(0x91a9c2), day)
    this.mist.density = this.menu ? 0.0004 : 0.0003
    this.ambient.intensity = 0.9 + day * 0.28
    this.ambient.groundColor.setHex(0x4b4368).lerp(new T.Color(0x7c745c), day)
    this.ambient.color.setHex(0x7b85cc).lerp(new T.Color(0xbad6ff), day)
    this.scene.environmentIntensity = 0.38 + day * 0.42
    materials.light.emissiveIntensity = 3.5 - 1.6 * day
    this.setupCamera(time)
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
        if (a.entity.kind === 'keep') {
          const flag = a.model.getObjectByName('banner') as T.Mesh | undefined
          flag?.geometry.dispose()
        }
        this.actors.delete(id)
      }
    this.instances.begin()
    for (const u of game.units) this.updateActor(game, u, time, delta, heroCast)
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
        this.preview = this.model(this.placing, 0, 0)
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
    this.optics.render(
      this.renderer,
      this.scene,
      this.camera,
      this.sun,
      day,
      this.quality,
      this.menu,
      time,
    )
    this.ctx.clearRect(0, 0, innerWidth, innerHeight)
    if (!this.menu) this.hud(game, clamp(time - game.time, 0, dt), time)
    else {
      const fade = 1 - Math.min(1, Math.abs((time % 19) - 19) * 2, time < 1 ? 1 : (time % 19) * 2)
      if (fade > 0) {
        this.ctx.fillStyle = 'rgba(12,13,20,' + fade + ')'
        this.ctx.fillRect(0, 0, innerWidth, innerHeight)
      }
    }
  }
}
