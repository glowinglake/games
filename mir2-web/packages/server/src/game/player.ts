// Server-side human (TPlayObject subset): position, move/hit timers, inbound queue, visible lists, stats, bag and
// worn items.
import type { Range } from '@mir2/shared/game/combat';
import { makeHumanFeature } from '@mir2/shared/game/feature';
import {
  recalcAbility, U_DRESS, U_WEAPON, USE_ITEM_SLOTS, type StdItem, type WornItem,
} from '@mir2/shared/game/items';
import { passiveHitBonus, STATE_DEFENCEUP, STATE_MAGDEFENCEUP, type MagicDef, type UserMagic } from '@mir2/shared/game/magic';
import { QUEST_FLAG_BYTES } from '@mir2/shared/game/npcScript';
import type { UserItem } from '@mir2/shared/game/spawns';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { HAM_ALL } from '@mir2/shared/protocol/idents';
import { MAX_QUEUED_ACTIONS } from '../config';
import type { GameContext } from './context';
import { Creature } from './creature';
import type { Envir } from './envir';
import type { MapEvent } from './events';
import { setAllowGroup } from './group';
import type { MapItem } from './mapItem';
import { createNpcSessionState, type NpcSessionState } from './npc';
import { onPlayerStruck } from './pk';

export interface CharacterState {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
  level: number;
  /** M2 fields; absent = a new character (0 exp, 0 gold, full HP/MP, empty bag). */
  exp?: number;
  gold?: number;
  /** -1 or absent = full. */
  hp?: number;
  mp?: number;
  /** Saved potion pools (absent = 0). */
  incHealth?: number;
  incSpell?: number;
  bag?: UserItem[];
  /** m_UseItems: index = slot (U_DRESS ..), null = empty. Absent = nothing worn. */
  useItems?: readonly (UserItem | null)[];
  /** m_MagicList (M4): the learned skills in learn order. Absent = none. */
  magics?: readonly UserMagic[];
  /** m_StorageItemList (M5): warehouse items (ObjBase.pas:24684). Absent = empty. */
  storage?: UserItem[];
  /** TQuestFlag (M5): 128-byte quest flag bitset (Grobal2.pas:832). Absent = all zeroes. */
  questFlags?: Uint8Array;
  /** m_boAllowGroup (M5): group invite opt-in (ObjBase.pas:1270, 24920). */
  allowGroup?: boolean;
  /** M6 PK points (ObjBase.pas:1221, 24914). */
  pkPoint?: number;
  /** M6 attack mode 0..4 (HAM_ALL..HAM_PKATTACK, ObjBase.pas:1273, 24923). */
  attackMode?: number;
  /** M6 allow guild invite (ObjBase.pas:24919). */
  allowGuild?: boolean;
  /** M6 allow player trade (ObjBase.pas:24918). */
  allowDeal?: boolean;
  /** M6 guild chat enabled (`m_boBanGuildChat`, ObjBase.pas:24921). */
  banGuildChat?: boolean;
  /** m_sHomeMap / m_nHomeX / m_nHomeY (HumData.sHomeMap, ObjBase.pas:24901). Absent = the world home point. */
  home?: { map: string; x: number; y: number };
}

/** Finds a StdItems row by StdItems.Idx (GameData.stdByIndex). */
export type StdLookup = (index: number) => StdItem | undefined;
/** Finds a Magic row by id (GameData.magics). */
export type MagicLookup = (id: number) => MagicDef | undefined;

/** A CM_* action waiting in the object queue (ObjBase.pas:19331-19590 SendMsg/SendDelayMsg/GetMessage). */
export interface QueuedAction {
  ident: number;
  x: number;
  y: number;
  dir: number;
  /** Game clock time from which the action may run. */
  deliverAt: number;
  /** boLateDelivery: re-queued after a delay; skips the interval check (ObjBase.pas:9597). */
  late: boolean;
  /** CM_SPELL only: the skill id (Tag) and the target object id (MakeLong(Param, Series)), 0 = none. */
  magicId?: number;
  targetId?: number;
  /** Not Delphi (自动挂机): server-generated action; echoes SM_WALK/RUN/HIT/SPELL to self and skips SM_ACTION_GOOD/FAIL. */
  auto?: boolean;
}

