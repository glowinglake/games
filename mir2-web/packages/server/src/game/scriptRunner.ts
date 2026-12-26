// NPC script execution engine: variables, conditions, actions and label jumps.
// Ported from M2Server/ObjNpc.pas (TNormNpc.GetVariableText 5864-6805, GotoLable 6806-8540,
// Click 4157-4163, UserSelect 8639-8669) and M2Share.pas:1837 (nScriptGotoCountLimit = 30).
import { MAX_BAG_ITEMS, U_ARMRINGL, U_ARMRINGR, U_BUJUK, U_DRESS, U_HELMET, U_NECKLACE, U_RINGL, U_RINGR, U_WEAPON } from '@mir2/shared/game/items';
import { levelExp, MAX_LEVEL } from '@mir2/shared/game/levels';
import { MAX_MAGICS } from '@mir2/shared/game/magic';
import { getQuestFlag as readQuestFlag, QUEST_FLAG_BYTES, setQuestFlag as writeQuestFlag, type ParsedScript, type ScriptCommand } from '@mir2/shared/game/npcScript';
import { JOB_TAOIST, JOB_WARRIOR, JOB_WIZARD } from '@mir2/shared/game/rules';
import { NPC_CLICK_RANGE } from '@mir2/shared/game/shop';
import { GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
import { encodeClientMagic } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDMAGIC, SM_DELITEMS, SM_DELMAGIC, SM_GOLDCHANGED, SM_LEVELUP, SM_MENU_OK, SM_MERCHANTDLGCLOSE, SM_MERCHANTSAY,
  SM_SENDUSERSTORAGEITEM, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { bankersRound, makeWord } from '@mir2/shared/util/delphi';
import { SERVER_NAME } from '../config';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { abilityMessage, gainExp, subAbilityMessage } from './death';
import { dropItemDown, HUMAN_MAX_GOLD, sysMessage, toClientItem } from './drops';
import type { Envir } from './envir';
import { addItemMessage, weightChanged } from './equipment';
import { healthSpellChanged } from './life';
import { createNpcSessionState, ensureNpcSession, extractJumpLabels, type Npc, type NpcSessionState } from './npc';
import type { Player } from './player';
import { toClientMagic } from './skills';
import { makeSlave } from './spells/summon';

/** M2Share.pas:1837 nScriptGotoCountLimit. */
export const MAX_SCRIPT_GOTO_COUNT = 30;
/** Not Delphi (M10): the dialog text of a teleport into a map the client does not ship. */
export const MSG_MAP_NOT_OPEN = '这个地方还未开放。\\ \\<确定/@exit>';
/** Not Delphi (Delphi does nothing): the answer to a dialogue link with no section and no built-in action. */
export const MSG_LINK_NOT_OPEN = '此功能暂未开放。\\ \\<返回/@main>';

/** Sends MSG_LINK_NOT_OPEN from `npc`. */
export function sayLinkNotOpen(npc: Npc, p: Player): void {
  p.send(makeMessage(SM_MERCHANTSAY, { recog: npc.id, param: 0 }, encodeString(`${npc.name}/${MSG_LINK_NOT_OPEN}`)));
}

/** ObjNpc.pas:8441 tag substitution cap per dialog. */
export const MAX_SCRIPT_VAR_TAGS = 101;

const DAY_PREFIX_TO_INDEX: Readonly<Record<string, number>> = {
  SUN: 0, MON: 1, TUE: 2, WED: 3, THU: 4, FRI: 5, SAT: 6,
};

/** Host capabilities required by the script engine (decoupled from Wave 2 Player/World fields). */
export interface ScriptHost {
  /**
   * Server option MIR2_FREE_TELEPORT (not Delphi): a script block that moves the player (MAPMOVE / MAP) ignores its
   * CHECKGOLD conditions and its gold TAKE, so NPC teleports such as 传送员 cost nothing.
   */
  freeTeleport?: boolean;
  /**
   * Not Delphi (M10): false for a map the client does not ship. A block whose MAPMOVE / MAP goes there runs none of its
   * actions (no gold or item is taken) and says MSG_MAP_NOT_OPEN instead. Absent = every map.
   */
  canEnterMap?(map: string): boolean;
  getQuestFlag(p: Player, n: number): 0 | 1;
  setQuestFlag(p: Player, n: number, v: 0 | 1): void;
  npcState(p: Player): NpcSessionState;
  envir?(map: string): Envir<Creature> | undefined;
  playerCount?(map: string): number;
  monsterCount?(map: string): number;
  clearMapMonsters?(map: string): void;
  giveSkill?(p: Player, name: string, lv: number): void;
  delSkill?(p: Player, name: string): void;
  setLevel?(p: Player, lv: number): void;
  gainExp?(p: Player, exp: number): void;
  recallMob?(p: Player, name: string, count: number): void;
  killSlaves?(p: Player): void;
  getPkPoint?(p: Player): number;
  setPkPoint?(p: Player, value: number): void;
  getGameGold?(p: Player): number;
  setGameGold?(p: Player, value: number): void;
  getCreditPoint?(p: Player): number;
  setCreditPoint?(p: Player, value: number): void;
  setTimeRecall?(p: Player, map: string, x: number, y: number, untilAt: number): void;
  clearTimeRecall?(p: Player): void;
  getGlobalVar?(index: number): number;
  setGlobalVar?(index: number, value: number): void;
  getGameTime?(): number;
  getNow?(): Date;
  getOwnerGuild?(): string;
  getCastleLord?(): string;
  resolveExtraVar?(tag: string, p: Player): string | null;
  npcRenderMain?(npc: Npc, p: Player, sayText: string): string;
  handleBuiltInNpc?(ctx: GameContext, host: ScriptHost, npc: Npc, p: Player, lowerLabel: string, rawData: string, now: number): boolean;
  broadcastMsg?(text: string): void;
  sendSysMsg?(p: Player, text: string, fColor?: number, bColor?: number): void;
  log?(line: string): void;
  serverName?: string;
}

export interface MemoryTimeRecall {
  map: string;
  x: number;
  y: number;
  untilAt: number;
}

export interface MemoryScriptHost extends ScriptHost {
  readonly flags: WeakMap<Player, Uint8Array>;
  readonly states: WeakMap<Player, NpcSessionState>;
  readonly storage: WeakMap<Player, UserItem[]>;
  readonly pkPoints: WeakMap<Player, number>;
  readonly gameGold: WeakMap<Player, number>;
  readonly creditPoints: WeakMap<Player, number>;
  readonly timeRecalls: WeakMap<Player, MemoryTimeRecall>;
  readonly globalVars: Map<number, number>;
  readonly envirs: Map<string, Envir<Creature>>;
  readonly recalled: { player: Player; name: string; count: number }[];
  readonly clearedMaps: string[];
  readonly broadcasts: string[];
  readonly logs: string[];
  gameTime: number;
  nowDate?: Date;
  ownerGuild?: string;
  castleLord?: string;
  getStorage(p: Player): UserItem[];
}

/** In-memory ScriptHost (also satisfies MerchantHost) for unit tests. */
export function createMemoryScriptHost(opts: { serverName?: string; envirs?: Iterable<Envir<Creature>> } = {}): MemoryScriptHost {
  const flags = new WeakMap<Player, Uint8Array>();
  const states = new WeakMap<Player, NpcSessionState>();
  const storage = new WeakMap<Player, UserItem[]>();
  const pkPoints = new WeakMap<Player, number>();
  const gameGold = new WeakMap<Player, number>();
  const creditPoints = new WeakMap<Player, number>();
  const timeRecalls = new WeakMap<Player, MemoryTimeRecall>();
  const globalVars = new Map<number, number>();
  const envirs = new Map<string, Envir<Creature>>();
  for (const e of opts.envirs ?? []) envirs.set(e.name, e);
  const recalled: { player: Player; name: string; count: number }[] = [];
  const clearedMaps: string[] = [];
  const broadcasts: string[] = [];
  const logs: string[] = [];

  const getFlags = (p: Player): Uint8Array => {
    let f = flags.get(p);
    if (!f) {
      f = new Uint8Array(QUEST_FLAG_BYTES);
      flags.set(p, f);
    }
    return f;
  };

  const host: MemoryScriptHost = {
    flags,
    states,
    storage,
    pkPoints,
    gameGold,
    creditPoints,
    timeRecalls,
    globalVars,
    envirs,
    recalled,
    clearedMaps,
    broadcasts,
    logs,
    gameTime: 1,
    serverName: opts.serverName ?? SERVER_NAME,
    getQuestFlag: (p, n) => readQuestFlag(getFlags(p), n),
    setQuestFlag: (p, n, v) => writeQuestFlag(getFlags(p), n, v),
    npcState(p) {
      let st = states.get(p);
      if (!st) {
        st = createNpcSessionState();
        states.set(p, st);
      }
      return st;
    },
    getStorage(p) {
      let list = storage.get(p);
      if (!list) {
        list = [];
        storage.set(p, list);
      }
      return list;
    },
    envir: (map) => envirs.get(map),
    playerCount(map) {
      const e = envirs.get(map);
      if (!e) return 0;
      return e.objectsInRange(0, 0, Math.max(e.width, e.height)).filter((o) => o.isPlayer && !o.ghost).length;
    },
    monsterCount(map) {
      const e = envirs.get(map);
      if (!e) return 0;
      return e.objectsInRange(0, 0, Math.max(e.width, e.height)).filter((o) => !o.isPlayer && !o.death && !o.ghost).length;
    },
    clearMapMonsters(map) {
      clearedMaps.push(map);
      const e = envirs.get(map);
      if (!e) return;
      for (const o of e.objectsInRange(0, 0, Math.max(e.width, e.height))) {
        if (!o.isPlayer && !o.master) o.hp = 0;
      }
    },
    recallMob(p, name, count) {
      recalled.push({ player: p, name, count });
    },
    getPkPoint: (p) => pkPoints.get(p) ?? 0,
    getGameGold: (p) => gameGold.get(p) ?? 0,
    setGameGold: (p, v) => { gameGold.set(p, v); },
    getCreditPoint: (p) => creditPoints.get(p) ?? 0,
    setCreditPoint: (p, v) => { creditPoints.set(p, v); },
    setTimeRecall: (p, map, x, y, untilAt) => { timeRecalls.set(p, { map, x, y, untilAt }); },
    clearTimeRecall: (p) => { timeRecalls.delete(p); },
    getGlobalVar: (i) => globalVars.get(i) ?? 0,
    setGlobalVar: (i, v) => { globalVars.set(i, v); },
    getGameTime: () => host.gameTime,
    getNow: () => host.nowDate ?? new Date(),
    getOwnerGuild: () => host.ownerGuild ?? '????',
    getCastleLord: () => host.castleLord ?? '????',
    broadcastMsg: (text) => { broadcasts.push(text); },
    log: (line) => { logs.push(line); },
  };
  return host;
}

const loggedUnknownByHost = new WeakMap<ScriptHost, Set<string>>();
const dVarsByState = new WeakMap<NpcSessionState, number[]>();

function logUnknownOnce(host: ScriptHost, kind: 'condition' | 'action', cmd: string): void {
  let set = loggedUnknownByHost.get(host);
  if (!set) {
    set = new Set<string>();
    loggedUnknownByHost.set(host, set);
  }
  if (set.has(cmd)) return;
  set.add(cmd);
  host.log?.(`script: unknown ${kind} command ${cmd}`);
}

function getDVals(state: NpcSessionState): number[] {
  let d = dVarsByState.get(state);
  if (!d) {
    d = new Array<number>(10).fill(0);
    dVarsByState.set(state, d);
  }
  return d;
}

function toInt(s: string | undefined, def: number): number {
  if (s === undefined || s === '') return def;
  return /^-?\d+$/.test(s) ? Number.parseInt(s, 10) : def;
}

function parseFlagIndex(raw: string | undefined): number {
  if (!raw) return 0;
  const s = raw.startsWith('[') && raw.endsWith(']') ? raw.slice(1, -1) : raw;
  return toInt(s, 0);
}

function findStdItemByName(ctx: GameContext, name: string) {
  const exact = ctx.data.stdItems.get(name);
  if (exact) return exact;
  const lower = name.toLowerCase();
  for (const std of ctx.data.stdItems.values()) {
    if (std.name.toLowerCase() === lower) return std;
  }
  return undefined;
}

interface ParsedVarRef {
  kind: 'P' | 'N' | 'S' | 'G' | 'D';
  index: number;
}

/** M2Share.pas:3655-3709 GetValNameNo + GeeM2 N/S dynamic var names. */
function parseVarRef(raw: string | undefined): ParsedVarRef | null {
  if (!raw || raw.length < 2) return null;
  const kind = raw[0].toUpperCase();
  const rest = raw.slice(1);
  if (!/^\d+$/.test(rest)) return null;
  const index = Number.parseInt(rest, 10);
  if (kind === 'P' && index < 10) return { kind: 'P', index };
  if (kind === 'D' && index < 10) return { kind: 'D', index };
  if (kind === 'N' || kind === 'S' || kind === 'G') return { kind, index };
  return null;
}

function readNumericVar(host: ScriptHost, state: NpcSessionState, ref: ParsedVarRef): number {
  switch (ref.kind) {
    case 'P': return state.pVars[ref.index] ?? 0;
    case 'D': return getDVals(state)[ref.index] ?? 0;
    case 'N': return state.nVars.get(ref.index) ?? 0;
    case 'G': return host.getGlobalVar?.(ref.index) ?? 0;
    default: return 0;
  }
}

function writeNumericVar(host: ScriptHost, state: NpcSessionState, ref: ParsedVarRef, value: number): void {
  switch (ref.kind) {
    case 'P': state.pVars[ref.index] = value; break;
    case 'D': getDVals(state)[ref.index] = value; break;
    case 'N': state.nVars.set(ref.index, value); break;
    case 'G': host.setGlobalVar?.(ref.index, value); break;
    default: break;
  }
}

function formatDateTime(d: Date): string {
  const p2 = (n: number): string => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())} ${p2(d.getHours())}:${p2(d.getMinutes())}:${p2(d.getSeconds())}`;
}

function resolveVarTag(ctx: GameContext, host: ScriptHost, npc: Npc, p: Player, tag: string): string | null {
  const upper = tag.toUpperCase();
  const state = host.npcState(p);
  if (upper.startsWith('$STR(') && upper.endsWith(')')) {
    const inner = tag.slice(5, -1).trim();
    const ref = parseVarRef(inner);
    if (!ref) return null;
    if (ref.kind === 'S') return state.sVars.get(ref.index) ?? '';
    return String(readNumericVar(host, state, ref));
  }
  switch (upper) {
    case '$USERNAME': return p.name;
    case '$LEVEL': return String(p.level);
    case '$HP': return String(p.hp);
    case '$MAXHP': return String(p.maxHp);
    case '$MP': return String(p.mp);
    case '$MAXMP': return String(p.maxMp);
    case '$GOLDCOUNT': return `${p.gold}/${HUMAN_MAX_GOLD}`;
    case '$PKPOINT': return String(host.getPkPoint?.(p) ?? 0);
    case '$EXP': return String(p.exp);
    case '$MAXEXP': return String(p.maxExp);
    case '$SERVERNAME': return host.serverName ?? SERVER_NAME;
    case '$DATETIME': return formatDateTime(host.getNow?.() ?? new Date());
    case '$PRICERATE': return String(npc.script.priceRate);
    case '$USERWEAPON': {
      const w = p.useItems[U_WEAPON];
      return w ? (p.stdItem(w.index)?.name ?? '') : (npc.isMerchant ? 'Weapon' : '');
    }
    case '$DRESS': {
      const d = p.useItems[U_DRESS];
      return d ? (p.stdItem(d.index)?.name ?? '') : '';
    }
    case '$OWNERGUILD': return host.getOwnerGuild?.() ?? '????';
    case '$LORD': return host.getCastleLord?.() ?? '????';
    case '$CREDITPOINT': return String(host.getCreditPoint?.(p) ?? 0);
    case '$GAMEGOLD': return String(host.getGameGold?.(p) ?? 0);
    default: return host.resolveExtraVar?.(upper, p) ?? null;
  }
}

/**
 * ObjNpc.pas:5864-6805 GetVariableText + 8428-8442 SendMerChantSayMsg:
 * substitutes up to 101 `<$TAG>` placeholders in dialog text.
 */
export function replaceScriptVars(
  ctx: GameContext,
  host: ScriptHost,
  npc: Npc,
  p: Player,
  text: string,
): string {
  let out = '';
  let pos = 0;
  let count = 0;
  while (pos < text.length && count < MAX_SCRIPT_VAR_TAGS) {
    const open = text.indexOf('<$', pos);
    if (open < 0) break;
    const close = text.indexOf('>', open + 2);
    if (close < 0) break;
    count++;
    const val = resolveVarTag(ctx, host, npc, p, text.slice(open + 1, close));
    out += val !== null ? text.slice(pos, open) + val : text.slice(pos, close + 1);
    pos = close + 1;
  }
  return out + text.slice(pos);
}

function checkJobMatch(job: number, raw: string): boolean {
  const up = raw.toUpperCase();
  if (up.startsWith('WARRIOR') || up === '战士') return job === JOB_WARRIOR;
  if (up.startsWith('WIZARD') || up === '法师') return job === JOB_WIZARD;
  if (up.startsWith('TAOIST') || up === '道士') return job === JOB_TAOIST;
  return true;
}

function checkDayTimeMatch(gameTime: number, raw: string): boolean {
  switch (raw.toUpperCase()) {
    case 'SUNRAISE':
    case 'SUNRISE': return gameTime === 0;
    case 'DAY': return gameTime === 1;
    case 'SUNSET': return gameTime === 2;
    case 'NIGHT': return gameTime === 3;
    default: return true;
  }
}

function compareOp(actual: number, opRaw: string | undefined, expected: number): boolean {
  const ch = opRaw?.[0] ?? '';
  if (ch === '=') return actual === expected;
  if (ch === '>') return actual > expected;
  if (ch === '<') return actual < expected;
  return actual >= expected;
}

/** ObjBase.pas:24539-24567 QuestCheckItem: count, sum of dura, and max dura for bag items matching name. */
function questCheckItem(p: Player, itemName: string): { count: number; sumDura: number; maxDura: number } {
  const wanted = itemName.toLowerCase();
  let count = 0;
  let sumDura = 0;
  let maxDura = 0;
  for (const ui of p.bag) {
    const std = p.stdItem(ui.index);
    if (!std || std.name.toLowerCase() !== wanted) continue;
    if (ui.dura > maxDura) maxDura = ui.dura;
    sumDura += ui.dura;
    count++;
  }
  return { count, sumDura, maxDura };
}

/** ObjNpc.pas:6844-6939 CheckItemW: worn slot alias or item name count. */
function checkItemWorn(p: Player, itemOrSlot: string, minCount: number): boolean {
  const prefix = itemOrSlot.slice(0, 4).toUpperCase();
  if (prefix === '[NEC') return p.useItems[U_NECKLACE] !== null;
  if (prefix === '[RIN') return p.useItems[U_RINGL] !== null || p.useItems[U_RINGR] !== null;
  if (prefix === '[ARM') return p.useItems[U_ARMRINGL] !== null || p.useItems[U_ARMRINGR] !== null;
  if (prefix === '[WEA') return p.useItems[U_WEAPON] !== null;
  if (prefix === '[HEL') return p.useItems[U_HELMET] !== null;
  if (prefix === '[BUJ' || prefix === '[U_B') return p.useItems[U_BUJUK] !== null;
  if (prefix === '[DRE') return p.useItems[U_DRESS] !== null;

  const wanted = itemOrSlot.toLowerCase();
  let count = 0;
  for (const u of p.useItems) {
    if (!u) continue;
    if (p.stdItem(u.index)?.name.toLowerCase() === wanted) count++;
  }
  return count > 0 && count >= minCount;
}

/** ObjNpc.pas:6969-7739 QuestCheckCondition. Unknown conditions log once and skip. */
function evaluateCondition(
  ctx: GameContext,
  host: ScriptHost,
  p: Player,
  state: NpcSessionState,
  c: ScriptCommand,
): boolean {
  const { cmd, params } = c;
  switch (cmd) {
    case 'CHECK': {
      const idx = parseFlagIndex(params[0]);
      const expected = toInt(params[1], 0);
      const cur = host.getQuestFlag(p, idx);
      return expected === 0 ? cur === 0 : cur !== 0;
    }
    case 'RANDOM':
      return ctx.rng.random(toInt(params[0], 0)) === 0;
    case 'GENDER':
      return (params[0] ?? '').toUpperCase() === 'MAN' ? p.sex === 0 : p.sex !== 0;
    case 'DAYTIME':
      return checkDayTimeMatch(host.getGameTime?.() ?? 1, params[0] ?? '');
    case 'CHECKLEVEL':
      return p.level >= toInt(params[0], 0);
    case 'CHECKLEVELEX': {
      const target = toInt(params[1], -1);
      return target >= 0 && compareOp(p.level, params[0], target);
    }
    case 'CHECKJOB':
      return checkJobMatch(p.job, params[0] ?? '');
    case 'CHECKITEM':
      return questCheckItem(p, params[0] ?? '').count >= toInt(params[1], 0);
    case 'CHECKITEMW':
      return checkItemWorn(p, params[0] ?? '', toInt(params[1], 0));
    case 'CHECKGOLD':
      return p.gold >= toInt(params[0], 0);
    case 'CHECKPKPOINT':
      return Math.floor((host.getPkPoint?.(p) ?? 0) / 100) >= toInt(params[0], 0);
    case 'CHECKBAGGAGE': {
      if (p.bag.length >= MAX_BAG_ITEMS) return false;
      const itemName = params[0] ?? '';
      if (itemName === '') return true;
      const std = findStdItemByName(ctx, itemName);
      return std !== undefined && p.weight + std.weight <= p.maxWeight;
    }
    case 'EQUAL':
    case 'LARGE':
    case 'SMALL': {
      const ref = parseVarRef(params[0]);
      if (!ref) return false;
      if (ref.kind === 'S') {
        if (cmd !== 'EQUAL') return false;
        return (state.sVars.get(ref.index) ?? '') === (params[1] ?? '');
      }
      const lhs = readNumericVar(host, state, ref);
      const rhsRef = parseVarRef(params[1]);
      const rhs = rhsRef && rhsRef.kind !== 'S' ? readNumericVar(host, state, rhsRef) : toInt(params[1], 0);
      if (cmd === 'EQUAL') return lhs === rhs;
      if (cmd === 'LARGE') return lhs > rhs;
      return lhs < rhs;
    }
    case 'CHECKSLAVECOUNT': {
      const target = toInt(params[1], -1);
      if (target < 0) return false;
      const count = p.slaves.filter((s) => !s.ghost).length;
      return compareOp(count, params[0], target);
    }
    case 'CHECKDURA': {
      const info = questCheckItem(p, params[0] ?? '');
      return bankersRound(info.maxDura / 1000) >= toInt(params[1], 0);
    }
    case 'CHECKDURAEVA': {
      const info = questCheckItem(p, params[0] ?? '');
      if (info.count <= 0) return false;
      return bankersRound(info.sumDura / info.count / 1000) >= toInt(params[1], 0);
    }
    case 'CHECKHUM':
      return (host.playerCount?.(params[0] ?? '') ?? 0) >= toInt(params[1], 0);
    case 'CHECKMONMAP':
      return (host.monsterCount?.(params[0] ?? '') ?? 0) >= toInt(params[1], 0);
    case 'DAYOFWEEK': {
      const target = DAY_PREFIX_TO_INDEX[(params[0] ?? '').slice(0, 3).toUpperCase()];
      if (target === undefined) return true;
      return (host.getNow?.() ?? new Date()).getDay() === target;
    }
    case 'HOUR': {
      const min = toInt(params[0], 0);
      let max = toInt(params[1], 0);
      if (min !== 0 && max === 0) max = min;
      const h = (host.getNow?.() ?? new Date()).getHours();
      return h >= min && h <= max;
    }
    case 'MIN': {
      const min = toInt(params[0], 0);
      let max = toInt(params[1], 0);
      if (min !== 0 && max === 0) max = min;
      const m = (host.getNow?.() ?? new Date()).getMinutes();
      return m >= min && m <= max;
    }
    default:
      logUnknownOnce(host, 'condition', cmd);
      return true;
  }
}

function checkConditions(
  ctx: GameContext,
  host: ScriptHost,
  p: Player,
  state: NpcSessionState,
  conditions: readonly ScriptCommand[],
): boolean {
  for (const c of conditions) {
    if (!evaluateCondition(ctx, host, p, state, c)) return false;
  }
  return true;
}

/** ObjNpc.pas:8981-9065 ActionOfGiveItem. */
function actionGive(ctx: GameContext, p: Player, itemName: string, rawCount: number, now: number): void {
  if (itemName === '' || rawCount <= 0) return;
  if (itemName.toLowerCase() === GOLD_NAME) {
    if (p.gold + rawCount <= HUMAN_MAX_GOLD) p.gold += rawCount;
    else p.gold = HUMAN_MAX_GOLD;
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
    return;
  }
  const std = findStdItemByName(ctx, itemName);
  if (!std) return;
  const count = rawCount >= 1 && rawCount <= 50 ? rawCount : 1;
  let addedToBag = false;
  for (let i = 0; i < count; i++) {
    const ui: UserItem = { makeIndex: ctx.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax };
    if (p.bag.length < MAX_BAG_ITEMS) {
      p.bag.push(ui);
      const add = addItemMessage(p, ui);
      if (add) p.send(add);
      addedToBag = true;
    } else {
      dropItemDown(ctx, p, ui, p, now, 3);
    }
  }
  if (addedToBag) weightChanged(p);
}

/** ObjNpc.pas:7473-7521 TakeItem. */
function actionTake(ctx: GameContext, p: Player, itemName: string, count: number): void {
  if (itemName === '' || count <= 0) return;
  if (itemName.toLowerCase() === GOLD_NAME) {
    if (p.gold >= count) p.gold -= count;
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
    return;
  }
  const wanted = itemName.toLowerCase();
  const gone: string[] = [];
  let left = count;
  for (let i = p.bag.length - 1; i >= 0 && left > 0; i--) {
    const ui = p.bag[i];
    const std = p.stdItem(ui.index);
    if (!std || std.name.toLowerCase() !== wanted) continue;
    p.bag.splice(i, 1);
    gone.push(`${std.name}/${ui.makeIndex}`);
    left--;
  }
  if (gone.length > 0) {
    p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
    weightChanged(p);
  }
}

/** ObjNpc.pas:7599-7738 TakeWItem. */
function actionTakeW(p: Player, itemOrSlot: string, count: number): void {
  const removeSlot = (slot: number): boolean => {
    const u = p.useItems[slot];
    if (!u) return false;
    const name = p.stdItem(u.index)?.name ?? '';
    p.useItems[slot] = null;
    p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${name}/${u.makeIndex}/`)));
    p.recalcAbility();
    return true;
  };
  const prefix = itemOrSlot.slice(0, 4).toUpperCase();
  if (prefix === '[NEC') { removeSlot(U_NECKLACE); return; }
  if (prefix === '[RIN') { if (!removeSlot(U_RINGL)) removeSlot(U_RINGR); return; }
  if (prefix === '[ARM') { if (!removeSlot(U_ARMRINGL)) removeSlot(U_ARMRINGR); return; }
  if (prefix === '[WEA') { removeSlot(U_WEAPON); return; }
  if (prefix === '[HEL') { removeSlot(U_HELMET); return; }
  if (prefix === '[DRE') { removeSlot(U_DRESS); return; }
  if (prefix === '[U_B' || prefix === '[BUJ') { removeSlot(U_BUJUK); return; }

  const wanted = itemOrSlot.toLowerCase();
  const gone: string[] = [];
  let left = count;
  for (let i = 0; i < p.useItems.length && left > 0; i++) {
    const u = p.useItems[i];
    if (!u) continue;
    const std = p.stdItem(u.index);
    if (!std || std.name.toLowerCase() !== wanted) continue;
    p.useItems[i] = null;
    gone.push(`${std.name}/${u.makeIndex}`);
    left--;
  }
  if (gone.length > 0) {
    p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
    p.recalcAbility();
  }
}

