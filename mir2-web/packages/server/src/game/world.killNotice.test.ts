// World notices (not Delphi): a boss kill and a top weapon (level need 40+) in the loot go to every player.
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { SCARECROW, STD_SWORD, stdRow } from '../testing/monsterDefs';
import { World } from './world';

const DRAGON = stdRow({ index: 50, name: '屠龙', stdMode: 5, shape: 9, weight: 99, looks: 40, duraMax: 32000, needLevel: 40 });
const BOSS = { ...SCARECROW, name: '沃玛教主' };
const OIL = stdRow({ index: 51, name: '祝福油', stdMode: 0, weight: 1, looks: 1 });

function run(def: typeof SCARECROW, loot: number[], siege = false): string[] {
  const data = makeGameData({ monsters: [SCARECROW, BOSS], stdItems: [STD_SWORD, DRAGON, OIL], exp: TEST_EXP });
  const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data });
  const sent: GameMessage[] = [];
  const p = w.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, { map: '0', x: 10, y: 10, dir: 0 }, (m) => sent.push(m), 0);
  const m = w.createMonster(def, '0', 12, 12, 0, null)!;
  m.isSiegeMonster = siege;
  m.items = loot.map((index, i) => ({ makeIndex: 100 + i, index, dura: 1000, duraMax: 1000 }) as never);
  m.lastHiter = p;
  m.death = true;
  w.die(m, 10);
  return sent.filter((s) => s.ident === SM_SYSMESSAGE).map((s) => decodeString(s.body));
}

describe('kill notices', () => {
  it('a boss kill and a top weapon drop are broadcast; a plain sword is not', () => {
    const out = run(BOSS, [DRAGON.index, STD_SWORD.index]);
    expect(out).toHaveLength(2);
    expect(out[0]).toMatch(/【击杀】Ann .*沃玛教主/);
    expect(out[1]).toMatch(/【宝物】沃玛教主 .*屠龙.*Ann/);
  });

  it('a normal monster: only the top weapon; a siege boss: nothing', () => {
    expect(run(SCARECROW, [STD_SWORD.index])).toEqual([]);
    expect(run(SCARECROW, [DRAGON.index])).toHaveLength(1);
    expect(run(BOSS, [DRAGON.index], true)).toEqual([]);
    expect(run(SCARECROW, [OIL.index])[0]).toMatch(/【宝物】稻草人 .*祝福油/);
  });

  it('a boss kill notice is rate-limited per boss name', () => {
    const data = makeGameData({ monsters: [SCARECROW, BOSS], stdItems: [], exp: TEST_EXP });
    const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data });
    const sent: GameMessage[] = [];
    const p = w.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, { map: '0', x: 10, y: 10, dir: 0 }, (m) => sent.push(m), 0);
    const killBoss = (t: number) => {
      const m = w.createMonster(BOSS, '0', 12, 12, t, null)!;
      m.items = [];
      m.lastHiter = p;
      m.death = true;
      w.die(m, t);
    };
    killBoss(1_000); // first kill: notice
    killBoss(11_000); // within the 30 s window: silent
    killBoss(32_000); // after the window: notice again
    const out = sent.filter((s) => s.ident === SM_SYSMESSAGE).map((s) => decodeString(s.body)).filter((t) => t.startsWith('【击杀】'));
    expect(out).toHaveLength(2);
  });
});

describe('level notices', () => {
  function world() {
    const data = makeGameData({ monsters: [SCARECROW, BOSS], stdItems: [], exp: TEST_EXP });
    const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data });
    const sent: GameMessage[] = [];
    const p = w.enter({ name: 'Ann', account: 'a', job: 1, sex: 1, hair: 3, level: 1 }, { map: '0', x: 10, y: 10, dir: 0 }, (m) => sent.push(m), 0);
    const texts = () => sent.filter((s) => s.ident === SM_SYSMESSAGE).map((s) => decodeString(s.body));
    return { w, p, texts };
  }

  it('only the first of a job to pass a milestone is announced (the highest milestone passed)', () => {
    const { w, p, texts } = world();
    const notice = (w as unknown as { levelNotice(p: unknown, before: number): void }).levelNotice.bind(w);
    p.level = 41;
    notice(p, 34);
    expect(texts()).toEqual(['【升级】Ann 成为第一位达到 40 级的法师！']);
    notice(p, 40); // level 41 again: no new top
    p.level = 45;
    notice(p, 44);
    expect(texts()).toHaveLength(2);
  });
});

describe('kill streak notices', () => {
  it('3+ player kills in a row are announced, and the end of the streak', () => {
    const data = makeGameData({ monsters: [], stdItems: [], exp: TEST_EXP });
    const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data });
    const sent: GameMessage[] = [];
    const who = (name: string, x: number) =>
      w.enter({ name, account: name, job: 0, sex: 1, hair: 3, level: 1 }, { map: '0', x, y: 10, dir: 0 }, (m) => sent.push(m), 0);
    const ann = who('Ann', 5);
    const kill = (dead: ReturnType<typeof who>, by: ReturnType<typeof who> | null) => {
      dead.lastHiter = by;
      dead.death = true;
      w.die(dead, 10);
    };
    kill(who('B', 7), ann);
    kill(who('C', 9), ann);
    kill(who('D', 11), ann);
    kill(ann, who('E', 13));
    const out = sent.filter((s) => s.ident === SM_SYSMESSAGE && s.recog === ann.id).map((s) => decodeString(s.body)).filter((t) => t.startsWith('【连杀】'));
    expect(out).toEqual(['【连杀】Ann 已连续击杀 3 名玩家！', '【连杀】E 终结了 Ann 的 3 连杀！']);
  });
});
