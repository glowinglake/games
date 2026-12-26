import { describe, expect, it } from 'vitest';
import { MAX_BAG_ITEMS } from '@mir2/shared/game/items';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { MAX_STORAGE_ITEMS, queryRepairCost, refillBasePrice, repairedDuraMax, sellItemPrice, userItemPrice, userPrice } from '@mir2/shared/game/shop';
import type { UserItem } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeClientItem, decodeGoodsList, decodeItemList } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_BUYITEM_FAIL, SM_BUYITEM_SUCCESS, SM_MERCHANTDLGCLOSE, SM_MERCHANTSAY, SM_SAVEITEMLIST,
  SM_SENDBUYPRICE, SM_SENDDETAILGOODSLIST, SM_SENDGOODSLIST, SM_SENDREPAIRCOST, SM_SENDUSERREPAIR,
  SM_SENDUSERSELL, SM_SENDUSERSTORAGEITEM, SM_SENDUSERMAKEDRUGITEMLIST, SM_MAKEDRUG_FAIL, SM_MAKEDRUG_SUCCESS, SM_STORAGE_FAIL, SM_STORAGE_FULL, SM_STORAGE_OK,
  SM_TAKEBACKSTORAGEITEM_FAIL, SM_TAKEBACKSTORAGEITEM_FULLBAG, SM_TAKEBACKSTORAGEITEM_OK,
  SM_USERREPAIRITEM_FAIL, SM_USERREPAIRITEM_OK, SM_USERSELLITEM_FAIL, SM_USERSELLITEM_OK, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import {
  ALL_TEST_ITEMS, STD_BRONZE_SWORD, STD_CANDLE, STD_HEAVY_ARMOR_M, STD_MEAT, STD_POISON_GREY,
  STD_POTION_HP, STD_ROCK, STD_SWORD, stdRow,
} from '../testing/monsterDefs';
import type { Creature } from './creature';
import { HUMAN_MAX_GOLD } from './drops';
import { Envir } from './envir';
import {
  BUY_FAIL_BAG_OR_WEIGHT, BUY_FAIL_GOLD, BUY_FAIL_NOT_FOUND, clientBuyItem, clientGetDetailGoodsList,
  clientQueryRepairCost, clientQuerySellPrice, clientRepairItem, clientSellItem, clientStorageItem,
  clientMakeDrugItem, clientTakeBackStorageItem, MAKE_DRUG_FAIL_GOLD, MAKE_DRUG_FAIL_MATERIALS, MAKE_DRUG_FAIL_NOT_FOUND,
  Merchant, merchantUserSelect, REFILL_CHECK_MS,
} from './merchant';
import { Player, type CharacterState } from './player';
import { clickNpc, createMemoryScriptHost, MSG_LINK_NOT_OPEN } from './scriptRunner';

const STD_ORE = stdRow({ index: 220, name: '金矿', stdMode: 43, weight: 5, duraMax: 15000, price: 300 });
const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, STD_ORE], exp: TEST_EXP });

const item = (makeIndex: number, std: { index: number; duraMax: number }, dura = std.duraMax): UserItem => ({
  makeIndex, index: std.index, dura, duraMax: std.duraMax,
});

function makeEnvir(name = '0') {
  return new Envir<Creature>(name, walkGridFromMap(parseMap(buildMapBytes(40, 40))));
}

function setup(rawScript: string, ch: Partial<CharacterState> = {}, npcX = 12, npcY = 12) {
  const envir = makeEnvir('0');
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Shopper', account: 'a', job: 0, sex: 0, hair: 1, level: 25, gold: 10000, ...ch },
    envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => data.stdByIndex.get(i), (id) => data.magics.get(id));
  envir.add(p);
  const npc = new Merchant(90, '杂货商', envir, npcX, npcY, 2, 1, parseNpcScript(rawScript, true), 0);
  envir.add(npc);
  const ctx = fakeContext(createRng(1), data);
  const host = createMemoryScriptHost({ envirs: [envir] });
  return { envir, p, sent, npc, ctx, host };
}

