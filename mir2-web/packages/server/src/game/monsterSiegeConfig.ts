// Not Delphi: the 怪物攻城 (monster siege) event tuning (user request 2026-11-28). Every number of the event is here so
// it can be tuned without touching the code: times, wave size, the monster lists per tier, the bot draft ratio and
// the spawn cells of each town.
import type { MonsterDef } from '../data/gameData';

export type SiegeTier = 'elite' | 'boss' | 'highBoss' | 'ultimateBoss';
export const SIEGE_TIERS: readonly SiegeTier[] = ['elite', 'boss', 'highBoss', 'ultimateBoss'];

export interface SiegeSpawn {
  x: number;
  y: number;
  /** Monsters appear in a square of this half-size around (x, y). */
  r: number;
  /** Relative chance of this spawn group in its town. */
  weight: number;
  /** 'outside' = far out, at the end of the roads into the town; 'inside' = in the town, near the safe zone. */
  side: 'outside' | 'inside';
}

export interface SiegeTownConfig {
  key: string;
  title: string;
  map: string;
  /** The safe point the monsters march to (a DEFAULT_SAFE_ZONES point). */
  center: { x: number; y: number };
  /** Part of each wave that attacks this town. */
  share: number;
  spawns: readonly SiegeSpawn[];
  /** Defender bots walk between these points (the safe zone and the main streets). */
  patrol: readonly { x: number; y: number }[];
}

export interface MonsterSiegeConfig {
  countdownMs: number;
  activeMs: number;
  /** Time between waves; the first wave comes when the active part starts. */
  waveIntervalMs: number;
  /** Monsters per wave, all towns together (split by `share`). */
  monstersPerWave: number;
  /** A wave spawns only up to this many live siege monsters (user decision: 600). */
  maxAlive: number;
  /** After the active part, the monsters that are left go away after this time. */
  cleanupGraceMs: number;
  /** Extra notices this long before the attack starts. */
  warnBeforeStartMs: readonly number[];
  tiers: Readonly<Record<SiegeTier, readonly string[]>>;
  /** Tier weights (elite, boss, highBoss, ultimateBoss) of the first and the last wave; the waves between are linear. */
  tierWeightsFirst: readonly [number, number, number, number];
  tierWeightsLast: readonly [number, number, number, number];
  /** HP multiplier of the first and the last wave (linear between). */
  hpScaleFirst: number;
  hpScaleLast: number;
  /** Siege monsters drop their normal items and gold (user decision). */
  dropLoot: boolean;
  /** Part of the online bots on town and field maps that go back to town to defend. */
  botDraftRatio: number;
  botDraftMinLevel: number;
  /** A bot killed by a siege monster revives after this time (other deaths: BOT_REVIVE_MS, 10 s). */
  botReviveMs: number;
  /** The flow field (walk distance to the centre) covers this many cells around the centre. */
  flowRadius: number;
  /** Inside this distance from the centre, siege monsters roam the safe zone. */
  arriveRadius: number;
  /**
   * Siege monsters see players this many cells away (normal monsters: 5, MONSTER_VIEW_RANGE), so they go for the
   * defenders in the town instead of roaming past them.
   */
  viewRange: number;
  /** Siege monsters look for players this often (normal monsters: every 1.5-5 s). */
  searchMs: number;
  /** A siege monster with a target looks again for a nearer one this often (normal monsters: 8 s). */
  retargetMs: number;
  towns: readonly SiegeTownConfig[];
}

/**
 * The spawn cells come from a walk-distance trace of 0.map and 3.map (2026-11-28) and 5.map and 11.map (2026-12-01):
 * 'outside' cells are 60-75 steps from the safe point, 'inside' cells 16-26 steps, spread around the town.
 * monsterSiege.test.ts checks that each one is walkable and reaches the centre. The four towns share each wave equally.
 */
