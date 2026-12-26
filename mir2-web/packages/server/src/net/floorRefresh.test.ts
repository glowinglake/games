// The bot window's 刷怪 tab (floorRefresh.ts): the hero's floor, and the refresh that fills the monster lines of a
// dungeon floor at once. Outside a dungeon floor, for a bot, or for an unknown name it refuses with a message.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { HEN } from '../testing/monsterDefs';
import { World } from '../game/world';
import { heroFloor, refreshFloor } from './floorRefresh';

function setup() {
  const data = makeGameData({
    monsters: [HEN], stdItems: [], exp: TEST_EXP,
    monGen: parseMonGen('D001 30 30 鸡 5 5 5\n0 30 30 鸡 5 3 5\n'),
    mapInfo: parseMapInfo('[D001 蜈蚣洞一层 0]\n[0 比奇省 0]\n'),
  });
  const w = new World({
    loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, spawnMaps: ['D001', '0'],
  });
  const got: GameMessage[] = [];
  const hero = w.enter({ name: '屠夫', account: 'a', job: 1, sex: 0, hair: 1, level: 36 }, { map: 'D001', x: 30, y: 30, dir: 2 }, (m) => got.push(m), 0);
  for (let t = 0; t <= 100; t += 10) w.tick(t);
  const texts = (): string[] => got.filter((m) => m.ident === SM_SYSMESSAGE).map((m) => decodeString(m.body));
  return { w, hero, texts };
}

describe('the 刷怪 tab', () => {
  it('heroFloor tells the floor of an online player: map, title, dungeon, monsters alive / wanted; nothing for a bot or a stranger', () => {
    const { w } = setup();
    expect(heroFloor(w, '屠夫')).toEqual({ name: '屠夫', map: 'D001', title: '蜈蚣洞一层', dungeon: true, alive: 5, wanted: 5 });
    const bot = w.enter({ name: 'Bot', account: '#bots', job: 0, sex: 0, hair: 1, level: 30 }, { map: 'D001', x: 31, y: 30, dir: 2 }, () => {}, 0, true);
    expect(bot.bot).toBe(true);
    expect(heroFloor(w, 'Bot')).toBeNull();
    expect(heroFloor(w, 'Nobody')).toBeNull();
    const out = w.enter({ name: 'Ann', account: 'b', job: 0, sex: 0, hair: 1, level: 30 }, { map: '0', x: 30, y: 30, dir: 2 }, () => {}, 0);
    expect(out.envir.name).toBe('0');
    expect(heroFloor(w, 'Ann')).toMatchObject({ map: '0', title: '比奇省', dungeon: false });
  });

  it('refreshFloor fills the missing monsters of the hero floor at once and tells the player', () => {
    const { w, texts } = setup();
    const hens = [...w.monsters()].filter((m) => m.envir.name === 'D001');
    expect(hens).toHaveLength(5);
    hens[0].death = true;
    hens[1].death = true;
    hens[2].death = true;
    expect(heroFloor(w, '屠夫')?.alive).toBe(2);
    const r = refreshFloor(w, '屠夫', 200);
    expect(r).toEqual({ ok: true, made: 3, message: '已刷新本层怪物：新增 3 只。' });
    expect(heroFloor(w, '屠夫')?.alive).toBe(5);
    expect([...w.monsters()].filter((m) => m.envir.name === '0')).toHaveLength(3); // the other map is not touched
    expect(texts().at(-1)).toBe('已刷新本层怪物：新增 3 只。');
    expect(refreshFloor(w, '屠夫', 300)).toEqual({ ok: true, made: 0, message: '本层怪物已经是满的，不需要刷新。' });
  });

  it('refuses outside a dungeon floor, for a bot, for a stranger, and on a floor without monster lines', () => {
    const { w, texts } = setup();
    w.enter({ name: 'Ann', account: 'b', job: 0, sex: 0, hair: 1, level: 30 }, { map: '0', x: 30, y: 30, dir: 2 }, () => {}, 0);
    expect(refreshFloor(w, 'Ann', 200)).toEqual({ ok: false, made: 0, message: '你不在地下城层，不能刷新怪物。' });
    w.enter({ name: 'Bot', account: '#bots', job: 0, sex: 0, hair: 1, level: 30 }, { map: 'D001', x: 31, y: 30, dir: 2 }, () => {}, 0, true);
    expect(refreshFloor(w, 'Bot', 200).ok).toBe(false);
    expect(refreshFloor(w, 'Nobody', 200).message).toContain('找不到你的角色');
    const empty = w.enter({ name: 'Eve', account: 'c', job: 0, sex: 0, hair: 1, level: 30 }, { map: 'D002', x: 30, y: 30, dir: 2 }, () => {}, 0);
    expect(empty.envir.name).toBe('D002');
    expect(refreshFloor(w, 'Eve', 200)).toEqual({ ok: false, made: 0, message: '本层没有怪物刷新点。' });
    expect(texts()).toEqual([]); // nothing sent to the hero by the refusals of the others
  });
});
