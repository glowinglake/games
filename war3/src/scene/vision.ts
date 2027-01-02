import { unitsById } from '../factions/roster.ts'
import * as T from 'three'
import { MAPS, type MapSpec } from '../maps.ts'
import type { Game } from '../game.ts'

// Full brightness within allied sight, a dim memory of explored ground elsewhere.
export class Vision {
  field = document.createElement('canvas')
  memory = document.createElement('canvas')
  texture = new T.CanvasTexture(this.field)
  previous?: Game
  last = -1
  menu = true
  private lastSig = ''
  private map: MapSpec
  constructor(land: T.Mesh, map: MapSpec = MAPS.valley) {
    this.map = map
    this.resize(map)
    this.attachMaterial(land)
  }
  private resize(map: MapSpec) {
    this.memory.width = this.field.width = Math.max(1, Math.round(map.w / 4))
    this.memory.height = this.field.height = Math.max(1, Math.round(map.h / 4))
  }
  private attachMaterial(land: T.Mesh) {
    const mat = land.material as T.MeshStandardMaterial
    const prevCompile = mat.onBeforeCompile
    const tex = this.texture
    mat.onBeforeCompile = (shader, renderer) => {
      prevCompile.call(mat, shader, renderer)
      shader.uniforms.visionMap = { value: tex }
      shader.fragmentShader =
        'uniform sampler2D visionMap;\n' +
        shader.fragmentShader.replace(
          '#include <opaque_fragment>',
          `
        vec3 terrainMask = texture2D(visionMap, vMapUv).rgb;
        float sight = terrainMask.r;
        float ash = max(0., sight-terrainMask.g);
        float luma = dot(outgoingLight, vec3(.27,.61,.12));
        outgoingLight = mix(outgoingLight, luma*vec3(.53,.38,.74), ash*.92);
        outgoingLight *= mix(vec3(.11,.145,.245),vec3(1.),sight);
        #include <opaque_fragment>`,
        )
    }
    mat.customProgramCacheKey = () => `terrain-vision-detail-${this.map.id}`
  }
  setMap(map: MapSpec, land: T.Mesh) {
    this.map = map
    this.texture.dispose()
    this.resize(map)
    this.texture = new T.CanvasTexture(this.field)
    this.previous = undefined
    this.last = -1
    this.lastSig = ''
    this.attachMaterial(land)
  }
  update(game: Game, menu: boolean) {
    const sameGame = game === this.previous
    const sameMenu = menu === this.menu
    if (sameGame && sameMenu && (menu || game.tick - this.last < 3)) return
    let sig = menu ? `M:${this.map.id}` : `G:${this.map.id}`
    if (!menu) {
      for (const u of game.units) {
        if (u.team === 0) sig += `|u${u.id}:${u.x | 0},${u.y | 0},${game.sight(u) | 0}`
      }
      for (const z of game.zones) {
        if (z.kind === 'flare' && z.team === 0) sig += `|z${z.x | 0},${z.y | 0},${z.r | 0}`
      }
    }
    for (const u of game.units) {
      const sanctuary = !u.progress ? unitsById[u.unitId].sanctuary : 0
      if (sanctuary) sig += `|s${u.id}:${u.x | 0},${u.y | 0},${sanctuary | 0}`
    }
    if (sameGame && sameMenu && sig === this.lastSig) {
      this.last = game.tick
      return
    }
    this.lastSig = sig
    const fw = this.field.width,
      fh = this.field.height
    const c = this.field.getContext('2d')!,
      m = this.memory.getContext('2d')!
    if (!sameGame) {
      m.fillStyle = '#171717'
      m.fillRect(0, 0, fw, fh)
    }
    this.previous = game
    this.last = game.tick
    this.menu = menu
    if (menu) {
      c.fillStyle = 'white'
      c.fillRect(0, 0, fw, fh)
    } else {
      const discs = (ctx: CanvasRenderingContext2D, color: string) => {
        for (const u of game.units)
          if (u.team === 0) {
            const x = u.x / 4,
              y = u.y / 4,
              r = game.sight(u) / 4
            const g = ctx.createRadialGradient(x, y, r * 0.76, x, y, r * 1.09)
            g.addColorStop(0, color)
            g.addColorStop(1, color + '00')
            ctx.fillStyle = g
            ctx.fillRect(x - r * 1.1, y - r * 1.1, r * 2.2, r * 2.2)
          }
        for (const z of game.zones) {
          if (z.kind !== 'flare' || z.team !== 0) continue
          const x = z.x / 4,
            y = z.y / 4,
            r = z.r / 4
          const g = ctx.createRadialGradient(x, y, r * 0.72, x, y, r * 1.05)
          g.addColorStop(0, color)
          g.addColorStop(1, color + '00')
          ctx.fillStyle = g
          ctx.fillRect(x - r * 1.1, y - r * 1.1, r * 2.2, r * 2.2)
        }
      }
      discs(m, '#777777')
      c.drawImage(this.memory, 0, 0)
      discs(c, '#ffffff')
    }
    // Green stores the ritual soil tint independently of red visibility.
    c.globalCompositeOperation = 'multiply'
    for (const u of game.units) {
      if (u.progress || !unitsById[u.unitId].sanctuary) continue
      const x = u.x / 4,
        y = u.y / 4,
        r = unitsById[u.unitId].sanctuary / 4
      const g = c.createRadialGradient(x, y, r * 0.35, x, y, r)
      g.addColorStop(0, '#ff00ff')
      g.addColorStop(0.64, '#ff50ff')
      g.addColorStop(1, '#ffffff')
      c.fillStyle = g
      c.fillRect(x - r, y - r, r * 2, r * 2)
    }
    c.globalCompositeOperation = 'source-over'
    this.texture.needsUpdate = true
  }
}
