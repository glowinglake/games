import { describe, expect, it } from 'vitest';
import type { MapGate } from '@mir2/shared/game/mapInfo';
import { createRng } from '@mir2/shared/util/rng';
import { makeBotName } from './names';
import { findPath, GateGraph, gateRoute, PATH_CACHE_MAX_CELLS, PATH_CACHE_MAX_GOALS, PathCache, PathSearch, type Cell, type Walkable } from './path';

/** '#' = blocked. */
function grid(rows: string[]): Walkable {
  return {
    width: rows[0].length,
    height: rows.length,
    isWalkable: (x, y) => y >= 0 && y < rows.length && x >= 0 && x < rows[0].length && rows[y][x] !== '#',
  };
}

describe('findPath', () => {
  it('goes around a wall, one cell per step', () => {
    const g = grid([
      '.....',
      '.###.',
      '.#...',
      '.#.#.',
      '.....',
    ]);
    const p = findPath(g, 0, 2, 2, 2)!;
    expect(p.at(-1)).toEqual({ x: 2, y: 2 });
    let prev = { x: 0, y: 2 };
    for (const c of p) {
      expect(Math.max(Math.abs(c.x - prev.x), Math.abs(c.y - prev.y))).toBe(1);
      expect(g.isWalkable(c.x, c.y)).toBe(true);
      prev = c;
    }
  });

  it('stops next to a blocked target with near = 1, and says null when there is no way', () => {
    const g = grid(['...', '.#.', '...']);
    expect(findPath(g, 0, 0, 1, 1, 1)).toEqual([]);
    expect(findPath(g, 0, 0, 1, 1, 0)).toBeNull();
    const walled = grid(['.#.', '.#.', '.#.']);
    expect(findPath(walled, 0, 0, 2, 2)).toBeNull();
  });

  it('gives up after maxNodes', () => {
    const open: Walkable = { width: 1000, height: 1000, isWalkable: () => true };
    const g = { ...open, isWalkable: (x: number) => x !== 500 };
    expect(findPath(g, 0, 0, 999, 0, 0, 100)).toBeNull();
    expect(findPath(open, 0, 0, 999, 999)?.length).toBe(999);
  });
});

describe('PathSearch', () => {
  /** A random maze (seeded): about 1 cell in 3 blocked, the corners open. */
  function maze(seed: number, size: number): Walkable {
    const rng = createRng(seed);
    const rows = Array.from({ length: size }, (_, y) =>
      Array.from({ length: size }, (_, x) => ((x + y === 0 || (x === size - 1 && y === size - 1)) ? '.' : rng.random(3) === 0 ? '#' : '.')).join(''));
    return grid(rows);
  }

  it('run in small pieces finds the same path as one run', () => {
    for (let seed = 1; seed <= 20; seed++) {
      const g = maze(seed, 60);
      const whole = findPath(g, 0, 0, 59, 59, 0, 100_000);
      const s = new PathSearch(g, 0, 0, 59, 59, 0, 100_000);
      let r = s.run(37);
      let pieces = 1;
      while (r === 'more') {
        r = s.run(37);
        pieces++;
      }
      expect(r).toEqual(whole);
      if (whole) expect(pieces).toBeGreaterThan(1);
      expect(s.run(37)).toEqual(r); // a finished search keeps its answer
    }
  });

  it('caps the whole search at maxNodes, over all pieces', () => {
    const g = grid(Array.from({ length: 200 }, () => '.'.repeat(200)));
    const s = new PathSearch(g, 0, 0, 199, 199, 0, 50);
    let r = s.run(20);
    while (r === 'more') r = s.run(20);
    expect(r).toBeNull();
    expect(s.nodes).toBe(50);
  });
});

