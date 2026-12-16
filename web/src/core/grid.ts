import type { Cell, StageDef, TerrainDef } from './types';

/** Parsed battle map. */
export interface Grid {
  cols: number;
  rows: number;
  /** cells[y][x] */
  cells: TerrainDef[][];
}

export function buildGrid(
  stage: Pick<StageDef, 'map' | 'legend'>,
  terrainByChar: Record<string, TerrainDef>,
): Grid {
  const rows = stage.map.length;
  const cols = Math.max(...stage.map.map((row) => row.length));
  const cells: TerrainDef[][] = [];
  for (let y = 0; y < rows; y++) {
    const row: TerrainDef[] = [];
    for (let x = 0; x < cols; x++) {
      const ch = stage.map[y][x] ?? '.';
      const terrainId = stage.legend[ch] ?? ch;
      const terrain = terrainByChar[ch] ?? terrainByChar[terrainId];
      if (!terrain) throw new Error(`Unknown terrain char "${ch}" (id "${terrainId}")`);
      row.push(terrain);
    }
    cells.push(row);
  }
  return { cols, rows, cells };
}

export function inBounds(grid: Grid, cell: Cell): boolean {
  return cell.x >= 0 && cell.y >= 0 && cell.x < grid.cols && cell.y < grid.rows;
}

export function cellKey(cell: Cell): string {
  return `${cell.x},${cell.y}`;
}

export function parseCellKey(key: string): Cell {
  const [x, y] = key.split(',').map(Number);
  return { x, y };
}

export function cellEquals(a: Cell, b: Cell): boolean {
  return a.x === b.x && a.y === b.y;
}

/** Chebyshev distance — the game is 8-direction adjacent. */
export function chebyshev(a: Cell, b: Cell): number {
  return Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y));
}

export function manhattan(a: Cell, b: Cell): number {
  return Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
}

export function neighbors4(cell: Cell): Cell[] {
  return [
    { x: cell.x + 1, y: cell.y },
    { x: cell.x - 1, y: cell.y },
    { x: cell.x, y: cell.y + 1 },
    { x: cell.x, y: cell.y - 1 },
  ];
}

export function neighbors8(cell: Cell): Cell[] {
  const result: Cell[] = [];
  for (let dy = -1; dy <= 1; dy++) {
    for (let dx = -1; dx <= 1; dx++) {
      if (dx === 0 && dy === 0) continue;
      result.push({ x: cell.x + dx, y: cell.y + dy });
    }
  }
  return result;
}

/** Tiles within a Chebyshev ring [minR, maxR] from center. */
export function ring(grid: Grid, center: Cell, minR: number, maxR: number): Cell[] {
  const result: Cell[] = [];
  for (let y = center.y - maxR; y <= center.y + maxR; y++) {
    for (let x = center.x - maxR; x <= center.x + maxR; x++) {
      const cell = { x, y };
      if (!inBounds(grid, cell)) continue;
      const d = chebyshev(center, cell);
      if (d >= minR && d <= maxR) result.push(cell);
    }
  }
  return result;
}

/** Bresenham line from a to b (excluding a, including b), for piercing attacks. */
export function lineBetween(a: Cell, b: Cell): Cell[] {
  const cells: Cell[] = [];
  let x = a.x;
  let y = a.y;
  const dx = Math.abs(b.x - a.x);
  const dy = Math.abs(b.y - a.y);
  const sx = a.x < b.x ? 1 : -1;
  const sy = a.y < b.y ? 1 : -1;
  let err = dx - dy;
  while (x !== b.x || y !== b.y) {
    const e2 = 2 * err;
    if (e2 > -dy) {
      err -= dy;
      x += sx;
    }
    if (e2 < dx) {
      err += dx;
      y += sy;
    }
    cells.push({ x, y });
  }
  return cells;
}

/**
 * Cells in attack range, honoring the original rule that a 4-direction unit can
 * only strike orthogonally adjacent tiles (direction matters only at range 1).
 */
export function attackRangeCells(
  grid: Grid,
  origin: Cell,
  minRange: number,
  maxRange: number,
  directions: 4 | 8,
): Cell[] {
  const result: Cell[] = [];
  for (let y = origin.y - maxRange; y <= origin.y + maxRange; y++) {
    for (let x = origin.x - maxRange; x <= origin.x + maxRange; x++) {
      const cell = { x, y };
      if (!inBounds(grid, cell)) continue;
      const d = chebyshev(origin, cell);
      if (d < minRange || d > maxRange) continue;
      if (d === 1 && directions === 4 && x !== origin.x && y !== origin.y) continue;
      result.push(cell);
    }
  }
  return result;
}
