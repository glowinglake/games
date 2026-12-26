// An open map (苍月岛 5, 盟重省 3) is crowded like a dungeon floor when its hunters pass its room: before, open maps were
// never crowded, so a bot that hunted there kept picking spots on that map only (live 2026-12-03: 苍月岛 925 hunters
// for a room of 38, 幻境 3/5/8 5-8 bots).
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { HEN } from '../testing/monsterDefs';
import { World } from '../game/world';
import { BotManager } from './botManager';
import type { BotBrain } from './brain';
import { SPREAD_LOW_GAP, type HuntSpot } from './zones';

describe('crowded open maps', () => {
  it('an open map with more hunters than its room is crowded, so a bot there may pick spots elsewhere', () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [], exp: TEST_EXP,
      mapInfo: parseMapInfo('[5 苍月岛 0]\n[D1 洞穴 0]\n5 50,50 -> D1 10,10\nD1 11,11 -> 5 50,51\n'),
    });
    data.monGen.push({ line: 1, map: '5', x: 20, y: 20, monName: HEN.name, range: 10, count: 40, zenMs: 60_000, missionRate: 0 });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '5', x: 30, y: 30 }, rng: createRng(3), data, db,
      spawnMaps: [], save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    for (let now = 0; now < 200; now += 20) {
      bots.tick(now);
      world.tick(now);
    }
    const [a] = [...(bots as unknown as { online: Map<string, { brain: BotBrain }> }).online.values()].map((e) => e.brain);
    const b = a as unknown as { isFloorCrowded(map: string): boolean; env: { spotLoad: Map<HuntSpot, number>; spots: HuntSpot[] } };
    const s = b.env.spots.find((x) => x.map === '5')!;
    // Room: 40 monsters / 4 = 10 hunters.
    b.env.spotLoad.set(s, 10);
    expect(b.isFloorCrowded('5')).toBe(false);
    b.env.spotLoad.set(s, 11);
    expect(b.isFloorCrowded('5')).toBe(true);
    // Only the spots the bot may hunt count: at level HEN + SPREAD_LOW_GAP + 1 the hens give no room, so nothing keeps it.
    b.env.spotLoad.set(s, 1);
    a.p.level = s.monster.level + SPREAD_LOW_GAP + 1;
    expect(b.isFloorCrowded('5')).toBe(true);
  });
});
