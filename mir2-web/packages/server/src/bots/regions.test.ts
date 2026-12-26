// Walk areas (regions.ts) and routes by (map, area): live 2026-12-02 bots went D602 -> D611 -> D602 for ever, as the
// D611 arrival from D602 (33,40) is an area without the exit to D612.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR } from '../config';
import { loadGameData } from '../data/gameData';
import { Database } from '../db/database';
import { World } from '../game/world';
import { BotManager } from './botManager';
import { GateGraph, type RouteEdge } from './path';
import { areaIn, labelAreas, reachableCells } from './regions';

/** Two 5x5 rooms side by side with a wall between them (x = 5). */
const grid = { width: 11, height: 5, isGridWalkable: (x: number) => x !== 5 };
const edge = (srcMap: string, sx: number, sy: number, dstMap: string, dx: number, dy: number): RouteEdge =>
  ({ srcMap, sx, sy, dstMap, dx, dy }) as RouteEdge;

describe('walk areas', () => {
  it('labels the areas of the gate cells; one area keeps no labels', () => {
    const two = labelAreas(grid, [{ x: 1, y: 1 }, { x: 9, y: 1 }], new Set())!;
    expect(two).not.toBeNull();
    expect(areaIn(two, 11, 5, 0, 0)).not.toBe(areaIn(two, 11, 5, 10, 4));
    // A gate cell on the wall line gets a neighbour's area.
    expect(areaIn(two, 11, 5, 5, 2)).toBeGreaterThanOrEqual(0);
    expect(labelAreas(grid, [{ x: 1, y: 1 }, { x: 2, y: 3 }], new Set())).toBeNull();
  });

  it('a route takes only gates of the area it is in, and a goal in another area of the same map needs gates', () => {
    // Map B: west room (gate back to A at 1,1) and east room (exit to C at 9,1); A has two gates into B.
    const labels = labelAreas(grid, [{ x: 1, y: 1 }, { x: 9, y: 1 }, { x: 2, y: 2 }, { x: 8, y: 2 }], new Set())!;
    const areaAt = (map: string, x: number, y: number): number => (map === 'B' ? areaIn(labels, 11, 5, x, y) : -1);
    const toWest = edge('A', 1, 1, 'B', 2, 2);
    const toEast = edge('A', 3, 3, 'B', 8, 2);
    const gates = [toWest, toEast, edge('B', 1, 1, 'A', 2, 2), edge('B', 9, 1, 'C', 1, 1)];
    const g = new GateGraph(gates, areaAt);
    // From A next to the west entry: by map alone it would take the near gate into the west room (no exit there).
    expect(g.route('A', 'C', undefined, { x: 1, y: 2 })!.map((e) => `${e.srcMap}>${e.dstMap}:${e.dx},${e.dy}`))
      .toEqual(['A>B:8,2', 'B>C:1,1']);
    expect(new GateGraph(gates).route('A', 'C', undefined, { x: 1, y: 2 })![0]).toBe(toWest);
    // In the west room: back out to A, in again through the east entry.
    expect(g.route('B', 'C', undefined, { x: 2, y: 2 })!.length).toBe(3);
    expect(g.apart('B', 2, 2, 8, 2)).toBe(true);
    expect(g.apart('B', 8, 2, 9, 3)).toBe(false);
    expect(g.route('B', 'B', undefined, { x: 2, y: 2 }, undefined, { x: 8, y: 2 })!.map((e) => e.dstMap)).toEqual(['A', 'B']);
    expect(g.route('B', 'B', undefined, { x: 8, y: 2 }, undefined, { x: 9, y: 3 })).toEqual([]);
  });
});

describe('reachable cells', () => {
  it('counts the walkable cells reached from the points (gate cells are walls), else all walkable cells', () => {
    // West room: 5 x 5 = 25 cells; the gate at 1,1 is not counted.
    expect(reachableCells(grid, [{ x: 1, y: 1 }], new Set([1 * 65536 + 1]))).toBe(24);
    expect(reachableCells(grid, [{ x: 1, y: 1 }, { x: 9, y: 1 }], new Set())).toBe(50);
    expect(reachableCells(grid, [], new Set())).toBe(50);
  });
});

const HAVE_DATA = existsSync(path.join(DEFAULT_DATA_DIR, 'Envir', 'MapInfo.txt')) && existsSync(path.join(DEFAULT_MAP_DIR, 'D611.map'));

describe.skipIf(!HAVE_DATA)('routes by area on the real GeeM2 data', () => {
  it('from D602 to D612 no route lands in the D611 33,40 area (it has no exit to D612)', () => {
    const data = loadGameData(DEFAULT_DATA_DIR);
    const db = new Database(':memory:');
    const world = new World({
      loadMap: (n) => parseMap(readFileSync(path.join(DEFAULT_MAP_DIR, `${n}.map`))),
      home: { map: '3', x: 330, y: 330 }, rng: createRng(7), data, db, spawnMaps: [],
      save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 0, wallClock: () => 0 });
    const graph = (bots as unknown as { graph: GateGraph }).graph;
    expect(graph.apart('D611', 33, 40, 58, 69)).toBe(true);
    // At the D602 -> D611 gate (177,33): by map alone that gate is the way; by area it is not.
    const r = graph.route('D602', 'D612', undefined, { x: 177, y: 34 })!;
    expect(r).not.toBeNull();
    expect(r.some((e) => e.dstMap === 'D611' && e.dx === 33 && e.dy === 40)).toBe(false);
    expect(r.at(-1)!.dstMap).toBe('D612');
    // A bot already in the 33,40 area leaves it through a gate first.
    const out = graph.route('D611', 'D612', undefined, { x: 33, y: 40 })!;
    expect(['D602', 'D603']).toContain(out[0].dstMap);
  });
});
