// Not Delphi (怪物攻城): POST /api/siege/monster/start starts the monster siege (any player, from the bot window); a
// second start while it counts down is refused with a message. GET /api/siege/monster gives the status.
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
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-msiege-'));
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

const post = async (body: unknown) => {
  const r = await fetch(`http://127.0.0.1:${server.port}/api/siege/monster/start`, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  });
  return (await r.json()) as { ok: boolean; message: string; status: { state: string; waves: number } };
};

describe('POST /api/siege/monster/start', () => {
  it('starts the countdown once; a second start is refused with a message', async () => {
    const first = await post({ by: 'Nobody' });
    expect(first.ok).toBe(true);
    expect(first.status.state).toBe('countdown');
    expect(first.status.waves).toBe(40);
    const second = await post({ by: 'Nobody' });
    expect(second.ok).toBe(false);
    expect(second.message).toMatch(/^怪物攻城已经触发，\d+ 秒后开始。$/);
    const g = await fetch(`http://127.0.0.1:${server.port}/api/siege/monster`);
    expect(((await g.json()) as { state: string; startedBy: string }).startedBy).toBe('某位勇士');
  });
});
