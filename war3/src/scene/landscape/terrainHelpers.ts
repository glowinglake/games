import * as T from 'three'
import { clamp } from '../../navigation.ts'
import { fbm2, hash2 } from '../mesh.ts'
import { smoothstep } from './elevation.ts'

const { abs } = Math

// Fast bilinear sample from a 512×512 ImageData array with wrap.
export function sampleTile(
  data: Uint8ClampedArray,
  u: number,
  v: number,
): [number, number, number] {
  const px = u & 511
  const py = v & 511
  const i = ((py << 9) + px) * 4
  return [data[i], data[i + 1], data[i + 2]]
}

// Cobblestone flagstone pattern for medieval courtyard & bridge approaches.
export function cobbleAt(x: number, z: number): [number, number] {
  const sx = x * 0.24
  const sz = z * 0.24
  const row = Math.floor(sz)
  const off = (row & 1) * 0.5
  const fx = sx + off - Math.floor(sx + off)
  const fz = sz - row
  const cellId = hash2(Math.floor(sx + off), row, 307)
  const dx = abs(fx - 0.5) * 2
  const dz = abs(fz - 0.5) * 2
  const rounded = Math.pow(dx, 4) + Math.pow(dz, 4)
  const stoneMask = 1 - smoothstep(0.68, 0.98, rounded)
  return [stoneMask, 0.8 + cellId * 0.34]
}

export function makeNormalFromMicroH(
  microH: Float32Array,
  rw: number,
  rh: number,
  strength = 3.2,
): HTMLCanvasElement {
  const norm = document.createElement('canvas')
  norm.width = rw
  norm.height = rh
  const nctx = norm.getContext('2d')!
  const nImg = nctx.createImageData(rw, rh)
  const nOut = nImg.data
  for (let y = 0; y < rh; y++) {
    const ym = y > 0 ? y - 1 : 0
    const yp = y < rh - 1 ? y + 1 : rh - 1
    for (let x = 0; x < rw; x++) {
      const xm = x > 0 ? x - 1 : 0
      const xp = x < rw - 1 ? x + 1 : rw - 1
      const dx = (microH[y * rw + xp] - microH[y * rw + xm]) * strength
      const dz = (microH[yp * rw + x] - microH[ym * rw + x]) * strength
      const inv = 1 / Math.hypot(dx, dz, 1)
      const i = (y * rw + x) * 4
      nOut[i] = clamp((-dx * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 1] = clamp((-dz * inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 2] = clamp((inv * 0.5 + 0.5) * 255, 0, 255)
      nOut[i + 3] = 255
    }
  }
  nctx.putImageData(nImg, 0, 0)
  return norm
}

export function buildNoiseGrid(nw: number, nh: number, seedOff = 0) {
  const nMacro = new Float32Array(nw * nh)
  const nDetail = new Float32Array(nw * nh)
  const nMoisture = new Float32Array(nw * nh)
  for (let j = 0; j < nh; j++) {
    for (let i = 0; i < nw; i++) {
      const idx = j * nw + i
      nMacro[idx] = fbm2(i * 0.045, j * 0.045, 4, 17 + seedOff)
      nDetail[idx] = fbm2(i * 0.14, j * 0.14, 3, 53 + seedOff)
      nMoisture[idx] = fbm2(i * 0.075, j * 0.075, 3, 97 + seedOff)
    }
  }
  const bilerp = (arr: Float32Array, u: number, v: number) => {
    const fx = clamp(u * (nw - 1), 0, nw - 1.001)
    const fy = clamp(v * (nh - 1), 0, nh - 1.001)
    const xi = fx | 0,
      yi = fy | 0
    const tx = fx - xi,
      ty = fy - yi
    const i0 = yi * nw + xi
    const a = arr[i0],
      b = arr[i0 + 1],
      c = arr[i0 + nw],
      d = arr[i0 + nw + 1]
    return a + (b - a) * tx + (c - a) * ty + (a - b - c + d) * tx * ty
  }
  return { nMacro, nDetail, nMoisture, bilerp }
}

export function makeTerrainMaterial(
  albedo: HTMLCanvasElement,
  norm: HTMLCanvasElement,
  rough: HTMLCanvasElement,
  ownTexs: Set<T.Texture>,
  ownMats: Set<T.Material>,
) {
  const tex = new T.CanvasTexture(albedo)
  tex.colorSpace = T.SRGBColorSpace
  tex.anisotropy = 8
  const normalMap = new T.CanvasTexture(norm)
  normalMap.colorSpace = T.NoColorSpace
  normalMap.anisotropy = 4
  const roughnessMap = new T.CanvasTexture(rough)
  roughnessMap.colorSpace = T.NoColorSpace
  ownTexs.add(tex)
  ownTexs.add(normalMap)
  ownTexs.add(roughnessMap)

  const landMat = new T.MeshStandardMaterial({
    map: tex,
    normalMap,
    normalScale: new T.Vector2(1.15, 1.15),
    roughnessMap,
    roughness: 1.0,
    metalness: 0.0,
  })
  // Vision chains onto this onBeforeCompile hook rather than replacing it.
  landMat.onBeforeCompile = (shader) => {
    shader.vertexShader =
      'varying vec3 vTerrainWorld;\n' +
      shader.vertexShader.replace(
        '#include <begin_vertex>',
        '#include <begin_vertex>\nvTerrainWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;',
      )
    shader.fragmentShader =
      'varying vec3 vTerrainWorld;\n' +
      shader.fragmentShader.replace(
        '#include <color_fragment>',
        `#include <color_fragment>
        float micro = sin(vTerrainWorld.x * 1.9 + sin(vTerrainWorld.z * 2.1)) *
                      cos(vTerrainWorld.z * 1.7 + sin(vTerrainWorld.x * 1.6));
        diffuseColor.rgb *= (0.97 + 0.045 * micro);`,
      )
  }
  ownMats.add(landMat)
  return landMat
}
