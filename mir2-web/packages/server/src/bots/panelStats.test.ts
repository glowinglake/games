// The bot panel's floor stats in BotManager.stats(): kill EXP per hour, reachable cells, bot and monster density,
// monster level; maps with monsters but no bots get a row too.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HEN, stdRow } from '../testing/monsterDefs';
import { World } from '../game/world';
import { BotManager } from './botManager';

describe('bot panel floor stats', () => {
  it('reports EXP per hour, cells, densities and monster level per map', () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
      monGen: [{ line: 1, map: 'D1', x: 10, y: 10, monName: HEN.name, range: 5, count: 4, zenMs: 60_000, missionRate: 0 }],
      mapInfo: parseMapInfo('[0 比奇省 0]\n[D1 鸡窝 0]\n0 33,30 -> D1 10,10\nD1 11,11 -> 0 30,31\n'),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(20, 20)), home: { map: '0', x: 5, y: 5 }, rng: createRng(1), data, db,
      spawnMaps: ['0', 'D1'], save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 0, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 100;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(1_000);
    world.recordKillExp('D1', 600, 400);
    step(120_000);
    world.recordKillExp('D1', 600, 400);
    step(1_000);
    const s = bots.stats();
    const d1 = s.maps.find((m) => m.map === 'D1')!;
    expect(d1).toBeDefined();
    expect(d1.count).toBe(0);
    expect(d1.mons).toBe(4);
    expect(d1.monLevel).toBe(HEN.level);
    expect(d1.monLevelMax).toBe(HEN.level);
    // 20 x 20 map, every cell walkable but the gate (11,11).
    expect(d1.cells).toBe(399);
    expect(d1.monDensity).toBe(Math.round((4 * 1000 * 100) / 399) / 100);
    // 1 200 EXP in about 2 minutes since the first sample: about 36 000 per hour (both kills fall in the window).
    expect(d1.expHr).toBeGreaterThan(30_000);
    expect(d1.expHr).toBeLessThan(40_000);
    expect(d1.botExpHr).toBe(Math.round((d1.expHr * 2) / 3));
    expect(s.expHr).toBe(d1.expHr);
    expect(d1.kills5m).toBe(2);
    expect(s.kills5m).toBe(2);
    // 6 minutes later both kills are out of the 5-minute window.
    step(360_000);
    expect(bots.stats().maps.find((m) => m.map === 'D1')!.kills5m).toBe(0);
  });

  it('counts the rare items of the online players and on the ground, by name', () => {
    const tulong = stdRow({ index: 900, name: '屠龙', stdMode: 5, need: 0, needLevel: 40, price: 50_000, duraMax: 30_000 });
    const ring = stdRow({ index: 901, name: '圣战戒指', stdMode: 22, need: 0, needLevel: 35, price: 40_000, duraMax: 9_000 });
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS, tulong, ring], exp: TEST_EXP, monGen: [],
      mapInfo: parseMapInfo('[0 比奇省 0]\n'),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(20, 20)), home: { map: '0', x: 5, y: 5 }, rng: createRng(1), data, db,
      spawnMaps: [], save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    for (; now < 300; now += 10) {
      bots.tick(now);
      world.tick(now);
    }
    const p = [...world.players].find((o) => o.bot)!;
    const ui = (index: number, mi: number) => ({ makeIndex: mi, index, dura: 1000, duraMax: 1000 });
    p.bag.push(ui(900, 8001), ui(901, 8002));
    p.storage.push(ui(901, 8003));
    world.envir('0').addItem({
      id: 1, x: 15, y: 15, name: '屠龙', looks: 0, count: 1, owner: null, dropper: null, dropTick: now, addTime: now,
      item: ui(900, 8004),
    }, 15, 15, now);
    const rare = bots.stats().rare;
    expect(rare).toEqual([
      { name: '屠龙', kind: 'top', total: 2, worn: 0, bag: 1, storage: 0, ground: 1 },
      { name: '圣战戒指', kind: 'jewelry', total: 2, worn: 0, bag: 1, storage: 1, ground: 0 },
    ]);
  });
});
