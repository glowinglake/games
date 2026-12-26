import { describe, expect, it } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { CM_HEAVYHIT, ET_PILESTONES, SM_ADDITEM, SM_DURACHANGE, SM_HEAVYHIT, SM_SHOWEVENT } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { stdRow } from '../testing/monsterDefs';
import { clientHitXY } from './actions';
import type { Creature } from './creature';
import { Envir } from './envir';
import { PICKAXE_SHAPE } from './mining';
import { Player } from './player';

const STD_PICKAXE = stdRow({ index: 87, name: '鹤嘴锄', stdMode: 6, shape: PICKAXE_SHAPE, duraMax: 10000, weight: 8 });
const STD_COPPER = stdRow({ index: 129, name: '铜矿', stdMode: 43, duraMax: 10000, weight: 10 });
const STD_SILVER = stdRow({ index: 131, name: '银矿', stdMode: 43, duraMax: 10000, weight: 10 });
const STD_IRON = stdRow({ index: 130, name: '铁矿', stdMode: 43, duraMax: 10000, weight: 10 });
const STD_GOLD = stdRow({ index: 132, name: '金矿', stdMode: 43, duraMax: 10000, weight: 10 });
const STD_BLACK_IRON = stdRow({ index: 178, name: '黑铁矿石', stdMode: 43, duraMax: 10000, weight: 10 });

const mineMapInfo = parseMapInfo('[D401 废矿入口 0] DARK MINE\n');
const mineData = Object.assign(
  makeGameData({ monsters: [], stdItems: [STD_PICKAXE, STD_COPPER, STD_SILVER, STD_IRON, STD_GOLD, STD_BLACK_IRON], exp: TEST_EXP }),
  { mapInfo: mineMapInfo },
);

describe('Mining (PileStones / MakeMine ObjBase.pas:8822-8849, 21881-21925, 24351-24420)', () => {
  it('striking a wall on a MINE map with equipped pickaxe spawns rock pile, rolls ore and wears pickaxe', () => {
    const envir = new Envir<Creature>('D401', walkGridFromMap(parseMap(buildMapBytes(20, 20, { '10,9': { bkImg: 0x8000 } }))));
    const useItems = new Array(13).fill(null);
    useItems[U_WEAPON] = { makeIndex: 77, index: STD_PICKAXE.index, dura: 10000, duraMax: 10000 };
    const sent: GameMessage[] = [];
    const p = new Player(
      1,
      { name: 'Miner', account: 'm', job: 0, sex: 0, hair: 3, level: 10, useItems },
      envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => mineData.stdByIndex.get(i),
    );
    envir.add(p);
    // RNG: veinCount=50, hitRate(4)=0, mineRate(12)=0, oreRoll=50 -> 黑铁矿石, duraRoll=4000 (+3000=7000), addDura(20)=1, wear(15)=5 (+5=10)
    const ctx = fakeContext(scriptedRng([49, 0, 0, 50, 4000, 1, 5]), mineData);

    const res = clientHitXY(ctx, p, { ident: CM_HEAVYHIT, x: 10, y: 10, dir: 0, deliverAt: 0, late: false }, 1000);
    expect(res).toEqual({ ok: true, delay: 0 });
    expect(ctx.events).toHaveLength(1);
    expect(ctx.events[0]).toMatchObject({ type: ET_PILESTONES, x: 10, y: 10 });
    expect(p.bag).toHaveLength(1);
    expect([p.bag[0]!.index, p.bag[0]!.dura]).toEqual([STD_BLACK_IRON.index, 7000]);
    expect(p.useItems[U_WEAPON]!.dura).toBe(9990);
    expect(sent.some((m) => m.ident === SM_ADDITEM)).toBe(true);
    expect(sent.some((m) => m.ident === SM_DURACHANGE && m.recog === 9990)).toBe(true);
    const hitRef = ctx.refs.find((r) => r.m.ident === SM_HEAVYHIT)!;
    expect(decodeString(hitRef.m.body)).toBe('1');
    void SM_SHOWEVENT;
  });

  it('TEST ONLY: a lucky miner (e2e hook) skips the 1/4 hit and 1/12 ore rolls', () => {
    const envir = new Envir<Creature>('D401', walkGridFromMap(parseMap(buildMapBytes(20, 20, { '10,9': { bkImg: 0x8000 } }))));
    const useItems = new Array(13).fill(null);
    useItems[U_WEAPON] = { makeIndex: 77, index: STD_PICKAXE.index, dura: 10000, duraMax: 10000 };
    const p = new Player(
      1,
      { name: 'Miner', account: 'm', job: 0, sex: 0, hair: 3, level: 10, useItems },
      envir, 10, 10, 0, () => {}, 0, (i) => mineData.stdByIndex.get(i),
    );
    envir.add(p);
    p.testLuckyMiner = true;
    // RNG: veinCount=50, oreRoll=0 -> 铜矿, duraRoll=4000, addDura(20)=1, wear(15)=5. No hit or ore roll.
    const ctx = fakeContext(scriptedRng([49, 0, 4000, 1, 5]), mineData);
    clientHitXY(ctx, p, { ident: CM_HEAVYHIT, x: 10, y: 10, dir: 0, deliverAt: 0, late: false }, 1000);
    expect(ctx.events).toHaveLength(1);
    expect(p.bag.map((b) => b.index)).toEqual([STD_COPPER.index]);
  });

  it('does not mine ore on non-MINE maps', () => {
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20, { '10,9': { bkImg: 0x8000 } }))));
    const useItems = new Array(13).fill(null);
    useItems[U_WEAPON] = { makeIndex: 77, index: STD_PICKAXE.index, dura: 10000, duraMax: 10000 };
    const p = new Player(1, { name: 'Miner', account: 'm', job: 0, sex: 0, hair: 3, level: 10, useItems }, envir, 10, 10, 0, () => {}, 0,
      (i) => mineData.stdByIndex.get(i));
    envir.add(p);
    const ctx = fakeContext(scriptedRng([0, 0, 0]), mineData);
    clientHitXY(ctx, p, { ident: CM_HEAVYHIT, x: 10, y: 10, dir: 0, deliverAt: 0, late: false }, 1000);
    expect([p.bag.length, ctx.events.length]).toEqual([0, 0]);
  });
});
