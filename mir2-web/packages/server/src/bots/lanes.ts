// Not Delphi: lanes for the cached long paths. All bots that join a cached path walked the same cells in one file and
// jammed at doors. Each bot gets a lane (-2..+2); its copy of the path is shifted sideways by that many cells.
import type { Cell } from './path';

/** The lane of a bot: stable, from its name (-2..+2). */
export function laneOf(name: string): number {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) | 0;
  return (Math.abs(h) % 5) - 2;
}

const LANE_TAIL = 4;
const GATE_CLEAR = 3;

/** Smallest Chebyshev distance (0..max) from (x, y) to a gate cell, or max + 1 when none is that near. */
function gateDist(gates: ReadonlySet<number>, x: number, y: number, max: number): number {
  if (gates.size === 0) return max + 1;
  for (let r = 0; r <= max; r++) {
    for (let dy = -r; dy <= r; dy++) {
      const edge = dy === -r || dy === r;
      for (let dx = -r; dx <= r; dx += edge ? 1 : 2 * r || 1) {
        if (gates.has((y + dy) * 65536 + x + dx)) return r;
      }
    }
  }
  return max + 1;
}

/**
 * The path shifted sideways by `lane` cells (perpendicular to the walking direction at each cell). The result is still a
 * connected 8-direction path from `from`: a shifted cell is used only if it is walkable, no gate and not fixed, and
 * one step from the previous cell; the shift grows and shrinks one cell per step (also near gates: no shift within 3
 * cells of a gate, and the last 4 cells stay as they are). Where no shifted cell fits, the path is returned unchanged.
 */
export function shiftLane(
  path: readonly Cell[],
  lane: number,
  from: Cell,
  walkable: (x: number, y: number) => boolean,
  gates: ReadonlySet<number>,
  fixed: ReadonlySet<number>,
): Cell[] {
  const n = path.length;
  if (lane === 0 || n <= LANE_TAIL + 1) return path as Cell[];
  const sign = lane < 0 ? -1 : 1;
  const out: Cell[] = [];
  let prev = from;
  for (let i = 0; i < n; i++) {
    const c = path[i];
    let cap = Math.min(Math.abs(lane), i + 1, n - LANE_TAIL - i);
    if (cap > 0) cap = Math.min(cap, gateDist(gates, c.x, c.y, GATE_CLEAR + cap) - GATE_CLEAR);
    let chosen: Cell | null = null;
    if (cap > 0) {
      const nx = path[i + 1] ?? c;
      const dx = Math.sign(nx.x - c.x);
      const dy = Math.sign(nx.y - c.y);
      for (let k = cap; k >= 1; k--) {
        const x = c.x - dy * sign * k;
        const y = c.y + dx * sign * k;
        const key = y * 65536 + x;
        if (!walkable(x, y) || gates.has(key) || fixed.has(key)) continue;
        if (Math.max(Math.abs(x - prev.x), Math.abs(y - prev.y)) > 1) continue;
        chosen = { x, y };
        break;
      }
    }
    if (!chosen) {
      // Unshifted: only when it joins the previous cell, else give up the lane for this path.
      if (Math.max(Math.abs(c.x - prev.x), Math.abs(c.y - prev.y)) > 1) return path as Cell[];
      chosen = c;
    }
    if (chosen.x === prev.x && chosen.y === prev.y) continue;
    out.push(chosen);
    prev = chosen;
  }
  return out;
}
