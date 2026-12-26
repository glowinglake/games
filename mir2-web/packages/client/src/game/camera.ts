// Delphi camera for the 800x600 client (MirClient/PlayScn.pas). The map view is 800x445 at (0,0);
// the bottom 155 px belong to the UI panel (Share.pas:31-32). The player never moves on screen:
// the world scrolls (PlayScn.pas:1366 + Actor.pas:3842 cancel the player's own shift).
import { bankersRound } from '@mir2/shared/util/delphi';
import { LONGHEIGHT_IMAGE, UNIT_X, UNIT_Y } from '../map/cellLayers';

export const MAP_VIEW_WIDTH = 800;
export const MAP_VIEW_HEIGHT = 445;
/** (Rx-Left)*UNITX + defx with Left = Rx-9 and defx = -UNITX*2 - sx + AAX + 14 (PlayScn.pas:1084-1090, 1130). */
export const PLAYER_SCREEN_X = 366;
/** (Ry-Top-1)*UNITY + defy with Top = Ry-9 and defy = -UNITY*2 - sy (PlayScn.pas:1131, 1366). */
export const PLAYER_SCREEN_Y = 192;

/** The player's render cell (m_nRx, m_nRy) and walk shift (m_nShiftX/Y). */
export interface CameraState {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
}

/** Position for the world container, whose cell (x, y) sits at world pixel (x*48, y*32). */
export function worldOffset(c: CameraState): { x: number; y: number } {
  return { x: PLAYER_SCREEN_X - (c.rx * UNIT_X + c.shiftX), y: PLAYER_SCREEN_Y - (c.ry * UNIT_Y + c.shiftY) };
}

/** Screen top-left of cell (x, y): X = (x-Rx)*48 + 366 - sx, Y = (y-Ry)*32 + 192 - sy. */
export function cellToScreen(c: CameraState, x: number, y: number): { x: number; y: number } {
  return { x: (x - c.rx) * UNIT_X + PLAYER_SCREEN_X - c.shiftX, y: (y - c.ry) * UNIT_Y + PLAYER_SCREEN_Y - c.shiftY };
}

/** PlayScn.pas:1859-1868 CXYfromMouseXY (800x600). The pick grid is offset from the drawn grid; copied as is. */
export function mouseToCell(c: CameraState, mx: number, my: number): { x: number; y: number } {
  return {
    x: bankersRound((mx - 364 + c.shiftX - UNIT_X) / UNIT_X) + c.rx,
    y: bankersRound((my - 192 + c.shiftY - UNIT_Y) / UNIT_Y) + c.ry,
  };
}

/** Inclusive cell window to keep drawn. Superset of PlayScn.pas:556-558 (tiles) and 1137-1141 (objects down to +LONGHEIGHT_IMAGE). */
export interface CellWindow {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

export function viewWindow(rx: number, ry: number): CellWindow {
  return { x0: rx - 12, x1: rx + 12, y0: ry - 10, y1: ry + 8 + LONGHEIGHT_IMAGE };
}

const CAMERA_SNAP_PX = 160;
const CAMERA_TAU_MS = 55;

/**
 * Exponentially damped camera follower (not Delphi): softens start/stop/turn jolts while snapping immediately on
 * teleports, map changes, or when smooth movement is off.
 */
export class SmoothCamera {
  private x = 0;
  private y = 0;
  private ready = false;

  reset(): void {
    this.ready = false;
  }

  update(target: { x: number; y: number }, deltaMs: number, smooth: boolean): { x: number; y: number } {
    if (!smooth || !this.ready || Math.hypot(target.x - this.x, target.y - this.y) >= CAMERA_SNAP_PX) {
      this.x = target.x;
      this.y = target.y;
      this.ready = true;
      return { x: this.x, y: this.y };
    }
    const dt = Math.max(0, Math.min(100, deltaMs));
    if (dt > 0) {
      const k = 1 - Math.exp(-dt / CAMERA_TAU_MS);
      this.x += (target.x - this.x) * k;
      this.y += (target.y - this.y) * k;
      if (Math.abs(target.x - this.x) < 0.05) this.x = target.x;
      if (Math.abs(target.y - this.y) < 0.05) this.y = target.y;
    }
    return { x: this.x, y: this.y };
  }
}
