// POST /api/dungeon/refresh (the bot window's 刷怪 button): an unknown player gets a refusal with a message and no hero.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeGameData } from '../data/gameData';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-floor-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  const data = makeGameData({ monsters: [], stdItems: [], exp: parseExpsIni('Level1=100\n') });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 1, log: () => {},
    data, spawnMaps: [],
  });
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

describe('POST /api/dungeon/refresh', () => {
  it('refuses a player that is not in the game, with a message', async () => {
    const r = await fetch(`http://127.0.0.1:${server.port}/api/dungeon/refresh`, {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ by: 'Nobody' }),
    });
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ ok: false, made: 0, message: '找不到你的角色，请在游戏里打开这个窗口。', hero: null });
  });
});