/** ObjNpc.pas:3356-3387 ActionOfLineMsg. */
function actionSendMsg(ctx: GameContext, host: ScriptHost, npc: Npc, p: Player, params: readonly string[]): void {
  const kind = toInt(params[0], -1);
  let text = replaceScriptVars(ctx, host, npc, p, params.slice(1).join(' '));
  text = text.replaceAll('%s', p.name).replaceAll('%d', npc.name);
  const sendBroadcast = (msg: string): void => {
    if (host.broadcastMsg) host.broadcastMsg(msg);
    else sysMessage(p, msg);
  };
  const sendColorSys = (fColor: number, bColor: number): void => {
    if (host.sendSysMsg) host.sendSysMsg(p, text, fColor, bColor);
    else p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: makeWord(fColor, bColor) }, encodeString(text)));
  };
  switch (kind) {
    case 0: sendBroadcast(text); break;
    case 1: sendBroadcast(`(*) ${text}`); break;
    case 2: sendBroadcast(`[${npc.name}]${text}`); break;
    case 3: sendBroadcast(`[${p.name}]${text}`); break;
    case 4: sendBroadcast(text); break;
    case 5: sendColorSys(255, 56); break;
    case 6: sendColorSys(219, 255); break;
    case 7: sendColorSys(255, 252); break;
    case 8:
    case 9:
      sendColorSys(219, 255);
      break;
    default:
      break;
  }
}

