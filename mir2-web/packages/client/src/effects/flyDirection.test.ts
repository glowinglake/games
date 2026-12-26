import { describe, expect, it } from 'vitest';
import {
  DR_DOWN, DR_DOWNLEFT, DR_DOWNRIGHT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT,
} from '@mir2/shared/game/direction';
import { getFlyDirection, getFlyDirection16 } from './flyDirection';

describe('getFlyDirection (ClFunc.pas:503-542)', () => {
  it('returns the 8 cardinal and diagonal directions and DR_DOWN when identical', () => {
    expect(getFlyDirection(100, 100, 100, 100)).toBe(DR_DOWN);
    expect(getFlyDirection(100, 100, 100, 50)).toBe(DR_UP);
    expect(getFlyDirection(100, 100, 150, 50)).toBe(DR_UPRIGHT);
    expect(getFlyDirection(100, 100, 150, 100)).toBe(DR_RIGHT);
    expect(getFlyDirection(100, 100, 150, 150)).toBe(DR_DOWNRIGHT);
    expect(getFlyDirection(100, 100, 100, 150)).toBe(DR_DOWN);
    expect(getFlyDirection(100, 100, 50, 150)).toBe(DR_DOWNLEFT);
    expect(getFlyDirection(100, 100, 50, 100)).toBe(DR_LEFT);
    expect(getFlyDirection(100, 100, 50, 50)).toBe(DR_UPLEFT);
  });

  it('matches the exact Delphi slope thresholds (2.5 and 1/3) in all four quadrants', () => {
    // Q1: fx = 30 > 0, fy < 0 -> fx * 2.5 = 75, fx / 3 = 10 (strict > and <)
    expect(getFlyDirection(0, 0, 30, -76)).toBe(DR_UP);
    expect(getFlyDirection(0, 0, 30, -75)).toBe(DR_UPRIGHT);
    expect(getFlyDirection(0, 0, 30, -10)).toBe(DR_UPRIGHT);
    expect(getFlyDirection(0, 0, 30, -9)).toBe(DR_RIGHT);

    // Q2: fx = 30 > 0, fy > 0
    expect(getFlyDirection(0, 0, 30, 9)).toBe(DR_RIGHT);
    expect(getFlyDirection(0, 0, 30, 10)).toBe(DR_DOWNRIGHT);
    expect(getFlyDirection(0, 0, 30, 75)).toBe(DR_DOWNRIGHT);
    expect(getFlyDirection(0, 0, 30, 76)).toBe(DR_DOWN);

    // Q3: fx = -30 < 0, fy > 0
    expect(getFlyDirection(0, 0, -30, 9)).toBe(DR_LEFT);
    expect(getFlyDirection(0, 0, -30, 10)).toBe(DR_DOWNLEFT);
    expect(getFlyDirection(0, 0, -30, 75)).toBe(DR_DOWNLEFT);
    expect(getFlyDirection(0, 0, -30, 76)).toBe(DR_DOWN);

    // Q4: fx = -30 < 0, fy < 0
    expect(getFlyDirection(0, 0, -30, -76)).toBe(DR_UP);
    expect(getFlyDirection(0, 0, -30, -75)).toBe(DR_UPLEFT);
    expect(getFlyDirection(0, 0, -30, -10)).toBe(DR_UPLEFT);
    expect(getFlyDirection(0, 0, -30, -9)).toBe(DR_LEFT);
  });
});

describe('getFlyDirection16 (ClFunc.pas:544-591)', () => {
  it('handles axes and identical coordinates', () => {
    expect(getFlyDirection16(10, 20, 10, 20)).toBe(8);
    expect(getFlyDirection16(10, 20, 10, 5)).toBe(0);
    expect(getFlyDirection16(10, 20, 25, 20)).toBe(4);
    expect(getFlyDirection16(10, 20, 10, 35)).toBe(8);
    expect(getFlyDirection16(10, 20, -5, 20)).toBe(12);
  });

  it('produces every direction 0..15 clockwise around the origin with Delphi thresholds', () => {
    // fx = 100: thresholds |fy| > 25 (1/4), > 52.6315... (1/1.9), > 140 (1.4), > 400 (4)
    // Upper-right (fx > 0, fy < 0): 4, 3, 2, 1, 0
    expect(getFlyDirection16(50, 50, 150, 25)).toBe(4);   // -fy = 25 (not > 25)
    expect(getFlyDirection16(50, 50, 150, 24)).toBe(3);   // -fy = 26 > 25
    expect(getFlyDirection16(50, 50, 150, -3)).toBe(2);   // -fy = 53 > 100/1.9
    expect(getFlyDirection16(50, 50, 150, -91)).toBe(1);  // -fy = 141 > 140
    expect(getFlyDirection16(50, 50, 150, -351)).toBe(0); // -fy = 401 > 400

    // Lower-right (fx > 0, fy > 0): 4, 5, 6, 7, 8
    expect(getFlyDirection16(0, 0, 100, 25)).toBe(4);
    expect(getFlyDirection16(0, 0, 100, 26)).toBe(5);
    expect(getFlyDirection16(0, 0, 100, 53)).toBe(6);
    expect(getFlyDirection16(0, 0, 100, 141)).toBe(7);
    expect(getFlyDirection16(0, 0, 100, 401)).toBe(8);

    // Lower-left (fx < 0, fy > 0): 12, 11, 10, 9, 8
    expect(getFlyDirection16(0, 0, -100, 25)).toBe(12);
    expect(getFlyDirection16(0, 0, -100, 26)).toBe(11);
    expect(getFlyDirection16(0, 0, -100, 53)).toBe(10);
    expect(getFlyDirection16(0, 0, -100, 141)).toBe(9);
    expect(getFlyDirection16(0, 0, -100, 401)).toBe(8);

    // Upper-left (fx < 0, fy < 0): 12, 13, 14, 15, 0
    expect(getFlyDirection16(0, 0, -100, -25)).toBe(12);
    expect(getFlyDirection16(0, 0, -100, -26)).toBe(13);
    expect(getFlyDirection16(0, 0, -100, -53)).toBe(14);
    expect(getFlyDirection16(0, 0, -100, -141)).toBe(15);
    expect(getFlyDirection16(0, 0, -100, -401)).toBe(0);
  });
});
