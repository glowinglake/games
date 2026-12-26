// Bots buy levels with gold (user request 2026-12-05): GOLD_PER_LEVEL_EXP gold per exp of the level, at most one level
// per town visit, and only with the gold above the potion reserve.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_GOLDCHANGED, SM_LEVELUP, SM_WINEXP } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import type { Creature } from '../game/creature';
import { buyLevel, GOLD_PER_LEVEL_EXP, goldLevelPrice } from '../game/death';
import { Envir } from '../game/envir';
import { Player } from '../game/player';
import { World } from '../game/world';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HEN } from '../testing/monsterDefs';
import { BotManager } from './botManager';

describe('buyLevel', () => {
  function setup(gold: number) {
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const sent: GameMessage[] = [];
    const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, (m) => sent.push(m));
    p.maxExp = 100;
    p.gold = gold;
    envir.add(p);
    return { p, sent, ctx: fakeContext(createRng(1)) };
  }

  it('costs GOLD_PER_LEVEL_EXP gold per exp of the level and keeps the exp earned on it', () => {
    const { p, sent, ctx } = setup(1_000);
    p.exp = 40;
    expect(goldLevelPrice(p)).toBe(100 * GOLD_PER_LEVEL_EXP);
    expect(buyLevel(ctx, p)).toBe(300);
    expect([p.level, p.exp, p.maxExp, p.gold]).toEqual([2, 40, 200, 700]);
    expect(sent.map((m) => m.ident).slice(0, 3)).toEqual([SM_GOLDCHANGED, SM_WINEXP, SM_LEVELUP]);
    expect(sent[0].recog).toBe(700);
  });

  it('does nothing without enough gold', () => {
    const { p, sent, ctx } = setup(299);
    expect(buyLevel(ctx, p)).toBe(0);
    expect([p.level, p.gold, sent.length]).toEqual([1, 299, 0]);
  });
});

describe('bot gold levels', () => {
  function setup() {
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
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
    for (; now < 200; now += 10) {
      bots.tick(now);
      world.tick(now);
    }
    const p = [...world.players].find((o) => o.bot)!;
    const b = bots.brainOf(p) as unknown as { shop: unknown[] | null; doShop(now: number): void };
    // A town visit with nothing left to buy (no merchants here) ends at once.
    const visit = (): void => {
      p.hp = p.maxHp;
      b.shop = [];
      b.doShop(now);
    };
    return { bots, p, visit };
  }

  it('buys one level per town visit and counts it for the panel', () => {
    const { bots, p, visit } = setup();
    const level = p.level;
    const price = goldLevelPrice(p);
    p.gold = 100_000;
    visit();
    expect(p.level).toBe(level + 1);
    expect(p.gold).toBe(100_000 - price);
    const price2 = goldLevelPrice(p);
    visit();
    expect(p.level).toBe(level + 2);
    expect(bots.stats().goldLevels).toEqual({ count: 2, gold: price + price2 });
  });

  it('keeps its potion reserve: no level when the price would eat into it', () => {
    const { bots, p, visit } = setup();
    const level = p.level;
    p.gold = goldLevelPrice(p);
    visit();
    expect(p.level).toBe(level);
    expect(bots.stats().goldLevels.count).toBe(0);
  });
});
