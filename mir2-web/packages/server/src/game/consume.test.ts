import { describe, expect, it } from 'vitest';
import { MAX_BAG_ITEMS } from '@mir2/shared/game/items';
import { parseMapInfo, parseUnbindList } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeClientItem } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_DISAPPEAR, SM_EAT_FAIL, SM_EAT_OK, SM_HEALTHSPELLCHANGED, SM_LOGON, SM_MAPDESCRIPTION, SM_MENU_OK, SM_SERVERCONFIG, SM_NEWMAP, SM_USERNAME,
  SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import {
  ALL_TEST_ITEMS, STD_BOOK, STD_CANDLE, STD_ESCAPE_SCROLL, STD_HOME_SCROLL, STD_POTION_HP, STD_POTION_MP, STD_RANDOM_SCROLL,
  STD_SUN_POTION, stdRow,
} from '../testing/monsterDefs';
import { clientUseItems, incHealthSpellRun } from './consume';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player, type CharacterState } from './player';
import { World } from './world';

const STD_POTION_BUNDLE = stdRow({ index: 201, name: '金创药(小)包', stdMode: 31, shape: 102, aniCount: 0, weight: 6, price: 250 });
const STD_BICHI_STONE = stdRow({ index: 202, name: '比奇传送石', stdMode: 2, shape: 1, aniCount: 17, weight: 1, duraMax: 20000 });
const STD_RANDOM_STONE = stdRow({ index: 203, name: '随机传送石', stdMode: 2, shape: 2, aniCount: 0, weight: 1, duraMax: 50000 });
const STD_ESCAPE_STONE = stdRow({ index: 205, name: '地牢逃脱石', stdMode: 2, shape: 3, aniCount: 0, weight: 1, duraMax: 1 });
const STD_BUN = stdRow({ index: 204, name: '包子', stdMode: 2, shape: 0, aniCount: 0, weight: 1 });
const mapInfo = parseMapInfo('[0137 竞技之地 0] NODRUG NORANDOMMOVE\n');
const unbind = parseUnbindList('102 金创药(小量)\n');
const data = Object.assign(
  makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, STD_POTION_BUNDLE, STD_BICHI_STONE, STD_RANDOM_STONE, STD_ESCAPE_STONE, STD_BUN], exp: TEST_EXP }),
  { mapInfo, unbind },
);
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function setup(ch: Partial<CharacterState> = {}, mapName = '0') {
  const envir = new Envir<Creature>(mapName, walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  envir.add(p);
  const ctx = fakeContext(createRng(1), data);
  return { p, sent, ctx };
}

const idents = (sent: GameMessage[]): number[] => sent.map((m) => m.ident);

describe('clientUseItems (ObjBase.pas:17300-17450)', () => {
  it('eats an HP potion: the pool fills, SM_EAT_OK, SM_WEIGHTCHANGED with the lighter bag', () => {
    const { p, sent, ctx } = setup({ hp: 10, bag: [item(1, STD_POTION_HP), item(2, STD_CANDLE)] });
    clientUseItems(ctx, p, 1, 100);
    expect([p.incHealth, p.incSpell, p.bag.map((u) => u.makeIndex), p.hp]).toEqual([30, 0, [2], 10]);
    expect(idents(sent)).toEqual([SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(sent[1].recog).toBe(1);
  });

  it('a sun potion (Shape 1) heals at once, clipped to the maximum', () => {
    const { p, sent, ctx } = setup({ hp: 3, mp: 2, bag: [item(1, STD_SUN_POTION)] });
    clientUseItems(ctx, p, 1, 0);
    expect([p.hp, p.mp, p.incHealth]).toEqual([19, 15, 0]);
    expect(idents(sent)).toEqual([SM_HEALTHSPELLCHANGED, SM_EAT_OK, SM_WEIGHTCHANGED]);
  });

  it('fails for an unknown MakeIndex, a dead player, a book without a skill row and a candle; the item stays', () => {
    const { p, sent, ctx } = setup({ bag: [item(1, STD_BOOK), item(2, STD_CANDLE), item(3, STD_POTION_MP)] });
    clientUseItems(ctx, p, 99, 0);
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    p.death = true;
    clientUseItems(ctx, p, 3, 0);
    expect(idents(sent)).toEqual([SM_EAT_FAIL, SM_EAT_FAIL, SM_EAT_FAIL, SM_EAT_FAIL]);
    expect(p.bag).toHaveLength(3);
  });

  it('scrolls: home point (Shape 3), random cell on this map (2), random cell on the home map (1)', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_HOME_SCROLL), item(2, STD_RANDOM_SCROLL), item(3, STD_ESCAPE_SCROLL)] });
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    clientUseItems(ctx, p, 3, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0', 20, 20], ['0', null, null], ['0', null, null]]);
    expect(p.bag).toEqual([]);
  });

  it('the escape and home scrolls use the player\'s own home (m_sHomeMap, ObjBase.pas:23518-23540), e.g. 封魔谷', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_ESCAPE_SCROLL), item(2, STD_HOME_SCROLL)] }, 'D2003');
    p.home = { map: '4', x: 245, y: 215 };
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['4', null, null], ['4', 245, 215]]);
  });

  it('a random scroll on a dungeon map teleports randomly on the same map (M6: all maps active)', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_RANDOM_SCROLL)] }, 'D001');
    clientUseItems(ctx, p, 1, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['D001', null, null]]);
  });

  it('blocks StdMode 0 on NODRUG maps with SM_MENU_OK + SM_EAT_FAIL and blocks random scroll on NORANDOMMOVE maps', () => {
    const { p, sent, ctx } = setup({ hp: 5, bag: [item(1, STD_POTION_HP), item(2, STD_RANDOM_SCROLL), item(3, STD_HOME_SCROLL)] }, '0137');
    clientUseItems(ctx, p, 1, 0);
    expect([sent[0].ident, decodeString(sent[0].body), sent[1].ident]).toEqual([SM_MENU_OK, '此地图禁止使用药品。', SM_EAT_FAIL]);
    expect(p.bag.some((u) => u.makeIndex === 1)).toBe(true);

    sent.length = 0;
    clientUseItems(ctx, p, 2, 0);
    expect(idents(sent)).toEqual([SM_EAT_FAIL]);
    expect(ctx.moves).toEqual([]);
    expect(p.bag.some((u) => u.makeIndex === 2)).toBe(true);

    // Home scroll still works on NODRUG/NORANDOMMOVE maps
    sent.length = 0;
    clientUseItems(ctx, p, 3, 0);
    expect(idents(sent)).toEqual([SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0', 20, 20]]);
  });

  it('unbinds StdMode 31 (AniCount 0) bundles into 6 fresh items when bag has space, and fails when full', () => {
    const { p, sent, ctx } = setup({ bag: [item(1, STD_POTION_BUNDLE)] });
    clientUseItems(ctx, p, 1, 0);
    expect(p.bag).toHaveLength(6);
    expect(p.bag.every((u) => u.index === STD_POTION_HP.index)).toBe(true);
    expect(new Set(p.bag.map((u) => u.makeIndex)).size).toBe(6);
    expect(idents(sent)).toEqual([
      SM_ADDITEM, SM_ADDITEM, SM_ADDITEM, SM_ADDITEM, SM_ADDITEM, SM_ADDITEM, SM_EAT_OK, SM_WEIGHTCHANGED,
    ]);
    expect(decodeClientItem(sent[0].body).name).toBe('金创药(小量)');
    expect(sent.at(-1)!.recog).toBe(6);

    // Bag has 42 items -> 42 + 5 = 47 > MAX_BAG_ITEMS (46): unbind fails
    const fullBag = [item(500, STD_POTION_BUNDLE)];
    for (let k = 1; k < MAX_BAG_ITEMS - 4; k++) fullBag.push(item(500 + k, STD_CANDLE));
    expect(fullBag).toHaveLength(MAX_BAG_ITEMS - 4);
    const full = setup({ bag: fullBag });
    clientUseItems(full.ctx, full.p, 500, 0);
    expect(idents(full.sent)).toEqual([SM_EAT_FAIL]);
    expect(full.p.bag).toHaveLength(MAX_BAG_ITEMS - 4);
  });
});

