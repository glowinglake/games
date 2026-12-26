// Typed bodies for the M1 messages (table in the M1 plan, Task 5). Every decoder rejects extra bytes.
import { hiWord, loWord, makeLong, makeWord } from '../util/delphi';
import { BodyReader, BodyWriter, makeMessage, type GameMessage } from './codec';

export interface Credentials {
  account: string;
  password: string;
}

export function encodeCredentials(c: Credentials): Uint8Array {
  return new BodyWriter().str(c.account).str(c.password).finish();
}

export function decodeCredentials(b: Uint8Array): Credentials {
  const r = new BodyReader(b);
  const c = { account: r.str(), password: r.str() };
  r.end();
  return c;
}

/** One SM_QUERYCHR entry (UsrSoc.pas:644-661: [*]name/job/hair/level/sex, '*' = last selected). */
export interface CharSummary {
  name: string;
  job: number;
  hair: number;
  level: number;
  sex: number;
  selected: boolean;
}

export function encodeCharList(list: readonly CharSummary[]): Uint8Array {
  const w = new BodyWriter().u8(list.length);
  for (const c of list) w.str(c.name).u8(c.job).u8(c.hair).u16(c.level).u8(c.sex).u8(c.selected ? 1 : 0);
  return w.finish();
}

export function decodeCharList(b: Uint8Array): CharSummary[] {
  const r = new BodyReader(b);
  const n = r.u8();
  const list: CharSummary[] = [];
  for (let i = 0; i < n; i++) {
    list.push({ name: r.str(), job: r.u8(), hair: r.u8(), level: r.u16(), sex: r.u8(), selected: r.u8() !== 0 });
  }
  r.end();
  return list;
}

/** CM_NEWCHR (ClMain.pas:3440-3446: account/name/hair/job/sex; the account comes from the session here). */
export interface NewCharRequest {
  name: string;
  hair: number;
  job: number;
  sex: number;
}

export function encodeNewChar(n: NewCharRequest): Uint8Array {
  return new BodyWriter().str(n.name).u8(n.hair).u8(n.job).u8(n.sex).finish();
}

export function decodeNewChar(b: Uint8Array): NewCharRequest {
  const r = new BodyReader(b);
  const n = { name: r.str(), hair: r.u8(), job: r.u8(), sex: r.u8() };
  r.end();
  return n;
}

/** Single-string bodies: CM_DELCHR, CM_SELCHR, SM_NEWMAP, SM_USERNAME, SM_PASSOK_SELECTSERVER. */
export function encodeString(s: string): Uint8Array {
  return new BodyWriter().str(s).finish();
}

export function decodeString(b: Uint8Array): string {
  const r = new BodyReader(b);
  const s = r.str();
  r.end();
  return s;
}

/** For messages without a body. */
export function decodeEmpty(b: Uint8Array): void {
  new BodyReader(b).end();
}

/** TCharDesc (Common/Grobal2.pas:719-722). */
export interface CharDesc {
  feature: number;
  status: number;
}

export function encodeCharDesc(d: CharDesc): Uint8Array {
  return new BodyWriter().u32(d.feature).u32(d.status).finish();
}

export function decodeCharDesc(b: Uint8Array): CharDesc {
  const r = new BodyReader(b);
  const d = { feature: r.u32(), status: r.u32() };
  r.end();
  return d;
}

/** SM_LOGON body (ObjBase.pas:16780-16800 SendLogon, TMessageBodyWL). */
export interface LogonBody extends CharDesc {
  featureEx: number;
}

export function encodeLogon(l: LogonBody): Uint8Array {
  return new BodyWriter().u32(l.feature).u32(l.status).u16(l.featureEx).finish();
}

export function decodeLogon(b: Uint8Array): LogonBody {
  const r = new BodyReader(b);
  const l = { feature: r.u32(), status: r.u32(), featureEx: r.u16() };
  r.end();
  return l;
}

/** Single-character status shown next to a bot's level and job over its HP bar (index 0 = none). */
export const BOT_STATE_CHARS = ['', '刷', '行', '呆', '买', '城', '会', '战'] as const;

/** SM_TURN body: TCharDesc + optional name and colour (ObjBase.pas:5430-5463). Empty name = no name. */
export interface TurnBody extends CharDesc {
  name: string;
  nameColor: number;
  /** Not Delphi: the actor moves at the Delphi rate though players are faster (MIR2_PLAYER_SPEED): an AI bot. */
  slow?: boolean;
  /** Not Delphi: a bot's level and job (0 warrior, 1 wizard, 2 taoist), shown over its HP bar; 0 for others. */
  level?: number;
  job?: number;
  /** Not Delphi: a bot's concise status code (index into BOT_STATE_CHARS); 0 for players/none. */
  botState?: number;
}

export function encodeTurn(t: TurnBody): Uint8Array {
  return new BodyWriter()
    .u32(t.feature)
    .u32(t.status)
    .str(t.name)
    .u8(t.nameColor)
    .u8(t.slow ? 1 : 0)
    .u16(t.level ?? 0)
    .u8(t.job ?? 0)
    .u8(t.botState ?? 0)
    .finish();
}

export function decodeTurn(b: Uint8Array): TurnBody {
  const r = new BodyReader(b);
  const t = {
    feature: r.u32(),
    status: r.u32(),
    name: r.str(),
    nameColor: r.u8(),
    slow: r.u8() === 1,
    level: r.u16(),
    job: r.u8(),
    botState: r.u8(),
  };
  r.end();
  return t;
}

/** ClMain.pas:3575-3583 SendActMsg: MakeDefaultMsg(ident, MakeLong(x, y), 0, dir, 0). */
export function actionMessage(ident: number, x: number, y: number, dir: number): GameMessage {
  return makeMessage(ident, { recog: makeLong(x, y), tag: dir });
}

/** UsrEngn.pas:1745-1775: x = LoWord(Recog), y = HiWord(Recog), dir = Tag. */
export function readAction(m: GameMessage): { x: number; y: number; dir: number } {
  return { x: loWord(m.recog), y: hiWord(m.recog), dir: m.tag };
}

/** Header of SM_TURN/WALK/RUN/LOGON: Recog id, Param x, Tag y, Series MakeWord(dir, light). */
export function actorHeader(id: number, x: number, y: number, dir: number, light = 0): { recog: number; param: number; tag: number; series: number } {
  return { recog: id, param: x, tag: y, series: makeWord(dir, light) };
}
