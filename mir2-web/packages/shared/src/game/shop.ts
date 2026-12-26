// Pure M5 formulas and helpers: shop pricing, repair cost/dura loss, storage capacity, group XP split,
// chat length truncation and NPC dialog markup (M2Server/ObjNpc.pas, ObjBase.pas, MirClient/FState.pas).
import { bankersRound } from '../util/delphi';
import type { GoodsEntry } from '../protocol/bodies';
import type { StdItem } from './items';

/** ObjBase.pas:24714 hard-coded storage capacity. */
export const MAX_STORAGE_ITEMS = 39;
/** ObjBase.pas:9846, 16060, 16160: player must be within 15 cells of the NPC on both axes. */
export const NPC_CLICK_RANGE = 15;
/** GeeM2 !setup.txt:809-810 and M2Share.pas defaults. */
export const SUPER_REPAIR_PRICE_RATE = 3;
export const REPAIR_DEC_DURA = 30;

/** M2Share.pas:1770 GeeM2 nSayMsgMaxLen. */
export const SAY_MAX_BYTES = 80;
/** ObjBase.pas:8686 nCanShoutMsgLevel (7 -> level >= 8). */
export const SHOUT_MIN_LEVEL = 8;
export const SHOUT_COOLDOWN_MS = 10_000;
/** UsrEngn.pas:1515 CryCry wide = 50 (|dx| < 50 && |dy| < 50 on same map). */
export const SHOUT_RANGE = 50;
/** ObjBase.pas:8612-8635 anti-flood window, count threshold and mute duration. */
export const FLOOD_WINDOW_MS = 3_000;
export const FLOOD_MAX_COUNT = 2;
export const FLOOD_MUTE_MS = 60_000;

/** Common/Grobal2.pas:1049 GROUPMAX = 11 (GroupMembersMax = 10 -> 11 total including owner). */
export const GROUP_MAX = 11;
export const GROUP_EXP_RANGE = 12;
/** ObjBase.pas:15572-15583 GroupExp bonus table indexed by qualified member count 0..11. */
export const GROUP_EXP_BONUS: readonly number[] = [1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.1, 2.2];

/** ObjNpc.pas:1448-1451 BuyItem: StdMode <= 4, 31 or 42 are sold directly without sub-menu detail inspection. */
export function isStackGoodsMode(stdMode: number): boolean {
  return stdMode <= 4 || stdMode === 31 || stdMode === 42;
}

/** ObjNpc.pas:821 CheckItemPrice: first refill adds StdItem.Price * 1.1 rounded to the shop price list. */
export function refillBasePrice(stdPrice: number): number {
  return bankersRound(stdPrice * 1.1);
}

/** ObjNpc.pas:1385-1416 GetUserPrice: apply %rate (non-castle). Returns -1 if basePrice < 0. */
export function userPrice(basePrice: number, priceRate: number): number {
  if (basePrice < 0) return -1;
  return bankersRound((basePrice / 100) * priceRate);
}

/**
 * ObjNpc.pas:1100-1155 GetUserItemPrice: scale basePrice by instance DuraMax and remaining Dura.
 * Returns -1 when basePrice <= 0 (item not bought/sold by this merchant).
 */
export function userItemPrice(
  dura: number,
  duraMax: number,
  std: Pick<StdItem, 'stdMode' | 'duraMax'>,
  basePrice: number,
): number {
  if (basePrice <= 0) return -1;
  if (std.stdMode <= 4 || std.duraMax <= 0 || duraMax <= 0) return basePrice;
  if (std.stdMode === 40) {
    // Meat (StdMode 40): priced against instance DuraMax; quality is its Dura.
    const loss = (basePrice / 2 / duraMax) * (duraMax - dura);
    return Math.max(2, bankersRound(basePrice - loss));
  }
  const scaled = bankersRound((basePrice / std.duraMax) * duraMax);
  const wear = (scaled / 2 / duraMax) * (duraMax - dura);
  return Math.max(2, bankersRound(scaled - wear));
}

/**
 * ObjNpc.pas:2112-2230 GetSellItemPrice / sub_4A1C84: half of userItemPrice, 0 for low-dura powders/candles.
 */
export function sellItemPrice(itemPrice: number, stdMode: number, dura: number): number {
  if (itemPrice <= 0) return 0;
  if ((stdMode === 25 || stdMode === 30) && dura < 4000) return 0;
  return bankersRound(itemPrice / 2);
}

/**
 * ObjNpc.pas:2392-2420 ClientQueryRepairCost: -1 if not repairable.
 * Keeps Delphi's integer `div 3` before multiplying by `nSuperRepairPriceRate` at the end.
 */
export function queryRepairCost(uPrice: number, stdMode: number, dura: number, duraMax: number, special: boolean): number {
  if (uPrice <= 0 || stdMode === 43 || duraMax <= dura || duraMax <= 0) return -1;
  const cost = bankersRound((Math.floor(uPrice / 3) / duraMax) * (duraMax - dura));
  return special ? cost * SUPER_REPAIR_PRICE_RATE : cost;
}

