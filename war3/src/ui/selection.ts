import type { Game, Entity } from '../game.ts'

export const groupKeys = '1234567890'
export const selectionLimit = 12
export const subgroup = (u: Entity) => (u.kind === 'hero' ? u.id : u.kind)
export const compatible = (a: Entity, b: Entity) => (a.mobile && b.mobile) || a.kind === b.kind

export function sortSelection(game: Game, ids: number[]) {
  const heroes: number[] = []
  const others = new Map<string, number[]>()
  let first: Entity | undefined
  for (const id of new Set(ids)) {
    const unit = game.find(id)
    if (!unit || unit.team !== 0 || (first && !compatible(first, unit))) continue
    first ??= unit
    if (unit.kind === 'hero') heroes.push(id)
    else {
      const group = others.get(unit.kind)
      if (group) group.push(id)
      else others.set(unit.kind, [id])
    }
  }
  return heroes.concat(...others.values()).slice(0, selectionLimit)
}

// Reserve places for the existing members before sorting heroes to the front.
export function addMembers(game: Game, current: number[], additions: number[]) {
  const members = sortSelection(game, current)
  const first = game.find(members[0])
  const more = sortSelection(game, additions).filter((id) => !members.includes(id))
  if (first && more.length && !compatible(first, game.find(more[0])!)) return { members, error: 'type' }
  const room = selectionLimit - members.length
  return {
    members: sortSelection(game, members.concat(more.slice(0, room))),
    error: more.length > room ? 'full' : '',
  }
}

export function restoreGroups(game: Game, data: unknown) {
  const groups: Record<string, number[]> = {}
  if (!data || typeof data !== 'object') return groups
  for (const key of groupKeys) {
    const ids = (data as Record<string, unknown>)[key]
    if (!Array.isArray(ids)) continue
    const members = sortSelection(game, ids.slice(0, selectionLimit))
    if (members.length) groups[key] = members
  }
  return groups
}

export function nextSubgroup(game: Game, ids: number[], reverse = false) {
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
  if (order.length > 1) {
    if (reverse) order.unshift(order.pop()!)
    else order.push(order.shift()!)
  }
  return order.flat()
}
