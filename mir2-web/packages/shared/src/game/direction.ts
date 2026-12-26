// Directions (MirClient/Grobal2.pas:17-24): clockwise from north, y grows downward.
export const DR_UP = 0;
export const DR_UPRIGHT = 1;
export const DR_RIGHT = 2;
export const DR_DOWNRIGHT = 3;
export const DR_DOWN = 4;
export const DR_DOWNLEFT = 5;
export const DR_LEFT = 6;
export const DR_UPLEFT = 7;

export const DIR_DX: readonly number[] = [0, 1, 1, 1, 0, -1, -1, -1];
export const DIR_DY: readonly number[] = [-1, -1, 0, 1, 1, 1, 0, -1];

/** ClFunc.pas:357-383 GetNextPosXY (step 1) and GetNextRunXY (step 2); ObjBase.pas:2007-2037 WalkTo. */
export function nextPos(x: number, y: number, dir: number, step = 1): { x: number; y: number } {
  return { x: x + DIR_DX[dir & 7] * step, y: y + DIR_DY[dir & 7] * step };
}

/** ClFunc.pas:399-423 = M2Share.pas:3488-3515 GetNextDirection (both copies are equal, including the asymmetric y test). */
export function getNextDirection(sx: number, sy: number, dx: number, dy: number): number {
  let flagx: number;
  if (sx < dx) flagx = 1;
  else if (sx === dx) flagx = 0;
  else flagx = -1;
  if (Math.abs(sy - dy) > 2 && sx >= dx - 1 && sx <= dx + 1) flagx = 0;

  let flagy: number;
  if (sy < dy) flagy = 1;
  else if (sy === dy) flagy = 0;
  else flagy = -1;
  if (Math.abs(sx - dx) > 2 && sy > dy - 1 && sy <= dy + 1) flagy = 0;

  if (flagx === 0 && flagy === -1) return DR_UP;
  if (flagx === 1 && flagy === -1) return DR_UPRIGHT;
  if (flagx === 1 && flagy === 0) return DR_RIGHT;
  if (flagx === 1 && flagy === 1) return DR_DOWNRIGHT;
  if (flagx === 0 && flagy === 1) return DR_DOWN;
  if (flagx === -1 && flagy === 1) return DR_DOWNLEFT;
  if (flagx === -1 && flagy === 0) return DR_LEFT;
  if (flagx === -1 && flagy === -1) return DR_UPLEFT;
  return DR_DOWN;
}

/** ClFunc.pas:594-599 PrivDir: one step counter-clockwise. */
export function prevDir(dir: number): number {
  return dir - 1 < 0 ? 7 : dir - 1;
}

/** ClFunc.pas:600-605 NextDir: one step clockwise. */
export function nextDir(dir: number): number {
  return dir + 1 > 7 ? 0 : dir + 1;
}

/** ClFunc.pas:352-355 GetDistance. */
export function getDistance(sx: number, sy: number, dx: number, dy: number): number {
  return Math.max(Math.abs(sx - dx), Math.abs(sy - dy));
}

/** ClFunc.pas:440-470 GetBackPosition: one step against dir. */
export function backPos(x: number, y: number, dir: number): { x: number; y: number } {
  return { x: x - DIR_DX[dir & 7], y: y - DIR_DY[dir & 7] };
}
