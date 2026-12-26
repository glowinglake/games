// M5 simulation: full two-client WebSocket scenarios for NPC shops, bundle unbinding, map gates, indoor storage,
// quest flag + storage persistence across CM_SOFTCLOSE/reconnect, NPC invulnerability, chat, groups, shared XP,
// and group-mate drop pickup.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { parseMapInfo, parseMerchantTxt, parseNpcsTxt, parseUnbindList } from '@mir2/shared/game/mapInfo';
import { parseMonItems } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { decodeClientItem, decodeGoodsList, decodeItemList } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { actionMessage, decodeString, decodeTurn, encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord, makeWord } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { ALL_TEST_ITEMS, SCARECROW, stdRow } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

const STD_POTION_BUNDLE = stdRow({
  index: 201, name: '金创药(小)包', stdMode: 31, shape: 102, aniCount: 0, weight: 6, price: 250,
});

const XP_MOB = { ...SCARECROW, name: '经验怪', level: 10, exp: 100, hp: 1, dc: 0, dcMax: 0, walkSpeed: 60_000 };

const MARKET_SCRIPTS = new Map<string, string>([
  ['2twe-0', [
    '(@buy @sell @repair @s_repair)',
    '%100',
    '+5',
    '+6',
    '[@main]',
    '欢迎.\\<买/@buy>\\<卖/@sell>\\<修理/@repair>\\<特殊修理/@s_repair>\\<退出/@exit>',
    '[@buy]',
    '买什么?\\<返回/@main>',
    '[@sell]',
    '卖什么?\\<返回/@main>',
    '[@repair]',
    '修什么?\\<返回/@main>',
    '[~@repair]',
    '修好了.\\<返回/@main>',
    '[@s_repair]',
    '特修什么?\\<返回/@main>',
    '[goods]',
    '木剑 5 1',
    '青铜剑 5 1',
  ].join('\n')],
  ['4tdu-0', [
    '(@buy @sell)',
    '%100',
    '+0',
    '+31',
    '[@main]',
    '欢迎.\\<买/@buy>\\<卖/@sell>\\<退出/@exit>',
    '[goods]',
    '金创药(小量) 5 1',
    '金创药(小)包 5 1',
  ].join('\n')],
  ['6twh-0140', [
    '(@storage @getback)',
    '%100',
    '[@main]',
    '保管物品\\<储存/@storage>\\<取回/@getback>\\<退出/@exit>',
  ].join('\n')],
]);

const NPC_SCRIPTS = new Map<string, string>([
  ['助手阿妍-0', [
    '[@main]',
    '#IF',
    'CHECK [750] 1',
    '#SAY',
    '任务已完成\\<退出/@exit>',
    '#ELSESAY',
    '欢迎新手\\<做任务/@quest1>\\<退出/@exit>',
    '[@quest1]',
    '#ACT',
    'SET [750] 1',
    '#SAY',
    '已接任务\\<退出/@exit>',
  ].join('\n')],
]);

let server: GameServer;
let dir: string;
let url: string;
let base: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim5-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(320, 640));
  writeFileSync(path.join(dir, '0140.map'), buildMapBytes(20, 20));
  const data = makeGameData({
    monsters: [SCARECROW, XP_MOB],
    stdItems: [...ALL_TEST_ITEMS, STD_POTION_BUNDLE],
    monItems: new Map([['经验怪', parseMonItems('1/1 金创药(小量)\n')]]),
    exp: parseExpsIni(Array.from({ length: 40 }, (_, i) => `Level${i + 1}=${(i + 1) * 1000}`).join('\n')),
    mapInfo: parseMapInfo([
      '[0 比奇省 0]',
      '[0140 仓库 0]',
      '0 307,627 -> 0140 2,10',
      '0140 2,11 -> 0 306,628',
    ].join('\n')),
    merchants: parseMerchantTxt([
      '2Twe 0 293 615 铁匠铺老板 0 0 0',
      '4Tdu 0 285 615 边界村小店老板 0 1 0',
      '6Twh 0140 8 9 仓库保管员 0 9 0',
    ].join('\n')),
    npcs: parseNpcsTxt('助手阿妍 0 0 290 611 0 5\n'),
    marketScripts: MARKET_SCRIPTS,
    npcScripts: NPC_SCRIPTS,
    unbind: parseUnbindList('102 金创药(小量)\n'),
  });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 290, y: 615 }, seed: 55, log: () => {},
    data, spawnMaps: [], testHooks: true,
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
  base = `http://127.0.0.1:${server.port}`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

