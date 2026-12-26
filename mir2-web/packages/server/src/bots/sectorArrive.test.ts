// A bot counts as arrived in its floor sector only within 4 cells of its goal (user decision 2026-12-03). 幻境七层 H007
// (a copy of 祖玛 D505) is a diamond of rings 10-15 cells apart: at the old 16 cells the ring next to the goal counted
// as arrived, so bots patrolled the inner rings and the outer rings (most of the monsters) stayed empty.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { JOB_WARRIOR } from '@mir2/shared/game/rules';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR } from '../config';
import { loadGameData } from '../data/gameData';
import { Database } from '../db/database';
import { World } from '../game/world';
import { BOT_ACCOUNT, BotManager } from './botManager';
import type { FloorSector, MapSectors } from './sectors';
import type { HuntSpot } from './zones';

const HAVE_DATA = existsSync(path.join(DEFAULT_DATA_DIR, 'Envir', 'MapInfo.txt')) && existsSync(path.join(DEFAULT_MAP_DIR, 'H007.map'));
const ring = (x: number, y: number): number => Math.abs(x - 100) + Math.abs(y - 100);

describe.skipIf(!HAVE_DATA)('sector arrival on the real GeeM2 data', () => {
  it('a bot sent to an outer ring of H007 walks into that ring, not to the ring next to it', () => {
    const data = loadGameData(DEFAULT_DATA_DIR);
    const db = new Database(':memory:');
    const world = new World({
      loadMap: (n) => parseMap(readFileSync(path.join(DEFAULT_MAP_DIR, `${n}.map`))),
      home: { map: '3', x: 330, y: 330 }, rng: createRng(7), data, db, spawnMaps: [],
      save: (name, s) => db.saveCharacter(name, s),
    });
    for (const m of ['3', 'H006', 'H007', 'H008']) world.envir(m);
    db.ensureAccount(BOT_ACCOUNT, 0);
    db.createCharacter({ name: '环行者', account: BOT_ACCOUNT, job: JOB_WARRIOR, sex: 0, hair: 2 }, 0);
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const run = (ms: number, stop: () => boolean): void => {
      for (const end = now + ms; now < end && !stop();) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    run(200, () => false);
    const p = [...world.players].find((o) => o.bot)!;
    const brain = bots.brainOf(p)!;
    p.level = 50;
    world.spaceMove(p, 'H007', 96, 101, now);
    const env = world.envir('H007');
    // A goal cell in an outer ring (L1 85..92 from the centre) with a cell of an inner ring (L1 < 75) within 14 cells:
    // the old rule stopped there.
    const ms = (bots as unknown as { mapSectors(m: string): MapSectors }).mapSectors('H007');
    let sec: FloorSector | null = null;
    let goal = { x: 0, y: 0 };
    for (const s of ms.sectors) {
      for (const k of s.cells) {
        const x = k & 0xffff;
        const y = k >>> 16;
        if (ring(x, y) < 85 || ring(x, y) > 92) continue;
        let inner = false;
        for (let dx = -14; dx <= 14 && !inner; dx++) {
          for (let dy = -14; dy <= 14 && !inner; dy++) inner = env.isWalkable(x + dx, y + dy) && ring(x + dx, y + dy) < 75;
        }
        if (inner) {
          sec = s;
          goal = { x, y };
          break;
        }
      }
      if (sec) break;
    }
    expect(sec).not.toBeNull();
    const spot = (bots as unknown as { spots: HuntSpot[] }).spots.find((s) => s.map === 'H007' && s.range >= 40)!;
    brain.setSpot(spot);
    const b = brain as unknown as Record<string, unknown> & { setSector(s: FloorSector, now: number): void; atSector: FloorSector | null };
    b.setSector(sec!, now);
    Object.assign(b, { sectorGoal: goal, sectorLeg: 0, atSector: null, spotReached: true, spotAt: now, nextGuildThink: Infinity, nextIdleCheck: Infinity });
    run(5 * 60_000, () => b.atSector === sec || p.envir.name !== 'H007');
    expect(p.envir.name).toBe('H007');
    expect(b.atSector).toBe(sec);
    expect(Math.max(Math.abs(p.x - goal.x), Math.abs(p.y - goal.y))).toBeLessThanOrEqual(4);
    expect(ring(p.x, p.y)).toBeGreaterThanOrEqual(80);
  }, 120_000);
});
