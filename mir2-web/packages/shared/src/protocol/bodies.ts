// Typed bodies for the M2 messages (fight, exp, items). Every decoder rejects extra bytes.
// We own both ends, so records are our own binary layouts, not the Delphi packed records
// (TAbility Common/Grobal2.pas:734-753, TMessageBodyWL, TClientItem :541-575).
import { BodyReader, BodyWriter } from './codec';

/** A lo/hi pair (Delphi MakeLong(lo, hi) for AC, MAC, DC, MC, SC). */
export interface Range {
  lo: number;
  hi: number;
}

/** TAbility (Common/Grobal2.pas:734-753): the same fields in the same order. */
export interface Ability {
  level: number;
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  hp: number;
  mp: number;
  maxHp: number;
  maxMp: number;
  exp: number;
  maxExp: number;
  weight: number;
  maxWeight: number;
  wearWeight: number;
  maxWearWeight: number;
  handWeight: number;
  maxHandWeight: number;
}

function writeRange(w: BodyWriter, r: Range): void {
  w.u16(r.lo).u16(r.hi);
}

function readRange(r: BodyReader): Range {
  return { lo: r.u16(), hi: r.u16() };
}

export function encodeAbility(a: Ability): Uint8Array {
  const w = new BodyWriter().u16(a.level);
  for (const r of [a.ac, a.mac, a.dc, a.mc, a.sc]) writeRange(w, r);
  w.u16(a.hp).u16(a.mp).u16(a.maxHp).u16(a.maxMp).u32(a.exp).u32(a.maxExp);
  w.u16(a.weight).u16(a.maxWeight).u16(a.wearWeight).u16(a.maxWearWeight).u16(a.handWeight).u16(a.maxHandWeight);
  return w.finish();
}

export function decodeAbility(b: Uint8Array): Ability {
  const r = new BodyReader(b);
  const a: Ability = {
    level: r.u16(),
    ac: readRange(r),
    mac: readRange(r),
    dc: readRange(r),
    mc: readRange(r),
    sc: readRange(r),
    hp: r.u16(),
    mp: r.u16(),
    maxHp: r.u16(),
    maxMp: r.u16(),
    exp: r.u32(),
    maxExp: r.u32(),
    weight: r.u16(),
    maxWeight: r.u16(),
    wearWeight: r.u16(),
    maxWearWeight: r.u16(),
    handWeight: r.u16(),
    maxHandWeight: r.u16(),
  };
  r.end();
  return a;
}

/** SM_STRUCK body: TMessageBodyWL (ObjBase.pas:5495-5503) lParam1 feature, lParam2 status, lTag1 attacker id, lTag2 1 = magic. */
export interface StruckBody {
  feature: number;
  status: number;
  attackerId: number;
  magic: boolean;
}

export function encodeStruck(s: StruckBody): Uint8Array {
  return new BodyWriter().u32(s.feature).u32(s.status).i32(s.attackerId).u8(s.magic ? 1 : 0).finish();
}

export function decodeStruck(b: Uint8Array): StruckBody {
  const r = new BodyReader(b);
  const s = { feature: r.u32(), status: r.u32(), attackerId: r.i32(), magic: r.u8() !== 0 };
  r.end();
  return s;
}

/**
 * The client's view of one item (mir2-web layout; replaces TClientItem = TStdItem + MakeIndex + Dura + DuraMax,
 * Common/Grobal2.pas:541-575, so the 74/76-byte alignment question does not apply). index = StdItems.Idx.
 * The stat ranges are TStdItem after GetItemAddValue (shared/game/items.ts itemStats).
 */
export interface ClientItem {
  makeIndex: number;
  index: number;
  name: string;
  stdMode: number;
  shape: number;
  weight: number;
  aniCount: number;
  /** ShortInt -128..127. */
  source: number;
  reserved: number;
  looks: number;
  dura: number;
  duraMax: number;
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  need: number;
  needLevel: number;
  price: number;
}