describe('GateGraph', () => {
  it('routes like gateRoute, built once', () => {
    const gate = (srcMap: string, dstMap: string, sx = 1): MapGate => ({ srcMap, sx, sy: 1, dstMap, dx: 1, dy: 1 });
    const gates = [gate('A', 'B'), gate('B', 'C'), gate('A', 'C', 2), gate('C', 'D'), gate('A', 'A')];
    const graph = new GateGraph(gates);
    for (const to of ['A', 'B', 'C', 'D', 'E']) {
      expect(graph.route('A', to)).toEqual(gateRoute(gates, 'A', to));
      const noDirect = (g: MapGate): boolean => !(g.srcMap === 'A' && g.dstMap === 'C');
      expect(graph.route('A', to, noDirect)).toEqual(gateRoute(gates, 'A', to, noDirect));
    }
    expect(graph.route('A', 'D')!.map((g) => g.dstMap)).toEqual(['C', 'D']);
  });

  it('picks the nearest gate when multiple gates lead to the same destination map', () => {
    const east: MapGate = { srcMap: 'D011', sx: 330, sy: 115, dstMap: 'D012', dx: 337, dy: 104 };
    const west: MapGate = { srcMap: 'D011', sx: 70, sy: 200, dstMap: 'D012', dx: 77, dy: 197 };
    const graph = new GateGraph([east, west]);
    expect(graph.route('D011', 'D012', () => true, { x: 80, y: 210 })).toEqual([west]);
    expect(graph.route('D011', 'D012', () => true, { x: 320, y: 110 })).toEqual([east]);
  });
});

describe('gateRoute', () => {
  const gate = (srcMap: string, dstMap: string, sx = 1): MapGate => ({ srcMap, sx, sy: 1, dstMap, dx: 5, dy: 5 });
  const gates = [gate('0', '1'), gate('1', '0'), gate('1', 'D1'), gate('0', 'D1', 2), gate('D1', 'D2')];

  it('takes the fewest maps, and leaves out the gates canUse refuses', () => {
    expect(gateRoute(gates, '0', '0')).toEqual([]);
    expect(gateRoute(gates, '0', 'D2')).toEqual([gates[3], gates[4]]);
    expect(gateRoute(gates, '0', 'D2', (g) => g !== gates[3])).toEqual([gates[0], gates[2], gates[4]]);
    expect(gateRoute(gates, 'D2', '0')).toBeNull();
  });
});

describe('makeBotName', () => {
  it('makes 1000 different valid names', () => {
    const rng = createRng(7);
    const seen = new Set<string>();
    for (let i = 0; i < 1000; i++) {
      const n = makeBotName(rng, (s) => seen.has(s))!;
      expect([2, 3]).toContain([...n].length);
      seen.add(n);
    }
    expect(seen.size).toBe(1000);
    expect(makeBotName(rng, () => true, 5)).toBeNull();
  });
});