function actionAddSkill(ctx: GameContext, host: ScriptHost, p: Player, name: string, lv: number): void {
  const clampedLv = Math.min(3, Math.max(0, lv));
  if (host.giveSkill) {
    host.giveSkill(p, name, clampedLv);
    return;
  }
  const def = ctx.data.magicByName.get(name);
  if (!def || p.getMagic(def.id) || p.magics.length >= MAX_MAGICS) return;
  const m = { id: def.id, level: clampedLv, train: 0, key: 0 };
  p.magics.push(m);
  p.recalcAbility();
  p.send(makeMessage(SM_ADDMAGIC, { series: 1 }, encodeClientMagic(toClientMagic(def, m))));
}

function actionDelSkill(ctx: GameContext, host: ScriptHost, p: Player, name: string): void {
  if (host.delSkill) {
    host.delSkill(p, name);
    return;
  }
  const def = ctx.data.magicByName.get(name);
  if (!def) return;
  const idx = p.magics.findIndex((m) => m.id === def.id);
  if (idx < 0) return;
  p.magics.splice(idx, 1);
  p.recalcAbility();
  p.send(makeMessage(SM_DELMAGIC, { recog: def.id }));
}

function actionChangeLevel(ctx: GameContext, host: ScriptHost, p: Player, opRaw: string, delta: number): void {
  if (delta < 0) return;
  const op = opRaw[0] ?? '';
  let nextLevel = p.level;
  if (op === '=') {
    if (delta <= 0 || delta > MAX_LEVEL) return;
    nextLevel = delta;
  } else if (op === '-') {
    nextLevel = Math.max(0, Math.min(MAX_LEVEL, p.level - delta));
  } else if (op === '+') {
    nextLevel = Math.max(0, Math.min(MAX_LEVEL, p.level + delta));
  } else {
    return;
  }
  if (host.setLevel) {
    host.setLevel(p, nextLevel);
    return;
  }
  p.level = nextLevel;
  p.maxExp = levelExp(ctx.data.exp, p.level);
  p.recalcAbility();
  p.hp = p.maxHp;
  p.mp = p.maxMp;
  p.send(makeMessage(SM_LEVELUP, { recog: p.exp, param: p.level }));
  p.send(abilityMessage(p));
  p.send(subAbilityMessage(p));
  healthSpellChanged(p);
}

