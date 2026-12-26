// What game logic needs from the world. World implements it; tests use testing/fakeContext.ts.
import type { GameMessage } from '@mir2/shared/protocol/codec';
import type { Rng } from '@mir2/shared/util/rng';
import type { GameData } from '../data/gameData';
import type { Creature } from './creature';
import type { Envir } from './envir';
import type { MagicEventGroup, MapEvent } from './events';
import type { MapItem } from './mapItem';
import type { Monster } from './monster';
import type { Player } from './player';
import type { SiegeFlow } from './siegeFlow';

/** Not Delphi (怪物攻城): where the siege monsters of a town march to. */
export interface SiegeGoal {
  map: string;
  flow: SiegeFlow;
  /** Within this walk distance of the centre, a monster roams the safe zone. */
  arrive: number;
  /** Half-size of the square it roams in. */
  roam: number;
}

/** Not Delphi: MIR2_MAX_SUMMONS, MIR2_SUMMONS_PER_CAST, MIR2_TAOIST_SPEED, MIR2_SUMMON_ATTACK_SPEED, MIR2_SUMMON_DC_MULT (all 1 = Delphi / GeeM2). */
export interface TaoistOptions {
  /** Most slaves a taoist may have from Summon Skeleton / Summon Shinsu (GeeM2 BoneFammCount / DogzCount = 1). */
  maxSummons: number;
  /** Slaves made by one cast (as many as the limit leaves room for). */
  summonsPerCast: number;
  /** Taoists act (walk, run, turn, hit, cast) and their summons walk this many times faster. */
  speed: number;
  /** Summons (变异骷髅 and 神兽) hit this many times faster. Defaults to `speed` when omitted. */
  summonAttackSpeed?: number;
  /** Summons (变异骷髅 and 神兽) DC multiplier. Defaults to 1 when omitted. */
  summonDcMult?: number;
}

/** SpaceMove viewer effect: true = SM_SPACEMOVE_HIDE2 / SHOW2, 'ring' = SM_SPACEMOVE_HIDE / SHOW. */
export type SpaceMoveEffect = boolean | 'ring';

export interface GameContext {
  readonly rng: Rng;
  readonly data: GameData;
  /** SendRefMsg (ObjBase.pas:19590-): to every player within VIEW_RANGE of c; to c itself only with includeSelf. */
  sendRef(c: Creature, m: GameMessage, includeSelf?: boolean): void;
  /**
   * SendRefMsg(RM_ITEMSHOW / RM_ITEMHIDE) from c to every player in range (c too): SM_ITEMSHOW / SM_ITEMHIDE, and
   * each player's m_VisibleItems is kept in step (ObjBase.pas:25745-25757).
   */
  sendItemRef(c: Creature, item: MapItem, show: boolean): void;
  /** SendDelayMsg: run fn at game time `at` (before the objects run in that tick). */
  later(at: number, fn: (now: number) => void): void;
  /** Ids for map items (SM_ITEMSHOW Recog). */
  nextItemId(): number;
  /** TUserItem.MakeIndex for new items. */
  nextMakeIndex(): number;
  /** Not Delphi: the kill EXP players got from a monster that died on `map` (all players, and bots only). */
  recordKillExp?(map: string, exp: number, botExp: number): void;
  /** The home point (GeeM2 !setup.txt:81-83). */
  readonly home: { map: string; x: number; y: number };
  /** Not Delphi: the Flaming Sword key turns auto Flaming Sword on and off (WorldOptions.autoFireSword). */
  readonly autoFireSword?: boolean;
  /** Not Delphi (WorldOptions.taoist): summon limit, summons per cast and the taoist / summon speed factor. */
  readonly taoist?: TaoistOptions;
  /**
   * SpaceMove (ObjBase.pas:4359-4460): move p to (x, y) on the map, or to a random cell (MapRandomMove, 9810-9830) when
   * x and y are null; the cell comes from GetRandXY. Returns false when no cell is found. With `effect` (Teleport) the
   * viewers get SM_SPACEMOVE_HIDE2 before and SM_SPACEMOVE_SHOW2 after the move (RM_SPACEMOVE_FIRE2 / _SHOW2). With
   * 'ring' (传送戒指 @move) they get SM_SPACEMOVE_HIDE and SM_SPACEMOVE_SHOW (RM_SPACEMOVE_FIRE / _SHOW).
   */
  spaceMove(p: Player, map: string, x: number | null, y: number | null, now: number, effect?: SpaceMoveEffect): boolean;
  /** Ids for ground events (SM_SHOWEVENT Recog). */
  nextEventId(): number;
  /** TEventManager.AddEvent: the event runs every 500 ms; players in view get SM_SHOWEVENT. */
  addEvent(e: MapEvent): void;
  /** Envir.GetEvent: the open event on a cell, or null. */
  eventAt(envir: Envir<Creature>, x: number, y: number): MapEvent | null;
  /** UserEngine.m_MagicEventList: a Trap Hexagon group. */
  addMagicEvent(g: MagicEventGroup): void;
  /**
   * RegenMonsterByName (UsrEngn.pas:2053-2075) for summons: a monster by name near (x, y) on the map (AddBaseObject
   * placement), announced to the viewers. Null when the name is unknown or no cell is free.
   */
  regenMonster(name: string, envir: Envir<Creature>, x: number, y: number, now: number): Monster | null;
  /** Not Delphi (怪物攻城): the march goal of a town's siege monsters (absent or null = no siege). */
  siegeGoal?(town: string): SiegeGoal | null;
  /** Not Delphi (怪物攻城): a monster a siege monster called (祖玛教主's children) joins the siege. */
  adoptSiegeMonster?(m: Monster, town: string): void;
}