describe('Merchant refillGoods and pricing (ObjNpc.pas:798-1024)', () => {
  it('seeds priceList (+10%), unshifts initial stock, enforces 30s/refillMinutes timers, and applies %priceRate', () => {
    const script = [
      '%120',
      '+0',
      '+5',
      '(@buy @sell)',
      '[@main]',
      '欢迎\\<买/@buy>\\',
      '[goods]',
      '金创药(小量) 3 1',
      '青铜剑 2 2',
    ].join('\n');
    const { npc, ctx } = setup(script);

    npc.refillGoods(ctx, 0, true);
    expect(npc.priceList.get(STD_POTION_HP.index)).toBe(refillBasePrice(STD_POTION_HP.price)); // 40 * 1.1 = 44
    expect(npc.priceList.get(STD_BRONZE_SWORD.index)).toBe(refillBasePrice(STD_BRONZE_SWORD.price)); // 900 * 1.1 = 990
    expect(npc.goodsStacks.get('金创药(小量)')).toHaveLength(3);
    expect(npc.goodsStacks.get('青铜剑')).toHaveLength(2);
    // %120 applies to userPrice: round(990 * 1.2) = 1188
    expect(npc.getUserPrice(npc.priceList.get(STD_BRONZE_SWORD.index)!)).toBe(1188);

    // Buy one potion and one sword
    npc.goodsStacks.get('金创药(小量)')!.shift();
    npc.goodsStacks.get('青铜剑')!.shift();

    // < 30s skip completely
    npc.refillGoods(ctx, 20_000);
    expect(npc.goodsStacks.get('金创药(小量)')).toHaveLength(2);

    // At 30_000: < 60_000 (1 min), nothing refills yet, lastRefillAt moves to 30_000
    npc.refillGoods(ctx, REFILL_CHECK_MS);
    expect(npc.goodsStacks.get('金创药(小量)')).toHaveLength(2);

    // At 60_000: 60_000 - 30_000 = 30_000 -> passes 30s cadence AND passes 1 min timer for potion, NOT 2 min for sword
    npc.refillGoods(ctx, 60_000);
    expect(npc.goodsStacks.get('金创药(小量)')).toHaveLength(3);
    expect(npc.goodsStacks.get('青铜剑')).toHaveLength(1);

    // At 120_000: sword 2 min timer fires
    npc.refillGoods(ctx, 120_000);
    expect(npc.goodsStacks.get('青铜剑')).toHaveLength(2);
  });
});

