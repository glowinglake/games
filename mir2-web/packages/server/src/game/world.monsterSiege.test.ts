// Not Delphi: the 怪物攻城 event in a real World. Siege monsters march through a gap in a wall to the safe point,
// hit a player inside the safe zone (PvP stays off there), and are removed after the grace time.
import { describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { MONSTER_SIEGE_CONFIG, type MonsterSiegeConfig } from './monsterSiegeConfig';
import { inSafeZone, isProperTarget } from './pk';
import { HAM_ALL, SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import type { CharacterState } from './player';
import { World } from './world';

const SIEGE_ORC: MonsterDef = {
  name: '攻城兽', race: 81, raceImg: 19, appr: 100, level: 50, undead: false, coolEye: 0, exp: 100, hp: 400, mp: 0,
  ac: 0, mac: 0, dc: 20, dcMax: 30, speed: 15, hit: 30, walkSpeed: 200, walkStep: 1, walkWait: 0, attackSpeed: 1000,
};

// A wall across y = 290 (x 300..366) with one gap at x = 360: the monsters spawn south of it, the safe point is north.
const cells: Record<string, { bkImg: number }> = {};
for (let x = 300; x <= 366; x++) if (x !== 360) cells[`${x},290`] = { bkImg: 0x8000 };
const map = parseMap(buildMapBytes(700, 700, cells));

const cfg: MonsterSiegeConfig = {
  ...MONSTER_SIEGE_CONFIG,
  countdownMs: 1000,
  activeMs: 60_000,
  waveIntervalMs: 60_000,
  monstersPerWave: 3,
  cleanupGraceMs: 2000,
  warnBeforeStartMs: [],
  tiers: { elite: ['攻城兽'], boss: [], highBoss: [], ultimateBoss: [] },
  towns: [{
    key: 'biqi', title: '比奇城', map: '0', center: { x: 333, y: 268 }, share: 1,
    spawns: [{ x: 333, y: 300, r: 1, weight: 1, side: 'outside' }], patrol: [{ x: 333, y: 268 }],
  }],
};

function world(over: Partial<MonsterSiegeConfig> = {}) {
  const data = makeGameData({ monsters: [SIEGE_ORC], stdItems: [], exp: parseExpsIni('Level1=100\nLevel2=200\n') });
  return new World({
    loadMap: () => map, home: { map: '0', x: 333, y: 268 }, rng: createRng(7), data, monsterSiege: { ...cfg, ...over },
  });
}
const ch = (name: string, extra: Partial<CharacterState> = {}): CharacterState =>
  ({ name, account: name, job: 0, sex: 0, hair: 1, level: 20, ...extra });

function runTo(w: World, from: number, to: number): void {
  for (let t = from; t <= to; t += 20) w.tick(t);
}

describe('怪物攻城 in the world', () => {
  it('siege monsters march through the gap into the safe zone and nobody needs to be near', () => {
    const w = world();
    expect(w.monsterSiege.start('测试', 0).ok).toBe(true);
    runTo(w, 0, 1000);
    const mobs = [...w.monsterSiege.aliveIn('biqi')];
    expect(mobs.length).toBe(3);
    expect(mobs.every((m) => m.isSiegeMonster && m.siegeTown === 'biqi' && m.y > 290)).toBe(true);
    runTo(w, 1020, 40_000);
    // Through the gap (the wall has no other way) and into the safe zone (radius 10 around 333,268).
    for (const m of mobs) {
      expect(m.death).toBe(false);
      expect(inSafeZone(m, w), `${m.x},${m.y}`).toBe(true);
    }
  });

  it('a siege monster hits a player at the safe point; a player still cannot hit a player there', () => {
    const w = world();
    const a = w.enter(ch('Defender', { hp: 5000 }), { map: '0', x: 333, y: 268, dir: 0 }, () => {}, 0);
    const b = w.enter(ch('Other'), { map: '0', x: 334, y: 268, dir: 0 }, () => {}, 0);
    a.hp = a.maxHp = 5000;
    a.attackMode = HAM_ALL;
    expect(inSafeZone(a, w)).toBe(true);
    expect(isProperTarget(a, b, 0, w)).toBe(false);
    w.monsterSiege.start('Defender', 0);
    runTo(w, 0, 45_000);
    expect(a.hp).toBeLessThan(5000);
    const mob = [...w.monsterSiege.aliveIn('biqi')][0];
    if (mob) expect(isProperTarget(a, mob, 45_000, w)).toBe(true);
  });

  it('siege monsters see a player 12 cells away and go for them instead of marching past (user request 2026-12-01)', () => {
    const hits = (over: Partial<MonsterSiegeConfig>): { hp: number; targeted: boolean } => {
      const w = world(over);
      // South of the wall, 12 cells east of the spawn: the march goes north-east to the gap at x 360.
      const p = w.enter(ch('Lookout', { hp: 5000 }), { map: '0', x: 321, y: 312, dir: 0 }, () => {}, 0);
      p.hp = p.maxHp = 5000;
      w.monsterSiege.start('Lookout', 0);
      runTo(w, 0, 12_000);
      return { hp: p.hp, targeted: [...w.monsterSiege.aliveIn('biqi')].some((m) => m.target === p) };
    };
    const now = hits({});
    expect(now.targeted || now.hp < 5000).toBe(true);
    expect(now.hp).toBeLessThan(5000);
    // With the normal monster sight (5 cells) and search times they march past.
    const old = hits({ viewRange: 5, searchMs: 3000, retargetMs: 8000 });
    expect(old.hp).toBe(5000);
  });

  it('tells every player, and removes what is left after the grace time', () => {
    const w = world();
    const seen: string[] = [];
    const p = w.enter(ch('Watcher'), { map: '0', x: 100, y: 100, dir: 0 }, () => {}, 0);
    const send = p.send.bind(p);
    p.send = (m) => {
      if (m.ident === SM_SYSMESSAGE) seen.push(decodeString(m.body));
      send(m);
    };
    w.monsterSiege.start('Watcher', 0);
    runTo(w, 0, 61_000);
    expect(w.monsterSiege.state).toBe('cleanup');
    const mobs = [...w.monsterSiege.aliveIn('biqi')];
    expect(mobs.length).toBe(3);
    runTo(w, 61_020, 64_000);
    expect(w.monsterSiege.state).toBe('idle');
    expect(mobs.every((m) => m.ghost)).toBe(true);
    expect(seen).toEqual([
      '[怪物攻城] Watcher 发动了怪物攻城！1 秒后怪物将进攻比奇城！',
      '[怪物攻城] 怪物开始进攻比奇城！',
      '[怪物攻城] 怪物攻城结束！剩下的怪物将在 2 秒后退去。',
      '[怪物攻城] 怪物已经退去。',
    ]);
  });
});