function applyMethodValue(cur: number, opRaw: string, amount: number, maxCap = Number.MAX_SAFE_INTEGER): number | null {
  if (amount < 0) return null;
  const op = opRaw[0] ?? '';
  if (op === '=') return Math.min(maxCap, amount);
  if (op === '-') return Math.max(0, cur - amount);
  if (op === '+') return Math.min(maxCap, Math.max(0, cur + amount));
  return null;
}

/** ObjNpc.pas:7740-8427 QuestActionProcess. Returns false on BREAK or GOTO infinite-loop abort. */
function runActions(
  ctx: GameContext,
  host: ScriptHost,
  npc: Npc,
  p: Player,
  state: NpcSessionState,
  actions: readonly ScriptCommand[],
  now: number,
): boolean {
  let param1Str = '';
  let param2Num = 0;
  let param3Num = 0;

  for (const a of actions) {
    const { cmd, params } = a;
    switch (cmd) {
      case 'SET': {
        const idx = parseFlagIndex(params[0]);
        const val = toInt(params[1], 0);
        host.setQuestFlag(p, idx, val !== 0 ? 1 : 0);
        break;
      }
      case 'RESET': {
        const idx = parseFlagIndex(params[0]);
        const count = params[1] !== undefined ? toInt(params[1], 1) : 1;
        for (let ii = 0; ii < count; ii++) host.setQuestFlag(p, idx + ii, 0);
        break;
      }
      case 'GIVE': {
        const count = params[1] !== undefined ? toInt(params[1], 1) : 1;
        actionGive(ctx, p, params[0] ?? '', count, now);
        break;
      }
      case 'TAKE': {
        const count = params[1] !== undefined ? toInt(params[1], 1) : 1;
        actionTake(ctx, p, params[0] ?? '', count);
        break;
      }
      case 'TAKEW': {
        const count = params[1] !== undefined ? toInt(params[1], 1) : 1;
        actionTakeW(p, params[0] ?? '', count);
        break;
      }
      case 'MAPMOVE':
        ctx.spaceMove(p, params[0] ?? '', toInt(params[1], 0), toInt(params[2], 0), now, true);
        break;
      case 'MAP':
        ctx.spaceMove(p, params[0] ?? '', null, null, now, true);
        break;
      case 'GOTO': {
        state.gotoCount++;
        if (state.gotoCount > MAX_SCRIPT_GOTO_COUNT) {
          host.log?.(`[脚本死循环] NPC:${npc.name} (${npc.x}:${npc.y}) GOTO ${params[0] ?? ''}`);
          return false;
        }
        gotoLabel(ctx, host, npc, p, params[0] ?? '', false, now);
        break;
      }
      case 'BREAK':
        return false;
      case 'CLOSE':
        p.send(makeMessage(SM_MERCHANTDLGCLOSE, { recog: npc.id }));
        break;
      case 'OPENSTORAGEVIEW':
        // Not Delphi: GeeM2's "打开仓库" (OpenStorageView <page>). Opens the storage window of @storage.
        if (npc.script.perms.storage) p.send(makeMessage(SM_SENDUSERSTORAGEITEM, { recog: npc.id }));
        break;
      case 'MESSAGEBOX': {
        const body = replaceScriptVars(ctx, host, npc, p, params[0] ?? '');
        p.send(makeMessage(SM_MENU_OK, { recog: p.id }, encodeString(body)));
        break;
      }
      case 'SENDMSG':
        actionSendMsg(ctx, host, npc, p, params);
        break;
      case 'MOV': {
        const ref = parseVarRef(params[0]);
        if (!ref) break;
        if (ref.kind === 'S') {
          state.sVars.set(ref.index, replaceScriptVars(ctx, host, npc, p, params[1] ?? ''));
          break;
        }
        const rhsRef = parseVarRef(params[1]);
        const val = rhsRef && rhsRef.kind !== 'S' ? readNumericVar(host, state, rhsRef) : toInt(params[1], 0);
        writeNumericVar(host, state, ref, val);
        break;
      }
      case 'MOVR': {
        const ref = parseVarRef(params[0]);
        if (!ref || ref.kind === 'S') break;
        writeNumericVar(host, state, ref, ctx.rng.random(toInt(params[1], 0)));
        break;
      }
      case 'INC': {
        const ref = parseVarRef(params[0]);
        if (!ref || ref.kind === 'S') break;
        const delta = params[1] !== undefined ? toInt(params[1], 1) : 1;
        writeNumericVar(host, state, ref, readNumericVar(host, state, ref) + (delta > 1 ? delta : 1));
        break;
      }
      case 'DEC': {
        const ref = parseVarRef(params[0]);
        if (!ref || ref.kind === 'S') break;
        const delta = params[1] !== undefined ? toInt(params[1], 1) : 1;
        writeNumericVar(host, state, ref, readNumericVar(host, state, ref) - (delta > 1 ? delta : 1));
        break;
      }
      case 'SUM': {
        const r1 = parseVarRef(params[0]);
        if (!r1 || r1.kind === 'S') break;
        const r2 = parseVarRef(params[1]);
        const v1 = readNumericVar(host, state, r1);
        const v2 = r2 && r2.kind !== 'S' ? readNumericVar(host, state, r2) : 0;
        const dest: ParsedVarRef = { kind: r1.kind, index: 9 };
        writeNumericVar(host, state, dest, readNumericVar(host, state, dest) + v1 + v2);
        break;
      }
      case 'ADDSKILL':
        actionAddSkill(ctx, host, p, params[0] ?? '', toInt(params[1], 0));
        break;
      case 'DELSKILL':
        actionDelSkill(ctx, host, p, params[0] ?? '');
        break;
      case 'CHANGELEVEL':
        actionChangeLevel(ctx, host, p, params[0] ?? '', toInt(params[1], -1));
        break;
      case 'CHANGEEXP': {
        const amount = toInt(params[1], -1);
        if (amount < 0) break;
        const op = (params[0] ?? '')[0] ?? '';
        if (op === '+') {
          if (host.gainExp) host.gainExp(p, amount);
          else gainExp(ctx, p, amount);
        } else if (op === '=') {
          p.exp = amount;
        } else if (op === '-') {
          p.exp = Math.max(0, p.exp - amount);
        }
        break;
      }
      case 'GAMEGOLD': {
        const next = applyMethodValue(host.getGameGold?.(p) ?? 0, params[0] ?? '', toInt(params[1], -1));
        if (next !== null) host.setGameGold?.(p, next);
        break;
      }
      case 'CREDITPOINT': {
        const next = applyMethodValue(host.getCreditPoint?.(p) ?? 0, params[0] ?? '', toInt(params[1], -1), 0xff);
        if (next !== null) host.setCreditPoint?.(p, next);
        break;
      }
      case 'CHANGEPKPOINT': {
        const next = applyMethodValue(host.getPkPoint?.(p) ?? 0, params[0] ?? '', toInt(params[1], -1), 10_000);
        if (next !== null) host.setPkPoint?.(p, next);
        break;
      }
      case 'TIMERECALL': {
        const mins = Math.max(0, toInt(params[0], 0));
        host.setTimeRecall?.(p, p.envir.name, p.x, p.y, now + mins * 60_000);
        break;
      }
      case 'BREAKTIMERECALL':
        host.clearTimeRecall?.(p);
        break;
      case 'RECALLMOB': {
        const monName = params[0] ?? '';
        if (monName === '') break;
        if (host.recallMob) {
          const count = params[1] !== undefined ? Math.max(1, toInt(params[1], 1)) : 1;
          host.recallMob(p, monName, count);
        } else {
          makeSlave(ctx, p, monName, 3, toInt(params[1], 0), 100, now);
        }
        break;
      }
      case 'PARAM1':
        param1Str = params[0] ?? '';
        break;
      case 'PARAM2':
        param2Num = toInt(params[0], 0);
        break;
      case 'PARAM3':
        param3Num = toInt(params[0], 0);
        break;
      case 'PARAM4':
        break;
      case 'MONGEN': {
        const monName = params[0] ?? '';
        const count = params[1] !== undefined ? toInt(params[1], 1) : 1;
        const range = params[2] !== undefined ? toInt(params[2], 1) : 1;
        const env = host.envir?.(param1Str) ?? (param1Str === p.envir.name ? p.envir : undefined);
        if (!env || monName === '') break;
        for (let ii = 0; ii < count; ii++) {
          const rx = ctx.rng.random(range * 2 + 1) + (param2Num - range);
          const ry = ctx.rng.random(range * 2 + 1) + (param3Num - range);
          ctx.regenMonster(monName, env, rx, ry, now);
        }
        break;
      }
      case 'MONGENEX': {
        const mapName = params[0] ?? '';
        const mx = toInt(params[1], -1);
        const my = toInt(params[2], -1);
        const monName = params[3] ?? '';
        const range = toInt(params[4], 0);
        const count = toInt(params[5], 0);
        if (!mapName || mx <= 0 || my <= 0 || !monName || range <= 0 || count <= 0) break;
        const env = host.envir?.(mapName) ?? (mapName === p.envir.name ? p.envir : undefined);
        if (!env) break;
        for (let i = 0; i < count; i++) {
          const rx = ctx.rng.random(range * 2 + 1) + (mx - range);
          const ry = ctx.rng.random(range * 2 + 1) + (my - range);
          if (!ctx.regenMonster(monName, env, rx, ry, now)) break;
        }
        break;
      }
      case 'MONCLEAR': {
        const mapName = params[0] ?? '';
        if (host.clearMapMonsters) {
          host.clearMapMonsters(mapName);
        } else {
          const env = host.envir?.(mapName) ?? (mapName === p.envir.name ? p.envir : undefined);
          if (env) {
            for (const o of env.objectsInRange(0, 0, Math.max(env.width, env.height))) {
              if (!o.isPlayer && !o.master) o.hp = 0;
            }
          }
        }
        break;
      }
      case 'KILLSLAVE':
        if (host.killSlaves) host.killSlaves(p);
        else for (const s of p.slaves) s.hp = 0;
        break;
      default:
        logUnknownOnce(host, 'action', cmd);
        break;
    }
  }
  return true;
}

