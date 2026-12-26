import { describe, expect, it } from 'vitest';
import { DEAL_MAX_ITEMS } from '@mir2/shared/game/social';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeClientItem } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_DEALADDITEM_FAIL, SM_DEALADDITEM_OK, SM_DEALCANCEL, SM_DEALCHGGOLD_FAIL,
  SM_DEALCHGGOLD_OK, SM_DEALDELITEM_FAIL, SM_DEALMENU, SM_DEALREMOTEADDITEM, SM_DEALREMOTECHGGOLD,
  SM_DEALSUCCESS, SM_DEALTRY_FAIL, SM_GOLDCHANGED,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { STD_CANDLE, STD_SWORD } from '../testing/monsterDefs';
import type { Creature } from './creature';
import {
  clientAddDealItem, clientCancelDeal, clientChangeDealGold, clientDealEnd, clientDealTry, clientDelDealItem,
  isDealing, resetDealState,
} from './deal';
import { Envir } from './envir';
import { Player } from './player';
import { World } from './world';

const data = makeGameData({ monsters: [], stdItems: [STD_SWORD, STD_CANDLE], exp: TEST_EXP });

function pairSetup() {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sentA: GameMessage[] = [];
  const sentB: GameMessage[] = [];
  // Standing at (10,10) facing east (dir=2) and (11,10) facing west (dir=6)
  const a = new Player(
    1,
    {
      name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 10, gold: 5000,
      bag: [{ makeIndex: 101, index: STD_SWORD.index, dura: 4000, duraMax: 4000 }],
    },
    envir, 10, 10, 2, (m) => sentA.push(m), 0, (i) => data.stdByIndex.get(i),
  );
  const b = new Player(
    2,
    {
      name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 10, gold: 1000,
      bag: [{ makeIndex: 201, index: STD_CANDLE.index, dura: 8000, duraMax: 8000 }],
    },
    envir, 11, 10, 6, (m) => sentB.push(m), 0, (i) => data.stdByIndex.get(i),
  );
  envir.add(a);
  envir.add(b);
  const ctx = fakeContext(createRng(1), data);
  return { envir, a, b, sentA, sentB, ctx };
}

