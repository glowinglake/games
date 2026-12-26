import { describe, expect, it } from 'vitest';
import { U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_DELITEMS, SM_ITEMSHOW, SM_NOWDEATH, SM_WEIGHTCHANGED } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HALF_ORC, STD_CANDLE, STD_CLOTH_M, STD_POTION_HP, STD_SWORD } from '../testing/monsterDefs';
import type { CharacterState } from './player';
import { MAKE_INDEX_BLOCK, REVIVE_HP, World, type WorldOptions } from './world';

const data = makeGameData({ monsters: [HALF_ORC], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });
const bob: CharacterState = { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 };

function makeWorld(o: Partial<WorldOptions> = {}): World {
  return new World({ loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 20, y: 20 }, rng: createRng(7), data, ...o });
}

function run(w: World, from: number, to: number): number {
  for (let t = from; t <= to; t += 10) w.tick(t);
  return to;
}

describe('starter items and MakeIndex blocks', () => {
  it('a new man gets candle, small HP potion, wooden sword and the male cloth (ObjBase.pas:16400-16427)', () => {
    const w = makeWorld();
    expect(w.starterItems(0).map((u) => [data.stdByIndex.get(u.index)?.name, u.dura, u.duraMax])).toEqual([
      ['蜡烛', 8000, 8000], ['金创药(小量)', 1, 1], ['木剑', 4000, 4000], ['布衣(男)', 5000, 5000],
    ]);
    expect(data.stdByIndex.get(w.starterItems(1)[3].index)?.name).toBe('布衣(女)');
  });

  it('takes MakeIndexes from reserved blocks of 1000', () => {
    const blocks: number[] = [];
    let seq = 500;
    const w = makeWorld({
      reserveMakeIndexes: (n) => {
        blocks.push(n);
        seq += n;
        return seq - n + 1;
      },
    });
    expect([w.nextMakeIndex(), w.nextMakeIndex()]).toEqual([501, 502]);
    for (let i = 0; i < MAKE_INDEX_BLOCK - 2; i++) w.nextMakeIndex();
    expect([w.nextMakeIndex(), blocks]).toEqual([1501, [1000, 1000]]);
  });
});

describe('death and revival (ObjBase.pas:20765-21071, UsrEngn.pas:576-607)', () => {
  it('a dead human player keeps the whole bag, worn items and gold; the save says HP 0', () => {
    const w = makeWorld();
    const viewer: GameMessage[] = [];
    const got: GameMessage[] = [];
    const p = w.enter({ ...bob, gold: 77, bag: [item(1, STD_POTION_HP), item(2, STD_CANDLE)], useItems: [item(3, STD_CLOTH_M), item(4, STD_SWORD)] },
      { map: '0', x: 40, y: 40, dir: 0 }, (m) => got.push(m), 0);
    w.enter({ ...bob, name: 'Eve' }, { map: '0', x: 43, y: 40, dir: 0 }, (m) => viewer.push(m), 0);
    run(w, 0, 1100);
    viewer.length = 0;
    got.length = 0;
    p.hp = 0;
    run(w, 1110, 1400);
    expect(p.death).toBe(true);
    expect(viewer.some((m) => m.ident === SM_ITEMSHOW)).toBe(false);
    expect(got.some((m) => m.ident === SM_DELITEMS || m.ident === SM_WEIGHTCHANGED)).toBe(false);
    const s = w.snapshot(p);
    expect([s.hp, s.gold, s.bag.map((u) => u.makeIndex), s.useItems[U_DRESS]?.makeIndex, s.useItems[U_WEAPON]?.makeIndex])
      .toEqual([0, 77, [1, 2], 3, 4]);
  });

  it('a dead bot drops ~20% of bag items randomly and notifies viewers (SM_ITEMSHOW before SM_NOWDEATH) and owner (SM_DELITEMS + SM_WEIGHTCHANGED)', () => {
    const w = makeWorld();
    const viewer: GameMessage[] = [];
    const got: GameMessage[] = [];
    const bag = Array.from({ length: 40 }, (_, i) => item(i + 1, i % 2 === 0 ? STD_POTION_HP : STD_CANDLE));
    const p = w.enter({ ...bob, bag, useItems: [item(100, STD_CLOTH_M), item(101, STD_SWORD)] },
      { map: '0', x: 40, y: 40, dir: 0 }, (m) => got.push(m), 0, true);
    w.enter({ ...bob, name: 'Eve' }, { map: '0', x: 43, y: 40, dir: 0 }, (m) => viewer.push(m), 0);
    run(w, 0, 1100);
    viewer.length = 0;
    got.length = 0;
    p.hp = 0;
    run(w, 1110, 1400);
    expect(p.death).toBe(true);
    const dropped = 40 - p.bag.length;
    expect(dropped).toBeGreaterThan(0);
    expect(dropped).toBeLessThan(20);
    const shows = viewer.filter((m) => m.ident === SM_ITEMSHOW);
    expect(shows).toHaveLength(dropped);
    expect(viewer.findIndex((m) => m.ident === SM_ITEMSHOW)).toBeLessThan(viewer.findIndex((m) => m.ident === SM_NOWDEATH));
    const i = got.findIndex((m) => m.ident === SM_DELITEMS);
    expect(i).toBeGreaterThanOrEqual(0);
    expect(got[i].series).toBe(dropped);
    expect(got[i + 1].ident).toBe(SM_WEIGHTCHANGED);
    expect(got.filter((m) => m.ident === SM_DELITEMS)).toHaveLength(1);
    const s = w.snapshot(p);
    expect([s.useItems[U_DRESS]?.makeIndex, s.useItems[U_WEAPON]?.makeIndex]).toEqual([100, 101]);
  });

  it('with MIR2_DIE_DROP_BAG off even a bot keeps its whole bag', () => {
    const w = makeWorld({ dieDropBag: false });
    const got: GameMessage[] = [];
    const bag = Array.from({ length: 20 }, (_, i) => item(i + 1, STD_POTION_HP));
    const p = w.enter({ ...bob, bag }, { map: '0', x: 40, y: 40, dir: 0 }, (m) => got.push(m), 0, true);
    got.length = 0;
    p.hp = 0;
    run(w, 0, 300);
    expect([p.death, p.bag.length]).toEqual([true, 20]);
    expect(got.some((m) => m.ident === SM_DELITEMS || m.ident === SM_WEIGHTCHANGED)).toBe(false);
  });

  it('a character saved dead enters at the home point +-2 with HP 14; MP, exp and level stay', () => {
    const w = makeWorld();
    for (let i = 0; i < 20; i++) {
      const p = w.enter({ ...bob, name: `Dead${i}`, hp: 0, mp: 3, exp: 9, level: 1 }, { map: '0', x: 60, y: 60, dir: 0 }, () => {}, 0);
      expect(Math.abs(p.x - 20) <= 2 && Math.abs(p.y - 20) <= 2).toBe(true);
      expect([p.death, p.hp, p.mp, p.exp]).toEqual([false, REVIVE_HP, 3, 9]);
      w.leave(p);
    }
  });
});
