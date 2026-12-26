import { describe, expect, it } from 'vitest';
import { pickActor, type PickCandidate } from './picking';

const body = (id: number, y: number, x0: number, y0: number, dead = false): PickCandidate => ({
  id, y, dead, rect: { x: x0, y: y0, w: 80, h: 100 },
});

describe('pickActor (PlayScn.pas:1902-1935)', () => {
  it('hits the centre box of the body frame (at most 40 x 70)', () => {
    const c = [body(1, 10, 100, 200)];
    expect(pickActor(c, 140, 250, 10, true)).toBe(1);
    expect(pickActor(c, 115, 250, 10, true)).toBeNull(); // left of the 40 px box
    expect(pickActor(c, 140, 210, 10, true)).toBeNull(); // above the 70 px box
  });

  it('prefers lower rows (from mouse row + 8 upward) and skips the dead with liveOnly', () => {
    const c = [body(1, 10, 100, 200), body(2, 12, 100, 200), body(3, 13, 100, 200, true)];
    expect(pickActor(c, 140, 250, 10, true)).toBe(2);
    expect(pickActor(c, 140, 250, 10, false)).toBe(3);
    expect(pickActor(c, 140, 250, 20, true)).toBeNull();
  });

  it('GetCharacter first: an opaque pixel anywhere on the body selects, even outside the 40 x 70 box', () => {
    // A wide monster: its arm at frame pixel (5, 20) is opaque, far left of the centre box.
    const arm = (dx: number, dy: number) => dx >= 2 && dx <= 12 && dy >= 15 && dy <= 25;
    const c: PickCandidate[] = [{ ...body(1, 10, 100, 200), select: arm }];
    expect(pickActor(c, 105, 220, 10, true)).toBe(1);
    expect(pickActor(c, 105, 280, 10, true)).toBeNull(); // transparent there and outside the box
  });

  it('the pixel pass wins over a lower actor whose box only covers the mouse', () => {
    const behind: PickCandidate = { ...body(1, 10, 100, 200), select: () => true };
    const front: PickCandidate = { ...body(2, 11, 100, 200), select: () => false };
    expect(pickActor([behind, front], 140, 250, 10, true)).toBe(1);
    // Without pixels (not loaded yet) the box test still picks the lower one.
    expect(pickActor([{ ...behind, select: undefined }, front], 140, 250, 10, true)).toBe(2);
  });
});
