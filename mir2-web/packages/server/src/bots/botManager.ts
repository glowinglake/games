// Not Delphi: keeps N AI warrior bots online. Bots are characters of the account BOT_ACCOUNT in the database (saved
// like players). A dead bot comes back like a player who logs in again: it leaves the world, is saved, and enters
// again (World.enter revives it in its home town). The wanted count is kept in the meta table.
import { MARKET_KIND_NAMES, marketGuidePrice, marketKind } from '@mir2/shared/game/marketPrices';
import { SHOUT_MIN_LEVEL } from '@mir2/shared/game/shop';
import { HAM_PEACE } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { loadCharacterState } from '../db/characterState';
import type { Database } from '../db/database';
import { rareKind, type RareKind } from '../data/dropBoost';
import { Monster } from '../game/monster';
import { DEFAULT_SAFE_ZONES } from '../game/pk';
import { Player } from '../game/player';
import type { World } from '../game/world';
import { BotBrain, botMarketGrade, spotKeyOf, STATIC_RACES, type BotBrainSnapshot, type BotMode } from './brain';
import type { Vars } from './chat/engine';
import type { ChatKind } from './chat/lines';
import { answerFor, whisperKind } from './chat/replies';
import { RecentLines, type ChatChannel, type ChatLine } from './chat/talker';
import { makeBotName } from './names';
import { GateGraph, PathCache, type RouteEdge } from './path';
import { CHAT_GAP_MS, personalityLabel } from './personality';
import { areaIn, labelAreas, reachableCells, type MapAreas } from './regions';
import { buildMapSectors, seedTownHighways, type MapSectors } from './sectors';
import { buildBase, stamp } from './pathGrid';
import { PathPool } from './pathPool';
import { collectNpcTeleports } from './teleports';
import { beginnerCaves, dungeonDepths, huntSpots, isOpenMap, passLevels, type HuntSpot } from './zones';

/** The account of the bots: '#' is not a valid account name, so nobody can log in to it. */
export const BOT_ACCOUNT = '#bots';
/** meta key of the wanted bot count. */
export const BOT_TARGET_KEY = 'bot_target';
/** Most bots the panel may ask for. */
export const MAX_BOTS = 20_000;
/** Bots that join or leave per second (200/s: 20 000 bots are online in 100 s; at most 5 per tick = 250/s). */
const JOINS_PER_SECOND = 200;
/** New bots start on a free cell this many cells around the start point (新手村). */
const START_SPREAD = 30;
/** A dead bot waits this long, then logs in again. */
export const BOT_REVIVE_MS = 10_000;
/** A bot thinks this often (plus up to 100 ms, so bots spread over ticks). */
const THINK_MS = 150;
/**
 * A bot whose last queued action (a walk step waits up to BOT_STEP_MS = 600 ms) still waits does not think again,
 * unless it was hit since, for up to this long: a walking bot thinks about once per step, not 4-5 times.
 */
const QUEUE_WAIT_MAX_MS = 1_000;
/**
 * Bot thinks may use this much of a tick (TICK_MS = 20 ms); the bots after that think next tick, from where this tick
 * stopped. An overload makes bots think later instead of making each tick longer (a 20 000-bot closed loop grew to
 * 300-1100 ms ticks, so monsters and players lagged too).
 */
export const BOT_THINK_BUDGET_MS = 8;
/** Lines all bots may say per second together (each bot also waits 20 s between lines). */
/** World-wide chat lines per second (user decision 2026-11-27: much more chatty; was 3). */
const CHAT_PER_SECOND = 40;
/** Not Delphi (chat/): a bot answers a heard line after 1..1+REPLY_DELAY_MS; at most MAX_PENDING answers wait. */
const REPLY_DELAY_MS = 3000;
const MAX_PENDING = 200;
/** Not Delphi (chat/): a human gets at most one whisper answer from the bots this often. */
const WHISPER_REPLY_MS = 4000;
/** The potion bots name in price answers (chat answerPotion). */
const PRICE_POTION = '金创药(中量)';
/**
 * A* cells all bots may search per tick (about 3-5 ms; a near search may overdraw it a little, then bots wait a tick).
 * A far search spreads over ticks (brain.ts FAR_SEARCH_CHUNK), so a tick never runs one search of 150 000 cells.
 */
const SEARCH_NODES_PER_TICK = 20_000;

const NO_GATES: ReadonlySet<number> = new Set();
/** Stats: the EXP per hour comes from world.killExp samples this far apart, over about this long. */
const EXP_SAMPLE_MS = 60_000;
/** Market 寄售: a bot lowers the price of a listing unsold for this long (wall clock) by MARKET_DROP. */
export const MARKET_REPRICE_MS = 6 * 3_600_000;
const MARKET_DROP = 0.9;
/** The highest asking price of a bot, x the guide price (brain.ts marketAsk asks 0.81-1.21). */
const MARKET_ASK_MAX = 1.25;
const EXP_WINDOW_MS = 10 * 60_000;
/** Stats: monster kills per map over about this long (from the same samples, to the minute). */
const KILL_WINDOW_MS = 5 * 60_000;
/** Stats: the rare item count walks every bag; it is counted again only this often. */
const RARE_COUNT_MS = 30_000;

/** One rare item's world count (BotStats.rare). */
export interface RareCount {
  name: string;
  kind: RareKind;
  total: number;
  worn: number;
  bag: number;
  storage: number;
  ground: number;
}

type KillSample = { exp: number; botExp: number; kills: number };

function copyKillExp(k: ReadonlyMap<string, KillSample>): Map<string, KillSample> {
  const out = new Map<string, KillSample>();
  for (const [m, v] of k) out.set(m, { exp: v.exp, botExp: v.botExp, kills: v.kills });
  return out;
}
/** The fixed-blocker cells of a map are built again after this long. */
const FIXED_MS = 60_000;

export interface BotManagerOptions {
  world: World;
  db: Database;
  /** MIR2_PLAYER_SPEED. */
  speed: number;
  /** The wanted count when the database has none (MIR2_BOTS). */
  defaultTarget: number;
  wallClock(): number;
  /** The clock for the think time limit (default performance.now; tests pass a fake). */
  clock?(): number;
  /** A* worker threads for far path searches (MIR2_PATH_WORKERS; 0 or absent = on the main thread). */
  pathWorkers?: number;
  log?(line: string): void;
}

interface BotEntry {
  brain: BotBrain;
  thinkAt: number;
  /** When it last thought (a queued action that still waits skips thinks until QUEUE_WAIT_MAX_MS after this). */
  thoughtAt: number;
  /** The last tick its queued action made it skip a think (that wait is planned, not lag). */
  waitedAt: number;
  deadAt: number;
  /** How long after deadAt it revives: BOT_REVIVE_MS, or monsterSiegeConfig botReviveMs when a siege monster killed it. */
  reviveMs: number;
  /** Login time, gold and level (gold and levels per hour in the stats). */
  since: number;
  gold0: number;
  level0: number;
  chatAt: number;
}

