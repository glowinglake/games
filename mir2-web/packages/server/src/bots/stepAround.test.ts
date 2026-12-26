// Bots that walk the same way: the one behind steps around to a free side cell in the open, and waits as before in a
// 1-cell corridor.
import { describe, expect, it } from 'vitest';
import { parseMap } from '@mir2/shared/map/mapFile';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { World } from '../game/world';
import { BotManager } from './botManager';
import type { BotBrain } from './brain';

function setup(corridor: boolean) {
  const cells: Record<string, { bkImg: number }> = {};
  if (corridor) for (let x = 0; x < 60; x++) for (let y = 0; y < 60; y++) if (y !== 20) cells[`${x},${y}`] = { bkImg: 0x8000 };
  const data = makeGameData({ monsters: [], stdItems: [], exp: TEST_EXP });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60, cells)), home: { map: '0', x: 30, y: 30 }, rng: createRng(3), data, db,
    spawnMaps: [], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: true, playerSpeed: 1.5,
    save: (name, s) => db.saveCharacter(name, s),
  });
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
  let now = 0;
  for (; now < 300; now += 10) {
    bots.tick(now);
    world.tick(now);
  }
  const brains = [...(bots as unknown as { online: Map<string, { brain: BotBrain }> }).online.values()].map((e) => e.brain);
  const [a, b] = brains;
  for (const br of brains) br.p.queue.length = 0;
  a.p.envir.relocate(a.p, 20, 20);
  b.p.envir.relocate(b.p, 21, 20);
  const goal = { map: '0', x: 30, y: 20, near: 0 };
  a.path = Array.from({ length: 10 }, (_, i) => ({ x: 21 + i, y: 20 }));
  (a as unknown as { pathTo: unknown }).pathTo = goal;
  b.path = [];
  return { a, b, goal, now };
}

describe('walkTo: bots in the way', () => {
  it('waits one think, then steps around the bot ahead to a free side cell and goes on along the path', () => {
    const { a, goal, now } = setup(false);
    // First block: the bot ahead may only be mid-step, so wait one think (jamTuning.sideDelay).
    expect(a.walkTo(goal, now + 800)).toBe('moving');
    expect(a.p.queue.length).toBe(0);
    expect(a.walkTo(goal, now + 1_000)).toBe('moving');
    expect(a.p.queue.length).toBe(1);
    const step = a.p.queue[0];
    expect([step.x, step.y]).not.toEqual([21, 20]);
    expect(Math.max(Math.abs(step.x - 22), Math.abs(step.y - 20))).toBe(1); // touches the cell after the blocked one
    // The step lands: the bot is beside the path and goes to path[1] next (no re-plan).
    a.p.queue.length = 0;
    a.p.envir.relocate(a.p, step.x, step.y);
    expect(a.walkTo(goal, now + 1_500)).toBe('moving');
    expect(a.path[0]).toEqual({ x: 22, y: 20 });
    const next = a.p.queue[0];
    expect(Math.max(Math.abs(next.x - step.x), Math.abs(next.y - step.y))).toBeLessThanOrEqual(2);
    expect(a.path.length).toBeGreaterThan(5);
  });

  it('waits in a one-cell corridor, then walks through as before', () => {
    const { a, goal, now } = setup(true);
    for (let i = 0; i < 2; i++) {
      expect(a.walkTo(goal, now + 1_000 + i * 200)).toBe('moving');
      expect(a.p.queue.length).toBe(0);
    }
    expect(a.walkTo(goal, now + 1_600)).toBe('moving');
    expect([a.p.queue[0].x, a.p.queue[0].y]).toEqual([21, 20]);
  });
});