/**
 * ObjNpc.pas:2445-2461 ClientRepairItem: multiplies uPrice * 3 before `div 3`, removing rounding truncation in s_repair.
 */
export function execRepairCost(uPrice: number, stdMode: number, dura: number, duraMax: number, special: boolean): number {
  if (uPrice <= 0 || stdMode === 43 || duraMax <= dura || duraMax <= 0) return -1;
  const effective = special ? uPrice * SUPER_REPAIR_PRICE_RATE : uPrice;
  return bankersRound((Math.floor(effective / 3) / duraMax) * (duraMax - dura));
}

/** ObjNpc.pas:2465-2478 ClientRepairItem: normal repair reduces DuraMax by wear div 30; special repair keeps DuraMax. */
export function repairedDuraMax(dura: number, duraMax: number, special: boolean): number {
  if (special) return duraMax;
  return Math.max(0, duraMax - Math.floor((duraMax - dura) / REPAIR_DEC_DURA));
}

/**
 * ObjBase.pas:15557-15597 TPlayObject.GainExp: returns exp granted to each qualified member in `memberLevels` order.
 */
export function splitGroupExp(baseExp: number, memberLevels: readonly number[], fixExp = false): number[] {
  const count = memberLevels.length;
  if (count === 0) return [];
  if (count === 1) return [baseExp];
  const mult = GROUP_EXP_BONUS[Math.min(count, GROUP_EXP_BONUS.length - 1)];
  const total = bankersRound(baseExp * mult);
  const sumLv = memberLevels.reduce((acc, lv) => acc + lv, 0);
  return memberLevels.map((lv) => {
    if (fixExp) return bankersRound(total / count);
    return sumLv > 0 ? bankersRound((total / sumLv) * lv) : 0;
  });
}

/** Approximates GBK encoded byte length (ASCII = 1 byte, non-ASCII = 2 bytes; m5-delphi-facts.md Q13). */
export function gbkByteLength(text: string): number {
  let bytes = 0;
  for (const ch of text) {
    bytes += ch.charCodeAt(0) <= 0x7f ? 1 : 2;
  }
  return bytes;
}

/** M2Share.pas:1770 nSayMsgMaxLen (80 GBK bytes): truncates cleanly on code point boundaries. */
export function truncateSayMsg(text: string, maxBytes = SAY_MAX_BYTES): string {
  let bytes = 0;
  let out = '';
  for (const ch of text) {
    const w = ch.charCodeAt(0) <= 0x7f ? 1 : 2;
    if (bytes + w > maxBytes) break;
    bytes += w;
    out += ch;
  }
  return out;
}

export interface DialogSegment {
  text: string;
  /** Non-null when this segment is a clickable `<caption/@cmd>` (or `<caption>` with cmd = '') link. */
  cmd: string | null;
}

/**
 * MirClient/FState.pas:5014-5065 DMerchantDlg markup parser:
 * - `\` splits lines
 * - `<C>` and `</C>` centering tags are stripped
 * - `<caption/@label>` (and `<caption>`) produce clickable link segments (`cmd !== null`).
 */
export function parseDialogLines(raw: string): DialogSegment[][] {
  if (raw === '') return [];
  return raw.split('\\').map((line) => {
    const segments: DialogSegment[] = [];
    let rest = line;
    while (rest.length > 0) {
      const open = rest.indexOf('<');
      const close = open >= 0 ? rest.indexOf('>', open + 1) : -1;
      if (open < 0 || close < 0) {
        segments.push({ text: rest, cmd: null });
        break;
      }
      if (open > 0) {
        segments.push({ text: rest.slice(0, open), cmd: null });
      }
      const inside = rest.slice(open + 1, close);
      rest = rest.slice(close + 1);
      const upper = inside.toUpperCase();
      if (upper === 'C' || upper === '/C' || inside === '') continue;
      const slash = inside.indexOf('/');
      if (slash >= 0) {
        const caption = inside.slice(0, slash);
        const cmd = inside.slice(slash + 1);
        if (caption !== '') segments.push({ text: caption, cmd });
      } else {
        segments.push({ text: inside, cmd: '' });
      }
    }
    return segments;
  });
}

/**
 * ClMain.pas:6191-6223 ClientGetSendMakeDrugList: the 炼药 list `name/subMenu/price/stock/...` (SM_SENDUSERMAKEDRUGITEMLIST).
 * Stops at the first entry with an empty name, price or stock, as Delphi does.
 */
export function parseMakeDrugList(body: string): GoodsEntry[] {
  const parts = body.split('/');
  const out: GoodsEntry[] = [];
  for (let i = 0; i + 3 < parts.length; i += 4) {
    const [name, sub, price, stock] = parts.slice(i, i + 4);
    if (name === '' || price === '' || stock === '') break;
    out.push({ name, subMenu: Number.parseInt(sub, 10) || 0, price: Number.parseInt(price, 10) || 0, stock: Number.parseInt(stock, 10) || 0 });
  }
  return out;
}