export interface BotStats {
  target: number;
  total: number;
  online: number;
  /** The largest think delay (ms past a bot's think time) in the last second: how late bots think under load. */
  thinkLagMs: number;
  dead: number;
  modes: Record<BotMode, number>;
  /** Level groups: '1-9', '10-19', ... */
  levels: { range: string; count: number }[];
  /** Maps with bots, most first (with per-floor farming/walking/returning/other breakdown). */
  maps: {
    map: string;
    title: string;
    count: number;
    avgLevel: number;
    mini: number;
    farm: number;
    walk: number;
    back: number;
    idle: number;
    /** Kill EXP per hour on this map over the last EXP_WINDOW_MS (all players; bots only). */
    expHr: number;
    botExpHr: number;
    /** Monsters killed by players (they got EXP) on this map in the last KILL_WINDOW_MS. */
    kills5m: number;
    /** Walkable cells reached from the map's gates and arrival cells. */
    cells: number;
    /** Bots and live monsters per 1 000 reachable cells. */
    botDensity: number;
    mons: number;
    monDensity: number;
    /** Mean and highest level of the live monsters (0 = none). */
    monLevel: number;
    monLevelMax: number;
  }[];
  /** World kill EXP per hour over the last EXP_WINDOW_MS (all players; bots only). */
  expHr: number;
  botExpHr: number;
  /** World monster kills in the last KILL_WINDOW_MS. */
  kills5m: number;
  /** Rare items in the world (dropBoost.rareKind) by name: online players' worn slots, bags and storage, and the ground. */
  rare: RareCount[];
  /** Levels bots bought with gold since the server start (brain.ts buyGoldLevel), and the gold paid. */
  goldLevels: { count: number; gold: number };
  /** Market 寄售 (game/market.ts): listings per group (index = MARKET_KIND_NAMES, 0 = all), bot listings, sales. */
  market: {
    listings: number[];
    botListings: number;
    sales1h: number;
    gold1h: number;
    recent: { at: number; name: string; price: number; seller: string; buyer: string; sellerBot: boolean; buyerBot: boolean }[];
  };
  /** The highest bots. */
  /** Bots per job (0 warrior, 1 wizard, 2 taoist) and per personality label. */
  jobs: number[];
  personalities: { label: string; count: number }[];
  top: { name: string; level: number; map: string; title: string; mode: BotMode; gold: number; job: number; personality: string; guild: string }[];
  /** Guilds with members, most first (bot and human members; `bots` = online bot members). */
  guilds: { name: string; chief: string; members: number; bots: number; wars: string[] }[];
  /** 沙巴克: owner guild, the war now, and the sign-ups. */
  castle: { owner: string; underWar: boolean; fighting: string[]; signups: { guild: string; date: string }[] };
  /** Mean and percentiles over the online bots; the per-hour ones count bots online at least RATE_MIN_MS. */
  agg: { level: Summary; gold: Summary; goldPerHour: Summary; levelsPerHour: Summary };
  /** The same means per job (0 warrior, 1 wizard, 2 taoist). */
  byJob: { job: number; count: number; level: number; gold: number; goldPerHour: number }[];
}

/** Mean and percentiles of a list of numbers. */
export interface Summary {
  n: number;
  mean: number;
  p10: number;
  p50: number;
  p90: number;
  max: number;
}

/** A bot counts in the per-hour stats after this long online (a short time gives wild rates). */
export const RATE_MIN_MS = 5 * 60_000;

export function summarize(values: readonly number[]): Summary {
  if (values.length === 0) return { n: 0, mean: 0, p10: 0, p50: 0, p90: 0, max: 0 };
  const v = [...values].sort((a, b) => a - b);
  const at = (q: number): number => v[Math.min(v.length - 1, Math.floor(q * v.length))];
  const r = (x: number): number => Math.round(x * 10) / 10;
  return { n: v.length, mean: r(v.reduce((a, b) => a + b, 0) / v.length), p10: r(at(0.1)), p50: r(at(0.5)), p90: r(at(0.9)), max: r(v[v.length - 1]) };
}

/** The first n of `list` in `cmp` order, without sorting all of it (a panel poll sorted 20 000 bots every 2 s). */
function highest<T>(list: readonly T[], n: number, cmp: (a: T, b: T) => number): T[] {
  const out: T[] = [];
  for (const x of list) {
    if (out.length === n && cmp(x, out[n - 1]) >= 0) continue;
    let i = out.length;
    while (i > 0 && cmp(x, out[i - 1]) < 0) i--;
    out.splice(i, 0, x);
    if (out.length > n) out.pop();
  }
  return out;
}

export class BotManager {
  private readonly online = new Map<string, BotEntry>();
  /** Dense list for zero-allocation round-robin bot ticks (prevents head-of-line A* starvation). */
  private readonly onlineList: [string, BotEntry][] = [];
  private readonly onlineIndex = new Map<string, number>();
  private tickCursor = 0;
  /** The largest think lag (now - thinkAt) in the current second and in the last full second (stats thinkLagMs). */
  private lagNow = 0;
  private lagLast = 0;
  private lagAt = 0;
  /** Bot names in the database that are not online. */
  private readonly offline: string[] = [];
  private total: number;
  private target: number;
  private readonly spots: HuntSpot[];
  private readonly spotsByMap = new Map<string, HuntSpot[]>();
  private readonly spotByKey = new Map<string, HuntSpot>();
  private readonly caves: ReadonlySet<string>;
  private readonly reach = new Map<string, ReadonlyMap<string, number>>();
  private joinTick = 0;
  private chatTokens = CHAT_PER_SECOND;
  private chatTick = 0;
  private readonly paths = new PathCache(6);
  private readonly budget = { nodes: SEARCH_NODES_PER_TICK };
  private readonly gates = new Map<string, Set<number>>();
  private readonly gatePts = new Map<string, { x: number; y: number }[]>();
  private readonly teleports: RouteEdge[];
  private readonly graph: GateGraph;
  /** Reachable cells per map (stats density), counted once. */
  private readonly cellsByMap = new Map<string, number>();
  /** world.killExp copies every EXP_SAMPLE_MS, the oldest first, for the EXP per hour (stats). */
  private rareCache: { at: number; rows: RareCount[] } | null = null;
  private readonly goldLevels = { count: 0, gold: 0 };
  private readonly expSamples: { at: number; maps: Map<string, KillSample> }[] = [];
  private readonly mapDepth: Map<string, number>;
  /** The hardest common monster level on the way from a town to each map (zones.ts passLevels). */
  private readonly passLevel: Map<string, number>;
  private readonly sectors = new Map<string, MapSectors>();
  private readonly areas = new Map<string, MapAreas>();
  private readonly townHighwaysSeeded = new Set<string>();
  private readonly spotLoad = new Map<HuntSpot, number>();
  private readonly sectorLoad = new Map<string, number>();
  private readonly dropCache = new Map<string, number>();
  private readonly fixed = new Map<string, { at: number; cells: Set<number> }>();

