import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeClientItem } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_DROPITEM_FAIL, SM_DROPITEM_SUCCESS, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_SYSMESSAGE, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { SCARECROW, STD_MEAT, STD_ROCK, STD_SWORD } from '../testing/monsterDefs';
import type { Creature } from './creature';
import {
  clientDropGold, clientDropItem, FLOOR_ITEM_OWNER_MS, HUMAN_MAX_GOLD, MSG_GOLD_FULL, MSG_NOT_YOURS, MSG_TOO_HEAVY, pickUp,
  scatterLoot,
} from './drops';
import { Envir } from './envir';
import { clientCreateGroup, resetGroupState, setAllowGroup } from './group';
import { Monster } from './monster';
import { Player } from './player';

/** Moves p onto the cell of the last SM_ITEMSHOW. */
function standOnLastShow(ctx: ReturnType<typeof fakeContext>, envir: Envir<Creature>, p: Player): void {
  const show = ctx.refs.filter((r) => r.m.ident === SM_ITEMSHOW).at(-1)!.m;
  envir.relocate(p, show.param, show.tag);
}

function setup() {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD, STD_MEAT, STD_ROCK], exp: TEST_EXP });
  const ctx = fakeContext(createRng(1), data);
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  envir.add(p);
  const m = new Monster(7, SCARECROW, envir, 20, 20, 0, 0);
  envir.add(m);
  m.death = true;
  return { envir, ctx, sent, p, m };
}

describe('scatterLoot (ObjBase.pas:20599-20687)', () => {
  it('drops the bag from the last item, then gold, around the corpse in GetDropPosition order', () => {
    const { envir, ctx, m, p } = setup();
    m.items = [{ makeIndex: 1, index: 6, dura: 100, duraMax: 4000 }, { makeIndex: 2, index: 3, dura: 5000, duraMax: 10000 }];
    m.gold = 44;
    scatterLoot(ctx, m, p, 1000);
    const shows = ctx.refs.map((r) => [r.m.ident, r.m.param, r.m.tag, r.m.series, decodeString(r.m.body)]);
    expect(shows).toEqual([
      [SM_ITEMSHOW, 19, 19, 1, '肉'],
      [SM_ITEMSHOW, 20, 19, 30, '木剑'],
      [SM_ITEMSHOW, 21, 19, 113, '金币'],
    ]);
    expect(envir.itemAt(19, 19)!.item!.dura).toBe(3000);
    expect(envir.itemAt(21, 19)).toMatchObject({ count: 44, owner: p, dropper: m, dropTick: 1000 });
    expect([m.items, m.gold]).toEqual([[], 0]);
  });
});

describe('pickUp (ObjBase.pas:1664-1810)', () => {
  it('picks up gold on the own cell: SM_ITEMHIDE to everyone in range, SM_GOLDCHANGED', () => {
    const { envir, ctx, sent, p, m } = setup();
    envir.relocate(m, 11, 11);
    m.gold = 60;
    scatterLoot(ctx, m, p, 0);
    standOnLastShow(ctx, envir, p);
    ctx.refs.length = 0;
    pickUp(ctx, p, 10);
    expect(p.gold).toBe(60);
    expect(ctx.refs.map((r) => [r.from, r.m.ident])).toEqual([[p, SM_ITEMHIDE]]);
    expect(sent.map((s) => [s.ident, s.recog])).toEqual([[SM_GOLDCHANGED, 60]]);
    expect(envir.itemAt(p.x, p.y)).toBeNull();
  });

  it('puts an item in the bag with SM_ITEMHIDE (picker only) and SM_ADDITEM', () => {
    const { envir, ctx, sent, p, m } = setup();
    envir.relocate(m, 11, 11);
    m.items = [{ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 }];
    scatterLoot(ctx, m, p, 0);
    standOnLastShow(ctx, envir, p);
    pickUp(ctx, p, 10);
    expect([p.bag.length, p.weight]).toEqual([1, 4]);
    expect(sent.map((s) => s.ident)).toEqual([SM_ITEMHIDE, SM_ADDITEM, SM_WEIGHTCHANGED]);
    expect(sent[2].recog).toBe(4);
    expect(decodeClientItem(sent[1].body)).toMatchObject({
      makeIndex: 5, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, dura: 100, duraMax: 4000,
      dc: { lo: 2, hi: 5 }, needLevel: 1, price: 50,
    });
  });

  it("refuses another player's drop for 2 minutes, and a too heavy item", () => {
    const { envir, ctx, sent, p, m } = setup();
    const owner = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 30, 30, 0, () => {});
    envir.relocate(m, 11, 11);
    m.gold = 10;
    scatterLoot(ctx, m, owner, 0);
    standOnLastShow(ctx, envir, p);
    pickUp(ctx, p, FLOOR_ITEM_OWNER_MS);
    expect(decodeString(sent[0].body)).toBe(MSG_NOT_YOURS);
    expect(sent[0].ident).toBe(SM_SYSMESSAGE);
    pickUp(ctx, p, FLOOR_ITEM_OWNER_MS + 1);
    expect(p.gold).toBe(10);
    sent.length = 0;
    m.items = [{ makeIndex: 6, index: 900, dura: 1, duraMax: 1 }];
    scatterLoot(ctx, m, p, 0);
    standOnLastShow(ctx, envir, p);
    pickUp(ctx, p, 10);
    expect([decodeString(sent[0].body), p.bag.length, envir.itemAt(p.x, p.y)?.name]).toEqual([MSG_TOO_HEAVY, 0, '石头']);
  });
});

