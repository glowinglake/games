import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import {
  actionMessage, decodeCharList, decodeTurn, encodeCredentials, encodeNewChar, encodeString,
} from '@mir2/shared/protocol/messages';
import { FakeClient } from '../testing/fakeClient';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(40, 40));
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 20, y: 20 }, seed: 7, log: () => {},
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

async function login(c: FakeClient, account: string, create: boolean): Promise<void> {
  if (create) {
    c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
    await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  }
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
}

async function start(c: FakeClient, name: string): Promise<{ id: number; x: number; y: number }> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  await c.take((m) => m.ident === I.SM_STARTPLAY);
  await c.take((m) => m.ident === I.SM_NEWMAP);
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  return { id: logon.recog, x: logon.param, y: logon.tag };
}

async function enter(c: FakeClient, account: string, name: string, sex: number): Promise<{ id: number; x: number; y: number }> {
  await login(c, account, true);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  c.send(makeMessage(I.CM_QUERYCHR));
  const list = decodeCharList((await c.take((m) => m.ident === I.SM_QUERYCHR)).body);
  expect(list.map((x) => x.name)).toEqual([name]);
  return start(c, name);
}

describe('game server simulation (two clients)', () => {
  it('two players see each other, walk, disappear on logout, and the position is saved', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const pa = await enter(a, 'simann', 'Ann', 1);
    const pb = await enter(b, 'simbob', 'Bob', 0);

    const seen = await a.take((m) => m.ident === I.SM_TURN && m.recog === pb.id && decodeTurn(m.body).name === 'Bob');
    expect([seen.param, seen.tag]).toEqual([pb.x, pb.y]);
    await b.take((m) => m.ident === I.SM_TURN && m.recog === pa.id && decodeTurn(m.body).name === 'Ann');

    const tx = pb.x + 1 === pa.x && pb.y === pa.y ? pb.x - 1 : pb.x + 1;
    b.send(actionMessage(I.CM_WALK, tx, pb.y, 2));
    await b.take((m) => m.ident === I.SM_ACTION_GOOD);
    const walk = await a.take((m) => m.ident === I.SM_WALK && m.recog === pb.id);
    expect([walk.param, walk.tag]).toEqual([tx, pb.y]);

    b.send(actionMessage(I.CM_TURN, tx + 5, pb.y, 4));
    await b.take((m) => m.ident === I.SM_ACTION_FAIL);

    await b.close();
    await a.take((m) => m.ident === I.SM_DISAPPEAR && m.recog === pb.id);

    const b2 = await FakeClient.connect(url);
    await login(b2, 'simbob', false);
    const again = await start(b2, 'Bob');
    expect([again.x, again.y]).toEqual([tx, pb.y]);
    await b2.close();
    await a.close();
  }, 20_000);

  it('a second login of the same account gets -3 and the first connection closes', async () => {
    const c1 = await FakeClient.connect(url);
    await login(c1, 'simdup', true);
    const c2 = await FakeClient.connect(url);
    c2.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account: 'simdup', password: 'pw' })));
    const fail = await c2.take((m) => m.ident === I.SM_PASSWD_FAIL);
    expect(fail.recog).toBe(-3);
    await c1.closed;
    await c2.close();
  }, 20_000);

  it('has no test hook unless testHooks is set', async () => {
    const r = await fetch(`http://127.0.0.1:${server.port}/test/spawn`, { method: 'POST', body: '{}' });
    expect(r.status).toBe(404);
  });

  it('closes the connection on a malformed message', async () => {
    const c = await FakeClient.connect(url);
    c.sendRaw(new Uint8Array([1, 2, 3]));
    await c.closed;
  });
});