  constructor(private readonly o: BotManagerOptions) {
    this.pool = (o.pathWorkers ?? 0) > 0 ? new PathPool(o.pathWorkers!) : null;
    o.db.ensureAccount(BOT_ACCOUNT, o.wallClock());
    const names = o.db.listCharacters(BOT_ACCOUNT).map((c) => c.name);
    this.offline.push(...names);
    this.total = names.length;
    this.target = Math.max(0, Math.min(MAX_BOTS, o.db.getMeta(BOT_TARGET_KEY) ?? o.defaultTarget));
    const w = o.world;
    for (const g of w.data.mapInfo.gates.values()) {
      const set = this.gates.get(g.srcMap) ?? new Set<number>();
      set.add(g.sy * 65536 + g.sx);
      this.gates.set(g.srcMap, set);
      const srcPts = this.gatePts.get(g.srcMap) ?? [];
      srcPts.push({ x: g.sx, y: g.sy });
      this.gatePts.set(g.srcMap, srcPts);
      const dstPts = this.gatePts.get(g.dstMap) ?? [];
      dstPts.push({ x: g.dx, y: g.dy });
      this.gatePts.set(g.dstMap, dstPts);
    }
    this.teleports = collectNpcTeleports(w.data).filter((e) => w.canEnterMap(e.dstMap) && w.tryEnvir(e.dstMap) !== undefined);
    for (const e of this.teleports) {
      // Seed sector BFS from teleport arrival cells too so bots teleporting into a dungeon floor hit PathCache immediately.
      const dstPts = this.gatePts.get(e.dstMap) ?? [];
      dstPts.push({ x: e.dx, y: e.dy });
      this.gatePts.set(e.dstMap, dstPts);
    }
    this.graph = new GateGraph([...w.data.mapInfo.gates.values(), ...this.teleports], this.areaAt);
    this.mapDepth = dungeonDepths(w.data.mapInfo.gates.values(), this.teleports);
    this.spots = huntSpots(w.data.monGen, w.data.monsters, (m) => w.canEnterMap(m) && w.tryEnvir(m) !== undefined);
    for (const s of this.spots) {
      const list = this.spotsByMap.get(s.map);
      if (list) list.push(s);
      else this.spotsByMap.set(s.map, [s]);
      this.spotByKey.set(spotKeyOf(s), s);
    }
    this.passLevel = passLevels([...w.data.mapInfo.gates.values(), ...this.teleports], this.spots);
    this.caves = beginnerCaves(this.spots);
    o.log?.(`bots: ${this.total} in the database, ${this.target} wanted online, ${this.spots.length} hunting spots, ${this.teleports.length} NPC teleports`);
    w.monsterSiege.onStart.push((now) => this.draftDefenders(now));
    // Not Delphi (chat/): map titles for chat questions and answers, and the listeners for kills and heard lines.
    for (const m of this.spotsByMap.keys()) {
      const title = w.data.mapInfo.maps.get(m)?.title;
      if (!title || this.titleMap.has(title)) continue;
      this.titleMap.set(title, m);
      if (!isOpenMap(m) && !/^D716\d\d$|^D50[6]\d$/.test(m)) this.askTitles.push(title);
    }
    this.titlesByLength = [...this.titleMap.keys()].sort((a, b) => b.length - a.length);
    w.killListeners.push((victim, killer, now) => {
      if (victim instanceof Monster && killer instanceof Player && killer.bot) this.online.get(killer.name)?.brain.onKill(victim, now);
    });
    w.chatListeners.push((p, text, channel, to) => this.heard(p, text, channel, to));
  }

  /** Not Delphi (chat/): map titles of the hunting maps (title -> map), longest first for matching, and ask titles. */
  private readonly titleMap = new Map<string, string>();
  private titlesByLength: string[] = [];
  private readonly askTitles: string[] = [];
  /** Lines said lately per place (a map, a guild, a whisper pair), shared by all bots. */
  private readonly recentLines = new RecentLines();
  /** The bot line being sent now (its kind reaches the listeners), and the answers waiting for their time. */
  private speaking: { p: Player; line: ChatLine } | null = null;
  private readonly pending: { at: number; name: string; kind: ChatKind; vars: Vars; channel: ChatChannel; to: string | null }[] = [];
  private readonly whisperAt = new Map<string, number>();
  /** Random numbers for chat only, so chat never changes the game's random sequence. */
  private readonly chatRng = createRng(0x5eed);

  /**
   * Not Delphi (chat/): a say, shout or whisper was heard. Nearby bots may answer (chat/replies.ts): a question,
   * a level-up, a drop, a greeting; a human's whisper to a bot gets a whisper back.
   */
  private heard(sp: Player, text: string, channel: 'say' | 'shout' | 'whisper', to: Player | null): void {
    const w = this.o.world;
    const now = w.lastTickTime;
    if (channel === 'whisper') {
      if (sp.bot || !to?.bot || !this.online.has(to.name)) return;
      if ((this.whisperAt.get(sp.name) ?? 0) > now) return;
      this.whisperAt.set(sp.name, now + WHISPER_REPLY_MS);
      this.schedule(to.name, whisperKind(text), { speaker: sp.name }, 'whisper', sp.name, now);
      return;
    }
    const line = this.speaking?.p === sp ? this.speaking.line : null;
    const ans = answerFor({ text, human: !sp.bot, kind: line?.kind, vars: line?.vars }, (t) => this.titlesByLength.find((x) => t.includes(x)));
    if (!ans) return;
    const range = channel === 'shout' ? 20 : 8;
    let n = 0;
    for (const o of sp.envir.objectsInRange(sp.x, sp.y, range)) {
      if (n >= ans.max) break;
      if (!(o instanceof Player) || !o.bot || o === sp || o.death || !this.online.has(o.name)) continue;
      if (this.chatRng.random(100) >= ans.chance) continue;
      n++;
      const vars: Record<string, string | number | undefined> = { ...ans.vars, speaker: sp.name };
      if (ans.kind === 'answerRoute') vars.route = this.routeText(sp.envir.name, this.titleMap.get(String(ans.vars.askMap)));
      if (ans.kind === 'answerPotion') {
        const pot = w.data.stdItems.get(PRICE_POTION);
        vars.potion = pot?.name;
        vars.price = pot?.price;
      }
      this.schedule(o.name, ans.kind === 'answerRoute' && vars.route === undefined ? 'answerRouteUnknown' : ans.kind, vars, 'say', null, now);
    }
  }

