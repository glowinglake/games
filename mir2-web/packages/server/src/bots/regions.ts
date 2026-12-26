// Not Delphi: the walk areas of a map (connected terrain cells, 8 directions; gate cells are walls, as for a walking
// bot). Some maps hold areas that touch only some of their gates: D611 阴森石路 lands a bot from D602 at 33,40 in a
// 272-cell area whose only ways out are the gates back to D602 and D603, so its exit to D612 (59,70) is out of reach;
// 祖玛阁 D5061 is a maze of such rooms. A route by map alone sent bots D602 -> D611 -> D602 for ever (live 2026-12-02:
// 400 bots on D611 33,40, 200 on D602 177,34, the floors behind them empty). GateGraph routes by (map, area).
import type { Cell } from './path';

/** The map terrain a labeling reads (static walk flags: closed doors and monsters do not split areas). */
export interface AreaGrid {
  width: number;
  height: number;
  isGridWalkable(x: number, y: number): boolean;
}

const DX = [0, 1, 1, 1, 0, -1, -1, -1];
const DY = [-1, -1, 0, 1, 1, 1, 0, -1];

/** One map's areas: null = all the map's gate cells are in one area (no labels kept). */
export type MapAreas = Int32Array | null;

/**
 * Labels the areas reached from `points` (gate cells and arrival cells) on `grid`. `gates` (keys y * 65536 + x) are
 * walls for the flood, but a gate cell gets the area of a walkable neighbour. Returns null when every point is in
 * one area (most maps), else the labels (-1 = not reached from any point).
 */
export function labelAreas(grid: AreaGrid, points: readonly Cell[], gates: ReadonlySet<number>): MapAreas {
  const { width, height } = grid;
  const label = new Int32Array(width * height).fill(-1);
  const open = (x: number, y: number): boolean =>
    x >= 0 && y >= 0 && x < width && y < height && !gates.has(y * 65536 + x) && grid.isGridWalkable(x, y);
  let next = 0;
  const stack: number[] = [];
  for (const pt of points) {
    for (const s of startsOf(pt, open)) {
      if (label[s] !== -1) continue;
      const id = next++;
      label[s] = id;
      stack.push(s);
      while (stack.length > 0) {
        const i = stack.pop()!;
        const x = i % width;
        const y = (i - x) / width;
        for (let d = 0; d < 8; d++) {
          const nx = x + DX[d];
          const ny = y + DY[d];
          if (!open(nx, ny)) continue;
          const j = ny * width + nx;
          if (label[j] !== -1) continue;
          label[j] = id;
          stack.push(j);
        }
      }
    }
  }
  const ids = new Set<number>();
  for (const pt of points) {
    const a = areaIn(label, width, height, pt.x, pt.y);
    if (a >= 0) ids.add(a);
  }
  return ids.size > 1 ? label : null;

  function startsOf(pt: Cell, ok: (x: number, y: number) => boolean): number[] {
    if (ok(pt.x, pt.y)) return [pt.y * width + pt.x];
    const out: number[] = [];
    for (let d = 0; d < 8; d++) if (ok(pt.x + DX[d], pt.y + DY[d])) out.push((pt.y + DY[d]) * width + pt.x + DX[d]);
    return out;
  }
}

/** The area of (x, y), or of its first labeled neighbour (a gate cell, an NPC's cell); -1 = none. */
export function areaIn(label: Int32Array, width: number, height: number, x: number, y: number): number {
  if (x >= 0 && y >= 0 && x < width && y < height && label[y * width + x] !== -1) return label[y * width + x];
  for (let d = 0; d < 8; d++) {
    const nx = x + DX[d];
    const ny = y + DY[d];
    if (nx >= 0 && ny >= 0 && nx < width && ny < height && label[ny * width + nx] !== -1) return label[ny * width + nx];
  }
  return -1;
}

/**
 * Not Delphi (bot panel density): the walkable cells reached from `points` (8 directions, static walk flags; gate
 * cells are walls and not counted). No point, or none on a walkable cell or next to one: every walkable cell.
 */
export function reachableCells(grid: AreaGrid, points: readonly Cell[], gates: ReadonlySet<number>): number {
  const { width, height } = grid;
  const open = (x: number, y: number): boolean =>
    x >= 0 && y >= 0 && x < width && y < height && !gates.has(y * 65536 + x) && grid.isGridWalkable(x, y);
  const seen = new Uint8Array(width * height);
  const stack: number[] = [];
  let count = 0;
  const push = (x: number, y: number): void => {
    const i = y * width + x;
    if (seen[i] || !open(x, y)) return;
    seen[i] = 1;
    count++;
    stack.push(i);
  };
  for (const pt of points) {
    push(pt.x, pt.y);
    for (let d = 0; d < 8; d++) push(pt.x + DX[d], pt.y + DY[d]);
  }
  if (count === 0) {
    for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) if (open(x, y)) count++;
    return count;
  }
  while (stack.length > 0) {
    const i = stack.pop()!;
    const x = i % width;
    const y = (i - x) / width;
    for (let d = 0; d < 8; d++) push(x + DX[d], y + DY[d]);
  }
  return count;
}
