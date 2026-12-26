// Market 寄售 (market.ts): list, buy, take back, offline payment straight into the database, no fee, limits, restart,
// and the warehouse keeper links (scriptFixes.ts addMarketLinks -> world.ts marketSelect).
import { describe, expect, it } from 'vitest';
import { MARKET_MAX_LISTINGS, MARKET_MINE } from '@mir2/shared/game/marketPrices';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_GOLDCHANGED, SM_MARKET_LIST, SM_MARKET_SELL_RESULT, SM_MARKET_SELLBOX } from '@mir2/shared/protocol/idents';
import { decodeMarketList } from '@mir2/shared/protocol/market';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { addMarketLinks } from '../data/scriptFixes';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, STD_BOOK, STD_SWORD } from '../testing/monsterDefs';
import { HUMAN_MAX_GOLD } from './drops';
import type { Player } from './player';
import { World } from './world';

const KEEPER_SCRIPT = ['(@storage @getback)', '[@main]', '需要帮什么忙吗？\\', ' <保管/@storage>东西\\', '<退出/@exit>', ''].join('\n');

function setup() {
  const scripts = new Map([['6bwh-0', KEEPER_SCRIPT]]);
  addMarketLinks(scripts);
  const data = makeGameData({
    monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP, marketScripts: scripts,
    merchants: [{ script: '6Bwh', map: '0', x: 22, y: 20, name: '仓库保管员', flag: 0, appr: 6, isCastle: false }],
  });
  const db = new Database(':memory:');
  db.ensureAccount('a', 0);
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, db,
    spawnMaps: [], save: (name, st) => db.saveCharacter(name, st),
  });
  let mi = 5000;
  const join = (name: string, gold: number): { p: Player; got: GameMessage[] } => {
    if (!db.characterExists(name)) db.createCharacter({ name, account: 'a', job: 0, sex: 1, hair: 3 }, 0);
    const got: GameMessage[] = [];
    const p = world.enter({ name, account: 'a', job: 0, sex: 1, hair: 3, level: 1, gold }, { map: '0', x: 20, y: 20, dir: 4 }, (m) => got.push(m), 0);
    return { p, got };
  };
  const give = (p: Player, index = STD_SWORD.index): number => {
    const makeIndex = ++mi;
    p.bag.push({ makeIndex, index, dura: 4000, duraMax: 4000 });
    p.weight = p.bagWeight();
    return makeIndex;
  };
  const keeper = [...world.merchants.values()][0];
  return { world, db, data, join, give, keeper };
}

