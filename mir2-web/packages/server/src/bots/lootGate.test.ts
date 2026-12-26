// Bots never walk onto a gate cell to pick up an item (live 2026-12-03: a drop on the 幻境六层 tunnel gate sent 10-24
// bots H006 -> H007 -> H006 for ever: each step onto it was a map move, and the item stayed there).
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

describe('bot loot and gates', () => {
  it('picks up a drop next to it, but not one on a gate cell', () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 8, count: 1, zenMs: 60_000, missionRate: 0 }],
      mapInfo: parseMapInfo('[0 比奇省 0]\n[D1 鸡窝 0]\n0 33,30 -> D1 10,10\nD1 11,11 -> 0 30,31\n'),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(1), data, db,
      spawnMaps: [], save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const maps = new Set<string>();
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 10;
        bots.tick(now);
        world.tick(now);
        for (const p of world.players) if (p.bot) maps.add(p.envir.name);
      }
    };
    step(200);
    const b = [...world.players].find((p) => p.bot)!;
    world.spaceMove(b, '0', 30, 30, now);
    maps.clear();
    const pot = ALL_TEST_ITEMS.find((i) => i.stdMode === 0 && i.shape === 0)!;
    const drop = (id: number, x: number, y: number) => world.envir('0').addItem({
      id, x, y, name: pot.name, looks: pot.looks, count: 1, owner: null, dropper: null, dropTick: now, addTime: now,
      item: { makeIndex: id, index: pot.index, dura: pot.duraMax, duraMax: pot.duraMax },
    }, x, y, now);
    drop(7001, 33, 30); // the gate cell
    drop(7002, 27, 30);
    step(8_000);
    expect(b.bag.some((u) => u.makeIndex === 7002)).toBe(true);
    expect(b.bag.some((u) => u.makeIndex === 7001)).toBe(false);
    expect([...maps]).toEqual(['0']);
  });
});
