// The spot load (hunters per spot) must drop when a bot leaves its spot after a town trip. Live 2026-12-03: doShop
// set `spot = null` without setSpot, each town trip left +1 on the old spot, and after 10 hours every floor counted as
// crowded: bots hunted 90 s (CROWDED_RESPOT_MS) and travelled 5-10 min, 6 448 of 8 000 bots in travel.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HEN } from '../testing/monsterDefs';
import { World } from '../game/world';
import { BotManager } from './botManager';
import type { HuntSpot } from './zones';

describe('spot load', () => {
  it('a town trip that ends frees the bot place on its old spot', () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 8, count: 4, zenMs: 60_000, missionRate: 0 }],
      mapInfo: parseMapInfo('[0 比奇省 0]\n'),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(1), data, db,
      spawnMaps: [], save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    for (; now < 200; now += 10) {
      bots.tick(now);
      world.tick(now);
    }
    const p = [...world.players].find((o) => o.bot)!;
    const b = bots.brainOf(p) as unknown as {
      env: { spotLoad: Map<HuntSpot, number>; spots: HuntSpot[] };
      setSpot(s: HuntSpot | null): void;
      shop: unknown[] | null;
      doShop(now: number): void;
    };
    const spot = b.env.spots[0];
    b.setSpot(spot);
    expect(b.env.spotLoad.get(spot)).toBe(1);
    // A town trip with nothing left to do (no merchants here): the bot is done and picks a spot again later.
    p.hp = p.maxHp;
    b.shop = [];
    b.doShop(now);
    expect(b.env.spotLoad.get(spot) ?? 0).toBe(0);
  });
});