  /** Not Delphi (chat/): the way from `from` to `to` as map titles (A→B→C, the middle cut when long). */
  private routeText(from: string, to: string | undefined): string | undefined {
    if (!to) return undefined;
    const r = this.graph.route(from, to);
    if (!r || r.length === 0) return undefined;
    const maps = this.o.world.data.mapInfo.maps;
    const t = (m: string): string => maps.get(m)?.title ?? m;
    const names = [t(from), ...r.map((e) => t(e.dstMap))];
    return (names.length > 4 ? [...names.slice(0, 2), '…', ...names.slice(-2)] : names).join('→');
  }

  /** Queues a bot's answer for 1..4 s from now. */
  private schedule(name: string, kind: ChatKind, vars: Vars, channel: ChatChannel, to: string | null, now: number): void {
    if (this.pending.length >= MAX_PENDING) return;
    this.pending.push({ at: now + 1000 + this.chatRng.random(REPLY_DELAY_MS), name, kind, vars, channel, to });
  }

  /** Says the answers whose time has come. */
  private sayPending(now: number): void {
    for (let i = 0; i < this.pending.length;) {
      const r = this.pending[i];
      if (r.at > now) {
        i++;
        continue;
      }
      this.pending[i] = this.pending[this.pending.length - 1];
      this.pending.pop();
      const b = this.online.get(r.name)?.brain;
      if (b && !b.p.death) b.say(r.kind, now, r.vars, r.channel, r.to, true);
    }
  }

  /**
   * Not Delphi (怪物攻城): when a player starts the siege, each online bot in a town or a field (map depth 0) that is
   * hunting, travelling, shopping or resting goes back to defend a town with the chance botDraftRatio: the town on its
   * own map, else one by the towns' share. Returns how many went.
   */
  draftDefenders(now: number): number {
    const w = this.o.world;
    const cfg = w.monsterSiege.cfg;
    const share = cfg.towns.reduce((a, t) => a + t.share, 0);
    let n = 0;
    for (const e of this.online.values()) {
      const b = e.brain;
      const p = b.p;
      if (p.death || p.ghost || p.level < cfg.botDraftMinLevel || cfg.towns.length === 0) continue;
      if (b.mode !== 'hunt' && b.mode !== 'travel' && b.mode !== 'town' && b.mode !== 'shop' && b.mode !== 'idle') continue;
      if ((this.mapDepth.get(p.envir.name) ?? 0) !== 0) continue;
      if (w.rng.next() >= cfg.botDraftRatio) continue;
      let town = cfg.towns.find((t) => t.map === p.envir.name);
      if (!town) {
        let roll = w.rng.next() * share;
        town = cfg.towns[cfg.towns.length - 1];
        for (const t of cfg.towns) {
          roll -= t.share;
          if (roll < 0) {
            town = t;
            break;
          }
        }
      }
      b.draftDefend(town.key, now);
      n++;
    }
    this.o.log?.(`[怪物攻城] ${n} bots go back to defend the towns`);
    return n;
  }

  get wanted(): number {
    return this.target;
  }

  setTarget(n: number): number {
    this.target = Math.max(0, Math.min(MAX_BOTS, Math.floor(n)));
    this.o.db.setMeta(BOT_TARGET_KEY, this.target);
    return this.target;
  }

  private reachableFrom = (map: string): ReadonlyMap<string, number> => {
    const cached = this.reach.get(map);
    if (cached) return cached;
    const w = this.o.world;
    const bySrc = new Map<string, string[]>();
    for (const g of w.data.mapInfo.gates.values()) {
      if (!w.canEnterMap(g.dstMap)) continue;
      const l = bySrc.get(g.srcMap) ?? [];
      l.push(g.dstMap);
      bySrc.set(g.srcMap, l);
    }
    for (const e of this.teleports) {
      if (!w.canEnterMap(e.dstMap)) continue;
      const l = bySrc.get(e.srcMap) ?? [];
      l.push(e.dstMap);
      bySrc.set(e.srcMap, l);
    }
    const hops = new Map([[map, 0]]);
    const queue = [map];
    while (queue.length > 0) {
      const m = queue.shift()!;
      for (const d of bySrc.get(m) ?? []) {
        if (hops.has(d)) continue;
        hops.set(d, hops.get(m)! + 1);
        queue.push(d);
      }
    }
    this.reach.set(map, hops);
    return hops;
  };

  /** The A* worker pool (null = far searches on the main thread). */
  private readonly pool: PathPool | null;
  /** Per map: the static walk bits, and the pool grid stamped with the fixed-cell set it was built from. */
  private readonly grids = new Map<string, { base: Uint8Array; fixed: ReadonlySet<number> | null; gridId: number }>();

  /** The pool grid of a map, stamped again when the fixed cells are rebuilt (every FIXED_MS; doors change then too). */
  private pathGrid = (map: string): number | null => {
    if (!this.pool) return null;
    const env = this.o.world.tryEnvir(map);
    if (!env) return null;
    let g = this.grids.get(map);
    if (!g) {
      g = { base: buildBase(env), fixed: null, gridId: 0 };
      this.grids.set(map, g);
    }
    const fixed = this.fixedCells(map);
    if (g.fixed !== fixed) {
      const sab = stamp(g.base, env.width, this.gates.get(map) ?? NO_GATES, fixed, env.dynamicBlockedKeys());
      if (g.gridId > 0) this.pool.dropGrid(g.gridId);
      g.gridId = this.pool.addGrid(sab, env.width, env.height);
      g.fixed = fixed;
    }
    return g.gridId;
  };

  /** NPCs, guards and castle parts of a map (they do not move); built again every FIXED_MS. */
  private fixedCells = (map: string): ReadonlySet<number> => {
    const now = this.o.world.lastTickTime;
    const c = this.fixed.get(map);
    if (c && now - c.at < FIXED_MS) return c.cells;
    const env = this.o.world.tryEnvir(map);
    const cells = new Set<number>();
    if (env) {
      for (const o of env.objectsInRange(env.width >> 1, env.height >> 1, Math.max(env.width, env.height))) {
        if (o.death) continue;
        if (o.isNpc || (o instanceof Monster && STATIC_RACES.has(o.def.race))) cells.add(o.y * 65536 + o.x);
      }
    }
    this.fixed.set(map, { at: now, cells });
    return cells;
  };

