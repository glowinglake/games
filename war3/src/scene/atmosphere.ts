import * as T from 'three'
import { height } from './landscape.ts'
import { rng } from './mesh.ts'
import { W, H, type Point } from '../navigation.ts'
import { dt, type Game } from '../game.ts'

// Two depth-tested batches. The particles use world units, including their
// diameter, so zooming doesn't turn a spark into a floating UI marker.
class Plume {
  private count = 0
  private geometry = new T.BufferGeometry()
  private position = new T.BufferAttribute(new Float32Array(3 * 1024), 3).setUsage(
    T.DynamicDrawUsage,
  )
  private tint = new T.BufferAttribute(new Float32Array(4 * 1024), 4).setUsage(T.DynamicDrawUsage)
  private size = new T.BufferAttribute(new Float32Array(1024), 1).setUsage(T.DynamicDrawUsage)
  private pixels = { value: 1 }
  private color = new T.Color()
  constructor(scene: T.Scene, additive: boolean) {
    this.geometry.setAttribute('position', this.position)
    this.geometry.setAttribute('tint', this.tint)
    this.geometry.setAttribute('diameter', this.size)
    const material = new T.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: additive ? T.AdditiveBlending : T.NormalBlending,
      uniforms: { pixels: this.pixels },
      vertexShader: `
        attribute vec4 tint;
        attribute float diameter;
        uniform float pixels;
        varying vec4 ink;
        void main(){
          ink=tint;
          gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
          gl_PointSize=clamp(diameter*pixels/gl_Position.w,1.,220.);
        }`,
      fragmentShader: `
        varying vec4 ink;
        void main(){
          vec2 q=gl_PointCoord*2.-1.;
          float a=max(0.,1.-dot(q,q));
          gl_FragColor=vec4(ink.rgb,ink.a*a*a*a);
        }`,
    })
    const points = new T.Points(this.geometry, material)
    points.frustumCulled = false
    points.renderOrder = additive ? 3 : 2
    scene.add(points)
  }
  add(x: number, y: number, z: number, size: number, color: number, alpha: number) {
    if (this.count >= this.position.count) return
    this.color.setHex(color)
    this.position.setXYZ(this.count, x, y, z)
    this.tint.setXYZW(this.count, this.color.r, this.color.g, this.color.b, alpha)
    this.size.setX(this.count++, size)
  }
  flush(pixels: number) {
    this.pixels.value = pixels
    this.geometry.setDrawRange(0, this.count)
    this.position.needsUpdate = this.tint.needsUpdate = this.size.needsUpdate = true
    this.count = 0
  }
}

