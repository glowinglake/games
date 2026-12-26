// Not Delphi data: 幻境 (huanjing.ts). Unit checks on small data, then checks on the real GeeM2 data when it is there.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { HUANJING_FLOORS, HUANJING_MERCHANTS } from '@mir2/shared/game/huanjing';
import { unsupportedReason } from '@mir2/shared/game/monsters';
import { gateKey, parseMapInfo } from '@mir2/shared/game/mapInfo';
import type { MonGenEntry } from '@mir2/shared/game/spawns';
import { parseMap } from '@mir2/shared/map/mapFile';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR } from '../config';
import { loadGameData } from './gameData';
import { addHuanjing, HUANJING_ENVOY, HUANJING_EXP_RATE, huanjingBosses, huanjingRoutes } from './huanjing';

const TWINS_INFO = HUANJING_FLOORS.map((f) => `[${f.twin} t${f.twin} 0]${f.twin === 'D2073' ? ' DARK' : ''}`).join('\n');
const spawn = (map: string, monName: string): MonGenEntry => ({ line: 1, map, x: 50, y: 50, monName, range: 10, count: 5, zenMs: 60_000, missionRate: 0 });

describe('addHuanjing', () => {
  it('adds the 10 floors with the twin flags and double exp, the gates, spawns, merchants and the envoy script', () => {
    const mapInfo = parseMapInfo(`[3 盟重省 0]\n${TWINS_INFO}\n`);
    const monGen = [spawn('D2053', '恶灵僵尸'), spawn('D711', '红野猪'), spawn('3', '鸡')];
    const merchants: never[] = [];
    const marketScripts = new Map<string, string>();
    addHuanjing({ mapInfo, monGen, merchants, marketScripts });

    expect(mapInfo.maps.get('H001')).toMatchObject({ id: 'H001', fileId: 'H001', title: '幻境一层', expRate: HUANJING_EXP_RATE });
    expect(mapInfo.maps.get('H010')?.flags.dark).toBe(true);
    expect(mapInfo.gates.get(gateKey('H001', 10, 9))).toEqual({ srcMap: 'H001', sx: 10, sy: 9, dstMap: 'H002', dx: 205, dy: 198 });
    expect(mapInfo.gates.get(gateKey('H008', 22, 29))?.dstMap).toBe('H009');
    expect(monGen.filter((e) => e.map === 'H005').map((e) => e.monName)).toEqual(['尸王', '黄泉教主']);
    expect(monGen.filter((e) => e.map === 'H002').map((e) => e.monName)).toEqual(['红野猪', '白野猪']);
    expect(monGen.some((e) => e.map === 'H006' && e.monName === '尸王')).toBe(true);
    expect(merchants).toHaveLength(HUANJING_MERCHANTS.length + 1);
    expect(marketScripts.get('hjenvoy-3')).toContain('mapmove H001 73 67');
  });

  it('does nothing when a twin map is missing', () => {
    const mapInfo = parseMapInfo('[3 盟重省 0]\n[E602 连接通道 0]\n');
    const monGen: MonGenEntry[] = [];
    addHuanjing({ mapInfo, monGen, merchants: [], marketScripts: new Map() });
    expect([mapInfo.maps.has('H001'), monGen.length]).toEqual([false, 0]);
  });
});

const HAVE_DATA = existsSync(path.join(DEFAULT_DATA_DIR, 'Envir', 'MapInfo.txt')) && existsSync(path.join(DEFAULT_MAP_DIR, 'H010.map'));

describe.skipIf(!HAVE_DATA)('幻境 on the real GeeM2 data', () => {
  const d = HAVE_DATA ? loadGameData(DEFAULT_DATA_DIR) : null;
  const grid = (m: string) => walkGridFromMap(parseMap(readFileSync(path.join(DEFAULT_MAP_DIR, `${m}.map`))));

  it('every gate cell and every arrival cell is walkable', () => {
    const bad: string[] = [];
    for (const r of huanjingRoutes()) {
      for (const [x, y] of r.cells) if (!grid(r.map).isWalkable(x, y)) bad.push(`${r.map} ${x},${y}`);
      if (!grid(r.to).isWalkable(r.tx, r.ty)) bad.push(`-> ${r.to} ${r.tx},${r.ty}`);
    }
    for (const m of [...HUANJING_MERCHANTS, HUANJING_ENVOY]) if (!grid(m.map).isWalkable(m.x, m.y)) bad.push(`npc ${m.name} ${m.map}`);
    for (const b of huanjingBosses()) if (!grid(b.map).isWalkable(b.x, b.y)) bad.push(`boss ${b.monName} ${b.map}`);
    expect(bad).toEqual([]);
  });

  it('every floor without a twin boss gets one that is in the Monster table and can show', () => {
    const bossFloors = new Set(huanjingBosses().map((b) => b.map));
    expect(HUANJING_FLOORS.filter((f) => !['H003', 'H004', 'H008'].includes(f.id) && !bossFloors.has(f.id)).map((f) => f.id)).toEqual([]);
    for (const b of huanjingBosses()) {
      const m = d!.monsters.get(b.monName);
      expect(m, b.monName).toBeDefined();
      expect(unsupportedReason(m!.race, m!.raceImg, m!.appr), b.monName).toBeFalsy();
    }
  });

  it('盟重 -> 幻境一层 .. 幻境十层 by gates and NPC scripts, and every floor leads back to 盟重', () => {
    const edges = new Map<string, Set<string>>();
    const add = (a: string, b: string) => (edges.get(a) ?? edges.set(a, new Set()).get(a)!).add(b);
    for (const g of d!.mapInfo.gates.values()) add(g.srcMap, g.dstMap);
    for (const m of d!.merchants) {
      const s = d!.marketScripts.get(`${m.script}-${m.map}`.toLowerCase()) ?? '';
      for (const [, to] of s.matchAll(/^\s*mapmove\s+(\S+)/gim)) add(m.map, to);
    }
    const reach = (from: string) => {
      const seen = new Set([from]);
      const q = [from];
      while (q.length) for (const n of edges.get(q.shift()!) ?? []) if (!seen.has(n)) seen.add(n) && q.push(n);
      return seen;
    };
    const fromTown = reach('3');
    expect(HUANJING_FLOORS.filter((f) => !fromTown.has(f.id)).map((f) => f.id)).toEqual([]);
    expect(HUANJING_FLOORS.filter((f) => !reach(f.id).has('3')).map((f) => f.id)).toEqual([]);
  });

  it('every 幻境 merchant has its script, and the floors spawn monsters', () => {
    for (const m of [...HUANJING_MERCHANTS, HUANJING_ENVOY]) {
      expect(d!.marketScripts.has(`${m.script}-${m.map}`.toLowerCase()), m.script).toBe(true);
    }
    for (const f of HUANJING_FLOORS) {
      expect(d!.monGen.some((e) => e.map === f.id), f.id).toBe(true);
    }
  });
});