describe('merchantUserSelect (ObjNpc.pas:1419-1607)', () => {
  it('says MSG_LINK_NOT_OPEN for a shop label the header does not allow, and OpenStorageView opens storage', () => {
    const { p, sent, npc, ctx, host } = setup([
      '(@buy @storage)',
      '[@main]',
      '<特修/@s_repair> <打开/@仓库> <关/@exit>\\',
      '[@仓库]',
      '#IF',
      '#ACT',
      'OpenStorageView 0',
    ].join('\n'));
    clickNpc(ctx, host, npc, p, 0);
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@s_repair', 10)).toBe(true);
    expect(sent.map((m) => decodeString(m.body))).toEqual([`杂货商/${MSG_LINK_NOT_OPEN}`]);
    clickNpc(ctx, host, npc, p, 20);
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@仓库', 30)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_SENDUSERSTORAGEITEM]);
  });

  const fullScript = [
    '%100',
    '+0',
    '+5',
    '(@buy @sell @repair @s_repair @storage @getback)',
    '[@main]',
    '<买/@buy> <卖/@sell> <修/@repair> <特修/@s_repair> <存/@storage> <取/@getback> <交易/@trading> <子菜单/@sub> <关/@exit>\\',
    '[@sub]',
    'SUB_PAGE\\<返回/@back>',
    '[goods]',
    '金创药(小量) 2 1',
    '木剑 1 1',
  ].join('\n');

  it('dispatches @buy, @sell, @repair, @s_repair, @storage, @getback, @back, @exit and dead @trading links', () => {
    const { p, sent, npc, ctx, host } = setup(fullScript);
    npc.refillGoods(ctx, 0, true);
    host.getStorage(p).push(item(500, STD_SWORD));

    expect(clickNpc(ctx, host, npc, p, 0)).toBe(true);

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@buy', 10)).toBe(true);
    const buyMsg = sent.find((m) => m.ident === SM_SENDGOODSLIST)!;
    expect(buyMsg.recog).toBe(npc.id);
    expect(buyMsg.param).toBe(2);
    expect(decodeGoodsList(buyMsg.body)).toEqual([
      { name: '金创药(小量)', subMenu: 0, price: 44, stock: 2 },
      { name: '木剑', subMenu: 1, price: 55, stock: 1 },
    ]);

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@sell', 20)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_SENDUSERSELL]);

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@repair', 30)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_SENDUSERREPAIR]);
    expect(host.npcState(p).scriptLabel).toBe('@repair');

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@s_repair', 40)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_SENDUSERREPAIR]);
    expect(host.npcState(p).scriptLabel).toBe('@s_repair');

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@storage', 50)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_SENDUSERSTORAGEITEM]);

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@getback', 60)).toBe(true);
    const saveList = sent.find((m) => m.ident === SM_SAVEITEMLIST)!;
    expect(saveList.series).toBe(1);
    expect(decodeItemList(saveList.body).map((ci) => ci.makeIndex)).toEqual([500]);

    // Dead <交易/@trading> link: says the feature is not open (Delphi: nothing), with a way back to @main
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@trading', 70)).toBe(true);
    expect(sent[0].ident).toBe(SM_MERCHANTSAY);
    expect(decodeString(sent[0].body)).toBe(`杂货商/${MSG_LINK_NOT_OPEN}`);

    // Submenu + @back + @exit
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@sub', 80)).toBe(true);
    expect(decodeString(sent[0].body)).toBe('杂货商/SUB_PAGE\\<返回/@back>');
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@back', 90)).toBe(true);
    expect(decodeString(sent[0].body)).toContain('<买/@buy>');

    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@exit', 100)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_MERCHANTDLGCLOSE]);
  });
});

