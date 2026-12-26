// Not Delphi: where an AI bot hunts. Each mongen line is a spot. A spot fits a bot when a simple fight model says the
// bot kills its monster before it loses too much HP; the best spot gives the most exp per second.
import { BOSS_NAMES } from '@mir2/shared/game/bosses';
import type { Range } from '@mir2/shared/game/combat';
import type { MapGate } from '@mir2/shared/game/mapInfo';
import type { MonGenEntry } from '@mir2/shared/game/spawns';
import { HIT_INTERVAL_MS } from '../config';
import type { MonsterDef } from '../data/gameData';
import type { RouteEdge } from './path';

export interface HuntSpot {
  map: string;
  x: number;
  y: number;
  range: number;
  count: number;
  monster: MonsterDef;
}

/** The fighting numbers of a bot (a warrior). */
export interface Fighter {
  dc: Range;
  ac: Range;
  maxHp: number;
  /** MIR2_PLAYER_SPEED. */
  speed: number;
  level: number;
  /** Spell damage (the monster's MAC counts, not its AC). */
  magic?: boolean;
  /** Max levels above the bot a monster may be (default MAX_LEVEL_GAP). */
  levelGap?: number;
}

/** Races that are not prey: guards (11, 12, 112) and castle/town structures (110, 111). Race 101 statues wake on approach. */
const NOT_PREY = new Set([11, 12, 110, 111, 112]);
/** A bot does not hunt monsters more than this many levels above it. */
export const MAX_LEVEL_GAP = 10;
/** Walk time counted per kill (the bot walks between monsters). */
const WALK_MS_PER_KILL = 3000;

/** The mongen lines of the maps the client has, without guards/unknowns; keeps large mob packs (count >= 5, e.g. H005 尸王) and boss-only rooms (e.g. D515). */
export function huntSpots(monGen: readonly MonGenEntry[], monsters: ReadonlyMap<string, MonsterDef>, canMap: (m: string) => boolean): HuntSpot[] {
  const out: HuntSpot[] = [];
  const hasNormal = new Set<string>();
  const bossFallback: HuntSpot[] = [];
  for (const g of monGen) {
    const monster = monsters.get(g.monName);
    if (!monster || g.count <= 0 || monster.exp <= 0 || NOT_PREY.has(monster.race)) continue;
    if (!canMap(g.map)) continue;
    if (BOSS_NAMES.has(g.monName) && g.count <= 4) {
      if (BOSS_FLOORS.has(g.map)) bossFallback.push({ map: g.map, x: g.x, y: g.y, range: g.range, count: g.count, monster });
      continue;
    }
    hasNormal.add(g.map);
    out.push({ map: g.map, x: g.x, y: g.y, range: g.range, count: g.count, monster });
  }
  for (const s of bossFallback) {
    if (!hasNormal.has(s.map)) out.push(s);
  }
  return out;
}

/** The fight model: time to kill. */
export function fight(f: Fighter, m: MonsterDef): { killMs: number } {
  const botDmg = Math.max(1, (f.dc.lo + f.dc.hi) / 2 - (f.magic ? m.mac : m.ac));
  const hits = Math.ceil(m.hp / botDmg);
  return { killMs: hits * (HIT_INTERVAL_MS / f.speed) };
}

/** May the bot fight this monster? (also used to pick targets on the spot). */
export function canFight(f: Fighter, m: MonsterDef): boolean {
  // Not Delphi (user decision 2026-12-01): the level gap only. The HP-loss limit (the estimated HP a kill costs had to
  // be at most 45-60% of max HP, 85% on a brave venture) is gone.
  return m.level <= f.level + (f.levelGap ?? MAX_LEVEL_GAP);
}

/** Drop value (gold) per second against this monster (0 = does not fit); `value` = the value of one kill. */
export function goldRate(f: Fighter, m: MonsterDef, value: number): number {
  if (!canFight(f, m)) return 0;
  return (value * 1000) / (fight(f, m).killMs + WALK_MS_PER_KILL);
}

/** Exp per second against this monster (0 = does not fit). */
export function expRate(f: Fighter, m: MonsterDef): number {
  if (!canFight(f, m)) return 0;
  const r = fight(f, m);
  return (m.exp * 1000) / (r.killMs + WALK_MS_PER_KILL);
}

