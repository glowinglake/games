import { describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { PathCache, type Walkable } from './path';
import { buildMapSectors, pickSector, SECTOR_COOLDOWN_MS, SECTOR_GOAL_NEAR, seedTownHighways } from './sectors';

function openGrid(width: number, height: number, wall: (x: number, y: number) => boolean = () => false): Walkable {
  return {
    width,
    height,
    isWalkable: (x, y) => x >= 0 && y >= 0 && x < width && y < height && !wall(x, y),
  };
}

describe('Floor sectors (buildMapSectors & pickSector)', () => {
  it('partitions a wide dungeon floor into reachable sectors, flags gate sectors, and separates disconnected wings', () => {
    // 200x200 map split vertically by a wall at x = 100 into left (0..99) and right (101..199) components.
    const grid = openGrid(200, 200, (x) => x === 100);
    const gates = [{ x: 10, y: 180 }, { x: 150, y: 150 }];
    const gateSet = new Set(gates.map((g) => g.y * 65536 + g.x));
    const ms = buildMapSectors('D001', grid, gates, gateSet);

    expect(ms.sectors.length).toBeGreaterThanOrEqual(8);
    const leftComp = ms.componentAt(10, 180);
    const rightComp = ms.componentAt(150, 150);
    expect(leftComp).toBeGreaterThanOrEqual(0);
    expect(rightComp).toBeGreaterThanOrEqual(0);
    expect(leftComp).not.toBe(rightComp);

    // Every sector anchor is walkable and not on a gate tile.
    for (const s of ms.sectors) {
      expect(grid.isWalkable(s.ax, s.ay)).toBe(true);
      expect(gateSet.has(s.ay * 65536 + s.ax)).toBe(false);
    }

    // Entrance sector near (10, 180) is flagged nearGate; far top-left sector is not.
    const nearEntrance = ms.sectors.find((s) => s.component === leftComp && s.ax < 80 && s.ay >= 160)!;
    const farWing = ms.sectors.find((s) => s.component === leftComp && s.ax < 80 && s.ay < 80)!;
    expect(nearEntrance.nearGate).toBe(true);
    expect(farWing.nearGate).toBe(false);

    // Bot entering at (10, 180) only picks sectors in leftComp and avoids the near-gate entrance sector.
    const rng = createRng(1);
    const picked = pickSector({
      mapSectors: ms,
      spot: { x: 100, y: 100, range: 200 },
      here: { x: 10, y: 180 },
      botName: '测试甲',
      sectorLoad: () => 0,
      visitedAt: () => Number.NEGATIVE_INFINITY,
      now: 100_000,
      pick: (n) => rng.random(n),
    })!;
    expect(picked.component).toBe(leftComp);
    expect(picked.nearGate).toBe(false);
  });

  it('spreads many bots entering the same gate evenly across off-gate sectors on a 400x400 floor', () => {
    const grid = openGrid(400, 400);
    const gates = [{ x: 149, y: 364 }, { x: 30, y: 328 }];
    const gateSet = new Set(gates.map((g) => g.y * 65536 + g.x));
    const ms = buildMapSectors('D001', grid, gates, gateSet);

    const load = new Map<string, number>();
    const rng = createRng(7);
    const chosen: { ax: number; ay: number; nearGate: boolean }[] = [];
    for (let i = 0; i < 40; i++) {
      const s = pickSector({
        mapSectors: ms,
        spot: { x: 200, y: 200, range: 200 },
        here: { x: 149, y: 364 },
        botName: `行者${i}`,
        sectorLoad: (id) => load.get(id) ?? 0,
        visitedAt: () => Number.NEGATIVE_INFINITY,
        now: 10_000,
        pick: (n) => rng.random(n),
      })!;
      load.set(s.id, (load.get(s.id) ?? 0) + 1);
      chosen.push(s);
    }

    // Bots reach both top half (ay < 180) and right half (ax > 220), and stay away from gate sectors.
    expect(chosen.some((s) => s.ay < 180)).toBe(true);
    expect(chosen.some((s) => s.ax > 220)).toBe(true);
    expect(chosen.filter((s) => s.nearGate).length).toBe(0);
    // Spread evenly across all off-gate 80x80 sectors (no sector gets piled with 10+ bots).
    expect(load.size).toBeGreaterThanOrEqual(15);
    expect(Math.max(...load.values())).toBeLessThanOrEqual(4);
  });

  it('rotates away from recently visited sectors and prefers unvisited rooms', () => {
    const grid = openGrid(200, 200);
    const ms = buildMapSectors('D002', grid, [{ x: 10, y: 10 }], new Set([10 * 65536 + 10]));
    const rng = createRng(3);
    const visited = new Map<string, number>();
    let cur = ms.sectors.find((s) => !s.nearGate)!;
    const seen = new Set<string>([cur.id]);

    for (let step = 0; step < 5; step++) {
      const now = 100_000 + step * 15_000;
      visited.set(cur.id, now);
      const next = pickSector({
        mapSectors: ms,
        spot: { x: 100, y: 100, range: 200 },
        here: { x: cur.ax, y: cur.ay },
        botName: '探险者',
        sectorLoad: () => 0,
        visitedAt: (id) => visited.get(id) ?? Number.NEGATIVE_INFINITY,
        now,
        pick: (n) => rng.random(n),
        excludeId: cur.id,
      })!;
      expect(next.id).not.toBe(cur.id);
      seen.add(next.id);
      cur = next;
    }
    // 5 rotations visit at least 5 distinct sectors before revisiting any within SECTOR_COOLDOWN_MS.
    expect(seen.size).toBeGreaterThanOrEqual(5);
    expect(SECTOR_COOLDOWN_MS).toBeGreaterThan(60_000);
  });

  it('pre-seeds PathCache with shortest paths from entrance gates to far sector hubs', () => {
    const grid = openGrid(300, 300);
    const gate = { x: 280, y: 20 };
    const gateSet = new Set([gate.y * 65536 + gate.x]);
    const cache = new PathCache(6);
    const ms = buildMapSectors('D012', grid, [gate], gateSet, [], undefined, cache);
    const far = ms.sectors.find((s) => s.ax < 80 && s.ay > 200)!;
    expect(far).toBeDefined();
    // Instant PathCache hit right from the entrance gate with zero A* needed.
    const joined = cache.join('D012', far.hx, far.hy, SECTOR_GOAL_NEAR, gate.x, gate.y, 3);
    expect(joined).not.toBeNull();
    const last = joined!.rest.at(-1)!;
    expect(Math.max(Math.abs(last.x - far.hx), Math.abs(last.y - far.hy))).toBeLessThanOrEqual(SECTOR_GOAL_NEAR);
    // Many small sectors share one hub (the cached commute target).
    expect(new Set(ms.sectors.map((s) => `${s.hx}:${s.hy}`)).size).toBeLessThan(ms.sectors.length / 4);
  });

  it('pre-seeds gate-to-gate highways in PathCache and resolves sectorAt(x, y)', () => {
    const grid = openGrid(200, 200);
    const gateA = { x: 10, y: 10 };
    const gateB = { x: 185, y: 185 };
    const gateSet = new Set([gateA.y * 65536 + gateA.x, gateB.y * 65536 + gateB.x]);
    const cache = new PathCache(6);
    const ms = buildMapSectors('D504', grid, [gateA, gateB], gateSet, [], undefined, cache);
    const highway = cache.join('D504', gateB.x, gateB.y, 0, gateA.x, gateA.y, 4);
    expect(highway).not.toBeNull();
    expect(highway!.rest.at(-1)).toEqual(gateB);
    const sec = ms.sectorAt(100, 100);
    expect(sec).not.toBeNull();
    expect(sec!.nearGate).toBe(false);
  });

  it('seedTownHighways pre-seeds open-world town-to-dungeon gate paths around walls', () => {
    // Wall at x = 80 with a gap at y = 10..15; town start at (20, 100), dungeon gate at (170, 100).
    const grid = openGrid(200, 200, (x, y) => x === 80 && (y < 10 || y > 15));
    const start = { x: 20, y: 100 };
    const gate = { x: 170, y: 100 };
    const gateSet = new Set([gate.y * 65536 + gate.x]);
    const cache = new PathCache(6);
    seedTownHighways('5', grid, [start], [gate], gateSet, cache);
    const hit = cache.join('5', gate.x, gate.y, 0, start.x, start.y, 4);
    expect(hit).not.toBeNull();
    expect(hit!.rest.at(-1)).toEqual(gate);
  });
});
