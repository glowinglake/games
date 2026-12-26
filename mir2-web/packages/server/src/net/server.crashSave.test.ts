// GameServer.saveAll (the crash handler in main.ts): every online player is written to the database at once, while
// the session stays open.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { FakeClient } from '../testing/fakeClient';
import { STD_SWORD } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let dbPath: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-crash-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  dbPath = path.join(dir, 'mir2.sqlite');
  const data = makeGameData({ monsters: [], stdItems: [STD_SWORD], exp: parseExpsIni('Level1=100\nLevel2=200\n') });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath, mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 3, log: () => {},
    data, spawnMaps: [], testHooks: true,
  });
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

describe('GameServer.saveAll (crash save)', () => {
  it('writes the current gold and position of an online player without closing the session', async () => {
    const c = await FakeClient.connect(`ws://127.0.0.1:${server.port}/ws`);
    c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account: 'crash1', password: 'pw' })));
    await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
    c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account: 'crash1', password: 'pw' })));
    await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
    c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Cora', hair: 3, job: 0, sex: 0 })));
    await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
    c.send(makeMessage(I.CM_SELCHR, {}, encodeString('Cora')));
    await c.take((m) => m.ident === I.SM_ABILITY);

    const r = await fetch(`http://127.0.0.1:${server.port}/test/player`, {
      method: 'POST', body: JSON.stringify({ player: 'Cora', gold: 4321, move: { x: 40, y: 41 } }),
    });
    expect(r.status).toBe(200);

    const reader = new Database(dbPath);
    expect(reader.getCharacter('crash1', 'Cora')?.gold).toBe(0); // only the creation row so far
    expect(server.saveAll()).toBe(1);
    const row = reader.getCharacter('crash1', 'Cora')!;
    expect([row.gold, row.x, row.y]).toEqual([4321, 40, 41]);
    reader.close();
    await c.close();
  }, 20_000);
});