describe('Player-to-player Deal (ObjBase.pas:17647-18000, Decisions D3 & D4)', () => {
  it('requires facing each other, exchanges items + gold after 1s guard, and blocks item pull-back', () => {
    const { a, b, sentA, sentB, ctx } = pairSetup();
    b.dir = 2; // facing away first
    clientDealTry(a, 'Bob', 1000);
    expect(sentA.at(-1)!.ident).toBe(SM_DEALTRY_FAIL);

    b.dir = 6;
    clientDealTry(a, 'Bob', 5000);
    expect([sentA.some((m) => m.ident === SM_DEALMENU && decodeString(m.body) === 'Bob'), isDealing(a), isDealing(b)]).toEqual([true, true, true]);

    sentA.length = 0;
    sentB.length = 0;
    clientAddDealItem(ctx, a, 101, '木剑', 5200);
    expect(a.bag).toHaveLength(0);
    expect(sentA.some((m) => m.ident === SM_DEALADDITEM_OK)).toBe(true);
    const remAdd = sentB.find((m) => m.ident === SM_DEALREMOTEADDITEM)!;
    expect(decodeClientItem(remAdd.body).name).toBe('木剑');

    // Decision D3: cannot take items back out of deal tray
    clientDelDealItem(a);
    expect(sentA.some((m) => m.ident === SM_DEALDELITEM_FAIL)).toBe(true);
    expect(a.bag).toHaveLength(0);

    // Gold escrow and disallow lowering gold
    clientChangeDealGold(b, 400, 5300);
    expect([b.gold, sentB.some((m) => m.ident === SM_DEALCHGGOLD_OK && m.recog === 400)]).toEqual([600, true]);
    expect(sentA.some((m) => m.ident === SM_DEALREMOTECHGGOLD && m.recog === 400)).toBe(true);
    clientChangeDealGold(b, 100, 5350);
    expect(sentB.some((m) => m.ident === SM_DEALCHGGOLD_FAIL)).toBe(true);

    // Confirming within 1s cancels safely
    clientDealEnd(ctx, a, 5800);
    expect([isDealing(a), a.bag.map((u) => u.makeIndex), b.gold]).toEqual([false, [101], 1000]);

    // Re-open deal and wait >= 1s before confirming
    clientDealTry(a, 'Bob', 9000);
    clientAddDealItem(ctx, a, 101, '木剑', 9100);
    clientChangeDealGold(b, 400, 9100);
    sentA.length = 0;
    sentB.length = 0;
    clientDealEnd(ctx, a, 10_200);
    clientDealEnd(ctx, b, 10_200);
    expect([isDealing(a), isDealing(b)]).toEqual([false, false]);
    expect([a.gold, b.gold]).toEqual([5400, 600]);
    expect(b.bag.map((u) => u.makeIndex)).toEqual([201, 101]);
    expect(sentA.some((m) => m.ident === SM_DEALSUCCESS)).toBe(true);
    expect(sentB.some((m) => m.ident === SM_DEALSUCCESS)).toBe(true);
    expect(sentA.some((m) => m.ident === SM_GOLDCHANGED && m.recog === 5400)).toBe(true);
    expect(sentB.some((m) => m.ident === SM_ADDITEM)).toBe(true);
    resetDealState(a);
    resetDealState(b);
  });

  it('caps deal items at DEAL_MAX_ITEMS = 10 and cancels cleanly on step-away', () => {
    const { envir, a, b, sentA, sentB, ctx } = pairSetup();
    for (let k = 0; k < 11; k++) {
      a.bag.push({ makeIndex: 300 + k, index: STD_CANDLE.index, dura: 1000, duraMax: 1000 });
    }
    clientDealTry(a, 'Bob', 1000);
    for (let k = 0; k < DEAL_MAX_ITEMS; k++) clientAddDealItem(ctx, a, 300 + k, '蜡烛', 1100);
    clientAddDealItem(ctx, a, 310, '蜡烛', 1100);
    expect(sentA.at(-1)!.ident).toBe(SM_DEALADDITEM_FAIL);

    // Moving apart cancels trade and returns all escrowed items
    envir.relocate(a, 10, 12);
    clientCancelDeal(ctx, a);
    expect([a.bag.length, sentA.some((m) => m.ident === SM_DEALCANCEL), sentB.some((m) => m.ident === SM_DEALCANCEL)]).toEqual([12, true, true]);
  });

  it('preserves active deals across World periodic auto-save and snapshots escrowed items/gold (Decision D4)', () => {
    const saved: { name: string; gold: number; bagCount: number }[] = [];
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)),
      home: { map: '0', x: 20, y: 20 },
      rng: createRng(1),
      data,
      save: (name, s) => saved.push({ name, gold: s.gold, bagCount: s.bag.length }),
    });
    const a = w.enter(
      { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 10, gold: 1000, bag: [{ makeIndex: 1, index: STD_SWORD.index, dura: 10, duraMax: 10 }] },
      { map: '0', x: 10, y: 10, dir: 2 }, () => {}, 0,
    );
    const b = w.enter(
      { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 10, gold: 500 },
      { map: '0', x: 11, y: 10, dir: 6 }, () => {}, 0,
    );
    w.dealTry(a, 'Bob', 1000);
    w.dealAddItem(a, 1, '木剑', 1100);
    w.dealChangeGold(a, 300, 1100);
    expect([a.gold, a.bag.length]).toEqual([700, 0]);

    // Advance past 5-minute auto-save
    w.tick(301_000);
    expect([isDealing(a), isDealing(b)]).toEqual([true, true]);
    const snapA = saved.filter((s) => s.name === 'Ann').at(-1)!;
    expect([snapA.gold, snapA.bagCount]).toEqual([1000, 1]);
  });
});