/**
 * Monsters of a spot per hunter that the spot feeds well: each hunter more makes the spot less good
 * (1 / (1 + hunters / (count / MONSTERS_PER_HUNTER))), so bots go where few hunt. Before, the share was full up to
 * count / 2 hunters and 19 bots crowded a 40-monster spot.
 */
const MONSTERS_PER_HUNTER = 4;
/** Weight of each hunter in the crowd share (user decision 2026-11-27: was 1; bots piled into 幻境 and 石墓). */
const CROWD_WEIGHT = 2;
/**
 * A bot hunts a good spot about this long, so the walk there is shared over this time. 10 minutes kept level 35+ bots
 * on the low spots near where they levelled: 5 gates to a spot twice as good scored lower than staying.
 */
export const STAY_MS = 60 * 60_000;
/** Walk time per cell (a little slower than a walk step: turns and blocked cells). */
const MS_PER_CELL = 350;
/** Cells counted per gate on the way (the walk inside each map between). */
const CELLS_PER_GATE = 600;

/** Overworld hub/town maps treated as depth 0 when computing dungeon floor depths. */
const TOWN_MAPS = new Set(['0', '1', '2', '3', '4', '5', '6', '11']);
/** Score bonus for farther regions (封魔/苍月/魔龙/赤月/幻境) for bots above CAVE_LEVEL_MAX (still gated by canFight). */
export const FAR_REGION_BONUS = 1.45;

/** True for overworld towns/fields and town indoor buildings (numeric maps except 魔龙 dungeon floors 61-66, 611-632). */
export function isOpenMap(map: string): boolean {
  return /^\d+$/.test(map) && !/^6[1-6]\d?$/.test(map);
}

/** True for tiny pass-through maze rooms (石墓阵 D71601..D71625, 祖玛阁 D5061..D5069) that should not drown out real floors. */
export function isMazeRoom(map: string): boolean {
  return /^D(?:716\d\d|506\d)$/.test(map);
}

/** True for distant/late regions: 封魔谷/殿, 苍月岛/牛魔, 魔龙城/荒野/雷炎, 白日门/赤月, 幻境. */
export function isFarRegion(map: string): boolean {
  if (map === '4' || map === '5' || map === '6' || map === '11') return true;
  if (/^H0\d\d$/.test(map)) return true;
  if (/^D20(?:0\d|1[0-3]|[5678]\d)$/.test(map)) return true;
  if (/^D100\d+$/.test(map)) return true;
  if (/^6[1-6]\d?$/.test(map)) return true;
  return false;
}

/**
 * Computes each map's dungeon floor depth (hops from the nearest overworld town map).
 * Uses physical map gates plus intra-dungeon NPC transitions (e.g. H003->H004) and the H001 entrance,
 * excluding city-to-deep-dungeon veteran shortcuts (e.g. 0->D504) so deep floors keep their true depth.
 */
export function dungeonDepths(gates: Iterable<MapGate>, teleports: Iterable<RouteEdge> = []): Map<string, number> {
  const adj = new Map<string, string[]>();
  const add = (src: string, dst: string): void => {
    if (src === dst) return;
    const l = adj.get(src);
    if (l) l.push(dst);
    else adj.set(src, [dst]);
  };
  for (const g of gates) add(g.srcMap, g.dstMap);
  for (const t of teleports) {
    if (!TOWN_MAPS.has(t.srcMap) || t.dstMap === 'H001') add(t.srcMap, t.dstMap);
  }
  const depth = new Map<string, number>();
  const q: string[] = [];
  for (const m of TOWN_MAPS) {
    depth.set(m, 0);
    q.push(m);
  }
  for (let qi = 0; qi < q.length; qi++) {
    const cur = q[qi];
    const d = depth.get(cur)!;
    for (const next of adj.get(cur) ?? []) {
      if (depth.has(next)) continue;
      depth.set(next, d + 1);
      q.push(next);
    }
  }
  return depth;
}

/**
 * How a bot of some level likes spots (not Delphi; the user's wish: young bots roam, then try the caves).
 * - `only`: spots it may pick (null = all; the rule falls back to all when none of these fits).
 * - `walkScale`: how much the walk there counts (1 = the full STAY_MS share, 0 = not at all).
 * - `band`: spots within this share of the best score are picked at random.
 * - `bonus`: a factor on the score of a spot.
 */
