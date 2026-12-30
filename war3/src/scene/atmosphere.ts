import * as T from 'three'
import { height } from './landscape.ts'
import { rng } from './mesh.ts'
import { W, H, type Point } from '../navigation.ts'
import type { Game } from '../game.ts'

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
      const y = height(x, z)
      const blue = u.team === 1
      const color = blue ? 0x40ebff : 0xff8025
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
        if (kind === 'altar') this.glow.add(x, y + 71, z, 36, 0xffd154, 0.48)
        for (let i = 0; i < 10; i++) {
          const t = (time * 0.42 + i * 0.1) % 1,
            a = i * 13 + t * 4
          this.glow.add(
            x + Math.cos(a) * (kind === 'altar' ? 8 : 12),
            y + h + (kind === 'altar' ? 32 : 25) * t,
            z + Math.sin(a) * (kind === 'altar' ? 8 : 12),
            3,
            kind === 'altar' ? 0xffd65c : color,
            1.5 * (1 - t),
          )
        }
      } else if (kind === 'barracks' || kind === 'farm') {
        const farm = kind === 'farm'
        for (let j = 0; j < 17; j++) {
          const t = (time * 0.27 + j / 17 + u.id * 0.46) % 1
          const drift = t * t * 32 + Math.sin(8 * t - time * 1.6) * t * 6
          this.smoke.add(
            x + (farm ? 41 : 61) * 0.24 + drift,
            y + (farm ? 45 : 57) + t * 56,
            z - (farm ? 32 : 44) * 0.24 + t * 8 + Math.cos(j * 8) * 3 * t,
            14 + 37 * t,
            day > 0.5 ? 0xc5c2b6 : 0x727ca0,
            0.19 * (1 - t),
          )
        }
      }
    }
    if (!menu)
      for (const e of game.effects) {
        const { kind, x, y: z } = e
        if (e.end || e.label || kind === 'red' || kind === 'point') continue
        const t = 1 - e.life / e.total,
          y = height(x, z) + 4
        const color = kind === 'heal' ? 0x5dff99 : kind === 'haste' ? 0x829bff : 0xffb431
        const radius = kind === 'heal' ? 140 : kind === 'burst' ? 23 : 76
        if (kind !== 'burst') {
          this.magic.color.setHex(color)
          this.magic.position.set(x, y + 27, z)
          this.magic.intensity = 8900 * (1 - t) ** 2
        }
        this.glow.add(x, y + 9, z, 65 + radius * t, color, 1.6 * (1 - t))
        if (kind === 'strike') {
          for (let j = 0; j < 54; j++)
            this.glow.add(x, y + j * 5, z, 16 + j * 0.24, 0xffe680, 1.46 * (1 - t) ** 3)
        }
        for (let j = 0; j < 40; j++) {
          const a = j * 2.4,
            r = radius * t * (0.5 + 0.5 * Math.sin(j * 13))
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
