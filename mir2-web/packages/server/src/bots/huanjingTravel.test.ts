// Bots and the race 101 statues (祖玛卫士, 祖玛雕像): not fixed cells, and prey once awake. On the real GeeM2
// data: a bot walks from 幻境七层 (H007, a copy of 祖玛 D505 with 219 statues) down to 幻境十层 (H010).
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RINGL, U_RINGR, U_WEAPON } from '@mir2/shared/game/items';
import { JOB_WARRIOR } from '@mir2/shared/game/rules';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR } from '../config';
import { loadGameData } from '../data/gameData';
import { Database } from '../db/database';
import { Monster } from '../game/monster';
import { World } from '../game/world';
import { BOT_ACCOUNT, BotManager } from './botManager';
import { isPreyMonster } from './brain';
import { canFight, type Fighter, type HuntSpot } from './zones';

describe('isPreyMonster', () => {
  const mon = (race: number, stoneMode: boolean) => ({ def: { race }, stoneMode }) as unknown as Monster;
  it('never a guard; a race 101 statue once it is awake (not stone); other monsters always', () => {
    expect([isPreyMonster(mon(11, false)), isPreyMonster(mon(112, false))]).toEqual([false, false]);
    expect([isPreyMonster(mon(101, true)), isPreyMonster(mon(101, false))]).toEqual([false, true]);
    expect(isPreyMonster(mon(104, false))).toBe(true);
  });
});

const HAVE_DATA = existsSync(path.join(DEFAULT_DATA_DIR, 'Envir', 'MapInfo.txt')) && existsSync(path.join(DEFAULT_MAP_DIR, 'H010.map'));

/** The shortest walk on `map` from (sx, sy) to (tx, ty), first cell left out (8 directions); [] when there is none. */
function shortestWalk(
  world: World, map: string, sx: number, sy: number, tx: number, ty: number, blocked: ReadonlySet<number> = new Set(),
): { x: number; y: number }[] {
  const env = world.envir(map);
  const start = sy * 65536 + sx;
  const goal = ty * 65536 + tx;
  const from = new Map<number, number>([[start, -1]]);
  const q = [start];
  for (let i = 0; i < q.length && !from.has(goal); i++) {
    const x = q[i] & 0xffff;
    const y = q[i] >>> 16;
    for (let dx = -1; dx <= 1; dx++) {
      for (let dy = -1; dy <= 1; dy++) {
        const k = (y + dy) * 65536 + x + dx;
        if (blocked.has(k) || from.has(k) || !env.isWalkable(x + dx, y + dy)) continue;
        from.set(k, q[i]);
        q.push(k);
      }
    }
  }
  if (!from.has(goal)) return [];
  const out: { x: number; y: number }[] = [];
  for (let k = goal; k !== start; k = from.get(k)!) out.unshift({ x: k & 0xffff, y: k >>> 16 });
  return out;
}