export class Atmosphere {
  private smoke: Plume
  private glow: Plume
  private lamps = [new T.PointLight(0xff8231, 0, 62), new T.PointLight(0xff8231, 0, 62)]
  private magic = new T.PointLight(0xffca4c, 0, 145)
  private motes: T.Vector3[]
  constructor(scene: T.Scene) {
    this.smoke = new Plume(scene, false)
    this.glow = new Plume(scene, true)
    scene.add(...this.lamps, this.magic)
    const random = rng(818)
    this.motes = Array.from({ length: 395 }, () => {
      const x = random() * W,
        z = random() * H
      return new T.Vector3(x, height(x, z) + random() * 34 + 6, z)
    })
  }
  update(
    game: Game,
    center: Point,
    time: number,
    day: number,
    pixels: number,
    quality: number,
    menu: boolean,
  ) {
    for (const light of [...this.lamps, this.magic]) {
      light.visible = quality !== 1
      light.intensity = 0
    }
    if (quality === 1) {
      this.glow.flush(pixels)
      this.smoke.flush(pixels)
      return
    }
    for (const u of game.units) {
      const { x, y: z, kind } = u
      if (u.mobile || u.progress || Math.abs(x - center.x) > 550 || Math.abs(z - center.y) > 500)
        continue
      if (!menu && !game.visible(u)) continue
      const y = height(x, z)
      const blue = u.undead||u.faction==='nightelf'
      const color = u.faction==='nightelf'?0x62ffcf:blue ? 0x40ebff : 0xff8025
      if (kind === 'keep') {
        for (const [i, lamp] of this.lamps.entries()) {
          const dx = i ? 17 : -17
          lamp.color.setHex(color)
          lamp.position.set(x + dx, y + 22, z + 49)
          lamp.intensity =
            (810 - 340 * day) *
            (1 + 0.09 * Math.sin(time * 13 + i * 3) + 0.06 * Math.sin(time * 21))
          this.glow.add(x + dx, y + 22, z + 47, 35, color, 0.43)
          for (let j = 0; j < 9; j++) {
            const t = (time * 0.74 + j * 0.323 + i * 0.37) % 1
            this.glow.add(
              x + dx + Math.sin(j * 13 + t * 6) * t * 7,
              y + 21 + t * 23,
              z + 47 + t * 2,
              2.8 - t,
              blue ? 0x72feff : 0xffd85e,
              2.8 * (1 - t),
            )
          }
        }
      } else if (kind === 'mine' || kind === 'tower' || kind === 'altar') {
        const h = kind === 'mine' ? 51 : kind === 'altar' ? 25 : blue ? 74 : 52
        this.glow.add(x, y + h, z + (kind === 'altar' ? 0 : 4), kind === 'altar' ? 56 : 48, color, 0.42)
        if (kind === 'altar') this.glow.add(x, y + 71, z, 36, blue ? 0x62ffd8 : 0xffd154, 0.48)
        for (let i = 0; i < 10; i++) {
          const t = (time * 0.42 + i * 0.1) % 1,
            a = i * 13 + t * 4
          this.glow.add(
            x + Math.cos(a) * (kind === 'altar' ? 8 : 12),
            y + h + (kind === 'altar' ? 32 : 25) * t,
            z + Math.sin(a) * (kind === 'altar' ? 8 : 12),
            3,
            kind === 'altar' && !blue ? 0xffd65c : color,
            1.5 * (1 - t),
          )
        }
      } else if (
        blue &&
        (kind === 'farm' || kind === 'barracks' || kind === 'sanctum' || kind === 'aviary')
      ) {
        for (let i = 0; i < 8; i++) {
          const phase = (time * 0.24 + i * 0.125) % 1
          const a = i * 14 + phase * 3
          this.glow.add(
            x + Math.cos(a) * 24,
            y + 6 + phase * 32,
            z + Math.sin(a) * 22,
            4,
            0x5affe4,
            1.55 * Math.sin(phase * Math.PI),
          )
        }
      } else if (kind === 'barracks' || kind === 'farm' || kind === 'blacksmith' || kind === 'workshop') {
        const farm = kind === 'farm'
        const offX = kind === 'blacksmith' ? 16 : kind === 'workshop' ? -15 : (farm ? 41 : 61) * 0.24
        const offZ = kind === 'blacksmith' ? -4 : kind === 'workshop' ? -10 : -(farm ? 32 : 44) * 0.24
        const topY = kind === 'workshop' ? 58 : kind === 'blacksmith' ? 46 : farm ? 45 : 57
        if (kind === 'blacksmith') this.glow.add(x + 16, y + 12, z + 5, 38, 0xff8c24, 0.52)
        for (let j = 0; j < 14; j++) {
          const t = (time * 0.27 + j / 14 + u.id * 0.46) % 1
          const drift = t * t * 32 + Math.sin(8 * t - time * 1.6) * t * 6
          this.smoke.add(
            x + offX + drift,
            y + topY + t * 54,
            z + offZ + t * 8 + Math.cos(j * 8) * 3 * t,
            14 + 34 * t,
            day > 0.5 ? 0xc5c2b6 : 0x727ca0,
            0.18 * (1 - t),
          )
        }
      } else if (kind === 'sanctum' || kind === 'vault' || kind === 'arcane_tower') {
        const col = kind === 'sanctum' ? 0xdf7cff : kind === 'vault' ? 0xffd24c : 0x52eaff
        const h = kind === 'arcane_tower' ? 66 : 54
        this.glow.add(x, y + h, z, 42, col, 0.44)
      }
    }
    if (!menu)
      for (const z of game.zones) {
        const zy = height(z.x, z.y) + 8
        const f = z.life / z.total
        if (z.kind === 'blizzard') {
          for (let j = 0; j < 14; j++) {
            const p = (time * 1.8 + j * 0.27) % 1
            const a = j * 2.1 + time
            const rr = z.r * (0.2 + 0.7 * ((j * 0.37) % 1))
            this.glow.add(z.x + Math.cos(a) * rr, zy + (1 - p) * 115, z.y + Math.sin(a) * rr, 6, 0x9ce8ff, 1.3 * f)
          }
        } else if (z.kind === 'flame_strike') {
          this.glow.add(z.x, zy + 10, z.y, z.r * 1.3, 0xff7e24, 0.9 * f)
          for (let j = 0; j < 16; j++) {
            const p = (time * 1.4 + j * 0.21) % 1
            const a = j * 2.4 + time * 0.8
            this.glow.add(z.x + Math.cos(a) * z.r * 0.6, zy + p * 68, z.y + Math.sin(a) * z.r * 0.6, 10 - p * 4, 0xffbd38, 1.2 * (1 - p) * f)
          }
        } else if (z.kind === 'cloud') {
          for (let j = 0; j < 10; j++) {
            const a = j * 0.63 + time * 0.4
            this.smoke.add(z.x + Math.cos(a) * z.r * 0.5, zy + 45 + Math.sin(time + j) * 8, z.y + Math.sin(a) * z.r * 0.5, 42, 0xc9d8e0, 0.28 * f)
          }
        } else if (z.kind === 'flare') {
          this.glow.add(z.x, zy + 95, z.y, 44, 0xfff099, 0.95 * f)
        }
      }
    if (!menu)
      for (const e of game.effects) {
        const { kind, x, y: z } = e
        if (e.end || e.label || kind === 'red' || kind === 'point') continue
        const t = 1 - Math.max(0, e.life - T.MathUtils.clamp(time - game.time, 0, dt)) / e.total,
          y = height(x, z) + 4
        const color =
          kind==='moon'?0x66ffde:kind==='ember'?0xff6323:kind === 'frost'
            ? 0x82dbff
            : kind === 'volley' || kind === 'eclipse'
              ? 0xbf76ff
              : kind === 'soul'
                ? 0x62ffd8
                : kind === 'heal'
                  ? 0x5dff99
                  : kind === 'haste'
                    ? 0x829bff
                    : 0xffb431
        const radius = e.radius ?? (kind === 'heal' ? 140 : kind === 'burst' ? 23 : 76)
        if (kind !== 'burst') {
          this.magic.color.setHex(color)
          this.magic.position.set(x, y + 27, z)
          this.magic.intensity = 8900 * (1 - t) ** 2
        }
        this.glow.add(x, y + 9, z, 65 + radius * t, color, 1.6 * (1 - t))
        if(kind==='moon'||kind==='ember'){
          for(let j=0;j<32;j++){
            const phase=(j*.381+t)%1,a=j*2.4+t*2,r=radius*(0.22+0.73*(j%7)/6)
            this.glow.add(x+Math.cos(a)*r,y+(kind==='moon'?1-phase:phase)*65,z+Math.sin(a)*r,6+3*Math.sin(a),j%3?color:0xfff9ca,1.6*(1-t))
          }
        }
        if (kind === 'strike') {
          for (let j = 0; j < 54; j++)
            this.glow.add(x, y + j * 5, z, 16 + j * 0.24, 0xffe680, 1.46 * (1 - t) ** 3)
        }
        if (kind === 'volley') {
          // A staggered fan of descending streaks.
          for (let j = 0; j < 23; j++) {
            const fall = Math.max(0, 1 - t * 2 + j * 0.03)
            const r = Math.sqrt((j + 1) / 23) * radius
            for (let i = 0; i < 5; i++) {
              const h = fall * (115 + i * 10)
              this.glow.add(
                x + Math.sin(j * 2.4) * r - h * 0.32,
                y + h,
                z + Math.cos(j * 2.4) * r,
                5 - i * 0.6,
                color,
                1 - t,
              )
            }
          }
          continue
        }
        for (let j = 0; j < 40; j++) {
          const a = kind === 'frost' ? (j * Math.PI) / 4 : j * 2.4 + (kind === 'eclipse' ? 3 * t : 0),
            r = kind === 'eclipse' ? radius * (1 - t * 0.75) : radius * t * (0.5 + 0.5 * Math.sin(j * 13))
          this.glow.add(
            x + Math.cos(a) * r,
            y + t * (j + 23),
            z + Math.sin(a) * r,
            5 + 4 * Math.sin(j),
            color,
            2 * (1 - t),
          )
        }
      }
    if (quality !== 2)
      this.motes.forEach(({ x, y, z }, i) => {
        if (Math.abs(x - center.x) > 520 || Math.abs(z - center.y) > 420) return
        const f = Math.sin(time * 1.5 + i * 3.8)
        if (f < 0.15) return
        this.glow.add(
          x + 7 * Math.cos(i + time * 0.44),
          y + 5 * Math.sin(time + i),
          z + 6 * f,
          2.8 + (1 - day) * 2,
          day > 0.5 ? 0xffe280 : 0x92fcd7,
          f * f * (1.24 - 0.8 * day),
        )
      })
    this.smoke.flush(pixels)
    this.glow.flush(pixels)
  }
}