/** Not Delphi: pause auto-hunt this long after any manual client move/attack/spell so the player takes over smoothly. */
export const AUTO_HUNT_MANUAL_PAUSE_MS = 1500;

export class Player extends Creature {
  /** Not Delphi (CM_AUTO_POTION): drink below this share of HP / MP, in percent (0 = off); autoPotion.ts. */
  autoPotion = { hp: 0, mp: 0 };
  autoPotionAt = Number.NEGATIVE_INFINITY;
  /** Not Delphi (CM_AUTO_HUNT): server-side auto-hunt config (autoHunt.ts). */
  autoHunt = { enabled: false, escapeHp: 0 };
  /** Not Delphi: manual input pauses auto-hunt until this timestamp without turning it off. */
  autoHuntPauseUntil = Number.NEGATIVE_INFINITY;
  /** Not Delphi: true only while dispatching an `auto: true` QueuedAction (tells sendRef to include self). */
  autoAction = false;
  /** Not Delphi: an AI bot hero (packages/server/src/bots). It gets no client messages and has no view scan. */
  bot = false;
  /** Creatures this client sees (last scan) and was told about (any appear/move message). known is a superset. */
  readonly visible = new Set<Creature>();
  readonly known = new Set<Creature>();
  /** m_VisibleItems: items this client was told about (SM_ITEMSHOW without SM_ITEMHIDE since). */
  readonly knownItems = new Set<MapItem>();
  /** m_VisibleEvents: ground events this client was told about (SM_SHOWEVENT without SM_HIDEEVENT since). */
  readonly knownEvents = new Set<MapEvent>();
  readonly queue: QueuedAction[] = [];
  /** m_dwMoveTick (shared by walk and run), m_dwMoveCount, m_dwTurnTick, search tick. -Infinity = long ago. */
  moveTick = Number.NEGATIVE_INFINITY;
  moveCount = 0;
  turnTick = Number.NEGATIVE_INFINITY;
  searchTick = Number.NEGATIVE_INFINITY;
  overSpeedCount = 0;
  /**
   * Not Delphi: server option MIR2_PLAYER_SPEED. The walk, run, turn, hit and action intervals are divided by it
   * (actions.ts), and the client plays player animations as fast (SM_SERVERCONFIG Tag). 1 = Delphi.
   */
  speed = 1;
  /** CheckActionStatus state (ObjBase.pas:25225-25360): m_dwActionTick, m_wOldIdent, m_btOldDir. */
  actionTick = Number.NEGATIVE_INFINITY;
  oldIdent = 0;
  oldDir = 0;
  /** ClientHitXY (ObjBase.pas:8751-8884): m_dwAttackTick, m_dwAttackCount. */
  attackTick = Number.NEGATIVE_INFINITY;
  attackCount = 0;
  /** ClientSpellXY (ObjBase.pas:8964-9010): m_dwMagicAttackTick, m_dwMagicAttackInterval, m_dwMagicAttackCount. */
  magicAttackTick = Number.NEGATIVE_INFINITY;
  magicAttackInterval = 0;
  magicAttackCount = 0;
  /** TPlayObject.Run every m_nRunTime = 250 ms (ObjBase.pas:15291). */
  runTick = Number.NEGATIVE_INFINITY;
  exp: number;
  maxExp = 0;
  gold: number;
  readonly bag: UserItem[];
  /** m_UseItems (THumItems, 13 slots; 1.76 uses 0-9). */
  readonly useItems: (UserItem | null)[];
  mc: Range = { lo: 0, hi: 0 };
  sc: Range = { lo: 0, hi: 0 };
  /** m_WAbil.Weight: the sum of the bag item weights (RecalcBagWeight). */
  weight = 0;
  maxWeight = 0;
  wearWeight = 0;
  maxWearWeight = 0;
  handWeight = 0;
  maxHandWeight = 0;
  /** RecalcAbilitys results (ObjBase.pas:3394-3416). hitSpeed and antiMagic are on Creature. */
  poisonRecover = 0;
  healthRecover = 0;
  spellRecover = 0;
  light = 0;
  /** m_boUserUnLockDurg: set by the unlock potion (StdMode 0 Shape 2); locked items may come off. */
  unlockDrug = false;
  /** m_MagicList: the learned skills (TUserMagic) in learn order. */
  readonly magics: UserMagic[];
  /**
   * Warrior skill state (ObjBase.pas): m_boPowerHit and the Slaying counter m_btAttackSkillCount /
   * m_btAttackSkillPointCount (0 = rolled at the first hit), m_boUseThrusting, m_boUseHalfMoon, m_boFireHitSkill,
   * m_dwLatestFireHitTick and m_dwDoMotaeboTick.
   */
  powerHit = false;
  attackSkillCount = 0;
  attackSkillPointCount = 0;
  useThrusting = false;
  useHalfMoon = false;
  fireHitSkill = false;
  latestFireHitTick = Number.NEGATIVE_INFINITY;
  /** Not Delphi (MIR2_AUTO_FIRE_SWORD): auto Flaming Sword is on; the world charges it again after each fire hit. */
  autoFireSword = false;
  /** TEST ONLY (POST /test/player luckyMiner, MIR2_TEST_HOOKS=1): every pickaxe strike hits and yields ore. */
  testLuckyMiner = false;
  doMotaeboTick = Number.NEGATIVE_INFINITY;
  /** m_StorageItemList (M5, ObjBase.pas:24684-24842). */
  readonly storage: UserItem[];
  /** TQuestFlag (M5, Grobal2.pas:832): 128-byte bitset for script flags 1..1024. */
  readonly questFlags: Uint8Array;
  /** M5 per-player NPC interaction state (ObjNpc.pas:8457-8462). */
  readonly npcState: NpcSessionState = createNpcSessionState();
  /** M6 PK points, decay clock, self-defence flag & attack mode (ObjBase.pas:1221-1273, 18868-18895). */
  pkPoint = 0;
  pkDecayTick = 0;
  pkFlag = false;
  pkFlagTick = Number.NEGATIVE_INFINITY;
  attackMode = HAM_ALL;
  allowGuild = false;
  allowDeal = true;
  banGuildChat = true;
  /**
   * m_sHomeMap / m_nHomeX / m_nHomeY: where the escape and home scrolls and a respawn go. Set by getHomePoint (pk.ts);
   * null = the world home point (a new character, or one saved before homes were kept).
   */
  home: { map: string; x: number; y: number } | null = null;
  /** m_dwCheckDupObjTick: GetHomePoint runs every 3 s (ObjBase.pas:6446-6449). */
  homePointTick = Number.NEGATIVE_INFINITY;
  /** Not Delphi: the next periodic save (World sets it at enter and after each save; was a WeakMap). */
  saveAt = Number.POSITIVE_INFINITY;
  mapMoveTick = Number.NEGATIVE_INFINITY;
  /** m_dwTeleportTick: the last 传送戒指 @move (ObjBase.pas:15210). */
  teleportTick = Number.NEGATIVE_INFINITY;
  areaState = 0;
  bodyLuck = 0;
  /** Not Delphi (HERO_LUCK): luck added to the luck of the worn items. */
  luckBonus = 0;
  /** Not Delphi: concise AI bot status code (index into BOT_STATE_CHARS), carried in SM_TURN. */
  botState = 0;