export interface SpotTaste {
  only: ((s: HuntSpot) => boolean) | null;
  /** Optional soft preference (e.g. local town's dungeons): used when its best spot is >= 55% of global best. */
  prefer?: ((s: HuntSpot) => boolean) | null;
  walkScale: number;
  band: number;
  bonus: (s: HuntSpot) => number;
  /** True on a brave higher-dungeon venture: relaxes Fighter levelGap so the bot challenges stronger floors. */
  brave?: boolean;
}

/** The default taste: the best exp after the walk, a 5% band. A wider band let a bot walk far for the same monster. */
export const PLAIN_TASTE: SpotTaste = { only: null, walkScale: 1, band: 0.95, bonus: () => 1 };
/** Below this level a bot roams all of its home map (比奇省 for the 新手村 bots). */
export const ROAM_LEVEL = 10;
/** From ROAM_LEVEL up to this level a bot likes the beginner caves. */
export const CAVE_LEVEL_MAX = 24;
/** The monsters of a beginner cave are at most this level (兽人古墓, 洞穴, 沃玛寺庙 bats, the 废矿 僵尸). */
export const CAVE_MONSTER_MAX = 25;
/** The score factor of a beginner cave spot. */
const CAVE_BONUS = 2.5;
/** The score factor of the spot a roaming or cave bot hunts now: it goes on to another one at the next choice. */
const ROAM_STAY = 0.5;
const CAVE_STAY = 0.8;
/**
 * The far-region and depth bonuses do not stack past this (user decision 2026-11-27: far x1.45 times depth x1.6 sent
 * almost every level 30+ bot to 幻境 and 石墓).
 */
export const BONUS_CAP = 1.5;
/** Share of spot picks of a bot above CAVE_LEVEL_MAX that go to a lower dungeon (any one it outlevels), like a player. */
export const LOW_VISIT_PCT = 25;
/** Reduced lower-dungeon visit share for Lv 38+ bots so endgame bots focus on endgame regions. */
export const ENDGAME_LOW_VISIT_PCT = 10;
/** A lower dungeon: a dungeon spot whose monster is at least this many levels below the bot. */
export const LOW_VISIT_GAP = 10;
/** Share of spot picks of a bot above CAVE_LEVEL_MAX that venture into a higher-level dungeon. */
export const HIGH_VISIT_PCT = 10;
/** Higher-dungeon venture share for Lv 40+ bots (pushes bots into 魔龙荒野/赤月深层/封魔殿). */
export const ENDGAME_HIGH_VISIT_PCT = 20;
/** Max monster level above the bot on a higher-dungeon venture (still capped so bots do not suicide into bosses). */
export const HIGH_VISIT_GAP = 20;
/** Normal levelGap for Lv 40+ bots carrying large bundled potions (allows Lv 43+ to hunt Lv 58 魔龙 monsters). */
export const HIGH_LEVEL_GAP = 15;
/** Pass-through level gap for Lv 35+ bots running past monsters with bundled potions (unlocks 封魔殿 via D2001 & deep 赤月). */
export const ENDGAME_PASS_GAP = 20;
/** Level threshold at which bots actively prioritize the 5 endgame regions (赤月, 牛魔, 封魔, 祖玛深层, 魔龙). */
export const ENDGAME_LEVEL = 38;

/** True for the 5 high-end regions (赤月, 苍月骨魔/牛魔, 封魔殿线, 祖玛深层, 魔龙). */
export function isEndgameRegion(map: string): boolean {
  if (/^D100\d+$/i.test(map)) return true; // 赤月峡谷
  if (/^D20[67]\d$/i.test(map)) return true; // 骨魔洞 & 牛魔寺庙
  if (/^D20(?:0\d|1[0-3])$/i.test(map)) return true; // 封魔矿区/殿线
  if (/^D50[3-5]$|^D507\d$/i.test(map)) return true; // 祖玛 3-5 / 7层
  if (/^6$|^6[1-6]\d?$|^D208\d$/i.test(map)) return true; // 魔龙城 & 魔龙荒野
  return false;
}

/** The beginner caves: dungeon maps (D...) whose spot monsters are all at most CAVE_MONSTER_MAX. */
export function beginnerCaves(spots: readonly HuntSpot[]): Set<string> {
  const top = new Map<string, number>();
  for (const s of spots) if (s.map.startsWith('D')) top.set(s.map, Math.max(top.get(s.map) ?? 0, s.monster.level));
  return new Set([...top].filter(([, lv]) => lv <= CAVE_MONSTER_MAX).map(([m]) => m));
}

