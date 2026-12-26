// Delphi map draw rules for one cell. World pixel of cell (x, y) top-left = (x*48, y*32);
// game/camera.ts maps world pixels to the screen with the Delphi camera (PlayScn.pas).
import { objectLibName } from '@mir2/shared/map/objectLib';
import type { MapCell } from '@mir2/shared/map/mapFile';

export const UNIT_X = 48; // Grobal2.pas:45
export const UNIT_Y = 32; // Grobal2.pas:46
export const LONGHEIGHT_IMAGE = 35; // PlayScn.pas:18, extra rows below the screen for tall objects
export const ANI_TICK_MS = 50; // PlayScn.pas:963-966
export const ANI_COUNT_MAX = 100000;

export interface DrawRef { lib: string; index: number }
export interface FrontRef extends DrawRef { blend: boolean }
export interface FrameSize { width: number; height: number; offX: number; offY: number }
export interface FramePlacement { x: number; y: number; additive: boolean }

/** PlayScn.pas:541-594: Tiles at even x and y only; each tile covers 2x2 cells. */
export function backgroundRef(x: number, y: number, cell: MapCell): DrawRef | null {
  if (x % 2 !== 0 || y % 2 !== 0) return null;
  const bk = cell.bkImg & 0x7fff;
  return bk > 0 ? { lib: 'tiles', index: bk - 1 } : null;
}

/** PlayScn.pas:541-594: SmTiles (0xffff = border sentinel on map 3). */
export function middleRef(cell: MapCell): DrawRef | null {
  return cell.midImg > 0 && cell.midImg !== 0xffff ? { lib: 'smtiles', index: cell.midImg - 1 } : null;
}

/** MShare.pas:783-800 GetObjs (shared with the asset scan). */
export { objectLibName };

/**
 * PlayScn.pas:541-596 DrawTileMap: for the same row j the background starts at nY := -UNITY*2 (line 555)
 * but the SmTiles layer starts at nY := -UNITY (line 581), so a SmTiles image lands 32 px LOWER than the
 * background and the 48x32 front objects of the same cell. Crystal draws both at the same y; we follow
 * Delphi (M1 decision; the e2e map screenshot is the visual check).
 */
export const MIDDLE_Y_OFFSET = UNIT_Y;

export function middlePlacement(x: number, y: number): { x: number; y: number } {
  return { x: x * UNIT_X, y: y * UNIT_Y + MIDDLE_Y_OFFSET };
}

/** PlayScn.pas:1140-1160 and 1200-1221: front image index with animation and open doors. */
export function frontRef(cell: MapCell, aniCount: number): FrontRef | null {
  let fr = cell.frImg & 0x7fff;
  if (fr === 0) return null;
  let ani = cell.aniFrame;
  const blend = (ani & 0x80) !== 0;
  ani &= 0x7f;
  if (ani > 0) fr += Math.floor((aniCount % (ani + ani * cell.aniTick)) / (1 + cell.aniTick));
  if ((cell.doorOffset & 0x80) !== 0 && (cell.doorIndex & 0x7f) > 0) fr += cell.doorOffset & 0x7f;
  return { lib: objectLibName(cell.area), index: fr - 1, blend };
}

/** PlayScn.pas:1162-1175, pass 1: only 48x32 frames, at the cell (m + UNITY - h = m). */
export function flatPlacement(x: number, y: number, f: FrameSize): FramePlacement | null {
  if (f.width !== UNIT_X || f.height !== UNIT_Y) return null;
  return { x: x * UNIT_X, y: y * UNIT_Y, additive: false };
}

/**
 * PlayScn.pas:1223-1245, pass 2 (row by row):
 * not blended and not 48x32 -> bottom-aligned at (n, m + UNITY - h);
 * blended -> DrawBlend at (n + ax - 2, m + ay - 68).
 */
export function tallPlacement(x: number, y: number, f: FrameSize, blend: boolean): FramePlacement | null {
  if (blend) return { x: x * UNIT_X + f.offX - 2, y: y * UNIT_Y + f.offY - 68, additive: true };
  if (f.width === UNIT_X && f.height === UNIT_Y) return null;
  return { x: x * UNIT_X, y: (y + 1) * UNIT_Y - f.height, additive: false };
}