describe('Buy / Sell / Detail RPCs (ObjNpc.pas:1922-2274)', () => {
  const shopScript = [
    '%120',
    '+0',
    '+5',
    '+25',
    '+30',
    '+40',
    '+44',
    '(@buy @sell)',
    '[@main]',
    '商店',
    '[goods]',
    '金创药(小量) 3 1',
    '青铜剑 15 1',
    '石头 1 1',
  ].join('\n');

  it('pages detail goods from the end with unit price in duraMax, and handles stack vs equip buys + fail 1/2/3', () => {
    const { p, sent, npc, ctx } = setup(shopScript, { gold: 5000, level: 5 });
    npc.refillGoods(ctx, 0, true);

    // Detail list returns at most 10 items from end of stack with duraMax = unit price (1188) and tag = clamped topLine
    expect(clientGetDetailGoodsList(ctx, npc, p, '青铜剑', 25)).toBe(true);
    const det = sent.at(-1)!;
    expect(det.ident).toBe(SM_SENDDETAILGOODSLIST);
    expect(det.param).toBe(10);
    expect(det.tag).toBe(5); // 15 - 10
    const detailItems = decodeItemList(det.body);
    expect(detailItems).toHaveLength(10);
    expect(detailItems[0].makeIndex).toBe(npc.goodsStacks.get('青铜剑')![14].makeIndex);
    expect(detailItems[0].duraMax).toBe(1188);

    // Stack buy (potion): ignores makeIndex, adds to bag, updates weight, sends SM_BUYITEM_SUCCESS
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '金创药(小量)', 999999)).toBe(true);
    const boughtPotion = p.bag[0];
    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_WEIGHTCHANGED, SM_BUYITEM_SUCCESS]);
    expect(decodeClientItem(sent[0].body).name).toBe('金创药(小量)');
    const potionCost = userPrice(refillBasePrice(STD_POTION_HP.price), 120); // round(44 * 1.2) = 53
    expect(sent[2].recog).toBe(5000 - potionCost);
    expect(sent[2].param).toBe(loWord(boughtPotion.makeIndex));
    expect(sent[2].tag).toBe(hiWord(boughtPotion.makeIndex));

    // Equip buy requires exact makeIndex; wrong makeIndex fails with BUY_FAIL_NOT_FOUND (1)
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '青铜剑', 123456789)).toBe(false);
    expect(sent[0].ident).toBe(SM_BUYITEM_FAIL);
    expect(sent[0].recog).toBe(BUY_FAIL_NOT_FOUND);

    // Valid makeIndex succeeds
    const targetSword = npc.goodsStacks.get('青铜剑')![3];
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '青铜剑', targetSword.makeIndex)).toBe(true);
    expect(sent.at(-1)!.ident).toBe(SM_BUYITEM_SUCCESS);

    // Overweight fails with BUY_FAIL_BAG_OR_WEIGHT (2)
    p.bag.push(item(901, STD_ROCK)); // rock weight = 60, level 5 maxWeight = 58
    p.recalcAbility();
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '石头', npc.goodsStacks.get('石头')![0].makeIndex)).toBe(false);
    expect(sent[0].recog).toBe(BUY_FAIL_BAG_OR_WEIGHT);

    // Full bag (46) fails with BUY_FAIL_BAG_OR_WEIGHT (2)
    p.bag.length = 0;
    for (let i = 0; i < MAX_BAG_ITEMS; i++) p.bag.push(item(700 + i, STD_POTION_HP));
    p.recalcAbility();
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '金创药(小量)', 0)).toBe(false);
    expect(sent[0].recog).toBe(BUY_FAIL_BAG_OR_WEIGHT);

    // Not enough gold fails with BUY_FAIL_GOLD (3)
    p.bag.length = 0;
    p.recalcAbility();
    p.gold = 10;
    sent.length = 0;
    expect(clientBuyItem(ctx, npc, p, '金创药(小量)', 0)).toBe(false);
    expect(sent[0].ident).toBe(SM_BUYITEM_FAIL);
    expect(sent[0].recog).toBe(BUY_FAIL_GOLD);
  });

  it('quotes sell prices (without %priceRate), rejects low-dura powder/torch and max-gold overflow, and restocks full-dura on sell', () => {
    const lowPowder = item(1, STD_POISON_GREY, 3999);
    const fullPowder = item(2, STD_POISON_GREY, 5000);
    const lowCandle = item(3, STD_CANDLE, 3999);
    const meat = item(4, STD_MEAT, 5000);
    const sword = item(5, STD_SWORD, 2000);

    const { p, sent, npc, ctx } = setup(shopScript, {
      gold: 1000,
      bag: [lowPowder, fullPowder, lowCandle, meat, sword],
    });

    // %120 does NOT reduce/increase sell price; low-dura powder/candle quote 0
    expect(clientQuerySellPrice(npc, p, 1, STD_POISON_GREY.name)).toBe(true);
    expect(sent.at(-1)!.recog).toBe(0);

    expect(clientQuerySellPrice(npc, p, 3, STD_CANDLE.name)).toBe(true);
    expect(sent.at(-1)!.recog).toBe(0);

    // Meat curve (StdMode 40, base 200, dura 5000/10000 -> userItemPrice 150 -> sell 75)
    expect(clientQuerySellPrice(npc, p, 4, STD_MEAT.name)).toBe(true);
    const expectedMeatSell = sellItemPrice(userItemPrice(5000, 10000, STD_MEAT, STD_MEAT.price), STD_MEAT.stdMode, 5000);
    expect(sent.at(-1)!.recog).toBe(expectedMeatSell);

    // Selling low-dura powder fails cleanly and keeps item in bag
    sent.length = 0;
    expect(clientSellItem(ctx, npc, p, 1, STD_POISON_GREY.name)).toBe(false);
    expect(sent.at(-1)!.ident).toBe(SM_USERSELLITEM_FAIL);
    expect(p.bag.some((u) => u.makeIndex === 1)).toBe(true);

    // Selling valid sword sends SM_USERSELLITEM_OK, SM_WEIGHTCHANGED, removes from bag, and restocks fresh full-dura sword
    const expectedSwordSell = sellItemPrice(userItemPrice(2000, 4000, STD_SWORD, STD_SWORD.price), STD_SWORD.stdMode, 2000);
    sent.length = 0;
    expect(clientSellItem(ctx, npc, p, 5, STD_SWORD.name)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_USERSELLITEM_OK, SM_WEIGHTCHANGED]);
    expect(sent[0].recog).toBe(1000 + expectedSwordSell);
    expect(p.bag.some((u) => u.makeIndex === 5)).toBe(false);
    const restocked = npc.goodsStacks.get(STD_SWORD.name)!;
    expect(restocked).toHaveLength(1);
    expect(restocked[0].dura).toBe(STD_SWORD.duraMax);

    // Overflowing HUMAN_MAX_GOLD fails
    p.gold = HUMAN_MAX_GOLD - 1;
    sent.length = 0;
    expect(clientSellItem(ctx, npc, p, 2, STD_POISON_GREY.name)).toBe(false);
    expect(sent.at(-1)!.ident).toBe(SM_USERSELLITEM_FAIL);
  });
});

