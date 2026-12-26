import { describe, expect, it } from 'vitest';
import { U_ARMRINGL } from '@mir2/shared/game/items';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { HAM_ALL, HAM_PEACE, SM_DIGUP } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { castSetup, CAST_DATA, wornItem } from '../../testing/castSetup';
import { HALF_ORC, HEN, SKELETON, STD_AMULET } from '../../testing/monsterDefs';
import { isProperTarget } from '../attack';
import { die } from '../death';
import type { LifeHost } from '../life';
import { World } from '../world';
import { makeSlave, SKELETON_NAME } from './summon';

const skill = (id: number, level = 0) => [{ id, level, train: 0, key: 0 }];
const amulet = (dura: number) => {
  const u = new Array(13).fill(null);
  u[U_ARMRINGL] = wornItem(9, STD_AMULET, dura);
  return u;
};

describe('Summon Skeleton and Summon Shinsu (Magic.pas:1353-1416, MakeSlave ObjBase.pas:7159-7186)', () => {
  it('a skeleton appears in front of the caster, belongs to it, digs up, and only one slave is allowed', () => {
    const s = castSetup({ rng: scriptedRng([0]), job: 2, level: 19, magics: skill(17), useItems: amulet(10000) });
    s.cast(17, 10, 9);
    const [sk] = s.ctx.spawned;
    expect([sk.name, sk.x, sk.y, sk.master, sk.nextHitTime, sk.walkSpeed, s.p.slaves]).toEqual([SKELETON_NAME, 10, 9, s.p, 3000, 1200, [sk]]);
    expect(s.refIdents()).toContain(SM_DIGUP);
    expect([s.p.useItems[U_ARMRINGL]!.dura, s.p.magics[0].train]).toEqual([9900, 1]);
    s.p.magicAttackTick = -Infinity;
    s.cast(17, 10, 9, 0, 30_000);
    expect([s.ctx.spawned.length, s.p.useItems[U_ARMRINGL]!.dura, s.p.magics[0].train]).toEqual([1, 9800, 1]);
  });

  it('the shinsu costs 5 amulets and shares the one-slave limit with the skeleton', () => {
    const s = castSetup({ rng: scriptedRng([0]), job: 2, level: 35, magics: skill(30), useItems: amulet(10000) });
    s.cast(30, 10, 9);
    const [sh] = s.ctx.spawned;
    expect([sh.name, sh.nextHitTime, sh.walkSpeed, sh.dc, sh.maxHp, s.p.useItems[U_ARMRINGL]!.dura]).toEqual(['神兽', 1500, 500, { lo: 6, hi: 20 }, 100, 9500]);
    const t = castSetup({ rng: scriptedRng([]), job: 2, level: 35, magics: skill(30), useItems: amulet(10000) });
    makeSlave(t.ctx, t.p, SKELETON_NAME, 0, 0, 1, 0);
    t.cast(30, 10, 9);
    expect(t.ctx.spawned.map((m) => m.name)).toEqual([SKELETON_NAME]);
  });

  it('a slave exp level raises DC and MaxHP (MonsterRecalcAbilitys ObjBase.pas:19234-19262)', () => {
    const s = castSetup({ rng: createRng(1), job: 2, level: 30 });
    const sk = s.monster(SKELETON, 12, 12);
    sk.slaveExpLevel = 2;
    sk.recalcAbility();
    // DC.hi Round(0.5 * 3 * 2 + 25) = 28; MaxHP Round(0.5 * 60) * 2 + 60 = 120.
    expect([sk.dc, sk.maxHp]).toEqual([{ lo: 10, hi: 28 }, 120]);
  });
});

describe('slave targets (IsAttackTarget ObjBase.pas:21340-21370)', () => {
  it('a slave attacks what its master fights, never the master, its fellows, players or held monsters', () => {
    const s = castSetup({ rng: createRng(1), job: 2, level: 30 });
    const sk = s.monster(SKELETON, 11, 10);
    sk.master = s.p;
    const orc = s.monster(HALF_ORC, 12, 10);
    const other = s.monster(HALF_ORC, 14, 10);
    expect([isProperTarget(sk, orc), isProperTarget(sk, s.p)]).toEqual([false, false]);
    s.p.target = orc;
    other.target = s.p;
    expect([isProperTarget(sk, orc), isProperTarget(sk, other)]).toEqual([true, true]);
    orc.holySeize = true;
    expect(isProperTarget(sk, orc)).toBe(false);
    // Wild monsters attack slaves; owner attacks own slave only in HAM_ALL, not HAM_PEACE (ObjBase.pas:21512).
    s.p.attackMode = HAM_PEACE;
    expect([isProperTarget(other, sk), isProperTarget(s.p, sk)]).toEqual([true, false]);
    s.p.attackMode = HAM_ALL;
    expect(isProperTarget(s.p, sk)).toBe(true);
  });

  it('a monster killed by a slave gives the exp to the master', () => {
    const s = castSetup({ rng: createRng(1), job: 2, level: 1 });
    const sk = s.monster(SKELETON, 11, 10);
    sk.master = s.p;
    const orc = s.monster(HALF_ORC, 12, 10);
    orc.setLastHiter(sk, 0);
    die(s.ctx, orc, 0, () => {});
    expect(s.p.exp).toBe(30);
  });

  it('a slave dies 1 s after its master died and vanishes 1 s after its master left', () => {
    const s = castSetup({ rng: createRng(1), job: 2, level: 30 });
    const ghosts: unknown[] = [];
    const host: LifeHost = { die: () => {}, makeGhost: (c) => ghosts.push(c) };
    const a = s.monster(SKELETON, 11, 10);
    a.master = s.p;
    s.p.slaves.push(a);
    s.p.death = true;
    s.p.deathTick = 1000;
    a.run(s.ctx, host, 1500);
    expect(a.hp).toBe(60);
    a.run(s.ctx, host, 2001);
    expect(a.hp).toBe(0);
    const b = s.monster(SKELETON, 12, 10);
    b.master = s.p;
    s.p.slaves.push(b);
    s.p.ghost = true;
    s.p.ghostTick = 3000;
    b.run(s.ctx, host, 4001);
    expect([ghosts, s.p.slaves.includes(b)]).toEqual([[b], false]);
  });
});

