import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { SUPPORTED_RACES } from '@mir2/shared/game/monsters';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR } from '../config';
import { loadGameData } from '../data/gameData';
import { MonsterSiege, type MonsterSiegeHost, type SiegeMob, type SiegeSpawnOrder } from './monsterSiege';
import { MONSTER_SIEGE_CONFIG, SIEGE_TIERS, usableTiers, type MonsterSiegeConfig } from './monsterSiegeConfig';
import { FLOW_UNKNOWN, SiegeFlow } from './siegeFlow';

interface FakeMob extends SiegeMob {
  death: boolean;
  ghost: boolean;
  order: SiegeSpawnOrder;
}

function fakeHost(seed = 1): MonsterSiegeHost<FakeMob> & { notices: string[]; mobs: FakeMob[]; removed: FakeMob[] } {
  const rng = createRng(seed);
  const host = {
    notices: [] as string[],
    mobs: [] as FakeMob[],
    removed: [] as FakeMob[],
    broadcast: (t: string) => host.notices.push(t),
    spawn: (order: SiegeSpawnOrder) => {
      const m: FakeMob = { death: false, ghost: false, isSiegeMonster: false, siegeTown: null, order };
      host.mobs.push(m);
      return m;
    },
    remove: (m: FakeMob) => {
      m.ghost = true;
      host.removed.push(m);
    },
    random: (n: number) => rng.random(n),
  };
  return host;
}

const TIERS = { elite: ['e1', 'e2'], boss: ['b1'], highBoss: ['h1'], ultimateBoss: ['u1'] };

function siege(cfg: Partial<MonsterSiegeConfig> = {}, seed = 1) {
  const host = fakeHost(seed);
  return { s: new MonsterSiege({ ...MONSTER_SIEGE_CONFIG, ...cfg }, TIERS, host), host };
}

/** Ticks every 20 ms (like the server) from `from` to `to`. */
function run(s: MonsterSiege<FakeMob>, from: number, to: number): void {
  for (let t = from; t <= to; t += 20) s.tick(t);
}

