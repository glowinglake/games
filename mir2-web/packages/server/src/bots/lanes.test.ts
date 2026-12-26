import { describe, expect, it } from 'vitest';
import { laneOf, shiftLane } from './lanes';
import type { Cell } from './path';

const cheb = (a: Cell, b: Cell): number => Math.max(Math.abs(a.x - b.x), Math.abs(a.y - b.y));
const open = (w: number, h: number) => (x: number, y: number): boolean => x >= 0 && y >= 0 && x < w && y < h;
const NONE: ReadonlySet<number> = new Set();
const line = (n: number): Cell[] => Array.from({ length: n }, (_, i) => ({ x: 10 + i, y: 20 }));

describe('laneOf', () => {
  it('is stable and covers -2..+2', () => {
    expect(laneOf('abc')).toBe(laneOf('abc'));
    const seen = new Set(Array.from({ length: 200 }, (_, i) => laneOf(`bot${i}`)));
    expect([...seen].sort((x, y) => x - y)).toEqual([-2, -1, 0, 1, 2]);
  });
});

describe('shiftLane', () => {
  it('shifts sideways by the lane, stays connected, keeps the last 4 cells', () => {
    const path = line(30);
    const from = { x: 9, y: 20 };
    for (const lane of [-2, -1, 1, 2]) {
      const out = shiftLane(path, lane, from, open(80, 40), NONE, NONE);
      expect(out.slice(-4)).toEqual(path.slice(-4));
      let prev = from;
      for (const c of out) {
        expect(cheb(prev, c)).toBe(1);
        prev = c;
      }
      expect(Math.max(...out.map((c) => Math.abs(c.y - 20)))).toBe(Math.abs(lane));
    }
    expect(shiftLane(path, 0, from, open(80, 40), NONE, NONE)).toBe(path);
  });

  it('shifts diagonal walks too and uses only walkable cells', () => {
    const path = Array.from({ length: 30 }, (_, i) => ({ x: 10 + i, y: 10 + i }));
    const walk = (x: number, y: number): boolean => open(80, 80)(x, y) && !(x === 22 && y === 20);
    const out = shiftLane(path, 2, { x: 9, y: 9 }, walk, NONE, NONE);
    let prev = { x: 9, y: 9 };
    for (const c of out) {
      expect(cheb(prev, c)).toBe(1);
      expect(walk(c.x, c.y)).toBe(true);
      prev = c;
    }
    expect(out.slice(-4)).toEqual(path.slice(-4));
  });

  it('does not shift within 3 cells of a gate and never steps on a gate or fixed cell', () => {
    const path = line(40);
    const gate = 22 * 65536 + 30;
    const out = shiftLane(path, 2, { x: 9, y: 20 }, open(80, 40), new Set([gate]), new Set([22 * 65536 + 15]));
    for (const c of out) {
      if (Math.abs(c.x - 30) <= 3) expect(c.y).toBe(20);
      if (c.x === 30) expect(c.y).not.toBe(22);
      expect(c.y * 65536 + c.x).not.toBe(gate);
      expect(c.y * 65536 + c.x).not.toBe(22 * 65536 + 15);
    }
    expect(out.some((c) => c.y !== 20)).toBe(true);
    let prev = { x: 9, y: 20 };
    for (const c of out) {
      expect(cheb(prev, c)).toBe(1);
      prev = c;
    }
  });

  it('returns the path unchanged when it is too short or in a corridor', () => {
    const short = line(4);
    expect(shiftLane(short, 2, { x: 9, y: 20 }, open(80, 40), NONE, NONE)).toBe(short);
    const path = line(30);
    const corridor = (x: number, y: number): boolean => y === 20 && x >= 0 && x < 80;
    const out = shiftLane(path, 2, { x: 9, y: 20 }, corridor, NONE, NONE);
    expect(out).toEqual(path);
  });
});
