// M3 simulation: fake WebSocket clients against the real server loop (10 ms ticks, real time).
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { dressOf, weaponOf } from '@mir2/shared/game/feature';
import { U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { decodeAbility, decodeItemList, decodeUseItems, type ClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { makeLong } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { ALL_TEST_ITEMS, HALF_ORC } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;
let base: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim3-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  const data = makeGameData({ monsters: [HALF_ORC], stdItems: [...ALL_TEST_ITEMS], exp: parseExpsIni('Level1=100\nLevel2=200\n') });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 33, log: () => {},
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
  bag: ClientItem[];
}

/** Selects the character and reads the logon messages up to SM_BAGITEMS. */
async function select(c: FakeClient, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  const bag = await c.take((m) => m.ident === I.SM_BAGITEMS);
  return { id: logon.recog, bag: decodeItemList(bag.body) };
}

async function enter(c: FakeClient, account: string, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  return select(c, name);
}

async function hook(pathName: string, body: object): Promise<void> {
  const r = await fetch(base + pathName, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
}

const byName = (bag: ClientItem[], name: string): ClientItem => bag.find((i) => i.name === name)!;

describe('M3 simulation (fake clients)', () => {
  it('equip, eat, die, Restart: others see the new look; the bag stays; the player comes back at home with HP 14', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const me = await enter(a, 'simchar1', 'Hugo');
    expect(me.bag.map((i) => i.name)).toEqual(['蜡烛', '金创药(小量)', '木剑', '布衣(男)']);
    await enter(b, 'simchar2', 'Ivan');
    await b.take((m) => m.ident === I.SM_TURN && m.recog === me.id, 3000).catch(() => null);

    // Wear the sword and the cloth: SM_TAKEON_OK to the wearer, SM_FEATURECHANGED to the viewer.
    for (const [slot, name] of [[U_WEAPON, '木剑'], [U_DRESS, '布衣(男)']] as const) {
      a.send(makeMessage(I.CM_TAKEONITEM, { recog: byName(me.bag, name).makeIndex, param: slot }, encodeString(name)));
      await a.take((m) => m.ident === I.SM_TAKEON_OK);
    }
    const ability = await a.take((m) => m.ident === I.SM_ABILITY && decodeAbility(m.body).ac.hi === 2);
    expect(decodeAbility(ability.body).dc).toEqual({ lo: 3, hi: 6 });
    let feature = 0;
    for (let i = 0; i < 2; i++) {
      const f = await b.take((m) => m.ident === I.SM_FEATURECHANGED && m.recog === me.id);
      feature = makeLong(f.param, f.tag) >>> 0;
    }
    expect([dressOf(feature), weaponOf(feature)]).toEqual([2, 2]);

    // Drink the small HP potion at 5 HP: the pool heals 5 HP per step.
    await hook('/test/player', { player: 'Hugo', hp: 5 });
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 5);
    a.send(makeMessage(I.CM_EAT, { recog: byName(me.bag, '金创药(小量)').makeIndex }, encodeString('金创药(小量)')));
    await a.take((m) => m.ident === I.SM_EAT_OK);
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 10, 3000);
    // 10, 15, then 19 = full: the pool empties (ObjBase.pas:3845-3853).
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 19, 3000);

    // Die next to a half-orc with 1 HP: human player keeps bag items; the corpse stays.
    await hook('/test/player', { player: 'Hugo', hp: 1 });
    const r = await fetch(`${base}/test/spawn`, { method: 'POST', body: JSON.stringify({ player: 'Hugo', monster: '半兽人', dx: 1, dy: 0 }) });
    expect(r.status).toBe(200);
    await a.take((m) => m.ident === I.SM_NOWDEATH && m.recog === me.id, 30_000);
    expect(b.received.some((m) => m.ident === I.SM_ITEMSHOW)).toBe(false);

    // Restart: CM_SOFTCLOSE, the character list, select again.
    a.send(makeMessage(I.CM_SOFTCLOSE), makeMessage(I.CM_QUERYCHR));
    await a.take((m) => m.ident === I.SM_QUERYCHR);
    a.received.length = 0;
    a.send(makeMessage(I.CM_SELCHR, {}, encodeString('Hugo')));
    const logon = await a.take((m) => m.ident === I.SM_LOGON);
    expect([Math.abs(logon.param - 30) <= 2, Math.abs(logon.tag - 30) <= 2]).toEqual([true, true]);
    const ab = decodeAbility((await a.take((m) => m.ident === I.SM_ABILITY)).body);
    expect(ab.hp).toBe(14);
    const worn = decodeUseItems((await a.take((m) => m.ident === I.SM_SENDUSEITEMS)).body);
    expect(worn.map((u) => [u.slot, u.item.name])).toEqual([[U_DRESS, '布衣(男)'], [U_WEAPON, '木剑']]);
    expect(decodeItemList((await a.take((m) => m.ident === I.SM_BAGITEMS)).body).map((i) => i.name)).toEqual(['蜡烛']);
    await a.close();
    await b.close();
  }, 60_000);

  it('the player test hook gives items and refuses an unknown player', async () => {
    const c = await FakeClient.connect(url);
    await enter(c, 'simchar3', 'Jack');
    await hook('/test/player', { player: 'Jack', give: ['太阳水'] });
    const add = await c.take((m) => m.ident === I.SM_ADDITEM);
    expect(decodeItemList(new Uint8Array([1, ...add.body]))[0].name).toBe('太阳水');
    const r = await fetch(`${base}/test/player`, { method: 'POST', body: JSON.stringify({ player: 'nobody', hp: 3 }) });
    expect(r.status).toBe(404);
    await c.close();
  });
});
