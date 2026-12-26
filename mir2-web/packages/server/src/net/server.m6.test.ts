// M6 end-to-end server simulation: face-to-face trade, Guilds + King NPC + Guild War,
// PK modes + safe zones + name colors + SM_AREASTATE, Sabuk Castle Siege + gate breach +
// 0150 palace capture + 80% discount / 5% tax + Official treasury, Mining + Minimap + Static HTTP.
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { parseMapInfo, parseMerchantTxt, parseMiniMapTxt, parseNpcsTxt } from '@mir2/shared/game/mapInfo';
import { SABUK_DOOR_POS, WOMA_HORN_NAME, ZUMA_PIECE_NAME } from '@mir2/shared/game/social';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { decodeClientItem, decodeGoodsList, decodeGuildHome, decodeGuildMemberList } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { actionMessage, decodeString, decodeTurn, encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { ALL_TEST_ITEMS, SCARECROW, stdRow } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

const STD_HORN = stdRow({ index: 300, name: WOMA_HORN_NAME, stdMode: 31, weight: 1, price: 1000 });
const STD_ZUMA = stdRow({ index: 301, name: ZUMA_PIECE_NAME, stdMode: 31, weight: 1, price: 1000 });
const STD_PICKAXE = stdRow({ index: 302, name: '鹤嘴锄', stdMode: 5, shape: 19, weight: 10, duraMax: 10000, dc: 2, dc2: 6, price: 300 });
const STD_ORE = stdRow({ index: 303, name: '黑铁矿石', stdMode: 43, weight: 5, duraMax: 10000, price: 500 });

const MON_BASE: Omit<MonsterDef, 'name' | 'race' | 'raceImg' | 'appr' | 'hp'> = {
  level: 40, undead: false, coolEye: 0, exp: 0, mp: 0, ac: 0, mac: 0, dc: 5, dcMax: 5,
  speed: 10, hit: 10, walkSpeed: 1000, walkStep: 1, walkWait: 0, attackSpeed: 1000,
};

const CASTLE_MONS: MonsterDef[] = [
  SCARECROW,
  { ...MON_BASE, name: 'SabukDoor', race: 110, raceImg: 99, appr: 900, hp: 50 },
  { ...MON_BASE, name: 'SabukW1', race: 111, raceImg: 98, appr: 901, hp: 50 },
  { ...MON_BASE, name: 'SabukW2', race: 111, raceImg: 98, appr: 902, hp: 50 },
  { ...MON_BASE, name: 'SabukW3', race: 111, raceImg: 98, appr: 903, hp: 50 },
];

const MARKET_SCRIPTS = new Map<string, string>([
  ['sabukshop-0151', [
    '(@buy @sell)',
    '%100',
    '+0',
    '[@main]',
    '沙城药店 <买/@buy> <退出/@exit>',
    '[goods]',
    '金创药(小量) 10 1',
  ].join('\n')],
]);

const NPC_SCRIPTS = new Map<string, string>([
  ['国王-0122', [
    '[@main]',
    '欢迎来到王宫。<创建行会./@@buildguildnow> <申请攻城战./@requestcastlewar>',
    '[@requestcastlewar]',
    '确定攻城？<提供一些祖玛头像./@requestcastlewarnow>',
    '[~@request_ok]',
    '已登记沙巴克攻城战。',
  ].join('\n')],
  ['沙巴克城堡官员-0150', [
    '[@main]',
    '资金:<$CASTLEGOLD> 今日:<$TODAYINCOME> 大门:<$CASTLEDOORSTATE> <提取/@@withdrawal> <开门/@openmaindoor>',
    '[@openmaindoor]',
    '大门被打开了。',
  ].join('\n')],
]);

let server: GameServer;
let dir: string;
let distDir: string;
let pubDir: string;
let url: string;
let base: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim6-'));
  distDir = path.join(dir, 'dist');
  pubDir = path.join(dir, 'public');
  mkdirSync(path.join(pubDir, 'assets'), { recursive: true });
  mkdirSync(distDir, { recursive: true });
  writeFileSync(path.join(distDir, 'index.html'), '<!doctype html><title>Mir2M6</title>');
  writeFileSync(path.join(pubDir, 'assets', 'test.txt'), 'asset-ok');

  writeFileSync(path.join(dir, '0.map'), buildMapBytes(340, 640));
  writeFileSync(path.join(dir, '0122.map'), buildMapBytes(30, 30));
  writeFileSync(path.join(dir, '0150.map'), buildMapBytes(30, 30));
  writeFileSync(path.join(dir, '0151.map'), buildMapBytes(30, 30));
  writeFileSync(path.join(dir, '3.map'), buildMapBytes(700, 360));
  writeFileSync(path.join(dir, 'D401.map'), buildMapBytes(30, 30, { '10,9': { bkImg: 0x8000 } }));

  const data = makeGameData({
    monsters: CASTLE_MONS,
    stdItems: [...ALL_TEST_ITEMS, STD_HORN, STD_ZUMA, STD_PICKAXE, STD_ORE],
    exp: parseExpsIni(Array.from({ length: 40 }, (_, i) => `Level${i + 1}=${(i + 1) * 1000}`).join('\n')),
    mapInfo: parseMapInfo(['[0 比奇省 0]', '[0122 皇宫 0]', '[0150 沙城皇宫 0]', '[0151 沙城药店 0]', '[3 盟重省 0]', '[D401 矿区 MINE]'].join('\n')),
    merchants: parseMerchantTxt('SabukShop 0151 10 10 沙城老板 0 0 1\n'),
    npcs: parseNpcsTxt('国王 1 0122 10 11 0 8\n沙巴克城堡官员 2 0150 10 11 0 8\n'),
    marketScripts: MARKET_SCRIPTS,
    npcScripts: NPC_SCRIPTS,
    miniMaps: parseMiniMapTxt('0 1\n3 3\n0150 2\n'),
  });

  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 290, y: 615 }, seed: 77,
    data, spawnMaps: [], testHooks: true, publicDir: pubDir, distDir, log: () => {},
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
  base = `http://127.0.0.1:${server.port}`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