/**
 * ObjNpc.pas:8452-8540 TNormNpc.GotoLable:
 * binds session state to `npc`, verifies `extJmp` access, evaluates procedures in order,
 * populates `state.canJumpLabels`, and sends `SM_MERCHANTSAY` when rendered text is non-empty.
 */
export function gotoLabel(
  ctx: GameContext,
  host: ScriptHost,
  npc: Npc,
  p: Player,
  label: string,
  extJmp: boolean,
  now: number,
): boolean {
  const state = host.npcState(p);
  ensureNpcSession(state, npc.id);
  const record = npc.script.byLabel.get(label.trim().toLowerCase());
  if (!record) return false;
  if (extJmp && !record.extJmp) return false;

  let sayText = '';
  for (const proc of record.procedures) {
    const free = host.freeTeleport === true && proc.actions.some((a) => a.cmd === 'MAPMOVE' || a.cmd === 'MAP');
    const conditions = free ? proc.conditions.filter((c) => c.cmd !== 'CHECKGOLD') : proc.conditions;
    const actions = free ? proc.actions.filter((a) => !(a.cmd === 'TAKE' && (a.params[0] ?? '').toLowerCase() === GOLD_NAME)) : proc.actions;
    const passed = checkConditions(ctx, host, p, state, conditions);
    const toRun = passed ? actions : proc.elseActions;
    if (movesToClosedMap(ctx, host, npc, p, toRun)) {
      sayText += MSG_MAP_NOT_OPEN;
      break;
    }
    if (passed) {
      sayText += proc.say;
      if (!runActions(ctx, host, npc, p, state, actions, now)) break;
    } else {
      sayText += proc.elseSay;
      if (!runActions(ctx, host, npc, p, state, proc.elseActions, now)) break;
    }
  }
  if (sayText !== '' && host.freeTeleport === true) sayText = markFreeTeleports(npc.script, sayText);
  if (sayText !== '') {
    const decorated = label.trim().toLowerCase() === '@main' && host.npcRenderMain
      ? host.npcRenderMain(npc, p, sayText)
      : sayText;
    const rendered = replaceScriptVars(ctx, host, npc, p, decorated);
    state.canJumpLabels = extractJumpLabels(rendered);
    p.send(makeMessage(SM_MERCHANTSAY, { recog: npc.id, param: 0 }, encodeString(`${npc.name}/${rendered}`)));
  }
  return true;
}