describe('more and faster summons (not Delphi: MIR2_MAX_SUMMONS, MIR2_SUMMONS_PER_CAST, MIR2_TAOIST_SPEED, MIR2_SUMMON_ATTACK_SPEED, MIR2_SUMMON_DC_MULT)', () => {
  const taoist = (o: { maxSummons: number; summonsPerCast: number; speed: number; summonAttackSpeed?: number; summonDcMult?: number }, id = 17) => {
    const s = castSetup({ rng: createRng(1), job: 2, level: 35, magics: skill(id), useItems: amulet(10000) });
    (s.ctx as { taoist?: typeof o }).taoist = o;
    return s;
  };

  it('each cast makes 2 skeletons (1 amulet) until 10, then a cast makes none', () => {
    const s = taoist({ maxSummons: 10, summonsPerCast: 2, speed: 1 });
    for (let i = 0; i < 6; i++) {
      s.p.magicAttackTick = -Infinity;
      s.cast(17, 10, 9, 0, 10_000 * (i + 1));
      s.ctx.spawned.forEach((m, n) => s.p.envir.relocate(m, 2 + n, 2)); // they walk off the front cells
    }
    expect([s.p.slaves.length, s.p.slaves.every((m) => m.name === SKELETON_NAME), s.p.useItems[U_ARMRINGL]!.dura]).toEqual([10, true, 9400]);
  });

  it('an odd room left gives one; the shinsu counts in the same limit', () => {
    const s = taoist({ maxSummons: 3, summonsPerCast: 2, speed: 1 }, 30);
    s.cast(30, 10, 9);
    s.p.magicAttackTick = -Infinity;
    s.cast(30, 10, 9, 0, 30_000);
    expect(s.p.slaves.map((m) => m.name)).toEqual(['神兽', '神兽', '神兽']);
  });

  it('an AI bot keeps the Delphi summons: one per cast, limit 1, Delphi hit and walk times, DC x1', () => {
    const s = taoist({ maxSummons: 10, summonsPerCast: 2, speed: 2, summonAttackSpeed: 3, summonDcMult: 5 });
    s.p.bot = true;
    s.cast(17, 10, 9);
    s.p.magicAttackTick = -Infinity;
    s.cast(17, 10, 9, 0, 20_000);
    const [sk] = s.ctx.spawned;
    expect([s.p.slaves.length, sk.nextHitTime, sk.walkSpeed, sk.slaveDcMult]).toEqual([1, 3000, 1200, 1]);
  });

  it('speed 2 halves the summon hit and walk times', () => {
    const s = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2 });
    s.cast(17, 10, 9);
    const [sk] = s.ctx.spawned;
    expect([sk.nextHitTime, sk.walkSpeed]).toEqual([1500, 600]);
  });

  it('summonAttackSpeed 3 scales skeleton and shinsu attack intervals to 1/3 without changing walk or taoist speed', () => {
    const skSetup = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2, summonAttackSpeed: 3 }, 17);
    skSetup.cast(17, 10, 9);
    const [sk] = skSetup.ctx.spawned;
    expect([sk.nextHitTime, sk.walkSpeed]).toEqual([1000, 600]);

    const shSetup = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2, summonAttackSpeed: 3 }, 30);
    shSetup.cast(30, 10, 9);
    const [sh] = shSetup.ctx.spawned;
    expect([sh.nextHitTime, sh.walkSpeed]).toEqual([500, 250]);

    const map = parseMap(buildMapBytes(60, 60));
    const w = new World({
      loadMap: () => map,
      home: { map: '0', x: 20, y: 20 },
      rng: createRng(1),
      playerSpeed: 1,
      taoist: { maxSummons: 10, summonsPerCast: 2, speed: 2, summonAttackSpeed: 3 },
    });
    const tao = w.enter({ name: 'Tao', account: 'a', job: 2, sex: 0, hair: 1, level: 30 }, { map: '0', x: 20, y: 20, dir: 0 }, () => {}, 0);
    expect(tao.speed).toBe(2);
  });

  it('summonDcMult 5 scales skeleton and shinsu DC by 5x and persists across recalcAbility', () => {
    const skSetup = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2, summonAttackSpeed: 3, summonDcMult: 5 }, 17);
    skSetup.cast(17, 10, 9);
    const [sk] = skSetup.ctx.spawned;
    expect(sk.dc).toEqual({ lo: 50, hi: 125 });
    sk.recalcAbility();
    expect(sk.dc).toEqual({ lo: 50, hi: 125 });

    const shSetup = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2, summonAttackSpeed: 3, summonDcMult: 5 }, 30);
    shSetup.cast(30, 10, 9);
    const [sh] = shSetup.ctx.spawned;
    expect(sh.dc).toEqual({ lo: 30, hi: 100 });
  });

  it('a speed-2 player gets half the spell interval (Delay + MagicHitIntervalTime)', () => {
    const s = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2 });
    s.cast(17, 10, 9);
    const normal = s.p.magicAttackInterval;
    const t = taoist({ maxSummons: 10, summonsPerCast: 1, speed: 2 });
    t.p.speed = 2;
    t.cast(17, 10, 9);
    expect(t.p.magicAttackInterval).toBe(Math.round(normal / 2));
  });

  it('speed 2 makes a taoist (not a warrior) act twice as fast, on top of MIR2_PLAYER_SPEED, at most x3', () => {
    const map = parseMap(buildMapBytes(60, 60));
    const mk = (playerSpeed: number) => new World({
      loadMap: () => map, home: { map: '0', x: 20, y: 20 }, rng: createRng(1), playerSpeed, taoist: { maxSummons: 10, summonsPerCast: 2, speed: 2 },
    });
    const ch = (name: string, job: number) => ({ name, account: 'a', job, sex: 0, hair: 1, level: 30 });
    const w = mk(1);
    const tao = w.enter(ch('Tao', 2), { map: '0', x: 20, y: 20, dir: 0 }, () => {}, 0);
    const war = w.enter(ch('War', 0), { map: '0', x: 22, y: 20, dir: 0 }, () => {}, 0);
    expect([tao.speed, war.speed]).toEqual([2, 1]);
    expect(mk(1.5).enter(ch('Fast', 2), { map: '0', x: 20, y: 20, dir: 0 }, () => {}, 0).speed).toBe(3);
    expect(mk(2).enter(ch('Cap', 2), { map: '0', x: 20, y: 20, dir: 0 }, () => {}, 0).speed).toBe(3);
  });
});