function writeItem(w: BodyWriter, i: ClientItem): void {
  w.u32(i.makeIndex).u16(i.index).str(i.name).u8(i.stdMode).u8(i.shape).u8(i.weight).u8(i.aniCount).u8(i.source & 0xff)
    .u8(i.reserved).u16(i.looks).u16(i.dura).u16(i.duraMax);
  for (const r of [i.ac, i.mac, i.dc, i.mc, i.sc]) writeRange(w, r);
  w.u8(i.need).u32(i.needLevel).u32(i.price);
}

function readItem(r: BodyReader): ClientItem {
  const head = {
    makeIndex: r.u32(),
    index: r.u16(),
    name: r.str(),
    stdMode: r.u8(),
    shape: r.u8(),
    weight: r.u8(),
    aniCount: r.u8(),
    source: (r.u8() << 24) >> 24,
    reserved: r.u8(),
    looks: r.u16(),
    dura: r.u16(),
    duraMax: r.u16(),
  };
  return {
    ...head, ac: readRange(r), mac: readRange(r), dc: readRange(r), mc: readRange(r), sc: readRange(r), need: r.u8(),
    needLevel: r.u32(), price: r.u32(),
  };
}

export function encodeClientItem(i: ClientItem): Uint8Array {
  const w = new BodyWriter();
  writeItem(w, i);
  return w.finish();
}

export function decodeClientItem(b: Uint8Array): ClientItem {
  const r = new BodyReader(b);
  const i = readItem(r);
  r.end();
  return i;
}

/** SM_BAGITEMS body: u8 count, then the items. */
export function encodeItemList(items: readonly ClientItem[]): Uint8Array {
  const w = new BodyWriter().u8(items.length);
  for (const i of items) writeItem(w, i);
  return w.finish();
}

export function decodeItemList(b: Uint8Array): ClientItem[] {
  const r = new BodyReader(b);
  const n = r.u8();
  const items: ClientItem[] = [];
  for (let k = 0; k < n; k++) items.push(readItem(r));
  r.end();
  return items;
}

/**
 * SM_SENDUSERSTATE body (TUserStateInfo, Common/Grobal2.pas): the other player's feature, name, name colour (palette
 * index), guild and rank name, and worn items. mir2-web layout: u32 feature, str name, u8 colour, str guild, str rank,
 * then the SM_SENDUSEITEMS list.
 */
export interface UserStateBody {
  feature: number;
  name: string;
  nameColor: number;
  guildName: string;
  rankName: string;
  useItems: UseItem[];
}

export function encodeUserState(s: UserStateBody): Uint8Array {
  const w = new BodyWriter().u32(s.feature).str(s.name).u8(s.nameColor).str(s.guildName).str(s.rankName).u8(s.useItems.length);
  for (const u of s.useItems) {
    w.u8(u.slot);
    writeItem(w, u.item);
  }
  return w.finish();
}

export function decodeUserState(b: Uint8Array): UserStateBody {
  const r = new BodyReader(b);
  const head = { feature: r.u32(), name: r.str(), nameColor: r.u8(), guildName: r.str(), rankName: r.str() };
  const n = r.u8();
  const useItems: UseItem[] = [];
  for (let k = 0; k < n; k++) useItems.push({ slot: r.u8(), item: readItem(r) });
  r.end();
  return { ...head, useItems };
}

/** One worn item: the slot (U_DRESS .. U_CHARM) and the item. */
export interface UseItem {
  slot: number;
  item: ClientItem;
}

/** SM_SENDUSEITEMS body (ObjBase.pas:16915-16965 sends "<slot>/<item>/" pairs): u8 count, then u8 slot + item. */
export function encodeUseItems(list: readonly UseItem[]): Uint8Array {
  const w = new BodyWriter().u8(list.length);
  for (const u of list) {
    w.u8(u.slot);
    writeItem(w, u.item);
  }
  return w.finish();
}

export function decodeUseItems(b: Uint8Array): UseItem[] {
  const r = new BodyReader(b);
  const n = r.u8();
  const list: UseItem[] = [];
  for (let k = 0; k < n; k++) list.push({ slot: r.u8(), item: readItem(r) });
  r.end();
  return list;
}

/** The skill row the client needs (TClientMagic.Def, Common/Grobal2.pas:633-657). */
export interface ClientMagicDef {
  id: number;
  name: string;
  effectType: number;
  effect: number;
  spell: number;
  power: number;
  maxPower: number;
  defSpell: number;
  defPower: number;
  defMaxPower: number;
  job: number;
  needLevel: readonly [number, number, number];
  maxTrain: readonly [number, number, number];
  delay: number;
}