/**
 * Not Delphi (MIR2_FREE_TELEPORT): gotoLabel skips CHECKGOLD and the gold TAKE of a section that moves the player, so
 * on a dialogue line whose link leads to such a paid move, the price text says 免费: `(2000元)` and `(需要2万元)` become
 * `(免费)`, `支付2000元` becomes `免费`. Other lines do not change.
 */
export function markFreeTeleports(script: ParsedScript, sayText: string): string {
  const paidMove = (label: string, depth = 0): boolean => {
    const rec = script.byLabel.get(label.trim().toLowerCase());
    if (!rec || depth > 3) return false;
    return rec.procedures.some((proc) => {
      const all = [...proc.actions, ...proc.elseActions];
      if (proc.conditions.some((c) => c.cmd === 'CHECKGOLD') && all.some((a) => a.cmd === 'MAPMOVE' || a.cmd === 'MAP')) return true;
      return all.some((a) => a.cmd === 'GOTO' && paidMove(a.params[0] ?? '', depth + 1));
    });
  };
  return sayText.split('\\').map((line) => {
    const links = [...line.matchAll(/<[^<>/]*\/(@[^>]+)>/g)].map((m) => m[1]);
    if (!links.some((l) => paidMove(l))) return line;
    return line
      .replace(/[(（]\s*(?:需要)?\s*[\d,万]+\s*元\s*[)）]/g, '(免费)')
      .replace(/支付\s*[\d,万]+\s*元/g, '免费');
  }).join('\\');
}

