import { describe, expect, it } from 'vitest';
import { nextPos } from '@mir2/shared/game/direction';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { actorShift, backstepShift, rushKungShift } from './shift';

const WALK = [
  [[0, 1, 0, 0], [0, 1, 0, -5], [0, 1, 0, -11], [0, 0, 0, 16], [0, 0, 0, 11], [0, 0, 0, 5], [0, 0, 0, 0]],
  [[-1, 1, 0, 0], [-1, 1, 8, -5], [-1, 1, 16, -11], [-1, 1, 24, -16], [-1, 1, 32, -21], [0, 0, -8, 5], [0, 0, 0, 0]],
  [[-1, 0, 0, 0], [-1, 0, 8, 0], [-1, 0, 16, 0], [0, 0, -24, 0], [0, 0, -16, 0], [0, 0, -8, 0], [0, 0, 0, 0]],
  [[-1, -1, 0, 0], [0, 0, -40, -27], [0, 0, -32, -21], [0, 0, -24, -16], [0, 0, -16, -11], [0, 0, -8, -5], [0, 0, 0, 0]],
  [[0, -1, 0, 0], [0, -1, 0, 5], [0, 0, 0, -21], [0, 0, 0, -16], [0, 0, 0, -11], [0, 0, 0, -5], [0, 0, 0, 0]],
  [[1, -1, 0, 0], [0, 0, 40, -27], [0, 0, 32, -21], [0, 0, 24, -16], [0, 0, 16, -11], [0, 0, 8, -5], [0, 0, 0, 0]],
  [[1, 0, 0, 0], [1, 0, -8, 0], [1, 0, -16, 0], [0, 0, 24, 0], [0, 0, 16, 0], [0, 0, 8, 0], [0, 0, 0, 0]],
  [[1, 1, 0, 0], [1, 1, -8, -5], [1, 1, -16, -11], [1, 1, -24, -16], [1, 1, -32, -21], [0, 0, 8, 5], [0, 0, 0, 0]],
];

const RUN = [
  [[0, 2, 0, 0], [0, 2, 0, -11], [0, 2, 0, -21], [0, 0, 0, 32], [0, 0, 0, 21], [0, 0, 0, 11], [0, 0, 0, 0]],
  [[-2, 2, 0, 0], [-2, 2, 16, -11], [-2, 2, 32, -21], [-2, 2, 48, -32], [-2, 2, 64, -43], [0, 0, -16, 11], [0, 0, 0, 0]],
  [[-2, 0, 0, 0], [-2, 0, 16, 0], [-2, 0, 32, 0], [0, 0, -48, 0], [0, 0, -32, 0], [0, 0, -16, 0], [0, 0, 0, 0]],
  [[-2, -2, 0, 0], [0, 0, -80, -53], [0, 0, -64, -43], [0, 0, -48, -32], [0, 0, -32, -21], [0, 0, -16, -11], [0, 0, 0, 0]],
  [[0, -2, 0, 0], [0, -2, 0, 11], [0, 0, 0, -43], [0, 0, 0, -32], [0, 0, 0, -21], [0, 0, 0, -11], [0, 0, 0, 0]],
  [[2, -2, 0, 0], [0, 0, 80, -53], [0, 0, 64, -43], [0, 0, 48, -32], [0, 0, 32, -21], [0, 0, 16, -11], [0, 0, 0, 0]],
  [[2, 0, 0, 0], [2, 0, -16, 0], [2, 0, -32, 0], [0, 0, 48, 0], [0, 0, 32, 0], [0, 0, 16, 0], [0, 0, 0, 0]],
  [[2, 2, 0, 0], [2, 2, -16, -11], [2, 2, -32, -21], [2, 2, -48, -32], [2, 2, -64, -43], [0, 0, 16, 11], [0, 0, 0, 0]],
];