  /**
   * Not Delphi (chat/): a bot line on a channel, within the shared chat tokens and the bot's own gap (an answer
   * skips the gap). The line is written only when it may be said, for its place (a map, a guild, a whisper pair).
   */
  private chat = (p: Player, now: number, channel: ChatChannel, make: (place: string) => ChatLine | null, to: string | null = null,
    reply = false): string | null => {
    const e = this.online.get(p.name);
    if (!e || this.chatTokens < 1 || (!reply && now < e.chatAt)) return null;
    const w = this.o.world;
    const guild = channel === 'guild' ? w.guildMgr.guildOfPlayer(p.name)?.guild.name : undefined;
    if (channel === 'guild' && !guild) return null;
    const ch: ChatChannel = channel === 'shout' && p.level < SHOUT_MIN_LEVEL ? 'say' : channel;
    const place = ch === 'guild' ? `g:${guild}` : ch === 'whisper' ? `w:${p.name}:${to}` : p.envir.name;
    const line = make(place);
    if (!line) return null;
    this.chatTokens -= 1;
    e.chatAt = now + CHAT_GAP_MS[e.brain.pers.talk];
    e.brain.talker.said(line.text, place, now);
    this.speaking = { p, line };
    try {
      if (ch === 'guild') w.guildMgr.chat(p, line.text);
      else if (ch === 'shout') w.say(p, `!${line.text}`, now);
      else if (ch === 'whisper') w.say(p, `/${to} ${line.text}`, now);
      else w.say(p, line.text, now);
    } finally {
      this.speaking = null;
    }
    return line.text;
  };

  /** Stats: the rare items of the online players (worn, bag, storage) and on the ground, by name; cached RARE_COUNT_MS. */
  private rareCounts(now: number): RareCount[] {
    if (this.rareCache && now - this.rareCache.at < RARE_COUNT_MS && now >= this.rareCache.at) return this.rareCache.rows;
    const w = this.o.world;
    const byIndex = w.data.stdByIndex;
    const rows = new Map<string, RareCount>();
    const add = (index: number, where: 'worn' | 'bag' | 'storage' | 'ground'): void => {
      const std = byIndex.get(index);
      const kind = rareKind(std);
      if (!std || !kind) return;
      let r = rows.get(std.name);
      if (!r) rows.set(std.name, (r = { name: std.name, kind, total: 0, worn: 0, bag: 0, storage: 0, ground: 0 }));
      r.total++;
      r[where]++;
    };
    for (const p of w.players) {
      for (const u of p.useItems) if (u) add(u.index, 'worn');
      for (const u of p.bag) add(u.index, 'bag');
      for (const u of p.storage) add(u.index, 'storage');
    }
    for (const env of w.loadedEnvirs()) for (const it of env.allItems()) if (it.item) add(it.item.index, 'ground');
    const order: Record<RareKind, number> = { top: 0, weapon: 1, gear40: 2, jewelry: 3 };
    const out = [...rows.values()].sort((a, b) => order[a.kind] - order[b.kind] || b.total - a.total || a.name.localeCompare(b.name));
    this.rareCache = { at: now, rows: out };
    return out;
  }

  /** Stats: the reachable cells of a map from its gates, arrival cells and NPC teleporters (regions.ts), counted once. */
  private cellsOf(map: string): number {
    let n = this.cellsByMap.get(map);
    if (n === undefined) {
      const env = this.o.world.tryEnvir(map);
      const pts = [...(this.gatePts.get(map) ?? []), ...this.teleports.filter((e) => e.srcMap === map).map((e) => ({ x: e.sx, y: e.sy }))];
      n = env ? reachableCells(env, pts, this.gates.get(map) ?? NO_GATES) : 0;
      this.cellsByMap.set(map, n);
    }
    return n;
  }

  /** Not Delphi (regions.ts): the walk area of a cell, labeled lazily once per map from its gate cells (-1 = unknown). */
  private areaAt = (map: string, x: number, y: number): number => {
    let a = this.areas.get(map);
    if (a === undefined) {
      const env = this.o.world.tryEnvir(map);
      // Seeds: gate cells, arrival cells and the NPC teleporters of the map.
      const pts = [...(this.gatePts.get(map) ?? []), ...this.teleports.filter((e) => e.srcMap === map).map((e) => ({ x: e.sx, y: e.sy }))];
      a = env ? labelAreas(env, pts, this.gates.get(map) ?? NO_GATES) : null;
      this.areas.set(map, a);
    }
    if (a === null) return -1;
    const env = this.o.world.tryEnvir(map)!;
    return areaIn(a, env.width, env.height, x, y);
  };

  /** Floor sectors of a map, built lazily once via BFS from its gate entries/exits. */
  private mapSectors = (map: string): MapSectors | null => {
    const cached = this.sectors.get(map);
    if (cached) return cached;
    const env = this.o.world.tryEnvir(map);
    if (!env) return null;
    const fixed = this.fixedCells(map);
    const grid = {
      width: env.width,
      height: env.height,
      isWalkable: (x: number, y: number) => env.isWalkable(x, y) && !fixed.has(y * 65536 + x),
    };
    const ms = buildMapSectors(map, grid, this.gatePts.get(map) ?? [], this.gates.get(map) ?? NO_GATES, [], undefined, this.paths);
    this.sectors.set(map, ms);
    return ms;
  };

  /** Lazily pre-seeds PathCache highways from town safe zones/teleport landings to outgoing gates on open-world maps. */
  private seedOpenMap = (map: string): void => {
    if (this.townHighwaysSeeded.has(map)) return;
    this.townHighwaysSeeded.add(map);
    const env = this.o.world.tryEnvir(map);
    if (!env) return;
    const starts: { x: number; y: number }[] = [];
    for (const z of DEFAULT_SAFE_ZONES) if (z.map === map) starts.push({ x: z.x, y: z.y });
    for (const t of this.teleports) if (t.dstMap === map) starts.push({ x: t.dx, y: t.dy });
    if (starts.length === 0) return;
    const targets: { x: number; y: number }[] = [];
    for (const g of this.o.world.data.mapInfo.gates.values()) {
      if (g.srcMap === map && g.dstMap !== map && this.o.world.canEnterMap(g.dstMap)) targets.push({ x: g.sx, y: g.sy });
    }
    if (targets.length === 0) return;
    const fixed = this.fixedCells(map);
    const grid = {
      width: env.width,
      height: env.height,
      isWalkable: (x: number, y: number) => env.isWalkable(x, y) && !fixed.has(y * 65536 + x),
    };
    seedTownHighways(map, grid, starts, targets, this.gates.get(map) ?? NO_GATES, this.paths);
  };

  private env() {
    return {
      world: this.o.world, spots: this.spots, spotsOn: (m: string) => this.spotsByMap.get(m) ?? [], caves: this.caves, chat: this.chat, speed: this.o.speed, reachableFrom: this.reachableFrom,
      paths: this.paths, budget: this.budget, gateCells: (m: string) => this.gates.get(m) ?? NO_GATES,
      gateGraph: this.graph,
      mapDepth: (m: string) => this.mapDepth.get(m) ?? 0,
      passLevel: (m: string) => this.passLevel.get(m) ?? 0,
      spotLoad: this.spotLoad,
      sectorLoad: this.sectorLoad,
      mapSectors: this.mapSectors,
      seedOpenMap: this.seedOpenMap,
      clock: this.o.wallClock,
      askMapTitle: (pick: (n: number) => number) => (this.askTitles.length > 0 ? this.askTitles[pick(this.askTitles.length)] : undefined),
      recentLines: this.recentLines,
      chatRandom: (n: number) => this.chatRng.random(n),
      fixedCells: this.fixedCells,
      pathPool: this.pool,
      pathGrid: this.pathGrid,
      dropCache: this.dropCache,
      brainOf: (p: Player) => (p.bot ? (this.online.get(p.name)?.brain ?? null) : null),
      onGoldLevel: (_p: Player, price: number) => {
        this.goldLevels.count++;
        this.goldLevels.gold += price;
      },
    };
  }