describe('Repair, Special Repair & Storage RPCs (ObjNpc.pas:2392-2493, ObjBase.pas:24684-24842)', () => {
  const repairStorageScript = [
    '%100',
    '+5',
    '+10',
    '+43',
    '(@repair @s_repair @storage @getback)',
    '[@main]',
    '<修/@repair> <特修/@s_repair> <存/@storage> <取/@getback>\\',
    '[~@repair]',
    'NORMAL_OK',
    '[~@s_repair]',
    'SPECIAL_OK',
  ].join('\n');

  it('quotes and performs normal vs @s_repair, runs ~@repair/~@s_repair, handles @fail_s_repair and ore refusal', () => {
    const swordNormal = item(10, STD_SWORD, 1000); // dura 1000 / 4000 -> loss = 3000 -> decDura = 100
    const swordSpecial = item(11, STD_BRONZE_SWORD, 3000); // dura 3000 / 6000
    const ore = item(12, STD_ORE, 5000);

    const { p, sent, npc, ctx, host } = setup(repairStorageScript, {
      gold: 5000,
      bag: [swordNormal, swordSpecial, ore],
    });
    clickNpc(ctx, host, npc, p, 0);

    // Normal repair query + exec
    expect(merchantUserSelect(ctx, host, npc, p, '@repair', 10)).toBe(true);
    sent.length = 0;
    expect(clientQueryRepairCost(host, npc, p, 10)).toBe(true);
    const uPriceNormal = userItemPrice(1000, 4000, STD_SWORD, STD_SWORD.price);
    expect(sent[0].ident).toBe(SM_SENDREPAIRCOST);
    expect(sent[0].recog).toBe(queryRepairCost(uPriceNormal, STD_SWORD.stdMode, 1000, 4000, false));

    sent.length = 0;
    expect(clientRepairItem(ctx, host, npc, p, 10, 20)).toBe(true);
    const expDuraMax = repairedDuraMax(1000, 4000, false); // 4000 - 100 = 3900
    expect(swordNormal.duraMax).toBe(expDuraMax);
    expect(swordNormal.dura).toBe(expDuraMax);
    expect(sent[0].ident).toBe(SM_USERREPAIRITEM_OK);
    expect(sent[0].param).toBe(expDuraMax);
    expect(sent[0].tag).toBe(expDuraMax);
    expect(decodeString(sent[1].body)).toBe('杂货商/NORMAL_OK');

    // [~@repair] refreshed canJumpLabels; player clicks @main (or re-opens) before clicking @s_repair
    expect(merchantUserSelect(ctx, host, npc, p, '@main', 25)).toBe(true);
    // Special repair keeps duraMax and triggers ~@s_repair
    expect(merchantUserSelect(ctx, host, npc, p, '@s_repair', 30)).toBe(true);
    sent.length = 0;
    expect(clientRepairItem(ctx, host, npc, p, 11, 40)).toBe(true);
    expect(swordSpecial.duraMax).toBe(6000);
    expect(swordSpecial.dura).toBe(6000);
    expect(sent[0].ident).toBe(SM_USERREPAIRITEM_OK);
    expect(decodeString(sent[1].body)).toBe('杂货商/SPECIAL_OK');

    // Ore (StdMode 43) cannot be repaired
    sent.length = 0;
    expect(clientQueryRepairCost(host, npc, p, 12)).toBe(false);
    expect(sent[0].recog).toBe(-1);
    expect(clientRepairItem(ctx, host, npc, p, 12, 50)).toBe(false);
    expect(sent[1].ident).toBe(SM_USERREPAIRITEM_FAIL);

    // @fail_s_repair sends warning SM_MERCHANTSAY + SM_USERREPAIRITEM_FAIL
    host.npcState(p).scriptLabel = '@fail_s_repair';
    sent.length = 0;
    expect(clientRepairItem(ctx, host, npc, p, 11, 60)).toBe(false);
    expect(sent.map((m) => m.ident)).toEqual([SM_MERCHANTSAY, SM_USERREPAIRITEM_FAIL]);
  });

  it('stores items (stripping space, cap 39) and takes back with weight / fullbag / ok checks, and enforces 15-cell / alive range', () => {
    const { envir, p, sent, npc, host } = setup(repairStorageScript, {
      level: 5, // maxWeight = 50 + R(25/3) = 58
      bag: [item(201, STD_SWORD), item(202, STD_ROCK)], // rock weight 60
    });

    // Trailing space / suffix stripped (`木剑 1` -> `木剑`)
    expect(clientStorageItem(host, npc, p, 201, '木剑 1')).toBe(true);
    expect(host.getStorage(p).map((u) => u.makeIndex)).toEqual([201]);
    expect(sent.map((m) => m.ident)).toEqual([SM_WEIGHTCHANGED, SM_STORAGE_OK]);

    // Storage cap = 39 (MAX_STORAGE_ITEMS)
    const storage = host.getStorage(p);
    while (storage.length < MAX_STORAGE_ITEMS) storage.push(item(300 + storage.length, STD_POTION_HP));
    sent.length = 0;
    expect(clientStorageItem(host, npc, p, 202, STD_ROCK.name)).toBe(false);
    expect(sent[0].ident).toBe(SM_STORAGE_FULL);

    // Missing bag item fails
    sent.length = 0;
    expect(clientStorageItem(host, npc, p, 9999, STD_SWORD.name)).toBe(false);
    expect(sent[0].ident).toBe(SM_STORAGE_FAIL);

    // Take back overweight fails (p already holds rock = 60? wait remove rock first or add heavy armor 23 + sword 4 when weight close)
    // Put heavy armor in storage; keep rock in bag so p.weight = 60, adding armor (23) > maxWeight (58)
    storage.pop();
    const heavy = item(399, STD_HEAVY_ARMOR_M);
    storage.push(heavy);
    sent.length = 0;
    expect(clientTakeBackStorageItem(host, npc, p, 399, STD_HEAVY_ARMOR_M.name)).toBe(false);
    expect(sent[0].ident).toBe(SM_TAKEBACKSTORAGEITEM_FAIL);

    // Full bag (46) sends SM_TAKEBACKSTORAGEITEM_FULLBAG
    p.bag.length = 0;
    for (let i = 0; i < MAX_BAG_ITEMS; i++) p.bag.push(item(800 + i, STD_POTION_HP)); // bag weight 46
    p.recalcAbility();
    sent.length = 0;
    expect(clientTakeBackStorageItem(host, npc, p, 201, STD_SWORD.name)).toBe(false);
    expect(sent[0].ident).toBe(SM_TAKEBACKSTORAGEITEM_FULLBAG);

    // Valid takeback removes from storage, adds to bag, sends SM_ADDITEM + SM_WEIGHTCHANGED + SM_TAKEBACKSTORAGEITEM_OK
    p.bag.length = 0;
    p.recalcAbility();
    sent.length = 0;
    expect(clientTakeBackStorageItem(host, npc, p, 201, STD_SWORD.name)).toBe(true);
    expect(p.bag.map((u) => u.makeIndex)).toEqual([201]);
    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_WEIGHTCHANGED, SM_TAKEBACKSTORAGEITEM_OK]);
    expect(sent[2].recog).toBe(201);

    // Range > 15, wrong map, or dead player all reject RPCs cleanly
    const ctx = fakeContext(createRng(1), data);
    p.x = 30; // |30 - 12| = 18 > 15
    expect(merchantUserSelect(ctx, host, npc, p, '@buy', 0)).toBe(false);
    expect(clientBuyItem(ctx, npc, p, '金创药(小量)', 0)).toBe(false);
    expect(clientQuerySellPrice(npc, p, 201, STD_SWORD.name)).toBe(false);
    expect(clientSellItem(ctx, npc, p, 201, STD_SWORD.name)).toBe(false);
    expect(clientQueryRepairCost(host, npc, p, 201)).toBe(false);
    expect(clientRepairItem(ctx, host, npc, p, 201, 0)).toBe(false);
    expect(clientStorageItem(host, npc, p, 201, STD_SWORD.name)).toBe(false);
    expect(clientTakeBackStorageItem(host, npc, p, 399, STD_HEAVY_ARMOR_M.name)).toBe(false);

    // Same coords but dead -> rejected; wrong envir -> rejected
    p.x = 12;
    p.death = true;
    expect(clientStorageItem(host, npc, p, 201, STD_SWORD.name)).toBe(false);
    p.death = false;
    p.envir = makeEnvir('3');
    expect(clientStorageItem(host, npc, p, 201, STD_SWORD.name)).toBe(false);
    p.envir = envir;
  });
});