describe('incHealthSpellRun (ObjBase.pas:3780-3855)', () => {
  it('moves 5 HP every 590 ms at level 1 until HP is full, then empties the pool', () => {
    const { p, sent, ctx } = setup({ hp: 10, bag: [item(1, STD_POTION_HP)] });
    clientUseItems(ctx, p, 1, 0);
    sent.length = 0;
    incHealthSpellRun(p, 500);
    expect(p.hp).toBe(10);
    incHealthSpellRun(p, 590);
    expect([p.hp, p.incHealth, p.incHealthSpellTick]).toEqual([15, 25, 590]);
    incHealthSpellRun(p, 1180);
    expect([p.hp, p.incHealth]).toEqual([19, 0]);
    expect(sent.map((m) => [m.ident, m.param])).toEqual([[SM_HEALTHSPELLCHANGED, 15], [SM_HEALTHSPELLCHANGED, 19]]);
  });

  it('a late step sets the next step time to now + min(200, overshoot); level 30 moves 8 points', () => {
    const { p } = setup({ level: 30, hp: 100 });
    p.incHealth = 50;
    p.incHealthSpellTick = 0;
    incHealthSpellRun(p, 1000);
    expect([p.hp, p.incHealthSpellTick, p.perHealth]).toEqual([105, 1200, 8]);
    incHealthSpellRun(p, 1500);
    expect(p.hp).toBe(113);
  });

  it('does nothing for the dead and keeps the clock while the pools are empty', () => {
    const { p } = setup({ hp: 5 });
    incHealthSpellRun(p, 777);
    expect(p.incHealthSpellTick).toBe(777);
    p.incHealth = 10;
    p.death = true;
    incHealthSpellRun(p, 5000);
    expect([p.hp, p.incHealthSpellTick]).toEqual([5, 5000]);
  });
});

