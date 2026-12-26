// Walk and run rules shared by the client (prediction) and the server (authority).
// Server: Envir.pas:392-430 CanWalk, ObjBase.pas:9244-9340 RunTo. Client: PlayScn.pas:2016-2080 CanWalk/CanRun.
import type { MapCell, MirMap } from '../map/mapFile';
import { nextPos } from './direction';

/** Envir.pas:952-961: chFlag 1 if wBkImg & $8000, chFlag 2 if wFrImg & $8000; any flag blocks. Client: MapUnit.pas:320 CanMove. */
export function isBlockedCell(cell: MapCell): boolean {
  return (cell.bkImg & 0x8000) !== 0 || (cell.frImg & 0x8000) !== 0;
}

export interface WalkGrid {
  readonly width: number;
  readonly height: number;
  /** False for blocked cells and for cells outside the map. */
  isWalkable(x: number, y: number): boolean;
  /**
   * Envir.pas:1490-1497 IsValidCell: only chFlag 2 (wFrImg & $8000) stops a spell path; cells outside the map are not
   * valid here (GetNextPosition fails first). Absent = isWalkable.
   */
  isValidCell?(x: number, y: number): boolean;
}

export function walkGridFromMap(map: MirMap): WalkGrid {
  const { width, height } = map;
  const cells = new Uint8Array(width * height);
  const front = new Uint8Array(width * height);
  for (let x = 0; x < width; x++) {
    for (let y = 0; y < height; y++) {
      const c = map.cell(x, y);
      cells[y * width + x] = isBlockedCell(c) ? 0 : 1;
      front[y * width + x] = (c.frImg & 0x8000) !== 0 ? 1 : 0;
    }
  }
  const inside = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < width && y < height;
  return {
    width,
    height,
    isWalkable: (x: number, y: number): boolean => inside(x, y) && cells[y * width + x] === 1,
    isValidCell: (x: number, y: number): boolean => inside(x, y) && front[y * width + x] === 0,
  };
}

/** True if a living, visible actor stands on the cell. */
export type Occupied = (x: number, y: number) => boolean;

/** Envir.CanWalk(x, y, False) / PlayScene.CanWalk: walkable map cell and nobody on it. */
export function canWalkTo(grid: WalkGrid, occupied: Occupied, x: number, y: number): boolean {
  return grid.isWalkable(x, y) && !occupied(x, y);
}

/** RunTo / PlayScene.CanRun: the middle and the landing cell must both pass canWalkTo. */
export function canRunTo(grid: WalkGrid, occupied: Occupied, x: number, y: number, dir: number): boolean {
  const mid = nextPos(x, y, dir, 1);
  const land = nextPos(x, y, dir, 2);
  return canWalkTo(grid, occupied, mid.x, mid.y) && canWalkTo(grid, occupied, land.x, land.y);
}
