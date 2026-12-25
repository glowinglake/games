import { describe, expect, it } from 'vitest';
import {
  attackRangeCells,
  buildGrid,
  chebyshev,
  lineBetween,
  neighbors8,
  ring,
} from './grid';
import type { TerrainDef } from './types';

const PLAIN: TerrainDef = {
  id: 'plain',
  name: '平原',
  char: '.',
  moveCost: 1,
  atkMul: 1,
  defMul: 1,
};
const FOREST: TerrainDef = {
  id: 'forest',
  name: '树林',
  char: 'f',
  moveCost: 1,
  atkMul: 1,
  defMul: 1,
};
const WALL: TerrainDef = {
  id: 'wall',
  name: '城墙',
  char: '#',
  moveCost: 1,
  atkMul: 1,
  defMul: 1,
  blocked: true,
};
const BY_CHAR = { '.': PLAIN, f: FOREST, '#': WALL };

describe('grid', () => {
  const grid = buildGrid(
    {
      map: ['....', '.ff.', '..##', '....'],
      legend: { '.': 'plain', f: 'forest', '#': 'wall' },
    },
    BY_CHAR,
  );

  it('parses map rows into terrain cells', () => {
    expect(grid.cols).toBe(4);
    expect(grid.rows).toBe(4);
    expect(grid.cells[1][1].id).toBe('forest');
    expect(grid.cells[2][2].id).toBe('wall');
  });

  it('chebyshev distance treats diagonals as 1', () => {
    expect(chebyshev({ x: 0, y: 0 }, { x: 1, y: 1 })).toBe(1);
    expect(chebyshev({ x: 0, y: 0 }, { x: 3, y: 0 })).toBe(3);
  });

  it('8 neighbours', () => {
    expect(neighbors8({ x: 1, y: 1 })).toHaveLength(8);
  });

  it('ring(1..2) covers every tile except the centre in a 4x4 map', () => {
    const cells = ring(grid, { x: 1, y: 1 }, 1, 2);
    expect(cells).toHaveLength(15);
    expect(cells.every((cell) => chebyshev(cell, { x: 1, y: 1 }) >= 1)).toBe(true);
  });

  it('melee range respects 4 vs 8 directions', () => {
    const four = attackRangeCells(grid, { x: 1, y: 1 }, 1, 1, 4);
    const eight = attackRangeCells(grid, { x: 1, y: 1 }, 1, 1, 8);
    expect(four).toHaveLength(4);
    expect(eight).toHaveLength(8);
    // archers cannot attack adjacent tiles
    const archer = attackRangeCells(grid, { x: 1, y: 1 }, 2, 2, 8);
    expect(archer.some((cell) => chebyshev(cell, { x: 1, y: 1 }) === 1)).toBe(false);
  });

  it('lineBetween is inclusive of the goal and excludes the origin', () => {
    const line = lineBetween({ x: 0, y: 0 }, { x: 3, y: 0 });
    expect(line).toEqual([
      { x: 1, y: 0 },
      { x: 2, y: 0 },
      { x: 3, y: 0 },
    ]);
  });
});
