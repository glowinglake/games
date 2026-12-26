// M2 simulation: fake WebSocket clients against the real server loop (10 ms ticks, real time).
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { decodeStruck } from '@mir2/shared/protocol/bodies';
import { actionMessage, encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { makeGameData } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { HALF_ORC, SCARECROW, STD_SWORD } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;
let hook: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim2-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  const data = makeGameData({
    monsters: [SCARECROW, HALF_ORC], stdItems: [STD_SWORD], exp: parseExpsIni('Level1=100\nLevel2=200\n'),
  });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 21, log: () => {},
    data, spawnMaps: [], testHooks: true,
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
  hook = `http://127.0.0.1:${server.port}/test/spawn`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

async function enter(c: FakeClient, account: string, name: string): Promise<{ id: number; x: number; y: number }> {
  c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  await c.take((m) => m.ident === I.SM_ABILITY);
  return { id: logon.recog, x: logon.param, y: logon.tag };
}

async function spawn(player: string, monster: string, dx: number, dy: number, extra: object = {}): Promise<{ id: number; x: number; y: number }> {
  const r = await fetch(hook, { method: 'POST', body: JSON.stringify({ player, monster, dx, dy, ...extra }) });
  expect(r.status).toBe(200);
  return (await r.json()) as { id: number; x: number; y: number };
}

describe('M2 simulation (fake clients)', () => {
  it('a spawned half-orc walks to the player and attacks: SM_WALK, SM_HIT, SM_STRUCK', async () => {
    const c = await FakeClient.connect(url);
    const me = await enter(c, 'simfight1', 'Fred');
    const orc = await spawn('Fred', '半兽人', 3, 0);
    await c.take((m) => m.ident === I.SM_WALK && m.recog === orc.id, 6000);
    await c.take((m) => m.ident === I.SM_HIT && m.recog === orc.id, 8000);
    const st = await c.take((m) => m.ident === I.SM_STRUCK && m.recog === me.id, 15000);
    expect(decodeStruck(st.body).attackerId).toBe(orc.id);
    expect(st.param).toBeLessThan(st.tag);
    await c.close();
  }, 30_000);

  it('a player kills a monster: SM_NOWDEATH, SM_WINEXP, SM_ITEMSHOW; walking on the gold and CM_PICKUP gives SM_GOLDCHANGED', async () => {
    const c = await FakeClient.connect(url);
    const me = await enter(c, 'simfight2', 'Gina');
    const mon = await spawn('Gina', '稻草人', 1, 0, { hp: 1, gold: 60 });
    expect([mon.x, mon.y]).toEqual([me.x + 1, me.y]);
    let dead = false;
    for (let i = 0; i < 30 && !dead; i++) {
      c.send(actionMessage(I.CM_HIT, me.x, me.y, 2));
      await c.take((m) => m.ident === I.SM_ACTION_GOOD || m.ident === I.SM_ACTION_FAIL);
      try {
        await c.take((m) => m.ident === I.SM_NOWDEATH && m.recog === mon.id, 700);
        dead = true;
      } catch {
        // missed: swing again
      }
    }
    expect(dead).toBe(true);
    const exp = await c.take((m) => m.ident === I.SM_WINEXP);
    expect([exp.recog, exp.param]).toEqual([15, 15]);
    const show = await c.take((m) => m.ident === I.SM_ITEMSHOW);
    expect(show.series).toBe(113);
    c.send(actionMessage(I.CM_WALK, show.param, show.tag, 0));
    await c.take((m) => m.ident === I.SM_ACTION_GOOD);
    c.send(makeMessage(I.CM_PICKUP, { param: show.param, tag: show.tag }));
    const gold = await c.take((m) => m.ident === I.SM_GOLDCHANGED);
    expect(gold.recog).toBe(60);
    await c.take((m) => m.ident === I.SM_ITEMHIDE && m.recog === show.recog);
    await c.close();
  }, 40_000);

  it('the test hook answers 404 for an unknown player', async () => {
    const r = await fetch(hook, { method: 'POST', body: JSON.stringify({ player: 'nobody', monster: '稻草人', dx: 1, dy: 0 }) });
    expect(r.status).toBe(404);
  });
});