export const MONSTER_SIEGE_CONFIG: MonsterSiegeConfig = {
  countdownMs: 180_000,
  activeMs: 600_000,
  waveIntervalMs: 15_000,
  monstersPerWave: 100,
  maxAlive: 600,
  cleanupGraceMs: 300_000,
  warnBeforeStartMs: [60_000],
  tiers: {
    // Monsters with art in the client (all are in mongen.txt). Melee elites are Lv 50+. The ranged ones (race 104
    // archers: 7 cells; race 94 牛魔法师: lightning, 5 cells) may be Lv 45+, so about 40% of the elites shoot
    // (user request 2026-12-01: more ranged monsters, fewer plain ones).
    elite: ['封魔卫士', '魔龙刀兵', '魔龙破甲兵', '魔龙力士', '魔龙战将', '血僵尸', '邪恶钳虫', '祖玛击雷将',
      '魔龙射手', '魔龙巨蛾', '变异骷髅0', '牛魔法师', '狐月虎虫'],
    boss: ['沃玛教主', '虹魔蝎卫', '封魔沃玛教主'],
    highBoss: ['虹魔猪卫', '黄泉教主', '封魔祖玛教主', '祖玛教主', '牛魔王', '古代黄泉教主'],
    ultimateBoss: ['魔龙教主', '虹魔教主', '古代沃玛教主', '古代祖玛击雷将'],
  },
  // User requests 2026-12-01: bosses are most of each wave (was 0.85/0.13/0.02/0 -> 0.45/0.3/0.17/0.08).
  tierWeightsFirst: [0.3, 0.4, 0.2, 0.1],
  tierWeightsLast: [0.1, 0.3, 0.35, 0.25],
  hpScaleFirst: 1,
  hpScaleLast: 1.5,
  dropLoot: true,
  botDraftRatio: 0.3,
  botDraftMinLevel: 0,
  botReviveMs: 60_000,
  flowRadius: 130,
  arriveRadius: 8,
  viewRange: 14,
  searchMs: 600,
  retargetMs: 3000,
  towns: [
    {
      key: 'biqi',
      title: '比奇城',
      map: '0',
      center: { x: 333, y: 268 },
      share: 0.25,
      spawns: [
        { x: 395, y: 244, r: 4, weight: 3, side: 'outside' },
        { x: 359, y: 328, r: 4, weight: 3, side: 'outside' },
        { x: 325, y: 332, r: 4, weight: 3, side: 'outside' },
        { x: 308, y: 328, r: 4, weight: 3, side: 'outside' },
        { x: 270, y: 262, r: 4, weight: 3, side: 'outside' },
        { x: 348, y: 201, r: 4, weight: 3, side: 'outside' },
        { x: 349, y: 266, r: 3, weight: 1, side: 'inside' },
        { x: 337, y: 284, r: 3, weight: 1, side: 'inside' },
        { x: 315, y: 274, r: 3, weight: 1, side: 'inside' },
        { x: 317, y: 261, r: 3, weight: 1, side: 'inside' },
      ],
      patrol: [
        { x: 333, y: 268 }, { x: 349, y: 266 }, { x: 337, y: 284 }, { x: 333, y: 293 }, { x: 315, y: 274 },
        { x: 317, y: 261 },
      ],
    },
    {
      key: 'mengzhong',
      title: '盟重土城',
      map: '3',
      center: { x: 330, y: 330 },
      share: 0.25,
      spawns: [
        { x: 386, y: 310, r: 4, weight: 3, side: 'outside' },
        { x: 390, y: 355, r: 4, weight: 3, side: 'outside' },
        { x: 329, y: 390, r: 4, weight: 3, side: 'outside' },
        { x: 269, y: 356, r: 4, weight: 3, side: 'outside' },
        { x: 263, y: 325, r: 4, weight: 3, side: 'outside' },
        { x: 391, y: 301, r: 4, weight: 3, side: 'outside' },
        { x: 346, y: 328, r: 3, weight: 1, side: 'inside' },
        { x: 335, y: 349, r: 3, weight: 1, side: 'inside' },
        { x: 314, y: 321, r: 3, weight: 1, side: 'inside' },
        { x: 322, y: 313, r: 3, weight: 1, side: 'inside' },
      ],
      patrol: [
        { x: 330, y: 330 }, { x: 346, y: 328 }, { x: 335, y: 349 }, { x: 329, y: 354 }, { x: 314, y: 321 },
        { x: 322, y: 313 },
      ],
    },
    {
      // Open ground (no town wall); the sea is west of x 80, so no spawns there.
      key: 'cangyue',
      title: '苍月岛',
      map: '5',
      center: { x: 140, y: 335 },
      share: 0.25,
      spawns: [
        { x: 84, y: 267, r: 4, weight: 3, side: 'outside' },
        { x: 140, y: 267, r: 4, weight: 3, side: 'outside' },
        { x: 195, y: 294, r: 4, weight: 3, side: 'outside' },
        { x: 207, y: 343, r: 4, weight: 3, side: 'outside' },
        { x: 184, y: 400, r: 4, weight: 3, side: 'outside' },
        { x: 121, y: 402, r: 4, weight: 3, side: 'outside' },
        { x: 122, y: 314, r: 3, weight: 1, side: 'inside' },
        { x: 161, y: 324, r: 3, weight: 1, side: 'inside' },
        { x: 161, y: 346, r: 3, weight: 1, side: 'inside' },
        { x: 128, y: 356, r: 3, weight: 1, side: 'inside' },
      ],
      patrol: [
        { x: 140, y: 335 }, { x: 122, y: 314 }, { x: 161, y: 324 }, { x: 161, y: 346 }, { x: 128, y: 356 },
      ],
    },
    {
      // The diagonal town walls have gates on each side; the 'outside' cells are beyond them.
      key: 'bairimen',
      title: '白日门',
      map: '11',
      center: { x: 177, y: 324 },
      share: 0.25,
      spawns: [
        { x: 120, y: 256, r: 4, weight: 3, side: 'outside' },
        { x: 187, y: 256, r: 4, weight: 3, side: 'outside' },
        { x: 241, y: 284, r: 4, weight: 3, side: 'outside' },
        { x: 242, y: 337, r: 4, weight: 3, side: 'outside' },
        { x: 215, y: 391, r: 4, weight: 3, side: 'outside' },
        { x: 115, y: 387, r: 4, weight: 3, side: 'outside' },
        { x: 109, y: 325, r: 4, weight: 3, side: 'outside' },
        { x: 165, y: 303, r: 3, weight: 1, side: 'inside' },
        { x: 198, y: 326, r: 3, weight: 1, side: 'inside' },
        { x: 165, y: 345, r: 3, weight: 1, side: 'inside' },
        { x: 156, y: 329, r: 3, weight: 1, side: 'inside' },
      ],
      patrol: [
        { x: 177, y: 324 }, { x: 165, y: 303 }, { x: 198, y: 326 }, { x: 165, y: 345 }, { x: 156, y: 329 },
      ],
    },
  ],
};