describe('pickUp edge cases (review fixes)', () => {
  it('lets anyone pick up at once when the owner has logged out', () => {
    const { envir, ctx, sent, p, m } = setup();
    const owner = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 12, 12, 0, () => {});
    m.gold = 60;
    scatterLoot(ctx, m, owner, 1000);
    standOnLastShow(ctx, envir, p);
    pickUp(ctx, p, 1100);
    expect(decodeString(sent.at(-1)!.body)).toBe(MSG_NOT_YOURS);
    owner.ghost = true;
    pickUp(ctx, p, 1200);
    expect(p.gold).toBe(60);
  });

  it('lets a group mate pick up an owner-locked drop during the 2-minute window', () => {
    const { envir, ctx, sent, p, m } = setup();
    const owner = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 12, 12, 0, () => {});
    envir.add(owner);
    setAllowGroup(p, true);
    clientCreateGroup((name) => ([p, owner].find((q) => q.name === name) ?? null), owner, 'Ann');
    sent.length = 0;

    m.gold = 75;
    scatterLoot(ctx, m, owner, 1000);
    standOnLastShow(ctx, envir, p);
    pickUp(ctx, p, 1100);
    expect(p.gold).toBe(75);
    expect(sent.map((x) => x.ident)).toEqual([SM_GOLDCHANGED]);
    resetGroupState(owner);
    resetGroupState(p);
  });

  it('leaves a gold pile in place and says so when it would pass the gold cap', () => {
    const { envir, ctx, sent, p, m } = setup();
    m.gold = 60;
    scatterLoot(ctx, m, p, 1000);
    standOnLastShow(ctx, envir, p);
    p.gold = HUMAN_MAX_GOLD - 59;
    pickUp(ctx, p, 1100);
    expect(p.gold).toBe(HUMAN_MAX_GOLD - 59);
    expect(sent.at(-1)!.ident).toBe(SM_SYSMESSAGE);
    expect(decodeString(sent.at(-1)!.body)).toBe(MSG_GOLD_FULL);
    expect(envir.itemAt(p.x, p.y)).toMatchObject({ count: 60, dropTick: 1000 });
    expect(sent.some((x) => x.ident === SM_GOLDCHANGED || x.ident === SM_ITEMHIDE)).toBe(false);
  });
});

describe('clientDropItem (ObjBase.pas:16213-16270)', () => {
  it('puts the item next to the player (GetDropPosition range 1, no owner): SM_ITEMSHOW to viewers, SM_DROPITEM_SUCCESS, SM_WEIGHTCHANGED', () => {
    const { envir, ctx, sent, p } = setup();
    p.bag.push({ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 }, { makeIndex: 6, index: 3, dura: 9000, duraMax: 10000 });
    clientDropItem(ctx, p, 5, '木剑', 0);
    expect(p.bag.map((u) => u.makeIndex)).toEqual([6]);
    const it = envir.itemsInRange(10, 10, 1)[0];
    expect([it.name, it.owner, it.dropper, it.item?.makeIndex]).toEqual(['木剑', null, p, 5]);
    expect(ctx.refs.map((r) => r.m.ident)).toEqual([SM_ITEMSHOW]);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_DROPITEM_SUCCESS, 5], [SM_WEIGHTCHANGED, 3]]);
    expect(decodeString(sent[0].body)).toBe('木剑');
  });

  it('a dead player cannot drop: SM_DROPITEM_FAIL and the item stays', () => {
    const { ctx, sent, p } = setup();
    p.bag.push({ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 });
    p.death = true;
    clientDropItem(ctx, p, 5, '木剑', 0);
    expect(p.bag).toHaveLength(1);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_DROPITEM_FAIL, 5]]);
  });

  it('fails for a wrong name or MakeIndex; a name with a space counts up to the space', () => {
    const { ctx, sent, p } = setup();
    p.bag.push({ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 });
    clientDropItem(ctx, p, 5, '肉', 0);
    clientDropItem(ctx, p, 7, '木剑', 0);
    clientDropItem(ctx, p, 5, '木剑 3', 0);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_DROPITEM_FAIL, 5], [SM_DROPITEM_FAIL, 7], [SM_DROPITEM_SUCCESS, 5], [SM_WEIGHTCHANGED, 0]]);
    expect(decodeString(sent[2].body)).toBe('木剑 3');
  });
});

describe('clientDropGold (ObjBase.pas:16187-16211)', () => {
  it('drops part of the gold as a pile with SM_GOLDCHANGED; all of it or more is ignored', () => {
    const { envir, ctx, sent, p } = setup();
    p.gold = 100;
    clientDropGold(ctx, p, 100, 0);
    clientDropGold(ctx, p, 0, 0);
    expect([p.gold, sent]).toEqual([100, []]);
    clientDropGold(ctx, p, 60, 0);
    expect(p.gold).toBe(40);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_GOLDCHANGED, 40]]);
    expect(envir.itemsInRange(10, 10, 3).map((i) => [i.name, i.count, i.owner])).toEqual([['金币', 60, null]]);
  });
});