  constructor(
    id: number,
    readonly character: CharacterState,
    envir: Envir<Creature>,
    x: number,
    y: number,
    dir: number,
    private readonly sendFn: (m: GameMessage) => void,
    now = 0,
    /** StdItems lookup for worn items and the bag weight (tests without items may leave it out). */
    readonly stdItem: StdLookup = () => undefined,
    /** Magic lookup for the learned skills (tests without skills may leave it out). */
    readonly magicDef: MagicLookup = () => undefined,
  ) {
    super(id, envir, x, y, dir, now);
    this.level = character.level;
    this.exp = character.exp ?? 0;
    this.gold = character.gold ?? 0;
    this.bag = [...(character.bag ?? [])];
    this.storage = (character.storage ?? []).map((u) => ({ ...u }));
    this.questFlags = new Uint8Array(QUEST_FLAG_BYTES);
    if (character.questFlags) this.questFlags.set(character.questFlags.subarray(0, QUEST_FLAG_BYTES));
    if (character.allowGroup !== undefined) setAllowGroup(this, character.allowGroup);
    this.pkPoint = character.pkPoint ?? 0;
    this.pkDecayTick = now;
    this.attackMode = character.attackMode ?? HAM_ALL;
    this.allowGuild = character.allowGuild ?? false;
    this.allowDeal = character.allowDeal ?? true;
    this.banGuildChat = character.banGuildChat ?? true;
    this.home = character.home ? { ...character.home } : null;
    this.incHealth = character.incHealth ?? 0;
    this.incSpell = character.incSpell ?? 0;
    this.magics = (character.magics ?? []).map((m) => ({ ...m }));
    this.useItems = new Array<UserItem | null>(USE_ITEM_SLOTS).fill(null);
    (character.useItems ?? []).forEach((u, i) => {
      if (i < USE_ITEM_SLOTS) this.useItems[i] = u;
    });
    this.recalcAbility();
    const hp = character.hp ?? -1;
    const mp = character.mp ?? -1;
    this.hp = hp < 0 ? this.maxHp : Math.min(hp, this.maxHp);
    this.mp = mp < 0 ? this.maxMp : Math.min(mp, this.maxMp);
  }