/** A bot's own liking of a spot: a fixed factor 1 +- LIKING from its name and the spot, so bots spread out. */
export const LIKING = 0.2;
export function liking(name: string, s: HuntSpot): number {
  return likingFrom(nameHash(name), s);
}

/** The FNV-1a state after a bot's name: liking() hashes `name|map|x|y`, so the name part is done once per pick. */
export function nameHash(name: string): number {
  let h = 2166136261;
  for (let i = 0; i < name.length; i++) h = Math.imul(h ^ name.charCodeAt(i), 16777619);
  return h;
}

/** The `|map|x|y` part of a spot's liking key, made once per spot. */
const spotSuffix = new WeakMap<HuntSpot, string>();

/** liking() from nameHash(name): the same value, without a new string per spot. */
export function likingFrom(nameH: number, s: HuntSpot): number {
  let key = spotSuffix.get(s);
  if (key === undefined) {
    key = `|${s.map}|${s.x}|${s.y}`;
    spotSuffix.set(s, key);
  }
  let h = nameH;
  for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
  return 1 - LIKING + ((h >>> 0) % 1001) / 1000 * 2 * LIKING;
}

/**
 * Floors with a boss that bots want more (user decision 2026-11-27): 赤月魔穴 D10062 (赤月恶魔), 恶魔祭坛 D10061,
 * 祖玛神殿七层 D5071-D5074 and 祖玛教主之家 D515 (祖玛教主), 沃玛寺庙 D024 (沃玛教主), 牛魔寺庙大厅 D2079 (牛魔王),
 * 封魔殿 D2013 (虹魔教主), and the deeper 幻境 floors H005-H010 (黄泉教主, 祖玛教主, 赤月恶魔, 牛魔王).
 * The bonus only raises the score: canFight and the pass levels still decide who may go there.
 */
export const BOSS_FLOORS: ReadonlySet<string> = new Set([
  '66', 'D024', 'D717', 'D10062', 'D10061', 'D5071', 'D5072', 'D5073', 'D5074', 'D515', 'D2067', 'D2079', 'D2013',
  'H005', 'H006', 'H007', 'H008', 'H009', 'H010',
]);
/** Score factor of a spot on a boss floor. */
export const BOSS_FLOOR_BONUS = 1.5;

/** The region tests of a map, made once per map name (pickSpot ran 5 regex tests for each of 2 627 spots per pick). */
export interface MapFlags {
  endgame: boolean;
  far: boolean;
  maze: boolean;
  /** 幻境 H001..H099. */
  huanjing: boolean;
  /** 赤月峡谷 D100x. */
  chiyue: boolean;
  town: boolean;
  /** One of BOSS_FLOORS. */
  boss: boolean;
}
const mapFlagCache = new Map<string, MapFlags>();
export function mapFlags(map: string): MapFlags {
  let f = mapFlagCache.get(map);
  if (!f) {
    f = {
      endgame: isEndgameRegion(map), far: isFarRegion(map), maze: isMazeRoom(map), huanjing: /^H0\d\d$/i.test(map),
      chiyue: /^D100\d+$/i.test(map), town: TOWN_MAPS.has(map), boss: BOSS_FLOORS.has(map),
    };
    mapFlagCache.set(map, f);
  }
  return f;
}

/** Chance (0..100) that a bot picking from a town prefers that town's regional dungeons/fields when competitive. */
export const LOCAL_REGION_PCT = 80;
/** Minimum ratio (local best / global best) for the local-region preference to hold (prevents Lv48 bots staying in 比奇). */
const LOCAL_MIN_SHARE = 0.55;

/** Maps a town (or its indoor shop rooms) to its regional hub ID ('0', '3', '4', '5', '6', '11'), or null. */
export function townRegionOf(map: string): string | null {
  if (map === '0' || map === '1' || map === '2' || /^01(?:[0-3]\d|4[0-4])$/.test(map)) return '0';
  if (map === '3' || (/^01(?:4[5-9]|5\d|6\d)$/.test(map) && map !== '0157')) return '3';
  if (map === '4' || /^B34\d$/i.test(map)) return '4';
  if (map === '5' || /^B35\d$/i.test(map)) return '5';
  if (map === '6') return '6';
  if (map === '11' || map === '12' || /^100\d$/.test(map)) return '11';
  return null;
}