/** TClientMagic (Common/Grobal2.pas:652-657): the hotkey char code (0 = none), level, training points and the row. */
export interface ClientMagic {
  key: number;
  level: number;
  curTrain: number;
  def: ClientMagicDef;
}

function writeMagic(w: BodyWriter, m: ClientMagic): void {
  const d = m.def;
  w.u8(m.key).u8(m.level).u32(m.curTrain).u16(d.id).str(d.name).u8(d.effectType).u8(d.effect).u16(d.spell).u16(d.power)
    .u16(d.maxPower).u8(d.defSpell).u8(d.defPower).u8(d.defMaxPower).u8(d.job);
  for (const n of d.needLevel) w.u16(n);
  for (const n of d.maxTrain) w.u32(n);
  w.u32(d.delay);
}

function readMagic(r: BodyReader): ClientMagic {
  const key = r.u8();
  const level = r.u8();
  const curTrain = r.u32();
  const head = {
    id: r.u16(), name: r.str(), effectType: r.u8(), effect: r.u8(), spell: r.u16(), power: r.u16(), maxPower: r.u16(),
    defSpell: r.u8(), defPower: r.u8(), defMaxPower: r.u8(), job: r.u8(),
  };
  const needLevel = [r.u16(), r.u16(), r.u16()] as const;
  const maxTrain = [r.u32(), r.u32(), r.u32()] as const;
  return { key, level, curTrain, def: { ...head, needLevel, maxTrain, delay: r.u32() } };
}

/** SM_ADDMAGIC body (ObjBase.pas:23496-23505): one skill. */
export function encodeClientMagic(m: ClientMagic): Uint8Array {
  const w = new BodyWriter();
  writeMagic(w, m);
  return w.finish();
}

export function decodeClientMagic(b: Uint8Array): ClientMagic {
  const r = new BodyReader(b);
  const m = readMagic(r);
  r.end();
  return m;
}

/** SM_SENDMYMAGIC body (ObjBase.pas:16963-16982): u8 count, then the skills. */
export function encodeMagicList(list: readonly ClientMagic[]): Uint8Array {
  const w = new BodyWriter().u8(list.length);
  for (const m of list) writeMagic(w, m);
  return w.finish();
}

export function decodeMagicList(b: Uint8Array): ClientMagic[] {
  const r = new BodyReader(b);
  const n = r.u8();
  const list: ClientMagic[] = [];
  for (let k = 0; k < n; k++) list.push(readMagic(r));
  r.end();
  return list;
}

/** SM_SPELL body (ObjBase.pas:5346-5353 sends IntToStr(magic id)): u16 magic id. */
export function encodeSpell(magicId: number): Uint8Array {
  return new BodyWriter().u16(magicId).finish();
}

export function decodeSpell(b: Uint8Array): number {
  const r = new BodyReader(b);
  const id = r.u16();
  r.end();
  return id;
}

/** SM_MAGICFIRE body (ObjBase.pas:5814-5822 EncodeBuffer(Integer)): the target object id, 0 = none. */
/**
 * SM_MAGICFIRE body: the target id. Not Delphi: an optional byte after it, `radius` (1..255; 0 or absent = the spell's
 * own size), for a spell whose area a player wizard has made larger (server game/spells/wizard.ts): the client draws the
 * area spell's art that much larger (client effects/magicEff.ts areaScale).
 */
export function encodeMagicFire(targetId: number, radius = 0): Uint8Array {
  const w = new BodyWriter().i32(targetId);
  return (radius > 0 ? w.u8(Math.min(255, radius)) : w).finish();
}

export function decodeMagicFireEx(b: Uint8Array): { targetId: number; radius: number } {
  const r = new BodyReader(b);
  const targetId = r.i32();
  const radius = b.length > 4 ? r.u8() : 0;
  r.end();
  return { targetId, radius };
}

export function decodeMagicFire(b: Uint8Array): number {
  return decodeMagicFireEx(b).targetId;
}