interface Entered {
  id: number;
  x: number;
  y: number;
  bag: ReturnType<typeof decodeItemList>;
}

async function login(c: FakeClient, account: string, create = false): Promise<void> {
  if (create) {
    c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
    await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  }
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
}

async function select(c: FakeClient, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  const bagMsg = await c.take((m) => m.ident === I.SM_BAGITEMS);
  await c.take((m) => m.ident === I.SM_SENDMYMAGIC);
  return { id: logon.recog, x: logon.param, y: logon.tag, bag: decodeItemList(bagMsg.body) };
}

async function enter(c: FakeClient, account: string, name: string, job = 0): Promise<Entered> {
  await login(c, account, true);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  return select(c, name);
}

async function playerHook(body: object): Promise<Record<string, unknown>> {
  const r = await fetch(`${base}/test/player`, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
  return (await r.json()) as Record<string, unknown>;
}

async function spawnHook(body: object): Promise<{ id: number; x: number; y: number }> {
  const r = await fetch(`${base}/test/spawn`, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
  return (await r.json()) as { id: number; x: number; y: number };
}

async function findNpcId(c: FakeClient, npcName: string): Promise<number> {
  const turn = await c.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name === npcName);
  return turn.recog;
}

function itemMsg(ident: number, npcId: number, makeIndex: number, name: string) {
  return makeMessage(ident, { recog: npcId, param: loWord(makeIndex), tag: hiWord(makeIndex) }, encodeString(name));
}

describe('M5 simulation (two fake clients)', () => {
  it('weapon shop: click -> @buy -> detail -> buy -> query/sell -> damage -> @repair & @s_repair', async () => {
    const a = await FakeClient.connect(url);
    await enter(a, 'm5shop1', 'Smith');
    const smithId = await findNpcId(a, '铁匠铺老板');
    const goldRes = await playerHook({ player: 'Smith', gold: 50_000 });
    expect(goldRes).toMatchObject({ gold: 50_000 });
    await a.take((m) => m.ident === I.SM_GOLDCHANGED && m.recog === 50_000);

    // Click merchant -> @buy -> detail list -> buy 青铜剑
    a.send(makeMessage(I.CM_CLICKNPC, { recog: smithId }));
    const mainSay = await a.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === smithId);
    expect(decodeString(mainSay.body)).toContain('<买/@buy>');

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@buy')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('买什么?'));
    const goodsMsg = await a.take((m) => m.ident === I.SM_SENDGOODSLIST && m.recog === smithId);
    const goods = decodeGoodsList(goodsMsg.body);
    expect(goods.find((g) => g.name === '青铜剑')).toMatchObject({ subMenu: 1, price: 990, stock: 5 });

    a.send(makeMessage(I.CM_USERGETDETAILITEM, { recog: smithId, param: 0 }, encodeString('青铜剑')));
    const detailMsg = await a.take((m) => m.ident === I.SM_SENDDETAILGOODSLIST && m.recog === smithId);
    const detail = decodeItemList(detailMsg.body);
    expect(detail.length).toBeGreaterThan(0);
    const swordMakeIdx = detail[0].makeIndex;
    expect(detail[0].duraMax).toBe(990);

    a.send(itemMsg(I.CM_USERBUYITEM, smithId, swordMakeIdx, '青铜剑'));
    const addSword = await a.take((m) => m.ident === I.SM_ADDITEM);
    expect(decodeClientItem(addSword.body).makeIndex).toBe(swordMakeIdx);
    const buyOk = await a.take((m) => m.ident === I.SM_BUYITEM_SUCCESS);
    expect(buyOk.recog).toBe(50_000 - 990);

    // Buy a second 青铜剑 to sell, then query sell price and sell it
    const sword2Idx = detail[1].makeIndex;
    a.send(itemMsg(I.CM_USERBUYITEM, smithId, sword2Idx, '青铜剑'));
    await a.take((m) => m.ident === I.SM_BUYITEM_SUCCESS);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@main')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('欢迎.'));
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@sell')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('卖什么?'));
    await a.take((m) => m.ident === I.SM_SENDUSERSELL && m.recog === smithId);

    a.send(itemMsg(I.CM_MERCHANTQUERYSELLPRICE, smithId, sword2Idx, '青铜剑'));
    const sellPriceMsg = await a.take((m) => m.ident === I.SM_SENDBUYPRICE);
    expect(sellPriceMsg.recog).toBe(495);

    a.send(itemMsg(I.CM_USERSELLITEM, smithId, sword2Idx, '青铜剑'));
    const sellOk = await a.take((m) => m.ident === I.SM_USERSELLITEM_OK);
    expect(sellOk.recog).toBe(50_000 - 990 - 990 + 495);

    // Damage 青铜剑 via bagDura -> @repair (duraMax shrinks + [~@repair] dialog)
    await playerHook({ player: 'Smith', bagDura: { name: '青铜剑', dura: 3000, duraMax: 6000 } });
    const bagUpdated = await a.take((m) => m.ident === I.SM_BAGITEMS);
    expect(decodeItemList(bagUpdated.body).find((i) => i.makeIndex === swordMakeIdx)?.dura).toBe(3000);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@main')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('欢迎.'));
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@repair')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('修什么?'));
    await a.take((m) => m.ident === I.SM_SENDUSERREPAIR && m.recog === smithId);

    a.send(itemMsg(I.CM_MERCHANTQUERYREPAIRCOST, smithId, swordMakeIdx, '青铜剑'));
    const repairCostMsg = await a.take((m) => m.ident === I.SM_SENDREPAIRCOST);
    expect(repairCostMsg.recog).toBeGreaterThan(0);

    a.send(itemMsg(I.CM_USERREPAIRITEM, smithId, swordMakeIdx, '青铜剑'));
    const repOk = await a.take((m) => m.ident === I.SM_USERREPAIRITEM_OK);
    expect([repOk.param, repOk.tag]).toEqual([5900, 5900]); // 6000 - floor(3000 / 30)
    const afterRepairSay = await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('修好了.'));
    expect(decodeString(afterRepairSay.body)).toContain('修好了.');

    // Damage again -> @s_repair preserves duraMax (5900)
    await playerHook({ player: 'Smith', bagDura: { name: '青铜剑', dura: 2900 } });
    await a.take((m) => m.ident === I.SM_BAGITEMS);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@main')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('欢迎.'));
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: smithId }, encodeString('@s_repair')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && decodeString(m.body).includes('特修什么?'));
    await a.take((m) => m.ident === I.SM_SENDUSERREPAIR && m.recog === smithId);

    a.send(itemMsg(I.CM_MERCHANTQUERYREPAIRCOST, smithId, swordMakeIdx, '青铜剑'));
    const sRepairCost = await a.take((m) => m.ident === I.SM_SENDREPAIRCOST);
    expect(sRepairCost.recog).toBeGreaterThan(repairCostMsg.recog);

    a.send(itemMsg(I.CM_USERREPAIRITEM, smithId, swordMakeIdx, '青铜剑'));
    const sRepOk = await a.take((m) => m.ident === I.SM_USERREPAIRITEM_OK);
    expect([sRepOk.param, sRepOk.tag]).toEqual([5900, 5900]);
    await a.close();
  }, 20_000);

  it('potion shop bundle unbinding: buys 金创药(小)包 and CM_EAT unbinds 6 金创药(小量)', async () => {
    const a = await FakeClient.connect(url);
    await enter(a, 'm5pot1', 'PotBuyer');
    const potId = await findNpcId(a, '边界村小店老板');
    await playerHook({ player: 'PotBuyer', gold: 5000 });
    await a.take((m) => m.ident === I.SM_GOLDCHANGED && m.recog === 5000);

    a.send(makeMessage(I.CM_CLICKNPC, { recog: potId }));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === potId);
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: potId }, encodeString('@buy')));
    const goodsMsg = await a.take((m) => m.ident === I.SM_SENDGOODSLIST && m.recog === potId);
    expect(decodeGoodsList(goodsMsg.body).find((g) => g.name === '金创药(小)包')?.subMenu).toBe(0);

    a.send(itemMsg(I.CM_USERBUYITEM, potId, 0, '金创药(小)包'));
    const addBundle = await a.take((m) => m.ident === I.SM_ADDITEM);
    const bundleItem = decodeClientItem(addBundle.body);
    expect(bundleItem.name).toBe('金创药(小)包');
    await a.take((m) => m.ident === I.SM_BUYITEM_SUCCESS);

    a.send(makeMessage(I.CM_EAT, { recog: bundleItem.makeIndex }, encodeString('金创药(小)包')));
    const addedPotions: string[] = [];
    for (let i = 0; i < 6; i++) {
      const m = await a.take((msg) => msg.ident === I.SM_ADDITEM);
      addedPotions.push(decodeClientItem(m.body).name);
    }
    await a.take((m) => m.ident === I.SM_EAT_OK);
    expect(addedPotions).toEqual(new Array(6).fill('金创药(小量)'));
    await a.close();
  }, 20_000);

  it('gate transition 0 (307,627) -> 0140 (2,10), indoor storage deposit/getback, and persistence across CM_SOFTCLOSE + reconnect', async () => {
    const a = await FakeClient.connect(url);
    const me = await enter(a, 'm5store1', 'Keeper');
    const candle = me.bag.find((i) => i.name === '蜡烛')!;
    const sword = me.bag.find((i) => i.name === '木剑')!;
    const helperId = await findNpcId(a, '助手阿妍');

    // Set quest flag [750] = 1 via NPC script
    a.send(makeMessage(I.CM_CLICKNPC, { recog: helperId }));
    const hSay = await a.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === helperId);
    expect(decodeString(hSay.body)).toContain('<做任务/@quest1>');
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: helperId }, encodeString('@quest1')));
    const qSay = await a.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === helperId);
    expect(decodeString(qSay.body)).toContain('已接任务');

    // Move next to gate 0 (307, 627) and walk onto it
    const moveRes = await playerHook({ player: 'Keeper', move: { map: '0', x: 306, y: 627 } });
    expect(moveRes).toMatchObject({ map: '0', x: 306, y: 627 });
    await a.take((m) => m.ident === I.SM_NEWMAP && decodeString(m.body) === '0');
    a.send(actionMessage(I.CM_WALK, 307, 627, 2));

    const newMap = await a.take((m) => m.ident === I.SM_NEWMAP && decodeString(m.body) === '0140');
    expect([newMap.param, newMap.tag]).toEqual([2, 10]);
    await a.take((m) => m.ident === I.SM_ACTION_GOOD);

    // Click indoor 仓库保管员, deposit & withdraw 蜡烛, then deposit 木剑 to persist
    const whId = await findNpcId(a, '仓库保管员');
    a.send(makeMessage(I.CM_CLICKNPC, { recog: whId }));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === whId);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: whId }, encodeString('@storage')));
    await a.take((m) => m.ident === I.SM_SENDUSERSTORAGEITEM && m.recog === whId);
    a.send(itemMsg(I.CM_USERSTORAGEITEM, whId, candle.makeIndex, '蜡烛'));
    await a.take((m) => m.ident === I.SM_STORAGE_OK);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: whId }, encodeString('@main')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY);
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: whId }, encodeString('@getback')));
    const saveList = await a.take((m) => m.ident === I.SM_SAVEITEMLIST && m.recog === whId);
    expect(decodeItemList(saveList.body).map((i) => i.name)).toEqual(['蜡烛']);

    a.send(itemMsg(I.CM_USERTAKEBACKSTORAGEITEM, whId, candle.makeIndex, '蜡烛'));
    const takenBack = await a.take((m) => m.ident === I.SM_ADDITEM);
    expect(decodeClientItem(takenBack.body).makeIndex).toBe(candle.makeIndex);
    await a.take((m) => m.ident === I.SM_TAKEBACKSTORAGEITEM_OK && m.recog === candle.makeIndex);

    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: whId }, encodeString('@main')));
    await a.take((m) => m.ident === I.SM_MERCHANTSAY);
    a.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: whId }, encodeString('@storage')));
    await a.take((m) => m.ident === I.SM_SENDUSERSTORAGEITEM && m.recog === whId);
    a.send(itemMsg(I.CM_USERSTORAGEITEM, whId, sword.makeIndex, '木剑'));
    await a.take((m) => m.ident === I.SM_STORAGE_OK);

    // Also enable allowGroup to verify persistence across softclose + reconnect
    a.send(makeMessage(I.CM_GROUPMODE, { param: 1 }));
    await a.take((m) => m.ident === I.SM_GROUPMODECHANGED && m.param === 1);

    // CM_SOFTCLOSE -> close socket -> reconnect on new FakeClient -> verify storage, allowGroup & quest flag [750]
    a.send(makeMessage(I.CM_SOFTCLOSE));
    await a.close();

    const a2 = await FakeClient.connect(url);
    await login(a2, 'm5store1', false);
    const reEntered = await select(a2, 'Keeper');
    expect(reEntered.bag.some((i) => i.makeIndex === sword.makeIndex)).toBe(false);
    const gm = await a2.take((m) => m.ident === I.SM_GROUPMODECHANGED);
    expect(gm.param).toBe(1);

    const wh2Id = await findNpcId(a2, '仓库保管员');
    a2.send(makeMessage(I.CM_CLICKNPC, { recog: wh2Id }));
    await a2.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === wh2Id);
    a2.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: wh2Id }, encodeString('@getback')));
    const persistedStorage = await a2.take((m) => m.ident === I.SM_SAVEITEMLIST && m.recog === wh2Id);
    expect(decodeItemList(persistedStorage.body).map((i) => i.makeIndex)).toEqual([sword.makeIndex]);

    // Walk onto return gate 0140 (2,11) -> 0 (306,628), move near 助手阿妍, verify CHECK [750] 1 branch
    a2.send(actionMessage(I.CM_WALK, 2, 11, 4));
    const backMap = await a2.take((m) => m.ident === I.SM_NEWMAP && decodeString(m.body) === '0');
    expect([backMap.param, backMap.tag]).toEqual([306, 628]);

    await playerHook({ player: 'Keeper', move: { map: '0', x: 290, y: 612 } });
    await a2.take((m) => m.ident === I.SM_NEWMAP);
    const helper2Id = await findNpcId(a2, '助手阿妍');
    a2.send(makeMessage(I.CM_CLICKNPC, { recog: helper2Id }));
    const persistedQuest = await a2.take((m) => m.ident === I.SM_MERCHANTSAY && m.recog === helper2Id);
    expect(decodeString(persistedQuest.body)).toContain('任务已完成');
    await a2.close();
  }, 30_000);

  it('chat, @AllowMsg, !shout, NPC invulnerability, group formation, !!group chat, 1.3x XP split [65,65], and group drop pickup', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const alice = await enter(a, 'm5chat1', 'Alice');
    await enter(b, 'm5chat2', 'Bob');
    await a.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name === 'Bob');
    await b.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name === 'Alice');

    // NPC invulnerability: swinging at 助手阿妍 at (290, 611) produces no struck/death
    await playerHook({ player: 'Alice', move: { map: '0', x: 290, y: 612 } });
    await a.take((m) => m.ident === I.SM_NEWMAP);
    a.send(actionMessage(I.CM_HIT, 290, 612, 0));
    await a.take((m) => m.ident === I.SM_ACTION_GOOD);
    expect(a.received.some((m) => m.ident === I.SM_STRUCK || m.ident === I.SM_NOWDEATH)).toBe(false);

    // Normal CM_SAY -> SM_HEAR to both
    a.send(makeMessage(I.CM_SAY, {}, encodeString('hello world')));
    const hearA = await a.take((m) => m.ident === I.SM_HEAR && m.recog === alice.id);
    const hearB = await b.take((m) => m.ident === I.SM_HEAR && m.recog === alice.id);
    expect(decodeString(hearA.body)).toBe('Alice:hello world');
    expect(decodeString(hearB.body)).toBe('Alice:hello world');

    // Whisper /Bob secret -> SM_WHISPER to Bob
    a.send(makeMessage(I.CM_SAY, {}, encodeString('/Bob secret')));
    const whisp = await b.take((m) => m.ident === I.SM_WHISPER && m.recog === alice.id);
    expect(decodeString(whisp.body)).toBe('Alice=> secret');

    // @AllowMsg blocks whisper and replies with red sysmsg to sender
    a.send(makeMessage(I.CM_SAY, {}, encodeString('@AllowMsg')));
    const toggleOff = await a.take((m) => m.ident === I.SM_SYSMESSAGE);
    expect(decodeString(toggleOff.body)).toBe('[禁止私聊]');
    b.send(makeMessage(I.CM_SAY, {}, encodeString('/Alice blocked')));
    const refused = await b.take((m) => m.ident === I.SM_SYSMESSAGE);
    expect(decodeString(refused.body)).toContain('拒绝私聊');
    a.send(makeMessage(I.CM_SAY, {}, encodeString('@AllowMsg')));
    await a.take((m) => m.ident === I.SM_SYSMESSAGE && decodeString(m.body) === '[允许私聊]');

    // !shout rejected below level 8, accepted at level 8 with recog = 0
    b.send(makeMessage(I.CM_SAY, {}, encodeString('!too low')));
    const lowShout = await b.take((m) => m.ident === I.SM_SYSMESSAGE);
    expect(decodeString(lowShout.body)).toContain('8级以上');

    // Wait past the 3s anti-flood window before the next chat burst
    await new Promise((r) => setTimeout(r, 3100));

    await playerHook({ player: 'Alice', level: 8 });
    await playerHook({ player: 'Bob', level: 8 });
    await a.take((m) => m.ident === I.SM_LEVELUP && m.param === 8);
    await b.take((m) => m.ident === I.SM_LEVELUP && m.param === 8);

    a.send(makeMessage(I.CM_SAY, {}, encodeString('!all hear')));
    const shoutA = await a.take((m) => m.ident === I.SM_HEAR && m.recog === 0);
    const shoutB = await b.take((m) => m.ident === I.SM_HEAR && m.recog === 0);
    expect(decodeString(shoutA.body)).toBe('(!)Alice: all hear');
    expect(decodeString(shoutB.body)).toBe('(!)Alice: all hear');

    // Group creation & !! group chat
    b.send(makeMessage(I.CM_GROUPMODE, { param: 1 }));
    await b.take((m) => m.ident === I.SM_GROUPMODECHANGED && m.param === 1);
    a.send(makeMessage(I.CM_CREATEGROUP, {}, encodeString('Bob')));
    await a.take((m) => m.ident === I.SM_CREATEGROUP_OK);
    const memA = await a.take((m) => m.ident === I.SM_GROUPMEMBERS);
    const memB = await b.take((m) => m.ident === I.SM_GROUPMEMBERS);
    expect([decodeString(memA.body), decodeString(memB.body)]).toEqual(['Alice/Bob', 'Alice/Bob']);

    a.send(makeMessage(I.CM_SAY, {}, encodeString('!!team up')));
    const gColor = makeWord(196, 255);
    const gMsgA = await a.take((m) => m.ident === I.SM_SYSMESSAGE && m.param === gColor);
    const gMsgB = await b.take((m) => m.ident === I.SM_SYSMESSAGE && m.param === gColor);
    expect([decodeString(gMsgA.body), decodeString(gMsgB.body)]).toEqual(['#Alice: team up', '#Alice: team up']);

    // Shared group XP (100 * 1.3 = 130 -> [65, 65]) & group mate picks up locked drop
    await playerHook({ player: 'Alice', move: { map: '0', x: 295, y: 620 } });
    await playerHook({ player: 'Bob', move: { map: '0', x: 295, y: 622 } });
    await a.take((m) => m.ident === I.SM_NEWMAP);
    await b.take((m) => m.ident === I.SM_NEWMAP);

    const mob = await spawnHook({ player: 'Alice', monster: '经验怪', dx: 1, dy: 0, hp: 1 });
    let dead = false;
    for (let i = 0; i < 30 && !dead; i++) {
      a.send(actionMessage(I.CM_HIT, 295, 620, 2));
      await a.take((m) => m.ident === I.SM_ACTION_GOOD || m.ident === I.SM_ACTION_FAIL);
      try {
        await a.take((m) => m.ident === I.SM_NOWDEATH && m.recog === mob.id, 700);
        dead = true;
      } catch {
        // retry swing on miss
      }
    }
    expect(dead).toBe(true);

    const xpA = await a.take((m) => m.ident === I.SM_WINEXP);
    const xpB = await b.take((m) => m.ident === I.SM_WINEXP);
    expect([xpA.param, xpB.param]).toEqual([65, 65]);

    const dropShow = await b.take((m) => m.ident === I.SM_ITEMSHOW && decodeString(m.body) === '金创药(小量)');
    // Bob (not the killer, but group mate within 2 min lock) moves to the drop and picks it up
    await playerHook({ player: 'Bob', move: { map: '0', x: dropShow.param, y: dropShow.tag } });
    await b.take((m) => m.ident === I.SM_NEWMAP);
    b.send(makeMessage(I.CM_PICKUP, { param: dropShow.param, tag: dropShow.tag }));
    const picked = await b.take((m) => m.ident === I.SM_ADDITEM && decodeClientItem(m.body).name === '金创药(小量)');
    expect(decodeClientItem(picked.body).name).toBe('金创药(小量)');
    await b.take((m) => m.ident === I.SM_ITEMHIDE && m.recog === dropShow.recog);

    await a.close();
    await b.close();
  }, 40_000);
});