/** Predicate matching the regional dungeons and fields belonging to `townMap` (null when `townMap` is not a town). */
export function regionMapsOfTown(townMap: string): ((map: string) => boolean) | null {
  const hub = townRegionOf(townMap);
  switch (hub) {
    case '0':
      return (m) => m === '0' || m === '1' || m === '2'
        || /^D0[0-5]\d$|^DM0\d\d$|^E0\d\d$|^D4\d+$|^E4\d+$|^Q004$/i.test(m);
    case '3':
      return (m) => m === '3' || m === '0157'
        || /^D5\d+$|^D6\d+$|^E6\d+$|^D7\d+$|^E7\d+$|^H0\d\d$/i.test(m);
    case '4':
      return (m) => m === '4' || /^D20(?:0\d|1\d)$/i.test(m);
    case '5':
      return (m) => m === '5' || /^D20[567]\d$/i.test(m);
    case '6':
      return (m) => m === '6' || /^6[1-6]\d?$|^D208\d$/i.test(m);
    case '11':
      return (m) => m === '11' || m === '12' || /^D100\d+$/i.test(m);
    default:
      return null;
  }
}

/**
 * The taste of a bot of `level` (`home` = its home map, `current` = the spot it hunts now, `name` = the bot's name for
 * its own liking of each spot, `depth` = optional dungeon floor depth lookup to favor deeper floors, `hereMap` = optional
 * current map so bots picking from a town favor that town's regional dungeons LOCAL_REGION_PCT of the time).
 */
export function spotTaste(
  level: number,
  home: string,
  current: HuntSpot | null,
  caves: ReadonlySet<string>,
  name = '',
  depth?: (map: string) => number,
  pick?: (n: number) => number,
  hereMap?: string,
): SpotTaste {
  const nameH = nameHash(name);
  const own = (s: HuntSpot): number => (name === '' ? 1 : likingFrom(nameH, s));
  const stay = (f: number) => (s: HuntSpot): number => (s === current ? f : 1) * own(s);
  const localHub = hereMap ? townRegionOf(hereMap) : null;
  const region = hereMap ? regionMapsOfTown(hereMap) : null;
  // The region test is a regex: run it once per map, not once per spot.
  const regionMemo = new Map<string, boolean>();
  const localRegion = region
    ? (m: string): boolean => {
      let v = regionMemo.get(m);
      if (v === undefined) regionMemo.set(m, (v = region(m)));
      return v;
    }
    : null;
  // Lv 38+ bots in starter hubs (比奇 0 / 盟重 3) migrate out to endgame regions 50% of the time, while keeping 80%
  // local loyalty once they are already in 封魔 (4), 苍月 (5), 魔龙 (6), or 白日门 (11).
  const localPct = level >= ENDGAME_LEVEL && (localHub === '0' || localHub === '3') ? 50 : LOCAL_REGION_PCT;
  const preferLocal = localRegion && pick && pick(100) < localPct
    ? (s: HuntSpot): boolean => localRegion(s.map)
    : null;
  if (level < ROAM_LEVEL) return { only: (s) => s.map === home, walkScale: 0, band: 0.6, bonus: stay(ROAM_STAY) };
  if (level <= CAVE_LEVEL_MAX) {
    const here = stay(CAVE_STAY);
    return {
      only: null,
      prefer: preferLocal,
      walkScale: 0.45,
      band: 0.6,
      bonus: (s) => {
        const d = depth ? depth(s.map) : 0;
        const deep = d >= 2 ? 1 + Math.min(0.45, (d - 1) * 0.15) : 1;
        return here(s) * (caves.has(s.map) ? CAVE_BONUS : 1) * deep * (mapFlags(s.map).boss ? BOSS_FLOOR_BONUS : 1);
      },
    };
  }
  // Now and then a lower dungeon (25%, or 10% at Lv 38+) or a brave higher dungeon (10%, or 20% at Lv 40+).
  if (pick) {
    const lowPct = level >= ENDGAME_LEVEL ? ENDGAME_LOW_VISIT_PCT : LOW_VISIT_PCT;
    const highPct = level >= 40 ? ENDGAME_HIGH_VISIT_PCT : HIGH_VISIT_PCT;
    const roll = pick(100);
    if (roll < lowPct) {
      return {
        only: (s) => s.map.startsWith('D') && !mapFlags(s.map).maze && s.monster.level <= level - LOW_VISIT_GAP,
        prefer: preferLocal,
        walkScale: 0.45,
        band: 0,
        bonus: own,
      };
    }
    if (roll < lowPct + highPct) {
      return {
        only: (s) => !mapFlags(s.map).town && !mapFlags(s.map).maze && s.monster.level > level,
        prefer: preferLocal,
        walkScale: 0.35,
        band: 0.4,
        bonus: own,
        brave: true,
      };
    }
  }
  return {
    only: null,
    prefer: preferLocal,
    walkScale: 0.7,
    band: 0.65,
    bonus: (s) => {
      const d = depth ? depth(s.map) : 0;
      const deep = d >= 2 ? 1 + Math.min(0.35, (d - 1) * 0.08) : 1;
      const mf = mapFlags(s.map);
      const far = mf.far ? FAR_REGION_BONUS : 1;
      const maze = mf.maze ? 0.35 : 1;
      let mult = Math.min(BONUS_CAP, far * deep);
      // Lv 38+ endgame incentive: strongly favor 赤月 (compensating for spiders' lower raw EXP), 牛魔, 封魔, 祖玛, 魔龙.
      if (level >= ENDGAME_LEVEL && mf.endgame) {
        mult = mf.chiyue ? 2.2 : 1.85;
      }
      return own(s) * mult * maze * (mf.boss ? BOSS_FLOOR_BONUS : 1);
    },
  };
}