/**
 * One goods row in SM_SENDGOODSLIST (ClMain.pas:6158-6190 TClientGoods, ObjNpc.pas:1421-1456 BuyItem).
 * subMenu = 0 for stack-like goods (StdMode <= 4, 31, 42), 1 for detail-listed equipment.
 * Note: SM_SENDDETAILGOODSLIST and SM_SAVEITEMLIST use encodeItemList / decodeItemList (for SM_SENDDETAILGOODSLIST,
 * duraMax carries the unit price and the header Tag carries topLine; ClMain.pas:6297-6330, 6256-6295).
 */
export interface GoodsEntry {
  name: string;
  subMenu: number;
  price: number;
  stock: number;
}

export function encodeGoodsList(list: readonly GoodsEntry[]): Uint8Array {
  const w = new BodyWriter().u16(list.length);
  for (const g of list) w.str(g.name).u8(g.subMenu).u32(g.price).u32(g.stock);
  return w.finish();
}

export function decodeGoodsList(b: Uint8Array): GoodsEntry[] {
  const r = new BodyReader(b);
  const n = r.u16();
  const list: GoodsEntry[] = [];
  for (let i = 0; i < n; i++) {
    list.push({ name: r.str(), subMenu: r.u8(), price: r.u32(), stock: r.u32() });
  }
  r.end();
  return list;
}

/** SM_FLYAXE / SM_LIGHTING body: target cell, target actor id, and magic number (ClMain.pas:4702-4735). */
export interface FlyAxeBody {
  targetX: number;
  targetY: number;
  targetId: number;
  magicNum: number;
}

export function encodeFlyAxe(f: FlyAxeBody): Uint8Array {
  return new BodyWriter().u16(f.targetX).u16(f.targetY).i32(f.targetId).u16(f.magicNum).finish();
}

export function decodeFlyAxe(b: Uint8Array): FlyAxeBody {
  const r = new BodyReader(b);
  const f = { targetX: r.u16(), targetY: r.u16(), targetId: r.i32(), magicNum: r.u16() };
  r.end();
  return f;
}

/** SM_OPENGUILDDLG body: guild overview (ObjBase.pas:18018-18047). */
export interface GuildHomeBody {
  guildName: string;
  isMaster: boolean;
  notices: string[];
  warGuilds: string[];
  allyGuilds: string[];
}

export function encodeGuildHome(g: GuildHomeBody): Uint8Array {
  const w = new BodyWriter().str(g.guildName).u8(g.isMaster ? 1 : 0);
  for (const list of [g.notices, g.warGuilds, g.allyGuilds]) {
    w.u16(list.length);
    for (const s of list) w.str(s);
  }
  return w.finish();
}

export function decodeGuildHome(b: Uint8Array): GuildHomeBody {
  const r = new BodyReader(b);
  const guildName = r.str();
  const isMaster = r.u8() !== 0;
  const readList = (): string[] => {
    const n = r.u16();
    const out: string[] = [];
    for (let i = 0; i < n; i++) out.push(r.str());
    return out;
  };
  const notices = readList();
  const warGuilds = readList();
  const allyGuilds = readList();
  r.end();
  return { guildName, isMaster, notices, warGuilds, allyGuilds };
}

/** One rank group in SM_SENDGUILDMEMBERLIST (ObjBase.pas:18058-18073). */
export interface GuildRankEntry {
  rankNo: number;
  rankName: string;
  members: string[];
}

export function encodeGuildMemberList(ranks: readonly GuildRankEntry[]): Uint8Array {
  const w = new BodyWriter().u16(ranks.length);
  for (const rank of ranks) {
    w.u16(rank.rankNo).str(rank.rankName).u16(rank.members.length);
    for (const m of rank.members) w.str(m);
  }
  return w.finish();
}

export function decodeGuildMemberList(b: Uint8Array): GuildRankEntry[] {
  const r = new BodyReader(b);
  const count = r.u16();
  const ranks: GuildRankEntry[] = [];
  for (let i = 0; i < count; i++) {
    const rankNo = r.u16();
    const rankName = r.str();
    const mCount = r.u16();
    const members: string[] = [];
    for (let j = 0; j < mCount; j++) members.push(r.str());
    ranks.push({ rankNo, rankName, members });
  }
  r.end();
  return ranks;
}