/** Races that cannot march: they hide in the ground (85, 95, 107) or never move (stickMode, monsterAi.ts:51). */
const NO_MARCH_RACES: ReadonlySet<number> = new Set([55, 85, 95, 103, 107, 110, 111, 112, 115, 116]);
export const SIEGE_MIN_LEVEL = 45;

/**
 * The tier lists without the names this server cannot use (unknown, below SIEGE_MIN_LEVEL, a race that cannot march,
 * or a race the server does not run). `dropped` lists them with the reason, for the log.
 */
export function usableTiers(
  cfg: MonsterSiegeConfig, monsters: ReadonlyMap<string, MonsterDef>, raceSupported: (race: number) => boolean,
): { tiers: Record<SiegeTier, string[]>; dropped: string[] } {
  const tiers = { elite: [], boss: [], highBoss: [], ultimateBoss: [] } as Record<SiegeTier, string[]>;
  const dropped: string[] = [];
  for (const t of SIEGE_TIERS) {
    for (const name of cfg.tiers[t]) {
      const def = monsters.get(name);
      if (!def) dropped.push(`${name}: unknown`);
      else if (def.level < SIEGE_MIN_LEVEL) dropped.push(`${name}: level ${def.level}`);
      else if (NO_MARCH_RACES.has(def.race)) dropped.push(`${name}: race ${def.race} cannot march`);
      else if (!raceSupported(def.race)) dropped.push(`${name}: race ${def.race} not supported`);
      else tiers[t].push(name);
    }
  }
  return { tiers, dropped };
}