describe('MonsterSiege state machine', () => {
  it('goes idle -> countdown -> active -> cleanup -> idle with the notices', () => {
    const { s, host } = siege();
    expect(s.state).toBe('idle');
    expect(s.start('勇士', 0)).toEqual({ ok: true, message: '你发动了怪物攻城，3 分钟后开始。' });
    expect(s.state).toBe('countdown');
    expect(host.notices[0]).toBe('[怪物攻城] 勇士 发动了怪物攻城！3 分钟后怪物将进攻比奇城、盟重土城、苍月岛和白日门！');
    run(s, 0, 179_980);
    expect(s.state).toBe('countdown');
    expect(host.notices[1]).toBe('[怪物攻城] 1 分钟后怪物将进攻比奇城、盟重土城、苍月岛和白日门！');
    s.tick(180_000);
    expect(s.state).toBe('active');
    expect(host.notices[2]).toBe('[怪物攻城] 怪物开始进攻比奇城、盟重土城、苍月岛和白日门！');
    expect(s.status(180_000).wave).toBe(1);
    run(s, 180_020, 780_000);
    expect(s.state).toBe('cleanup');
    expect(s.status(780_000).wave).toBe(40);
    expect(host.notices[3]).toBe('[怪物攻城] 怪物攻城结束！剩下的怪物将在 300 秒后退去。');
    run(s, 780_020, 1_079_980);
    expect(s.state).toBe('cleanup');
    run(s, 1_080_000, 1_080_000);
    expect(s.state).toBe('idle');
    expect(host.notices[4]).toBe('[怪物攻城] 怪物已经退去。');
    // Every monster that was left is removed.
    expect(host.mobs.every((m) => m.ghost)).toBe(true);
    expect(s.aliveCount()).toBe(0);
  });

  it('refuses a start in countdown, active and cleanup', () => {
    const { s } = siege();
    s.start('a', 0);
    expect(s.start('b', 30_000)).toEqual({ ok: false, message: '怪物攻城已经触发，150 秒后开始。' });
    run(s, 0, 200_000);
    expect(s.start('b', 200_000)).toEqual({ ok: false, message: '怪物攻城正在进行中，还剩 580 秒。' });
    run(s, 200_020, 790_000);
    expect(s.start('b', 790_000)).toEqual({ ok: false, message: '怪物攻城正在收尾，290 秒后可以再次触发。' });
    run(s, 790_020, 1_081_000);
    expect(s.start('c', 1_081_000).ok).toBe(true);
  });

  it('spawns 100 per wave split over the four towns, never more than maxAlive alive', () => {
    const { s, host } = siege();
    s.start('a', 0);
    s.tick(180_000);
    expect(host.mobs.length).toBe(100);
    // Equal shares: 25 each.
    const per = (k: string) => host.mobs.filter((m) => m.siegeTown === k).length;
    expect([per('biqi'), per('mengzhong'), per('cangyue'), per('bairimen')]).toEqual([25, 25, 25, 25]);
    expect(host.mobs.every((m) => m.isSiegeMonster)).toBe(true);
    run(s, 180_020, 779_980);
    // Nobody kills them: 6 waves fill the cap of 600, the later waves add nothing.
    expect(s.aliveCount()).toBe(600);
    expect(s.status(779_980).spawned).toBe(600);
    // Kills make room for the next wave.
    for (const m of host.mobs.slice(0, 100)) m.death = true;
    s.tick(781_000); // cleanup now: no more waves
    expect(s.status(781_000).killed).toBe(100);
  });

  it('spawns at the configured anchors with the wave HP scale', () => {
    const { s, host } = siege();
    s.start('a', 0);
    run(s, 0, 780_000);
    const towns = new Map(MONSTER_SIEGE_CONFIG.towns.map((t) => [t.key, t]));
    for (const m of host.mobs) {
      const t = towns.get(m.siegeTown!)!;
      expect(t.spawns.some((a) => a.x === m.order.x && a.y === m.order.y)).toBe(true);
    }
    expect(host.mobs[0].order.hpScale).toBe(1);
  });

  it('moves the tier mix towards the bosses in later waves', () => {
    const { s, host } = siege({ maxAlive: 10_000 });
    s.start('a', 0);
    run(s, 0, 780_000);
    const bossShare = (from: number, to: number) => {
      const part = host.mobs.slice(from, to);
      return part.filter((m) => m.order.tier !== 'elite').length / part.length;
    };
    expect(host.mobs.length).toBe(4000);
    expect(bossShare(3000, 4000)).toBeGreaterThan(bossShare(0, 1000) + 0.1);
    // Bosses are most of each wave from the start (user requests 2026-12-01: ~70% in the first waves, ~90% last).
    expect(bossShare(0, 1000)).toBeGreaterThan(0.65);
    expect(bossShare(3000, 4000)).toBeGreaterThan(0.85);
    const ultimate = (from: number, to: number) => host.mobs.slice(from, to).filter((m) => m.order.tier === 'ultimateBoss').length;
    expect(ultimate(3000, 4000)).toBeGreaterThan(ultimate(0, 1000));
  });

  it('ends early when every monster is dead in cleanup', () => {
    const { s, host } = siege();
    s.start('a', 0);
    run(s, 0, 780_000);
    expect(s.state).toBe('cleanup');
    for (const m of host.mobs) m.death = true;
    run(s, 780_020, 781_100);
    expect(s.state).toBe('idle');
    expect(host.notices.at(-1)).toBe('[怪物攻城] 怪物已经全部被消灭。');
  });

  it('calls onStart once on a good start, and adopt() joins the town set', () => {
    const { s } = siege();
    const calls: number[] = [];
    s.onStart.push((now) => calls.push(now));
    const child: FakeMob = { death: false, ghost: false, isSiegeMonster: false, siegeTown: null, order: null as never };
    s.adopt(child, 'biqi'); // idle: no
    expect(child.isSiegeMonster).toBe(false);
    s.start('a', 5);
    s.start('b', 6);
    expect(calls).toEqual([5]);
    s.adopt(child, 'biqi');
    expect(child.isSiegeMonster).toBe(true);
    expect(s.aliveIn('biqi').has(child)).toBe(true);
  });
});

