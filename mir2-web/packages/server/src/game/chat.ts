// Chat dispatch, whisper, shout, @-commands and anti-flood: TPlayObject.ProcessUserLineMsg / ProcessSayMsg /
// Whisper / CmdPrvMsg and TUserEngine.CryCry (M2Server/ObjBase.pas:2168-2230, 7188-7700, 8601-8740, 13969-13996,
// 20401-20408; UsrEngn.pas:1508-1528, GPL-3.0).
import type { MapFlags } from '@mir2/shared/game/mapInfo';
import {
  FLOOD_MAX_COUNT, FLOOD_MUTE_MS, FLOOD_WINDOW_MS, SAY_MAX_BYTES, SHOUT_COOLDOWN_MS, SHOUT_MIN_LEVEL, SHOUT_RANGE,
  truncateSayMsg,
} from '@mir2/shared/game/shop';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_HEAR, SM_SYSMESSAGE, SM_WHISPER } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Creature } from './creature';
import { changeAttackMode } from './pk';
import type { Player } from './player';

/** M2Share.pas:1838-1855 default palette color pairs (fg, bg). */
const COLOR_HEAR = makeWord(0, 255);
const COLOR_WHISPER = makeWord(252, 255);
const COLOR_SHOUT = makeWord(0, 151);
const COLOR_GREEN = makeWord(219, 255);
const COLOR_RED = makeWord(255, 56);

export interface ChatHost {
  players: Iterable<Player>;
  findPlayer(name: string): Player | null;
  sendRef(c: Creature, m: GameMessage, includeSelf?: boolean): void;
  mapFlags?(mapName: string): MapFlags | undefined;
  groupChat?(p: Player, text: string): void;
  guildChat?(p: Player, text: string): void;
  toggleGuildAuthAlly?(p: Player): void;
  guildAddMember?(p: Player, targetName: string): void;
  guildDelMember?(p: Player, targetName: string): void;
  guildMakeAlly?(p: Player): void;
  /** @move x y (传送戒指, userMove.ts). */
  userMove?(p: Player, sx: string, sy: string, now: number): void;
  serverName?: string;
  /** Not Delphi: every say, shout and whisper after it went out (the AI bots listen and may answer). */
  heard?(p: Player, text: string, channel: 'say' | 'shout' | 'whisper', to: Player | null): void;
}

export interface ChatState {
  hearWhisper: boolean;
  hearShout: boolean;
  whisperBlockList: Set<string>;
  sayMsgTick: number;
  sayMsgCount: number;
  disableSayUntil: number;
  shoutTick: number;
}

const chatStates = new WeakMap<Player, ChatState>();

export function getChatState(p: Player): ChatState {
  let state = chatStates.get(p);
  if (!state) {
    state = {
      hearWhisper: true,
      hearShout: true,
      whisperBlockList: new Set<string>(),
      sayMsgTick: Number.NEGATIVE_INFINITY,
      sayMsgCount: 0,
      disableSayUntil: Number.NEGATIVE_INFINITY,
      shoutTick: Number.NEGATIVE_INFINITY,
    };
    chatStates.set(p, state);
  }
  return state;
}

export function resetChatState(p: Player): void {
  chatStates.delete(p);
}

function sendSysMsg(p: Player, text: string, color: number): void {
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: color }, encodeString(text)));
}

function findBlockedName(list: Set<string>, name: string): string | null {
  const lower = name.toLowerCase();
  for (const entry of list) {
    if (entry.toLowerCase() === lower) return entry;
  }
  return null;
}

