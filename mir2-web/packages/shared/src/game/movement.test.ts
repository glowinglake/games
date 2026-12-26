import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '../map/buildMap';
import { parseMap } from '../map/mapFile';
import { DR_RIGHT } from './direction';
import { canRunTo, canWalkTo, isBlockedCell, walkGridFromMap } from './movement';

const map = parseMap(buildMapBytes(5, 4, {
  '1,1': { bkImg: 0x8000 | 3 },
  '2,1': { frImg: 0x8000 | 5 },
  '3,1': { bkImg: 3, frImg: 5 },
}));
const grid = walkGridFromMap(map);
const nobody = (): boolean => false;

describe('isBlockedCell', () => {
  it('blocks on bit 0x8000 of wBkImg or wFrImg (Envir.pas:952-961)', () => {
    expect(isBlockedCell(map.cell(1, 1))).toBe(true);
    expect(isBlockedCell(map.cell(2, 1))).toBe(true);
    expect(isBlockedCell(map.cell(3, 1))).toBe(false);
  });
});

describe('walkGridFromMap', () => {
  it('marks blocked cells and everything outside the map as not walkable', () => {
    expect(grid.width).toBe(5);
    expect(grid.height).toBe(4);
    expect(grid.isWalkable(0, 0)).toBe(true);
    expect(grid.isWalkable(1, 1)).toBe(false);
    expect(grid.isWalkable(2, 1)).toBe(false);
    expect(grid.isWalkable(3, 1)).toBe(true);
    expect(grid.isWalkable(-1, 0)).toBe(false);
    expect(grid.isWalkable(5, 0)).toBe(false);
    expect(grid.isWalkable(0, 4)).toBe(false);
  });
});

describe('canWalkTo / canRunTo', () => {
  it('needs a walkable cell without a person', () => {
    expect(canWalkTo(grid, nobody, 0, 0)).toBe(true);
    expect(canWalkTo(grid, (x, y) => x === 0 && y === 0, 0, 0)).toBe(false);
    expect(canWalkTo(grid, nobody, 1, 1)).toBe(false);
  });

  it('run needs both the middle and the landing cell free', () => {
    expect(canRunTo(grid, nobody, 0, 1, DR_RIGHT)).toBe(false); // middle (1,1) blocked
    expect(canRunTo(grid, nobody, 0, 2, DR_RIGHT)).toBe(true);
    expect(canRunTo(grid, (x, y) => x === 2 && y === 2, 0, 2, DR_RIGHT)).toBe(false);
    expect(canRunTo(grid, (x, y) => x === 1 && y === 2, 0, 2, DR_RIGHT)).toBe(false);
  });
});
