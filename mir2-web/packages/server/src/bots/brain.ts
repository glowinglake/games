// Not Delphi: the mind of one AI bot (warrior, wizard or taoist). It acts like a client: walk, run, hit and spells go
// into the player queue (CM_WALK / CM_RUN / CM_HIT family / CM_SPELL), and shops, potions, books and gear use the same
// functions as the client messages. It reads the world directly (objects, items, merchants) instead of the messages a
// client would get. Its personality (personality.ts) picks what it hunts for, how it spends, if it attacks players,
// and how much it talks. combat.ts has the fighting of each job; guilds.ts has its guild errands and the siege.
import type { PathPool } from './pathPool';
import { getNextDirection } from '@mir2/shared/game/direction';
import { MAX_BAG_ITEMS, U_BUJUK, type StdItem } from '@mir2/shared/game/items';
import { JOB_TAOIST, JOB_WARRIOR, JOB_WIZARD } from '@mir2/shared/game/rules';
import { gateKey, type MapGate } from '@mir2/shared/game/mapInfo';
import { GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
import { pkLevel, SABUK_DOOR_POS, SABUK_PALACE_MAP } from '@mir2/shared/game/social';
import { CM_PICKUP, CM_RUN, CM_TURN, CM_WALK, HAM_ALL, HAM_GUILD, HAM_PEACE, SM_TURN } from '@mir2/shared/protocol/idents';
import { actorMessage } from '../game/actions';
import { IDLE_CHECK_EXTRA_MS, IDLE_CHECK_MS, nextIdle, type IdlePlan } from './idle';
import type { Creature } from '../game/creature';
import { clientUseItems } from '../game/consume';
import { buyLevel, goldLevelPrice } from '../game/death';
import { marketGuidePrice } from '@mir2/shared/game/marketPrices';
import { clientDropItem, FLOOR_ITEM_OWNER_MS, HUMAN_MAX_GOLD, pickUp } from '../game/drops';
import { clientTakeOnItems } from '../game/equipment';
import type { MapItem } from '../game/mapItem';
import type { Merchant } from '../game/merchant';
import { BOSS_NAMES } from '@mir2/shared/game/bosses';
import { Monster } from '../game/monster';
import { DEFAULT_SAFE_ZONES, inSafeZone, isProperTarget } from '../game/pk';
import { Player } from '../game/player';
import { checkAmulet } from '../game/spells/taoist';
import type { World } from '../game/world';
import { attackPowerRange, fightStep, isPoisonPowder, selfCare, wantRange, wizardOutOfMana, type FightTactics } from './combat';
import {
  BUNDLE_SIZE, isAmulet, isEscapeScroll, isHpBundle, isHpPotion, isMpBundle, isMpPotion, keepInBag, unbindTarget,
  upgradeFor, type BagKeep,
} from './gear';
import {
  BOT_GUILD_COST, BOT_GUILD_MAX, BOT_SIEGE_GOLD, JOIN_LOOK, KING_NPC, guildSavings, makeGuildName, nextErrand,
  type Errand, type GuildFacts,
} from './guilds';
import { laneOf, shiftLane } from './lanes';
import type { Vars } from './chat/engine';
import type { ChatKind } from './chat/lines';
import { RecentLines, Talker, type ChatChannel, type ChatLine } from './chat/talker';
import { findPath, GateGraph, PathCache, PathSearch, type Cell, type RouteEdge, type Walkable } from './path';
import {
  dropValue, goldReserve, IDLE_CHAT_CHANCE, personalityOf, type Personality,
} from './personality';
import { pickSector, SECTOR_COOLDOWN_MS, SECTOR_GOAL_NEAR, type FloorSector, type MapSectors } from './sectors';
import {
  canFight, ENDGAME_PASS_GAP, expRate, HIGH_LEVEL_GAP, HIGH_VISIT_GAP, isEndgameRegion, isMazeRoom, isOpenMap,
  MAX_LEVEL_GAP, goldRate, mapFlags, pickSpot, pickSpotSpread, ROAM_LEVEL, SPREAD_LOW_GAP, spotRoom, spotRule, spotTaste,
  spreadBonus, type Fighter, type HuntSpot, type SpotTaste,
} from './zones';

export type BotMode = 'hunt' | 'travel' | 'town' | 'shop' | 'guild' | 'siege' | 'idle' | 'dead' | 'defendMonsterSiege';

/** Lightweight persisted AI brain state so bots resume farming/traveling/shopping across server restarts. */
export interface BotBrainSnapshot {
  mode: BotMode;
  spot?: string;
  spotReached?: boolean;
  /** Elapsed ms since the bot started or reached its current spot (prevents synchronized respot waves after restart). */
  spotAgeMs?: number;
  brave?: boolean;
  sectorId?: string;
  atSector?: boolean;
  goalX?: number;
  goalY?: number;
}

/** Stable key matching a HuntSpot across server restarts. */
export function spotKeyOf(s: HuntSpot): string {
  return `${s.map}:${s.x}:${s.y}:${s.monster.name}`;
}

/** What the brain needs from the bot manager besides the world. */
export interface BotEnv {
  world: World;
  spots: readonly HuntSpot[];
  /** Indexed spots on a single map (optional; falls back to filtering `spots`). */
  spotsOn?(map: string): readonly HuntSpot[];
  /** The beginner caves (bots of level 10-24 like them). */
  caves: ReadonlySet<string>;
  /**
   * Not Delphi (chat/): says a line on a channel. The manager limits how often bots talk; while this bot may talk,
   * `make(place)` writes the line for that place (a map, a guild, a whisper partner) or returns null (no fresh line).
   * `to` is the whisper partner; `reply` = an answer to someone (a shorter wait). Returns the line said, or null.
   */
  chat(p: Player, now: number, channel: ChatChannel, make: (place: string) => ChatLine | null, to?: string | null, reply?: boolean): string | null;
  /** Wall clock (ms), for the time of day in chat (default Date.now). */
  clock?(): number;
  /** A random huntable map title for chat questions (谁知道 X 怎么走). */
  askMapTitle?(pick: (n: number) => number): string | undefined;
  /** The lines said lately per place, shared by all bots (no repeats). */
  recentLines?: RecentLines;
  /** Random numbers for chat only (0..n-1), so chat never changes the game's random sequence (default Math.random). */
  chatRandom?(n: number): number;
  /** Player speed (MIR2_PLAYER_SPEED) for the fight model. */
  speed: number;
  /** The maps reachable through gates from `map`, with the number of gates (cached by the manager). */
  reachableFrom(map: string): ReadonlyMap<string, number>;
  /** Long paths shared by all bots. */
  paths: PathCache;
  /** A* cells left for this tick (all bots share it; a bot that needs a long search waits for a new tick). */
  budget: { nodes: number };
  /** The gate cells of a map (key y * 65536 + x): a bot walks onto a gate only when it means to. */
  gateCells(map: string): ReadonlySet<number>;
  /** Shared route graph including map gates and NPC teleports (optional; falls back to mapInfo gates). */
  gateGraph?: GateGraph;
  /** Dungeon floor depth of a map (0 = town/overworld, 1+ = floor depth; optional). */
  mapDepth?(map: string): number;
  /** The hardest common monster level on the way from a town to a map (optional; 0 = none). */
  passLevel?(map: string): number;
  /** Cells of a map with an NPC, guard or statue (key y * 65536 + x; cached, refreshed now and then). */
  fixedCells(map: string): ReadonlySet<number>;
  /** The A* worker pool (absent = far searches run on this thread). */
  pathPool?: PathPool | null;
  /** The pool grid id of a map for far searches (null = no grid: search on this thread). */
  pathGrid?(map: string): number | null;
  /** How many bots hunt each spot now. */
  spotLoad: Map<HuntSpot, number>;
  /** How many bots claim each floor sector now. */
  sectorLoad: Map<string, number>;
  /** Lazy BFS floor sectors for a map (null when the map is not loaded). */
  mapSectors(map: string): MapSectors | null;
  /** Lazily pre-seeds PathCache highways from town arrival points to outgoing gates on open-world maps. */
  seedOpenMap?(map: string): void;
  /** Drop values per monster name (personality.ts dropValue), shared. */
  dropCache: Map<string, number>;
  /** The brain of another bot (null = a human or not online). */
  brainOf(p: Player): BotBrain | null;
  /** A bot bought a level with gold (buyGoldLevel), for the panel stats. */
  onGoldLevel?(p: Player, price: number): void;
}

/** HP share below which the bot drinks a potion. */
const DRINK_AT = 0.5;
/** HP share below which a bot without potions goes back to town. */
const FLEE_AT = 0.3;
/** A bot in town without potions to buy rests until this HP share. */
const REST_UNTIL = 0.8;
/**
 * Potions a bot buys up to, per job (user decision 2026-11-27): a warrior carries many HP potions, a wizard many MP
 * potions (its spells live on MP), a taoist some of both. Fewer while it saves gold (SAVING_SHARE) or as a money hunter.
 */
// User decision 2026-12-02: wizard HP:MP 1:6 (was 6:20), taoist 1:3 (was 10:12).
export const WANT_POTIONS: readonly { hp: number; mp: number }[] = [{ hp: 18, mp: 0 }, { hp: 4, mp: 24 }, { hp: 6, mp: 18 }];
/** 护身符 items a taoist keeps (user decision 2026-12-02: 5, was 2) and poison powder items when it knows 施毒术. */
export const WANT_AMULETS = 5;
export const WANT_POWDERS = 2;
/** Potion capacity multiplier when buying 6-pack bundles (carries 2x more potions in <1/2 the bag slots). */
const BUNDLE_WANT_MULT = 2;
/**
 * 地牢逃脱卷 a bot keeps in the bag: it reads one to leave a dungeon when it must go back to town or move to a far spot.
 * Not Delphi: 4 (was 2). Each move to a far spot reads one, and only a shop visit buys them again: with 2, most bots
 * had none (live DB 2026-12-01: 30% had one, 12 of 2018 on 幻境 H007), walked back up every 幻境 floor and met the
 * bots going down head-on on the one route of each floor.
 */
export const WANT_SCROLLS = 4;
/** Not Delphi: a bot with no 地牢逃脱卷 that passes this close to a town's safe point stops to shop for them. */
const SCROLL_STOP_RANGE = 30;
/** Not Delphi: a walkable area this small, closed by gate cells, is a pocket a bot leaves through a gate. */
const GATE_POCKET_MAX = 400;
/** Not Delphi: a bot with no scroll buys one from a vendor on its map when walking out takes this many more maps. */
const LOCAL_SCROLL_HOPS = 2;
/** After a shop visit, the out-of-potion rules wait this long before a new town trip. */
const TOWN_AGAIN_MS = 120_000;
/** Bag places kept free for loot. */
const BAG_FREE = 4;
/** How far a bot looks for monsters and items (the view range). */
const LOOK = 12;
/** How far a bot wanders in one go while it hunts (cells). */
const WANDER = 15;
/** A blocked path step: try this many times, then find a new path. */
const MAX_BLOCKED = 4;
/** A path step blocked only by bots: wait this many tries, then walk through them (at once when head-on). */
const PASS_BLOCKED = 3;
/** Not Delphi: bench counters (cheap): thinks where the next path cell held only bots, and side steps taken around them. */
export const walkStats = { blocked: 0, sideSteps: 0 };
/**
 * Not Delphi: the jam switches (bots:bench --jam turns them off one by one to measure each). sideDelay = blocked thinks
 * before a side step (0 = at the first block; a bot behind a line that moves on waits one think first).
 */
export const jamTuning = { sideStep: true, randomJoin: true, lanes: true, sideDelay: 1 };
/** A wander cell counts the players this close to it (a bot walks to the emptier side of its spot). */
const CROWD_RANGE = 6;
/** A spot this wide on a dungeon map is a whole floor (range 40..200): the bot claims and sweeps 40x40 floor sectors. */
const BIG_SPOT_RANGE = 40;
/**
 * Distance to the bot's own goal cell that counts as arrived inside the 40x40 sector (user decision 2026-12-03: was 16).
 * On a ring maze like 幻境七层 H007 (D505) the rings are 10-15 cells apart: at 16 the ring next to the goal counted as
 * arrived, bots patrolled there, the monsters behind the wall were unreachable, and the outer rings (230 of 280
 * monsters) stayed empty.
 */
const SECTOR_ARRIVE = 4;
/** Local patrol radius around the bot's goal cell in its 40x40 sector. */
const SECTOR_ROAM = 22;
/** Closer than this to its sector goal, a bot skips the hub leg and heads straight to its sector. */
const SECTOR_HUB_SKIP = 45;
/** Local wander step cap inside a sector (<= 24 stays in the cheap local A* pathfinder). */
const SECTOR_PATROL_STEP = 16;
/** Give up commuting to a sector only if the bot makes no distance progress for this long. */
const SECTOR_STUCK_MS = 30_000;
/** Rotate to the next unvisited sector after this long with zero fightable monsters in LOOK range. */
const SECTOR_DRY_MS = 60_000;
/** Rotate after this many dry local patrol legs with no monster seen. */
const SECTOR_PATROL_LEGS = 6;
/** If this many other living players/bots are already in LOOK range when no prey is around, rotate. */
const SECTOR_CROWD_LEAVE = 8;
/** Chance (0..100) for a bot crossing an uncrowded good dungeon floor to settle and farm it instead of passing through. */
const SETTLE_PCT = 55;
/** Minimum raw spot rate ratio (vs. the bot's target spot) for opportunistic settling on an intermediate floor. */
const SETTLE_MIN_RATIO = 0.78;
/** Chance (0..100) to stop and farm a nearby monster encountered while commuting to a floor sector. */
const COMMUTE_FARM_PCT = 60;
/** How far off the commute path a bot looks for en-route monsters to farm. */
const COMMUTE_FARM_LOOK = 6;
/** How long a skipped en-route monster is ignored so 60% is rolled once per monster, not every think. */
const COMMUTE_SKIP_MS = 15_000;
/** A bot that was hit this recently does not start a break, and a hit ends a break. */
const IDLE_WAKE_MS = 3_000;
/** A spot that could not be reached by this bot is not picked again for this long (per-bot, like BAD_GATE_MS). */
const BAD_SPOT_MS = 10 * 60_000;
/** A gate that could not be reached is not tried again for this long. */
const BAD_GATE_MS = 10 * 60_000;
/** A spot is picked again after this long (the bot may have grown). */
const RESPOT_MS = 5 * 60_000;
/**
 * A bot with no spot (none fits, or the last one could not be reached) looks again after this long plus up to
 * PICK_RETRY_EXTRA_MS. Before, it looked on every think (5 times a second); 50 stuck bots used 28% of the server CPU.
 */
const PICK_RETRY_MS = 3_000;
const PICK_RETRY_EXTRA_MS = 2_000;
/**
 * A bot that stands on its route's gate cell without a jump (a door that lands on the room's own exit gate, like
 * 恶魔监牢 B346 5,18) steps off and back on. It waits this long for the two steps before it calls the gate bad.
 */
const GATE_BOUNCE_MS = 3_000;
/**
 * A bot looks for a new guild foe (war enemy, siege enemy) at most this often. In a 3 000-bot siege crowd each scan
 * made about 3 000 relation() calls, on every think.
 */
const FOE_SCAN_MS = 500;
/** Cooldown after PALACE is unreachable (e.g. closed SabukDoor for an outside defender), cleared when the door opens. */
const PALACE_RETRY_MS = 10_000;
/** A bounce older than this is over (the bot left); the next time on that gate cell it steps off again. */
const GATE_BOUNCE_RESET_MS = 30_000;
/** Faster respot interval on an overcrowded floor so excess bots leave instead of locking in forever. */
const CROWDED_RESPOT_MS = 90_000;
/** Not Delphi (spotRule 'spread'): a bot on an uncrowded floor picks again only this often (exp rule: RESPOT_MS). */
const SPREAD_RESPOT_MS = 15 * 60_000;
/** A bot still on the way to its spot's map keeps the spot this long (25 min covers 2k-3k cell deep 封魔/赤月 treks). */
const TRAVEL_RESPOT_MS = 25 * 60_000;
/** Give up on a target that is not reached in this long. */
const TARGET_MS = 20_000;
/** 怪物攻城: a defender looks for siege monsters this far away, and scans again at most this often. */
const DEFEND_LOOK = LOOK * 2;
const DEFEND_SCAN_MS = 500;
/** A boss (level 60) counts as this many cells nearer when a defender picks a target. */
const DEFEND_BOSS_BONUS = 6;
/** Farther than this from the town centre, a defender teleports there (once). */
const DEFEND_FAR = 60;
/** Shop distance (merchant click range is 15). */
const SHOP_NEAR = 4;
/** NPC teleport click distance (same talk range as merchants). */
const TELEPORT_NEAR = 4;
/** Share of WANT_POTIONS a bot buys while it saves gold for a skill book or gear (was 3 of each, too few). */
const SAVING_SHARE = 0.5;
/** Share of WANT_POTIONS a money hunter buys. */
const MONEY_SHARE = 0.75;
/** Max base price of a loose non-kept item a bot will drop in the field when its bag fills up (keeps pricey gear to sell). */
const JUNK_DROP_MAX_PRICE = 1_500;
/** Max loose HP or MP bottles kept when the bot carries bundles or can afford bundles (saves bag slots). */
const MAX_LOOSE_WITH_BUNDLES = 6;
/** Max loose HP or MP bottles kept even when poor (prevents 40+ loose small bottles from clogging the 46-slot bag). */
const MAX_LOOSE_POOR = 12;
/** Market 寄售 (user decision 2026-12-07): a bot lists only high-grade gear: need (level or stat) MARKET_BOT_MIN_NEED or
 * more and a guide price of MARKET_BOT_MIN_GUIDE or more, or one of MARKET_BOT_SPECIAL. Other gear goes to a shop. */
export const MARKET_BOT_MIN_GUIDE = 500_000;
export const MARKET_BOT_MIN_NEED = 29;
/** Low need but high grade: the 天龙 set and the rings with a special effect. */
export const MARKET_BOT_SPECIAL: ReadonlySet<string> = new Set([
  '天龙神型夺命剑', '天龙不死衣(男)', '天龙不死衣(女)', '天龙除魂帽', '天龙燕月神', '天龙魂世环', '天龙狂魔轮',
  '麻痹戒指', '护身戒指', '复活戒指',
]);

/** May a bot list this item on the market (high grade)? */
export function botMarketGrade(std: StdItem): boolean {
  const guide = marketGuidePrice(std);
  if (guide <= 0) return false;
  return MARKET_BOT_SPECIAL.has(std.name) || (std.needLevel >= MARKET_BOT_MIN_NEED && guide >= MARKET_BOT_MIN_GUIDE);
}
/** Market: at most this many listings per bot. */
export const MARKET_BOT_MAX_LISTINGS = 5;
/** Market: a bot saves for a listed upgrade costing up to this many times its gold (and buys no gold level meanwhile). */
const MARKET_SAVE_FACTOR = 2;
/** The dearest gear a bot saves for: this many gold per level (at least GEAR_WISH_MIN_GOLD). */
const GEAR_WISH_GOLD_PER_LEVEL = 400;
const GEAR_WISH_MIN_GOLD = 2_000;
/** A brawler picks a fight with a player at most this often (chance per think while it hunts). */
const PK_CHANCE = 0.01;
/** A brawler gives up a player fight after this long, or below this HP share. */
const PK_MS = 30_000;
const PK_GIVE_UP = 0.4;
/** A hunting bot thinks about its guild this often. */
const GUILD_THINK_MS = 20_000;
/** A far path search spreads over ticks: at most this many A* cells per think, and this many in all. */
const FAR_SEARCH_CHUNK = 4_000;
const FAR_SEARCH_NODES = 300_000;
/** The gate graph of each MapInfo gate table, built once and shared by all bots. */
const gateGraphs = new WeakMap<object, GateGraph>();
/** The gates leaving each map (source map -> gates to other maps), built once per gate table and shared by all bots. */
const doorIndex = new WeakMap<object, { size: number; bySrc: Map<string, MapGate[]> }>();
/** The merchants of each map (lower-case map name), built once per merchant table and shared by all bots. */
const shopIndex = new WeakMap<object, { size: number; byMap: Map<string, Merchant[]> }>();

function doorsFrom(gates: ReadonlyMap<string, MapGate>, map: string): readonly MapGate[] {
  let ix = doorIndex.get(gates);
  if (!ix || ix.size !== gates.size) {
    const bySrc = new Map<string, MapGate[]>();
    for (const g of gates.values()) {
      if (g.srcMap === g.dstMap) continue;
      const list = bySrc.get(g.srcMap);
      if (list) list.push(g);
      else bySrc.set(g.srcMap, [g]);
    }
    ix = { size: gates.size, bySrc };
    doorIndex.set(gates, ix);
  }
  return ix.bySrc.get(map) ?? [];
}

function shopsOn(merchants: ReadonlyMap<number, Merchant>, map: string): readonly Merchant[] {
  let ix = shopIndex.get(merchants);
  if (!ix || ix.size !== merchants.size) {
    const byMap = new Map<string, Merchant[]>();
    for (const m of merchants.values()) {
      const k = m.envir.name.toLowerCase();
      const list = byMap.get(k);
      if (list) list.push(m);
      else byMap.set(k, [m]);
    }
    ix = { size: merchants.size, byMap };
    shopIndex.set(merchants, ix);
  }
  return ix.byMap.get(map.toLowerCase()) ?? [];
}
/** A guild errand gives up after this long. */
const ERRAND_MS = 5 * 60_000;
/** The middle of the 沙巴克 palace (0150; the gates from map 3 land at 6..19, 14..23). */
const PALACE = { map: SABUK_PALACE_MAP, x: 13, y: 19, near: 5 };


/**
 * Races that stand still: guards (11, 12, 112) and castle structures (110, 111). Not the race 101 statues (祖玛卫士,
 * 祖玛雕像): stone until a player comes within 2 cells (monsterAi.ts meltStoneSingle), then monsters that walk and hit.
 * 幻境七层 H007 (a copy of D505) has 219 of them in its 466-cell maze; as fixed cells they closed corridors (no route,
 * bad gate), and as non-prey they stood in the way and hit the bots that waited for them to move.
 */
export const STATIC_RACES: ReadonlySet<number> = new Set([11, 12, 110, 111, 112]);

/** A monster a bot may attack: not a guard or castle part, and not stone (a stone statue wakes when the bot is near). */
export function isPreyMonster(m: Monster): boolean {
  return !STATIC_RACES.has(m.def.race) && !m.stoneMode;
}

const DIR_X = [0, 1, 1, 1, 0, -1, -1, -1];
const DIR_Y = [-1, -1, 0, 1, 1, 1, 0, -1];

const cheb = (ax: number, ay: number, bx: number, by: number): number => Math.max(Math.abs(ax - bx), Math.abs(ay - by));

/** Not Delphi (chat/): a killed monster is chat news ($mon) this long. */
const LAST_KILL_MS = 10 * 60_000;
/** Chat: HP below this share, then back above CLOSE_CALL_SAFE alive, is a close call (差点挂了). */
const CLOSE_CALL_LOW = 0.15;
const CLOSE_CALL_SAFE = 0.6;
/** Chat: a bag item at least this price is a rare drop (极品); cheaper ones are plain loot. */
const RARE_DROP_PRICE = 20_000;
/** Chat: at most one 红名 warning and one siege line per bot this often. */
const RED_SEEN_MS = 5 * 60_000;
const SIEGE_TALK_MS = 45_000;
/** Lines said lately per place when the manager gives no shared memory (tests). */
const SHARED_RECENT = new RecentLines();

interface Goal {
  map: string;
  x: number;
  y: number;
  near: number;
}

type ShopTask = { kind: 'sell'; item: UserItem } | { kind: 'buy'; npc: Merchant; name: string; makeIndex: number };

export class BotBrain {
  mode: BotMode = 'hunt';
  /** The hunting spot (change it with setSpot, which keeps the spot load right). */
  spot: HuntSpot | null = null;
  /** The claimed floor sector on a big dungeon spot (change it with setSector, which keeps sectorLoad right). */
  sector: FloorSector | null = null;
  /** This bot's own random goal cell in its sector (not the shared anchor, so bots do not clump on one cell). */
  private sectorGoal: Cell = { x: 0, y: 0 };
  /** Commute leg: 0 = to the hub (long, shared cached path), 1 = directly to this bot's own goal cell. */
  private sectorLeg = 0;
  /** Last dungeon floor checked for opportunistic settling while passing through (checked once per floor entry). */
  private checkedFloor = '';
  private atSector: FloorSector | null = null;
  /** True once the bot has reached an off-gate farming wing on its current floor (room-to-room sweeps count as 刷). */
  private floorSweeping = false;
  private sectorLastPos: Cell = { x: 0, y: 0 };
  private sectorProgressAt = 0;
  private sectorDrySince = 0;
  private sectorPatrolLegs = 0;
  private readonly sectorVisited = new Map<string, number>();
  /** Last cell stepped from via greedy open-ground walk (prevents 2-cell oscillation). */
  private lastGreedy: Cell | null = null;
  /** The bot's current bag size (to trigger wearBest when scavenging floor drops). */
  private lastBagCount = 0;
  target: Creature | null = null;
  private targetSince = 0;
  private spotAt = Number.NEGATIVE_INFINITY;
  /** Per-pick multiplier in [0.75, 1.25] so respot clocks de-synchronize after restarts or siege ends. */
  private spotJitter = 1;
  /** No new spot pick before this time (PICK_RETRY_MS after a failed pick). */
  private nextPickAt = 0;
  /** The gate this bot stepped off to walk on again, and when (GATE_BOUNCE_MS). */
  private gateBounce: { key: string; at: number } | null = null;
  /** No new guild foe scan before this time (FOE_SCAN_MS). */
  private foeScanAt = 0;
  /** True once the bot stands on its spot's map (the RESPOT_MS clock runs from then). */
  private spotReached = false;
  /** True during a 10% higher-dungeon venture (relaxes Fighter levelGap until the next normal pick). */
  private brave = false;
  path: Cell[] = [];
  private pathTo: Goal | null = null;
  private route: RouteEdge[] = [];
  private routeTo = '';
  /** A far path search still running (it goes on in the next thinks while the bot stands at `key`'s start). */
  /** A far path search spread over thinks: on this thread (search) or in an A* worker (job id). */
  private farSearch: { key: string; search: PathSearch | null; job: number } | null = null;

  /** Drops the far search (a worker job is cancelled, so its result is not kept). */
  private dropFar(): void {
    if (this.farSearch && this.farSearch.job > 0) this.env.pathPool?.cancel(this.farSearch.job);
    this.farSearch = null;
  }
  private blocked = 0;
  /** Not Delphi: the lane (-2..+2) this bot walks on cached paths (lanes.ts), from its name; -9 = not set yet. */
  private lane = -9;
  /** Not Delphi: the cell a side step around bots goes to (walkTo drops the blocked path cell when it lands there). */
  private sideAt: { x: number; y: number; at: number } | null = null;
  private readonly badGates = new Map<string, number>();
  /** Spots this bot failed to reach recently (per-bot so one blocked bot never blacklists a floor globally). */
  private readonly badSpots = new Map<HuntSpot, number>();
  private shop: ShopTask[] | null = null;
  /** The town square being shopped in (kept across indoor building entries so the bot finishes all town shops). */
  private shopTown: Goal | null = null;
  /** Merchant IDs that could not be reached during this shop trip (prevents infinite nextBuy retry loops). */
  private readonly shopSkipNpcs = new Set<number>();
  private wander: Cell | null = null;
  /** Monsters the bot could not reach, until this time. */
  private readonly unreachable = new WeakMap<Creature, number>();
  /** Monsters skipped while commuting to a sector, until this time (so COMMUTE_FARM_PCT rolls once per monster). */
  private readonly commuteSkip = new WeakMap<Creature, number>();
  private lastLevel = 0;
  nextIdleChat = 0;
  readonly pers: Personality;
  /** A player this brawler fights (null = none) and since when. */
  private pkTarget: Player | null = null;
  private pkSince = 0;
  private hadSlaves = false;
  /** The spot the bot has reached (it hunts near it; see hunt). */
  private atSpot: HuntSpot | null = null;
  /** The guild errand under way (mode 'guild' or 'siege') and since when. */
  errand: Errand | null = null;
  private errandSince = 0;
  /** Not Delphi (怪物攻城): the town key this bot defends (null = not drafted). */
  defendTown: string | null = null;
  /** The mode to go back to when the siege is over. */
  private defendBack: BotMode = 'hunt';
  /** The patrol point it walks to, its siege target, the next target scan, and whether it teleported home already. */
  private defendGoal: { x: number; y: number } | null = null;
  private defendFoe: Monster | null = null;
  private defendScanAt = 0;
  private defendMoved = false;
  private nextGuildThink = 0;
  /** A war enemy or siege enemy the bot fights (any personality). */
  private foe: Player | null = null;
  private siegeCareScanAt = 0;
  private siegePreyNear = 0;
  private siegePalaceRetryAt = 0;
  private prevDoorOpen = true;
  /** Idle (idle.ts): the end of the break, the mode after it, and the next time the bot thinks about a break. */
  private idleUntil = 0;
  /** When the last shop visit ended: out-of-potion town trips wait TOWN_AGAIN_MS after it (no loop when a shop lacks them). */
  private shopDoneAt = -Infinity;
  private idleKind: IdlePlan['kind'] = 'pause';
  private idleBack: BotMode = 'hunt';
  private nextIdleCheck = 0;

  /** Not Delphi (chat/): this bot's voice and line memory. */
  readonly talker: Talker;
  /** The last monster this bot killed (chat: $mon). */
  private lastKill: { name: string; at: number } | null = null;
  /** Chat events: when HP fell below CLOSE_CALL_LOW (0 = not low), the maps seen, the skill levels, cooldowns. */
  private lowHpAt = 0;
  private readonly mapsSeen = new Set<string>();
  private skillSum = -1;
  private redSeenAt = 0;
  private siegeTalkAt = 0;

  constructor(readonly p: Player, private readonly env: BotEnv) {
    this.lastLevel = p.level;
    this.pers = personalityOf(p.name);
    this.talker = new Talker(p.name, this.pers.talk === 'quiet', env.recentLines ?? SHARED_RECENT);
    p.attackMode = HAM_PEACE;
  }

  /** Starts a fresh spot clock with ±25% per-bot jitter so bots do not respot in lockstep waves. */
  private resetSpotClock(now: number): void {
    this.spotAt = now;
    this.spotJitter = 0.75 + this.pick(501) / 1000;
  }

  /** Serializes current AI state so the bot can resume smoothly after a restart or reconnect. */
  snapshot(now = this.world.lastTickTime): BotBrainSnapshot {
    const out: BotBrainSnapshot = { mode: this.mode };
    if (this.spot) {
      out.spot = spotKeyOf(this.spot);
      out.spotReached = this.spotReached;
      if (Number.isFinite(this.spotAt)) out.spotAgeMs = Math.max(0, Math.round(now - this.spotAt));
      if (this.brave) out.brave = true;
    }
    if (this.sector) {
      out.sectorId = this.sector.id;
      out.atSector = this.atSector === this.sector;
      out.goalX = this.sectorGoal.x;
      out.goalY = this.sectorGoal.y;
    }
    return out;
  }

  /** Restores saved AI state after login (living bots resume farming their sector, traveling, or shopping). */
  restore(snap: BotBrainSnapshot, spotByKey: ReadonlyMap<string, HuntSpot>, now: number): void {
    const p = this.p;
    if (p.death || p.ghost) return;
    const resumable: BotMode =
      snap.mode === 'hunt' || snap.mode === 'travel' || snap.mode === 'town' || snap.mode === 'shop'
        ? snap.mode
        : 'hunt';
    this.mode = resumable;
    if (resumable === 'shop') {
      this.shopTown = { map: p.envir.name, x: p.x, y: p.y, near: 6 };
    }
    if (snap.spot) {
      const s = spotByKey.get(snap.spot);
      if (s) {
        this.setSpot(s);
        this.spotReached = snap.spotReached === true || s.map === p.envir.name;
        const maxAge = this.spotReached ? SPREAD_RESPOT_MS : TRAVEL_RESPOT_MS;
        const age = snap.spotAgeMs !== undefined && Number.isFinite(snap.spotAgeMs) && snap.spotAgeMs >= 0
          ? Math.min(snap.spotAgeMs, maxAge)
          : this.pick(this.spotReached ? SPREAD_RESPOT_MS : Math.floor(TRAVEL_RESPOT_MS / 2));
        this.spotAt = now - age;
        this.spotJitter = 0.75 + this.pick(501) / 1000;
        this.brave = snap.brave === true;
        if (s.map === p.envir.name && snap.sectorId) {
          const ms = this.env.mapSectors(p.envir.name);
          const sec = ms?.sectors.find((x) => x.id === snap.sectorId);
          if (sec) {
            this.setSector(sec, now);
            if (snap.goalX !== undefined && snap.goalY !== undefined) {
              this.sectorGoal = { x: snap.goalX, y: snap.goalY };
            }
            if (snap.atSector) {
              this.atSector = sec;
              this.floorSweeping = true;
            }
          }
        }
      }
    }
    this.p.botState = this.desiredBotState();
  }

  /** The spot cannot be reached by this bot right now: skip it for BAD_SPOT_MS without blocking other bots. */
  private dropSpot(now: number): void {
    if (this.spot) this.badSpots.set(this.spot, now + BAD_SPOT_MS);
    // An entry that has run out (until <= now) is the same as none: drop them so the map does not hold every spot ever skipped.
    if (this.badSpots.size > 16) for (const [s, until] of this.badSpots) if (until <= now) this.badSpots.delete(s);
    this.setSpot(null);
    this.spotAt = Number.NEGATIVE_INFINITY;
    this.nextPickAt = now + PICK_RETRY_MS + this.pick(PICK_RETRY_EXTRA_MS);
  }

  /** Moves the bot's place in the spot load to `s` (null = leaves its spot). */
  setSpot(s: HuntSpot | null): void {
    const load = this.env.spotLoad;
    if (this.spot) {
      const n = (load.get(this.spot) ?? 1) - 1;
      if (n > 0) load.set(this.spot, n);
      else load.delete(this.spot);
    }
    const sameBigFloor =
      s !== null &&
      this.spot !== null &&
      s.map === this.spot.map &&
      s.range >= BIG_SPOT_RANGE &&
      this.sector?.map === s.map;
    this.spot = s;
    this.spotReached = s !== null && s.map === this.p.envir.name;
    this.checkedFloor = '';
    if (s) load.set(s, (load.get(s) ?? 0) + 1);
    // Switching between two whole-floor spots on the same map (e.g. 骷髅 -> 骷髅战士 on D003) keeps the claimed sector.
    if (!sameBigFloor) {
      this.floorSweeping = false;
      this.setSector(null);
    }
  }

  /** Moves the bot's claim in sectorLoad to `s` (null = releases its floor sector). */
  setSector(s: FloorSector | null, now = 0): void {
    const load = this.env.sectorLoad;
    if (this.sector) {
      const n = (load.get(this.sector.id) ?? 1) - 1;
      if (n > 0) load.set(this.sector.id, n);
      else load.delete(this.sector.id);
    }
    this.sector = s;
    if (s) {
      const k = s.cells.length > 0 ? s.cells[this.pick(s.cells.length)] : s.ay * 65536 + s.ax;
      this.sectorGoal = { x: k & 0xffff, y: k >>> 16 };
      this.sectorLeg = 0;
    }
    this.atSector = null;
    this.wander = null;
    this.path = [];
    this.pathTo = null;
    this.dropFar();
    this.lastGreedy = null;
    this.sectorLastPos = { x: this.p.x, y: this.p.y };
    this.sectorProgressAt = now;
    this.sectorDrySince = 0;
    this.sectorPatrolLegs = 0;
    if (s) load.set(s.id, (load.get(s.id) ?? 0) + 1);
  }

  /** Single-character status code (BOT_STATE_CHARS index): 1 刷, 2 行, 3 呆, 4 买, 5 城, 6 会, 7 战. */
  private desiredBotState(): number {
    if (this.p.death || this.mode === 'dead') return 0;
    switch (this.mode) {
      case 'idle': return 3;
      case 'shop': return 4;
      case 'town': return 5;
      case 'guild': return 6;
      case 'siege': return 7;
      case 'defendMonsterSiege': return 7;
      case 'travel': return 2;
      case 'hunt': {
        if (this.target && !this.target.death) return 1;
        if (this.spot !== null && this.p.envir.name !== this.spot.map) return 2;
        if (this.sector !== null && this.atSector !== this.sector && !this.floorSweeping) return 2;
        return 1;
      }
      default: return 0;
    }
  }

  /** Syncs p.botState and notifies viewers via SM_TURN whenever the bot's status character changes. */
  private syncBotState(): void {
    const next = this.desiredBotState();
    if (next === this.p.botState) return;
    this.p.botState = next;
    if (!this.p.death && !this.p.ghost) this.world.sendRef(this.p, actorMessage(SM_TURN, this.p));
  }

  private get world(): World {
    return this.env.world;
  }

  private pick = (n: number): number => this.world.rng.random(n);
  /** Not Delphi (chat/): chat randomness, apart from the game's rng. */
  private readonly chatPick = (n: number): number => this.env.chatRandom?.(n) ?? Math.floor(Math.random() * n);
  /** A chat roll 0..99 (the manager's chat choices). */
  pick100(): number {
    return this.chatPick(100);
  }
  /** The taoist mix of fightStep (combat.ts): the die and the charm-slot swap for 施毒术. */
  private readonly tactics: FightTactics = {
    pick: (n) => this.pick(n),
    wearCharm: (u) => {
      const std = this.p.stdItem(u.index);
      if (!std) return false;
      clientTakeOnItems(this.world, this.p, U_BUJUK, u.makeIndex, std.name);
      return this.p.useItems[U_BUJUK]?.makeIndex === u.makeIndex;
    },
  };
  private joinPick = (n: number): number => (jamTuning.randomJoin ? this.pick(n) : 0);

  private fighter(brave = this.brave): Fighter {
    const p = this.p;
    const atk = attackPowerRange(p);
    const levelGap = brave ? HIGH_VISIT_GAP : p.level >= 40 ? HIGH_LEVEL_GAP : MAX_LEVEL_GAP;
    return {
      dc: { lo: atk.lo, hi: atk.hi }, ac: p.ac, maxHp: p.maxHp, speed: this.env.speed, level: p.level, magic: atk.magic,
      levelGap,
    };
  }

  /**
   * What a spot is worth to this bot: exp per second, or drop value for money hunters. The map expRate (幻境 x2) is not
   * counted (user decision 2026-11-27): with it nearly every level 30+ bot went to 幻境.
   */
  private spotRate = (f: Fighter, m: Monster['def']): number => {
    const exp = expRate(f, m);
    return this.pers.focus === 'money'
      ? goldRate(f, m, dropValue(this.world.data, m, this.env.dropCache)) + exp * 0.2
      : exp;
  };

  /**
   * Not Delphi (chat/): says a line of `kind` with this bot's facts (chatFacts) and `vars` on a channel; true when it
   * was said (the manager may hold it back, or no fresh line fits).
   */
  say(kind: ChatKind, now: number, vars: Vars = {}, channel: ChatChannel = 'say', to: string | null = null, reply = false): boolean {
    return this.env.chat(this.p, now, channel, (place) => {
      const all = { ...this.chatFacts(now), ...vars };
      const text = this.talker.line(kind, all, this.chatPick, place, now);
      return text === null ? null : { text, kind, vars: all };
    }, to, reply) !== null;
  }

  /** Not Delphi: what is true about this bot now, for chat lines (lines.ts lists the variables). */
  private chatFacts(now: number): Record<string, string | number | undefined> {
    const p = this.p;
    const maps = this.world.data.mapInfo.maps;
    const hour = new Date(this.env.clock?.() ?? Date.now()).getHours();
    const kill = this.lastKill !== null && now - this.lastKill.at < LAST_KILL_MS ? this.lastKill.name : undefined;
    const castle = this.world.castleMgr.ownGuild;
    return {
      here: maps.get(p.envir.name)?.title,
      level: p.level,
      next: p.level + 1 + this.chatPick(3),
      mon: kill,
      gold: p.gold >= 10_000 ? Math.floor(p.gold / 10_000) : undefined,
      castle: castle !== '' ? castle : undefined,
      town: maps.get(this.town().map)?.title,
      time: hour,
      tod: hour < 5 ? '夜深了' : hour < 11 ? '早上好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : hour < 23 ? '晚上好' : '夜深了',
      askMap: this.env.askMapTitle?.(this.chatPick),
      hp: p.maxHp > 0 ? Math.round((100 * p.hp) / p.maxHp) : undefined,
      guild: this.world.guildMgr.guildOfPlayer(p.name)?.guild.name,
    };
  }

  private setMode(m: BotMode, now: number, vars: Record<string, string | number> = {}): void {
    if (this.mode === m) return;
    this.mode = m;
    this.path = [];
    this.pathTo = null;
    this.target = null;
    this.shop = null;
    if (m === 'hunt' || m === 'town' || m === 'travel') this.say(m, now, vars);
  }

  /** Stands still for the plan's time (a hit ends it); then goes back to the mode it had. */
  private startIdle(plan: IdlePlan, now: number): void {
    this.idleBack = this.mode;
    this.mode = 'idle';
    this.idleKind = plan.kind;
    this.idleUntil = now + plan.ms;
    this.path = [];
    this.pathTo = null;
    this.target = null;
    if (plan.kind === 'afk' && this.chatPick(3) === 0) this.say('afk', now);
  }

  /** One decision. Called a few times a second by the manager; does nothing while an action is queued. */
  think(now: number): void {
    const p = this.p;
    if (p.death || p.ghost) {
      if (this.mode !== 'dead') {
        this.mode = 'dead';
        this.p.botState = 0;
        this.setSector(null);
        this.say('dead', now);
      }
      return;
    }
    if (this.mode === 'dead') this.mode = 'hunt';
    // 怪物攻城: back to the defence after it revives, finishes shopping or wakes up.
    if (this.defendTown !== null && (this.mode === 'hunt' || this.mode === 'travel' || this.mode === 'idle')) {
      if (this.world.monsterSiege.running()) this.enterDefend(now);
      else this.defendTown = null;
    }
    if (p.bag.length !== this.lastBagCount) {
      if (p.bag.length > this.lastBagCount) {
        this.lootTalk(p.bag.slice(this.lastBagCount), now);
        const worn = this.wearBest();
        if (worn.length > 0 && this.chatPick(3) === 0) this.say('gear', now, { item: worn[worn.length - 1] });
      }
      this.lastBagCount = p.bag.length;
    }
    this.eventTalk(now);
    if (p.level !== this.lastLevel) {
      if (p.level > this.lastLevel) this.say(p.level % 10 === 0 ? 'levelBig' : 'level', now, { level: p.level });
      // Viewers update the level over its HP bar (SM_TURN carries it).
      this.world.sendRef(p, actorMessage(SM_TURN, p));
      this.lastLevel = p.level;
      // Do not U-turn out of a dungeon mid-commute just because an en-route kill triggered a level-up.
      if (this.spotReached || isOpenMap(p.envir.name)) this.spotAt = Number.NEGATIVE_INFINITY;
      this.wearBest();
    }
    if (p.queue.length > 0) return;
    if (this.drink(now)) return;
    if (this.drinkMp(now)) return;
    // Always grab any lootable gold/item directly underfoot (0 turn delay, even during combat or travel).
    const underfoot = p.envir.itemsAt(p.x, p.y).find((it) => this.canLoot(it, now));
    if (underfoot) {
      p.envir.moveItemToFront(underfoot);
      pickUp(this.world, p, now);
    }
    if (this.mode === 'idle') {
      // A hit, low HP or a siege of its guild ends the break.
      const siege = this.world.castleMgr.underWar && nextErrand(this.guildFacts())?.kind === 'siege';
      if (now < this.idleUntil && now - p.struckTick > IDLE_WAKE_MS && !this.needTown() && !siege) {
        // Looks around now and then.
        if (this.pick(100) < 2) p.enqueue(CM_TURN, p.x, p.y, this.pick(8), now);
        return;
      }
      if (this.idleKind === 'afk' && this.chatPick(2) === 0) this.say('back', now);
      this.mode = this.idleBack;
    }
    if (this.mode !== 'town' && this.mode !== 'shop') {
      this.trimBag(now);
      if (this.needTown()) {
        this.say(p.hp < p.maxHp * FLEE_AT ? 'flee' : p.bag.length >= MAX_BAG_ITEMS - BAG_FREE ? 'bagFull'
          : this.hpPotionCount() === 0 ? 'noPotion' : 'town', now);
        this.mode = 'town';
        this.setSector(null);
        this.path = [];
        this.pathTo = null;
        this.target = null;
        return;
      }
    }
    if ((this.mode === 'hunt' || this.mode === 'travel') && now >= this.nextIdleCheck) {
      this.nextIdleCheck = now + IDLE_CHECK_MS + this.pick(IDLE_CHECK_EXTRA_MS);
      // No break with a guild errand waiting (a siege, a sign-up): those come first.
      const plan = this.target === null && now - p.struckTick > IDLE_WAKE_MS && nextErrand(this.guildFacts()) === null
        ? nextIdle(this.pers.focus, inSafeZone(p, this.world), false, this.pick) : null;
      if (plan) {
        this.startIdle(plan, now);
        this.syncBotState();
        return;
      }
    }
    if (now >= this.nextIdleChat) {
      const talk = this.pers.talk;
      // Much more chatty (user decision 2026-11-27): was 30-90 s chatty, 2-6 min others.
      this.nextIdleChat = now + (talk === 'chatty' ? 8_000 + this.chatPick(12_000) : talk === 'normal' ? 20_000 + this.chatPick(40_000) : 60_000 + this.chatPick(120_000));
      const chatMode = this.mode === 'hunt' || this.mode === 'travel' || this.mode === 'idle';
      const member = this.world.guildMgr.guildOfPlayer(p.name);
      // Not Delphi (chat/): guild chat 1 in 10 idle lines (was 1 in 4, 57% of all bot chat, user request 2026-12-02).
      if (chatMode && member && this.chatPick(10) === 0) {
        this.say('guildChat', now, {}, 'guild');
      } else if (chatMode && this.chatPick(1000) < IDLE_CHAT_CHANCE[talk] * 1000 && !this.redTalk(now)) {
        this.idleTalk(member?.rankNo === 1 ? member.guild.name : null, now);
      }
    }
    if (this.mode === 'defendMonsterSiege' && now >= this.siegeTalkAt) {
      this.siegeTalkAt = now + SIEGE_TALK_MS + this.chatPick(SIEGE_TALK_MS);
      const boss = p.envir.objectsInRange(p.x, p.y, 10)
        .find((o) => o instanceof Monster && o.isSiegeMonster && !o.death && BOSS_NAMES.has(o.def.name)) as Monster | undefined;
      if (this.chatPick(3) === 0) this.say('siegeWave', now, { boss: boss?.def.name });
    }
    if ((this.mode === 'hunt' || this.mode === 'travel') && now >= this.nextGuildThink) {
      this.nextGuildThink = now + GUILD_THINK_MS + this.pick(GUILD_THINK_MS);
      const e = nextErrand(this.guildFacts());
      if (e) {
        this.startErrand(e, now);
        return;
      }
    }
    switch (this.mode) {
      case 'hunt':
      case 'travel':
        this.hunt(now);
        break;
      case 'guild':
        this.doErrand(now);
        break;
      case 'siege':
        this.doSiege(now);
        break;
      case 'defendMonsterSiege':
        this.doDefendSiege(now);
        break;
      case 'town':
        this.goTown(now);
        break;
      case 'shop':
        this.doShop(now);
        break;
      default:
    }
    this.syncBotState();
  }

  // ---- guild and siege -------------------------------------------------------------------------------------------

  /** What guilds.ts nextErrand needs to know. */
  guildFacts(): GuildFacts {
    const p = this.p;
    const gm = this.world.guildMgr;
    const cm = this.world.castleMgr;
    const mem = gm.guildOfPlayer(p);
    const g = mem?.guild ?? null;
    const key = g?.name.toLowerCase() ?? '';
    const isChief = g !== null && gm.isChief(p);
    const warGuilds = new Set<string>();
    if (cm.underWar) {
      for (const k of cm.activeAttackGuilds) warGuilds.add(k);
      if (cm.ownGuild) warGuilds.add(cm.ownGuild.toLowerCase());
    }
    let chiefNear: string | null = null;
    if (!g) {
      let best = JOIN_LOOK + 1;
      for (const o of p.envir.objectsInRange(p.x, p.y, JOIN_LOOK)) {
        if (!(o instanceof Player) || !o.bot || o.death || !gm.isChief(o)) continue;
        const og = gm.guildOfPlayer(o)?.guild;
        if (!og || gm.memberCount(og) >= BOT_GUILD_MAX) continue;
        const d = cheb(p.x, p.y, o.x, o.y);
        if (d < best) {
          best = d;
          chiefNear = o.name;
        }
      }
    }
    const rivals = isChief && g
      ? gm.list().filter((o) => o !== g && !g.allies.has(o.name.toLowerCase())).map((o) => o.name)
      : [];
    return {
      name: p.name, pers: this.pers, level: p.level, gold: p.gold, guild: g?.name ?? null, isChief,
      members: g ? gm.memberCount(g) : 0, castleOwner: cm.ownGuild, underWar: cm.underWar, warGuilds,
      signedUp: g !== null && cm.attackers.some((a) => a.guildName.toLowerCase() === key),
      atWarWith: g?.wars.size ?? 0, rivals, chiefNear, pick: this.pick,
    };
  }

  private startErrand(e: Errand, now: number): void {
    this.setMode(e.kind === 'siege' ? 'siege' : 'guild', now);
    this.errand = e;
    this.errandSince = now;
    if (e.kind === 'build') this.say('guildBuild', now);
    else if (e.kind === 'join') this.say('guildJoin', now, { chief: e.chief });
    else if (e.kind === 'signup') this.say('signup', now);
    else if (e.kind === 'siege') this.say('siege', now);
  }

  private endErrand(now: number): void {
    this.errand = null;
    this.foe = null;
    this.siegeCareScanAt = 0;
    this.siegePreyNear = 0;
    this.siegePalaceRetryAt = 0;
    this.p.attackMode = HAM_PEACE;
    this.mode = 'hunt';
    this.path = [];
    this.pathTo = null;
    this.target = null;
    this.nextGuildThink = now + GUILD_THINK_MS;
  }

  /** Walks to the 国王 NPC (build, war, sign-up) or to a chief (join), then does it. */
  private doErrand(now: number): void {
    const p = this.p;
    const e = this.errand;
    const gm = this.world.guildMgr;
    if (!e || now - this.errandSince > ERRAND_MS) {
      this.endErrand(now);
      return;
    }
    if (e.kind === 'join') {
      const chief = this.world.findPlayer(e.chief);
      if (!chief || chief.death || chief.envir !== p.envir || gm.guildOfPlayer(p) || !gm.isChief(chief)) {
        this.endErrand(now);
        return;
      }
      if (cheb(p.x, p.y, chief.x, chief.y) <= 2) {
        // ClientGuildAddMember: the chief adds a player within 2 cells who allows guilds.
        p.allowGuild = true;
        gm.addMember(chief, p.name);
        if (gm.guildOfPlayer(p)) this.env.brainOf(chief)?.welcome(p.name, now);
        this.endErrand(now);
        return;
      }
      if (this.walkTo({ map: chief.envir.name, x: chief.x, y: chief.y, near: 1 }, now) === 'fail') this.endErrand(now);
      return;
    }
    const r = this.walkTo({ ...KING_NPC, near: 3 }, now);
    if (r === 'moving') return;
    if (r === 'arrived') {
      if (e.kind === 'build') {
        const name = makeGuildName(this.world.rng, (n) => gm.getGuild(n) !== undefined);
        const res = name ? gm.buildGuild(p, name, now, BOT_GUILD_COST) : null;
        if (res?.ok) this.say('guildBuilt', now, { guild: res.guild.name });
      } else if (e.kind === 'signup') {
        // Not Delphi: a bot chief pays BOT_SIEGE_GOLD instead of a 祖玛头像 (castle.ts @requestcastlewarnow).
        const mem = gm.guildOfPlayer(p);
        const cm = this.world.castleMgr;
        if (mem && gm.isChief(p) && p.gold >= BOT_SIEGE_GOLD && mem.guild.name.toLowerCase() !== cm.ownGuild.toLowerCase()
          && cm.registerAttacker(mem.guild.name)) {
          p.gold -= BOT_SIEGE_GOLD;
          this.say('signedUp', now);
          gm.chat(p, `已申请攻打沙巴克（${cm.signUpDate()} 20:00），兄弟们准备！`);
        }
      } else if (e.kind === 'war') {
        if (gm.declareWar(p, e.guild).ok) this.say('guildWar', now, { guild: e.guild });
      }
    }
    this.endErrand(now);
  }

  /** A chief bot greets a new member in the guild chat. */
  welcome(name: string, now: number): void {
    this.say('guildWelcome', now, { name }, this.chatPick(2) === 0 ? 'guild' : 'say');
  }

  /** Not Delphi (chat/): a rare drop is always news; plain loot now and then. */
  private lootTalk(items: readonly UserItem[], now: number): void {
    let rare: string | null = null;
    let plain: string | null = null;
    for (const u of items) {
      const std = this.p.stdItem(u.index);
      if (!std || std.name === GOLD_NAME) continue;
      if (std.price >= RARE_DROP_PRICE && std.stdMode !== 0 && std.stdMode !== 31) rare = std.name;
      else plain = std.name;
    }
    if (rare !== null) this.say('rareDrop', now, { item: rare });
    else if (plain !== null && this.chatPick(40) === 0) this.say('loot', now, { item: plain });
  }

  /**
   * Not Delphi (chat/): lines for things that happen to the bot: a close call (HP below CLOSE_CALL_LOW, then safe), a
   * map it has not seen this session, a skill that levelled up.
   */
  private eventTalk(now: number): void {
    const p = this.p;
    if (p.hp < p.maxHp * CLOSE_CALL_LOW) this.lowHpAt = now;
    else if (this.lowHpAt > 0 && p.hp > p.maxHp * CLOSE_CALL_SAFE) {
      this.lowHpAt = 0;
      if (this.chatPick(2) === 0) this.say('closeCall', now);
    }
    const map = p.envir.name;
    if (!this.mapsSeen.has(map)) {
      const first = this.mapsSeen.size === 0;
      this.mapsSeen.add(map);
      if (!first && !isOpenMap(map) && this.chatPick(5) === 0) this.say('newMap', now);
    }
    let sum = 0;
    for (const m of p.magics) sum += m.level;
    if (this.skillSum >= 0 && sum > this.skillSum && p.magics.length > 0) {
      const up = p.magics.reduce((a, b) => (b.level >= a.level ? b : a));
      const name = [...this.world.data.magicByName.values()].find((d) => d.id === up.id)?.name;
      if (this.chatPick(3) === 0) this.say('skillUp', now, { skill: name });
    }
    this.skillSum = sum;
  }

  /** Not Delphi (chat/): this bot killed `m` (BotManager listens to World.killListeners). */
  onKill(m: Monster, now: number): void {
    this.lastKill = { name: m.def.name, at: now };
    if (BOSS_NAMES.has(m.def.name)) this.say('bossKill', now, { boss: m.def.name });
    else if (this.chatPick(60) === 0) this.say('kill', now);
  }

  /** Not Delphi (chat/): a 红名 player near the bot is worth a warning (once per RED_SEEN_MS). */
  private redTalk(now: number): boolean {
    if (now < this.redSeenAt) return false;
    const p = this.p;
    const red = p.envir.objectsInRange(p.x, p.y, 10).find((o) => o instanceof Player && o !== p && !o.death && pkLevel(o.pkPoint) >= 2);
    if (!red) return false;
    this.redSeenAt = now + RED_SEEN_MS;
    return this.say('redSeen', now, { name: red.name });
  }

  /**
   * Not Delphi (chat/): one idle line. The kind depends on the bot: questions (the route to a map, a party), a
   * greeting by the time of day, newbie or veteran talk, its focus (level, money, gear), and now and then a shout
   * (a trade line, or a chief recruiting for its guild `chiefOf`).
   */
  private idleTalk(chiefOf: string | null, now: number): void {
    const p = this.p;
    const roll = this.chatPick(100);
    if (chiefOf !== null && roll < 4) {
      this.say('recruit', now, { guild: chiefOf }, 'shout');
      return;
    }
    if (this.pers.focus === 'money' && roll < 7) {
      const items = p.bag.map((u) => p.stdItem(u.index)).filter((s) => s !== undefined && s.price >= 1000);
      this.say('trade', now, { item: items.length > 0 ? items[this.chatPick(items.length)]!.name : undefined }, 'shout');
      return;
    }
    const kind: ChatKind = roll < 13 ? 'askRoute' : roll < 19 ? 'askParty' : roll < 24 ? 'greet'
      : p.level < 30 && roll < 40 ? 'idleNewbie' : p.level >= 45 && roll < 34 ? 'idleVeteran'
        : this.pers.talk === 'chatty' && roll < 70 ? 'idleChatty'
          : roll < 85 ? (this.pers.focus === 'level' ? 'idleLevel' : this.pers.focus === 'money' ? 'idleMoney' : 'idleGear')
            : 'idle';
    this.say(kind, now);
  }

  /**
   * A player this bot fights for its guild: a guild war enemy (anywhere outside safe zones) or, during the siege in
   * the castle area, a member of another fighting guild that is not an ally. Null = none in view.
   */
  private guildFoe(siege: boolean): Player | null {
    const p = this.p;
    const gm = this.world.guildMgr;
    const cm = this.world.castleMgr;
    const cur = this.foe;
    const near = (o: Player): boolean => !o.death && !o.ghost && o.envir === p.envir && cheb(p.x, p.y, o.x, o.y) <= LOOK;
    if (cur && near(cur) && !inSafeZone(cur, this.world)) return cur;
    const now = this.world.lastTickTime;
    if (now < this.foeScanAt) return null;
    this.foeScanAt = now + FOE_SCAN_MS;
    let best: Player | null = null;
    let bestD = LOOK + 1;
    for (const o of p.envir.objectsInRange(p.x, p.y, LOOK)) {
      if (!(o instanceof Player) || o === p || !near(o) || inSafeZone(o, this.world)) continue;
      const rel = gm.relation(p, o);
      let enemy = rel === 2;
      if (!enemy && siege && rel !== 1 && rel !== 3 && cm.inWarArea(o.envir.name, o.x, o.y)) {
        const og = gm.guildOfPlayer(o)?.guild.name.toLowerCase();
        enemy = og !== undefined && (cm.activeAttackGuilds.has(og) || og === cm.ownGuild.toLowerCase());
      }
      if (!enemy) continue;
      const d = cheb(p.x, p.y, o.x, o.y);
      if (d < bestD) {
        bestD = d;
        best = o;
      }
    }
    this.foe = best;
    return best;
  }

  /** Steps to a free adjacent non-gate cell (used when two bots overlap via pass-through while fighting). */
  private stepAside(now: number): boolean {
    const p = this.p;
    const gates = this.env.gateCells(p.envir.name);
    const start = this.pick(8);
    for (let i = 0; i < 8; i++) {
      const d = (start + i) & 7;
      const nx = p.x + DIR_X[d];
      const ny = p.y + DIR_Y[d];
      if (p.envir.canWalk(nx, ny) && !gates.has(ny * 65536 + nx)) {
        p.enqueue(CM_WALK, nx, ny, d, now);
        return true;
      }
    }
    return false;
  }

  /** One fight step against `foe` (guild attack mode: guild mates and allies are safe). */
  private fightFoe(foe: Player, now: number): boolean {
    const p = this.p;
    p.attackMode = HAM_GUILD;
    if (p.x === foe.x && p.y === foe.y && this.stepAside(now)) return true;
    if (fightStep(p, foe, [foe], now, this.tactics) === 'acted') return true;
    return this.walkTo({ map: p.envir.name, x: foe.x, y: foe.y, near: Math.max(1, wantRange(p) - 1) }, now) === 'moving';
  }

  /** Guild war: a member fights a war enemy it sees while it hunts, until it is hurt. */
  private warFight(now: number): boolean {
    const p = this.p;
    if (p.hp < p.maxHp * PK_GIVE_UP || inSafeZone(p, this.world)) {
      if (this.foe) {
        this.foe = null;
        p.attackMode = HAM_PEACE;
      }
      return false;
    }
    const foe = this.guildFoe(false);
    if (!foe) {
      if (p.attackMode === HAM_GUILD) p.attackMode = HAM_PEACE;
      return false;
    }
    return this.fightFoe(foe, now);
  }

  /**
   * The siege: fight enemies in view, else go to the palace (0150) and hold it. When the closed main door blocks the
   * way on map 3, attackers go straight to break the door without running far A* against every blocked palace gate.
   */
  private doSiege(now: number): void {
    const p = this.p;
    const cm = this.world.castleMgr;
    const key = this.world.guildMgr.guildOfPlayer(p.name)?.guild.name.toLowerCase();
    if (!cm.underWar || !key || !(cm.activeAttackGuilds.has(key) || key === cm.ownGuild.toLowerCase())) {
      this.endErrand(now);
      return;
    }
    p.attackMode = HAM_GUILD;
    const foe = this.guildFoe(true);
    if (foe && this.fightFoe(foe, now)) return;
    if (p.job === JOB_WIZARD || p.job === JOB_TAOIST) {
      if (now >= this.siegeCareScanAt) {
        this.siegeCareScanAt = now + FOE_SCAN_MS;
        this.siegePreyNear = p.envir.objectsInRange(p.x, p.y, 8).some((o) => this.isPrey(o)) ? 1 : 0;
      }
      if (selfCare(p, this.siegePreyNear, now)) return;
    }
    const door = cm.mainDoor;
    const doorOpen = !door || door.death || door.doorOpen;
    if (doorOpen !== this.prevDoorOpen) {
      this.prevDoorOpen = doorOpen;
      this.siegePalaceRetryAt = 0;
      if (doorOpen && this.badGates.size > 0) this.badGates.clear();
    }
    if (!doorOpen && door && door.envir === p.envir && key !== cm.ownGuild.toLowerCase()) {
      if (cheb(p.x, p.y, door.x, door.y) <= 2 && fightStep(p, door, [door], now) === 'acted') return;
      this.walkTo({ map: door.envir.name, x: SABUK_DOOR_POS.x, y: SABUK_DOOR_POS.y, near: 1 }, now);
      return;
    }
    if (now < this.siegePalaceRetryAt) return;
    if (this.walkTo(PALACE, now) === 'fail') {
      this.siegePalaceRetryAt = now + PALACE_RETRY_MS;
    }
  }

  // ---- 怪物攻城 (monster siege) defence -----------------------------------------------------------------------------

  /** Drafted by the manager when a player starts the 怪物攻城: go back to `town` and defend it. */
  draftDefend(town: string, now: number): void {
    this.defendTown = town;
    this.defendBack = this.mode === 'idle' ? this.idleBack : this.mode;
    this.enterDefend(now);
    this.say('defend', now);
  }

  private enterDefend(now: number): void {
    this.setMode('defendMonsterSiege', now);
    this.defendMoved = false;
    this.defendGoal = null;
    this.defendFoe = null;
    this.defendScanAt = 0;
  }

  /** The siege is over (and its monsters are gone): back to what it did before (its hunting spot is kept). */
  private endDefend(now: number): void {
    const back = this.defendBack;
    this.defendTown = null;
    this.defendFoe = null;
    this.defendGoal = null;
    this.setMode(back === 'shop' ? 'town' : back === 'travel' || back === 'town' ? back : 'hunt', now);
  }

  /** The siege monster to fight: the one it fights while it is still near, else the best one in DEFEND_LOOK. */
  private defendTarget(alive: ReadonlySet<Monster>, now: number): Monster | null {
    const p = this.p;
    const ok = (m: Monster): boolean => !m.death && !m.ghost && m.envir === p.envir && cheb(p.x, p.y, m.x, m.y) <= DEFEND_LOOK
      && (this.unreachable.get(m) ?? 0) <= now;
    const cur = this.defendFoe;
    if (cur && ok(cur)) return cur;
    if (now < this.defendScanAt) return null;
    this.defendScanAt = now + DEFEND_SCAN_MS;
    let best: Monster | null = null;
    let bestScore = Infinity;
    for (const m of alive) {
      if (!ok(m)) continue;
      const score = cheb(p.x, p.y, m.x, m.y) - (m.level >= 60 ? DEFEND_BOSS_BONUS : 0);
      if (score < bestScore) {
        bestScore = score;
        best = m;
      }
    }
    this.defendFoe = best;
    return best;
  }

  /**
   * 怪物攻城 defence: teleport back to its town once (like a 回城卷), then fight the siege monsters in view (bosses
   * first) with the normal fight code, and walk the town's patrol points when none is near.
   */
  private doDefendSiege(now: number): void {
    const p = this.p;
    const ms = this.world.monsterSiege;
    const town = ms.cfg.towns.find((t) => t.key === this.defendTown);
    if (!town || !ms.running()) {
      this.endDefend(now);
      return;
    }
    const far = p.envir.name !== town.map || cheb(p.x, p.y, town.center.x, town.center.y) > DEFEND_FAR;
    if (far && !this.defendMoved) {
      this.defendMoved = true;
      if (this.world.spaceMove(p, town.map, town.center.x, town.center.y, now)) {
        this.path = [];
        this.pathTo = null;
        return;
      }
    }
    if (p.envir.name !== town.map) {
      this.walkTo({ map: town.map, x: town.center.x, y: town.center.y, near: 6 }, now);
      return;
    }
    const foe = this.defendTarget(ms.aliveIn(town.key), now);
    if (foe) {
      const around = p.envir.objectsInRange(p.x, p.y, 8).filter((o): o is Monster => o instanceof Monster && o.isSiegeMonster && !o.death);
      if (selfCare(p, around.length, now)) return;
      if (p.x === foe.x && p.y === foe.y && this.stepAside(now)) return;
      if (fightStep(p, foe, around, now, this.tactics) === 'acted') return;
      if (this.walkTo({ map: p.envir.name, x: foe.x, y: foe.y, near: Math.max(1, wantRange(p) - 1) }, now) === 'fail') {
        this.unreachable.set(foe, now + 5_000);
        this.defendFoe = null;
      }
      return;
    }
    if (!this.defendGoal || cheb(p.x, p.y, this.defendGoal.x, this.defendGoal.y) <= 2) {
      this.defendGoal = town.patrol[this.pick(town.patrol.length)] ?? town.center;
    }
    const r = this.walkTo({ map: town.map, x: this.defendGoal.x, y: this.defendGoal.y, near: 2 }, now);
    if (r !== 'moving') this.defendGoal = null;
  }

  // ---- needs -----------------------------------------------------------------------------------------------------

  /** What the bot keeps in the bag: its job's potions (times `share`) and WANT_SCROLLS 地牢逃脱卷. */
  private bagKeep(share: number): BagKeep {
    const w = WANT_POTIONS[this.p.job] ?? WANT_POTIONS[0];
    const hasBundles = this.hpBundles().length > 0 || this.mpBundles().length > 0;
    const bundleReady = hasBundles || this.p.gold >= 2_000;
    const maxLooseHp = w.hp === 0 ? 0 : (bundleReady ? MAX_LOOSE_WITH_BUNDLES : Math.min(w.hp, MAX_LOOSE_POOR));
    const maxLooseMp = w.mp === 0 ? 0 : (bundleReady ? MAX_LOOSE_WITH_BUNDLES : Math.min(w.mp, MAX_LOOSE_POOR));
    return {
      hp: Math.ceil(w.hp * share),
      mp: Math.ceil(w.mp * share),
      scrolls: WANT_SCROLLS,
      maxLooseHp,
      maxLooseMp,
    };
  }

  /** Orders bag items so bundles and strongest loose potions claim the keep budget before weak small bottles. */
  private bagKeepOrder(): UserItem[] {
    const p = this.p;
    const { unbind, stdItems } = this.world.data;
    return [...p.bag].sort((a, b) => {
      const sa = p.stdItem(a.index);
      const sb = p.stdItem(b.index);
      const rank = (s: ReturnType<Player['stdItem']>): number => {
        if (!s) return 0;
        if (isHpBundle(s, unbind, stdItems) || isMpBundle(s, unbind, stdItems)) return 10_000 + s.price;
        if (isHpPotion(s) || isMpPotion(s)) return 1_000 + s.ac + s.mac;
        return 0;
      };
      return rank(sb) - rank(sa);
    });
  }

  /**
   * When a bot's bag fills up or gets heavy while farming, drops up to 6 of its cheapest non-kept loose items
   * (excess small bottles, low-price junk gear, meat) so it keeps farming instead of running back to town early.
   */
  private trimBag(now: number): void {
    const p = this.p;
    const hasBundles = this.hpBundles().length > 0 || this.mpBundles().length > 0;
    const freeReserve = hasBundles ? Math.max(BAG_FREE, BUNDLE_SIZE - 1) : BAG_FREE;
    if (p.bag.length < MAX_BAG_ITEMS - freeReserve && p.weight <= p.maxWeight * 0.88) return;
    const { unbind, stdItems } = this.world.data;
    const kept = { hp: 0, mp: 0, amulets: 0, scrolls: 0, looseHp: 0, looseMp: 0 };
    const keepCap = this.bagKeep(BUNDLE_WANT_MULT);
    const droppable: { u: UserItem; name: string; price: number }[] = [];
    for (const u of this.bagKeepOrder()) {
      const std = p.stdItem(u.index);
      if (!std) continue;
      if (keepInBag(p, u, kept, keepCap, this.keepBook, unbind, stdItems)) continue;
      // Never throw away high-value loot worth selling in town (unless it's a low-value excess loose potion).
      const isLoosePot = isHpPotion(std) || isMpPotion(std);
      if (!isLoosePot && std.price >= JUNK_DROP_MAX_PRICE) continue;
      droppable.push({ u, name: std.name, price: isLoosePot ? std.price : std.price + 50 });
    }
    if (droppable.length === 0) return;
    droppable.sort((a, b) => a.price - b.price);
    for (let i = 0; i < droppable.length && i < 6; i++) {
      if (p.bag.length < MAX_BAG_ITEMS - freeReserve - 2 && p.weight <= p.maxWeight * 0.8) break;
      clientDropItem(this.world, p, droppable[i].u.makeIndex, droppable[i].name, now);
    }
  }

  private scrolls(): UserItem[] {
    return this.p.bag.filter((u) => {
      const std = this.p.stdItem(u.index);
      return std !== undefined && isEscapeScroll(std);
    });
  }

  /**
   * Reads a 地牢逃脱卷 when the bot must go back to town from another map: it lands on its home map (a random cell,
   * consume.ts eatUseItems shape 1) and walks to town from there, not back through every floor.
   */
  private escape(now: number): boolean {
    const p = this.p;
    const home = p.home ?? this.world.homePoint;
    if (p.envir.name === home.map || inSafeZone(p, this.world)) return false;
    const s = this.scrolls()[0];
    if (!s) return false;
    clientUseItems(this.world, p, s.makeIndex, now);
    return true;
  }

  /**
   * The potions and bundles in the bag, sorted out once per bag state. Keyed by the bag length and the sum of the
   * items' make indexes, so a use, an unpack, a sell or a buy builds it again. Before, each think walked the bag with
   * these four filters many times (needTown, trimBag, drink, the shop checks).
   */
  private bagMemo: { len: number; sum: number; hp: UserItem[]; mp: UserItem[]; hpB: UserItem[]; mpB: UserItem[] } | null = null;

  private bagFacts(): { hp: readonly UserItem[]; mp: readonly UserItem[]; hpB: readonly UserItem[]; mpB: readonly UserItem[] } {
    const bag = this.p.bag;
    let sum = 0;
    for (const u of bag) sum += u.makeIndex;
    const memo = this.bagMemo;
    if (memo && memo.len === bag.length && memo.sum === sum) return memo;
    const { unbind, stdItems } = this.world.data;
    const m = { len: bag.length, sum, hp: [] as UserItem[], mp: [] as UserItem[], hpB: [] as UserItem[], mpB: [] as UserItem[] };
    for (const u of bag) {
      const std = this.p.stdItem(u.index);
      if (std === undefined) continue;
      if (isHpPotion(std)) m.hp.push(u);
      if (isMpPotion(std)) m.mp.push(u);
      if (isHpBundle(std, unbind, stdItems)) m.hpB.push(u);
      if (isMpBundle(std, unbind, stdItems)) m.mpB.push(u);
    }
    this.bagMemo = m;
    return m;
  }

  private potions(): readonly UserItem[] {
    return this.bagFacts().hp;
  }

  private mpPotions(): readonly UserItem[] {
    return this.bagFacts().mp;
  }

  private hpBundles(): readonly UserItem[] {
    return this.bagFacts().hpB;
  }

  private mpBundles(): readonly UserItem[] {
    return this.bagFacts().mpB;
  }

  /** Total HP potion equivalents carried (loose bottles + 6 per bundle). */
  private hpPotionCount(): number {
    return this.potions().length + this.hpBundles().length * BUNDLE_SIZE;
  }

  /** Total MP potion equivalents carried (loose bottles + 6 per bundle). */
  private mpPotionCount(): number {
    return this.mpPotions().length + this.mpBundles().length * BUNDLE_SIZE;
  }

  /** Unpacks one potion bundle into 6 fresh bottles when bag space allows (consume.ts needs +5 free slots). */
  private unpackBundle(bundle: UserItem | undefined, now: number): boolean {
    if (!bundle || this.p.bag.length + BUNDLE_SIZE - 1 > MAX_BAG_ITEMS) return false;
    const before = this.p.bag.length;
    clientUseItems(this.world, this.p, bundle.makeIndex, now);
    return this.p.bag.length > before;
  }

  /** A caster drinks a MP potion when MP is low, unbinding a MP bundle on demand when loose bottles run out. */
  private drinkMp(now: number): boolean {
    const p = this.p;
    if (p.job === JOB_WARRIOR || p.mp >= p.maxMp * 0.3 || p.incSpell > p.maxMp * 0.3) return false;
    let pot = this.mpPotions()[0];
    if (!pot && this.unpackBundle(this.mpBundles()[0], now)) pot = this.mpPotions()[0];
    if (!pot) return false;
    clientUseItems(this.world, p, pot.makeIndex, now);
    return true;
  }

  /** May the bot read this book now (its job, its level, not learned yet)? */
  private readable = (name: string): boolean => {
    const def = this.world.data.magicByName.get(name);
    const p = this.p;
    return def !== undefined && (def.job === p.job || def.job === 99) && def.needLevel[0] <= p.level && !p.getMagic(def.id)
      && def.id <= 33;
  };

  /** Should the bot keep this book in its bag (its job and not learned yet, including future-level books)? */
  private keepBook = (name: string): boolean => {
    const def = this.world.data.magicByName.get(name);
    const p = this.p;
    return def !== undefined && (def.job === p.job || def.job === 99) && !p.getMagic(def.id) && def.id <= 33;
  };

  private needTown(): boolean {
    const p = this.p;
    const hpCount = this.hpPotionCount();
    if (hpCount === 0 && p.hp < p.maxHp * FLEE_AT) return true;
    const hasBundles = this.hpBundles().length > 0 || this.mpBundles().length > 0;
    // Keep at least 5 free slots when carrying bundles so unbindBundle (+5 net slots) always succeeds.
    const freeReserve = hasBundles ? Math.max(BAG_FREE, BUNDLE_SIZE - 1) : BAG_FREE;
    if (p.bag.length >= MAX_BAG_ITEMS - freeReserve || p.weight > p.maxWeight * 0.9) return true;
    // Out of potions with gold to buy some (a level-1 bot has none: it hunts the weak monsters without).
    // On the way to a far spot a restock trip waits until the bot is there: else a long trip (D2001 -> D2003..D2010)
    // ends in town again and again. Low HP, a full bag and a broken weapon still send it home.
    const onTheWay = this.spot !== null && !this.spotReached;
    const shopAgain = !onTheWay && this.world.lastTickTime - this.shopDoneAt >= TOWN_AGAIN_MS;
    if (hpCount === 0 && p.level >= 5 && p.gold >= 300 && shopAgain) return true;
    // Not Delphi (user decision 2026-12-02): a wizard never fights with its weapon. With no MP for a spell and no MP
    // potion left it goes back at once (not after TOWN_AGAIN_MS, also on the way); 30 s after a shop visit at least.
    if (wizardOutOfMana(p) && this.mpPotionCount() === 0 && p.gold >= 300
      && this.world.lastTickTime - this.shopDoneAt >= 30_000) return true;
    // A caster lives on MP: out of MP potions it goes back too.
    if (p.job !== JOB_WARRIOR && this.mpPotionCount() === 0 && p.level >= 5 && p.gold >= 300 && shopAgain) return true;
    const weapon = p.useItems[1];
    if (weapon !== null && weapon.dura <= 0) return true;
    // Not Delphi: no 地牢逃脱卷 left and passing a town (also on the way to a far spot): a short stop to buy some, so
    // the next far move or town trip does not walk back through every floor.
    return p.gold >= 1000 && this.world.lastTickTime - this.shopDoneAt >= TOWN_AGAIN_MS && this.nearTownPoint()
      && this.scrolls().length === 0;
  }

  /** True when the bot is within SCROLL_STOP_RANGE of a town safe point on its map. */
  private nearTownPoint(): boolean {
    const p = this.p;
    for (const z of DEFAULT_SAFE_ZONES) {
      if (z.map === p.envir.name && cheb(p.x, p.y, z.x, z.y) <= SCROLL_STOP_RANGE) return true;
    }
    return false;
  }

  /** Drinks a HP potion when HP is low, unbinding a HP bundle on demand when loose bottles run out. */
  private drink(now: number): boolean {
    const p = this.p;
    if (p.hp >= p.maxHp * DRINK_AT || p.incHealth > p.maxHp * 0.3) return false;
    let pot = this.potions()[0];
    if (!pot && this.unpackBundle(this.hpBundles()[0], now)) pot = this.potions()[0];
    if (!pot) return false;
    clientUseItems(this.world, p, pot.makeIndex, now);
    return true;
  }

  /** Puts on every bag item that makes the bot stronger. */
  wearBest(): string[] {
    const p = this.p;
    const worn: string[] = [];
    for (let guard = 0; guard < 12; guard++) {
      let best: { u: UserItem; where: number; gain: number; name: string } | null = null;
      for (const u of p.bag) {
        const std = p.stdItem(u.index);
        if (!std) continue;
        const up = upgradeFor(p, std, u.dura);
        if (up && (!best || up.gain > best.gain)) best = { u, where: up.where, gain: up.gain, name: std.name };
      }
      if (!best) break;
      const before = p.useItems[best.where];
      clientTakeOnItems(this.world, p, best.where, best.u.makeIndex, best.name);
      if (p.useItems[best.where] === before) break;
      worn.push(best.name);
    }
    // A taoist wears an amulet in the charm slot (护身符 for 灵魂火符, the summons and the shields).
    if (p.job === 2 && checkAmulet(p, 1, 1) < 0) {
      const a = p.bag.find((u) => {
        const std = p.stdItem(u.index);
        return std !== undefined && isAmulet(std) && u.dura >= 100;
      });
      if (a) clientTakeOnItems(this.world, p, U_BUJUK, a.makeIndex, p.stdItem(a.index)!.name);
    }
    // Books of its job that it may read now.
    for (const u of [...p.bag]) {
      const std = p.stdItem(u.index);
      if (std?.stdMode === 4 && this.readable(std.name)) {
        clientUseItems(this.world, p, u.makeIndex, this.world.lastTickTime);
        if (p.getMagic(this.world.data.magicByName.get(std.name)!.id)) this.say('learn', this.world.lastTickTime, { skill: std.name });
      }
    }
    return worn;
  }

  // ---- hunting ---------------------------------------------------------------------------------------------------

  private reachable = (map: string): boolean => this.env.reachableFrom(this.p.envir.name).has(map);

  private edgeKey(g: RouteEdge): string {
    // Group adjacent duplicate physical gate tiles (e.g. an 18-tile-wide border gate on map 1) into one 16x16 bucket so
    // an unreachable border gate is abandoned in one attempt instead of burning 18 x 150k A* nodes.
    return g.npcTeleport
      ? `${g.srcMap}:${g.sx}:${g.sy}>${g.dstMap}`
      : `${g.srcMap}>${g.dstMap}:${g.sx >> 4}:${g.sy >> 4}`;
  }

  private gateOk(g: RouteEdge): boolean {
    const bad = this.badGates.get(this.edgeKey(g));
    if (bad !== undefined && bad >= this.world.lastTickTime) return false;
    if (!this.world.canEnterMap(g.dstMap)) return false;
    if (g.npcTeleport) {
      if (this.p.level < (g.minLevel ?? 0)) return false;
      if (!this.world.isFreeTeleport && (g.goldCost ?? 0) > this.p.gold) return false;
    }
    return true;
  }

  /** Claims a reachable floor sector for a big spot (`excludeId` skips the sector being left). */
  private claimSector(spot: HuntSpot, now: number, excludeId: string | null): FloorSector | null {
    const p = this.p;
    const ms = this.env.mapSectors(p.envir.name);
    if (!ms || ms.sectors.length === 0) return null;
    const curId = this.sector?.id ?? null;
    const picked = pickSector({
      mapSectors: ms,
      spot,
      here: { x: p.x, y: p.y },
      botName: p.name,
      sectorLoad: (id) => (this.env.sectorLoad.get(id) ?? 0) - (id === curId ? 1 : 0),
      visitedAt: (id) => this.sectorVisited.get(id) ?? Number.NEGATIVE_INFINITY,
      now,
      pick: this.pick,
      excludeId,
    });
    this.setSector(picked, now);
    return picked;
  }

  /** Marks the current sector visited and immediately claims the next unvisited sector on the floor. */
  private rotateSector(spot: HuntSpot, now: number): void {
    const prev = this.sector;
    if (prev) this.sectorVisited.set(prev.id, now);
    // A visit older than SECTOR_COOLDOWN_MS scores like no visit (pickSector), so it can go. Without this the map held
    // every sector the bot ever hunted in: 8 000 bots, 4 400 entries per minute and no end (leak probe 2026-12-11).
    if (this.sectorVisited.size > 32) {
      for (const [id, at] of this.sectorVisited) if (now - at >= SECTOR_COOLDOWN_MS) this.sectorVisited.delete(id);
    }
    this.claimSector(spot, now, prev?.id ?? null);
  }

  /**
   * True when the current floor has more hunters than its monster pool can comfortably feed (>1 bot per 4
   * monsters, minimum 8). Breaks positive-feedback overcrowding on small rooms like Q004 (尸王殿) and D717 (石墓七层).
   * Open maps too (live 2026-12-03: they were never crowded, so a bot that hunted there stayed for good: 苍月岛 held
   * 925 hunters for a room of 38, 盟重省 331 for 1, while 幻境 3/5/8 held 5-8). Only the spots the bot may hunt count.
   */
  private isFloorCrowded(map: string): boolean {
    const localSpots = this.env.spotsOn ? this.env.spotsOn(map) : this.env.spots.filter((s) => s.map === map);
    if (localSpots.length === 0) return false;
    let totalMons = 0;
    let room = 0;
    let totalLoad = 0;
    // spread: only the spots the bot may hunt (盟重省 has room for 100 by its weak monsters, for 1 at Lv 47).
    const minLevel = spotRule.mode === 'spread' ? this.p.level - SPREAD_LOW_GAP : -Infinity;
    for (const s of localSpots) {
      if (s.monster.level < minLevel) continue;
      totalMons += s.count;
      room += spotRoom(s);
      totalLoad += this.env.spotLoad.get(s) ?? 0;
    }
    // No spot the bot may hunt: nothing keeps it here.
    if (totalMons === 0) return true;
    // spread: the floor's room (more on boss and endgame floors, zones.ts spotRoom); exp rule: 1 bot per 4 monsters.
    return totalLoad > Math.max(8, spotRule.mode === 'spread' ? room : totalMons / 4);
  }

  /** Finds a merchant on the bot's current map selling an affordable 地牢逃脱卷 (e.g. Q004 尸王殿小贩). */
  private localEscapeScrollOffer(): { npc: Merchant; makeIndex: number; name: string; price: number } | null {
    const p = this.p;
    let best: { npc: Merchant; makeIndex: number; name: string; price: number } | null = null;
    for (const npc of this.world.merchants.values()) {
      if (npc.envir !== p.envir || !npc.script.perms.buy) continue;
      for (const stack of npc.goodsStacks.values()) {
        const ui = stack.at(-1);
        const std = ui ? p.stdItem(ui.index) : undefined;
        if (!ui || !std || !isEscapeScroll(std)) continue;
        const price = npc.getUserPrice(npc.getUserItemPrice(std, ui));
        if (price > 0 && price <= p.gold && (!best || price < best.price)) {
          best = { npc, makeIndex: ui.makeIndex, name: std.name, price };
        }
      }
    }
    return best;
  }

  /**
   * Walks to a local scroll vendor on a dead-end map (like Q004 尸王殿) and buys a 地牢逃脱卷 so the bot can escape
   * on the next think. Returns true while walking/buying, false if no vendor or gold.
   */
  private buyLocalEscapeScroll(now: number): boolean {
    const p = this.p;
    const offer = this.localEscapeScrollOffer();
    if (!offer) return false;
    if (p.bag.length >= MAX_BAG_ITEMS) {
      this.trimBag(now);
      if (p.bag.length >= MAX_BAG_ITEMS) {
        // Drop the cheapest non-scroll bag item to make 1 slot for the escape scroll.
        const victim = [...p.bag]
          .map((u) => ({ u, std: p.stdItem(u.index) }))
          .filter((x) => x.std !== undefined && !isEscapeScroll(x.std))
          .sort((a, b) => a.std!.price - b.std!.price)[0];
        if (victim?.std) clientDropItem(this.world, p, victim.u.makeIndex, victim.std.name, now);
      }
    }
    if (cheb(p.x, p.y, offer.npc.x, offer.npc.y) > SHOP_NEAR) {
      return this.walkTo({ map: p.envir.name, x: offer.npc.x, y: offer.npc.y, near: SHOP_NEAR }, now) !== 'fail';
    }
    this.world.buyItem(p, offer.npc.id, offer.makeIndex, offer.name);
    return true;
  }

  /**
   * The taste of the next spot pick. On an uncrowded floor a bot picks again only among the spots of that map (同一层);
   * if the floor is overcrowded (e.g. Q004 / D717 / D715), unlock so excess bots move to a less crowded floor.
   */
  private respotTaste(): SpotTaste {
    const p = this.p;
    const map = p.envir.name;
    const t = spotTaste(p.level, (p.home ?? this.world.homePoint).map, this.spot, this.env.caves, p.name, this.env.mapDepth, this.pick, map);
    const stayOnFloor = this.spot !== null && this.spotReached && this.spot.map === map && !this.isFloorCrowded(map);
    return stayOnFloor ? { ...t, only: (s) => s.map === map, prefer: null } : t;
  }

  /**
   * When crossing an intermediate dungeon floor that already has uncrowded fightable spots nearly as good as the bot's
   * target spot, opportunistically settle on this floor (once per floor entry) instead of marching door-to-door.
   */
  private maybeSettleHere(targetSpot: HuntSpot, now: number): boolean {
    const p = this.p;
    const map = p.envir.name;
    if (map === this.checkedFloor) return false;
    this.checkedFloor = map;
    if (isOpenMap(map) || isMazeRoom(map)) return false;
    // Do not intercept bots heading into endgame/幻境 floors so deep 封魔 (D2006-D2013), deep 赤月 (D1004-D10062),
    // deep 牛魔 (D2075-D2079), and deep 幻境 (H005-H010) actually fill up instead of stopping on floor 1.
    // Boss floors (zones.ts BOSS_FLOORS) too: bots going there should arrive.
    if (isEndgameRegion(targetSpot.map) || /^H0\d\d$/i.test(targetSpot.map) || mapFlags(targetSpot.map).boss) return false;
    const localSpots = this.env.spotsOn ? this.env.spotsOn(map) : this.env.spots.filter((s) => s.map === map);
    if (localSpots.length === 0) return false;
    const f = this.fighter();
    const targetRate = this.spotRate(f, targetSpot.monster);
    if (targetRate <= 0) return false;
    const minRate = targetRate * SETTLE_MIN_RATIO;
    const load = this.env.spotLoad;
    let best: HuntSpot | null = null;
    let bestScore = -1;
    for (const s of localSpots) {
      if ((this.badSpots.get(s) ?? 0) > now) continue;
      const r = this.spotRate(f, s.monster);
      if (r < minRate) continue;
      const curLoad = load.get(s) ?? 0;
      const cap = Math.max(2, s.count / 3);
      if (curLoad >= cap) continue;
      const score = r / (1 + curLoad / Math.max(1, s.count / 4));
      if (score > bestScore) {
        bestScore = score;
        best = s;
      }
    }
    if (!best || this.pick(100) >= SETTLE_PCT) return false;
    this.setSpot(best);
    this.resetSpotClock(now);
    this.setMode('hunt', now);
    return true;
  }

  private hunt(now: number): void {
    const p = this.p;
    // The respot clock starts when the bot reaches the spot's map: a long trip (D2001 -> D2003..D2010 is 500+ cells)
    // must not end in a new pick halfway. On the way it may take up to TRAVEL_RESPOT_MS.
    if (this.spot && !this.spotReached && p.envir.name === this.spot.map) {
      this.spotReached = true;
      this.resetSpotClock(now);
    }
    const spread = spotRule.mode === 'spread';
    const baseRespotMs = this.spotReached
      ? (this.isFloorCrowded(p.envir.name) ? CROWDED_RESPOT_MS : spread ? SPREAD_RESPOT_MS : RESPOT_MS)
      : TRAVEL_RESPOT_MS;
    const respotMs = baseRespotMs * this.spotJitter;
    const repick = this.spot === null
      ? now >= this.nextPickAt
      : now - this.spotAt > respotMs || !canFight(this.fighter(), this.spot.monster)
        || (spread && this.spot.monster.level < p.level - SPREAD_LOW_GAP);
    if (repick) {
      const reach = this.env.reachableFrom(p.envir.name);
      const home = p.home ?? this.world.homePoint;
      // On a dead-end map with no exit gates (e.g. Q004 尸王殿), bots with a 地牢逃脱卷 (or local scroll vendor) can
      // reach any map reachable from home at +1 hop (escape scroll -> home -> teleporter).
      const canEscapeOut = reach.size <= 1 && (this.scrolls().length > 0 || this.localEscapeScrollOffer() !== null);
      // spread: a bot with a 地牢逃脱卷 is one step from its home map, so a far region does not trap it (封魔殿 D2013 is
      // 14 maps from 盟重 on foot): the hops are the fewer of walking and home + 1.
      const scrollHome = spotRule.mode === 'spread' && !isOpenMap(p.envir.name) && this.scrolls().length > 0;
      const homeReach = canEscapeOut || scrollHome ? this.env.reachableFrom(home.map) : null;
      const taste = this.respotTaste();
      const useBrave = taste.brave === true || (this.brave && this.spot !== null && this.spotReached && this.spot.map === p.envir.name);
      // Lv 35+ bots with bundled potions can run through tougher entrance floors (e.g. D2001 into 封魔殿, D10011 into 赤月深层).
      const passMax = p.level + (useBrave || p.level >= 35 ? ENDGAME_PASS_GAP : MAX_LEVEL_GAP);
      const hops = {
        get: (m: string) => {
          if (m !== p.envir.name && (this.env.passLevel?.(m) ?? 0) > passMax) return undefined;
          const direct = reach.get(m);
          const viaHome = homeReach?.get(m);
          const homeHops = m === home.map && homeReach ? 1 : viaHome !== undefined ? viaHome + 1 : undefined;
          if (direct === undefined) return homeHops;
          return scrollHome && homeHops !== undefined ? Math.min(direct, homeHops) : direct;
        },
      };
      const load = this.env.spotLoad;
      const humans = [...this.world.humans].filter((o) => !o.death); // world.humans: no copy of all 20 000 bots
      const loadOf = (s: HuntSpot): number =>
        ((this.badSpots.get(s) ?? 0) > now ? 1e9 : (load.get(s) ?? 0) - (s === this.spot ? 1 : 0) + BotBrain.humansAt(humans, s));
      // spread: the taste keeps only its hard limits (stay on an uncrowded floor, a brave venture, the home map below
      // ROAM_LEVEL); the lower-dungeon visits and the local-region preference are not needed (the low floors qualify).
      const spreadOnly = taste.brave || p.level < ROAM_LEVEL || (this.spot !== null && this.spotReached && !this.isFloorCrowded(p.envir.name))
        ? taste.only : null;
      const spot = spread
        ? pickSpotSpread(this.env.spots, this.fighter(useBrave), { map: p.envir.name }, (m) => hops.get(m), this.pick, loadOf,
          this.spotRate, spreadBonus(p.level, p.name), spreadOnly)
        : pickSpot(this.env.spots, this.fighter(useBrave), { map: p.envir.name, x: p.x, y: p.y }, (m) => hops.get(m), this.pick,
          loadOf, this.spotRate, taste);
      this.brave = useBrave && spot !== null && spot.monster.level > p.level;
      this.resetSpotClock(now);
      if (spot === null) this.nextPickAt = now + PICK_RETRY_MS + this.pick(PICK_RETRY_EXTRA_MS);
      if (spot === this.spot) this.spotReached = spot !== null && spot.map === p.envir.name;
      if (spot && spot !== this.spot) {
        this.setSpot(spot);
        this.wander = null;
        if (spot.map !== p.envir.name) {
          this.mode = 'hunt';
          this.setMode('travel', now, { map: this.world.data.mapInfo.maps.get(spot.map)?.title ?? spot.map });
        } else if (this.mode !== 'hunt') {
          this.setMode('hunt', now);
        }
      }
    }
    let spot = this.spot;
    if (!spot) return;
    if (p.envir.name !== spot.map) {
      if (this.sector) this.setSector(null);
      const inDungeon = !isOpenMap(p.envir.name);
      if (inDungeon) {
        // Leaving a dungeon for a distant map (or escaping a dead-end map like Q004 with no exit gates): pop 地牢逃脱卷
        // when it is the only way out or strictly shorter than walking out; buy one locally if a scroll vendor is here.
        const home = p.home ?? this.world.homePoint;
        const hopsHere = this.env.reachableFrom(p.envir.name).get(spot.map);
        const hopsHome = this.env.reachableFrom(home.map).get(spot.map);
        const wantEscape = hopsHome !== undefined && (hopsHere === undefined || hopsHome + 1 < hopsHere);
        if (wantEscape) {
          if (this.escape(now)) {
            this.path = [];
            this.pathTo = null;
            this.route = [];
            this.routeTo = '';
            this.dropFar();
            this.lastGreedy = null;
            return;
          }
          // Not Delphi: also when walking out is LOCAL_SCROLL_HOPS or more maps longer (幻境小贩 on H003 and H007).
          if ((hopsHere === undefined || hopsHere - (hopsHome + 1) >= LOCAL_SCROLL_HOPS) && this.buyLocalEscapeScroll(now)) return;
        }
        // Good uncrowded dungeon floor on the way: settle here instead of marching door-to-door for similar monsters.
        if (this.maybeSettleHere(spot, now)) {
          spot = this.spot!;
        }
      }
      if (p.envir.name !== spot.map) {
        if (inDungeon) {
          // Ensure gate-to-gate highways are pre-seeded in PathCache before walking across this floor.
          this.env.mapSectors(p.envir.name);
          // Still crossing to a stronger floor: only fight immediate threats right next to the bot (cheb <= 2) so
          // multi-floor travel finishes quickly instead of stalling for 5+ minutes.
          const around = p.envir.objectsInRange(p.x, p.y, 6).filter((o) => this.isPrey(o));
          if (selfCare(p, around.length, now)) return;
          const h = p.lastHiter;
          if (h && this.isPrey(h) && h.envir === p.envir && cheb(p.x, p.y, h.x, h.y) <= 2 && fightStep(p, h, around, now) === 'acted') return;
        } else {
          // On the open world: pre-seed town-to-dungeon gate highways once (unblocks 5->D2070 牛魔 and 3->0157 祖玛),
          // and hit back a monster that hits the bot from the next cell.
          this.env.seedOpenMap?.(p.envir.name);
          const h = p.lastHiter;
          if (h && this.isPrey(h) && h.envir === p.envir && cheb(p.x, p.y, h.x, h.y) <= 1 && fightStep(p, h, [h], now) === 'acted') return;
        }
        if (this.walkTo({ map: spot.map, x: spot.x, y: spot.y, near: Math.max(3, spot.range) }, now) === 'fail') this.dropSpot(now);
        return;
      }
    }
    if (this.mode === 'travel') this.setMode('hunt', now);

    // Use floor sectoring on wide dungeon floors (including numeric 魔龙 floors 61-66, 611-632).
    // Open-world hub maps (0, 1, 2, 3, 4, 5, 6, 11, 12) already have separate mongen spots and stay on normal spot hunting.
    const big = spot.range >= BIG_SPOT_RANGE && !isOpenMap(spot.map);
    if (big) {
      // Big dungeon floor: claim one reachable off-gate sector and commute straight there before hunting, so bots do
      // not cluster at the entrance or along the gate-to-gate highway.
      if (!this.sector || this.sector.map !== p.envir.name) this.claimSector(spot, now, null);
      const sec = this.sector;
      if (sec) {
        const goal = this.sectorGoal;
        const d = cheb(p.x, p.y, goal.x, goal.y);
        if (d <= SECTOR_ARRIVE) {
          if (this.atSector !== sec) {
            this.atSector = sec;
            this.floorSweeping = true;
            this.sectorDrySince = 0;
            this.sectorPatrolLegs = 0;
          }
        } else if (this.atSector === sec && d > SECTOR_ROAM + 18) {
          // Drifted while chasing monsters: adopt the off-gate sector we are standing in instead of walking back!
          const curMs = this.env.mapSectors(p.envir.name);
          const hereSec = curMs?.sectorAt(p.x, p.y);
          if (hereSec && !hereSec.nearGate) {
            this.setSector(hereSec, now);
            this.atSector = hereSec;
            this.floorSweeping = true;
            this.sectorGoal = { x: p.x, y: p.y };
          } else if (!this.target || this.target.death) {
            this.atSector = null;
            this.sectorLastPos = { x: p.x, y: p.y };
            this.sectorProgressAt = now;
          }
        }
        if (this.atSector !== sec) {
          // Already sweeping deep inside the floor: fight 100% of monsters met while moving to the next room and
          // adopt any off-gate sector that has live prey right away; on initial gate entry, farm ~60% en route.
          const around = p.envir.objectsInRange(p.x, p.y, 8).filter((o) => this.isPrey(o));
          if (selfCare(p, around.length, now)) {
            this.sectorProgressAt = now;
            return;
          }
          if (this.loot(now)) {
            this.sectorProgressAt = now;
            return;
          }
          const enRoute = this.floorSweeping ? this.pickTarget(now) : this.pickCommuteTarget(now);
          if (enRoute) {
            if (this.floorSweeping) {
              const curMs = this.env.mapSectors(p.envir.name);
              const hereSec = curMs?.sectorAt(p.x, p.y);
              if (hereSec && !hereSec.nearGate) {
                this.setSector(hereSec, now);
                this.atSector = hereSec;
                this.sectorGoal = { x: p.x, y: p.y };
              }
            }
            this.sectorProgressAt = now;
            if (fightStep(p, enRoute, around, now) === 'acted') return;
            if (this.walkTo({ map: p.envir.name, x: enRoute.x, y: enRoute.y, near: Math.max(1, wantRange(p) - 1) }, now) === 'fail') {
              this.unreachable.set(enRoute, now + TARGET_MS);
              this.target = null;
            }
            return;
          }
          // walkTo automatically hits any monster blocking the next step and walks through bots.
          // 2-leg commute: use the pre-seeded PathCache highway to the 120x120 hub only when far, peeling off early
          // directly to this bot's own goal cell inside its 40x40 sector so bots fan out into side rooms quickly.
          if (this.sectorLeg === 0 && (d <= SECTOR_HUB_SKIP || cheb(p.x, p.y, sec.hx, sec.hy) <= SECTOR_GOAL_NEAR + 10)) this.sectorLeg = 1;
          const stepRes = this.sectorLeg === 0
            ? this.walkTo({ map: sec.map, x: sec.hx, y: sec.hy, near: SECTOR_GOAL_NEAR }, now)
            : this.walkTo({ map: sec.map, x: goal.x, y: goal.y, near: Math.max(1, SECTOR_ARRIVE - 2) }, now);
          if (stepRes === 'fail') {
            this.rotateSector(spot, now);
            return;
          }
          // Track actual cell progress (never penalize maze detours or farSearch budget waits).
          if (this.farSearch !== null) {
            this.sectorProgressAt = now;
          } else if (cheb(p.x, p.y, this.sectorLastPos.x, this.sectorLastPos.y) >= 4) {
            this.sectorLastPos = { x: p.x, y: p.y };
            this.sectorProgressAt = now;
          } else if (now - this.sectorProgressAt > SECTOR_STUCK_MS) {
            this.rotateSector(spot, now);
          }
          return;
        }
      }
    } else {
      // Small spot: walk within range + 20 first, then hunt until 15 cells beyond that line.
      const far = cheb(p.x, p.y, spot.x, spot.y) - (Math.max(3, spot.range) + 20);
      if (far <= 0) this.atSpot = spot;
      else if (far > 15) this.atSpot = null;
      if (this.atSpot !== spot) {
        const h = p.lastHiter;
        if (h && this.isPrey(h) && h.envir === p.envir && cheb(p.x, p.y, h.x, h.y) <= 1 && fightStep(p, h, [h], now) === 'acted') return;
        if (this.walkTo({ map: spot.map, x: spot.x, y: spot.y, near: Math.max(3, spot.range) }, now) === 'fail') this.dropSpot(now);
        return;
      }
    }

    if (this.warFight(now)) return;
    if (this.brawl(now)) return;
    const around = p.envir.objectsInRange(p.x, p.y, 8).filter((o) => this.isPrey(o));
    if (selfCare(p, around.length, now)) {
      if (p.slaves.length > 0 && !this.hadSlaves) this.say('summon', now);
      this.hadSlaves = p.slaves.length > 0;
      return;
    }
    if (this.loot(now)) return;
    const t = this.pickTarget(now);
    if (t) {
      this.sectorDrySince = 0;
      this.sectorPatrolLegs = 0;
      if (fightStep(p, t, around, now, this.tactics) === 'acted') return;
      if (this.walkTo({ map: p.envir.name, x: t.x, y: t.y, near: Math.max(1, wantRange(p) - 1) }, now) === 'fail') {
        this.unreachable.set(t, now + TARGET_MS);
        this.target = null;
      }
      return;
    }

    // Nothing in view (LOOK = 12): on a big floor sector, check local crowd or dry-sector rotation first.
    const sec = big ? this.sector : null;
    if (sec) {
      const localCrowd = p.envir.objectsInRange(p.x, p.y, LOOK).filter((o) => o !== p && o instanceof Player && !o.death).length;
      if (localCrowd >= SECTOR_CROWD_LEAVE) {
        this.rotateSector(spot, now);
        return;
      }
      if (this.sectorDrySince === 0) this.sectorDrySince = now;
      if (now - this.sectorDrySince >= SECTOR_DRY_MS) {
        this.rotateSector(spot, now);
        return;
      }
    }

    // Local patrol inside the claimed sector (or small spot). Rotation is driven by SECTOR_DRY_MS (60 s) and crowd,
    // not a short patrol-leg count that kicked bots out every ~14 s before monsters respawned.
    if (!this.wander || cheb(p.x, p.y, this.wander.x, this.wander.y) <= 2) {
      this.wander = null;
      const cx = sec ? this.sectorGoal.x : spot.x;
      const cy = sec ? this.sectorGoal.y : spot.y;
      const r = sec ? SECTOR_ROAM : Math.max(5, spot.range);
      const step = sec ? SECTOR_PATROL_STEP : WANDER;
      const gates = this.env.gateCells(p.envir.name);
      const x0 = Math.max(cx - r, p.x - step);
      const x1 = Math.min(cx + r, p.x + step);
      const y0 = Math.max(cy - r, p.y - step);
      const y1 = Math.min(cy + r, p.y + step);
      let bestScore = Infinity;
      for (let i = 0; i < 12 && x1 >= x0 && y1 >= y0; i++) {
        const x = x0 + this.pick(x1 - x0 + 1);
        const y = y0 + this.pick(y1 - y0 + 1);
        if (!p.envir.isWalkable(x, y) || gates.has(y * 65536 + x)) continue;
        const crowd = p.envir.objectsInRange(x, y, CROWD_RANGE).filter((o) => o !== p && o instanceof Player && !o.death).length;
        const score = crowd * 10 - cheb(p.x, p.y, x, y) / step;
        if (score < bestScore) {
          bestScore = score;
          this.wander = { x, y };
        }
      }
      if (!this.wander) {
        if (sec) {
          this.rotateSector(spot, now);
          return;
        }
        if (cheb(p.x, p.y, spot.x, spot.y) > r) this.wander = { x: spot.x, y: spot.y };
        else return;
      }
    }
    if (this.walkTo({ map: spot.map, x: this.wander.x, y: this.wander.y, near: 2 }, now) === 'fail') this.wander = null;
  }

  /** Real players hunting on a spot (they count like bots for the crowd of a spot). */
  private static humansAt(humans: readonly Player[], s: HuntSpot): number {
    let n = 0;
    for (const o of humans) if (o.envir.name === s.map && cheb(o.x, o.y, s.x, s.y) <= s.range + 10) n++;
    return n;
  }

  private isPrey(o: Creature): o is Monster {
    if (!(o instanceof Monster) || o.death || o.ghost || o.master) return false;
    return isPreyMonster(o);
  }

  /**
   * A brawler (好战) now and then picks a fight with a weaker player or bot nearby, outside the safe zones (the PK rules
   * of the server apply: red names, PK points). It fights back a player who hits it. It gives up when hurt.
   */
  private brawl(now: number): boolean {
    const p = this.p;
    if (!this.pers.brawler) return false;
    const t = this.pkTarget;
    if (t) {
      const done = t.death || t.ghost || t.envir !== p.envir || cheb(p.x, p.y, t.x, t.y) > LOOK || now - this.pkSince > PK_MS;
      if (done || p.hp < p.maxHp * PK_GIVE_UP) {
        if (t.death) this.say('pkWin', now, { name: t.name });
        else if (p.hp < p.maxHp * PK_GIVE_UP) this.say('pkLose', now);
        this.pkTarget = null;
        p.attackMode = HAM_PEACE;
        return false;
      }
      if (fightStep(p, t, [t], now) === 'acted') return true;
      return this.walkTo({ map: p.envir.name, x: t.x, y: t.y, near: Math.max(1, wantRange(p) - 1) }, now) === 'moving';
    }
    if (p.hp < p.maxHp * 0.7 || inSafeZone(p, this.world)) return false;
    const hitter = p.lastHiter instanceof Player && !p.lastHiter.death ? p.lastHiter : null;
    let pick: Player | null = hitter && cheb(p.x, p.y, hitter.x, hitter.y) <= 8 ? hitter : null;
    if (!pick && this.pick(1000) < PK_CHANCE * 1000) {
      p.attackMode = HAM_ALL;
      for (const o of p.envir.objectsInRange(p.x, p.y, 8)) {
        if (!(o instanceof Player) || o === p || o.death || o.level > p.level + 2) continue;
        if (inSafeZone(o, this.world) || !isProperTarget(p, o, now, this.world)) continue;
        pick = o;
        break;
      }
      if (!pick) p.attackMode = HAM_PEACE;
    }
    if (!pick) return false;
    p.attackMode = HAM_ALL;
    this.pkTarget = pick;
    this.pkSince = now;
    this.say('pk', now, { name: pick.name });
    return true;
  }

  /** En-route target while commuting to a floor sector: fights ~60% of nearby fightable monsters (rolled once each). */
  private pickCommuteTarget(now: number): Monster | null {
    const p = this.p;
    const cur = this.target;
    if (cur && this.isPrey(cur) && cur.envir === p.envir && cheb(p.x, p.y, cur.x, cur.y) <= LOOK && now - this.targetSince < TARGET_MS) {
      return cur;
    }
    this.target = null;
    const f = this.fighter();
    let best: Monster | null = null;
    let bestD = 999;
    for (const o of p.envir.objectsInRange(p.x, p.y, COMMUTE_FARM_LOOK)) {
      if (!this.isPrey(o) || !canFight(f, o.def) || (this.unreachable.get(o) ?? 0) > now) continue;
      if ((this.commuteSkip.get(o) ?? 0) > now) continue;
      const d = cheb(p.x, p.y, o.x, o.y);
      if (d < bestD) {
        bestD = d;
        best = o;
      }
    }
    if (!best) return null;
    if (this.pick(100) >= COMMUTE_FARM_PCT) {
      this.commuteSkip.set(best, now + COMMUTE_SKIP_MS);
      return null;
    }
    this.target = best;
    this.targetSince = now;
    return best;
  }

  /** The monster that hits the bot, the current target, or the nearest monster it can fight. */
  private pickTarget(now: number): Monster | null {
    const p = this.p;
    const hitter = p.lastHiter;
    if (hitter && this.isPrey(hitter) && hitter.envir === p.envir && cheb(p.x, p.y, hitter.x, hitter.y) <= LOOK) {
      if (this.target !== hitter) this.targetSince = now;
      this.target = hitter;
      return hitter;
    }
    const cur = this.target;
    if (cur && this.isPrey(cur) && cur.envir === p.envir && now - this.targetSince < TARGET_MS) return cur;
    if (cur) this.unreachable.set(cur, now + TARGET_MS);
    const f = this.fighter();
    let best: Monster | null = null;
    let bestD = 999;
    for (const o of p.envir.objectsInRange(p.x, p.y, LOOK)) {
      if (o === cur || !this.isPrey(o) || !canFight(f, o.def) || (this.unreachable.get(o) ?? 0) > now) continue;
      const d = cheb(p.x, p.y, o.x, o.y);
      if (d < bestD) {
        bestD = d;
        best = o;
      }
    }
    this.target = best;
    this.targetSince = now;
    return best;
  }

  /** True when the bot can legally pick up `it` (own, ownerless, owner-lock expired, or owner left) and carry it. */
  private canLoot(it: MapItem, now: number): boolean {
    const p = this.p;
    if (it.dropper === p) return false;
    const ownerFree =
      it.owner === null ||
      it.owner === p ||
      now - it.dropTick > FLOOR_ITEM_OWNER_MS ||
      (it.owner as { ghost?: boolean }).ghost === true;
    if (!ownerFree) return false;
    if (it.name === GOLD_NAME) return p.gold + it.count <= HUMAN_MAX_GOLD;
    const std = it.item ? p.stdItem(it.item.index) : undefined;
    if (std === undefined || p.weight + std.weight > p.maxWeight) return false;
    // Not Delphi: the last bag slot is kept for gear the bot will wear (more gear drops, user decision 2026-12-03).
    if (p.bag.length >= MAX_BAG_ITEMS - 1) return p.bag.length < MAX_BAG_ITEMS && upgradeFor(p, std, it.item!.dura) !== null;
    return true;
  }

  /** Walks onto items that the bot may pick up (own, ownerless, or expired drops from others) and picks them up. */
  private loot(now: number): boolean {
    const p = this.p;
    const here = p.envir.itemsAt(p.x, p.y).find((it) => this.canLoot(it, now));
    if (here) {
      p.envir.moveItemToFront(here);
      p.enqueue(CM_PICKUP, p.x, p.y, 0, now);
      return true;
    }
    // Defer walking over to nearby drops only while a close monster is actively hitting the bot right now.
    const activelyHit =
      p.lastHiter !== null &&
      !p.lastHiter.death &&
      p.lastHiter.envir === p.envir &&
      this.isPrey(p.lastHiter) &&
      now - p.struckTick < 4_000 &&
      cheb(p.x, p.y, p.lastHiter.x, p.lastHiter.y) <= 6;
    if (activelyHit) return false;
    let best: Cell | null = null;
    let bestD = 999;
    // Not Delphi: never an item on a gate cell. Stepping on it is a map move: live 2026-12-03, bots went 幻境六层
    // H006 -> H007 -> H006 for ever after a drop on the H006 tunnel gate (83,25), 10-24 of them at a time.
    const gates = this.env.gateCells(p.envir.name);
    for (const it of p.envir.itemsInRange(p.x, p.y, LOOK)) {
      if (gates.has(it.y * 65536 + it.x) || !this.canLoot(it, now)) continue;
      const d = cheb(p.x, p.y, it.x, it.y);
      if (d < bestD) {
        bestD = d;
        best = { x: it.x, y: it.y };
      }
    }
    if (!best) return false;
    return this.walkTo({ map: p.envir.name, x: best.x, y: best.y, near: 0 }, now) === 'moving';
  }

  // ---- town and shops --------------------------------------------------------------------------------------------

  /** The town to go back to: the nearest reachable safe zone by map hops (prefers home on ties). */
  private town(): Goal {
    const p = this.p;
    const home = p.home ?? this.world.homePoint;
    const hops = this.env.reachableFrom(p.envir.name);
    let best: { map: string; x: number; y: number } = home;
    let bestHops = home.map === p.envir.name ? 0 : (hops.get(home.map) ?? Infinity);
    for (const z of DEFAULT_SAFE_ZONES) {
      // Skip red-name town (map 3 red home) unless already there or home.
      if (z.map === '3' && z.x > 600) continue;
      const h = z.map === p.envir.name ? 0 : (hops.get(z.map) ?? Infinity);
      if (h < bestHops) {
        bestHops = h;
        best = z;
      }
    }
    return { map: best.map, x: best.x, y: best.y, near: 6 };
  }

  private goTown(now: number): void {
    if (this.escape(now)) {
      this.path = [];
      this.pathTo = null;
      return;
    }
    const goal = this.town();
    // Not Delphi: no scroll, but a vendor here sells one and town is LOCAL_SCROLL_HOPS or more maps away: buy it.
    if (this.p.envir.name !== goal.map && (this.env.reachableFrom(this.p.envir.name).get(goal.map) ?? 0) >= LOCAL_SCROLL_HOPS
      && this.buyLocalEscapeScroll(now)) {
      return;
    }
    const r = this.walkTo(goal, now);
    if (r === 'fail' && this.p.envir.name !== goal.map && this.buyLocalEscapeScroll(now)) {
      return;
    }
    if (r === 'arrived' || r === 'fail') {
      // Never enter 'shop' mode inside a dungeon with no merchants if walkTo(town) failed.
      const enterShop = r === 'arrived' || (this.p.envir.name === goal.map && this.merchants().length > 0);
      this.mode = enterShop ? 'shop' : 'hunt';
      this.shopTown = enterShop ? { map: this.p.envir.name, x: this.p.x, y: this.p.y, near: 6 } : null;
      this.shop = null;
      this.shopSkipNpcs.clear();
      this.path = [];
      this.pathTo = null;
    }
  }

  /** Merchants of the current town map (uses shopTown when standing inside a building), nearest first. */
  private merchants(far = false): Merchant[] {
    const p = this.p;
    const townMap = this.shopTown?.map ?? p.envir.name;
    const tx = this.shopTown && this.shopTown.map === townMap ? this.shopTown.x : p.x;
    const ty = this.shopTown && this.shopTown.map === townMap ? this.shopTown.y : p.y;
    return [...this.world.merchants.values()]
      .filter((m) => m.envir.name === townMap && (far || cheb(tx, ty, m.x, m.y) <= 60))
      .sort((a, b) => cheb(tx, ty, a.x, a.y) - cheb(tx, ty, b.x, b.y));
  }

  /**
   * The shops inside the town's buildings: merchants on the maps one door (gate) away from a door within 60 cells
   * of the town square (比奇城 0103/0105/0106, 盟重 0149/0158/0159, 白日门 1001..1007, 封魔 b342..b345).
   */
  private indoorMerchants(): Merchant[] {
    const p = this.p;
    const townMap = this.shopTown?.map ?? p.envir.name;
    const tx = this.shopTown && this.shopTown.map === townMap ? this.shopTown.x : p.x;
    const ty = this.shopTown && this.shopTown.map === townMap ? this.shopTown.y : p.y;
    // Only merchants near where a door comes out (inside the building, not the far side of a big map).
    const out: Merchant[] = [];
    for (const g of doorsFrom(this.world.data.mapInfo.gates, townMap)) {
      if (cheb(tx, ty, g.sx, g.sy) > 90 || !this.gateOk(g)) continue;
      for (const m of shopsOn(this.world.merchants, g.dstMap)) {
        if (cheb(m.x, m.y, g.dx, g.dy) <= 30 && !out.includes(m)) out.push(m);
      }
    }
    return out.sort((a, b) => a.id - b.id); // the old order (world.merchants is filled in id order)
  }

  /** The sell tasks (everything the bot will not use), grouped by outdoor-first then indoor map to minimize door hops. */
  private planSales(): ShopTask[] {
    const p = this.p;
    const { unbind, stdItems } = this.world.data;
    const kept = { hp: 0, mp: 0, amulets: 0, scrolls: 0, looseHp: 0, looseMp: 0 };
    const keepCap = this.bagKeep(BUNDLE_WANT_MULT);
    const outdoor = this.merchants();
    const indoor = this.indoorMerchants();
    const townMap = this.shopTown?.map ?? p.envir.name;
    const tasks: { item: UserItem; mapOrder: string }[] = [];
    const toList: { item: UserItem; price: number }[] = [];
    let listed = this.world.market.countOf(p.name);
    for (const u of this.bagKeepOrder()) {
      const std = p.stdItem(u.index);
      if (!std) continue;
      if (keepInBag(p, u, kept, keepCap, this.keepBook, unbind, stdItems)) continue;
      // High-grade gear it does not use (keepInBag: not an upgrade): listed instead of sold to a shop.
      if (botMarketGrade(std) && listed < MARKET_BOT_MAX_LISTINGS) {
        listed++;
        toList.push({ item: u, price: this.marketAsk(marketGuidePrice(std), std.price) });
        continue;
      }
      const buyer =
        outdoor.find((m) => m.script.perms.sell && m.getBaseItemPrice(std) > 0) ??
        indoor.find((m) => m.script.perms.sell && m.getBaseItemPrice(std) > 0);
      const mapOrder = !buyer ? 'zzz' : buyer.envir.name === townMap ? '000' : buyer.envir.name;
      tasks.push({ item: u, mapOrder });
    }
    tasks.sort((a, b) => a.mapOrder.localeCompare(b.mapOrder));
    for (const l of toList) this.world.market.list(p, l.item.makeIndex, l.price);
    return tasks.map(({ item }) => ({ kind: 'sell', item }));
  }

  /** A bot's asking price: the guide price x 0.8-1.2 (a money hunter asks more, a gear lover less), at least 2 x shop. */
  marketAsk(guide: number, shopPrice: number): number {
    const mood = this.pers.focus === 'money' ? 1.1 : this.pers.focus === 'gear' ? 0.9 : 1;
    const f = mood * (0.9 + this.pick(21) / 100);
    return Math.max(shopPrice * 2, Math.round((guide * f) / 1000) * 1000);
  }

  /**
   * Not Delphi (market 寄售): at the end of a town visit the bot buys the listed upgrade with the most gain per gold
   * that it can pay above its reserve. Returns true while it saves for a dearer one (up to MARKET_SAVE_FACTOR x its
   * gold): it then buys no gold level.
   */
  private buyFromMarket(keep: number): boolean {
    const p = this.p;
    const me = p.name.toLowerCase();
    let best: { mi: number; price: number; score: number } | null = null;
    let wish = false;
    for (const l of this.world.market.cheapestByStd().values()) {
      if (l.seller.toLowerCase() === me || l.price > p.gold * MARKET_SAVE_FACTOR) continue;
      const std = p.stdItem(l.item.index);
      const up = std ? upgradeFor(p, std, l.item.dura) : null;
      if (!up) continue;
      if (l.price > p.gold - keep) {
        wish = true;
        continue;
      }
      const score = up.gain / l.price;
      if (!best || score > best.score) best = { mi: l.item.makeIndex, price: l.price, score };
    }
    if (best && this.world.market.buy(p, best.mi, best.price) === null) return false;
    return wish;
  }

  /**
   * The best thing to buy now: potions first (up to WANT_POTIONS), MP potions and amulets for casters, a skill book
   * it may read, then the best affordable gear upgrade. Books and amulets may come from a shop farther away on the
   * town map (the 比奇 book shop and general store); potions and gear come from the shops near the town point.
   */
  private nextBuy(merchants: readonly Merchant[]): ShopTask | null {
    const p = this.p;
    if (p.bag.length >= MAX_BAG_ITEMS - BAG_FREE) return null;
    const offers: { npc: Merchant; name: string; makeIndex: number; price: number; std: NonNullable<ReturnType<Player['stdItem']>> }[] = [];
    const indoor = this.indoorMerchants();
    const near = new Set([...merchants, ...indoor]);
    const { unbind, stdItems } = this.world.data;
    for (const npc of [...this.merchants(true), ...indoor]) {
      if (!npc.script.perms.buy || this.shopSkipNpcs.has(npc.id)) continue;
      for (const stack of npc.goodsStacks.values()) {
        const ui = stack.at(-1);
        const std = ui ? p.stdItem(ui.index) : undefined;
        if (!ui || !std) continue;
        const price = npc.getUserPrice(npc.getUserItemPrice(std, ui));
        if (price <= 0) continue;
        const isBundle = isHpBundle(std, unbind, stdItems) || isMpBundle(std, unbind, stdItems);
        if (!near.has(npc) && std.stdMode !== 4 && !isAmulet(std) && !isEscapeScroll(std) && !isBundle) continue;
        // Too dear now: still noted (a book it may read, gear of the town shops), the bot may save for it.
        offers.push({ npc, name: std.name, makeIndex: ui.makeIndex, price, std });
      }
    }
    const buy = (o: (typeof offers)[number]): ShopTask => ({ kind: 'buy', npc: o.npc, name: o.name, makeIndex: o.makeIndex });
    // The next thing it saves for, like a player: the cheapest skill book of its job it may read, or the gear upgrade
    // of these shops with the most gain per gold (not dearer than GEAR_WISH_GOLD_PER_LEVEL x level), whichever is
    // cheaper. While saving it buys few potions and no other gear. Before, only books were saved for: with fast
    // levels there was always a book just out of reach, and bots of level 25 still wore 木剑 and 布衣.
    const book = offers.filter((o) => o.std.stdMode === 4 && this.readable(o.name)).sort((a, b) => a.price - b.price)[0];
    let gear: { o: (typeof offers)[number]; gain: number } | null = null;
    for (const o of offers) {
      if (o.std.stdMode === 0 || o.std.stdMode === 4 || o.std.stdMode === 31 || isAmulet(o.std) || !near.has(o.npc)) continue;
      if (o.price > Math.max(GEAR_WISH_MIN_GOLD, p.level * GEAR_WISH_GOLD_PER_LEVEL)) continue;
      const up = upgradeFor(p, o.std, o.std.duraMax);
      if (up && (!gear || up.gain / o.price > gear.gain / gear.o.price)) gear = { o, gain: up.gain };
    }
    const wish = [book, gear?.o].filter((o) => o !== undefined).sort((a, b) => a.price - b.price)[0];
    const goal = guildSavings(this.guildFacts());
    const saving = (wish !== undefined && wish.price > p.gold * 0.9) || (goal > 0 && p.gold < goal);
    // A money hunter buys fewer potions; a saver about half.
    const share = saving ? SAVING_SHARE : this.pers.focus === 'money' ? MONEY_SHARE : 1;
    const wantLoose = this.bagKeep(share);
    const wantBundled = { hp: wantLoose.hp * BUNDLE_WANT_MULT, mp: wantLoose.mp * BUNDLE_WANT_MULT };
    // Leave at least 5 free slots for unbinding a bundle (+5 net slots) and picking up loot.
    const canHoldBundle = (o: (typeof offers)[number]): boolean =>
      o.price <= p.gold && p.bag.length < MAX_BAG_ITEMS - Math.max(BAG_FREE, BUNDLE_SIZE - 1)
      && p.weight + o.std.weight <= p.maxWeight * 0.85;
    // Score a potion/bundle by matching the bot's maxHp/maxMp so higher-level bots buy large/super/特/巨 potions
    // instead of always sticking to small or mid bottles for marginal gold savings.
    const potionScore = (heal: number, price: number, kind: 'hp' | 'mp'): number => {
      const targetHeal = Math.max(30, (kind === 'hp' ? p.maxHp : p.maxMp) * 0.35);
      const eff = Math.min(heal, targetHeal * 1.4);
      // When comfortably funded (gold >= 4x price), pick the largest appropriate volume first; break ties by value.
      if (p.gold >= price * 4) return eff * 1_000 + eff / price;
      return eff / Math.sqrt(price);
    };
    const bestBundle = (kind: 'hp' | 'mp'): (typeof offers)[number] | undefined => {
      let best: (typeof offers)[number] | undefined;
      let bestScore = -1;
      for (const o of offers) {
        if (!canHoldBundle(o)) continue;
        if (kind === 'hp' ? !isHpBundle(o.std, unbind, stdItems) : !isMpBundle(o.std, unbind, stdItems)) continue;
        const inner = unbindTarget(o.std, unbind, stdItems);
        if (!inner) continue;
        const score = potionScore(kind === 'hp' ? inner.ac : inner.mac, o.price, kind);
        if (score > bestScore) {
          bestScore = score;
          best = o;
        }
      }
      return best;
    };
    const bestLoose = (kind: 'hp' | 'mp'): (typeof offers)[number] | undefined => {
      let best: (typeof offers)[number] | undefined;
      let bestScore = -1;
      for (const o of offers) {
        if (o.price > p.gold || p.weight + o.std.weight > p.maxWeight) continue;
        if (kind === 'hp' ? (!isHpPotion(o.std) || o.std.shape !== 0) : (!isMpPotion(o.std) || o.std.shape !== 0)) continue;
        const score = potionScore(kind === 'hp' ? o.std.ac : o.std.mac, o.price, kind);
        if (score > bestScore) {
          bestScore = score;
          best = o;
        }
      }
      return best;
    };
    const hpHave = this.hpPotionCount();
    if (hpHave < wantBundled.hp) {
      if (wantBundled.hp - hpHave >= BUNDLE_SIZE || hpHave === 0) {
        const b = bestBundle('hp');
        if (b) return buy(b);
      }
      if (hpHave < wantLoose.hp && this.potions().length < (wantLoose.maxLooseHp ?? wantLoose.hp)) {
        const pot = bestLoose('hp');
        if (pot) return buy(pot);
      }
    }
    const mpHave = this.mpPotionCount();
    if (mpHave < wantBundled.mp) {
      if (wantBundled.mp - mpHave >= BUNDLE_SIZE || mpHave === 0) {
        const b = bestBundle('mp');
        if (b) return buy(b);
      }
      if (mpHave < wantLoose.mp && this.mpPotions().length < (wantLoose.maxLooseMp ?? wantLoose.mp)) {
        const pot = bestLoose('mp');
        if (pot) return buy(pot);
      }
    }
    // A few 地牢逃脱卷 for the way back from a dungeon (any shop of the town map sells them).
    if (this.scrolls().length < wantLoose.scrolls) {
      const s = offers.filter((o) => o.price <= p.gold && isEscapeScroll(o.std)).sort((x, y) => x.price - y.price)[0];
      if (s) return buy(s);
    }
    if (p.job === 2 && p.getMagic(13) && p.bag.filter((u) => isAmulet(p.stdItem(u.index)!)).length < WANT_AMULETS) {
      const a = offers.filter((o) => o.price <= p.gold && isAmulet(o.std)).sort((x, y) => x.price - y.price)[0];
      if (a) return buy(a);
    }
    // Poison powder for 施毒术 (grey first: green poison, HP over time).
    if (p.job === 2 && p.getMagic(6) && p.bag.filter((u) => isPoisonPowder(p.stdItem(u.index)!)).length < WANT_POWDERS) {
      const a = offers.filter((o) => o.price <= p.gold && isPoisonPowder(o.std)).sort((x, y) => x.std.shape - y.std.shape || x.price - y.price)[0];
      if (a) return buy(a);
    }
    if (book && book.price <= p.gold - goal) return buy(book);
    if (gear && gear.o.price <= p.gold - goal) return buy(gear.o);
    if (saving) return null;
    // Keep money for potions: gear may use what is above that reserve.
    const reserve = goldReserve(this.pers.focus, p.level, p.gold);
    let best: { o: (typeof offers)[number]; gain: number } | null = null;
    for (const o of offers) {
      if (o.price > p.gold - reserve || o.std.stdMode === 0) continue;
      const up = upgradeFor(p, o.std, o.std.duraMax);
      if (up && (!best || up.gain / o.price > best.gain / best.o.price)) best = { o, gain: up.gain };
    }
    return best ? { kind: 'buy', npc: best.o.npc, name: best.o.name, makeIndex: best.o.makeIndex } : null;
  }

  /**
   * Not Delphi: at the end of a town visit (so at most one level per visit) the bot buys its next level with gold
   * (death.ts buyLevel) when the gold left still covers its potion reserve (goldReserve) and its guild savings.
   */
  private buyGoldLevel(): void {
    const p = this.p;
    const keep = Math.max(goldReserve(this.pers.focus, p.level, p.gold), guildSavings(this.guildFacts()));
    if (this.buyFromMarket(keep)) return;
    if (goldLevelPrice(p) > p.gold - keep) return;
    const paid = buyLevel(this.world, p);
    if (paid > 0) this.env.onGoldLevel?.(p, paid);
  }

  private doShop(now: number): void {
    const p = this.p;
    const merchants = this.merchants();
    const indoor = this.indoorMerchants();
    if (this.shop === null) this.shop = this.planSales();
    let task = this.shop[0];
    if (task?.kind === 'sell' && !p.bag.includes(task.item)) {
      this.shop.shift();
      return;
    }
    if (!task) {
      // Repair a broken weapon (dura <= 0) at a town smith so needTown() never loops on a broken weapon.
      const wep = p.useItems[1];
      if (wep && wep.dura <= 0) {
        const smith = [...merchants, ...indoor].find((m) => m.script.perms.repair);
        if (smith) {
          if (p.envir !== smith.envir || cheb(p.x, p.y, smith.x, smith.y) > SHOP_NEAR) {
            if (this.walkTo({ map: smith.envir.name, x: smith.x, y: smith.y, near: SHOP_NEAR }, now) !== 'fail') return;
          } else {
            this.world.repairItem(p, smith.id, wep.makeIndex, p.stdItem(wep.index)?.name ?? '', now);
            if (this.chatPick(3) === 0) this.say('repair', now);
            return;
          }
        }
      }
      const buy = this.nextBuy(merchants);
      if (!buy) {
        // If carrying HP potions, top up and leave town right away instead of standing 2+ min for slow natural regen.
        if (p.hp < p.maxHp * REST_UNTIL) {
          if (this.hpPotionCount() > 0) {
            let pot = this.potions()[0];
            if (!pot && this.unpackBundle(this.hpBundles()[0], now)) pot = this.potions()[0];
            if (pot && p.incHealth <= p.maxHp * 0.3) clientUseItems(this.world, p, pot.makeIndex, now);
          } else {
            return;
          }
        }
        this.buyGoldLevel();
        this.wearBest();
        this.shop = null;
        this.shopTown = null;
        this.shopSkipNpcs.clear();
        this.shopDoneAt = now;
        // After the town trip it picks a spot anywhere again (on a floor it picks only there, respotTaste). setSpot, not
        // `spot = null`: live 2026-12-03 each town trip left +1 load on the old spot, after 10 h every floor was
        // crowded and 6 448 of 8 000 bots travelled (90 s hunt, CROWDED_RESPOT_MS, then 5-10 min on the way).
        this.setSpot(null);
        this.brave = false;
        const plan = nextIdle(this.pers.focus, inSafeZone(p, this.world), true, this.pick);
        this.setMode('hunt', now);
        if (plan) this.startIdle(plan, now);
        return;
      }
      this.shop.push(buy);
      task = buy;
    }
    if (task.kind === 'sell') {
      const std = p.stdItem(task.item.index);
      const npc = std
        ? [...merchants, ...indoor].find((m) => m.script.perms.sell && m.getBaseItemPrice(std) > 0)
        : undefined;
      if (!npc || !std) {
        // No shop in this town buys this item (e.g. belt/wrong-job book): discard it if bag is getting full so it never loops.
        if (std && (p.bag.length >= MAX_BAG_ITEMS - 10 || p.weight > p.maxWeight * 0.8)) {
          clientDropItem(this.world, p, task.item.makeIndex, std.name, now);
        }
        this.shop.shift();
        return;
      }
      if (p.envir !== npc.envir || cheb(p.x, p.y, npc.x, npc.y) > SHOP_NEAR) {
        if (this.walkTo({ map: npc.envir.name, x: npc.x, y: npc.y, near: SHOP_NEAR }, now) === 'fail') this.shop.shift();
        return;
      }
      this.world.sellItem(p, npc.id, task.item.makeIndex, std.name);
      this.shop.shift();
      return;
    }
    const npc = task.npc;
    // A shop in a building or back outside in the town square: walk there via walkTo (crosses the door gate).
    if (p.envir !== npc.envir || cheb(p.x, p.y, npc.x, npc.y) > SHOP_NEAR) {
      if (this.walkTo({ map: npc.envir.name, x: npc.x, y: npc.y, near: SHOP_NEAR }, now) === 'fail') {
        this.shopSkipNpcs.add(npc.id);
        this.shop.shift();
      }
      return;
    }
    const before = p.bag.length;
    this.world.buyItem(p, npc.id, task.makeIndex, task.name);
    this.shop.shift();
    if (p.bag.length === before) return;
    const bought = p.bag.at(-1)!;
    const std = p.stdItem(bought.index);
    if (std && !isHpPotion(std) && !isMpPotion(std) && std.stdMode !== 31 && !isEscapeScroll(std)) {
      const worn = p.useItems.filter(Boolean).length;
      this.wearBest();
      if (std.stdMode !== 4 && !isAmulet(std) && p.useItems.filter(Boolean).length >= worn) this.say('buy', now, { item: std.name });
    }
  }

  // ---- walking ---------------------------------------------------------------------------------------------------

  private headOn(o: Player): boolean {
    const brain = this.env.brainOf(o);
    const n = brain?.path[0];
    return n !== undefined && n.x === this.p.x && n.y === this.p.y;
  }

  /**
   * Not Delphi: a bot in a small pocket closed by gate cells (or on a gate cell that did not fire) finds no path out,
   * as paths never cross gate cells. A 地牢逃脱卷 or a revive puts it on a random cell, which may be such a pocket
   * (盟重 273,755 and 513,779: gate clusters to map 2; 4 218,189: gates to B341). It marked every gate bad, dropped
   * its spot and picked again, for ever (probe 2026-12-01: 35% of all spot changes). Like a player, it steps onto the
   * nearest gate of the pocket and goes on from the other map; the gates it marked bad from here are cleared.
   * Returns true when it walks to that gate.
   */
  private leaveGatePocket(now: number): boolean {
    const p = this.p;
    const env = p.envir;
    const gates = this.env.gateCells(env.name);
    if (gates.size === 0) return false;
    const seen = new Set<number>([p.y * 65536 + p.x]);
    const q: Cell[] = [{ x: p.x, y: p.y }];
    let border: Cell | null = null;
    for (let i = 0; i < q.length; i++) {
      if (q.length > GATE_POCKET_MAX) return false;
      const c = q[i];
      for (let d = 0; d < 8; d++) {
        const x = c.x + DIR_X[d];
        const y = c.y + DIR_Y[d];
        const k = y * 65536 + x;
        if (seen.has(k) || !env.isWalkable(x, y)) continue;
        seen.add(k);
        if (gates.has(k)) border ??= { x, y };
        else q.push({ x, y });
      }
    }
    if (!border) return false;
    this.badGates.clear();
    this.route = [];
    this.routeTo = '';
    this.path = [];
    this.pathTo = null;
    let step: Cell | undefined = border;
    if (cheb(p.x, p.y, border.x, border.y) > 1) {
      step = findPath(this.walkable(border.y * 65536 + border.x), p.x, p.y, border.x, border.y, 0, 2_500, { nodes: 0 })?.[0];
    }
    if (!step) return false;
    p.enqueue(CM_WALK, step.x, step.y, getNextDirection(p.x, p.y, step.x, step.y), now);
    return true;
  }

  /** The map for path finding: gate cells are blocked, except the gate the bot is walking to. */
  private walkable(allowed: number): Walkable {
    const env = this.p.envir;
    const gates = this.env.gateCells(env.name);
    // NPCs, guards and statues do not move (a cached set per map): a path goes around them. Monsters and players
    // move on, so they are ignored.
    const fixed = this.env.fixedCells(env.name);
    return {
      width: env.width,
      height: env.height,
      isWalkable: (x, y) => {
        const k = y * 65536 + x;
        return env.isWalkable(x, y) && (!gates.has(k) || k === allowed) && !fixed.has(k);
      },
    };
  }

  /** Not Delphi: the cells of a cached path shifted to this bot's lane, so the bots do not walk in one file. */
  private lanePath(rest: Cell[], from: Cell): Cell[] {
    if (this.lane === -9) this.lane = laneOf(this.p.name);
    if (this.lane === 0 || !jamTuning.lanes) return rest;
    const env = this.p.envir;
    return shiftLane(rest, this.lane, from, (x, y) => env.isWalkable(x, y), this.env.gateCells(env.name), this.env.fixedCells(env.name));
  }

  /**
   * Not Delphi: a free cell beside the bot to step to when only bots block the next path cell. It must touch the
   * cell after the blocked one, so the bot rejoins the path there and loses no step. Gate cells, fixed cells and
   * cells with an object are never used.
   */
  private sideCell(next: Cell, after: Cell): Cell | null {
    const p = this.p;
    const gates = this.env.gateCells(p.envir.name);
    const fixed = this.env.fixedCells(p.envir.name);
    let near: Cell[] | null = null;
    for (let d = 0; d < 8; d++) {
      const x = p.x + DIR_X[d];
      const y = p.y + DIR_Y[d];
      if (x === next.x && y === next.y) continue;
      const key = y * 65536 + x;
      if (!p.envir.canWalk(x, y) || gates.has(key) || fixed.has(key)) continue;
      if (cheb(x, y, after.x, after.y) <= 1) (near ??= []).push({ x, y });
    }
    return near ? near[this.pick(near.length)] : null;
  }

  /** A path to `local` (null = none; 'wait' = no search budget left this tick). */
  private plan(local: Goal, now: number): Cell[] | null | 'wait' {
    const p = this.p;
    const dist = cheb(p.x, p.y, local.x, local.y);
    const allowed = local.near === 0 ? local.y * 65536 + local.x : -1;
    const g = this.walkable(allowed);
    const used = { nodes: 0 };
    if (dist <= 24) {
      // Near: a small search (a target behind a wall is given up quickly).
      if (this.env.budget.nodes <= 0) return 'wait';
      const found = findPath(g, p.x, p.y, local.x, local.y, local.near, 2_500, used);
      this.env.budget.nodes -= used.nodes;
      return found;
    }
    const cache = this.env.paths;
    const joined = cache.join(local.map, local.x, local.y, local.near, p.x, p.y, 14, this.env.fixedCells(p.envir.name), this.joinPick);
    if (joined) {
      if (joined.via.x === p.x && joined.via.y === p.y) {
        this.dropFar();
        return this.lanePath(joined.rest, joined.via);
      }
      if (this.env.budget.nodes > 0) {
        const head = findPath(g, p.x, p.y, joined.via.x, joined.via.y, 0, 800, used);
        this.env.budget.nodes -= used.nodes;
        if (head) {
          this.dropFar();
          return [...head, ...this.lanePath(joined.rest, joined.via)];
        }
      }
    }
    const key = `${p.envir.name}:${p.x}:${p.y}>${local.x}:${local.y}:${local.near}`;
    // Far, with A* workers: the search runs in a worker; the bot waits for the result (no node budget used here).
    const pool = this.env.pathPool;
    const gridId = pool ? this.env.pathGrid?.(p.envir.name) ?? null : null;
    if (pool && gridId !== null) {
      if (this.farSearch?.key !== key || this.farSearch.job <= 0) {
        this.dropFar();
        const job = pool.submit(gridId, p.x, p.y, local.x, local.y, local.near, allowed, FAR_SEARCH_NODES);
        if (job !== null) this.farSearch = { key, search: null, job };
        return 'wait';
      }
      const r = pool.poll(this.farSearch.job);
      if (!r) return 'wait';
      this.farSearch = null;
      if (r.path) cache.add(local.map, local.x, local.y, local.near, r.path, { x: p.x, y: p.y });
      return r.path;
    }
    if (this.env.budget.nodes <= 0) return 'wait';
    // Far: one search spread over many thinks, so no tick runs a 150 000-cell search at once.
    if (this.farSearch?.key !== key || !this.farSearch.search) {
      this.dropFar();
      this.farSearch = { key, search: new PathSearch(g, p.x, p.y, local.x, local.y, local.near, FAR_SEARCH_NODES), job: 0 };
    }
    const search = this.farSearch.search!;
    const before = search.nodes;
    const found = search.run(Math.min(FAR_SEARCH_CHUNK, this.env.budget.nodes));
    this.env.budget.nodes -= search.nodes - before;
    if (found === 'more') return 'wait';
    this.dropFar();
    if (found) cache.add(local.map, local.x, local.y, local.near, found, { x: p.x, y: p.y });
    void now;
    return found;
  }

  /** One walk step to a free neighbour cell that is not a gate (false = none). */
  private stepOffGate(now: number): boolean {
    const p = this.p;
    const gates = this.env.gateCells(p.envir.name);
    const fixed = this.env.fixedCells(p.envir.name);
    const first = this.pick(8);
    for (let i = 0; i < 8; i++) {
      const dir = (first + i) & 7;
      const x = p.x + DIR_X[dir];
      const y = p.y + DIR_Y[dir];
      const k = y * 65536 + x;
      if (gates.has(k) || fixed.has(k) || !p.envir.canWalk(x, y)) continue;
      this.path = [];
      this.pathTo = null;
      this.dropFar();
      this.lastGreedy = null;
      p.enqueue(CM_WALK, x, y, dir, now);
      return true;
    }
    return false;
  }

  /** Zero-cost direct step (run or walk) toward `local` when the straight line is open and no farSearch is active. */
  private tryStraightStep(local: Goal, now: number): boolean {
    const p = this.p;
    const dir = getNextDirection(p.x, p.y, local.x, local.y);
    const nx = p.x + DIR_X[dir];
    const ny = p.y + DIR_Y[dir];
    if (this.lastGreedy && this.lastGreedy.x === nx && this.lastGreedy.y === ny) return false;
    const gates = this.env.gateCells(p.envir.name);
    const fixed = this.env.fixedCells(p.envir.name);
    const cellOk = (x: number, y: number): boolean => {
      const k = y * 65536 + x;
      const gateOk = !gates.has(k) || (local.near === 0 && x === local.x && y === local.y);
      return gateOk && !fixed.has(k) && p.envir.canWalk(x, y);
    };
    if (!cellOk(nx, ny)) return false;
    this.lastGreedy = { x: p.x, y: p.y };
    this.path = [];
    this.pathTo = null;
    const dist = cheb(p.x, p.y, local.x, local.y);
    const tx = nx + DIR_X[dir];
    const ty = ny + DIR_Y[dir];
    if (dist >= 2 + local.near && cellOk(tx, ty) && !(local.near === 0 && nx === local.x && ny === local.y)) {
      p.enqueue(CM_RUN, tx, ty, dir, now);
    } else {
      p.enqueue(CM_WALK, nx, ny, dir, now);
    }
    return true;
  }

  /**
   * One step toward the goal (through gates when it is on another map). 'moving' = a step was queued (or waits for
   * a blocked cell), 'arrived' = within `near`, 'fail' = no way there.
   */
  walkTo(goal: Goal, now: number): 'moving' | 'arrived' | 'fail' {
    const p = this.p;
    let local: Goal = goal;
    let gate: RouteEdge | null = null;
    // Not Delphi (regions.ts): a goal on this map but in another walk area is reached through gates too.
    if (p.envir.name !== goal.map || this.env.gateGraph?.apart(goal.map, p.x, p.y, goal.x, goal.y)) {
      if (this.routeTo !== goal.map || this.route.length === 0 || this.route[0].srcMap !== p.envir.name) {
        let graph = this.env.gateGraph;
        if (!graph) {
          const gates = this.world.data.mapInfo.gates;
          graph = gateGraphs.get(gates);
          if (!graph) gateGraphs.set(gates, (graph = new GateGraph(gates.values())));
        }
        this.route = graph.route(
          p.envir.name,
          goal.map,
          (g) => this.gateOk(g),
          { x: p.x, y: p.y },
          this.pick,
          { x: goal.x, y: goal.y },
        ) ?? [];
        this.routeTo = goal.map;
        if (this.route.length === 0) return this.leaveGatePocket(now) ? 'moving' : 'fail';
      }
      gate = this.route[0];
      if (gate.npcTeleport) {
        if (cheb(p.x, p.y, gate.sx, gate.sy) <= TELEPORT_NEAR) {
          const cost = this.world.isFreeTeleport ? 0 : (gate.goldCost ?? 0);
          if (cost > p.gold || p.level < (gate.minLevel ?? 0)) {
            this.badGates.set(this.edgeKey(gate), now + BAD_GATE_MS);
            this.route = [];
            return 'moving';
          }
          if (cost > 0) p.gold -= cost;
          this.world.spaceMove(p, gate.dstMap, gate.dx, gate.dy, now);
          if (p.envir.name !== gate.dstMap) {
            this.badGates.set(this.edgeKey(gate), now + BAD_GATE_MS);
            this.route = [];
            return 'moving';
          }
          this.route.shift();
          this.path = [];
          this.pathTo = null;
          this.dropFar();
          this.lastGreedy = null;
          this.blocked = 0;
          return 'moving';
        }
        local = { map: p.envir.name, x: gate.sx, y: gate.sy, near: TELEPORT_NEAR };
      } else {
        if (p.x === gate.sx && p.y === gate.sy) {
          // On the gate cell, but no jump: a gate fires only on a step onto it. Step off, then the path leads back on.
          const key = this.edgeKey(gate);
          const b = this.gateBounce;
          const fresh = !b || b.key !== key || now - b.at > GATE_BOUNCE_RESET_MS;
          if (!fresh && now - b!.at < GATE_BOUNCE_MS) return 'moving';
          if (fresh) {
            this.gateBounce = { key, at: now };
            if (this.stepOffGate(now)) return 'moving';
          }
          // Stepped off and back on and still here (the gate refuses), or no free cell: the plan below calls it bad.
          this.gateBounce = null;
        }
        local = { map: p.envir.name, x: gate.sx, y: gate.sy, near: 0 };
      }
    } else if (cheb(p.x, p.y, goal.x, goal.y) <= goal.near) {
      return 'arrived';
    }
    const same = this.pathTo && this.pathTo.map === local.map && this.pathTo.x === local.x && this.pathTo.y === local.y
      && this.pathTo.near === local.near;
    // Drop the cells already walked (the last queued step may have landed).
    const at = this.path.findIndex((c) => c.x === p.x && c.y === p.y);
    if (at >= 0) this.path.splice(0, at + 1);
    else if (this.sideAt) {
      // Landed on the side cell beside the blocked path cell: go on from the cell after it (path[1]).
      const s = this.sideAt;
      if (p.x === s.x && p.y === s.y) {
        this.sideAt = null;
        if (this.path.length > 1 && cheb(p.x, p.y, this.path[1].x, this.path[1].y) <= 1) this.path.shift();
      } else if (now - s.at > 2_000) this.sideAt = null;
    }
    if (!same || this.path.length === 0 || cheb(p.x, p.y, this.path[0].x, this.path[0].y) > 1) {
      // Clear any stale path from a previous target/leg before attempting cache join, straight step, or A* plan.
      this.path = [];
      this.pathTo = null;
      const dist = cheb(p.x, p.y, local.x, local.y);
      const searchKey = `${p.envir.name}:${p.x}:${p.y}>${local.x}:${local.y}:${local.near}`;
      const hasPendingSearch = this.farSearch?.key === searchKey;
      // On open ground (when not already mid-farSearch around an obstacle), prefer a cached highway if one is
      // right nearby; otherwise take a free straight step without burning A* budget.
      if (!hasPendingSearch) {
        if (dist > 24) {
          const joined = this.env.paths.join(local.map, local.x, local.y, local.near, p.x, p.y, 14, this.env.fixedCells(p.envir.name), this.joinPick);
          if (joined) {
            const allowed = local.near === 0 ? local.y * 65536 + local.x : -1;
            if (joined.via.x === p.x && joined.via.y === p.y) {
              this.path = this.lanePath(joined.rest, joined.via);
              this.pathTo = local;
              this.blocked = 0;
              this.lastGreedy = null;
            } else if (this.env.budget.nodes > 0) {
              const used = { nodes: 0 };
              const head = findPath(this.walkable(allowed), p.x, p.y, joined.via.x, joined.via.y, 0, 800, used);
              this.env.budget.nodes -= used.nodes;
              if (head) {
                this.path = [...head, ...this.lanePath(joined.rest, joined.via)];
                this.pathTo = local;
                this.blocked = 0;
                this.lastGreedy = null;
              }
            }
          }
        }
        if (this.path.length === 0 && this.tryStraightStep(local, now)) return 'moving';
      }
      if (this.path.length === 0) {
        this.lastGreedy = null;
        const found = this.plan(local, now);
        if (found === 'wait') return 'moving';
        if (!found) {
          if (this.leaveGatePocket(now)) return 'moving';
          if (gate) {
            this.badGates.set(this.edgeKey(gate), now + BAD_GATE_MS);
            this.route = [];
            return 'moving';
          }
          return 'fail';
        }
        this.path = found;
        this.pathTo = local;
        this.blocked = 0;
        if (found.length === 0) {
          // On the gate cell without a jump (the gate refused): try another gate.
          if (gate) {
            this.badGates.set(this.edgeKey(gate), now + BAD_GATE_MS);
            this.route = [];
          }
          return gate ? 'moving' : 'arrived';
        }
      }
    }
    while (this.path.length > 0 && this.path[0].x === p.x && this.path[0].y === p.y) this.path.shift();
    const next = this.path[0];
    if (!next) return 'moving';
    if (!p.envir.canWalk(next.x, next.y)) {
      // A bot ahead that walks on (not toward this bot) is waited for longer than a monster or a standing player.
      const ahead = p.envir.objectsAt(next.x, next.y).find((o) => !o.death);
      // A monster in the way is hit until it dies or moves.
      if (ahead && this.isPrey(ahead)) {
        if (fightStep(p, ahead, [ahead], now) === 'acted') return 'moving';
      }
      // Only bots and tame summons on the cell: after a short wait (at once when in a pile, head-on, or a summon)
      // walk through them (actions.ts botPassThrough), so 10-summon taoists never deadlock narrow gates and corridors.
      const live = p.envir.objectsAt(next.x, next.y).filter((o) => !o.death && !(o as { doorOpen?: boolean }).doorOpen);
      const onlyBots = live.length > 0 && live.every((o) => (o instanceof Player && o.bot) || (o instanceof Monster && o.master !== null));
      const hasSlave = live.some((o) => o instanceof Monster && o.master !== null);
      // A bot that already stands in a pile of bots passes at once: waiting only keeps the pile together, and a pile
      // that waits at every cell crawls (D2001: 50 bots at 0.4 cells/s).
      const inPile = p.envir.objectsAt(p.x, p.y).some((o) => o !== p && !o.death && o instanceof Player && o.bot);
      if (onlyBots) walkStats.blocked++;
      // Not Delphi: step around the bots to a free side cell instead of waiting in line (not in a pile, not head-on,
      // not onto the last path cell or a gate cell); only without one the bot waits and passes through as before.
      if (jamTuning.sideStep && onlyBots && !inPile && this.blocked >= jamTuning.sideDelay && this.path.length > 1
        && !this.env.gateCells(p.envir.name).has(next.y * 65536 + next.x)
        && !(ahead instanceof Player && this.headOn(ahead))) {
        const side = this.sideCell(next, this.path[1]);
        if (side) {
          this.sideAt = { x: side.x, y: side.y, at: now };
          this.blocked = 0;
          walkStats.sideSteps++;
          p.enqueue(CM_WALK, side.x, side.y, getNextDirection(p.x, p.y, side.x, side.y), now);
          return 'moving';
        }
      }
      if (onlyBots && p.envir.isWalkable(next.x, next.y)
        && (inPile || hasSlave || ++this.blocked >= PASS_BLOCKED || (ahead instanceof Player && this.headOn(ahead)))) {
        this.blocked = 0;
        p.enqueue(CM_WALK, next.x, next.y, getNextDirection(p.x, p.y, next.x, next.y), now);
        return 'moving';
      }
      if (onlyBots) return 'moving';
      if (++this.blocked >= MAX_BLOCKED) {
        // Someone stands there: a step to the side, then a new path.
        this.path = [];
        this.pathTo = null;
        this.blocked = 0;
        const side = (getNextDirection(p.x, p.y, next.x, next.y) + (this.pick(2) === 0 ? 2 : 6)) & 7;
        const dx = DIR_X[side];
        const dy = DIR_Y[side];
        const gates = this.env.gateCells(p.envir.name);
        if (p.envir.canWalk(p.x + dx, p.y + dy) && !gates.has((p.y + dy) * 65536 + p.x + dx)) {
          p.enqueue(CM_WALK, p.x + dx, p.y + dy, side, now);
        }
      }
      return 'moving';
    }
    this.blocked = 0;
    const two = this.path[1];
    const dir = getNextDirection(p.x, p.y, next.x, next.y);
    if (two && getNextDirection(next.x, next.y, two.x, two.y) === dir && p.envir.canWalk(two.x, two.y)
      && cheb(next.x, next.y, two.x, two.y) === 1) {
      p.enqueue(CM_RUN, two.x, two.y, dir, now);
    } else {
      p.enqueue(CM_WALK, next.x, next.y, dir, now);
    }
    return 'moving';
  }
}