/**
 * The spot to hunt: the best exp rate after the walk there (the walk time counts against STAY_MS of hunting).
 * `hops(map)` = gates to that map (undefined = no route). Among spots within the taste band of the best, one map is
 * picked at random first and then a spot on that map (`pick(n)` = 0..n-1), so maps with 60 small mongen lines do not
 * drown out maps with 10 whole-floor lines.
 */
export function pickSpot(
  spots: readonly HuntSpot[], f: Fighter, here: { map: string; x: number; y: number },
  hops: (map: string) => number | undefined, pick: (n: number) => number,
  load: (s: HuntSpot) => number = () => 0,
  rate: (f: Fighter, m: MonsterDef, map: string) => number = expRate,
  taste: SpotTaste = PLAIN_TASTE,
): HuntSpot | null {
  const scored: { s: HuntSpot; v: number }[] = [];
  for (const s of spots) {
    const r = rate(f, s.monster, s.map);
    if (r <= 0) continue;
    let cells: number;
    if (s.map === here.map) {
      cells = Math.max(0, Math.max(Math.abs(s.x - here.x), Math.abs(s.y - here.y)) - s.range);
    } else {
      const h = hops(s.map);
      if (h === undefined) continue;
      // Cap per-hop walk penalty at 4 hops for endgame/幻境 floors so deep halls (D2008-D2013, D1004-D10062, H006-H010)
      // compete evenly with entrance floors (D2003, D10011, H001).
      const mf = mapFlags(s.map);
      const effHops = mf.endgame || mf.huanjing ? Math.min(h, 4) : h;
      cells = effHops * CELLS_PER_GATE;
    }
    const walkMs = cells * MS_PER_CELL * taste.walkScale;
    // Hunters share a spot's monsters: the more there, the less good it is.
    const share = 1 / (1 + (CROWD_WEIGHT * load(s)) / Math.max(1, s.count / MONSTERS_PER_HUNTER));
    scored.push({ s, v: r * (STAY_MS / (STAY_MS + walkMs)) * Math.min(1, s.count / 20) * share * taste.bonus(s) });
  }
  const only = taste.only;
  let pool = only && scored.some((e) => only(e.s)) ? scored.filter((e) => only(e.s)) : scored;
  if (pool.length === 0) return null;
  let best = Math.max(...pool.map((e) => e.v));
  if (taste.prefer) {
    const pref = taste.prefer;
    const localPool = pool.filter((e) => pref(e.s));
    if (localPool.length > 0) {
      const bestLocal = Math.max(...localPool.map((e) => e.v));
      if (taste.band === 0 || bestLocal >= best * LOCAL_MIN_SHARE) {
        pool = localPool;
        best = bestLocal;
      }
    }
  }
  const good = pool.filter((e) => e.v >= best * taste.band);
  // Pick a map uniformly among qualifying maps first, then a qualifying spot on that map.
  const byMap = new Map<string, HuntSpot[]>();
  for (const e of good) {
    const list = byMap.get(e.s.map);
    if (list) list.push(e.s);
    else byMap.set(e.s.map, [e.s]);
  }
  const mapLists = [...byMap.values()];
  const chosenMap = mapLists.length === 1 ? mapLists[0] : mapLists[pick(mapLists.length)];
  return chosenMap.length === 1 ? chosenMap[0] : chosenMap[pick(chosenMap.length)];
}