  get name(): string {
    return this.character.name;
  }

  private nameKeyFor = '';
  private nameKeyText = '';
  /** Not Delphi (speed): the lower-case name for name maps, cached (guild lookups lowercased names on every call). */
  get nameKey(): string {
    const n = this.character.name;
    if (n !== this.nameKeyFor) {
      this.nameKeyFor = n;
      this.nameKeyText = n.toLowerCase();
    }
    return this.nameKeyText;
  }

  get isPlayer(): boolean {
    return true;
  }

  get undead(): boolean {
    return false;
  }

  get job(): number {
    return this.character.job;
  }

  get sex(): number {
    return this.character.sex;
  }

  /**
   * ObjBase.pas:19992-20023 GetFeature: dress = dress Shape * 2 + gender, weapon = weapon Shape * 2 + gender (durability
   * is not checked), hair = the style (mir2-web hair encoding, shared/game/feature.ts).
   */
  feature(): number {
    const shape = (slot: number): number => {
      const u = this.useItems[slot];
      return u ? (this.stdItem(u.index)?.shape ?? 0) : 0;
    };
    return makeHumanFeature(0, shape(U_DRESS) * 2 + this.sex, shape(U_WEAPON) * 2 + this.sex, this.character.hair);
  }

  /** The worn items with their StdItems rows (null = empty or unknown index). */
  worn(): (WornItem | null)[] {
    return this.useItems.map((u) => {
      const std = u ? this.stdItem(u.index) : undefined;
      return u && std ? { std, dura: u.dura, values: u.values } : null;
    });
  }

  /** GetMagicInfo (ObjBase.pas:21685-21696): the learned skill with this id. */
  getMagic(id: number): UserMagic | undefined {
    return this.magics.find((m) => m.id === id);
  }

  /** RecalcBagWeight (ObjBase.pas:18533-18549). */
  bagWeight(): number {
    let w = 0;
    for (const it of this.bag) w += this.stdItem(it.index)?.weight ?? 0;
    return w;
  }

