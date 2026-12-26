// Not Delphi (怪物攻城): bots drafted to defend a town. They teleport home once, fight the siege monsters with the
// normal fight code, patrol when none is near, and go back to what they did before when the siege is over.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { Database } from '../db/database';
import { MONSTER_SIEGE_CONFIG, type MonsterSiegeConfig } from '../game/monsterSiegeConfig';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS } from '../testing/monsterDefs';
import { World } from '../game/world';
import { BOT_REVIVE_MS, BotManager } from './botManager';

// Level 50 so the siege may use it, but weak so level-1 bots can kill it.
const WEAK: MonsterDef = {
  name: '攻城小兵', race: 81, raceImg: 19, appr: 100, level: 50, undead: false, coolEye: 0, exp: 5, hp: 12, mp: 0,
  ac: 0, mac: 0, dc: 0, dcMax: 1, speed: 5, hit: 5, walkSpeed: 400, walkStep: 1, walkWait: 0, attackSpeed: 2000,
};

function setup(opts: { bots: number; ratio: number; perWave?: number }) {
  const cfg: MonsterSiegeConfig = {
    ...MONSTER_SIEGE_CONFIG,
    countdownMs: 3000,
    activeMs: 60_000,
    waveIntervalMs: 60_000,
    monstersPerWave: opts.perWave ?? 0,
    cleanupGraceMs: 1000,
    warnBeforeStartMs: [],
    botDraftRatio: opts.ratio,
    tiers: { elite: [WEAK.name], boss: [], highBoss: [], ultimateBoss: [] },
    towns: [{
      key: 'biqi', title: '比奇城', map: '0', center: { x: 100, y: 100 }, share: 1,
      spawns: [{ x: 100, y: 112, r: 1, weight: 1, side: 'outside' }],
      patrol: [{ x: 100, y: 100 }, { x: 106, y: 100 }, { x: 94, y: 100 }],
    }],
  };
  const data = makeGameData({
    monsters: [WEAK], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
    mapInfo: parseMapInfo('[0 比奇省 0]\n[D1 洞穴 0]\n0 150,150 -> D1 10,10\nD1 11,11 -> 0 150,151\n'),
  });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(200, 200)), home: { map: '0', x: 100, y: 100 }, rng: createRng(5), data, db,
    safeZones: [{ map: '0', x: 100, y: 100 }], monsterSiege: cfg, save: (name, s) => db.saveCharacter(name, s),
  });
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: opts.bots, wallClock: () => 0 });
  let now = 0;
  const run = (ms: number): void => {
    for (const end = now + ms; now < end;) {
      now += 10;
      bots.tick(now);
      world.tick(now);
    }
  };
  const all = () => [...world.players].filter((p) => p.bot);
  return { world, bots, run, all, now: () => now };
}

describe('怪物攻城 bot defenders', () => {
  it('drafts about botDraftRatio of the bots on town and field maps, none in a dungeon', () => {
    const { world, bots, run, all, now } = setup({ bots: 40, ratio: 0.3 });
    run(2000);
    expect(all().length).toBe(40);
    const cave = all()[0];
    world.spaceMove(cave, 'D1', 20, 20, now());
    expect(cave.envir.name).toBe('D1');
    const n = bots.draftDefenders(now());
    expect(n).toBeGreaterThan(4);
    expect(n).toBeLessThan(20);
    const drafted = all().filter((p) => bots.brainOf(p)!.defendTown !== null);
    expect(drafted.length).toBe(n);
    expect(drafted.every((p) => bots.brainOf(p)!.mode === 'defendMonsterSiege' && bots.brainOf(p)!.defendTown === 'biqi')).toBe(true);
    expect(bots.brainOf(cave)!.defendTown).toBeNull();
  });

  it('a start drafts, a far bot teleports to the town centre once, fights the siege monsters, then goes back', () => {
    const { world, bots, run, all, now } = setup({ bots: 3, ratio: 1, perWave: 4 });
    run(2000);
    const far = all()[0];
    world.spaceMove(far, '0', 180, 20, now());
    expect(world.monsterSiege.start('测试', now()).ok).toBe(true);
    // Every bot is drafted (ratio 1); the far one is back near the centre at once.
    expect(all().every((p) => bots.brainOf(p)!.mode === 'defendMonsterSiege')).toBe(true);
    run(200);
    expect(Math.max(Math.abs(far.x - 100), Math.abs(far.y - 100))).toBeLessThanOrEqual(10);
    // Countdown: they patrol. Then 4 weak siege monsters come; the defenders kill them.
    run(3000);
    expect(world.monsterSiege.status(now()).spawned).toBe(4);
    run(40_000);
    expect(world.monsterSiege.status(now()).killed).toBe(4);
    expect(world.monsterSiege.aliveCount()).toBe(0);
    // Active ends with no monster left: idle at once; the bots go back to hunting.
    run(25_000);
    expect(world.monsterSiege.state).toBe('idle');
    run(1000);
    for (const p of all()) {
      const b = bots.brainOf(p)!;
      expect(b.defendTown).toBeNull();
      expect(b.mode).not.toBe('defendMonsterSiege');
    }
    expect(bots.stats().modes.defendMonsterSiege).toBe(0);
  });

  it('a bot killed by a siege monster revives after botReviveMs (1 min), other deaths after 10 s', () => {
    const { world, run, all, now } = setup({ bots: 2, ratio: 0 });
    run(2000);
    const [a, b] = all();
    const siegeMob = world.createMonster(WEAK, '0', 120, 120, now(), null)!;
    siegeMob.isSiegeMonster = true;
    const plainMob = world.createMonster(WEAK, '0', 130, 130, now(), null)!;
    for (const [p, killer] of [[a, siegeMob], [b, plainMob]] as const) {
      p.lastHiter = killer;
      p.hp = 0;
      world.die(p, now());
    }
    const alive = (name: string) => all().find((p) => p.name === name && !p.death);
    run(BOT_REVIVE_MS + 500);
    expect(alive(b.name)).toBeDefined();
    expect(alive(a.name)).toBeUndefined();
    run(MONSTER_SIEGE_CONFIG.botReviveMs - BOT_REVIVE_MS - 2000);
    expect(alive(a.name)).toBeUndefined();
    run(2000);
    expect(alive(a.name)).toBeDefined();
  });
});
