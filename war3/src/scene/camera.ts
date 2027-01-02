import * as T from 'three'
import type { View } from '../view.ts'
import { height } from './landscape.ts'
import { type Point, clamp } from '../navigation.ts'
export const vec = (p: Point, h = 0) => new T.Vector3(p.x, height(p.x, p.y) + h, p.y)

const sunOffset = new T.Vector3(-575, 680, -385)
const lightAxes = new T.Quaternion().setFromRotationMatrix(
  new T.Matrix4().lookAt(sunOffset, new T.Vector3(), new T.Vector3(0, 1, 0)),
)
const toLight = lightAxes.clone().invert()

export function pan(view: View, dx: number, dy: number) {
  const s = Math.sin(view.angle),
    c = Math.cos(view.angle)
  view.center.x += c * dx + s * dy
  view.center.y += c * dy - s * dx
}
export function project(view: View, p: Point, h = 0) {
  const v = vec(p, h).project(view.camera)
  return { x: (v.x + 1) * innerWidth * 0.5, y: (1 - v.y) * innerHeight * 0.5 }
}
export function world(view: View, x: number, y: number) {
  view.ray.setFromCamera(new T.Vector2((x / innerWidth) * 2 - 1, 1 - (y / innerHeight) * 2), view.camera)
  const { origin, direction } = view.ray.ray
  const v = new T.Vector3()
  let h = 0
  for (let i = 0; i < 4; i++) {
    view.ray.ray.at((h - origin.y) / Math.min(-0.05, direction.y), v)
    h = height(v.x, v.z)
  }
  return { x: v.x, y: v.z }
}

export function setupCamera(view: View, time: number) {
  const w = innerWidth,
    h = innerHeight
  const pixelRatio = Math.min(devicePixelRatio, [1.35, 0.77, 1, 1.5, 2][view.quality])
  const worldRatio = Math.min(pixelRatio, view.frameBudget.limit)
  if (
    view.renderer.getPixelRatio() !== worldRatio ||
    view.canvas.width !== Math.floor(w * worldRatio) ||
    view.canvas.height !== Math.floor(h * worldRatio)
  )
    view.renderer.setDrawingBufferSize(w, h, worldRatio)
  if (
    view.overlay.width !== Math.round(w * pixelRatio) ||
    view.overlay.height !== Math.round(h * pixelRatio)
  ) {
    view.overlay.width = Math.round(w * pixelRatio)
    view.overlay.height = Math.round(h * pixelRatio)
    view.ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0)
  }
  const phase = time % 38
  const east = phase > 19
  const zoom = view.menu ? 1.18 + 0.1 * Math.cos(time * 0.28) : view.zoom
  const pitch = view.menu ? 0.71 + Math.sin(time * 0.17) * 0.08 : clamp(0.95 - (zoom - 1) * 0.41, 0.54, 1.15)
  view.angle = view.menu ? 0.28 * Math.cos(time * 0.22) - 0.48 : view.yaw
  if (view.menu) {
    const focus = east ? view.map.rivalBase : view.map.playerBase
    const yOff = view.map.id === 'valley' ? (east ? 18 : 11) : 0
    view.center = {
      x: focus.x - Math.cos(view.angle) * 77 + Math.sin(time * 0.27) * 26,
      y: focus.y + yOff + Math.sin(view.angle) * 77,
    }
  } else {
    const padX = view.map.id === 'valley' ? 175 : 240
    const padTop = view.map.id === 'valley' ? 205 : 245
    const padBot = view.map.id === 'valley' ? 192 : 245
    view.center.x = clamp(view.center.x, padX, view.map.w - padX)
    view.center.y = clamp(view.center.y, padTop, view.map.h - padBot)
  }
  const radius = Math.max(638, (955 * h) / w) / zoom
  view.scale = h / (2 * Math.tan((view.camera.fov * Math.PI) / 360) * radius)
  const target = new T.Vector3(view.center.x, view.menu ? 23 : 2, view.center.y)
  view.camera.aspect = w / h
  view.camera.position
    .copy(target)
    .add(
      new T.Vector3(
        Math.sin(view.angle) * Math.cos(pitch) * radius,
        Math.sin(pitch) * radius,
        Math.cos(view.angle) * Math.cos(pitch) * radius,
      ),
    )
  view.camera.lookAt(target)
  view.camera.updateProjectionMatrix()
  view.camera.updateMatrixWorld()
  // Keep shadow texels fixed against the ground as the camera scrolls.
  const texel = (view.sun.shadow.camera.right - view.sun.shadow.camera.left) / view.sun.shadow.mapSize.x
  const snapped = view.sun.target.position.copy(target).applyQuaternion(toLight)
  snapped.x = Math.round(snapped.x / texel) * texel
  snapped.y = Math.round(snapped.y / texel) * texel
  snapped.applyQuaternion(lightAxes)
  view.sun.position.copy(snapped).add(sunOffset)
  view.sun.castShadow = view.quality !== 1
}
