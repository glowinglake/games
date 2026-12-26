// The minimap's monster dots (mapDots.ts): the living wild monsters of one map, without guards or pets.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { World } from '../game/world';
import { TEST_EXP } from '../testing/fakeContext';
import { HEN } from '../testing/monsterDefs';
import { bossStatus, monsterDots } from './mapDots';

describe('monsterDots', () => {
  it('gives the living wild monsters of the map only, and nothing for a map that is not loaded', () => {
    const data = makeGameData({
      monsters: [HEN, { ...HEN, name: '大刀侍卫', race: 11 }], stdItems: [], exp: TEST_EXP,
      mapInfo: parseMapInfo('[0 比奇省 0]\n[D001 蜈蚣洞一层 0]\n'),
    });
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, spawnMaps: [],
    });
    const spawn = (name: string, map: string, x: number, y: number) => w.spawnTestMonster(name, map, x, y, 0)!;
    spawn('鸡', '0', 10, 11);
    spawn('鸡', '0', 20, 21);
    spawn('鸡', 'D001', 5, 5);
    spawn('大刀侍卫', '0', 30, 31);
    const pet = spawn('鸡', '0', 40, 41);
    const dead = spawn('鸡', '0', 50, 51);
    pet.master = dead;
    dead.death = true;
    expect(monsterDots(w, '0')).toEqual([[10, 11], [20, 21]]);
    expect(monsterDots(w, 'D001')).toEqual([[5, 5]]);
    expect(monsterDots(w, 'nosuch')).toEqual([]);
  });
});

describe('bossStatus', () => {
  it('counts the living bosses of an area and, when some are dead, the time until the zen time refills the line', () => {
    const data = makeGameData({
      monsters: [{ ...HEN, name: '尸王' }, { ...HEN, name: '虹魔猪卫' }], stdItems: [], exp: TEST_EXP,
      mapInfo: parseMapInfo('[D001 蜈蚣洞一层 0]\n'),
      monGen: parseMonGen('D001 30 30 尸王 3 1 10\nD001 50 50 虹魔猪卫 3 3 5\n'),
    });
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: 'D001', x: 20, y: 20 }, rng: createRng(1), data, spawnMaps: ['D001'],
    });
    // Before the first spawn visit nothing is alive, and it can come at any moment.
    expect(bossStatus(w, 'D001', 0).map((b) => [b.name, b.alive, b.respawnMs])).toEqual([['尸王', 0, 0], ['虹魔猪卫', 0, 0]]);
    for (let t = 0; t <= 100; t += 10) w.tick(t);
    expect(bossStatus(w, 'D001', 100).map((b) => [b.name, b.alive, b.respawnMs])).toEqual([['尸王', 1, undefined], ['虹魔猪卫', 3, undefined]]);
    const all = [...w.monsters()];
    all.find((m) => m.name === '尸王')!.death = true;
    all.find((m) => m.name === '虹魔猪卫')!.death = true;
    const [king, guard] = bossStatus(w, 'D001', 100);
    const startTick = (name: string) => w.spawner!.gens.find((g) => g.entry.monName === name)!.startTick!;
    expect([king.alive, king.respawnMs]).toEqual([0, startTick('尸王') + 10 * 60_000 - 100]);
    expect([guard.alive, guard.respawnMs]).toEqual([2, startTick('虹魔猪卫') + 5 * 60_000 - 100]);
  });
});