describe.skipIf(!HAVE_DATA)('幻境 travel on the real GeeM2 data', () => {
  it('a geared level 55 bot walks from the H007 arrival cell, through statues on its way, to its H010 spot', () => {
    const data = loadGameData(DEFAULT_DATA_DIR);
    const db = new Database(':memory:');
    // No spawns: the test puts statues on the way itself. One bot alone cannot kill all 219 of H007 (1000 HP each)
    // on the 466-cell way to the gate; that takes a crowd of bots.
    const world = new World({
      loadMap: (n) => parseMap(readFileSync(path.join(DEFAULT_MAP_DIR, `${n}.map`))),
      home: { map: '3', x: 330, y: 330 }, rng: createRng(7), data, db, spawnMaps: [],
      save: (name, s) => db.saveCharacter(name, s),
    });
    for (const m of ['3', 'H006', 'H007', 'H008', 'H009', 'H010']) world.envir(m);
    // A warrior bot (the manager makes bots of a random job).
    db.ensureAccount(BOT_ACCOUNT, 0);
    db.createCharacter({ name: '幻境勇士', account: BOT_ACCOUNT, job: JOB_WARRIOR, sex: 0, hair: 2 }, 0);
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const run = (ms: number, stop: () => boolean = () => false): void => {
      for (const end = now + ms; now < end && !stop();) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    run(200);
    const p = [...world.players].find((o) => o.bot)!;
    const brain = bots.brainOf(p)!;
    expect([p.name, p.job]).toEqual(['幻境勇士', JOB_WARRIOR]);
    // A geared level 55 warrior: it can fight the 牛魔 of H010 (zones.ts canFight), so it keeps that spot.
    p.level = 55;
    const wear: [number, string][] = [
      [U_WEAPON, '屠龙'], [U_DRESS, '战神盔甲(男)'], [U_HELMET, '圣战头盔'], [U_NECKLACE, '圣战项链'],
      [U_ARMRINGL, '圣战手镯'], [U_ARMRINGR, '圣战手镯'], [U_RINGL, '圣战戒指'], [U_RINGR, '圣战戒指'],
    ];
    for (const [slot, name] of wear) {
      const std = data.stdItems.get(name)!;
      p.useItems[slot] = { makeIndex: 900_000 + slot, index: std.index, dura: std.duraMax, duraMax: std.duraMax };
    }
    // Potions, so it does not walk back to town to buy them.
    const potion = data.stdItems.get('强效金创药')!;
    for (let i = 0; i < 30; i++) p.bag.push({ makeIndex: 910_000 + i, index: potion.index, dura: potion.duraMax, duraMax: potion.duraMax });
    p.recalcAbility();
    p.hp = p.maxHp;
    p.mp = p.maxMp;
    // The H006 -> H007 gate lands on 96,101; the H008 gate is 123,10.
    world.spaceMove(p, 'H007', 96, 101, now);
    expect(p.envir.name).toBe('H007');
    // Plugs of statues across the corridor: a cell of the way and its walkable side cells (not the cells before and
    // after it), where at most 5 statues close the way to the gate; one plug per 40 cells. They are stone until the
    // bot comes near, like the spawned ones, then they wake together and hit.
    const way = shortestWalk(world, 'H007', 96, 101, 123, 10);
    expect(way.length).toBeGreaterThan(400);
    const env = world.envir('H007');
    const placed: Monster[] = [];
    for (let i = 10, last = -99; i < way.length - 5; i++) {
      if (i - last < 40) continue;
      const { x, y } = way[i];
      const plug = new Set([y * 65536 + x]);
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) {
          const k = (y + dy) * 65536 + x + dx;
          const onWay = [way[i - 1], way[i + 1]].some((c) => c.y * 65536 + c.x === k);
          if (!onWay && env.isWalkable(x + dx, y + dy)) plug.add(k);
        }
      }
      if (plug.size > 5 || shortestWalk(world, 'H007', 96, 101, 123, 10, plug).length > 0) continue;
      for (const k of plug) {
        const m = world.regenMonster(placed.length % 2 === 0 ? '祖玛卫士' : '祖玛雕像', env, k & 0xffff, k >>> 16, now);
        if (m) placed.push(m);
      }
      last = i;
    }
    expect(placed.length).toBeGreaterThanOrEqual(3);
    expect(placed.every((m) => m.def.race === 101 && m.stoneMode)).toBe(true);
    const spots = (bots as unknown as { spots: HuntSpot[] }).spots;
    const f = (brain as unknown as { fighter(): Fighter }).fighter();
    const target = spots.find((s) => s.map === 'H010' && canFight(f, s.monster))!;
    expect(target).toBeDefined();
    brain.setSpot(target);
    // Only the trip: no guild errand and no idle break on the way.
    Object.assign(brain as unknown as Record<string, number>, { spotAt: now, nextGuildThink: Infinity, nextIdleCheck: Infinity });
    const seen = new Set<string>();
    run(30 * 60_000, () => {
      seen.add(p.envir.name);
      return p.envir.name === 'H010' || p.death;
    });
    expect([...seen]).toEqual(['H007', 'H008', 'H009', 'H010']);
    expect(p.death).toBe(false);
    // It fought its way through the chokes.
    expect(placed.filter((m) => m.death).length).toBeGreaterThan(0);
  }, 180_000);
});