/**
 * Not Delphi (user decision 2026-12-01): how bots pick a spot. 'spread' fills the whole world by free room (pickSpotSpread);
 * 'exp' is the older best-exp rule (pickSpot). A switch so bots:bench and the probes can compare them.
 */
export const spotRule: { mode: 'spread' | 'exp' } = { mode: 'spread' };
/**
 * Room of a boss floor and of an endgame floor, times the normal room (monsters / MONSTERS_PER_HUNTER): the monsters
 * there are strong, and a small floor like 牛魔寺庙大厅 D2079, 祖玛教主之家 D515 or 恶魔祭坛 D10061 needs more bots to
 * clear it (user decision 2026-12-01).
 */
export const BOSS_ROOM = 3;
export const ENDGAME_ROOM = 1.5;
/** spread: a spot qualifies when its monster is at most this many levels below the bot (lower floors get hunters too). */
export const SPREAD_LOW_GAP = 25;
/** spread: score factor per map hop to the spot (near floors fill first; no cap for 幻境 or endgame floors). */
export const SPREAD_HOP = 0.7;
/** spread: the factor per map hop to a boss or endgame floor: they are deep (D2079 is 9 maps from 盟重) but need bots. */
export const SPREAD_HOP_DEEP = 0.85;
/** spread: max map hops penalized for boss and endgame floors so 12-14 hop halls (封魔殿 D2013) compete fairly. */
export const SPREAD_DEEP_HOP_CAP = 6;
/** spread: free room counted for a full spot, so a bot still picks one when every spot is full. */
const SPREAD_FULL = 0.25;

/** Hunters a spot feeds well: monsters / MONSTERS_PER_HUNTER, more on boss and endgame floors (min 16 on boss-only rooms like D515). */
export function spotRoom(s: HuntSpot): number {
  const mf = mapFlags(s.map);
  const base = (s.count / MONSTERS_PER_HUNTER) * (mf.boss ? BOSS_ROOM : mf.endgame ? ENDGAME_ROOM : 1);
  return mf.boss && s.count <= 4 && BOSS_NAMES.has(s.monster.name) ? Math.max(16, base) : base;
}

/**
 * spread: the score bonus of a spot (kept from the exp rule, user decision 2026-12-01): endgame floors x1.85 (赤月
 * x2.2) from ENDGAME_LEVEL, boss floors x1.5, maze rooms x0.35, and the bot's own liking (x0.8..1.2).
 */
export function spreadBonus(level: number, name: string): (s: HuntSpot) => number {
  const nameH = nameHash(name);
  return (s) => {
    const mf = mapFlags(s.map);
    const end = level >= ENDGAME_LEVEL && mf.endgame ? (mf.chiyue ? 2.2 : 1.85) : 1;
    return (name === '' ? 1 : likingFrom(nameH, s)) * end * (mf.boss ? BOSS_FLOOR_BONUS : 1) * (mf.maze ? 0.35 : 1);
  };
}

/**
 * spread: the spot to hunt, so the bots fill the whole world, lower floors too. A spot qualifies when the bot may
 * fight its monster (rate > 0) and the monster is at most SPREAD_LOW_GAP levels below the bot. Its score is
 *   free room (spotRoom - hunters there, at least SPREAD_FULL) x sqrt(rate / best rate) x SPREAD_HOP ^ map hops x bonus
 *   (SPREAD_HOP_DEEP per hop to a boss or endgame floor),
 * and the bot picks at random, weighted by the score: a spot with twice the free room gets about twice the bots.
 * `load(s)` >= 1e8 marks a spot the bot must not pick (a bad spot).
 */