  /** A bot enters the world from its database row. */
  private enter(name: string, now: number): BotEntry | null {
    const row = this.o.db.getCharacter(BOT_ACCOUNT, name);
    if (!row) return null;
    const { state, pos } = loadCharacterState(this.o.db, row);
    if (pos.map === '') {
      // A new bot: a free cell in 新手村 (up to START_SPREAD cells from the start point), so 1000 bots do not stand
      // on the few start cells of a new player and block each other.
      const home = this.o.world.homePoint;
      const env = this.o.world.envir(home.map);
      for (let i = 0; i < 30; i++) {
        const x = home.x - START_SPREAD + this.o.world.rng.random(2 * START_SPREAD + 1);
        const y = home.y - START_SPREAD + this.o.world.rng.random(2 * START_SPREAD + 1);
        if (env.canWalk(x, y) && !(this.gates.get(home.map)?.has(y * 65536 + x))) {
          Object.assign(pos, { map: home.map, x, y });
          break;
        }
      }
    }
    const p = this.o.world.enter(state, pos, () => {}, now, true);
    p.attackMode = HAM_PEACE;
    const brain = new BotBrain(p, this.env());
    brain.wearBest();
    const savedState = this.o.db.getBotState(name);
    if (savedState && !p.death) {
      try {
        brain.restore(JSON.parse(savedState) as BotBrainSnapshot, this.spotByKey, now);
      } catch {
        // Ignore malformed legacy state; bot starts fresh.
      }
    }
    brain.nextIdleChat = now + this.o.world.rng.random(300_000);
    const e: BotEntry = { brain, thinkAt: now + this.o.world.rng.random(THINK_MS), thoughtAt: now, waitedAt: 0, deadAt: 0, reviveMs: BOT_REVIVE_MS, since: now, gold0: p.gold, level0: p.level, chatAt: now + this.o.world.rng.random(CHAT_GAP_MS[brain.pers.talk]) };
    this.online.set(p.name, e);
    this.onlineIndex.set(p.name, this.onlineList.length);
    this.onlineList.push([p.name, e]);
    return e;
  }

  /** A new level-1 warrior, wizard or taoist at the 新手村 start (the starter items, like a new player). */
  private create(now: number): string | null {
    const w = this.o.world;
    const db = this.o.db;
    const name = makeBotName(w.rng, (n) => db.characterExists(n));
    if (!name) return null;
    const sex = w.rng.random(2);
    db.createCharacter({ name, account: BOT_ACCOUNT, job: w.rng.random(3), sex, hair: sex === 0 ? 2 : 1 }, this.o.wallClock(), w.starterItems(sex));
    this.total++;
    void now;
    return name;
  }

  private leave(name: string, clearState = false): void {
    const e = this.online.get(name);
    if (!e) return;
    this.online.delete(name);
    const idx = this.onlineIndex.get(name);
    if (idx !== undefined) {
      const last = this.onlineList.pop()!;
      if (idx < this.onlineList.length) {
        this.onlineList[idx] = last;
        this.onlineIndex.set(last[0], idx);
      }
      this.onlineIndex.delete(name);
    }
    const snap = !clearState && !e.brain.p.death ? e.brain.snapshot() : null;
    e.brain.setSpot(null);
    e.brain.setSector(null);
    try {
      this.o.db.saveCharacter(name, this.o.world.leave(e.brain.p));
      if (snap) this.o.db.setBotState(name, JSON.stringify(snap));
      else this.o.db.deleteBotState(name);
    } catch (err) {
      this.o.log?.(`bot save ${name}: ${(err as Error).message}`);
    }
  }

  private marketStats(): BotStats['market'] {
    const w = this.o.world;
    const listings = new Array<number>(MARKET_KIND_NAMES.length).fill(0);
    let botListings = 0;
    for (const l of w.market.all()) {
      listings[0]++;
      const std = w.data.stdByIndex.get(l.item.index);
      const k = std ? marketKind(std) : 0;
      if (k > 0) listings[k]++;
      if (this.online.has(l.seller)) botListings++;
    }
    const since = w.market.now() - 3_600_000;
    const hour = w.market.sales.filter((x) => x.at >= since);
    return {
      listings, botListings, sales1h: hour.length, gold1h: hour.reduce((n, x) => n + x.price, 0),
      recent: w.market.sales.slice(-20).reverse(),
    };
  }

  /**
   * Once a minute, for the listings of online bots: a listing that is not high grade (brain.ts botMarketGrade; listed
   * under an older rule) goes back to the bag, to be sold to a shop; a price above guide x MARKET_ASK_MAX (listed at an
   * older guide price) comes down to it; an unsold one drops 10% after MARKET_REPRICE_MS, never below 2 x the shop price.
   */
  private repriceMarket(): void {
    const w = this.o.world;
    const wall = w.market.now();
    const back: { mi: number; brain: BotBrain }[] = [];
    const due: { mi: number; price: number }[] = [];
    for (const l of w.market.all()) {
      const e = this.online.get(l.seller);
      const std = w.data.stdByIndex.get(l.item.index);
      if (!e || !std) continue;
      if (!botMarketGrade(std)) {
        back.push({ mi: l.item.makeIndex, brain: e.brain });
        continue;
      }
      const cap = Math.round((marketGuidePrice(std) * MARKET_ASK_MAX) / 1000) * 1000;
      if (l.price > cap) {
        due.push({ mi: l.item.makeIndex, price: Math.max(std.price * 2, cap) });
        continue;
      }
      if (wall - l.pricedAt < MARKET_REPRICE_MS) continue;
      const price = Math.max(std.price * 2, Math.round((l.price * MARKET_DROP) / 1000) * 1000);
      if (price < l.price) due.push({ mi: l.item.makeIndex, price });
    }
    for (const d of due) w.market.setPrice(d.mi, d.price);
    for (const b of back) w.market.takeBack(b.brain.p, b.mi);
  }