/** M10: some MAPMOVE / MAP in `actions` targets a map that ScriptHost.canEnterMap refuses (tags such as <$USERNAME> resolved). */
function movesToClosedMap(ctx: GameContext, host: ScriptHost, npc: Npc, p: Player, actions: readonly ScriptCommand[]): boolean {
  if (!host.canEnterMap) return false;
  return actions.some((a) => (a.cmd === 'MAPMOVE' || a.cmd === 'MAP')
    && !host.canEnterMap!(replaceScriptVars(ctx, host, npc, p, a.params[0] ?? '')));
}

function withinNpcRange(p: Player, npc: Npc): boolean {
  return !p.death && !p.ghost && p.envir === npc.envir
    && Math.abs(p.x - npc.x) <= NPC_CLICK_RANGE && Math.abs(p.y - npc.y) <= NPC_CLICK_RANGE;
}

/** ObjNpc.pas:4157-4163 TNormNpc.Click + ObjBase.pas:9833-9854 ClientClickNPC. */
export function clickNpc(ctx: GameContext, host: ScriptHost, npc: Npc, p: Player, now: number): boolean {
  if (!withinNpcRange(p, npc)) return false;
  const state = host.npcState(p);
  ensureNpcSession(state, npc.id);
  state.gotoCount = 0;
  state.goBackLabel = '';
  state.lastLabel = '';
  state.scriptLabel = '';
  return gotoLabel(ctx, host, npc, p, '@main', false, now);
}

