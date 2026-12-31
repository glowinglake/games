import type { Game, Entity } from '../game.ts'

export function sortSelection(game: Game, ids: number[]) {
  const heroes: number[] = [],
    others: number[] = []
  for (const id of new Set(ids)) {
    const unit = game.find(id)
    if (!unit) continue
    if (unit.kind === 'hero') heroes.push(id)
    else others.push(id)
  }
  return [...heroes, ...others].slice(0, 12)
}

export const subgroup = (u: Entity) => (u.kind === 'hero' ? u.id : u.kind)

export function nextSubgroup(game: Game, ids: number[]) {
  const groups = new Map<string | number, number[]>()
  for (const id of ids) {
    const unit = game.find(id)
    if (!unit) continue
    const key = subgroup(unit)
    const group = groups.get(key)
    if (group) group.push(id)
    else groups.set(key, [id])
  }
  const order = [...groups.values()]
  if (order.length > 1) order.push(order.shift()!)
  return order.flat()
}