  /** RecalcLevelAbilitys + RecalcAbilitys (ObjBase.pas:1874-1936, 2818-3530, shared/game/items.ts). HP/MP are clamped. */
  override recalcAbility(): void {
    const a = recalcAbility(this.job, this.level, this.worn(), this.bagWeight());
    this.maxHp = a.maxHp;
    this.maxMp = a.maxMp;
    // ObjBase.pas:3418-3421: Bless Armour / Soul Shield add 2 + Level div 7 to the high AC / MAC.
    const buff = 2 + Math.floor(this.level / 7);
    this.ac = this.statusTimes[STATE_DEFENCEUP] > 0 ? { lo: a.ac.lo, hi: a.ac.hi + buff } : a.ac;
    this.mac = this.statusTimes[STATE_MAGDEFENCEUP] > 0 ? { lo: a.mac.lo, hi: a.mac.hi + buff } : a.mac;
    this.dc = a.dc;
    this.mc = a.mc;
    this.sc = a.sc;
    this.weight = a.weight;
    this.maxWeight = a.maxWeight;
    this.wearWeight = a.wearWeight;
    this.maxWearWeight = a.maxWearWeight;
    this.handWeight = a.handWeight;
    this.maxHandWeight = a.maxHandWeight;
    // RecalcAbilitys skill part (ObjBase.pas:18586-18640): Fencing, Slaying and Spirit add accuracy.
    this.hitPoint = a.hitPoint + this.magics.reduce((sum, m) => sum + passiveHitBonus(m.id, m.level), 0);
    this.speedPoint = a.speedPoint;
    this.luck = a.luck + this.luckBonus;
    this.hitSpeed = a.hitSpeed;
    this.antiMagic = a.antiMagic;
    this.antiPoison = a.antiPoison;
    this.poisonRecover = a.poisonRecover;
    this.healthRecover = a.healthRecover;
    this.spellRecover = a.spellRecover;
    this.undeadBonus = a.undeadBonus;
    this.light = a.light;
    this.hp = Math.min(this.hp, this.maxHp);
    this.mp = Math.min(this.mp, this.maxMp);
  }

  /**
   * TPlayObject RM_STRUCK for itself (ObjBase.pas:5474-5490): SetLastHiter, no regen for a while
   * (m_nHealthTick = m_nSpellTick = 0) and the struck pause for CheckActionStatus.
   */
  override onStruck(ctx: GameContext, attacker: Creature, now: number): void {
    this.setLastHiter(attacker, now);
    this.healthTick = 0;
    this.spellTick = 0;
    this.struckTick = now;
    onPlayerStruck(ctx, this, attacker, now);
  }

  send(m: GameMessage): void {
    this.sendFn(m);
  }

  /** Returns false when the queue is full and the action is dropped. */
  enqueue(ident: number, x: number, y: number, dir: number, now: number, extra: Pick<QueuedAction, 'magicId' | 'targetId' | 'auto'> = {}): boolean {
    if (!extra.auto && !this.bot && this.autoHunt.enabled) {
      this.autoHuntPauseUntil = now + AUTO_HUNT_MANUAL_PAUSE_MS;
      for (let i = this.queue.length - 1; i >= 0; i--) {
        if (this.queue[i].auto) this.queue.splice(i, 1);
      }
    }
    if (this.queue.length >= MAX_QUEUED_ACTIONS) return false;
    this.queue.push({ ident, x, y, dir, deliverAt: now, late: false, ...extra });
    return true;
  }

  /** GetWalkMsgCount / GetRunMsgCount / GetTurnMsgCount / GetHitMsgCount. */
  countQueued(idents: number | readonly number[]): number {
    const set = typeof idents === 'number' ? [idents] : idents;
    let n = 0;
    for (const a of this.queue) if (set.includes(a.ident)) n++;
    return n;
  }
}
