// The game world: maps, players, monsters, the per-tick order and visibility.
// Tick order follows UserEngine.Run (UsrEngn.pas:1383): delayed messages, humans (queued actions, Run every 250 ms,
// view scans), then monsters every ProcessMonstersTime (spawns, then each monster's Run).
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { MAGIC_HIT_INTERVAL_MS, MAX_MAGICS, STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { levelExp, parseExpsIni } from '@mir2/shared/game/levels';
import { getRandXY, MAX_BAG_ITEMS, mapRandomXY } from '@mir2/shared/game/items';
import { getQuestFlag, parseNpcScript, setQuestFlag } from '@mir2/shared/game/npcScript';
import { placeMonster, type UserItem } from '@mir2/shared/game/spawns';
import { JOB_TAOIST } from '@mir2/shared/game/rules';
import { pkLevel, RED_HOME, SABUK_HOME, SAFE_ZONE_RADIUS } from '@mir2/shared/game/social';
import { SUPPORTED_RACES } from '@mir2/shared/game/monsters';
import type { MirMap } from '@mir2/shared/map/mapFile';
import { encodeClientMagic, encodeItemList } from '@mir2/shared/protocol/bodies';
import { DELPHI_CLIENT_CONF, encodeClientConf, SERVER_CONFIG_AUTO_FIRE_SWORD, type ClientConf } from '@mir2/shared/protocol/clientConf';
import { MARKET_KIND_NAMES, MARKET_MINE } from '@mir2/shared/game/marketPrices';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { encodeMarketList } from '@mir2/shared/protocol/market';
import {
  SM_ADDMAGIC, SM_BAGITEMS, SM_DEATH, SM_DELMAGIC, SM_DISAPPEAR, SM_GOLDCHANGED, SM_GROUPMODECHANGED, SM_LEVELUP,
  SM_LOGON, SM_MAPDESCRIPTION, SM_NEWMAP, SM_SERVERCONFIG, SM_READMINIMAP_FAIL, SM_READMINIMAP_OK, SM_SPACEMOVE_HIDE, SM_SPACEMOVE_HIDE2, SM_SPACEMOVE_SHOW, SM_SPACEMOVE_SHOW2, SM_SYSMESSAGE,
  SM_MARKET_LIST, SM_MARKET_SELL_RESULT, SM_MARKET_SELLBOX, SM_MERCHANTSAY, SM_TURN, SM_USERNAME,
} from '@mir2/shared/protocol/idents';
import { actorHeader, encodeCharDesc, encodeLogon, encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Rng } from '@mir2/shared/util/rng';
import {
  HIT_INTERVAL_MS, HOME_POINT_INTERVAL_MS, OBJECT_RUN_MS, SAVE_INTERVAL_MS, SEARCH_INTERVAL_MS, SERVER_NAME, SWEEP_INTERVAL_MS, VIEW_RANGE,
} from '../config';
import { makeGameData, type GameData, type MonsterDef } from '../data/gameData';
import { spawnPlan } from '../data/spawnPlan';
import type { BagItemRow, CharacterSave, Database } from '../db/database';
import { HERO_DEFAULT_MAGICS, HERO_LUCK, HERO_SPEED_MULTIPLIER, HUMAN_JOB_MAGICS } from '../data/customMagics';
import { actorMessage, dispatchAction } from './actions';
import { CastleManager } from './castle';
import { cmdUserMoveXY } from './userMove';
import { processSayMsg, resetChatState, type ChatHost } from './chat';
import type { GameContext, SiegeGoal, SpaceMoveEffect, TaoistOptions } from './context';
import type { Creature } from './creature';
import {
  checkDealProximity, clientAddDealItem, clientCancelDeal, clientChangeDealGold, clientDealEnd, clientDealTry,
  clientDelDealItem, escrowedGold, escrowedItems, resetDealState, type DealContext,
} from './deal';
import { abilityMessage, deathMessage, die, gainExp, subAbilityMessage } from './death';
import {
  BOT_DEATH_DROP_DENOM, CLEAR_FLOOR_ITEM_MS, dropUseItemsOnDeath, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage,
  pickUp, scatterBagItems, scatterLoot, toClientItem,
} from './drops';
import { autoHuntRun, clearAutoHuntState, isAutoHuntLoot } from './autoHunt';
import { autoPotionRun } from './autoPotion';
import { incHealthSpellRun } from './consume';
import { Envir } from './envir';
import {
  EVENT_RUN_MS, hideEventMessage, magicEventDone, runEvent, showEventMessage, type MagicEventGroup, type MapEvent,
} from './events';
import { cretInNearXY, findNear } from './spellCore';
import { addItemMessage, charStatusMessage, useItemsMessage, userStateMessage, weightChanged } from './equipment';
import {
  clientAddGroupMember, clientCreateGroup, clientDelGroupMember, clientGroupMode, getAllowGroup, leaveGroup,
  sendGroupText,
} from './group';
import { GuildManager } from './guild';
import { Market } from './market';
import { baseRun, healthSpellChanged, type LifeHost } from './life';
import type { MapItem } from './mapItem';
import {
  canInteract, clientBuyItem, clientGetDetailGoodsList, clientMakeDrugItem, clientQueryRepairCost, clientQuerySellPrice, clientRepairItem,
  clientSellItem, clientStorageItem, clientTakeBackStorageItem, Merchant, merchantUserSelect, type MerchantHost,
} from './merchant';
import { Monster, processMonster } from './monster';
import { meltStoneSingle } from './monsterAi';
import { MonsterSiege } from './monsterSiege';
import { MONSTER_SIEGE_CONFIG, usableTiers, type MonsterSiegeConfig } from './monsterSiegeConfig';
import { SiegeFlow } from './siegeFlow';
import { extractJumpLabels, Npc } from './npc';
import {
  actorNameColorFor, actorShowNameFor, getHomePoint, inSafeArea, pkRun, refNameColor, refShowName, syncAreaState,
  type PkContext, type SafePoint,
} from './pk';
import { Player, type CharacterState } from './player';
import { isTopWeapon } from '../data/dropBoost';

import { BOSS_NAMES } from '@mir2/shared/game/bosses';
import { gotoLabel, clickNpc as runClickNpc, selectNpcLabel } from './scriptRunner';
import { dbUpgradeStore, memoryUpgradeStore } from './upgradeWeapon';
import { sendMyMagicMessage, toClientMagic } from './skills';
import { makeSlave } from './spells/summon';
import { autoFireSwordTick, warriorLogon } from './spells/warrior';
import { statusRun } from './status';
import { PROCESS_MONSTERS_MS, Spawner } from './spawner';

/** Levels whose first reach (per job) is announced. */
export const LEVEL_MILESTONES = [35, 40, 45, 50, 55, 60] as const;
const JOB_NAMES = ['战士', '法师', '道士'];
/** Items (besides top weapons) whose drop is announced. */
const NOTICE_ITEMS: ReadonlySet<string> = new Set(['祝福油']);
/** A boss's 【击杀】 notice goes out at most once per this window, per boss name. */
const BOSS_KILL_NOTICE_MS = 30_000;

export interface HomePoint {
  map: string;
  x: number;
  y: number;
}

export interface SavedPosition {
  /** '' = new character. */
  map: string;
  x: number;
  y: number;
  dir: number;
}

/** The client reads the player speed from SM_SERVERCONFIG Tag only up to x3 (playScene). */
const MAX_PLAYER_SPEED = 3;

export interface WorldOptions {
  loadMap(name: string): MirMap;
  home: HomePoint;
  rng: Rng;
  /** GeeM2 game data; tests may leave it out (no monsters, a 4-level exp table). */
  data?: GameData;
  /** Maps whose mongen lines spawn (decision: map 0 only). Empty or absent = no spawns. */
  spawnMaps?: readonly string[];
  /** The highest MakeIndex already used (tests; the server uses reserveMakeIndexes). */
  makeIndexStart?: number;
  /** Reserves a block of MakeIndexes in the database and returns the first (Database.reserveMakeIndexes). */
  reserveMakeIndexes?(count: number): number;
  /** DieScatterBag (GeeM2 !setup.txt:813 = 1): a dead player drops the whole bag. Default true; env MIR2_DIE_DROP_BAG. */
  dieDropBag?: boolean;
  /** ClientConf.boShowRedHPLable: a red HP bar over every actor (Delphi default off). Env MIR2_SHOW_HP_BAR. */
  showHpBar?: boolean;
  /** ClientConf.boShowHPNumber: "HP/MaxHP" over every actor (Delphi default off). Env MIR2_SHOW_HP_NUMBER. */
  showHpNumber?: boolean;
  /** Not Delphi: NPC script blocks that move the player skip their gold check and gold take. Env MIR2_FREE_TELEPORT. */
  freeTeleport?: boolean;
  /** Not Delphi: players act this many times faster (MIR2_PLAYER_SPEED; 1 = Delphi). */
  playerSpeed?: number;
  /**
   * Not Delphi: a player standing on a cell with items picks them up by itself (the CM_PICKUP rules: owner, gold limit,
   * bag space, weight). Env MIR2_AUTO_PICKUP.
   */
  autoPickup?: boolean;
  /**
   * Not Delphi: the Flaming Sword key turns auto Flaming Sword on and off. While on, a new charge comes 0.5 s after each
   * fire hit and costs 1 MP. Env MIR2_AUTO_FIRE_SWORD.
   */
  autoFireSword?: boolean;
  /** Not Delphi: summon limit, summons per cast and taoist / summon speed (MIR2_MAX_SUMMONS ... MIR2_TAOIST_SPEED). */
  taoist?: TaoistOptions;
  /** Not Delphi (M10): the map files the client ships (CLIENT_MAPS). A move to another map is refused. Absent = any map. */
  clientMaps?: readonly string[];
  /** Optional safe-zone center points override for tests (defaults to classic 1.76 StartPoints). */
  safeZones?: readonly SafePoint[];
  /** Not Delphi: the 怪物攻城 tuning (tests use short times; absent = MONSTER_SIEGE_CONFIG). */
  monsterSiege?: MonsterSiegeConfig;
  /** SQLite database handle for guild & castle persistence (M6). */
  db?: Database;
  /** Writes one character (one transaction). Called every SAVE_INTERVAL_MS per player and after a level-up. */
  save?(name: string, s: CharacterSave): void;
  log?(line: string): void;
}

/** Options of a test spawn (the test hook): fixed HP and gold instead of the rolled drops. */
export interface SpawnOverrides {
  hp?: number;
  gold?: number;
}

/** MakeIndexes reserved per database write. */
export const MAKE_INDEX_BLOCK = 1000;
/** UsrEngn.pas:600: a player who logs in dead comes back with this HP. */
export const REVIVE_HP = 14;
/** M2Share.pas:1615-1619 sCandle, sBasicDrug, sWoodenSword, sClothsMan, sClothsWoman (GeeM2 !setup.txt:3462-3466). */
export const STARTER_ITEMS = { candle: '蜡烛', drug: '金创药(小量)', sword: '木剑', clothMan: '布衣(男)', clothWoman: '布衣(女)' } as const;

const NO_DATA = (): GameData =>
  makeGameData({ monsters: [], stdItems: [], exp: parseExpsIni('Level1=100\nLevel2=200\nLevel3=300\nLevel4=400\n') });

interface Delayed {
  at: number;
  seq: number;
  fn: (now: number) => void;
}

function inRange(a: Creature, b: Creature): boolean {
  return a.envir === b.envir && Math.abs(a.x - b.x) <= VIEW_RANGE && Math.abs(a.y - b.y) <= VIEW_RANGE;
}

export class World implements PkContext, DealContext, LifeHost {
  readonly players = new Set<Player>();
  /** The players with a client (not bots): every message loop goes over these only. */
  readonly humans = new Set<Player>();
  /** Online players by lower-case name (findPlayer scanned all players: 66% of the CPU with 20 000 bots). */
  private readonly byName = new Map<string, Player>();
  /** Monsters that are not on a mongen line (test spawns and summons). */
  readonly extraMonsters = new Set<Monster>();
  /** Not Delphi: the 怪物攻城 event (monsterSiege.ts). */
  readonly monsterSiege: MonsterSiege<Monster>;
  /** The march goal of each siege town, built on first use (the map walls do not change). */
  private readonly siegeGoals = new Map<string, SiegeGoal | null>();
  /** Sabuk gate, walls and hired guards kept across /test/clear resets. */
  readonly castleStructures = new Set<Monster>();
  /** M5 town/indoor merchants and non-merchant script NPCs keyed by object id. */
  readonly merchants = new Map<number, Merchant>();
  readonly npcs = new Map<number, Npc>();
  readonly rng: Rng;
  readonly data: GameData;
  readonly guildMgr: GuildManager;
  readonly castleMgr: CastleManager;
  readonly spawner: Spawner | null;
  private readonly envirs = new Map<string, Envir<Creature>>();
  /** Upper-case client map file ids (WorldOptions.clientMaps), built on first use. */
  private clientMapSet: Set<string> | undefined;
  /** canEnterMap answers per map name. */
  private readonly enterable = new Map<string, boolean>();
  private readonly autoPickupState = new WeakMap<Player, { cell: string; tried: Set<MapItem> }>();
  private readonly scriptGlobals = new Map<number, number>();
  private readonly timeRecalls = new Map<Player, { map: string; x: number; y: number; untilAt: number }>();
  private nextId = 1;
  private itemId = 1;
  private makeIndex: number;
  private makeIndexLimit = 0;
  private delayed: Delayed[] = [];
  /** TEventManager.m_EventList and UserEngine.m_MagicEventList. */
  readonly events: MapEvent[] = [];
  readonly magicEvents: MagicEventGroup[] = [];
  private eventId = 1;
  /** The time of the last tick (for objects that leave between ticks). */
  private lastTick = 0;
  private hasTicked = false;
  private delayedSeq = 0;
  /** Round-robin bucket (0..MONSTER_BUCKETS-1) spreading monster AI across the 250 ms window to prevent spikes. */
  private monsterBucket = 0;
  /** Game time not yet covered by monster buckets (MONSTER_BUCKET_MS each). */
  private monsterClock = 0;
  private sweepTick = Number.NEGATIVE_INFINITY;
  private readonly loggedErrors = new Map<string, number>();

  private readonly scriptHost: MerchantHost = {
    getQuestFlag: (p, n) => getQuestFlag(p.questFlags, n),
    setQuestFlag: (p, n, v) => setQuestFlag(p.questFlags, n, v),
    npcState: (p) => p.npcState,
    getStorage: (p) => p.storage,
    envir: (map) => this.tryEnvir(map),
    playerCount: (map) => {
      const env = this.envirs.get(map);
      if (!env) return 0;
      let count = 0;
      for (const p of this.players) if (p.envir === env && !p.ghost) count++;
      return count;
    },
    monsterCount: (map) => {
      const env = this.envirs.get(map);
      if (!env) return 0;
      let count = 0;
      for (const m of this.monsters()) if (m.envir === env && !m.death && !m.ghost) count++;
      return count;
    },
    clearMapMonsters: (map) => this.clearMapMonsters(map),
    giveSkill: (p, name, lv) => {
      const def = this.data.magicByName.get(name);
      if (!def || p.getMagic(def.id) || p.magics.length >= MAX_MAGICS) return;
      const m = { id: def.id, level: Math.min(3, Math.max(0, lv)), train: 0, key: 0 };
      p.magics.push(m);
      p.recalcAbility();
      p.send(makeMessage(SM_ADDMAGIC, { series: 1 }, encodeClientMagic(toClientMagic(def, m))));
    },
    delSkill: (p, name) => {
      const def = this.data.magicByName.get(name);
      if (!def) return;
      const idx = p.magics.findIndex((m) => m.id === def.id);
      if (idx < 0) return;
      p.magics.splice(idx, 1);
      p.recalcAbility();
      p.send(makeMessage(SM_DELMAGIC, { recog: def.id }));
    },
    setLevel: (p, lv) => {
      const prev = p.level;
      p.level = lv;
      p.maxExp = levelExp(this.data.exp, p.level);
      p.recalcAbility();
      p.hp = p.maxHp;
      p.mp = p.maxMp;
      p.send(makeMessage(SM_LEVELUP, { recog: p.exp, param: p.level }));
      p.send(abilityMessage(p));
      p.send(subAbilityMessage(p));
      healthSpellChanged(p);
      if (p.level !== prev && this.players.has(p)) this.guarded('save', () => this.savePlayer(p, this.lastTick));
    },
    gainExp: (p, exp) => {
      const prev = p.level;
      gainExp(this, p, exp);
      if (p.level !== prev && this.players.has(p)) this.guarded('save', () => this.savePlayer(p, this.lastTick));
    },
    recallMob: (p, name, count) => {
      for (let i = 0; i < count; i++) makeSlave(this, p, name, 3, 0, 100, this.lastTick);
    },
    killSlaves: (p) => {
      for (const s of p.slaves) if (!s.death && !s.ghost) s.hp = 0;
    },
    getPkPoint: (p) => p.pkPoint,
    setPkPoint: (p, value) => {
      p.pkPoint = Math.max(0, Math.min(10_000, value));
      refNameColor(this, p);
    },
    getGameGold: () => 0,
    setGameGold: () => {},
    getCreditPoint: () => 0,
    setCreditPoint: () => {},
    setTimeRecall: (p, map, x, y, untilAt) => { this.timeRecalls.set(p, { map, x, y, untilAt }); },
    clearTimeRecall: (p) => { this.timeRecalls.delete(p); },
    getGlobalVar: (index) => this.scriptGlobals.get(index) ?? 0,
    setGlobalVar: (index, value) => { this.scriptGlobals.set(index, value); },
    getGameTime: () => 1,
    getNow: () => new Date(),
    getOwnerGuild: () => this.castleMgr.ownGuild || '????',
    getCastleLord: () => this.castleMgr.lordName(),
    resolveExtraVar: (tag) => this.castleMgr.resolveVar(tag),
    npcRenderMain: (npc, _p, sayText) => this.castleMgr.npcRenderMain(npc, sayText),
    handleBuiltInNpc: (ctx, host, npc, p, lower, raw, now) => this.castleMgr.handleBuiltInNpc(ctx, host, npc, p, lower, raw, now),
    priceFor: (npc, p, rawPrice) => this.castleMgr.priceFor(npc.isCastle, p, rawPrice),
    onCastleIncome: (npc, amount) => this.castleMgr.onShopIncome(npc.isCastle, amount),
    broadcastMsg: (text) => {
      for (const pl of this.humans) {
        pl.send(makeMessage(SM_SYSMESSAGE, { recog: pl.id, param: makeWord(255, 56) }, encodeString(text)));
      }
    },
    sendSysMsg: (p, text, fColor = 255, bColor = 56) => {
      p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: makeWord(fColor, bColor) }, encodeString(text)));
    },
    log: (line) => this.opts.log?.(line),
    serverName: SERVER_NAME,
  };

  /** Not Delphi: called after every say, shout and whisper (BotManager: the bots hear and may answer). */
  readonly chatListeners: ((p: Player, text: string, channel: 'say' | 'shout' | 'whisper', to: Player | null) => void)[] = [];
  /** Not Delphi: called after a creature died, with the one that gets its exp (BotManager: kill and boss lines). */
  readonly killListeners: ((victim: Creature, killer: Creature | null, now: number) => void)[] = [];
  private readonly chatHost: ChatHost = {
    heard: (p, text, channel, to) => {
      for (const f of this.chatListeners) this.guarded('chat listener', () => f(p, text, channel, to));
    },
    players: this.humans,
    findPlayer: (name) => this.findPlayer(name),
    sendRef: (c, m, inc) => this.sendRef(c, m, inc),
    mapFlags: (map) => this.data.mapInfo.maps.get(map)?.flags,
    groupChat: (sender, msg) => sendGroupText(sender, msg),
    guildChat: (sender, msg) => this.guildMgr.chat(sender, msg),
    toggleGuildAuthAlly: (sender) => this.guildMgr.toggleAuthAlly(sender),
    guildAddMember: (sender, who) => this.guildMgr.addMember(sender, who),
    guildDelMember: (sender, who) => this.guildMgr.delMember(sender, who),
    guildMakeAlly: (sender) => this.guildMgr.makeAlly(sender),
    userMove: (pl, sx, sy, now) => cmdUserMoveXY(this, pl, sx, sy, now),
    serverName: SERVER_NAME,
  };

  constructor(private readonly opts: WorldOptions) {
    this.rng = opts.rng;
    this.data = opts.data ?? NO_DATA();
    this.scriptHost.freeTeleport = opts.freeTeleport === true;
    this.scriptHost.canEnterMap = (map) => this.clientHasMap(map);
    this.scriptHost.upgrade = {
      store: opts.db ? dbUpgradeStore(opts.db, () => Date.now()) : memoryUpgradeStore(),
      wallNow: () => Date.now(),
      gotoLabel: (npc, p, label) => { gotoLabel(this, this.scriptHost, npc, p, label, false, this.lastTick); },
      savePlayer: (p) => this.guarded('save', () => this.savePlayer(p, this.lastTick)),
      onIncome: (npc, amount) => this.castleMgr.onShopIncome((npc as Merchant).isCastle, amount),
    };
    this.makeIndex = opts.makeIndexStart ?? 0;
    this.market = new Market({
      std: (i) => this.data.stdByIndex.get(i),
      findPlayer: (name) => this.findPlayer(name),
      // Not guarded: a failed write must throw, so the market undoes the move and no item or gold is lost or doubled.
      savePlayer: (p) => this.savePlayer(p, this.lastTick),
      db: opts.db ?? null,
      wallNow: () => Date.now(),
    });
    this.scriptHost.marketSelect = (npc, p, label) => this.marketSelect(npc, p, label);
    this.guildMgr = new GuildManager({
      players: this.players,
      findPlayer: (name) => this.findPlayer(name),
      notifyMemberUpdate: (pl) => {
        refShowName(this, pl);
        refNameColor(this, pl);
      },
      castleOwnerGuild: () => this.castleMgr.ownGuild,
      castleName: () => this.castleMgr.castleName,
      db: opts.db,
    });
    this.castleMgr = new CastleManager({
      players: this.players,
      data: this.data,
      guildMgr: this.guildMgr,
      rng: this.rng,
      tryEnvir: (m) => this.tryEnvir(m),
      newId: () => this.newId(),
      registerStructure: (m) => { this.castleStructures.add(m); },
      sendRef: (c, msg, inc) => this.sendRef(c, msg, inc),
      broadcast: (text) => {
        for (const pl of this.players) {
          if (!pl.ghost) pl.send(makeMessage(SM_SYSMESSAGE, { recog: pl.id, param: makeWord(255, 56) }, encodeString(text)));
        }
      },
      refreshPlayerAppearance: (pl) => {
        refShowName(this, pl);
        refNameColor(this, pl);
      },
      refreshAreaState: (pl) => syncAreaState(this, pl),
      db: opts.db,
    }, () => this);
    const maps = new Set(opts.spawnMaps ?? []);
    if (maps.size === 0) {
      this.spawner = null;
    } else {
      const plan = spawnPlan(this.data, maps);
      this.spawner = new Spawner(plan.active, this.rng, (g, x, y, now) =>
        this.createMonster(g.def, g.entry.map, x, y, now, g.entry.line));
    }
    this.loadMerchantsAndNpcs();
    this.castleMgr.initStructures(0);
    this.monsterSiege = this.makeMonsterSiege(opts.monsterSiege ?? MONSTER_SIEGE_CONFIG);
  }

  /** The 怪物攻城 event with this world as its host (spawn, remove, announce). */
  private makeMonsterSiege(cfg: MonsterSiegeConfig): MonsterSiege<Monster> {
    const { tiers, dropped } = usableTiers(cfg, this.data.monsters, (r) => SUPPORTED_RACES.has(r));
    if (dropped.length > 0 && this.data.monsters.size > 0) this.opts.log?.(`[怪物攻城] monsters not used: ${dropped.join(', ')}`);
    return new MonsterSiege<Monster>(cfg, tiers, {
      broadcast: (text) => this.broadcastSys(text),
      random: (n) => this.rng.random(n),
      remove: (m, now) => this.makeGhost(m, now),
      spawn: (o, now) => {
        const def = this.data.monsters.get(o.name);
        if (!def || !this.tryEnvir(o.town.map)) return null;
        const x = o.x - o.r + this.rng.random(o.r * 2 + 1);
        const y = o.y - o.r + this.rng.random(o.r * 2 + 1);
        const m = this.createMonster(def, o.town.map, x, y, now, null);
        if (!m) return null;
        this.tuneSiegeMonster(m);
        m.siegeTown = o.town.key;
        if (o.hpScale !== 1) m.hp = m.maxHp = Math.max(1, Math.round(def.hp * o.hpScale));
        if (!o.dropLoot) {
          m.gold = 0;
          m.items = [];
        }
        // Statues (race 101/102) wake at once: a siege monster does not wait as stone.
        if (m.stoneMode) meltStoneSingle(this, m);
        this.extraMonsters.add(m);
        return m;
      },
    });
  }

  /** SM_SYSMESSAGE to every player (the castle notices use the same colours). */
  broadcastSys(text: string): void {
    for (const pl of this.players) {
      if (!pl.ghost) pl.send(makeMessage(SM_SYSMESSAGE, { recog: pl.id, param: makeWord(255, 56) }, encodeString(text)));
    }
  }

  /** Player kills in a row per player (reset when the player dies). */
  private readonly streaks = new WeakMap<Player, number>();

  /** 【连杀】 notice when a player kills 3+ players in a row; a broken streak of 3+ is announced too. */
  private streakNotice(dead: Player, killer: Player | null): void {
    const lost = this.streaks.get(dead) ?? 0;
    this.streaks.delete(dead);
    if (!killer) {
      if (lost >= 3) this.broadcastSys(`【连杀】${dead.name} 的 ${lost} 连杀被终结了！`);
      return;
    }
    const n = (this.streaks.get(killer) ?? 0) + 1;
    this.streaks.set(killer, n);
    if (lost >= 3) this.broadcastSys(`【连杀】${killer.name} 终结了 ${dead.name} 的 ${lost} 连杀！`);
    if (n >= 3) this.broadcastSys(`【连杀】${killer.name} 已连续击杀 ${n} 名玩家！`);
  }

  /** The top level of each job so far (from the DB at the first use): only a new top milestone is announced. */
  private topLevel: Map<number, number> | null = null;

  /** 【升级】 notice when a player is the first of its job to reach a milestone level. */
  private levelNotice(p: Player, before: number): void {
    this.topLevel ??= this.opts.db?.maxLevelByJob() ?? new Map();
    const top = Math.max(this.topLevel.get(p.job) ?? 0, before);
    const hit = LEVEL_MILESTONES.filter((l) => l > top && l <= p.level).at(-1);
    this.topLevel.set(p.job, Math.max(top, p.level));
    if (hit === undefined) return;
    this.broadcastSys(`【升级】${p.name} 成为第一位达到 ${hit} 级的${JOB_NAMES[p.job] ?? ''}！`);
  }

  /** Per boss name: when its last 【击杀】 notice went out (rate-limited to BOSS_KILL_NOTICE_MS). */
  private readonly killNoticeAt = new Map<string, number>();

  /** World notices for a monster's death: a boss kill (rate-limited per boss name), and each top weapon it dropped. */
  private killNotices(m: Monster, killer: Creature | null, topLoot: readonly string[], now: number): void {
    const who = killer instanceof Player ? killer.name : null;
    const where = this.data.mapInfo.maps.get(m.envir.name)?.title || m.envir.name;
    if (BOSS_NAMES.has(m.def.name)) {
      const last = this.killNoticeAt.get(m.def.name);
      if (last === undefined || now - last >= BOSS_KILL_NOTICE_MS) {
        this.killNoticeAt.set(m.def.name, now);
        this.broadcastSys(who ? `【击杀】${who} 在${where}击败了 ${m.def.name}！` : `【击杀】${m.def.name} 在${where}倒下了！`);
      }
    }
    for (const item of topLoot) this.broadcastSys(`【宝物】${m.def.name} 在${where}掉落了 ${item}${who ? `，${who} 获得掉落权` : ''}！`);
  }

  /** SM_SYSMESSAGE to one player (same colours as broadcastSys). */
  sysMessage(p: Player, text: string): void {
    if (!p.ghost) p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: makeWord(255, 56) }, encodeString(text)));
  }

  siegeGoal(town: string): SiegeGoal | null {
    let g = this.siegeGoals.get(town);
    if (g !== undefined) return g;
    const cfg = this.monsterSiege.cfg;
    const t = cfg.towns.find((o) => o.key === town);
    const env = t ? this.tryEnvir(t.map) : undefined;
    g = t && env
      ? { map: t.map, flow: SiegeFlow.build(env, t.center.x, t.center.y, cfg.flowRadius), arrive: cfg.arriveRadius, roam: SAFE_ZONE_RADIUS }
      : null;
    this.siegeGoals.set(town, g);
    return g;
  }

  /**
   * Not Delphi (怪物攻城): a siege monster sees farther and looks for players more often than a normal one, so it
   * attacks the defenders instead of roaming past them (user request 2026-12-01).
   */
  private tuneSiegeMonster(m: Monster): void {
    const cfg = this.monsterSiege.cfg;
    m.isSiegeMonster = true;
    m.viewRange = Math.max(m.viewRange, cfg.viewRange);
    m.searchTime = cfg.searchMs;
    m.idleSearchMs = cfg.searchMs;
    m.retargetMs = cfg.retargetMs;
  }

  adoptSiegeMonster(m: Monster, town: string): void {
    this.monsterSiege.adopt(m, town);
    if (m.isSiegeMonster) this.tuneSiegeMonster(m);
  }

  get taoist(): TaoistOptions | undefined {
    return this.opts.taoist;
  }

  get autoFireSword(): boolean {
    return this.opts.autoFireSword === true;
  }

  get home(): HomePoint {
    return this.opts.home;
  }

  get safeZones(): readonly SafePoint[] | undefined {
    return this.opts.safeZones;
  }

  guildRelation(a: Player, b: Player) {
    return this.guildMgr.relation(a, b);
  }

  areGuildMates(a: Player, b: Player): boolean {
    const ga = this.guildMgr.guildOfPlayer(a.name)?.guild;
    return Boolean(ga && ga === this.guildMgr.guildOfPlayer(b.name)?.guild);
  }

  inGuildWarArea(c: Creature): boolean {
    return !inSafeArea(c, this);
  }

  guildShowInfo(p: Player) {
    return this.guildMgr.showInfo(p);
  }

  isFreePk(c: Creature): boolean {
    return Boolean(this.data.mapInfo.maps.get(c.envir.name)?.flags.fight) || this.castleMgr.isFreePk(c);
  }

  castleSide(p: Player): 'owner' | 'attacker' | 'none' {
    return this.castleMgr.castleSide(p);
  }

  castleSiegeActiveOn(c: Creature): boolean {
    return this.castleMgr.underWar && this.castleMgr.inWarArea(c.envir.name, c.x, c.y);
  }

  onDealComplete(a: Player, b: Player): void {
    this.guarded('save', () => {
      this.savePlayer(a, this.lastTick);
      this.savePlayer(b, this.lastTick);
    });
  }

  /** LocalDB.pas:1088-1150, 1429-1481: spawns merchants and type-0 NPCs for maps present on disk. */
  private loadMerchantsAndNpcs(): void {
    for (const entry of this.data.merchants) {
      let env: Envir<Creature>;
      try {
        env = this.envir(entry.map);
      } catch {
        continue;
      }
      const rawKey = `${entry.script.replaceAll('\\', '/')}-${entry.map}`;
      const rawScript = this.data.marketScripts.get(rawKey.toLowerCase()) ?? this.data.marketScripts.get(rawKey) ?? '';
      const m = new Merchant(
        this.newId(), entry.name, env, entry.x, entry.y, entry.flag & 7, entry.appr, parseNpcScript(rawScript, true), 0, entry.isCastle,
      );
      m.scriptKey = `${entry.script.replaceAll('\\', '/')}-${entry.map}`;
      env.add(m);
      this.merchants.set(m.id, m);
      m.refillGoods(this, 0, true);
    }
    for (const entry of this.data.npcs) {
      if (entry.type !== 0 && entry.type !== 1 && entry.type !== 2) continue;
      let env: Envir<Creature>;
      try {
        env = this.envir(entry.map);
      } catch {
        continue;
      }
      const rawKey = `${entry.name}-${entry.map}`;
      const rawScript = this.data.npcScripts.get(rawKey.toLowerCase()) ?? this.data.npcScripts.get(rawKey) ?? '';
      const n = new Npc(
        this.newId(), entry.name, env, entry.x, entry.y, entry.flag & 7, entry.appr, parseNpcScript(rawScript, false), false, 0, entry.type,
      );
      env.add(n);
      this.npcs.set(n.id, n);
    }
  }

  /** The time of the last tick (game clock). */
  get lastTickTime(): number {
    return this.lastTick;
  }

  /** The world home point (new characters start here; HomeMap/HomeX/HomeY). */
  get homePoint(): HomePoint {
    return this.opts.home;
  }

  /** M10: the client can draw this map (WorldOptions.clientMaps; MapInfo fileId aliases resolved). */
  clientHasMap(name: string): boolean {
    if (!this.opts.clientMaps) return true;
    this.clientMapSet ??= new Set(this.opts.clientMaps.map((m) => m.toUpperCase()));
    return this.clientMapSet.has((this.data.mapInfo.maps.get(name)?.fileId ?? name).toUpperCase());
  }

  /**
   * A move to this map can succeed: the client can draw it and its map file loads (spaceMove refuses the others).
   * The answer per map name is kept: the bots ask it for every gate many times a second.
   */
  canEnterMap(name: string): boolean {
    let ok = this.enterable.get(name);
    if (ok === undefined) {
      ok = this.clientHasMap(name) && this.tryEnvir(name) !== undefined;
      this.enterable.set(name, ok);
    }
    return ok;
  }

  /** Loads a map on first use (resolving MapInfo fileId aliases). Throws if the map file cannot be read. */
  envir(name: string): Envir<Creature> {
    let e = this.envirs.get(name);
    if (!e) {
      const fileId = this.data.mapInfo.maps.get(name)?.fileId ?? name;
      e = new Envir<Creature>(name, walkGridFromMap(this.opts.loadMap(fileId)));
      this.envirs.set(name, e);
    }
    return e;
  }

  /** Not Delphi (bot panel): the maps loaded so far. */
  loadedEnvirs(): IterableIterator<Envir<Creature>> {
    return this.envirs.values();
  }

  tryEnvir(name: string): Envir<Creature> | undefined {
    const existing = this.envirs.get(name);
    if (existing) return existing;
    try {
      return this.envir(name);
    } catch {
      return undefined;
    }
  }

  /** Unique ids for players and monsters (Delphi uses the object pointer). */
  newId(): number {
    return this.nextId++;
  }

  nextItemId(): number {
    return this.itemId++;
  }

  /** Not Delphi: the kill EXP per map since the start (all players, bots only, kills), for the bot panel. */
  /** Not Delphi: the market 寄售 (market.ts), open at every warehouse keeper. */
  readonly market: Market;
  readonly killExp = new Map<string, { exp: number; botExp: number; kills: number }>();

  recordKillExp(map: string, exp: number, botExp: number): void {
    let k = this.killExp.get(map);
    if (!k) this.killExp.set(map, (k = { exp: 0, botExp: 0, kills: 0 }));
    k.exp += exp;
    k.botExp += botExp;
    k.kills++;
  }

  /** GetItemNumber (M2Share.pas:3610-3618) from blocks reserved in the database (meta item_seq), so a restart never reuses one. */
  nextMakeIndex(): number {
    const reserve = this.opts.reserveMakeIndexes;
    if (!reserve) return ++this.makeIndex;
    if (this.makeIndex >= this.makeIndexLimit) {
      const first = reserve(MAKE_INDEX_BLOCK);
      this.makeIndex = first - 1;
      this.makeIndexLimit = first + MAKE_INDEX_BLOCK - 1;
    }
    return ++this.makeIndex;
  }

  /** A new item by name (CopyToUserItemFromName, UsrEngn.pas:1609-1632): Dura = DuraMax, a new MakeIndex. */
  makeItem(name: string): UserItem | null {
    const std = this.data.stdItems.get(name);
    return std ? { makeIndex: this.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax } : null;
  }

  /** TPlayObject.UserLogon m_boNewHuman (ObjBase.pas:16400-16427): candle, small HP potion, wooden sword, cloth. */
  starterItems(sex: number): UserItem[] {
    const s = STARTER_ITEMS;
    return [s.candle, s.drug, s.sword, sex === 0 ? s.clothMan : s.clothWoman].flatMap((n) => {
      const it = this.makeItem(n);
      return it ? [it] : [];
    });
  }

  nextEventId(): number {
    return this.eventId++;
  }

  /** TEventManager.AddEvent + the viewers' next scan: players in view of the cell get SM_SHOWEVENT now. */
  addEvent(e: MapEvent): void {
    this.events.push(e);
    for (const p of this.humans) {
      if (p.envir !== e.envir || Math.abs(p.x - e.x) > VIEW_RANGE || Math.abs(p.y - e.y) > VIEW_RANGE) continue;
      p.knownEvents.add(e);
      p.send(showEventMessage(e));
    }
  }

  eventAt(envir: Envir<Creature>, x: number, y: number): MapEvent | null {
    return this.events.find((e) => !e.closed && e.envir === envir && e.x === x && e.y === y) ?? null;
  }

  addMagicEvent(g: MagicEventGroup): void {
    this.magicEvents.push(g);
  }

  /** TEventManager.Run + ProcessEvents: run due events; a closed event is removed and hidden from its viewers. */
  private processEvents(now: number): void {
    for (let i = this.magicEvents.length - 1; i >= 0; i--) {
      const g = this.magicEvents[i];
      if (!magicEventDone(g, now)) continue;
      for (const e of g.events) e.closed = true;
      this.magicEvents.splice(i, 1);
    }
    for (let i = this.events.length - 1; i >= 0; i--) {
      const e = this.events[i];
      if (!e.closed && now - e.runStart > EVENT_RUN_MS) {
        e.runStart = now;
        runEvent(this, e, now);
      }
      if (!e.closed) continue;
      this.events.splice(i, 1);
      for (const p of this.humans) if (p.knownEvents.delete(e)) p.send(hideEventMessage(e));
    }
  }

  later(at: number, fn: (now: number) => void): void {
    this.delayed.push({ at, seq: this.delayedSeq++, fn });
  }

  *monsters(): Generator<Monster> {
    if (this.spawner) yield* this.spawner.monsters();
    yield* this.extraMonsters;
    yield* this.castleStructures;
  }

  /** TUserEngine login (UsrEngn.pas:496-527, 576-607, 629-652) + TPlayObject.UserLogon (ObjBase.pas:16344-16570). */
  enter(ch: CharacterState, saved: SavedPosition, send: (m: GameMessage) => void, now = 0, bot = false): Player {
    const { home, rng } = this.opts;
    let mapName = saved.map;
    let x = saved.x;
    let y = saved.y;
    let character = ch;
    if (ch.hp === 0) {
      // UsrEngn.pas:576-607: dead red names respawn at RedHome ('3', 845, 674), defending castle members at Sabuk home, others at home.
      const redEnv = pkLevel(ch.pkPoint ?? 0) >= 2 ? this.tryEnvir(RED_HOME.map) : undefined;
      const gName = this.guildMgr.guildOfPlayer(ch.name)?.guild.name;
      const isCastleDef = this.castleMgr.underWar && this.castleMgr.ownGuild !== ''
        && Boolean(gName && gName.toLowerCase() === this.castleMgr.ownGuild.toLowerCase());
      const sabukEnv = isCastleDef ? this.tryEnvir(SABUK_HOME.map) : undefined;
      if (redEnv && RED_HOME.x < redEnv.width && RED_HOME.y < redEnv.height) {
        mapName = RED_HOME.map;
        x = RED_HOME.x - 6 + rng.random(13);
        y = RED_HOME.y - 6 + rng.random(13);
      } else if (sabukEnv && SABUK_HOME.x < sabukEnv.width && SABUK_HOME.y < sabukEnv.height) {
        mapName = SABUK_HOME.map;
        x = SABUK_HOME.x - 3 + rng.random(7);
        y = SABUK_HOME.y - 3 + rng.random(7);
      } else {
        // The character's own home (m_sHomeMap), when its map is loaded.
        const own = ch.home && this.tryEnvir(ch.home.map) ? ch.home : home;
        mapName = own.map;
        x = own.x - 2 + rng.random(5);
        y = own.y - 2 + rng.random(5);
      }
      character = { ...ch, hp: REVIVE_HP, incHealth: 0, incSpell: 0 };
    } else if (mapName === '') {
      // A new character: GetRandHomeX/Y (UsrEngn.pas:2484-2492).
      mapName = home.map;
      x = home.x - 2 + rng.random(3);
      y = home.y - 2 + rng.random(3);
    }
    let env: Envir<Creature>;
    try {
      env = this.envir(mapName);
    } catch (e) {
      this.opts.log?.(`map ${mapName}: ${(e as Error).message}; using the home point`);
      env = this.envir(home.map);
      x = home.x;
      y = home.y;
    }
    for (let n = 0; n < 5 && !env.canWalk(x, y, true); n++) {
      x = x - 3 + rng.random(6);
      y = y - 3 + rng.random(6);
    }
    if (!env.canWalk(x, y, true)) {
      env = this.envir(home.map);
      x = home.x;
      y = home.y;
    }
    const p = new Player(
      this.newId(), character, env, x, y, saved.dir & 7, send, now, (i) => this.data.stdByIndex.get(i), (id) => this.data.magics.get(id),
    );
    p.maxExp = levelExp(this.data.exp, p.level);
    // Not Delphi: MIR2_TAOIST_SPEED and HERO_SPEED_MULTIPLIER scale speed; the client takes at most x3 (SM_SERVERCONFIG Tag).
    // An AI bot keeps the Delphi rate (speed 1): the speed options are for the human players.
    const taoMult = p.job === JOB_TAOIST ? this.opts.taoist?.speed ?? 1 : 1;
    const heroMult = HERO_SPEED_MULTIPLIER.get(p.name) ?? 1;
    p.speed = bot ? 1 : Math.min(MAX_PLAYER_SPEED, (this.opts.playerSpeed ?? 1) * taoMult * heroMult);
    p.bot = bot;
    if (!bot) {
      p.luckBonus = HERO_LUCK.get(p.name) ?? 0;
      if (p.luckBonus !== 0) p.recalcAbility();
      const defaults = [...(HERO_DEFAULT_MAGICS.get(p.name) ?? []), ...(HUMAN_JOB_MAGICS.get(p.job) ?? [])];
      if (defaults.length > 0) {
        for (const id of defaults) {
          if (this.data.magics.has(id) && !p.getMagic(id) && p.magics.length < MAX_MAGICS) {
            p.magics.push({ id, level: 0, train: 0, key: 0 });
          }
        }
      }
    }
    env.add(p);
    this.players.add(p);
    this.byName.set(p.name.toLowerCase(), p);
    if (!bot) this.humans.add(p);
    // Bots save at spread times, so 1000 bots do not all save in one tick.
    p.saveAt = now + (bot ? SAVE_INTERVAL_MS / 2 + this.rng.random(SAVE_INTERVAL_MS) : SAVE_INTERVAL_MS);
    if (!bot) this.sendLogon(p);
    else this.sendRef(p, actorMessage(SM_TURN, p, false, null, this));
    return p;
  }

  /**
   * RM_LOGON (ObjBase.pas:5616-5627): SM_NEWMAP, SM_LOGON, SM_USERNAME (2638-2652); then the UserLogon messages
   * (16584-16591) SM_ABILITY, SM_SUBABILITY, SM_CHARSTATUSCHANGED (RecalcAbilitys), SM_SENDUSEITEMS, SM_BAGITEMS
   * (Delphi sends the bag on CM_QUERYBAGITEMS) and SM_SENDMYMAGIC (RM_SENDMYMAGIC, 16573). Then SendRefMsg(RM_TURN).
   */
  private sendLogon(p: Player): void {
    p.send(makeMessage(SM_NEWMAP, { recog: p.id, param: p.x, tag: p.y, series: 0 }, encodeString(p.envir.name)));
    p.send(makeMessage(SM_LOGON, actorHeader(p.id, p.x, p.y, p.dir), encodeLogon({ feature: p.feature(), status: p.charStatus, featureEx: 0 })));
    p.send(makeMessage(SM_USERNAME, { recog: p.id, param: actorNameColorFor(p, p, this) }, encodeString(actorShowNameFor(p, this))));
    p.send(abilityMessage(p));
    p.send(subAbilityMessage(p));
    p.send(charStatusMessage(p));
    p.send(useItemsMessage(p));
    const items = p.bag.flatMap((it) => {
      const std = this.data.stdByIndex.get(it.index);
      return std ? [toClientItem(std, it)] : [];
    });
    p.send(makeMessage(SM_BAGITEMS, { recog: p.id, series: items.length }, encodeItemList(items)));
    p.send(sendMyMagicMessage(p));
    warriorLogon(p);
    if (getAllowGroup(p)) p.send(makeMessage(SM_GROUPMODECHANGED, { param: 1 }));
    if (this.guildMgr.guildOfPlayer(p.name)) this.guildMgr.sendChangeGuildName(p);
    syncAreaState(this, p);
    this.sendServerConfig(p);
    this.sendMapDescription(p);
    this.sendRef(p, actorMessage(SM_TURN, p, false, null, this));
  }

  /**
   * SendServerConfig (ObjBase.pas:16803-16844), after RM_LOGON and RM_CHANGEMAP: g_Config.ClientConf with the run flags
   * (no run-through here, all 0), wSpellTime = MagicHitIntervalTime + 300 and wHitIime = HitIntervalTime + 500.
   */
  private sendServerConfig(p: Player): void {
    const conf: ClientConf = {
      ...DELPHI_CLIENT_CONF,
      wSpellTime: MAGIC_HIT_INTERVAL_MS + 300,
      wHitTime: HIT_INTERVAL_MS + 500,
      boShowRedHPLable: this.opts.showHpBar === true,
      boShowHPNumber: this.opts.showHpNumber === true,
    };
    // Recog = MakeLong(MakeWord(RunHuman, RunMon), MakeWord(RunNpc, WarRunAll)); Param = MakeWord(5, 0).
    // Not Delphi: Tag = player speed x 100 (MIR2_PLAYER_SPEED); Delphi sends 0, which the client reads as 100.
    const tag = p.speed === 1 ? 0 : Math.round(p.speed * 100);
    const series = this.autoFireSword ? SERVER_CONFIG_AUTO_FIRE_SWORD : 0;
    p.send(makeMessage(SM_SERVERCONFIG, { recog: 0, param: 5, tag, series }, encodeClientConf(conf)));
  }

  /**
   * SendMapDescription (ObjBase.pas:16316-16324), sent after RM_LOGON and RM_CHANGEMAP: the MapInfo title.
   * Recog is the map music id; map music is not ported, so it is always -1 (no MUSIC flag).
   */
  private sendMapDescription(p: Player): void {
    const title = this.data.mapInfo.maps.get(p.envir.name)?.title ?? '';
    p.send(makeMessage(SM_MAPDESCRIPTION, { recog: -1 }, encodeString(title)));
  }

  /**
   * Logout or disconnect (TPlayObject.Disappear, ObjBase.pas:15470-15485): viewers get SM_DISAPPEAR at once, spell Hide
   * (`STATE_TRANSPARENT`, 15473) is cleared, active trade/group/chat/recall state end, and slaves vanish 1 s later.
   * Returns what to save.
   */
  leave(p: Player): CharacterSave {
    p.autoHunt.enabled = false;
    clearAutoHuntState(p);
    clientCancelDeal(this, p);
    resetDealState(p);
    p.ghost = true;
    p.ghostTick = this.lastTick;
    if (p.hideMode) {
      p.statusTimes[STATE_TRANSPARENT] = 0;
      p.hideMode = false;
    }
    leaveGroup(p);
    resetChatState(p);
    this.timeRecalls.delete(p);
    p.envir.remove(p);
    this.players.delete(p);
    if (this.byName.get(p.name.toLowerCase()) === p) this.byName.delete(p.name.toLowerCase());
    this.humans.delete(p);
    this.forget(p);
    return this.snapshot(p);
  }

  /** What the database keeps of a player (logout, periodic save, level-up; decision D4 keeps escrowed deal items/gold). */
  snapshot(p: Player): CharacterSave {
    const row = (it: BagItemRow): BagItemRow =>
      it.values
        ? { makeIndex: it.makeIndex, index: it.index, dura: it.dura, duraMax: it.duraMax, values: [...it.values] }
        : { makeIndex: it.makeIndex, index: it.index, dura: it.dura, duraMax: it.duraMax };
    const bag = [...p.bag, ...escrowedItems(p)].map(row);
    const useItems = p.useItems.map((u) => (u ? row(u) : null));
    return {
      map: p.envir.name, x: p.x, y: p.y, dir: p.dir, level: p.level, exp: p.exp, gold: p.gold + escrowedGold(p),
      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: p.death ? 0 : p.incHealth, incSpell: p.death ? 0 : p.incSpell, bag, useItems,
      magics: p.magics.map((m) => ({ ...m })),
      storage: p.storage.map(row),
      questFlags: new Uint8Array(p.questFlags),
      allowGroup: getAllowGroup(p),
      pkPoint: p.pkPoint,
      attackMode: p.attackMode,
      allowGuild: p.allowGuild,
      allowDeal: p.allowDeal,
      banGuildChat: p.banGuildChat,
      ...(p.home ? { home: { ...p.home } } : {}),
    };
  }

  /** Saves every player now (crash handler). One failed save does not stop the others. Returns how many were saved. */
  saveAll(): number {
    let n = 0;
    for (const p of this.players) {
      this.guarded('save all', () => {
        this.savePlayer(p, this.lastTick);
        n++;
      });
    }
    return n;
  }

  /** Periodic and level-up save. A failed save is logged; the next interval tries again. */
  private savePlayer(p: Player, now: number): void {
    p.saveAt = now + SAVE_INTERVAL_MS;
    this.opts.save?.(p.name, this.snapshot(p));
  }

  /** Removes floor items older than ClearDropOnFloorItemTime on every loaded map; viewers get SM_ITEMHIDE at their next scan. */
  private sweepFloorItems(now: number): void {
    for (const env of this.envirs.values()) {
      for (const it of env.allItems()) if (now - it.addTime > CLEAR_FLOOR_ITEM_MS) env.removeItem(it);
    }
  }

  /** Every viewer that knows c gets SM_DISAPPEAR and forgets it. */
  private forget(c: Creature): void {
    for (const o of this.humans) {
      const wasVisible = o.visible.delete(c);
      if (o.known.delete(c) || wasVisible) o.send(makeMessage(SM_DISAPPEAR, { recog: c.id }));
    }
  }

  /** AddBaseObject (UsrEngn.pas:1819-2003): roll, place (31 tries), add to the map, announce. */
  createMonster(def: MonsterDef, mapName: string, x: number, y: number, now: number, genLine: number | null): Monster | null {
    const env = this.envir(mapName);
    const m = Monster.create(this, this.newId(), def, env, x, y, now);
    const pos = placeMonster(this.rng, x, y, env.width, env.height, (cx, cy) => env.canWalk(cx, cy));
    if (!pos) return null;
    m.x = pos.x;
    m.y = pos.y;
    m.genLine = genLine;
    env.add(m);
    this.sendRef(m, actorMessage(SM_TURN, m));
    return m;
  }

  /** RegenMonsterByName for summons (UsrEngn.pas:2053-2075): no drops (a slave carries nothing). */
  regenMonster(name: string, envir: Envir<Creature>, x: number, y: number, now: number): Monster | null {
    const def = this.data.monsters.get(name);
    if (!def) return null;
    const m = this.createMonster(def, envir.name, x, y, now, null);
    if (!m) return null;
    m.gold = 0;
    m.items = [];
    this.extraMonsters.add(m);
    return m;
  }

  /** Test hook only (MIR2_TEST_HOOKS): a monster by name at a cell, with optional fixed HP and gold. */
  spawnTestMonster(name: string, mapName: string, x: number, y: number, now: number, o: SpawnOverrides = {}): Monster | null {
    const def = this.data.monsters.get(name);
    if (!def) return null;
    const m = this.createMonster(def, mapName, x, y, now, null);
    if (!m) return null;
    if (o.hp !== undefined) m.hp = m.maxHp = o.hp;
    if (o.gold !== undefined) {
      m.gold = o.gold;
      m.items = [];
    }
    this.extraMonsters.add(m);
    return m;
  }

  /** Test hook only (MIR2_TEST_HOOKS): set HP (alive players) and tell the client. */
  testSetHp(p: Player, hp: number): void {
    if (p.death) return;
    p.hp = Math.min(hp, p.maxHp);
    healthSpellChanged(p);
  }

  /**
   * Test hook only (MIR2_TEST_HOOKS): set the level (1..MAX_UP_LEVEL), 0 exp, full HP/MP; SM_LEVELUP, SM_ABILITY,
   * SM_SUBABILITY and SM_HEALTHSPELLCHANGED as after a real level-up (death.ts gainExp).
   */
  testSetLevel(p: Player, level: number): void {
    if (p.death) return;
    p.level = level;
    p.exp = 0;
    p.maxExp = levelExp(this.data.exp, level);
    p.recalcAbility();
    p.hp = p.maxHp;
    p.mp = p.maxMp;
    p.send(makeMessage(SM_LEVELUP, { recog: p.exp, param: p.level }));
    p.send(abilityMessage(p));
    p.send(subAbilityMessage(p));
    healthSpellChanged(p);
  }

  /** Test hook only (MIR2_TEST_HOOKS): a new item in the bag with SM_ADDITEM and SM_WEIGHTCHANGED. */
  testGiveItem(p: Player, name: string): boolean {
    if (p.bag.length >= MAX_BAG_ITEMS) return false;
    const it = this.makeItem(name);
    if (!it) return false;
    p.bag.push(it);
    const add = addItemMessage(p, it);
    if (add) p.send(add);
    weightChanged(p);
    return true;
  }

  /** Test hook only (MIR2_TEST_HOOKS): sets gold and sends SM_GOLDCHANGED. */
  testSetGold(p: Player, gold: number): void {
    p.gold = gold;
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
  }

  /** Test hook only (MIR2_TEST_HOOKS): sets PK points and updates observer name colors. */
  testSetPkPoint(p: Player, pkPoint: number): void {
    p.pkPoint = Math.max(0, Math.min(10_000, pkPoint));
    refNameColor(this, p);
  }

  /** Test hook only (MIR2_TEST_HOOKS): assigns chief/member to a guild directly. */
  testSetGuild(p: Player, guildName: string, asChief: boolean): void {
    this.guildMgr.testAssignGuild(p, guildName, asChief);
  }

  /** Test hook only (MIR2_TEST_HOOKS): updates bag item durability and resends full SM_BAGITEMS. */
  testSetBagDura(p: Player, name: string, dura: number, duraMax?: number): boolean {
    const ui = p.bag.find((it) => this.data.stdByIndex.get(it.index)?.name === name);
    if (!ui) return false;
    ui.dura = dura;
    if (duraMax !== undefined) ui.duraMax = duraMax;
    const items = p.bag.flatMap((it) => {
      const std = this.data.stdByIndex.get(it.index);
      return std ? [toClientItem(std, it)] : [];
    });
    p.send(makeMessage(SM_BAGITEMS, { recog: p.id, series: items.length }, encodeItemList(items)));
    return true;
  }

  /** Clears all non-player, non-NPC, non-slave monsters on a loaded map (MONCLEAR script action). */
  clearMapMonsters(map: string): void {
    const env = this.envirs.get(map);
    if (!env) return;
    for (const o of env.objectsInRange(0, 0, Math.max(env.width, env.height))) {
      if (!o.isPlayer && !o.isNpc && !o.master && !(o as Monster).castleOwned && !o.ghost) this.makeGhost(o, this.lastTick);
    }
  }

  clickNpc(p: Player, npcId: number, now: number): void {
    const npc = this.merchants.get(npcId) ?? this.npcs.get(npcId);
    if (npc) runClickNpc(this, this.scriptHost, npc, p, now);
  }

  merchantDlgSelect(p: Player, npcId: number, rawData: string, now: number): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) {
      merchantUserSelect(this, this.scriptHost, merchant, p, rawData, now);
      return;
    }
    const npc = this.npcs.get(npcId);
    if (npc) selectNpcLabel(this, this.scriptHost, npc, p, rawData, now);
  }

  querySellPrice(p: Player, npcId: number, makeIndex: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientQuerySellPrice(merchant, p, makeIndex, itemName);
  }

  sellItem(p: Player, npcId: number, makeIndex: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientSellItem(this, merchant, p, makeIndex, itemName);
  }

  buyItem(p: Player, npcId: number, makeIndex: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientBuyItem(this, merchant, p, itemName, makeIndex, this.scriptHost);
  }

  /** Not Delphi: a market link of a warehouse keeper: `@mk_0`..`@mk_7` (MARKET_MINE) opens a list, `@mk_sell` the sell box. */
  private marketSelect(npc: Merchant, p: Player, label: string): boolean {
    if (label === '@mk_sell') {
      p.send(makeMessage(SM_MARKET_SELLBOX, { recog: npc.id }));
      return true;
    }
    const kind = Number(label.slice(4));
    if (!Number.isInteger(kind) || kind < 0 || (kind >= MARKET_KIND_NAMES.length && kind !== MARKET_MINE)) return false;
    this.sendMarketList(p, npc, kind, 0);
    return true;
  }

  private marketNpc(p: Player, npcId: number): Merchant | null {
    const npc = this.merchants.get(npcId);
    return npc && npc.script.byLabel.has('@market') && canInteract(p, npc) ? npc : null;
  }

  private sendMarketList(p: Player, npc: Merchant, kind: number, page: number): void {
    const b = this.market.page(p, kind, page);
    p.send(makeMessage(SM_MARKET_LIST, { recog: npc.id, param: b.kind, tag: b.page, series: b.pages }, encodeMarketList(b)));
  }

  private marketSay(p: Player, npc: Merchant, text: string): void {
    const say = `${text}\\ <返回/@market>`;
    p.npcState.canJumpLabels = extractJumpLabels(say);
    p.send(makeMessage(SM_MERCHANTSAY, { recog: npc.id, param: 0 }, encodeString(`${npc.name}/${say}`)));
  }

  /** CM_MARKET_LIST. */
  marketList(p: Player, npcId: number, kind: number, page: number): void {
    const npc = this.marketNpc(p, npcId);
    if (npc && ((kind >= 0 && kind < MARKET_KIND_NAMES.length) || kind === MARKET_MINE)) this.sendMarketList(p, npc, kind, page);
  }

  /** CM_MARKET_BUY: the list is sent again (the bought row is gone, or the new price shows). */
  marketBuy(p: Player, npcId: number, makeIndex: number, seen: number, kind: number, page: number): void {
    const npc = this.marketNpc(p, npcId);
    if (!npc) return;
    const why = this.market.buy(p, makeIndex, seen);
    if (why) this.marketSay(p, npc, why);
    this.sendMarketList(p, npc, kind, page);
  }

  /** CM_MARKET_SELL: SM_MARKET_SELL_RESULT tells the sell box to drop the item (ok) or give it back (fail). */
  marketSell(p: Player, npcId: number, makeIndex: number, price: number): void {
    const npc = this.marketNpc(p, npcId);
    const why = npc ? this.market.list(p, makeIndex, price) : '离保管员太远了。';
    p.send(makeMessage(SM_MARKET_SELL_RESULT, { recog: npcId, param: why ? 0 : 1 }));
    if (npc) this.marketSay(p, npc, why ?? `已寄售，价格 ${price} 金币。卖出后金币直接存入你的角色。`);
  }

  /** CM_MARKET_TAKEBACK. */
  marketTakeBack(p: Player, npcId: number, makeIndex: number): void {
    const npc = this.marketNpc(p, npcId);
    if (!npc) return;
    const why = this.market.takeBack(p, makeIndex);
    if (why) this.marketSay(p, npc, why);
    this.sendMarketList(p, npc, MARKET_MINE, 0);
  }

  /** ObjBase.pas:18000-18010 ClientMakeDrugItem (CM_USERMAKEDRUGITEM). */
  makeDrugItem(p: Player, npcId: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientMakeDrugItem(this, merchant, p, itemName);
  }

  getDetailItem(p: Player, npcId: number, topLine: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientGetDetailGoodsList(this, merchant, p, itemName, topLine, this.scriptHost);
  }

  queryRepairCost(p: Player, npcId: number, makeIndex: number, _itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientQueryRepairCost(this.scriptHost, merchant, p, makeIndex);
  }

  repairItem(p: Player, npcId: number, makeIndex: number, _itemName: string, now: number): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientRepairItem(this, this.scriptHost, merchant, p, makeIndex, now);
  }

  storageItem(p: Player, npcId: number, makeIndex: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientStorageItem(this.scriptHost, merchant, p, makeIndex, itemName);
  }

  takeBackStorageItem(p: Player, npcId: number, makeIndex: number, itemName: string): void {
    const merchant = this.merchants.get(npcId);
    if (merchant) clientTakeBackStorageItem(this.scriptHost, merchant, p, makeIndex, itemName);
  }

  say(p: Player, text: string, now: number): void {
    processSayMsg(this.chatHost, p, text, now);
  }

  groupMode(p: Player, allow: boolean): void {
    clientGroupMode(p, allow);
  }

  createGroup(p: Player, targetName: string): void {
    clientCreateGroup((n) => this.findPlayer(n), p, targetName);
  }

  addGroupMember(p: Player, targetName: string): void {
    clientAddGroupMember((n) => this.findPlayer(n), p, targetName);
  }

  delGroupMember(p: Player, targetName: string): void {
    clientDelGroupMember((n) => this.findPlayer(n), p, targetName);
  }

  dealTry(p: Player, targetName: string, now: number): void {
    clientDealTry(p, targetName, now);
  }

  dealAddItem(p: Player, makeIndex: number, itemName: string, now: number): void {
    clientAddDealItem(this, p, makeIndex, itemName, now);
  }

  dealDelItem(p: Player): void {
    clientDelDealItem(p);
  }

  dealChangeGold(p: Player, gold: number, now: number): void {
    clientChangeDealGold(p, gold, now);
  }

  dealEnd(p: Player, now: number): void {
    clientDealEnd(this, p, now);
  }

  dealCancel(p: Player): void {
    clientCancelDeal(this, p);
  }

  openGuildDlg(p: Player): void {
    this.guildMgr.openGuildDlg(p);
  }

  guildMemberList(p: Player): void {
    this.guildMgr.sendMemberList(p);
  }

  guildAddMember(p: Player, who: string): void {
    this.guildMgr.addMember(p, who);
  }

  guildDelMember(p: Player, who: string): void {
    this.guildMgr.delMember(p, who);
  }

  guildUpdateNotice(p: Player, notices: string): void {
    this.guildMgr.updateNotice(p, notices);
  }

  guildUpdateRankInfo(p: Player, rankText: string): void {
    this.guildMgr.updateRankInfo(p, rankText);
  }

  guildMakeAlly(p: Player): void {
    this.guildMgr.makeAlly(p);
  }

  guildBreakAlly(p: Player, guildName: string): void {
    this.guildMgr.breakAlly(p, guildName);
  }

  /**
   * CM_QUERYUSERSTATE -> ClientQueryUserState (ObjBase.pas:15979-16057): the player with id `id` must stand within one
   * cell of (x, y) (CretInNearXY); then SM_SENDUSERSTATE with its look, name, guild and worn items.
   */
  queryUserState(p: Player, id: number, x: number, y: number): void {
    const t = findNear(p, id);
    if (!(t instanceof Player) || !cretInNearXY(t, x, y)) return;
    const g = this.guildMgr.guildOfPlayer(t.name);
    p.send(userStateMessage(t, actorNameColorFor(p, t, this), { guildName: g?.guild.name ?? '', rankName: g?.rankName ?? '' }));
  }

  wantMiniMap(p: Player): void {
    const mapId = p.envir.name;
    const fileId = this.data.mapInfo.maps.get(mapId)?.fileId;
    const idx = this.data.miniMaps.get(mapId) ?? (fileId ? this.data.miniMaps.get(fileId) : undefined) ?? 0;
    if (idx > 0) p.send(makeMessage(SM_READMINIMAP_OK, { param: idx }));
    else p.send(makeMessage(SM_READMINIMAP_FAIL));
  }

  /** Test hook only (MIR2_TEST_HOOKS): removes every test-spawned monster and summon (alive or corpse), so tests do not leak. */
  clearTestMonsters(now: number): number {
    let n = 0;
    for (const m of this.extraMonsters) {
      if (!m.ghost) this.makeGhost(m, now);
      n++;
    }
    this.extraMonsters.clear();
    return n;
  }

  /** Whether NPC teleports are free (MIR2_FREE_TELEPORT). */
  get isFreeTeleport(): boolean {
    return this.opts.freeTeleport === true;
  }

  findPlayer(name: string): Player | null {
    return this.byName.get(name.toLowerCase()) ?? null;
  }

  tick(now: number): void {
    const dtMs = this.hasTicked ? Math.max(0, now - this.lastTick) : 0;
    this.hasTicked = true;
    this.lastTick = now;
    if (dtMs > 0) this.guarded('guild', () => this.guildMgr.tick(dtMs));
    this.guarded('castle', () => this.castleMgr.tick(now));
    this.guarded('monsterSiege', () => this.monsterSiege.tick(now));
    this.runDelayed(now);
    this.guarded('events', () => this.processEvents(now));
    // Not Delphi (speed): plain try blocks, no closure per player per check (20 000 bots made 100 000+ closures per tick).
    for (const p of this.players) {
      if (p.queue.length === 0) continue;
      try {
        this.processQueue(p, now);
      } catch (e) {
        this.tickError('queue', e);
      }
    }
    for (const p of this.players) {
      try {
        if (now - p.runTick > OBJECT_RUN_MS) {
          p.runTick = now;
          this.runPlayer(p, now);
        }
        if (!p.bot && now - p.searchTick >= SEARCH_INTERVAL_MS) {
          p.searchTick = now;
          this.searchViewRange(p, now);
        }
        if (this.opts.autoPickup && !p.bot) this.autoPickup(p, now);
        if (p.autoHunt.enabled && !p.bot) autoHuntRun(this, p, now);
        if (p.autoFireSword && !p.death && !p.ghost) autoFireSwordTick(p, now);
        if (now - p.homePointTick >= HOME_POINT_INTERVAL_MS) {
          p.homePointTick = now;
          getHomePoint(p, this);
        }
      } catch (e) {
        this.tickError('player', e);
      }
      // The save has its own try: a player whose run throws every tick must still be saved.
      if (now >= p.saveAt) {
        try {
          this.savePlayer(p, now);
        } catch (e) {
          this.tickError('save', e);
        }
      }
    }
    if (now - this.sweepTick >= SWEEP_INTERVAL_MS) {
      this.sweepTick = now;
      this.guarded('sweep', () => this.sweepFloorItems(now));
      this.spawner?.prune(now);
      for (const m of this.extraMonsters) if (m.ghost) this.extraMonsters.delete(m);
    }
    // UsrEngn.pas:3062-3065 ProcessData calls ProcessMonsters on every loop; regen looks at one mongen line per 20 ms.
    this.guarded('regen', () => this.spawner?.regen(now));
    // Spread spawner monster AI across 12 buckets (12 * 20 ms = 240 ms) instead of running all ~10k monsters in one
    // spike every 250 ms. processMonster() still enforces MONSTER_RUN_MS (250 ms) per monster.
    // Not Delphi: one bucket per 20 ms of game time (at least one per tick), so a long tick (an overload) does not
    // slow the monsters down: a 44 ms tick used to give each monster a turn every ~530 ms instead of 250 ms.
    const MONSTER_BUCKETS = 12;
    const MONSTER_BUCKET_MS = 20;
    this.monsterClock += dtMs;
    const runs = Math.min(MONSTER_BUCKETS, Math.max(1, Math.floor(this.monsterClock / MONSTER_BUCKET_MS)));
    this.monsterClock = Math.max(0, this.monsterClock - runs * MONSTER_BUCKET_MS);
    for (let r = 0; r < runs && this.spawner; r++) {
      const bucket = this.monsterBucket;
      this.monsterBucket = (bucket + 1) % MONSTER_BUCKETS;
      const gens = this.spawner.gens;
      for (let i = bucket; i < gens.length; i += MONSTER_BUCKETS) {
        for (const m of gens[i].certs) {
          try {
            processMonster(this, this, m, now);
          } catch (e) {
            this.tickError('monster', e);
          }
        }
      }
    }
    if (!this.spawner) this.monsterBucket = (this.monsterBucket + 1) % MONSTER_BUCKETS;
    for (const m of this.extraMonsters) {
      if (m.ghost) this.extraMonsters.delete(m);
      else {
        try {
          processMonster(this, this, m, now);
        } catch (e) {
          this.tickError('monster', e);
        }
      }
    }
    for (const m of this.merchants.values()) {
      this.guarded('merchant', () => {
        m.runIdle(this, now);
        m.refillGoods(this, now);
      });
    }
    for (const n of this.npcs.values()) {
      this.guarded('npc', () => n.runIdle(this, now));
    }
    for (const [p, tr] of this.timeRecalls) {
      if (now < tr.untilAt) continue;
      this.timeRecalls.delete(p);
      if (!p.ghost && this.players.has(p)) {
        this.guarded('timeRecall', () => this.spaceMove(p, tr.map, tr.x, tr.y, now));
      }
    }
  }

  /**
   * WorldOptions.autoPickup: one pickUp per tick while the player stands on items. Items the player dropped are left
   * (a click still picks them up). An item that pickUp refuses (not yours, bag full, too heavy, gold limit; it says why
   * once) is not tried again until the player leaves the cell.
   */
  private autoPickup(p: Player, now: number): void {
    if (p.death || p.ghost) return;
    const items = p.envir.itemsAt(p.x, p.y);
    if (items.length === 0) {
      this.autoPickupState.delete(p);
      return;
    }
    const cell = `${p.envir.name}:${p.x}:${p.y}`;
    let state = this.autoPickupState.get(p);
    if (!state || state.cell !== cell) {
      state = { cell, tried: new Set() };
      this.autoPickupState.set(p, state);
    }
    const it = items.find((i) => i.dropper !== p && !state.tried.has(i) && (!p.autoHunt.enabled || isAutoHuntLoot(this, p, i, now)));
    if (!it) return;
    state.tried.add(it);
    p.envir.moveItemToFront(it);
    pickUp(this, p, now);
  }

  private runPlayer(p: Player, now: number): void {
    baseRun(this, p, now);
    if (!p.bot) autoPotionRun(this, p, now);
    incHealthSpellRun(p, now);
    statusRun(this, p, now, () => p.send(abilityMessage(p)));
    pkRun(this, p, now);
    checkDealProximity(this, p);
  }

  /** LifeHost: TBaseObject.Die with the drops of this world. */
  die(c: Creature, now: number): void {
    if (c instanceof Player) clientCancelDeal(this, c);
    const receiver = c instanceof Monster ? (c.expHitter ?? c.lastHiter) : null;
    const levelBefore = receiver instanceof Player ? receiver.level : 0;
    // Not Delphi: human players never lose items on death; AI bots drop 20% of bag items randomly when dieDropBag is on.
    const scatter = this.opts.dieDropBag === false
      ? null
      : (p: Player, t: number) => {
        if (!p.bot) return;
        scatterBagItems(this, p, t, BOT_DEATH_DROP_DENOM);
      };
    const dropWorn = this.opts.dieDropBag === false
      ? null
      : (p: Player, t: number) => (p.bot ? dropUseItemsOnDeath(this, p, t) : false);
    // Notices (not for siege monsters: a wave holds many bosses): a boss kill, a top weapon in the loot.
    const notice = c instanceof Monster && !c.isSiegeMonster;
    const topLoot = notice ? c.items.flatMap((ui) => {
      const std = this.data.stdByIndex.get(ui.index);
      return std && (isTopWeapon(std) || NOTICE_ITEMS.has(std.name)) ? [std.name] : [];
    }) : [];
    const pkKiller = c instanceof Player && c.lastHiter instanceof Player && c.lastHiter !== c ? c.lastHiter : null;
    die(this, c, now, (m, owner, t) => scatterLoot(this, m, owner, t), scatter, dropWorn);
    if (c instanceof Player) this.guarded('streak notice', () => this.streakNotice(c as Player, pkKiller));
    if (notice) this.guarded('kill notice', () => this.killNotices(c as Monster, receiver, topLoot, now));
    for (const f of this.killListeners) this.guarded('kill listener', () => f(c, receiver, now));
    // A level-up is saved at once, so a crash cannot lose it.
    if (receiver instanceof Player && receiver.level > levelBefore) {
      this.guarded('level notice', () => this.levelNotice(receiver as Player, levelBefore));
    }
    if (receiver instanceof Player && receiver.level !== levelBefore && this.players.has(receiver)) {
      this.guarded('save', () => this.savePlayer(receiver, now));
    }
  }

  /** LifeHost: MakeGhost + DisappearA (ObjBase.pas:20510-20515, 20144): SM_DISAPPEAR, off the map. */
  makeGhost(c: Creature, now: number): void {
    c.ghost = true;
    c.ghostTick = now;
    c.envir.remove(c);
    this.forget(c);
  }

  /**
   * SpaceMove (ObjBase.pas:4359-4460) inside one server: GetRandXY from (x, y) (MapRandomMove when x and y are null),
   * off the old cell, viewers forget the player, then the client gets SM_NEWMAP + SM_LOGON + SM_USERNAME (it clears its
   * scene, like SM_CLEAROBJECTS + SM_CHANGEMAP) and the next view scan shows everything again. Same-server SpaceMove
   * preserves `STATE_TRANSPARENT` / `hideMode` (`charStatus` is sent in SM_LOGON / SM_SPACEMOVE_SHOW2; only logout
   * `TPlayObject.Disappear` at 15473 clears it).
   */
  spaceMove(p: Player, mapName: string, x: number | null, y: number | null, now: number, effect: SpaceMoveEffect = false): boolean {
    if (!this.clientHasMap(mapName)) {
      this.opts.log?.(`[map not shipped] ${p.name}: move to ${mapName} refused (not in CLIENT_MAPS)`);
      return false;
    }
    let env: Envir<Creature>;
    try {
      env = this.envir(mapName);
    } catch {
      return false;
    }
    const walk = (cx: number, cy: number): boolean => env.canWalk(cx, cy, true);
    const pos = x === null || y === null
      ? mapRandomXY(this.rng.random, env.width, env.height, walk)
      : getRandXY(this.rng.random, env.width, env.height, x, y, walk);
    if (!pos) return false;
    clientCancelDeal(this, p);
    if (effect) this.sendRef(p, makeMessage(effect === 'ring' ? SM_SPACEMOVE_HIDE : SM_SPACEMOVE_HIDE2, { recog: p.id }), true);
    this.forget(p);
    if (env !== p.envir) {
      p.envir.remove(p);
      p.envir = env;
      env.add(p);
    }
    env.relocate(p, pos.x, pos.y);
    p.mapMoveTick = now;
    p.visible.clear();
    p.known.clear();
    p.knownItems.clear();
    p.knownEvents.clear();
    p.searchTick = Number.NEGATIVE_INFINITY;
    p.send(makeMessage(SM_NEWMAP, { recog: p.id, param: p.x, tag: p.y, series: 0 }, encodeString(p.envir.name)));
    p.send(makeMessage(SM_LOGON, actorHeader(p.id, p.x, p.y, p.dir), encodeLogon({ feature: p.feature(), status: p.charStatus, featureEx: 0 })));
    p.send(makeMessage(SM_USERNAME, { recog: p.id, param: actorNameColorFor(p, p, this) }, encodeString(actorShowNameFor(p, this))));
    syncAreaState(this, p);
    this.sendMapDescription(p);
    this.sendServerConfig(p);
    if (effect) {
      const body = encodeCharDesc({ feature: p.feature(), status: p.charStatus });
      this.sendRef(p, makeMessage(effect === 'ring' ? SM_SPACEMOVE_SHOW : SM_SPACEMOVE_SHOW2, actorHeader(p.id, p.x, p.y, p.dir), body), true);
    } else {
      this.sendRef(p, actorMessage(SM_TURN, p, false, null, this));
    }
    return true;
  }

  /** One object's failure must not stop the others: log the first and every 1000th occurrence of each error and go on. */
  private guarded(what: string, fn: () => void): void {
    try {
      fn();
    } catch (e) {
      this.tickError(what, e);
    }
  }

  /** Logs a tick error once, then every 1000th time. */
  private tickError(what: string, e: unknown): void {
    const text = e instanceof Error ? (e.stack ?? e.message) : String(e);
    const count = (this.loggedErrors.get(text) ?? 0) + 1;
    this.loggedErrors.set(text, count);
    if (count === 1 || count % 1000 === 0) this.opts.log?.(`tick ${what} error (x${count}): ${text}`);
  }

  /** SendRefMsg (ObjBase.pas:19590-): to every player within VIEW_RANGE of c; to c itself only with includeSelf. */
  sendRef(c: Creature, m: GameMessage, includeSelf = false): void {
    for (const o of this.humans) {
      if (!inRange(o, c)) continue;
      if (o === c) {
        if (includeSelf) o.send(m);
        continue;
      }
      if (!c.ghost) o.known.add(c);
      o.send(m);
    }
  }

  /** SendRefMsg(RM_ITEMSHOW / RM_ITEMHIDE): like sendRef with the object itself, and keeps m_VisibleItems in step. */
  sendItemRef(c: Creature, item: MapItem, show: boolean): void {
    const m = show ? itemShowMessage(item) : itemHideMessage(item);
    for (const o of this.humans) {
      if (!inRange(o, c)) continue;
      if (show) o.knownItems.add(item);
      else o.knownItems.delete(item);
      o.send(m);
    }
  }

  /** SendDelayMsg delivery: every callback due by now, in time order (equal times in arrival order). */
  private runDelayed(now: number): void {
    if (this.delayed.length === 0) return;
    const due = this.delayed.filter((d) => d.at <= now).sort((a, b) => a.at - b.at || a.seq - b.seq);
    if (due.length === 0) return;
    this.delayed = this.delayed.filter((d) => d.at > now);
    for (const d of due) this.guarded('delayed', () => d.fn(now));
  }

  /** GetMessage loop: run every queued action whose time has come, in arrival order. */
  private processQueue(p: Player, now: number): void {
    let i = 0;
    while (i < p.queue.length) {
      const a = p.queue[i];
      if (a.deliverAt > now) {
        i++;
        continue;
      }
      p.queue.splice(i, 1);
      dispatchAction(this, p, a, now);
    }
  }

  /**
   * TPlayObject.SearchViewRange (ObjBase.pas:25471-25760): creatures (a corpse comes as SM_DEATH, 25704-25715) and
   * items within 12 cells. Items older than ClearDropOnFloorItemTime vanish here; the owner lock ends after
   * FloorItemCanPickUpTime or when the owner is gone (25583-25621).
   */
  private searchViewRange(p: Player, now: number): void {
    const seen = new Set<Creature>();
    for (const o of p.envir.objectsInRange(p.x, p.y, VIEW_RANGE)) if (o !== p && !o.ghost) seen.add(o);
    for (const o of seen) {
      if (p.visible.has(o)) continue;
      p.send(o.death ? deathMessage(SM_DEATH, o) : actorMessage(SM_TURN, o, true, p, this));
    }
    // `known` also holds actors announced by a move message since the last scan (they may have left again).
    for (const o of p.known) if (!seen.has(o)) p.send(makeMessage(SM_DISAPPEAR, { recog: o.id }));
    p.visible.clear();
    p.known.clear();
    for (const o of seen) {
      p.visible.add(o);
      p.known.add(o);
    }
    const items = new Set<MapItem>();
    for (const it of p.envir.itemsInRange(p.x, p.y, VIEW_RANGE)) {
      if (now - it.addTime > CLEAR_FLOOR_ITEM_MS) {
        p.envir.removeItem(it);
        continue;
      }
      if (now - it.dropTick > FLOOR_ITEM_OWNER_MS || (it.owner instanceof Player && it.owner.ghost)) it.owner = null;
      items.add(it);
    }
    for (const it of items) if (!p.knownItems.has(it)) p.send(itemShowMessage(it));
    for (const it of p.knownItems) if (!items.has(it)) p.send(itemHideMessage(it));
    p.knownItems.clear();
    for (const it of items) p.knownItems.add(it);
    // Ground events in view (OS_EVENTOBJECT, m_VisibleEvents).
    const events = new Set(this.events.filter((e) => !e.closed && e.envir === p.envir && Math.abs(e.x - p.x) <= VIEW_RANGE && Math.abs(e.y - p.y) <= VIEW_RANGE));
    for (const e of events) if (!p.knownEvents.has(e)) p.send(showEventMessage(e));
    for (const e of p.knownEvents) if (!events.has(e)) p.send(hideEventMessage(e));
    p.knownEvents.clear();
    for (const e of events) p.knownEvents.add(e);
  }
}