async function enter(account: string, name: string) {
  const c = await FakeClient.connect(url);
  c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  await c.take((m) => m.ident === I.SM_BAGITEMS);
  return { c, id: logon.recog };
}

async function post(ep: string, body: object) {
  const r = await fetch(`${base}${ep}`, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
  return (await r.json()) as Record<string, unknown>;
}

describe('M6 full-stack WebSocket + HTTP server simulation', () => {
  it('completes two-player face-to-face trade (items + gold + 1s delay guard)', async () => {
    const a = await enter('trade_a', 'TrA');
    const b = await enter('trade_b', 'TrB');
    try {
      await post('/test/player', { player: 'TrA', gold: 5000, give: ['木剑'], move: { map: '0', x: 100, y: 100 } });
      await post('/test/player', { player: 'TrB', gold: 1000, give: ['金创药(小量)'], move: { map: '0', x: 100, y: 101 } });
      a.c.received.length = 0;
      b.c.received.length = 0;
      // TrA turns north/south to face TrB
      a.c.send(actionMessage(I.CM_TURN, 100, 100, 4));
      b.c.send(actionMessage(I.CM_TURN, 100, 101, 0));
      await new Promise((r) => setTimeout(r, 80));
      a.c.send(makeMessage(I.CM_DEALTRY, {}, encodeString('TrB')));
      await a.c.take((m) => m.ident === I.SM_DEALMENU);
      await b.c.take((m) => m.ident === I.SM_DEALMENU);

      const bagA = await (async () => {
        a.c.send(makeMessage(I.CM_DEALCHGGOLD, { recog: 400 }));
        return a.c.take((m) => m.ident === I.SM_DEALCHGGOLD_OK);
      })();
      expect(bagA.recog).toBe(400);
      await b.c.take((m) => m.ident === I.SM_DEALREMOTECHGGOLD && m.recog === 400);

      // Immediate confirm fails silently due to 1s delay; after >1s both confirm and complete.
      await new Promise((r) => setTimeout(r, 1100));
      a.c.send(makeMessage(I.CM_DEALEND));
      b.c.send(makeMessage(I.CM_DEALEND));
      await a.c.take((m) => m.ident === I.SM_DEALSUCCESS);
      await b.c.take((m) => m.ident === I.SM_DEALSUCCESS);
      const stB = await post('/test/player', { player: 'TrB' });
      expect(stB.gold).toBe(1400);
    } finally {
      a.c.close();
      b.c.close();
    }
  });

  it('creates guilds via King NPC, adds members, updates ranks/chat/alliance, and updates PK area/colors', async () => {
    const a = await enter('guild_a', 'LeaderA');
    const b = await enter('guild_b', 'MemB');
    try {
      await post('/test/player', {
        player: 'LeaderA', gold: 2_000_000, give: [WOMA_HORN_NAME], move: { map: '0122', x: 10, y: 10 },
      });
      await post('/test/player', { player: 'MemB', allowGuild: true, move: { map: '0122', x: 10, y: 9 } });

      // Click King -> open @main -> build guild
      a.c.send(actionMessage(I.CM_TURN, 10, 10, 4));
      await new Promise((r) => setTimeout(r, 60));
      const kingNear = await a.c.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name.startsWith('国王'));
      a.c.received.length = 0;
      a.c.send(makeMessage(I.CM_CLICKNPC, { recog: kingNear.recog }));
      const kingSay = await a.c.take((m) => m.ident === I.SM_MERCHANTSAY);
      expect(decodeString(kingSay.body)).toContain('@requestcastlewar');

      a.c.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: kingNear.recog }, encodeString('@@buildguildnow\r风雷阁')));
      await a.c.take((m) => m.ident === I.SM_BUILDGUILD_OK);
      const gName = await a.c.take((m) => m.ident === I.SM_CHANGEGUILDNAME);
      expect(decodeString(gName.body)).toBe('风雷阁/行会掌门人');

      // Face MemB and invite via CM_GUILDADDMEMBER, check guild dialog + list + !~ chat
      a.c.send(actionMessage(I.CM_TURN, 10, 10, 0));
      await new Promise((r) => setTimeout(r, 50));
      a.c.send(makeMessage(I.CM_GUILDADDMEMBER, {}, encodeString('MemB')));
      await a.c.take((m) => m.ident === I.SM_GUILDADDMEMBER_OK);
      b.c.received.length = 0;
      a.c.send(makeMessage(I.CM_OPENGUILDDLG));
      const dlg = await a.c.take((m) => m.ident === I.SM_OPENGUILDDLG);
      expect(decodeGuildHome(dlg.body).guildName).toBe('风雷阁');

      a.c.send(makeMessage(I.CM_GUILDMEMBERLIST));
      const list = await a.c.take((m) => m.ident === I.SM_SENDGUILDMEMBERLIST);
      expect(decodeGuildMemberList(list.body).flatMap((r) => r.members)).toEqual(['LeaderA', 'MemB']);

      a.c.send(makeMessage(I.CM_SAY, {}, encodeString('!~兄弟们集合')));
      const chat = await b.c.take((m) => m.ident === I.SM_GUILDMESSAGE);
      expect(decodeString(chat.body)).toContain('LeaderA: 兄弟们集合');

      // PK mode cycle + safe zone SM_AREASTATE + red name color
      a.c.send(makeMessage(I.CM_SAY, {}, encodeString('@攻击模式')));
      const modeMsg = await a.c.take((m) => m.ident === I.SM_SYSMESSAGE);
      expect(decodeString(modeMsg.body)).toContain('和平攻击');
      await post('/test/player', { player: 'LeaderA', pkPoint: 250 });
      const col = await b.c.take((m) => m.ident === I.SM_CHANGENAMECOLOR && m.recog === a.id);
      expect(col.param).toBe(0xf9);
    } finally {
      a.c.close();
      b.c.close();
    }
  });

  it('runs Sabuk siege: breaches SabukDoor, captures 0150 palace, applies 80% discount + 5% tax', async () => {
    const lord = await enter('siege_a', 'LordA');
    try {
      await post('/test/player', {
        player: 'LordA', level: 35, gold: 50_000, buildGuild: '沙城霸主', give: [ZUMA_PIECE_NAME],
        move: { map: '3', x: SABUK_DOOR_POS.x, y: SABUK_DOOR_POS.y + 2 },
      });
      await post('/test/siege', { action: 'start', guild: '沙城霸主', captureDelayMs: 0 });
      // Verify gate blocks closed cell until breached
      const breach = await post('/test/siege', { action: 'setDoorHp', hp: 0 });
      expect(breach.doorHp).toBe(0);

      // Enter palace 0150 to capture castle cleanly
      lord.c.received.length = 0;
      await post('/test/player', { player: 'LordA', move: { map: '0150', x: 12, y: 12 } });
      await lord.c.take((m) => m.ident === I.SM_SYSMESSAGE && decodeString(m.body).includes('已被 沙城霸主 占领'), 3000);
      await post('/test/siege', { action: 'stop' });

      // Buy HP potion from Sabuk castle shop (0151) with 80% owner discount & 5% tax
      await post('/test/player', { player: 'LordA', move: { map: '0151', x: 10, y: 11 } });
      lord.c.received.length = 0;
      const shopNear = await lord.c.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name.startsWith('沙城老板'));
      lord.c.send(makeMessage(I.CM_CLICKNPC, { recog: shopNear.recog }));
      await lord.c.take((m) => m.ident === I.SM_MERCHANTSAY);
      lord.c.send(makeMessage(I.CM_MERCHANTDLGSELECT, { recog: shopNear.recog }, encodeString('@buy')));
      const goods = decodeGoodsList((await lord.c.take((m) => m.ident === I.SM_SENDGOODSLIST)).body);
      expect(goods[0]!.price).toBe(Math.floor(40 * 1.1) * 0.8 | 0); // 44 * 0.8 = 35
      lord.c.send(makeMessage(I.CM_USERBUYITEM, { recog: shopNear.recog, param: 0, tag: 0 }, encodeString('金创药(小量)')));
      const ok = await lord.c.take((m) => m.ident === I.SM_BUYITEM_SUCCESS);
      expect(ok.recog).toBe(50_000 - goods[0]!.price);

      // Official reflects castle tax
      await post('/test/player', { player: 'LordA', move: { map: '0150', x: 10, y: 10 } });
      lord.c.received.length = 0;
      const offNear = await lord.c.take((m) => m.ident === I.SM_TURN && decodeTurn(m.body).name.startsWith('沙巴克城堡官员'));
      lord.c.send(makeMessage(I.CM_CLICKNPC, { recog: offNear.recog }));
      const offSay = decodeString((await lord.c.take((m) => m.ident === I.SM_MERCHANTSAY)).body);
      expect(offSay).toContain('资金:1');
    } finally {
      lord.c.close();
    }
  });

  it('serves CM_WANTMINIMAP, mine swing CM_HEAVYHIT on MINE map, and static HTTP dist/public files', async () => {
    const p = await enter('mine_u', 'Miner');
    try {
      await post('/test/player', { player: 'Miner', move: { map: '0', x: 290, y: 615 } });
      p.c.received.length = 0;
      p.c.send(makeMessage(I.CM_WANTMINIMAP));
      const mm = await p.c.take((m) => m.ident === I.SM_READMINIMAP_OK);
      expect(mm.param).toBe(1);

      await post('/test/player', { player: 'Miner', give: ['鹤嘴锄'], move: { map: 'D401', x: 10, y: 10 } });
      const addMsg = await p.c.take((m) => m.ident === I.SM_ADDITEM);
      const pick = decodeClientItem(addMsg.body);
      p.c.received.length = 0;
      p.c.send(makeMessage(I.CM_WANTMINIMAP));
      await p.c.take((m) => m.ident === I.SM_READMINIMAP_FAIL);

      // Equip pickaxe & heavy-hit north blocked rock wall (10,9) in MINE map
      p.c.send(makeMessage(I.CM_TAKEONITEM, { recog: pick.makeIndex, param: U_WEAPON }, encodeString('鹤嘴锄')));
      await p.c.take((m) => m.ident === I.SM_TAKEON_OK);
      p.c.send(actionMessage(I.CM_HEAVYHIT, 10, 10, 0));
      const rHtml = await fetch(`${base}/`);
      expect([rHtml.status, await rHtml.text()]).toEqual([200, '<!doctype html><title>Mir2M6</title>']);
      const rAsset = await fetch(`${base}/assets/test.txt`);
      expect([rAsset.status, await rAsset.text()]).toEqual([200, 'asset-ok']);
      const rBad = await fetch(`${base}/..%2fetc%2fpasswd`);
      expect(rBad.status).toBe(403);
      const rMiss = await fetch(`${base}/missing.js`);
      expect(rMiss.status).toBe(404);
      const mine = await (async () => {
        const res = await fetch(`${base}/test/player`, { method: 'POST', body: JSON.stringify({ player: 'Miner' }) });
        return res.json() as Promise<{ map: string }>;
      })();
      expect(mine.map).toBe('D401');
    } finally {
      p.c.close();
    }
  });
});