describe('Taming (MagTamming Magic.pas:773-900)', () => {
  it('tames a weak monster: it becomes a slave with the faster timings of the skill level', () => {
    // Random(4) = 0; Random(2) = 0; RandomRange(13, 33) = 13 > 2 + 1; n = 2: Random(2) = 0; royalty roll; train.
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0, 0, 0]), level: 13, magics: skill(20) });
    const hen = s.monster(HEN, 12, 10);
    s.cast(20, 12, 10, hen.id);
    expect([hen.master, hen.noTame, hen.nextHitTime, hen.walkSpeed, s.p.slaves]).toEqual([s.p, true, 2000, 1400, [hen]]);
  });

  it('the other half of the second roll holds the monster for Random(level * 5 + 10) seconds', () => {
    const s = castSetup({ rng: scriptedRng([0, 1, 3, 0]), level: 13, magics: skill(20) });
    const hen = s.monster(HEN, 12, 10);
    s.cast(20, 12, 10, hen.id);
    expect([hen.master, hen.holySeize, hen.holySeizeMs]).toEqual([null, true, 3000]);
  });
});

describe('slave AI in the world (TMonster.Run ObjMon.pas:415-529)', () => {
  it('a skeleton follows its master and attacks the target of its master', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(5), data: CAST_DATA });
    const p = w.enter({ name: 'Tao', account: 'a', job: 2, sex: 0, hair: 3, level: 30 }, { map: '0', x: 20, y: 20, dir: 4 }, () => {}, 0);
    const sk = makeSlave(w, p, SKELETON_NAME, 3, 0, 1, 0)!;
    expect([sk.x, sk.y]).toEqual([20, 21]);
    w.envir('0').relocate(p, 30, 20);
    let t = 0;
    // Out of view of anything, a monster runs every third 250-ms turn (ProcessMonsters); the skeleton walks every 450 ms.
    for (; t <= 15_000; t += 10) w.tick(t);
    expect(Math.abs(sk.x - 30) <= 2 && Math.abs(sk.y - 20) <= 2).toBe(true);
    const orc = w.spawnTestMonster('半兽人', '0', sk.x + 1, sk.y, t)!;
    p.setTarget(orc, t);
    for (; t <= 30_000; t += 10) w.tick(t);
    expect(sk.target === orc || orc.death).toBe(true);
    expect(orc.hp).toBeLessThan(orc.maxHp);
  });
});