/**
 * ObjNpc.pas:8639-8668 TNormNpc.UserSelect + ObjBase.pas:16058-16072 ClientMerchantDlgSelect
 * for non-merchant NPCs (e.g. `传送员`). Supports `@exit` and `@back` as well as script labels.
 */
export function selectNpcLabel(
  ctx: GameContext,
  host: ScriptHost,
  npc: Npc,
  p: Player,
  rawData: string,
  now: number,
): boolean {
  if (!withinNpcRange(p, npc)) return false;
  const trimmed = rawData.trim();
  if (!trimmed.startsWith('@')) return false;
  const cr = trimmed.indexOf('\r');
  const label = (cr >= 0 ? trimmed.slice(0, cr) : trimmed).trim();
  const lower = label.toLowerCase();

  const state = host.npcState(p);
  ensureNpcSession(state, npc.id);
  state.gotoCount = 0;

  if (lower === '@exit') {
    state.scriptLabel = trimmed;
    p.send(makeMessage(SM_MERCHANTDLGCLOSE, { recog: npc.id }));
    return true;
  }
  if (lower === '@back') {
    const target = state.goBackLabel || '@main';
    if (state.lastLabel !== '') state.lastLabel = '';
    else state.goBackLabel = '';
    state.scriptLabel = trimmed;
    return gotoLabel(ctx, host, npc, p, target, false, now);
  }
  if (host.handleBuiltInNpc?.(ctx, host, npc, p, lower, trimmed, now)) {
    return true;
  }

  const canJump = lower === '@main' || state.canJumpLabels.has(lower);
  if (!canJump) {
    const record = npc.script.byLabel.get(lower);
    if (!record || !record.extJmp) return false;
  }

  if (state.lastLabel.toLowerCase() !== lower) {
    state.goBackLabel = state.lastLabel;
    state.lastLabel = label;
  }
  state.scriptLabel = trimmed;
  const jumped = gotoLabel(ctx, host, npc, p, label, !canJump, now);
  if (!jumped && canJump && lower !== '@main') sayLinkNotOpen(npc, p);
  return jumped || canJump;
}