describe('market 寄售', () => {
  it('a buyer pays the full price to an online seller (no fee); both rows are saved at once', () => {
    const { world, db, join, give } = setup();
    const { p: ann } = join('Ann', 0);
    const { p: bob, got } = join('Bob', 1_000_000);
    const mi = give(ann);
    expect(world.market.list(ann, mi, 300_000)).toBeNull();
    expect(ann.bag.some((it) => it.makeIndex === mi)).toBe(false);
    expect(db.listMarket().map((l) => [l.seller, l.price])).toEqual([['Ann', 300_000]]);
    expect(db.listBag('Ann')).toEqual([]);

    expect(world.market.buy(bob, mi, 300_000)).toBeNull();
    expect([ann.gold, bob.gold]).toEqual([300_000, 700_000]);
    expect(bob.bag.map((it) => it.makeIndex)).toContain(mi);
    expect(got.some((m) => m.ident === SM_GOLDCHANGED && m.recog === 700_000)).toBe(true);
    expect(db.listMarket()).toEqual([]);
    expect(db.characterGold('Ann')).toBe(300_000);
    expect(db.characterGold('Bob')).toBe(700_000);
    expect(db.listBag('Bob').map((it) => it.makeIndex)).toContain(mi);
    expect(world.market.sales.map((s) => [s.name, s.price, s.seller, s.buyer])).toEqual([[STD_SWORD.name, 300_000, 'Ann', 'Bob']]);
  });

  it('an offline seller gets the gold in the database row, in the same transaction', () => {
    const { world, db, join, give } = setup();
    const { p: ann } = join('Ann', 5);
    const mi = give(ann);
    world.market.list(ann, mi, 1234);
    db.saveCharacter('Ann', world.leave(ann));
    expect(world.findPlayer('Ann')).toBeNull();
    const { p: bob } = join('Bob', 2000);
    expect(world.market.buy(bob, mi, 1234)).toBeNull();
    expect(db.characterGold('Ann')).toBe(5 + 1234);
    const { p: back } = join('Ann', db.characterGold('Ann')!);
    expect(back.gold).toBe(1239);
  });

  it('refuses a changed price, too little gold, the own listing, and a seller whose gold would pass the cap', () => {
    const { world, join, give } = setup();
    const { p: ann } = join('Ann', HUMAN_MAX_GOLD - 10);
    const { p: bob } = join('Bob', 100);
    const mi = give(ann);
    world.market.list(ann, mi, 50);
    expect(world.market.buy(bob, mi, 40)).toContain('价格已改');
    expect(world.market.buy(ann, mi, 50)).toContain('自己');
    world.market.setPrice(mi, 500);
    expect(world.market.buy(bob, mi, 500)).toContain('金币不够');
    world.market.setPrice(mi, 50);
    expect(world.market.buy(bob, mi, 50)).toContain('金币已满');
    expect([ann.gold, bob.gold, world.market.size]).toEqual([HUMAN_MAX_GOLD - 10, 100, 1]);
  });

  it('takes only gear, at most MARKET_MAX_LISTINGS per seller; the seller takes a listing back', () => {
    const { world, db, join, give } = setup();
    const { p: ann } = join('Ann', 0);
    expect(world.market.list(ann, give(ann, STD_BOOK.index), 100)).toContain('只收');
    const ids = Array.from({ length: MARKET_MAX_LISTINGS }, () => give(ann));
    for (const id of ids) expect(world.market.list(ann, id, 100)).toBeNull();
    expect(world.market.list(ann, give(ann), 100)).toContain('最多');
    expect(world.market.takeBack(ann, ids[0])).toBeNull();
    expect(ann.bag.some((it) => it.makeIndex === ids[0])).toBe(true);
    expect(db.listMarket().length).toBe(MARKET_MAX_LISTINGS - 1);
    expect(db.listBag('Ann').some((it) => it.makeIndex === ids[0])).toBe(true);
  });

  it('lists a group dearest first', () => {
    const { world, join, give } = setup();
    const { p: ann } = join('Ann', 0);
    for (const price of [500, 9000, 70]) world.market.list(ann, give(ann), price);
    expect(world.market.page(ann, 1, 0).rows.map((r) => r.price)).toEqual([9000, 500, 70]);
  });

  it('keeps the listings over a restart', () => {
    const { world, db, data, join, give } = setup();
    const { p: ann } = join('Ann', 0);
    const mi = give(ann);
    world.market.list(ann, mi, 777);
    const again = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, db, spawnMaps: [],
    });
    expect([...again.market.all()].map((l) => [l.item.makeIndex, l.seller, l.price])).toEqual([[mi, 'Ann', 777]]);
  });

  it('a warehouse keeper opens the market: lists by group, the sell box, and the own listings', () => {
    const { world, join, give, keeper } = setup();
    const { p: ann, got } = join('Ann', 0);
    const mi = give(ann);
    world.market.list(ann, mi, 900);
    world.clickNpc(ann, keeper.id, 0);
    world.merchantDlgSelect(ann, keeper.id, '@market', 0);
    world.merchantDlgSelect(ann, keeper.id, '@mk_1', 0);
    const list = got.filter((m) => m.ident === SM_MARKET_LIST).at(-1)!;
    expect(decodeMarketList(list.body)?.rows.map((r) => [r.item.name, r.price, r.seller])).toEqual([[STD_SWORD.name, 900, 'Ann']]);
    world.merchantDlgSelect(ann, keeper.id, '@mk_3', 0);
    expect(decodeMarketList(got.filter((m) => m.ident === SM_MARKET_LIST).at(-1)!.body)?.total).toBe(0);
    world.merchantDlgSelect(ann, keeper.id, '@mk_sell', 0);
    expect(got.at(-1)?.ident).toBe(SM_MARKET_SELLBOX);
    world.marketList(ann, keeper.id, MARKET_MINE, 0);
    expect(decodeMarketList(got.at(-1)!.body)?.rows.length).toBe(1);
    // CM_MARKET_SELL through the world: the sell box hears ok.
    const mi2 = give(ann);
    world.marketSell(ann, keeper.id, mi2, 1500);
    expect(got.find((m) => m.ident === SM_MARKET_SELL_RESULT)?.param).toBe(1);
  });
});