export function pickSpotSpread(
  spots: readonly HuntSpot[], f: Fighter, here: { map: string },
  hops: (map: string) => number | undefined, pick: (n: number) => number,
  load: (s: HuntSpot) => number, rate: (f: Fighter, m: MonsterDef, map: string) => number,
  bonus: (s: HuntSpot) => number, only: ((s: HuntSpot) => boolean) | null = null,
): HuntSpot | null {
  const cands: { s: HuntSpot; r: number; h: number; l: number }[] = [];
  let bestR = 0;
  for (const s of spots) {
    if (only && !only(s)) continue;
    if (s.monster.level < f.level - SPREAD_LOW_GAP) continue;
    const r = rate(f, s.monster, s.map);
    if (r <= 0) continue;
    const h = s.map === here.map ? 0 : hops(s.map);
    if (h === undefined) continue;
    const l = load(s);
    if (l >= 1e8) continue;
    cands.push({ s, r, h, l });
    if (r > bestR) bestR = r;
  }
  if (cands.length === 0) return null;
  const w: number[] = [];
  let total = 0;
  for (const c of cands) {
    const mf = mapFlags(c.s.map);
    const deep = mf.boss || mf.endgame;
    const hop = deep ? SPREAD_HOP_DEEP : SPREAD_HOP;
    const effH = deep ? Math.min(c.h, SPREAD_DEEP_HOP_CAP) : c.h;
    // Boss-only rooms (e.g. D515 祖玛教主, count <= 4) have low solo exp/s due to huge boss HP; treat their rate factor
    // as 1.0 so raid groups still visit instead of being crushed by sqrt(17/457).
    const rateFactor = c.s.count <= 4 && BOSS_NAMES.has(c.s.monster.name) ? 1 : Math.sqrt(c.r / bestR);
    const v = Math.max(SPREAD_FULL, spotRoom(c.s) - c.l) * rateFactor * hop ** effH * bonus(c.s);
    w.push(v);
    total += v;
  }
  let x = (pick(1_000_000) / 1_000_000) * total;
  for (let i = 0; i < cands.length; i++) {
    x -= w[i];
    if (x < 0) return cands[i].s;
  }
  return cands[cands.length - 1].s;
}

/** A spot with at least this many monsters is common on its map (a boss or a few guards do not block the way). */
const PASS_MIN_COUNT = 5;

/**
 * Not Delphi: the level of the hardest common monster a bot must cross to reach each map from a town (the best route,
 * not counting the map itself). D2003..D2010 hold level 30 spots, but the way leads through D2001 (level 50-60): a level
 * 30 bot that picks them dies on the way. A bot picks a spot only when it can fight this level (canFight's gap).
 */
export function passLevels(
  edges: Iterable<{ srcMap: string; dstMap: string }>,
  spots: readonly HuntSpot[],
  towns: Iterable<string> = TOWN_MAPS,
): Map<string, number> {
  const hard = new Map<string, number>();
  for (const s of spots) {
    // Only dungeon floors block the way: on the open world maps a bot walks around the monsters.
    if (s.count < PASS_MIN_COUNT || /^\d/.test(s.map)) continue;
    hard.set(s.map, Math.max(hard.get(s.map) ?? 0, s.monster.level));
  }
  const adj = new Map<string, string[]>();
  for (const e of edges) {
    if (e.srcMap === e.dstMap) continue;
    const l = adj.get(e.srcMap);
    if (l) l.push(e.dstMap);
    else adj.set(e.srcMap, [e.dstMap]);
  }
  // Bottleneck shortest path: pass(dst) = min over routes of the max hard level of the maps crossed before dst.
  const pass = new Map<string, number>();
  const open: string[] = [];
  for (const t of towns) {
    pass.set(t, 0);
    open.push(t);
  }
  while (open.length > 0) {
    let bi = 0;
    for (let i = 1; i < open.length; i++) if (pass.get(open[i])! < pass.get(open[bi])!) bi = i;
    const cur = open.splice(bi, 1)[0];
    const via = Math.max(pass.get(cur)!, hard.get(cur) ?? 0);
    for (const next of adj.get(cur) ?? []) {
      const old = pass.get(next);
      if (old !== undefined && old <= via) continue;
      if (old === undefined) open.push(next);
      pass.set(next, via);
    }
  }
  return pass;
}
