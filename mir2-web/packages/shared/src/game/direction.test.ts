import { describe, expect, it } from 'vitest';
import {
  backPos, DIR_DX, DIR_DY, DR_DOWN, DR_DOWNRIGHT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT,
  getDistance, getNextDirection, nextDir, nextPos, prevDir,
} from './direction';

describe('direction table', () => {
  it('is clockwise from north with y growing down', () => {
    expect(DIR_DX).toEqual([0, 1, 1, 1, 0, -1, -1, -1]);
    expect(DIR_DY).toEqual([-1, -1, 0, 1, 1, 1, 0, -1]);
  });

  it('nextPos moves 1 cell (walk) or 2 cells (run)', () => {
    expect(nextPos(10, 10, DR_UPRIGHT)).toEqual({ x: 11, y: 9 });
    expect(nextPos(10, 10, DR_LEFT, 2)).toEqual({ x: 8, y: 10 });
  });
});

describe('getNextDirection', () => {
  it('gives the 8 basic directions', () => {
    expect(getNextDirection(0, 0, 0, -5)).toBe(DR_UP);
    expect(getNextDirection(0, 0, 5, -5)).toBe(DR_UPRIGHT);
    expect(getNextDirection(0, 0, 5, 0)).toBe(DR_RIGHT);
    expect(getNextDirection(10, 10, 9, 9)).toBe(DR_UPLEFT);
  });

  it('defaults to DOWN for the same cell', () => {
    expect(getNextDirection(5, 5, 5, 5)).toBe(DR_DOWN);
  });

  it('copies the Delphi near-axis rules, including the asymmetric y test', () => {
    expect(getNextDirection(10, 10, 11, 20)).toBe(DR_DOWN); // |dy| > 2 and x within 1 -> flagx 0
    expect(getNextDirection(10, 10, 20, 9)).toBe(DR_RIGHT); // |dx| > 2, sy > dy-1 and sy <= dy+1 -> flagy 0
    expect(getNextDirection(10, 10, 20, 11)).toBe(DR_DOWNRIGHT); // sy > dy-1 fails (10 > 10) -> flagy stays 1
  });
});

describe('prevDir / nextDir / getDistance', () => {
  it('turns one step and wraps', () => {
    expect(prevDir(0)).toBe(7);
    expect(prevDir(3)).toBe(2);
    expect(nextDir(7)).toBe(0);
    expect(nextDir(3)).toBe(4);
  });

  it('uses the larger axis distance', () => {
    expect(getDistance(0, 0, 3, -5)).toBe(5);
  });
});

describe('backPos (ClFunc.pas:440-470)', () => {
  it('steps against the direction', () => {
    expect(backPos(10, 10, 0)).toEqual({ x: 10, y: 11 });
    expect(backPos(10, 10, 7)).toEqual({ x: 11, y: 11 });
    expect(backPos(10, 10, 2)).toEqual({ x: 9, y: 10 });
  });
});