describe('World.spaceMove (ObjBase.pas:4359-4460)', () => {
  it('a home scroll moves the player to the home point; viewers get SM_DISAPPEAR, the player SM_NEWMAP + SM_LOGON', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 30, y: 30 }, rng: createRng(2), data });
    const a: GameMessage[] = [];
    const b: GameMessage[] = [];
    const p = w.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, bag: [item(1, STD_HOME_SCROLL)] },
      { map: '0', x: 60, y: 60, dir: 0 }, (m) => a.push(m), 0);
    w.enter({ name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, { map: '0', x: 62, y: 60, dir: 0 }, (m) => b.push(m), 0);
    for (let t = 0; t <= 1100; t += 10) w.tick(t);
    a.length = 0;
    b.length = 0;
    clientUseItems(w, p, 1, 1200);
    expect([p.x, p.y]).toEqual([30, 30]);
    expect(idents(a)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME, SM_MAPDESCRIPTION, SM_SERVERCONFIG, SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(b.filter((m) => m.ident === SM_DISAPPEAR).map((m) => m.recog)).toEqual([p.id]);
  });
});

describe('M6 oils and Guild Home Scroll (ObjBase.pas:23513-23726)', () => {
  const STD_SWORD_T = stdRow({ index: 6, name: '木剑', stdMode: 5, shape: 1, dc: 2, dc2: 5, duraMax: 10000 });
  const STD_BLESS_OIL = stdRow({ index: 135, name: '祝福油', stdMode: 3, shape: 4, weight: 1, duraMax: 1 });
  const STD_REPAIR_OIL = stdRow({ index: 177, name: '修复油', stdMode: 3, shape: 9, weight: 1, duraMax: 1 });
  const STD_WAR_OIL = stdRow({ index: 133, name: '战神油', stdMode: 3, shape: 10, weight: 1, duraMax: 1 });
  const STD_GUILD_SCROLL = stdRow({ index: 176, name: '行会回城卷', stdMode: 3, shape: 5, weight: 1, duraMax: 1 });
  const oilData = makeGameData({
    monsters: [],
    stdItems: [STD_SWORD_T, STD_BLESS_OIL, STD_REPAIR_OIL, STD_WAR_OIL, STD_GUILD_SCROLL],
    exp: TEST_EXP,
  });

  it('Bless Oil grants luck +1, lifts curse before adding luck, and recalculates player luck', () => {
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const sent: GameMessage[] = [];
    const curseVals = [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    const p = new Player(
      1,
      {
        name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1,
        bag: [item(1, STD_BLESS_OIL), item(2, STD_BLESS_OIL)],
        useItems: [null, { makeIndex: 9, index: 6, dura: 10000, duraMax: 10000, values: curseVals }],
      },
      envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => oilData.stdByIndex.get(i),
    );
    const ctx = fakeContext(createRng(2), oilData);
    expect(p.luck).toBe(-1);
    clientUseItems(ctx, p, 1, 0); // clears curse
    expect(p.luck).toBe(0);
    clientUseItems(ctx, p, 2, 0); // adds luck +1
    expect([p.luck, p.useItems[1]!.values![3], p.useItems[1]!.values![4]]).toEqual([1, 1, 0]);
  });

  it('Repair Oil (+5000 dura, slight max loss) and War Oil (full dura) repair equipped weapons', () => {
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const sent: GameMessage[] = [];
    const p = new Player(
      1,
      {
        name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1,
        bag: [item(1, STD_REPAIR_OIL), item(2, STD_WAR_OIL)],
        useItems: [null, { makeIndex: 9, index: 6, dura: 1000, duraMax: 10000 }],
      },
      envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => oilData.stdByIndex.get(i),
    );
    const ctx = fakeContext(createRng(1), oilData);
    clientUseItems(ctx, p, 1, 0);
    expect([p.useItems[1]!.duraMax, p.useItems[1]!.dura]).toEqual([9700, 6000]);
    clientUseItems(ctx, p, 2, 0);
    expect(p.useItems[1]!.dura).toBe(9700);
  });

  it('Guild Home Scroll teleports only Sabuk castle owners outside free-PK zones', () => {
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const sent: GameMessage[] = [];
    const p = new Player(
      1,
      { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, bag: [item(1, STD_GUILD_SCROLL)] },
      envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => oilData.stdByIndex.get(i),
    );
    const ctxNoCastle = fakeContext(createRng(1), oilData);
    clientUseItems(ctxNoCastle, p, 1, 0);
    expect(p.bag).toHaveLength(1);
    const ctxCastle = Object.assign(fakeContext(createRng(1), oilData), {
      guildShowInfo: () => ({ guildName: '沙城', rankName: '会长', castleName: '沙巴克', isCastleOwner: true }),
    });
    clientUseItems(ctxCastle, p, 1, 0);
    expect(ctxCastle.moves.map((m) => [m.map, m.x, m.y])).toEqual([['3', 644, 290]]);
  });
});

describe('传送石 (not Delphi: used without limit)', () => {
  it('比奇传送石 goes to 比奇城 and 随机传送石 to a random cell; both stay in the bag; 包子 is still eaten', () => {
    const { p, sent, ctx } = setup({ bag: [item(1, STD_BICHI_STONE), item(2, STD_RANDOM_STONE), item(3, STD_BUN)] }, 'D001');
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    clientUseItems(ctx, p, 2, 0);
    clientUseItems(ctx, p, 3, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0', 333, 268], ['D001', null, null], ['D001', null, null]]);
    expect(p.bag.map((u) => [u.makeIndex, u.dura])).toEqual([[1, 20000], [2, 50000]]);
    expect(idents(sent).filter((i) => i === SM_EAT_OK)).toHaveLength(4);
  });

  it('随机传送石 fails on a NORANDOMMOVE map; the town stone works there', () => {
    const { p, sent, ctx } = setup({ bag: [item(1, STD_RANDOM_STONE), item(2, STD_BICHI_STONE)] }, '0137');
    clientUseItems(ctx, p, 1, 0);
    expect(idents(sent)).toEqual([SM_EAT_FAIL]);
    clientUseItems(ctx, p, 2, 0);
    expect(ctx.moves.map((m) => m.map)).toEqual(['0']);
    expect(p.bag).toHaveLength(2);
  });

  it('地牢逃脱石 moves to a random cell of the home map, also on a NORANDOMMOVE map, and stays in the bag', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_ESCAPE_STONE)] }, '0137');
    p.home = { map: '3', x: 330, y: 330 };
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 1, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['3', null, null], ['3', null, null]]);
    expect(p.bag).toHaveLength(1);
  });
});