describe('SiegeFlow', () => {
  // 5 x 5 with a wall at x = 2 except a gap at y = 4.
  const grid = {
    width: 5,
    height: 5,
    isGridWalkable: (x: number, y: number) => x !== 2 || y === 4,
  };

  it('gives walk distances around walls and steps through the gap', () => {
    const f = SiegeFlow.build(grid, 0, 0, 5);
    expect(f.dist(0, 0)).toBe(0);
    expect(f.dist(2, 0)).toBe(FLOW_UNKNOWN);
    expect(f.dist(4, 0)).toBe(8); // down to the gap at y = 4 and back up
    let x = 4;
    let y = 0;
    for (let i = 0; i < 20 && f.dist(x, y) > 0; i++) {
      const d = f.nextDir(x, y, () => true, () => 0)!;
      x += [0, 1, 1, 1, 0, -1, -1, -1][d];
      y += [-1, -1, 0, 1, 1, 1, 0, -1][d];
      expect(grid.isGridWalkable(x, y)).toBe(true);
    }
    expect([x, y]).toEqual([0, 0]);
  });

  it('waits (null) when every nearer cell is taken and no side cell is free', () => {
    const f = SiegeFlow.build(grid, 0, 0, 5);
    expect(f.nextDir(1, 1, () => false, () => 0)).toBeNull();
    expect(f.nextDir(9, 9, () => true, () => 0)).toBeNull();
  });
});

const HAVE_DATA = existsSync(path.join(DEFAULT_DATA_DIR, 'GEEM2.db')) && existsSync(path.join(DEFAULT_MAP_DIR, '0.map'));

describe.skipIf(!HAVE_DATA)('MONSTER_SIEGE_CONFIG on the real data', () => {
  it('every monster name is usable (known, level 45+, a race that marches)', () => {
    const data = loadGameData(DEFAULT_DATA_DIR);
    const { tiers, dropped } = usableTiers(MONSTER_SIEGE_CONFIG, data.monsters, (r) => SUPPORTED_RACES.has(r));
    expect(dropped).toEqual([]);
    for (const t of SIEGE_TIERS) expect(tiers[t].length).toBeGreaterThan(0);
    // Melee elites are Lv 50+; the ranged ones (archers 104, 牛魔法师 94) may be Lv 45+, and they are about 40%.
    const ranged = tiers.elite.filter((n) => [94, 104].includes(data.monsters.get(n)!.race));
    for (const n of tiers.elite) if (!ranged.includes(n)) expect(data.monsters.get(n)!.level, n).toBeGreaterThanOrEqual(50);
    expect(ranged.length / tiers.elite.length).toBeGreaterThanOrEqual(0.35);
  });

  it('every spawn anchor and patrol point is walkable and reaches its town centre', () => {
    for (const town of MONSTER_SIEGE_CONFIG.towns) {
      const g = walkGridFromMap(parseMap(readFileSync(path.join(DEFAULT_MAP_DIR, `${town.map}.map`))));
      const f = SiegeFlow.build({ width: g.width, height: g.height, isGridWalkable: g.isWalkable }, town.center.x, town.center.y,
        MONSTER_SIEGE_CONFIG.flowRadius);
      for (const p of [...town.spawns, ...town.patrol]) {
        expect(g.isWalkable(p.x, p.y), `${town.title} ${p.x},${p.y}`).toBe(true);
        expect(f.dist(p.x, p.y), `${town.title} ${p.x},${p.y}`).toBeLessThan(120);
      }
      for (const s of town.spawns.filter((a) => a.side === 'outside')) expect(f.dist(s.x, s.y)).toBeGreaterThanOrEqual(50);
    }
  });
});