  /** Runs before World.tick: joins and leaves, revives, and lets each bot think. */
  tick(now: number): void {
    const last = this.expSamples.at(-1);
    if (!last || now - last.at >= EXP_SAMPLE_MS) {
      this.expSamples.push({ at: now, maps: copyKillExp(this.o.world.killExp) });
      while (this.expSamples.length > 1 && now - this.expSamples[1].at >= EXP_WINDOW_MS) this.expSamples.shift();
      this.repriceMarket();
    }
    this.budget.nodes = Math.min(SEARCH_NODES_PER_TICK, this.budget.nodes + SEARCH_NODES_PER_TICK);
    if (now - this.chatTick >= 1000) {
      this.chatTick = now;
      this.chatTokens = Math.min(CHAT_PER_SECOND, this.chatTokens + CHAT_PER_SECOND);
    }
    if (this.pending.length > 0) this.sayPending(now);
    const stepMs = 1000 / JOINS_PER_SECOND;
    if (this.joinTick === 0) this.joinTick = now - stepMs;
    for (let ops = 0; ops < 5 && now - this.joinTick >= stepMs; ops++) {
      this.joinTick += stepMs;
      if (this.online.size < this.target) {
        const name = this.offline.pop() ?? this.create(now);
        if (name) this.enter(name, now);
        else break;
      } else if (this.online.size > this.target) {
        const last = [...this.online.keys()].pop()!;
        this.leave(last);
        this.offline.push(last);
      } else {
        this.joinTick = now;
        break;
      }
    }
    // Round-robin iteration starting from where A* budget last ran dry, so no bot starves at the tail.
    const count = this.onlineList.length;
    if (count === 0) return;
    const start = this.tickCursor % count;
    let nextCursor = (start + 1) % count;
    let starvedAt = -1;
    let stopAt = -1;
    let thinks = 0;
    const clock = this.o.clock ?? (() => performance.now());
    const t0 = clock();
    if (now - this.lagAt >= 1000) {
      this.lagAt = now;
      this.lagLast = this.lagNow;
      this.lagNow = 0;
    }
    // Snapshot revives so swap-remove in leave() never skips entries mid-loop.
    let revives: string[] | null = null;
    for (let step = 0; step < count; step++) {
      const i = (start + step) % count;
      const [name, e] = this.onlineList[i];
      const p = e.brain.p;
      if (p.death) {
        if (e.deadAt === 0) {
          e.deadAt = now;
          // 怪物攻城 (user request 2026-12-01): a bot killed by a siege monster waits longer before it revives.
          const killer = p.lastHiter;
          e.reviveMs = killer instanceof Monster && killer.isSiegeMonster
            ? this.o.world.monsterSiege.cfg.botReviveMs : BOT_REVIVE_MS;
          e.brain.think(now);
        } else if (now - e.deadAt >= e.reviveMs) {
          (revives ??= []).push(name);
        }
        continue;
      }
      if (now < e.thinkAt) continue;
      if (p.queue.length > 0 && now - e.thoughtAt < QUEUE_WAIT_MAX_MS && p.struckTick <= e.thoughtAt) {
        e.waitedAt = now;
        continue;
      }
      if (thinks > 0 && (thinks & 15) === 0 && clock() - t0 > BOT_THINK_BUDGET_MS) {
        stopAt = i; // this bot and the rest think next tick
        break;
      }
      thinks++;
      const lag = now - Math.max(e.thinkAt, e.waitedAt);
      if (lag > this.lagNow) this.lagNow = lag;
      e.thoughtAt = now;
      e.thinkAt = now + THINK_MS + this.o.world.rng.random(100);
      const hadBudget = this.budget.nodes > 0;
      try {
        e.brain.think(now);
      } catch (err) {
        this.o.log?.(`bot ${name}: ${(err as Error).stack ?? String(err)}`);
      }
      if (hadBudget && this.budget.nodes <= 0 && starvedAt < 0) {
        starvedAt = (i + 1) % count;
      }
    }
    this.tickCursor = stopAt >= 0 ? stopAt : starvedAt >= 0 ? starvedAt : nextCursor;
    if (revives) {
      for (const name of revives) {
        const siegeDeath = this.online.get(name)?.reviveMs !== BOT_REVIVE_MS;
        this.leave(name, true);
        const again = this.enter(name, now);
        if (again) {
          again.brain.mode = 'hunt';
          if (siegeDeath && again.brain.pick100() < 50) again.brain.say('siegeRevive', now, {}, 'say', null, true);
        }
      }
    }
  }

  /**
   * Not Delphi: writes an online bot's AI state (mode, spot, sector) now. Called with each periodic character save, so
   * the saved state always matches the saved position, also when the server stops without the shutdown save (a
   * kill, a crash, or npm run launch + Ctrl-C). A dead bot keeps its row: the revive clears it.
   */
  saveState(name: string): void {
    const e = this.online.get(name);
    if (!e || e.brain.p.death) return;
    this.o.db.setBotState(name, JSON.stringify(e.brain.snapshot()));
  }

  /** Saves every bot (including AI mode/spot/sector state) in one SQLite transaction and takes it out of the world. */
  shutdown(): void {
    this.o.db.transaction(() => {
      for (const name of [...this.online.keys()]) this.leave(name);
    });
  }

  /** Stops the A* workers (after shutdown; they are unref()'d, so the process may also just exit). */
  stopPathWorkers(): Promise<void> {
    return this.pool?.close() ?? Promise.resolve();
  }

  /** Far path jobs in the A* workers that have no answer yet (stats, tests). */
  get pathJobsInFlight(): number {
    return this.pool?.inFlight ?? 0;
  }

  /** The brain of an online bot (null = not a bot or not online). */
  brainOf(p: Player): BotBrain | null {
    return p.bot ? (this.online.get(p.name)?.brain ?? null) : null;
  }

