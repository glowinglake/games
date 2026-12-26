// A bot on a cell closed in by gate cells (an escape scroll or a revive can put it there) finds no path, because
// paths never cross gate cells. It must step onto a gate of the pocket, like a player, and not fail for ever.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { World } from '../game/world';
import { BotManager } from './botManager';
import type { BotBrain } from './brain';

function setup() {
  // The 8 cells around (20,20) on map 0 are gates to D1.
  const ring: string[] = [];
  for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) ring.push(`0 ${20 + dx},${20 + dy} -> D1 10,10`);
  const data = makeGameData({
    monsters: [], stdItems: [], exp: TEST_EXP,
    mapInfo: parseMapInfo(['[0 比奇省 0]', '[D1 洞穴 0]', ...ring, 'D1 5,5 -> 0 40,40'].join('\n') + '\n'),
  });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(3), data, db,
    spawnMaps: [], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: true, playerSpeed: 1.5,
    save: (name, s) => db.saveCharacter(name, s),
  });
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
  let now = 0;
  for (; now < 300; now += 10) {
    bots.tick(now);
    world.tick(now);
  }
  const [a] = [...(bots as unknown as { online: Map<string, { brain: BotBrain }> }).online.values()].map((e) => e.brain);
  a.p.queue.length = 0;
  if (a.p.envir.name !== '0') world.spaceMove(a.p, '0', 20, 20, now);
  else a.p.envir.relocate(a.p, 20, 20);
  return { a, world, now };
}

describe('walkTo in a pocket closed by gate cells', () => {
  it('steps onto a gate of the pocket instead of failing', () => {
    const { a, now } = setup();
    expect([a.p.envir.name, a.p.x, a.p.y]).toEqual(['0', 20, 20]);
    expect(a.walkTo({ map: '0', x: 50, y: 50, near: 2 }, now + 1_000)).toBe('moving');
    expect(a.p.queue.length).toBe(1);
    const step = a.p.queue[0];
    expect(Math.max(Math.abs(step.x - 20), Math.abs(step.y - 20))).toBe(1);
  });
});
