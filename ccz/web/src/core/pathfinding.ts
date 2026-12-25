import { cellKey, neighbors4, type Grid } from './grid';
import type { Cell } from './types';

export interface WalkContext {
  grid: Grid;
  maxMove: number;
  /** Can the unit step into this tile? (terrain passable, no hostile unit) */
  canEnter: (cell: Cell) => boolean;
  /** Can the unit END its move here? (no unit at all, or own tile behaviour handled by caller) */
  canEnd: (cell: Cell) => boolean;
  /** Movement cost of entering the tile (default: terrain move cost). */
  moveCost: (cell: Cell) => number;
}

export interface Reach {
  cell: Cell;
  cost: number;
  /** Path including the final cell, starting from the unit's tile (exclusive). */
  path: Cell[];
}

class MinHeap<T> {
  private items: Array<{ value: T; priority: number }> = [];

  get size(): number {
    return this.items.length;
  }

  push(value: T, priority: number): void {
    this.items.push({ value, priority });
    let i = this.items.length - 1;
    while (i > 0) {
      const parent = (i - 1) >> 1;
      if (this.items[parent].priority <= this.items[i].priority) break;
      [this.items[parent], this.items[i]] = [this.items[i], this.items[parent]];
      i = parent;
    }
  }

  pop(): T | undefined {
    const top = this.items[0];
    const last = this.items.pop();
    if (!top) return undefined;
    if (this.items.length && last) {
      this.items[0] = last;
      let i = 0;
      for (;;) {
        const left = i * 2 + 1;
        const right = i * 2 + 2;
        let smallest = i;
        if (
          left < this.items.length &&
          this.items[left].priority < this.items[smallest].priority
        ) {
          smallest = left;
        }
        if (
          right < this.items.length &&
          this.items[right].priority < this.items[smallest].priority
        ) {
          smallest = right;
        }
        if (smallest === i) break;
        [this.items[smallest], this.items[i]] = [this.items[i], this.items[smallest]];
        i = smallest;
      }
    }
    return top.value;
  }
}

/**
 * Dijkstra over 4-directional movement (up/down/left/right only — units never cut
 * diagonally). The start tile is included at cost 0 so
 * the UI can render "stay put". Path arrays exclude the start tile.
 */
export function computeReachable(ctx: WalkContext, start: Cell): Map<string, Reach> {
  const best = new Map<string, Reach>();
  const startReach: Reach = { cell: start, cost: 0, path: [] };
  best.set(cellKey(start), startReach);
  const heap = new MinHeap<Reach>();
  heap.push(startReach, 0);

  while (heap.size) {
    const current = heap.pop()!;
    const currentKey = cellKey(current.cell);
    const known = best.get(currentKey);
    if (!known || known.cost < current.cost) continue;

    for (const next of neighbors4(current.cell)) {
      if (!ctx.canEnter(next)) continue;
      const cost = current.cost + ctx.moveCost(next);
      if (cost > ctx.maxMove) continue;
      const key = cellKey(next);
      const existing = best.get(key);
      if (existing && existing.cost <= cost) continue;
      const reach: Reach = {
        cell: next,
        cost,
        path: [...current.path, next],
      };
      // Non-endable tiles may be passed through but not selected; keep them in
      // the map so Dijkstra can route through them.
      best.set(key, reach);
      heap.push(reach, cost);
    }
  }

  // Return only tiles the unit may finish on (plus the start tile).
  const result = new Map<string, Reach>();
  for (const [key, reach] of best) {
    if (key === cellKey(start) || ctx.canEnd(reach.cell)) result.set(key, reach);
  }
  return result;
}

/** Shortest path to a specific goal within the move budget (null if unreachable). */
export function findPath(ctx: WalkContext, start: Cell, goal: Cell): Cell[] | null {
  if (start.x === goal.x && start.y === goal.y) return [];
  const reachable = computeReachable(ctx, start);
  return reachable.get(cellKey(goal))?.path ?? null;
}
