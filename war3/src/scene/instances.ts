import * as T from 'three'

// Clones of one rig share geometry and material for each part. Keep those
// articulated hierarchies for animation and raycasting, and draw each set of
// matching parts together. Hidden cargo and unequipped gear stay out of the batch.
export class UnitInstances {
  private batches = new Map<T.BufferGeometry, T.InstancedMesh>()
  private scene: T.Scene

  constructor(scene: T.Scene) {
    this.scene = scene
  }

  begin() {
    for (const batch of this.batches.values()) batch.count = 0
  }

  private append = (part: T.Object3D) => {
    if (!(part instanceof T.Mesh)) return
    const geometry = part.geometry
    let batch = this.batches.get(geometry)
    if (!batch || batch.count === batch.instanceMatrix.count) {
      const next = new T.InstancedMesh(geometry, part.material, batch ? batch.count * 2 : 8)
      next.instanceMatrix.setUsage(T.DynamicDrawUsage)
      next.count = 0
      next.castShadow = part.castShadow
      next.receiveShadow = part.receiveShadow
      if (batch) {
        next.instanceMatrix.array.set(batch.instanceMatrix.array)
        next.count = batch.count
        this.scene.remove(batch)
        batch.dispose()
      }
      this.scene.add(next)
      this.batches.set(geometry, next)
      batch = next
    }
    batch.setMatrixAt(batch.count++, part.matrixWorld)
  }

  add(model: T.Group) {
    model.updateMatrixWorld()
    model.traverseVisible(this.append)
  }

  finish() {
    for (const batch of this.batches.values()) {
      batch.visible = batch.count > 0
      if (!batch.visible) continue
      batch.instanceMatrix.needsUpdate = true
      // Three caches instance bounds. Refit them after units move, die or spawn.
      batch.computeBoundingSphere()
    }
  }
}
