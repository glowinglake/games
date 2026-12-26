// Bots on the market 寄售 (brain.ts planSales / buyFromMarket, botManager.ts repriceMarket): a bot lists only high-grade
// gear it does not use (not an upgrade, so it would have sold it to a shop; botMarketGrade),
// buys the best listed upgrade it can pay on a town visit, and lowers an unsold price after MARKET_REPRICE_MS.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MARKET_GUIDE_PRICES } from '@mir2/shared/game/marketPrices';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HEN, STD_BRONZE_SWORD, stdRow } from '../testing/monsterDefs';
import { World } from '../game/world';
import { MARKET_REPRICE_MS, BotManager } from './botManager';

/** A top weapon a level-1 bot cannot wear (need level 40). */
/** Mid grade (need level 26): sold to a shop, never listed. */
const LIANYU = stdRow({ index: 901, name: '炼狱', stdMode: 5, shape: 9, weight: 1, duraMax: 20000, dc: 0, dc2: 27, needLevel: 26, price: 25_000 });
const TULONG = stdRow({ index: 900, name: '屠龙', stdMode: 5, shape: 9, weight: 1, duraMax: 30000, dc: 5, dc2: 40, needLevel: 40, price: 38_000 });

function setup() {
  const data = makeGameData({
    monsters: [HEN], stdItems: [...ALL_TEST_ITEMS, TULONG, LIANYU], exp: TEST_EXP,
    monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 8, count: 4, zenMs: 60_000, missionRate: 0 }],
    mapInfo: parseMapInfo('[0 比奇省 0]\n'),
  });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(1), data, db,
    spawnMaps: [], save: (name, st) => db.saveCharacter(name, st),
  });
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
  let now = 0;
  const run = (ms: number): void => {
    for (const end = now + ms; now < end;) {
      now += 10;
      bots.tick(now);
      world.tick(now);
    }
  };
  run(200);
  const p = [...world.players].find((o) => o.bot)!;
  const b = bots.brainOf(p) as unknown as { shop: unknown[] | null; doShop(now: number): void };
  /** A town visit: plan the sales (shop = null), then end it (no merchants here). */
  const visit = (plan: boolean): void => {
    p.hp = p.maxHp;
    b.shop = plan ? null : [];
    b.doShop(now);
    if (b.shop !== null) b.doShop(now);
  };
  return { world, db, bots, p, visit, run };
}

describe('bots on the market', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('lists spare good gear near the guide price instead of selling it to a shop', () => {
    const { world, db, p, visit } = setup();
    p.bag.push({ makeIndex: 99_001, index: TULONG.index, dura: 30000, duraMax: 30000 });
    visit(true);
    const l = world.market.get(99_001)!;
    expect(l.seller).toBe(p.name);
    const guide = MARKET_GUIDE_PRICES.get('屠龙')!;
    expect(l.price).toBeGreaterThanOrEqual(guide * 0.8);
    expect(l.price).toBeLessThanOrEqual(guide * 1.2);
    expect(p.bag.some((it) => it.makeIndex === 99_001)).toBe(false);
    expect(db.listMarket().map((r) => r.item.makeIndex)).toEqual([99_001]);
  });

  it('does not list low or mid grade gear, and takes back such a listing and an old dear price', () => {
    const { world, p, visit, run } = setup();
    p.bag.push({ makeIndex: 99_010, index: LIANYU.index, dura: 20000, duraMax: 20000 });
    visit(true);
    expect(world.market.get(99_010)).toBeUndefined();
    // Listed under the old rules: a mid-grade item, and a top weapon at the old (double) guide price.
    p.bag.push({ makeIndex: 99_011, index: LIANYU.index, dura: 20000, duraMax: 20000 });
    p.bag.push({ makeIndex: 99_012, index: TULONG.index, dura: 30000, duraMax: 30000 });
    world.market.list(p, 99_011, 900_000);
    world.market.list(p, 99_012, 10_000_000);
    run(61_000);
    expect(world.market.get(99_011)).toBeUndefined();
    expect(p.bag.some((it) => it.makeIndex === 99_011)).toBe(true);
    expect(world.market.get(99_012)?.price).toBe(Math.round((MARKET_GUIDE_PRICES.get('屠龙')! * 1.25) / 1000) * 1000);
  });

  it('keeps worn gear and gear it can use off the market', () => {
    const { world, p, visit } = setup();
    p.level = 45;
    p.recalcAbility();
    p.bag.push({ makeIndex: 99_002, index: TULONG.index, dura: 30000, duraMax: 30000 });
    visit(true);
    expect(world.market.size).toBe(0);
  });

  it('buys a listed upgrade it can pay, and wears it', () => {
    const { world, p, visit } = setup();
    const seller = world.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, { map: '0', x: 20, y: 20, dir: 4 }, () => {}, 0);
    seller.bag.push({ makeIndex: 99_003, index: STD_BRONZE_SWORD.index, dura: 6000, duraMax: 6000 });
    expect(world.market.list(seller, 99_003, 3_000)).toBeNull();
    p.level = 10;
    p.recalcAbility();
    p.gold = 50_000;
    visit(false);
    expect(world.market.size).toBe(0);
    expect(p.useItems[1]?.makeIndex).toBe(99_003);
    expect(seller.gold).toBe(3_000);
    expect(p.gold).toBeLessThanOrEqual(47_000);
  });

  it('lowers an unsold price by 10% after MARKET_REPRICE_MS, not below 2 x the shop price', () => {
    // The market's clock is Date.now (wall time).
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(1_000_000);
    const { world, p, visit, run } = setup();
    p.bag.push({ makeIndex: 99_004, index: TULONG.index, dura: 30000, duraMax: 30000 });
    visit(true);
    const first = world.market.get(99_004)!.price;
    vi.setSystemTime(1_000_000 + MARKET_REPRICE_MS + 1);
    run(61_000);
    expect(world.market.get(99_004)!.price).toBe(Math.max(TULONG.price * 2, Math.round((first * 0.9) / 1000) * 1000));
  });
});
