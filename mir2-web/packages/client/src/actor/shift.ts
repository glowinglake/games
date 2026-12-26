// TActor.Shift (MirClient/Actor.pas:1779-1884): during a walk or run, the cell the actor is drawn
// relative to (m_nRx, m_nRy) and the pixel shift (m_nShiftX/Y). The cell switches from the old to the
// new cell part way; the visual position is continuous. Delphi Round = banker's rounding.
import { nextPos } from '@mir2/shared/game/direction';
import { bankersRound as R } from '@mir2/shared/util/delphi';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';

export interface ShiftState {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
}

const z = (n: number): number => (n === 0 ? 0 : n); // no -0

/**
 * @param dir   direction 0..7
 * @param step  1 = walk, 2 = run
 * @param cur   frames shown so far, 0..max (Actor.pas:2706-2711)
 * @param max   frames of the action (6)
 * @param currX destination cell: m_nCurrX/Y is set when the action starts (Actor.pas:1569-1572)
 */
export function actorShift(dir: number, step: number, cur: number, max: number, currX: number, currY: number): ShiftState {
  const unx = UNIT_X * step;
  const uny = UNIT_Y * step;
  const c = Math.min(cur, max);
  let rx = currX;
  let ry = currY;
  let sx = 0;
  let sy = 0;
  let ss: number;
  let v: number;
  switch (dir) {
    case 0:
      ss = R((max - c) / max) * step;
      ry = currY + ss;
      sy = ss === step ? -R((uny / max) * c) : R((uny / max) * (max - c));
      break;
    case 1:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c + v) / max) * step;
      rx = currX - ss;
      ry = currY + ss;
      if (ss === step) {
        sx = R((unx / max) * c);
        sy = -R((uny / max) * c);
      } else {
        sx = -R((unx / max) * (max - c));
        sy = R((uny / max) * (max - c));
      }
      break;
    case 2:
      ss = R((max - c) / max) * step;
      rx = currX - ss;
      sx = ss === step ? R((unx / max) * c) : -R((unx / max) * (max - c));
      break;
    case 3:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c - v) / max) * step;
      rx = currX - ss;
      ry = currY - ss;
      if (ss === step) {
        sx = R((unx / max) * c);
        sy = R((uny / max) * c);
      } else {
        sx = -R((unx / max) * (max - c));
        sy = -R((uny / max) * (max - c));
      }
      break;
    case 4:
      v = max >= 6 ? 1 : 0;
      ss = R((max - c - v) / max) * step;
      ry = currY - ss;
      sy = ss === step ? R((uny / max) * c) : -R((uny / max) * (max - c));
      break;
    case 5:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c - v) / max) * step;
      rx = currX + ss;
      ry = currY - ss;
      if (ss === step) {
        sx = -R((unx / max) * c);
        sy = R((uny / max) * c);
      } else {
        sx = R((unx / max) * (max - c));
        sy = -R((uny / max) * (max - c));
      }
      break;
    case 6:
      ss = R((max - c) / max) * step;
      rx = currX + ss;
      sx = ss === step ? -R((unx / max) * c) : R((unx / max) * (max - c));
      break;
    case 7:
      v = max >= 6 ? 2 : 0;
      ss = R((max - c + v) / max) * step;
      rx = currX + ss;
      ry = currY + ss;
      if (ss === step) {
        sx = -R((unx / max) * c);
        sy = -R((uny / max) * c);
      } else {
        sx = R((unx / max) * (max - c));
        sy = R((uny / max) * (max - c));
      }
      break;
    default:
      break;
  }
  return { rx, ry, shiftX: z(sx), shiftY: z(sy) };
}

/**
 * SM_BACKSTEP (Actor.pas:2727-2740): pushed 1 cell backward to (currX, currY) while keeping facing `dir`.
 * `fastmove = TRUE` steps 2 walk frames per tick (cur = 2, 4, 6 over n = 0, 1, 2) in direction GetBack(dir).
 */
export function backstepShift(dir: number, n: number, currX: number, currY: number): ShiftState {
  const backDir = (dir + 4) & 7;
  return actorShift(backDir, 1, Math.min(6, (n + 1) * 2), 6, currX, currY);
}

/**
 * SM_RUSHKUNG (Actor.pas:2713-2723, 3228-3238): blocked Shoulder Dash bumps toward the front cell for 2 ticks,
 * then snaps back to the actor's own cell (currX, currY) on the 3rd tick (n >= 2).
 */
export function rushKungShift(dir: number, n: number, currX: number, currY: number): ShiftState {
  if (n >= 2) return { rx: currX, ry: currY, shiftX: 0, shiftY: 0 };
  const front = nextPos(currX, currY, dir & 7, 1);
  return actorShift(dir & 7, 1, n + 1, 6, front.x, front.y);
}

/**
 * Client option (smooth movement, not Delphi): the drawn position of a move toward (currX, currY) at progress t
 * (0 = old cell, 1 = new cell) along moveDir. The draw cell (rx, ry) stays the Delphi one, so the row order of actors
 * and objects does not change; only the pixel shift is continuous.
 */
export function smoothShift(
  moveDir: number, step: number, t: number, currX: number, currY: number, rx: number, ry: number,
): ShiftState {
  const from = nextPos(currX, currY, (moveDir + 4) & 7, step);
  const k = Math.min(1, Math.max(0, t));
  const x = (from.x + (currX - from.x) * k) * UNIT_X;
  const y = (from.y + (currY - from.y) * k) * UNIT_Y;
  return { rx, ry, shiftX: z(x - rx * UNIT_X), shiftY: z(y - ry * UNIT_Y) };
}

/** Smooth blocked Shoulder Dash (rushKung): glides 0 -> 2/6 cell forward over n = 0..1, then glides back to 0 on n = 2. */
export function smoothRushKungShift(
  dir: number, n: number, part: number, currX: number, currY: number, rx: number, ry: number,
): ShiftState {
  const front = nextPos(currX, currY, dir & 7, 1);
  const p = Math.min(1, Math.max(0, part));
  const frac = n < 2 ? (n + p) / 6 : (2 * (1 - p)) / 6;
  const x = (currX + (front.x - currX) * frac) * UNIT_X;
  const y = (currY + (front.y - currY) * frac) * UNIT_Y;
  return { rx, ry, shiftX: z(x - rx * UNIT_X), shiftY: z(y - ry * UNIT_Y) };
}
