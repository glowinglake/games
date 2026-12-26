// Projectile and beam direction helpers ported from MirClient/ClFunc.pas:503-591.
// Screen/world coordinates: x grows right, y grows downward; 8-way directions match Grobal2.pas DR_UP..DR_UPLEFT (0..7),
// and 16-way directions run clockwise from north (0 = up, 4 = right, 8 = down, 12 = left).
import {
  DR_DOWN, DR_DOWNLEFT, DR_DOWNRIGHT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT,
} from '@mir2/shared/game/direction';

/** ClFunc.pas:503-542 GetFlyDirection: 8-way direction (0..7) from (sx, sy) toward (tx, ty). */
export function getFlyDirection(sx: number, sy: number, tx: number, ty: number): number {
  const fx = tx - sx;
  const fy = ty - sy;
  if (fx === 0) {
    return fy < 0 ? DR_UP : DR_DOWN;
  }
  if (fy === 0) {
    return fx < 0 ? DR_LEFT : DR_RIGHT;
  }
  if (fx > 0 && fy < 0) {
    if (-fy > fx * 2.5) return DR_UP;
    if (-fy < fx / 3) return DR_RIGHT;
    return DR_UPRIGHT;
  }
  if (fx > 0 && fy > 0) {
    if (fy < fx / 3) return DR_RIGHT;
    if (fy > fx * 2.5) return DR_DOWN;
    return DR_DOWNRIGHT;
  }
  if (fx < 0 && fy > 0) {
    if (fy < -fx / 3) return DR_LEFT;
    if (fy > -fx * 2.5) return DR_DOWN;
    return DR_DOWNLEFT;
  }
  if (fx < 0 && fy < 0) {
    if (-fy > -fx * 2.5) return DR_UP;
    if (-fy < -fx / 3) return DR_LEFT;
    return DR_UPLEFT;
  }
  return DR_DOWN;
}

/** ClFunc.pas:544-591 GetFlyDirection16: 16-way direction (0..15) from (sx, sy) toward (tx, ty). */
export function getFlyDirection16(sx: number, sy: number, tx: number, ty: number): number {
  const fx = tx - sx;
  const fy = ty - sy;
  if (fx === 0) {
    return fy < 0 ? 0 : 8;
  }
  if (fy === 0) {
    return fx < 0 ? 12 : 4;
  }
  if (fx > 0 && fy < 0) {
    let r = 4;
    if (-fy > fx / 4) r = 3;
    if (-fy > fx / 1.9) r = 2;
    if (-fy > fx * 1.4) r = 1;
    if (-fy > fx * 4) r = 0;
    return r;
  }
  if (fx > 0 && fy > 0) {
    let r = 4;
    if (fy > fx / 4) r = 5;
    if (fy > fx / 1.9) r = 6;
    if (fy > fx * 1.4) r = 7;
    if (fy > fx * 4) r = 8;
    return r;
  }
  if (fx < 0 && fy > 0) {
    let r = 12;
    if (fy > -fx / 4) r = 11;
    if (fy > -fx / 1.9) r = 10;
    if (fy > -fx * 1.4) r = 9;
    if (fy > -fx * 4) r = 8;
    return r;
  }
  if (fx < 0 && fy < 0) {
    let r = 12;
    if (-fy > -fx / 4) r = 13;
    if (-fy > -fx / 1.9) r = 14;
    if (-fy > -fx * 1.4) r = 15;
    if (-fy > -fx * 4) r = 0;
    return r;
  }
  return 0;
}