function formatDateTime(d: Date): string {
  const pad = (n: number): string => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

/** ObjBase.pas:7330-7700, 13969-13996 player-usable `@` commands. */
function handleAtCommand(host: ChatHost, p: Player, state: ChatState, text: string, now: number): void {
  const parts = text.slice(1).trim().split(/[\s:,]+/);
  const cmd = (parts[0] ?? '').toLowerCase();
  const arg1 = parts[1] ?? '';

  switch (cmd) {
    case 'allowmsg':
      state.hearWhisper = !state.hearWhisper;
      sendSysMsg(p, state.hearWhisper ? '[允许私聊]' : '[禁止私聊]', COLOR_GREEN);
      break;
    case 'letshout':
      state.hearShout = !state.hearShout;
      sendSysMsg(p, state.hearShout ? '[允许群聊]' : '[禁止群聊]', COLOR_GREEN);
      break;
    case 'prvmsg': {
      if (!arg1 || arg1.startsWith('?')) {
        sendSysMsg(p, '格式: @PrvMsg 人物名称', COLOR_RED);
        return;
      }
      const existing = findBlockedName(state.whisperBlockList, arg1);
      if (existing !== null) {
        state.whisperBlockList.delete(existing);
        sendSysMsg(p, `${arg1} 已从禁止私聊列表中删除...`, COLOR_GREEN);
      } else {
        state.whisperBlockList.add(arg1);
        sendSysMsg(p, `${arg1} 已被加入禁止私聊列表...`, COLOR_GREEN);
      }
      break;
    }
    case 'rest':
    case '休息':
      // ObjBase.pas:10987-10996 CmdChangeSalveStatus (client Ctrl+A sends @Rest): only with slaves.
      if (p.slaves.length > 0) {
        p.slaveRelax = !p.slaveRelax;
        sendSysMsg(p, p.slaveRelax ? '宝宝行动：休息' : '宝宝行动：攻击', COLOR_GREEN);
      }
      break;
    case 'date':
      sendSysMsg(p, `当前日期时间: ${formatDateTime(new Date())}`, COLOR_GREEN);
      break;
    case 'attackmode':
    case '攻击模式': {
      const explicit = arg1 !== '' && /^\d+$/.test(arg1) ? Number.parseInt(arg1, 10) : undefined;
      changeAttackMode(p, explicit);
      break;
    }
    case 'allowdeal':
    case 'lettrade':
    case '允许交易':
      p.allowDeal = !p.allowDeal;
      sendSysMsg(p, p.allowDeal ? '[允许交易]' : '[禁止交易]', COLOR_GREEN);
      break;
    case 'allowguild':
    case 'letguild':
    case '允许加入门派':
      p.allowGuild = !p.allowGuild;
      sendSysMsg(p, p.allowGuild ? '[允许加入行会]' : '[拒绝加入行会]', COLOR_GREEN);
      break;
    case 'allowguildchat':
    case 'banguildchat':
    case '允许行会聊天':
      p.banGuildChat = !p.banGuildChat;
      sendSysMsg(p, p.banGuildChat ? '[允许行会聊天]' : '[禁止行会聊天]', COLOR_GREEN);
      break;
    case '拒绝行会聊天':
      p.banGuildChat = false;
      sendSysMsg(p, '[禁止行会聊天]', COLOR_GREEN);
      break;
    case 'enableauthally':
    case 'letally':
    case '允许联盟':
      host.toggleGuildAuthAlly?.(p);
      break;
    case 'ally':
    case '联盟':
      host.guildMakeAlly?.(p);
      break;
    case 'joinguild':
    case '加入门派':
      if (arg1) host.guildAddMember?.(p, arg1);
      break;
    case 'move':
      host.userMove?.(p, arg1, parts[2] ?? '', now);
      break;
    case 'leaveguild':
    case '退出门派':
    case '退出行会':
      host.guildDelMember?.(p, p.name);
      break;
    default:
      break;
  }
}

/** ObjBase.pas:2168-2217 TPlayObject.Whisper. */
function handleWhisper(host: ChatHost, p: Player, body: string): void {
  const match = /^\s*(\S+)(?:\s+(.*))?$/.exec(body);
  if (!match) return;
  const targetName = match[1];
  const msg = match[2] ?? '';
  const target = host.findPlayer(targetName);
  if (!target || target.ghost) {
    sendSysMsg(p, `${targetName} 没有在线！！！`, COLOR_RED);
    return;
  }
  const tState = getChatState(target);
  if (!tState.hearWhisper || findBlockedName(tState.whisperBlockList, p.name) !== null) {
    sendSysMsg(p, `${target.name} 拒绝私聊！！！`, COLOR_RED);
    return;
  }
  target.send(makeMessage(SM_WHISPER, { recog: p.id, param: COLOR_WHISPER }, encodeString(`${p.name}=> ${msg}`)));
  host.heard?.(p, msg, 'whisper', target);
}

/** ObjBase.pas:8699-8728 + UsrEngn.pas:1508-1528 shout (`!msg`). */
function handleShout(host: ChatHost, p: Player, state: ChatState, msg: string, now: number): void {
  if (host.mapFlags?.(p.envir.name)?.quiz) {
    sendSysMsg(p, '本地图不允许喊话！！！', COLOR_RED);
    return;
  }
  if (p.level < SHOUT_MIN_LEVEL) {
    sendSysMsg(p, `你的等级要在${SHOUT_MIN_LEVEL}级以上才能用此功能！！！`, COLOR_RED);
    return;
  }
  const elapsed = now - state.shoutTick;
  if (elapsed < SHOUT_COOLDOWN_MS) {
    const left = Math.max(1, Math.ceil((SHOUT_COOLDOWN_MS - elapsed) / 1000));
    sendSysMsg(p, `${left}秒后才可以再发文字！！`, COLOR_RED);
    return;
  }
  state.shoutTick = now;
  const shoutMsg = makeMessage(SM_HEAR, { recog: 0, param: COLOR_SHOUT }, encodeString(`(!)${p.name}: ${msg}`));
  for (const o of host.players) {
    if (o.ghost || o.envir !== p.envir) continue;
    if (Math.abs(o.x - p.x) >= SHOUT_RANGE || Math.abs(o.y - p.y) >= SHOUT_RANGE) continue;
    if (!getChatState(o).hearShout) continue;
    o.send(shoutMsg);
  }
  host.heard?.(p, msg, 'shout', null);
}

/** ObjBase.pas:7188-7329, 8601-8740, 20401-20408 ProcessUserLineMsg + ProcessSayMsg. */
export function processSayMsg(host: ChatHost, p: Player, rawText: string, now: number): void {
  const text = truncateSayMsg(rawText, SAY_MAX_BYTES);
  if (text === '') return;

  const state = getChatState(p);
  if (text.startsWith('@')) {
    handleAtCommand(host, p, state, text, now);
    return;
  }

  if (host.mapFlags?.(p.envir.name)?.noChat || now < state.disableSayUntil) {
    sendSysMsg(p, '禁止聊天', COLOR_RED);
    return;
  }

  if (now - state.sayMsgTick < FLOOD_WINDOW_MS) {
    state.sayMsgCount++;
    if (state.sayMsgCount >= FLOOD_MAX_COUNT) {
      state.disableSayUntil = now + FLOOD_MUTE_MS;
      sendSysMsg(p, '1分钟内你将被禁止发言', COLOR_RED);
      return;
    }
  } else {
    state.sayMsgTick = now;
    state.sayMsgCount = 0;
  }

  if (text.startsWith('/')) {
    handleWhisper(host, p, text.slice(1));
    return;
  }
  if (text.startsWith('!!')) {
    host.groupChat?.(p, text.slice(2));
    return;
  }
  if (text.startsWith('!~')) {
    host.guildChat?.(p, text.slice(2));
    return;
  }
  if (text.startsWith('!')) {
    handleShout(host, p, state, text.slice(1), now);
    return;
  }

  host.sendRef(p, makeMessage(SM_HEAR, { recog: p.id, param: COLOR_HEAR }, encodeString(`${p.name}:${text}`)), true);
  host.heard?.(p, text, 'say', null);
}
