// Not Delphi: GET /api/gates (the client's minimap gate markers) lists the gate cells of a map with the MapInfo title
// of the map each one leads to, and marks `closed` the gates into a map that cannot be entered.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { makeGameData } from '../data/gameData';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-gates-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  writeFileSync(path.join(dir, 'D2004.map'), buildMapBytes(100, 100));
  const mapInfo = parseMapInfo('[0 比奇省 0]\n[D2004 疾风殿 0]\n0 10,10 -> D2004 76,75\n0 11,10 -> X9 1,1\nD2004 77,77 -> 0 30,30\n');
  const monGen = [
    { line: 1, map: 'D2004', x: 40, y: 45, monName: '黄泉教主', range: 3, count: 1, zenMs: 7_200_000, missionRate: 0 },
    { line: 2, map: 'D2004', x: 20, y: 20, monName: '封魔卫士', range: 30, count: 50, zenMs: 600_000, missionRate: 0 },
  ];
  const data = makeGameData({ monsters: [], stdItems: [], exp: parseExpsIni('Level1=100\n'), mapInfo, monGen });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 1, log: () => {},
    data, spawnMaps: [],
  });
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

describe('GET /api/gates', () => {
  it('gives each gate cell with the destination id and title (the id when MapInfo has no title); closed: no map', async () => {
    const r = await fetch(`http://127.0.0.1:${server.port}/api/gates?map=0`);
    expect(await r.json()).toEqual({
      gates: [
        { x: 10, y: 10, to: 'D2004', toTitle: '疾风殿' },
        { x: 11, y: 10, to: 'X9', toTitle: 'X9', closed: true },
      ],
      bosses: [],
    });
  });

  it('gives the boss spawn areas of the map (shared/game/bosses.ts), not the other spawns', async () => {
    const r = await fetch(`http://127.0.0.1:${server.port}/api/gates?map=D2004`);
    expect(((await r.json()) as { bosses: unknown }).bosses).toEqual([{ x: 40, y: 45, range: 3, name: '黄泉教主', count: 1 }]);
  });
});
