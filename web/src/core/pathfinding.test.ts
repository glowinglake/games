import { describe, expect, it } from 'vitest';
import { buildGrid } from './grid';
import { computeReachable, findPath, type WalkContext } from './pathfinding';

const TERRAIN: Record<string, any> = {
  '.': { id: 'plain', name: '平原', char: '.', moveCost: 1, atkMul: 1, defMul: 1 },
  f: { id: 'forest', name: '树林', char: 'f', moveCost: 2, atkMul: 1, defMul: 1 },
  '#': { id: 'wall', name: '城墙', char: '#', moveCost: 1, atkMul: 1, defMul: 1, blocked: true },
};

function makeGrid(): ReturnType<typeof buildGrid> {
  return buildGrid(
    {
      map: ['.....', '.ff..', '..#..', '.....', '.....'],
      legend: { '.': 'plain', f: 'forest', '#': 'wall' },
    },
    TERRAIN,
  );
}

function context(grid: ReturnType<typeof buildGrid>, occupied: Set<string>): WalkContext {
  const inBounds = (cell: { x: number; y: number }) =>
    cell.x >= 0 && cell.y >= 0 && cell.x < grid.cols && cell.y < grid.rows;
  return {
    grid,
    maxMove: 4,
    // Occupied tiles (allies) may be passed through, but not stopped on.
    canEnter: (cell) =>
      inBounds(cell) && !grid.cells[cell.y][cell.x].blocked,
    canEnd: (cell) => inBounds(cell) && !occupied.has(`${cell.x},${cell.y}`),
    moveCost: (cell) => grid.cells[cell.y][cell.x].moveCost,
  };
}

describe('pathfinding', () => {
  it('respects terrain movement cost', () => {
    const grid = makeGrid();
    const reachable = computeReachable(context(grid, new Set()), { x: 0, y: 0 });
    // (1,1) is forest: entering it costs 2, so it is reachable.
    expect(reachable.has('1,1')).toBe(true);
    // Orthogonal movement only: (0,0)->(1,0)->(2,0)->(2,1) = 1+1+2 = 4.
    expect(reachable.get('2,1')?.cost).toBe(4);
    // (4,4) is 8 steps away -> out of range.
    expect(reachable.has('4,4')).toBe(false);
  });

  it('cannot path through or into a blocked wall', () => {
    const grid = makeGrid();
    const reachable = computeReachable(context(grid, new Set()), { x: 0, y: 0 });
    expect(reachable.has('2,2')).toBe(false);
    expect(findPath(context(grid, new Set()), { x: 0, y: 0 }, { x: 2, y: 2 })).toBeNull();
  });

  it('does not end on an occupied tile but can pass allies', () => {
    const grid = makeGrid();
    const occupied = new Set(['1,0']);
    const reachable = computeReachable(context(grid, occupied), { x: 0, y: 0 });
    expect(reachable.has('1,0')).toBe(false);
    // can still reach (2,0) by passing through (1,0)
    expect(reachable.has('2,0')).toBe(true);
  });

  it('returns shortest path', () => {
    const grid = makeGrid();
    const path = findPath(context(grid, new Set()), { x: 0, y: 0 }, { x: 3, y: 0 });
    expect(path).toHaveLength(3);
    expect(path?.[2]).toEqual({ x: 3, y: 0 });
  });
});