describe('炼药 (ObjNpc.pas MakeDurg 1467, ClientMakeDrugItem 2276)', () => {
  const script = ['(@makedrug)', '[@main]', '<炼/@makedrug>药\\', '[@makedrug]', '炼什么?\\', '[goods]', '金创药(小量) 5 1'].join('\n');
  const ready = () => {
    const s = setup(script);
    s.npc.refillGoods(s.ctx, 0, true);
    data.makeItems.set('金创药(小量)', [{ name: '肉', count: 2 }, { name: '蜡烛', count: 1 }]);
    clickNpc(s.ctx, s.host, s.npc, s.p, 0);
    return s;
  };

  it('@makedrug shows the section, then the stock list at 100 gold each', () => {
    const { p, sent, npc, ctx, host } = ready();
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@makedrug', 10)).toBe(true);
    expect(sent.map((m) => m.ident)).toEqual([SM_MERCHANTSAY, SM_SENDUSERMAKEDRUGITEMLIST]);
    expect(decodeString(sent[1].body)).toBe('金创药(小量)/0/100/1/');
  });

  it('takes the materials and 100 gold and gives a new item; fails 4 / 3 / 1 as Delphi', () => {
    const { p, sent, npc, ctx } = ready();
    p.bag.push(item(11, STD_MEAT), item(12, STD_MEAT), item(13, STD_MEAT), item(14, STD_CANDLE));
    sent.length = 0;
    expect(clientMakeDrugItem(ctx, npc, p, '金创药(小量)')).toBe(true);
    expect(p.bag.map((u) => u.index)).toEqual([STD_MEAT.index, STD_POTION_HP.index]);
    expect(p.gold).toBe(9900);
    expect(sent.at(-1)).toMatchObject({ ident: SM_MAKEDRUG_SUCCESS, recog: 9900 });

    sent.length = 0;
    expect(clientMakeDrugItem(ctx, npc, p, '金创药(小量)')).toBe(false);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_MAKEDRUG_FAIL, MAKE_DRUG_FAIL_MATERIALS]]);
    p.gold = 99;
    sent.length = 0;
    clientMakeDrugItem(ctx, npc, p, '金创药(小量)');
    expect(sent[0].recog).toBe(MAKE_DRUG_FAIL_GOLD);
    sent.length = 0;
    clientMakeDrugItem(ctx, npc, p, '肉');
    expect(sent[0].recog).toBe(MAKE_DRUG_FAIL_NOT_FOUND);
  });
});
