import * as T from 'three'
import { MAPS, type MapBridge, type MapSpec } from '../../maps.ts'
import { clamp, river } from '../../navigation.ts'

const { sin, cos, abs, max, min, hypot } = Math

let activeMap: MapSpec = MAPS.valley

export function setActiveMap(map: MapSpec) {
  activeMap = map
}

export function bank(x: number, z: number) {
  const [a, b] = river(z)
  return max(a - x, x - b)
}

export function border(x: number, z: number) {
  return max(0, 83 - x, x - 1455, 165 - z, z - 845)
}

export function ground(x: number, z: number) {
  // Let the channel continue through the edge hills.
  const hills = border(x, z) * clamp((bank(x, z) + 3) / 46, 0, 1)
  const base =
    2.2 * sin(x * 0.024) * cos(z * 0.019) +
    1.4 * sin((z + x) * 0.026) +
    0.8 * cos(x * 0.051 - z * 0.037)
  return base + min(86, hills * (0.59 + 0.16 * sin(x * 0.041) + 0.13 * cos(z * 0.053)))
}

export function height(x: number, z: number) {
  if (activeMap.id !== 'valley') return activeMap.elevation({ x, y: z })
  const d = bank(x, z)
  if (d < 10 && min(abs(z - 277), abs(z - 697)) < 24) return 5 + max(0, min(1, -d / 75)) * 4
  return ground(x, z) + clamp(d - 2, -26, 0)
}

export function slopeAt(x: number, z: number) {
  const e = 3.5
  const hx = (height(x + e, z) - height(x - e, z)) / (2 * e)
  const hz = (height(x, z + e) - height(x, z - e)) / (2 * e)
  return hypot(hx, hz)
}

export const smoothstep = (e0: number, e1: number, x: number) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1)
  return t * t * (3 - 2 * t)
}

export function distToSeg(px: number, pz: number, a: { x: number; y: number }, b: { x: number; y: number }) {
  const dx = b.x - a.x
  const dz = b.y - a.y
  const len2 = dx * dx + dz * dz
  if (len2 === 0) return hypot(px - a.x, pz - a.y)
  const t = clamp(((px - a.x) * dx + (pz - a.y) * dz) / len2, 0, 1)
  return hypot(px - (a.x + dx * t), pz - (a.y + dz * t))
}

export function minRoadDist(x: number, z: number, roads: MapSpec['roads']) {
  let best = 1e9
  for (let i = 0; i < roads.length; i++) {
    const d = distToSeg(x, z, roads[i].from, roads[i].to)
    if (d < best) best = d
  }
  return best
}

export function minDistPt(x: number, z: number, pts: { x: number; y: number }[]) {
  let best = 1e9
  for (let i = 0; i < pts.length; i++) {
    const d = hypot(x - pts[i].x, z - pts[i].y)
    if (d < best) best = d
  }
  return best
}

export function bridgeEdgeDist(x: number, z: number, b: MapBridge) {
  const hl = b.length * 0.5
  const hw = b.width * 0.5
  const dx = b.orientation === 'h' ? abs(x - b.cx) - hl : abs(x - b.cx) - hw
  const dz = b.orientation === 'h' ? abs(z - b.cy) - hw : abs(z - b.cy) - hl
  return max(dx, dz)
}

export function terrainBedHeight(map: MapSpec, x: number, z: number): number {
  const p = { x, y: z }
  const w = map.waterDepth(p)
  if (map.isBridge(p) && w > -6) {
    // Sink the terrain bed cleanly under 3D bridges so water flows underneath.
    return -clamp(max(w, 6) * 0.45 + 4, 8, 24)
  }
  let y = map.elevation(p)
  if (w > -5) {
    // Ensure shallow wet shoreline dips smoothly below the water plane at y = -1.1.
    y -= 2.4 * smoothstep(-5, 6, w)
  }
  return y
}

export function trackMesh(
  scene: T.Scene,
  obj: T.Object3D,
  added: T.Object3D[],
  ownGeos: Set<T.BufferGeometry>,
) {
  scene.add(obj)
  added.push(obj)
  obj.traverse((child) => {
    const mesh = child as T.Mesh
    if (mesh.geometry) ownGeos.add(mesh.geometry)
  })
}