  stats(): BotStats {
    const w = this.o.world;
    const modes: Record<BotMode, number> = { hunt: 0, travel: 0, town: 0, shop: 0, guild: 0, siege: 0, idle: 0, dead: 0, defendMonsterSiege: 0 };
    const levelGroups = new Map<number, number>();
    const maps = new Map<string, { count: number; levelSum: number; farm: number; walk: number; back: number; idle: number }>();
    const entries = [...this.online.values()];
    const bots = entries.map((e) => e.brain);
    const now = this.o.world.lastTickTime;
    const levels: number[] = [];
    const golds: number[] = [];
    const goldRates: number[] = [];
    const levelRates: number[] = [];
    const perJob = [0, 1, 2].map(() => ({ count: 0, level: 0, gold: 0, rates: [] as number[] }));
    for (const e of entries) {
      const p = e.brain.p;
      levels.push(p.level);
      golds.push(p.gold);
      const j = perJob[p.job];
      if (j) {
        j.count++;
        j.level += p.level;
        j.gold += p.gold;
      }
      const hours = (now - e.since) / 3_600_000;
      if (now - e.since >= RATE_MIN_MS) {
        goldRates.push((p.gold - e.gold0) / hours);
        levelRates.push((p.level - e.level0) / hours);
        j?.rates.push((p.gold - e.gold0) / hours);
      }
    }
    const jobs = [0, 0, 0];
    const labels = new Map<string, number>();
    let dead = 0;
    for (const b of bots) {
      const p = b.p;
      if (p.death) dead++;
      jobs[p.job] = (jobs[p.job] ?? 0) + 1;
      const label = personalityLabel(b.pers);
      labels.set(label, (labels.get(label) ?? 0) + 1);
      modes[p.death ? 'dead' : b.mode]++;
      const g = Math.floor(p.level / 10);
      levelGroups.set(g, (levelGroups.get(g) ?? 0) + 1);
      const mn = p.envir.name;
      let ms = maps.get(mn);
      if (!ms) {
        ms = { count: 0, levelSum: 0, farm: 0, walk: 0, back: 0, idle: 0 };
        maps.set(mn, ms);
      }
      ms.count++;
      ms.levelSum += p.level;
      if (p.death || b.mode === 'idle' || b.mode === 'guild' || b.mode === 'siege') ms.idle++;
      else if (b.mode === 'town' || b.mode === 'shop') ms.back++;
      else if (b.mode === 'hunt' && p.botState === 1) ms.farm++;
      else ms.walk++;
    }
    const mini = (m: string): number => {
      const fileId = w.data.mapInfo.maps.get(m)?.fileId;
      return w.data.miniMaps.get(m) ?? (fileId ? w.data.miniMaps.get(fileId) : undefined) ?? 0;
    };
    const title = (m: string): string => w.data.mapInfo.maps.get(m)?.title ?? m;
    // Live monsters per map (no pets); maps with monsters but no bots get a row too.
    const mons = new Map<string, { n: number; levelSum: number; max: number }>();
    for (const m of w.monsters()) {
      if (m.death || m.ghost || m.master) continue;
      const mn = m.envir.name;
      let x = mons.get(mn);
      if (!x) mons.set(mn, (x = { n: 0, levelSum: 0, max: 0 }));
      x.n++;
      x.levelSum += m.level;
      if (m.level > x.max) x.max = m.level;
    }
    for (const mn of mons.keys()) {
      if (!maps.has(mn)) maps.set(mn, { count: 0, levelSum: 0, farm: 0, walk: 0, back: 0, idle: 0 });
    }
    // Kill EXP per hour: the oldest sample in the window against the counters now.
    const first = this.expSamples[0];
    const spanMs = first ? now - first.at : 0;
    const perHour = (d: number): number => (spanMs >= EXP_SAMPLE_MS ? Math.round((d * 3_600_000) / spanMs) : 0);
    const rate = (map: string): { exp: number; botExp: number } => {
      const cur = w.killExp.get(map);
      const old = first?.maps.get(map);
      return { exp: perHour((cur?.exp ?? 0) - (old?.exp ?? 0)), botExp: perHour((cur?.botExp ?? 0) - (old?.botExp ?? 0)) };
    };
    // Kills: the newest sample at least KILL_WINDOW_MS old (else the oldest) against the counters now.
    let killBase = this.expSamples[0];
    for (const smp of this.expSamples) if (now - smp.at >= KILL_WINDOW_MS) killBase = smp;
    const kills = (map: string): number => (w.killExp.get(map)?.kills ?? 0) - (killBase?.maps.get(map)?.kills ?? 0);
    let worldKills = 0;
    for (const map of w.killExp.keys()) worldKills += kills(map);
    const worldRate = { exp: 0, botExp: 0 };
    for (const map of w.killExp.keys()) {
      const r = rate(map);
      worldRate.exp += r.exp;
      worldRate.botExp += r.botExp;
    }
    const gm = w.guildMgr;
    const cm = w.castleMgr;
    const botsIn = new Map<string, number>();
    for (const b of bots) {
      const g = gm.guildOfPlayer(b.p.name)?.guild.name;
      if (g) botsIn.set(g, (botsIn.get(g) ?? 0) + 1);
    }
    return {
      target: this.target,
      total: this.total,
      online: this.online.size,
      thinkLagMs: Math.round(this.lagLast),
      dead,
      modes,
      levels: [...levelGroups].sort((a, b) => a[0] - b[0])
        .map(([g, count]) => ({ range: g === 0 ? '1-9' : `${g * 10}-${g * 10 + 9}`, count })),
      jobs,
      personalities: [...labels].sort((a, b) => b[1] - a[1]).map(([label, count]) => ({ label, count })),
      maps: [...maps].sort((a, b) => b[1].count - a[1].count || a[0].localeCompare(b[0])).map(([map, ms]) => {
        const mon = mons.get(map);
        const cells = this.cellsOf(map);
        const per1k = (n: number): number => (cells > 0 ? Math.round((n * 1000 * 100) / cells) / 100 : 0);
        const r = rate(map);
        return {
          map,
          title: title(map),
          count: ms.count,
          avgLevel: ms.count ? Math.round(ms.levelSum / ms.count) : 0,
          mini: mini(map),
          farm: ms.farm,
          walk: ms.walk,
          back: ms.back,
          idle: ms.idle,
          expHr: r.exp,
          botExpHr: r.botExp,
          kills5m: kills(map),
          cells,
          botDensity: per1k(ms.count),
          mons: mon?.n ?? 0,
          monDensity: per1k(mon?.n ?? 0),
          monLevel: mon ? Math.round(mon.levelSum / mon.n) : 0,
          monLevelMax: mon?.max ?? 0,
        };
      }),
      expHr: worldRate.exp,
      botExpHr: worldRate.botExp,
      kills5m: worldKills,
      rare: this.rareCounts(now),
      goldLevels: { ...this.goldLevels },
      market: this.marketStats(),
      agg: { level: summarize(levels), gold: summarize(golds), goldPerHour: summarize(goldRates), levelsPerHour: summarize(levelRates) },
      byJob: perJob.map((j, job) => ({
        job, count: j.count, level: j.count ? Math.round(j.level / j.count) : 0, gold: j.count ? Math.round(j.gold / j.count) : 0,
        goldPerHour: summarize(j.rates).mean,
      })),
      top: highest(bots, 30, (a, b) => b.p.level - a.p.level || b.p.exp - a.p.exp).map((b) => ({
        name: b.p.name, level: b.p.level, map: b.p.envir.name, title: title(b.p.envir.name), mode: b.p.death ? 'dead' as const : b.mode, gold: b.p.gold,
        job: b.p.job, personality: personalityLabel(b.pers), guild: gm.guildOfPlayer(b.p.name)?.guild.name ?? '',
      })),
      guilds: gm.list().map((g) => ({
        name: g.name, chief: gm.chiefName(g), members: gm.memberCount(g), bots: botsIn.get(g.name) ?? 0, wars: [...g.wars.keys()],
      })).sort((a, b) => b.members - a.members).slice(0, 20),
      castle: {
        owner: cm.ownGuild, underWar: cm.underWar, fighting: [...cm.activeAttackerNames],
        signups: cm.attackers.map((a) => ({ guild: a.guildName, date: a.attackDate })),
      },
    };
  }
}