describe('actorShift (TActor.Shift, Actor.pas:1779-1884)', () => {
  for (const [label, step, table] of [
    ['walk', 1, WALK],
    ['run', 2, RUN],
  ] as const) {
    it(`matches the Delphi ${label} table for all 8 directions and cur 0..6`, () => {
      for (let dir = 0; dir < 8; dir++) {
        for (let cur = 0; cur <= 6; cur++) {
          const [dx, dy, sx, sy] = table[dir][cur];
          expect(actorShift(dir, step, cur, 6, 100, 100), `dir ${dir} cur ${cur}`).toEqual({
            rx: 100 + dx,
            ry: 100 + dy,
            shiftX: sx,
            shiftY: sy,
          });
        }
      }
    });
  }

  it('clamps cur to max', () => {
    expect(actorShift(2, 1, 9, 6, 5, 5)).toEqual({ rx: 5, ry: 5, shiftX: 0, shiftY: 0 });
  });

  it('shifts smoothly over 3 frames for rush (step=1, max=3) in all 8 directions', () => {
    for (let dir = 0; dir < 8; dir++) {
      const dest = nextPos(10, 10, dir, 1);
      const px = [1, 2, 3].map((cur) => {
        const s = actorShift(dir, 1, cur, 3, dest.x, dest.y);
        return { x: s.rx * UNIT_X + s.shiftX, y: s.ry * UNIT_Y + s.shiftY, s };
      });
      expect(px[2].s).toEqual({ rx: dest.x, ry: dest.y, shiftX: 0, shiftY: 0 });
      // Progresses monotonically from (10, 10) toward dest.
      const startX = 10 * UNIT_X;
      const startY = 10 * UNIT_Y;
      expect(Math.hypot(px[0].x - startX, px[0].y - startY)).toBeLessThan(Math.hypot(px[1].x - startX, px[1].y - startY));
    }
  });

  it('backstepShift pushes 1 cell in GetBack(dir) over n=0..2 and lands on (currX, currY)', () => {
    for (let dir = 0; dir < 8; dir++) {
      const back = nextPos(10, 10, (dir + 4) & 7, 1);
      const s0 = backstepShift(dir, 0, back.x, back.y);
      const s1 = backstepShift(dir, 1, back.x, back.y);
      const s2 = backstepShift(dir, 2, back.x, back.y);
      expect(s2).toEqual({ rx: back.x, ry: back.y, shiftX: 0, shiftY: 0 });
      const d0 = Math.hypot(s0.rx * UNIT_X + s0.shiftX - 10 * UNIT_X, s0.ry * UNIT_Y + s0.shiftY - 10 * UNIT_Y);
      const d1 = Math.hypot(s1.rx * UNIT_X + s1.shiftX - 10 * UNIT_X, s1.ry * UNIT_Y + s1.shiftY - 10 * UNIT_Y);
      expect(d0).toBeGreaterThan(0);
      expect(d1).toBeGreaterThan(d0);
    }
  });

  it('rushKungShift bumps forward on n=0..1 and snaps back to own cell on n=2', () => {
    for (let dir = 0; dir < 8; dir++) {
      const s0 = rushKungShift(dir, 0, 10, 10);
      const s1 = rushKungShift(dir, 1, 10, 10);
      const s2 = rushKungShift(dir, 2, 10, 10);
      expect(s2).toEqual({ rx: 10, ry: 10, shiftX: 0, shiftY: 0 });
      const d0 = Math.hypot(s0.rx * UNIT_X + s0.shiftX - 10 * UNIT_X, s0.ry * UNIT_Y + s0.shiftY - 10 * UNIT_Y);
      const d1 = Math.hypot(s1.rx * UNIT_X + s1.shiftX - 10 * UNIT_X, s1.ry * UNIT_Y + s1.shiftY - 10 * UNIT_Y);
      expect(d0).toBeGreaterThan(0);
      expect(d1).toBeGreaterThan(d0);
    }
  });
});