describe('PathCache', () => {
  it('a bot joins a stored path near it; a stored path over a guard cell is dropped', () => {
    const cache = new PathCache();
    const line = Array.from({ length: 30 }, (_, i) => ({ x: 10 + i, y: 5 }));
    cache.add('0', 40, 5, 0, line, { x: 9, y: 5 });
    expect(cache.join('0', 40, 5, 0, 20, 5)?.via).toEqual({ x: 20, y: 5 });
    expect(cache.join('0', 40, 5, 0, 20, 6, 3, new Set([5 * 65536 + 25]))).toBeNull();
    expect(cache.join('0', 40, 5, 0, 20, 6)).toBeNull();
  });

  it('picks one of the stored paths near the bot with the random function (the newest by default)', () => {
    const cache = new PathCache();
    const mk = (y: number): Cell[] => Array.from({ length: 30 }, (_, i) => ({ x: 10 + i, y }));
    cache.add('0', 40, 5, 0, mk(5), { x: 9, y: 5 });
    cache.add('0', 40, 5, 0, mk(6), { x: 9, y: 6 });
    cache.add('0', 40, 5, 0, mk(30), { x: 9, y: 30 }); // too far from the bot
    // newest first: y 30, y 6, y 5
    expect(cache.join('0', 40, 5, 0, 20, 5, 3)?.rest[0].y).toBe(6);
    expect(cache.join('0', 40, 5, 0, 20, 5, 3, new Set(), () => 1)?.rest[0].y).toBe(5);
    const seen = new Set<number>();
    for (let i = 0; i < 2; i++) seen.add(cache.join('0', 40, 5, 0, 20, 5, 3, new Set(), (n) => i % n)!.rest[0].y);
    expect(seen).toEqual(new Set([5, 6]));
  });

  it('holds at most maxGoals goals: the least recently used goal goes, a goal a bot joined stays', () => {
    const cache = new PathCache(4, 3);
    const line = (y: number): Cell[] => Array.from({ length: 30 }, (_, i) => ({ x: 10 + i, y }));
    for (const y of [1, 2, 3]) cache.add('0', 40, y, 0, line(y), { x: 9, y });
    expect(cache.join('0', 40, 1, 0, 20, 1)).not.toBeNull(); // goal y 1 is used again: now the newest
    cache.add('0', 40, 4, 0, line(4), { x: 9, y: 4 });
    expect(cache.size.goals).toBe(3);
    expect(cache.join('0', 40, 2, 0, 20, 2)).toBeNull(); // the oldest unused goal went
    for (const y of [1, 3, 4]) expect(cache.join('0', 40, y, 0, 20, y)).not.toBeNull();
  });

  it('holds at most maxCells cells and counts them right when a goal gets a 5th path or a guard drops a path', () => {
    const cache = new PathCache(2, 100, 100);
    const line = (n: number, y: number): Cell[] => Array.from({ length: n }, (_, i) => ({ x: 10 + i, y }));
    cache.add('0', 40, 1, 0, line(29, 1), { x: 9, y: 1 }); // 30 cells
    cache.add('0', 40, 2, 0, line(29, 2), { x: 9, y: 2 });
    cache.add('0', 40, 3, 0, line(29, 3), { x: 9, y: 3 });
    expect(cache.size).toEqual({ goals: 3, cells: 90, kept: 0 });
    cache.add('0', 40, 4, 0, line(29, 4), { x: 9, y: 4 }); // 120 > 100: goal 1 goes
    expect(cache.size).toEqual({ goals: 3, cells: 90, kept: 0 });
    cache.add('0', 40, 4, 0, line(29, 5), { x: 9, y: 5 }); // a second path for goal 4 (perGoal 2): 120, goal 2 goes
    cache.add('0', 40, 4, 0, line(29, 6), { x: 9, y: 6 }); // a third: the oldest path of goal 4 is dropped
    expect(cache.size).toEqual({ goals: 2, cells: 90, kept: 0 });
    expect(cache.join('0', 40, 4, 0, 20, 6, 0, new Set([6 * 65536 + 20]))).toBeNull(); // the path over a guard cell goes
    expect(cache.size.cells).toBe(60);
  });

  it('never removes kept (seeded) paths, and a bot may join them', () => {
    const cache = new PathCache(4, 1);
    const line = (y: number): Cell[] => Array.from({ length: 30 }, (_, i) => ({ x: 10 + i, y }));
    cache.add('0', 40, 1, 0, line(1), { x: 9, y: 1 }, true);
    for (const y of [2, 3, 4]) cache.add('0', 40, y, 0, line(y), { x: 9, y });
    expect(cache.size).toEqual({ goals: 1, cells: 31, kept: 1 });
    expect(cache.join('0', 40, 1, 0, 20, 1)?.via).toEqual({ x: 20, y: 1 });
  });

  it('has limits that keep the cells of the paths found while playing near 70 MB', () => {
    expect(PATH_CACHE_MAX_GOALS).toBe(12_000);
    expect(PATH_CACHE_MAX_CELLS).toBe(1_500_000);
  });
});
