// Not Delphi: the walk grid of one map for the bots' A* workers (pathPool.ts). One byte per cell in a
// SharedArrayBuffer, so every worker reads the same bytes without a copy:
//   bit 0 (WALK) = a bot path may use the cell: the map lets it pass and it is no gate, fixed cell or closed door;
//   bit 1 (PLAIN) = the map itself lets it pass (a gate cell that one job walks to may then pass).
import type { Walkable } from './path';

export const WALK = 1;
export const PLAIN = 2;

export interface GridSource {
  readonly width: number;
  readonly height: number;
  /** The map's own walk flag (no doors). */
  isGridWalkable(x: number, y: number): boolean;
}

/** The PLAIN bits of a map, built once per map (a plain array: it is copied into each stamp). */
export function buildBase(src: GridSource): Uint8Array {
  const { width: w, height: h } = src;
  const base = new Uint8Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) if (src.isGridWalkable(x, y)) base[y * w + x] = PLAIN | WALK;
  }
  return base;
}

/** A shared grid from the base: gates, fixed cells and doors (keys y * 65536 + x) lose WALK; doors also lose PLAIN. */
export function stamp(
  base: Uint8Array, width: number, gates: Iterable<number>, fixed: Iterable<number>, doors: Iterable<number>,
): SharedArrayBuffer {
  const sab = new SharedArrayBuffer(base.length);
  const cells = new Uint8Array(sab);
  cells.set(base);
  const at = (k: number): number => (k >>> 16) * width + (k & 0xffff);
  const off = (k: number, bits: number): void => {
    const i = at(k);
    if (i >= 0 && i < cells.length) cells[i] &= ~bits;
  };
  for (const k of gates) off(k, WALK);
  for (const k of fixed) off(k, WALK);
  for (const k of doors) off(k, WALK | PLAIN);
  return sab;
}

/** A Walkable over a shared grid; `allowed` (y * 65536 + x, -1 = none) may pass when the map lets it pass. */
export class GridWalkable implements Walkable {
  private readonly cells: Uint8Array;
  private readonly allowedIdx: number;

  constructor(sab: SharedArrayBuffer, readonly width: number, readonly height: number, allowed = -1) {
    this.cells = new Uint8Array(sab);
    this.allowedIdx = allowed < 0 ? -1 : (allowed >>> 16) * width + (allowed & 0xffff);
  }

  isWalkable(x: number, y: number): boolean {
    if (x < 0 || y < 0 || x >= this.width || y >= this.height) return false;
    const i = y * this.width + x;
    const c = this.cells[i];
    return (c & WALK) !== 0 || (i === this.allowedIdx && (c & PLAIN) !== 0);
  }
}
