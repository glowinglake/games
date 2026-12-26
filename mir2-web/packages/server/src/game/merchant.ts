// Merchant NPC: stock refill, pricing, buy/sell, normal & special repair, and warehouse storage.
// Ported from M2Server/ObjNpc.pas (TMerchant 798-2494) and M2Server/ObjBase.pas (ClientStorageItem 24684-24842).
import { MAX_BAG_ITEMS, type StdItem } from '@mir2/shared/game/items';
import type { ParsedScript } from '@mir2/shared/game/npcScript';
import {
  execRepairCost, isStackGoodsMode, MAX_STORAGE_ITEMS, NPC_CLICK_RANGE, queryRepairCost, refillBasePrice,
  repairedDuraMax, sellItemPrice, userItemPrice, userPrice,
} from '@mir2/shared/game/shop';
import type { UserItem } from '@mir2/shared/game/spawns';
import { encodeGoodsList, encodeItemList, type ClientItem, type GoodsEntry } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_BUYITEM_FAIL, SM_BUYITEM_SUCCESS, SM_DELITEMS, SM_MAKEDRUG_FAIL, SM_MAKEDRUG_SUCCESS, SM_MERCHANTDLGCLOSE, SM_MERCHANTSAY, SM_SAVEITEMLIST, SM_SENDBUYPRICE,
  SM_SENDDETAILGOODSLIST, SM_SENDGOODSLIST, SM_SENDREPAIRCOST, SM_SENDUSERMAKEDRUGITEMLIST, SM_SENDUSERREPAIR, SM_SENDUSERSELL,
  SM_SENDUSERSTORAGEITEM, SM_STORAGE_FAIL, SM_STORAGE_FULL, SM_STORAGE_OK, SM_TAKEBACKSTORAGEITEM_FAIL,
  SM_TAKEBACKSTORAGEITEM_FULLBAG, SM_TAKEBACKSTORAGEITEM_OK, SM_USERREPAIRITEM_FAIL, SM_USERREPAIRITEM_OK,
  SM_USERSELLITEM_FAIL, SM_USERSELLITEM_OK,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { HUMAN_MAX_GOLD, toClientItem } from './drops';
import type { Envir } from './envir';
import { addItemMessage, weightChanged } from './equipment';
import { ensureNpcSession, Npc } from './npc';
import type { Player } from './player';
import { gotoLabel, sayLinkNotOpen, type ScriptHost } from './scriptRunner';
import { getBackUpgradedWeapon, upgradeWeapon, type UpgradeHost } from './upgradeWeapon';

/** TMerchant.Run refills at 30_000 ms cadence (ObjNpc.pas:1619). */
export const REFILL_CHECK_MS = 30_000;
/** Max detail entries returned in SM_SENDDETAILGOODSLIST (ObjNpc.pas:2071, 2103). */
export const MAX_DETAIL_GOODS = 10;
/** Stack cap for items not listed in [goods] vs listed [goods] (ObjNpc.pas:954-974). */
export const MAX_UNLISTED_STOCK = 1000;
export const MAX_LISTED_STOCK = 5000;

export const BUY_FAIL_NOT_FOUND = 1;
export const BUY_FAIL_BAG_OR_WEIGHT = 2;
export const BUY_FAIL_GOLD = 3;

/** g_Config.nMakeDurgPrice (M2Share.pas:1762): gold per 炼药. */
export const MAKE_DRUG_PRICE = 100;
/** SM_MAKEDRUG_FAIL recog (ObjNpc.pas:2276-2390): 1 not sold here, 2 bag full, 3 gold, 4 materials. */
export const MAKE_DRUG_FAIL_NOT_FOUND = 1;
export const MAKE_DRUG_FAIL_BAG = 2;
export const MAKE_DRUG_FAIL_GOLD = 3;
export const MAKE_DRUG_FAIL_MATERIALS = 4;

export interface MerchantHost extends ScriptHost {
  getStorage(p: Player): UserItem[];
  /** 武器修炼 (upgradeWeapon.ts); without it `@upgradenow` / `@getbackupgnow` are dead links. */
  upgrade?: UpgradeHost;
  priceFor?(npc: Merchant, p: Player, rawPrice: number): number;
  onCastleIncome?(npc: Merchant, amount: number): void;
  /** Not Delphi: the market 寄售 links `@mk_*` of a warehouse keeper (world.ts marketSelect). True when handled. */
  marketSelect?(npc: Merchant, p: Player, label: string): boolean;
}

function findStdItemByName(ctx: GameContext, name: string): StdItem | undefined {
  const exact = ctx.data.stdItems.get(name);
  if (exact) return exact;
  const lower = name.toLowerCase();
  for (const std of ctx.data.stdItems.values()) {
    if (std.name.toLowerCase() === lower) return std;
  }
  return undefined;
}

export function canInteract(p: Player, npc: Npc): boolean {
  return !p.death && !p.ghost && p.envir === npc.envir
    && Math.abs(p.x - npc.x) <= NPC_CLICK_RANGE && Math.abs(p.y - npc.y) <= NPC_CLICK_RANGE;
}

function findGoodsStack(
  ctx: GameContext,
  stacks: Map<string, UserItem[]>,
  itemName: string,
): { key: string; stack: UserItem[]; std: StdItem } | null {
  const wanted = itemName.toLowerCase();
  for (const [key, stack] of stacks) {
    if (stack.length === 0) continue;
    const std = ctx.data.stdByIndex.get(stack[0].index);
    if (!std) continue;
    if (std.name.toLowerCase() === wanted || key.toLowerCase() === wanted) {
      return { key, stack, std };
    }
  }
  return null;
}

export class Merchant extends Npc {
  /** Base item price indexed by StdItem.index (ObjNpc.pas:798 CheckItemPrice / AddItemPrice). */
  readonly priceList = new Map<number, number>();
  /** Current stock grouped by canonical item name (ObjNpc.pas m_GoodsList). */
  readonly goodsStacks = new Map<string, UserItem[]>();
  /** Timestamp of the last refill per [goods] entry (ObjNpc.pas Goods.dwRefillTick). */
  readonly refillTimers: number[];
  lastRefillAt = 0;
  /** `${script}-${map}` of Merchant.txt (the 武器修炼 store key, Delphi SaveUpgradingList). */
  scriptKey = '';

  constructor(
    id: number,
    npcName: string,
    envir: Envir<Creature>,
    x: number,
    y: number,
    dir: number,
    appr: number,
    script: ParsedScript,
    now = 0,
    readonly isCastle = false,
  ) {
    super(id, npcName, envir, x, y, dir, appr, script, true, now);
    this.refillTimers = new Array<number>(script.goods.length).fill(now);
  }

  /** ObjNpc.pas:798-823 CheckItemPrice: seed StdItem.Price * 1.1 once if absent from priceList. */
  checkItemPrice(std: StdItem): void {
    if (this.priceList.has(std.index)) return;
    this.priceList.set(std.index, refillBasePrice(std.price));
  }

  /** ObjNpc.pas:999-1024 GetItemPrice: priceList entry or StdItem.Price if StdMode in `+` itemTypes. */
  getBaseItemPrice(std: StdItem): number {
    const listed = this.priceList.get(std.index);
    if (listed !== undefined) return listed;
    return this.script.itemTypes.includes(std.stdMode) ? std.price : -1;
  }

  /** ObjNpc.pas:1838-1919 GetUserItemPrice: scale base price by dura/duraMax (or -1 if unaccepted). */
  getUserItemPrice(std: StdItem, ui: UserItem): number {
    return userItemPrice(ui.dura, ui.duraMax, std, this.getBaseItemPrice(std));
  }

  /** ObjNpc.pas:1385-1416 GetUserPrice: apply merchant %priceRate. */
  getUserPrice(basePrice: number): number {
    return userPrice(basePrice, this.script.priceRate);
  }

  /** ObjNpc.pas:850-983 RefillGoods: check every 30s (or `initial = true`) and restock expired [goods] entries. */
  refillGoods(ctx: GameContext, now: number, initial = false): void {
    if (!initial && now - this.lastRefillAt < REFILL_CHECK_MS) return;
    this.lastRefillAt = now;

    const listedIndices = new Set<number>();
    for (let i = 0; i < this.script.goods.length; i++) {
      const spec = this.script.goods[i];
      const std = findStdItemByName(ctx, spec.itemName);
      if (std) listedIndices.add(std.index);

      const intervalMs = spec.refillMinutes * 60_000;
      if (!initial && now - this.refillTimers[i] < intervalMs) continue;
      this.refillTimers[i] = now;
      if (!std) continue;

      let stack = this.goodsStacks.get(std.name);
      if (!stack) {
        stack = [];
        this.goodsStacks.set(std.name, stack);
      }

      if (spec.count > stack.length) {
        this.checkItemPrice(std);
        const addCount = spec.count - stack.length;
        for (let k = 0; k < addCount; k++) {
          stack.unshift({ makeIndex: ctx.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax });
        }
      } else if (spec.count < stack.length) {
        stack.length = spec.count;
        if (stack.length === 0) this.goodsStacks.delete(std.name);
      }
    }

    // ObjNpc.pas:950-976: cap oversupplied stacks at 1000 (unlisted) or 5000 (listed in [goods]).
    for (const [key, stack] of this.goodsStacks) {
      if (stack.length <= MAX_UNLISTED_STOCK) continue;
      const stdIdx = stack[0].index;
      const cap = listedIndices.has(stdIdx) ? MAX_LISTED_STOCK : MAX_UNLISTED_STOCK;
      if (stack.length > cap) stack.length = cap;
      if (stack.length === 0) this.goodsStacks.delete(key);
    }
  }

  /** ObjNpc.pas:2233-2274 AddItemToGoodsList: restock a fresh full-dura instance on player sale. */
  addRestockedItem(ctx: GameContext, std: StdItem): void {
    let stack = this.goodsStacks.get(std.name);
    if (!stack) {
      stack = [];
      this.goodsStacks.set(std.name, stack);
    }
    stack.push({ makeIndex: ctx.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax });
  }
}

function sendGoodsList(ctx: GameContext, npc: Merchant, p: Player, host?: MerchantHost): void {
  const entries: GoodsEntry[] = [];
  for (const stack of npc.goodsStacks.values()) {
    if (stack.length === 0) continue;
    const std = ctx.data.stdByIndex.get(stack[0].index);
    if (!std) continue;
    const rawPrice = npc.getUserPrice(npc.getBaseItemPrice(std));
    const price = host?.priceFor ? host.priceFor(npc, p, rawPrice) : rawPrice;
    entries.push({
      name: std.name,
      subMenu: isStackGoodsMode(std.stdMode) ? 0 : 1,
      price: Math.max(0, price),
      stock: stack.length,
    });
  }
  p.send(makeMessage(SM_SENDGOODSLIST, { recog: npc.id, param: entries.length }, encodeGoodsList(entries)));
}

/**
 * ObjNpc.pas:1419-1607 TMerchant.UserSelect + 8639-8668 TNormNpc.UserSelect:
 * handles built-in shop actions (`@buy`, `@sell`, `@repair`, `@s_repair`, `@storage`, `@getback`, `@exit`, `@back`),
 * evaluates matching script labels, and recovers cleanly if user clicks a dead link (e.g. `@trading`).
 */
export function merchantUserSelect(
  ctx: GameContext,
  host: MerchantHost,
  npc: Merchant,
  p: Player,
  rawData: string,
  now: number,
): boolean {
  if (!canInteract(p, npc)) return false;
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
  if (!canJump) return jumped;

  // A shop label whose permission the script header does not give is a dead link too (Delphi: nothing happens).
  const shopPerm: Partial<Record<string, boolean>> = {
    '@buy': npc.script.perms.buy, '@sell': npc.script.perms.sell, '@repair': npc.script.perms.repair,
    '@s_repair': npc.script.perms.sRepair, '@storage': npc.script.perms.storage, '@getback': npc.script.perms.getback,
    '@makedrug': npc.script.perms.makeDrug,
    '@upgradenow': npc.script.perms.upgradeNow && host.upgrade !== undefined,
    '@getbackupgnow': npc.script.perms.getBackUpgNow && host.upgrade !== undefined,
  };
  let builtIn = shopPerm[lower] === true;
  switch (lower) {
    case '@buy':
      if (npc.script.perms.buy) sendGoodsList(ctx, npc, p, host);
      break;
    case '@sell':
      if (npc.script.perms.sell) p.send(makeMessage(SM_SENDUSERSELL, { recog: npc.id }));
      break;
    case '@repair':
      if (npc.script.perms.repair) p.send(makeMessage(SM_SENDUSERREPAIR, { recog: npc.id }));
      break;
    case '@s_repair':
      if (npc.script.perms.sRepair) p.send(makeMessage(SM_SENDUSERREPAIR, { recog: npc.id }));
      break;
    case '@storage':
      if (npc.script.perms.storage) p.send(makeMessage(SM_SENDUSERSTORAGEITEM, { recog: npc.id }));
      break;
    case '@getback':
      if (npc.script.perms.getback) {
        const list = host.getStorage(p);
        const clientItems: ClientItem[] = [];
        for (const ui of list) {
          const std = p.stdItem(ui.index);
          if (std) clientItems.push(toClientItem(std, ui));
        }
        p.send(makeMessage(SM_SAVEITEMLIST, { recog: npc.id, series: clientItems.length }, encodeItemList(clientItems)));
      }
      break;
    case '@makedrug':
      if (npc.script.perms.makeDrug) sendMakeDrugList(ctx, npc, p);
      break;
    case '@upgradenow':
      if (npc.script.perms.upgradeNow && host.upgrade) upgradeWeapon(ctx, host.upgrade, npc, p);
      break;
    case '@getbackupgnow':
      if (npc.script.perms.getBackUpgNow && host.upgrade) getBackUpgradedWeapon(ctx, host.upgrade, npc, p);
      break;
    default:
      if (lower.startsWith('@mk_') && npc.script.byLabel.has('@market') && host.marketSelect) builtIn = host.marketSelect(npc, p, lower);
      break;
  }

  // Dead script link (e.g. `<交易/@trading>` with no `[@trading]` record, or `@upgradenow` which is not ported).
  // Delphi does nothing; we say so (MSG_LINK_NOT_OPEN) so the click has a visible answer.
  if (!jumped && !builtIn && lower !== '@main') {
    state.lastLabel = '';
    sayLinkNotOpen(npc, p);
  }
  return true;
}

/** ObjNpc.pas:2031-2110 TMerchant.ClientGetDetailGoodsList (SM_SENDDETAILGOODSLIST, tag = topLine). */
export function clientGetDetailGoodsList(
  ctx: GameContext,
  npc: Merchant,
  p: Player,
  itemName: string,
  requestedTopLine: number,
  host?: MerchantHost,
): boolean {
  if (!canInteract(p, npc) || !npc.script.perms.buy) return false;
  const found = findGoodsStack(ctx, npc.goodsStacks, itemName);
  const items: ClientItem[] = [];
  let topLine = requestedTopLine;
  if (found) {
    const { stack, std } = found;
    if (stack.length - 1 < topLine) topLine = Math.max(0, stack.length - MAX_DETAIL_GOODS);
    for (let i = stack.length - 1; i >= 0 && items.length < MAX_DETAIL_GOODS; i--) {
      const ui = stack[i];
      const ci = toClientItem(std, ui);
      const rawPrice = npc.getUserPrice(npc.getUserItemPrice(std, ui));
      ci.duraMax = Math.max(0, host?.priceFor ? host.priceFor(npc, p, rawPrice) : rawPrice);
      items.push(ci);
    }
  }
  p.send(makeMessage(SM_SENDDETAILGOODSLIST, { recog: npc.id, param: items.length, tag: topLine }, encodeItemList(items)));
  return true;
}

/** ObjNpc.pas:1922-2028 TMerchant.ClientBuyItem: purchases stack or specific-makeIndex item. */
export function clientBuyItem(
  ctx: GameContext,
  npc: Merchant,
  p: Player,
  itemName: string,
  makeIndex: number,
  host?: MerchantHost,
): boolean {
  if (!canInteract(p, npc) || !npc.script.perms.buy) return false;
  const found = findGoodsStack(ctx, npc.goodsStacks, itemName);
  if (!found) {
    p.send(makeMessage(SM_BUYITEM_FAIL, { recog: BUY_FAIL_NOT_FOUND }));
    return false;
  }

  const { key, stack, std } = found;
  const stackMode = isStackGoodsMode(std.stdMode);
  const itemIdx = stackMode ? 0 : stack.findIndex((u) => u.makeIndex === makeIndex);
  if (itemIdx < 0) {
    p.send(makeMessage(SM_BUYITEM_FAIL, { recog: BUY_FAIL_NOT_FOUND }));
    return false;
  }
  if (p.weight + std.weight > p.maxWeight || p.bag.length >= MAX_BAG_ITEMS) {
    p.send(makeMessage(SM_BUYITEM_FAIL, { recog: BUY_FAIL_BAG_OR_WEIGHT }));
    return false;
  }

  const ui = stack[itemIdx];
  const rawPrice = npc.getUserPrice(npc.getUserItemPrice(std, ui));
  const price = host?.priceFor ? host.priceFor(npc, p, rawPrice) : rawPrice;
  if (price <= 0 || p.gold < price) {
    p.send(makeMessage(SM_BUYITEM_FAIL, { recog: BUY_FAIL_GOLD }));
    return false;
  }

  p.gold -= price;
  host?.onCastleIncome?.(npc, price);
  p.bag.push(ui);
  stack.splice(itemIdx, 1);
  if (stack.length === 0) npc.goodsStacks.delete(key);

  const addMsg = addItemMessage(p, ui);
  if (addMsg) p.send(addMsg);
  weightChanged(p);
  p.send(makeMessage(SM_BUYITEM_SUCCESS, { recog: p.gold, param: loWord(ui.makeIndex), tag: hiWord(ui.makeIndex) }));
  return true;
}

/**
 * ObjNpc.pas:1467-1490 MakeDurg: every item the NPC stocks, `name/0/price/1/` (SM_SENDUSERMAKEDRUGITEMLIST).
 * Nothing is sent when the NPC stocks nothing.
 */
export function sendMakeDrugList(ctx: GameContext, npc: Merchant, p: Player): void {
  let body = '';
  for (const stack of npc.goodsStacks.values()) {
    const std = stack[0] && ctx.data.stdByIndex.get(stack[0].index);
    if (std) body += `${std.name}/0/${MAKE_DRUG_PRICE}/1/`;
  }
  if (body !== '') p.send(makeMessage(SM_SENDUSERMAKEDRUGITEMLIST, { recog: npc.id }, encodeString(body)));
}

/**
 * ObjNpc.pas:2276-2390 TMerchant.ClientMakeDrugItem: the item must be one the NPC stocks. Needs MAKE_DRUG_PRICE gold
 * and every MakeItem.txt material in the bag; takes the materials (SM_DELITEMS), then adds a new item and takes the
 * gold. No recipe: fail 4, as in Delphi (GetMakeItemInfo = nil). Bag full: the materials are gone (Delphi order).
 */
export function clientMakeDrugItem(ctx: GameContext, npc: Merchant, p: Player, itemName: string): boolean {
  if (!canInteract(p, npc) || !npc.script.perms.makeDrug) return false;
  let code = MAKE_DRUG_FAIL_NOT_FOUND;
  for (const stack of npc.goodsStacks.values()) {
    const std = stack[0] && ctx.data.stdByIndex.get(stack[0].index);
    if (!std || std.name !== itemName) continue;
    if (p.gold < MAKE_DRUG_PRICE) { code = MAKE_DRUG_FAIL_GOLD; continue; }
    if (!takeMaterials(ctx, p, itemName)) { code = MAKE_DRUG_FAIL_MATERIALS; continue; }
    if (p.bag.length >= MAX_BAG_ITEMS) { code = MAKE_DRUG_FAIL_BAG; continue; }
    const ui: UserItem = { makeIndex: ctx.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax };
    p.bag.push(ui);
    p.gold -= MAKE_DRUG_PRICE;
    const add = addItemMessage(p, ui);
    if (add) p.send(add);
    weightChanged(p);
    p.send(makeMessage(SM_MAKEDRUG_SUCCESS, { recog: p.gold }));
    return true;
  }
  p.send(makeMessage(SM_MAKEDRUG_FAIL, { recog: code }));
  return false;
}

/** ObjNpc.pas:2278-2330 sub_4A28FC: all materials there? Then remove them (from the end of the bag). */
function takeMaterials(ctx: GameContext, p: Player, itemName: string): boolean {
  const recipe = ctx.data.makeItems.get(itemName);
  if (!recipe) return false;
  const nameOf = (ui: UserItem): string => p.stdItem(ui.index)?.name ?? '';
  for (const m of recipe) {
    if (p.bag.filter((ui) => nameOf(ui) === m.name).length < m.count) return false;
  }
  const gone: string[] = [];
  for (const m of recipe) {
    let left = m.count;
    for (let i = p.bag.length - 1; i >= 0 && left > 0; i--) {
      if (nameOf(p.bag[i]) !== m.name) continue;
      gone.push(`${m.name}/${p.bag[i].makeIndex}`);
      p.bag.splice(i, 1);
      left--;
    }
  }
  if (gone.length > 0) {
    p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
    weightChanged(p);
  }
  return true;
}

/** ObjNpc.pas:2112-2125 TMerchant.ClientQuerySellPrice (SM_SENDBUYPRICE). */
export function clientQuerySellPrice(
  npc: Merchant,
  p: Player,
  makeIndex: number,
  itemName: string,
): boolean {
  if (!canInteract(p, npc) || !npc.script.perms.sell) return false;
  const wanted = itemName.toLowerCase();
  const ui = p.bag.find((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === wanted);
  if (!ui) return false;
  const std = p.stdItem(ui.index);
  const price = std ? Math.max(0, sellItemPrice(npc.getUserItemPrice(std, ui), std.stdMode, ui.dura)) : 0;
  p.send(makeMessage(SM_SENDBUYPRICE, { recog: price }));
  return true;
}

/** ObjNpc.pas:2133-2226 TMerchant.ClientSellItem + ObjBase.pas:16111-16154 ClientUserSellItem. */
export function clientSellItem(
  ctx: GameContext,
  npc: Merchant,
  p: Player,
  makeIndex: number,
  itemName: string,
): boolean {
  if (!canInteract(p, npc) || !npc.script.perms.sell) return false;
  const wanted = itemName.toLowerCase();
  const bagIdx = p.bag.findIndex((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === wanted);
  if (bagIdx < 0) return false;

  const ui = p.bag[bagIdx];
  const std = p.stdItem(ui.index);
  if (!std) {
    p.send(makeMessage(SM_USERSELLITEM_FAIL, { recog: 0 }));
    return false;
  }
  const price = sellItemPrice(npc.getUserItemPrice(std, ui), std.stdMode, ui.dura);
  if (price <= 0 || p.gold + price > HUMAN_MAX_GOLD) {
    p.send(makeMessage(SM_USERSELLITEM_FAIL, { recog: 0 }));
    return false;
  }

  p.gold += price;
  p.bag.splice(bagIdx, 1);
  p.send(makeMessage(SM_USERSELLITEM_OK, { recog: p.gold }));
  weightChanged(p);
  if (ui.dura > 0) npc.addRestockedItem(ctx, std);
  return true;
}

/** ObjNpc.pas:2392-2420 TMerchant.ClientQueryRepairCost (SM_SENDREPAIRCOST). */
export function clientQueryRepairCost(
  host: MerchantHost,
  npc: Merchant,
  p: Player,
  makeIndex: number,
): boolean {
  if (!canInteract(p, npc)) return false;
  const special = host.npcState(p).scriptLabel.toLowerCase() === '@s_repair';
  const allowed = special ? npc.script.perms.sRepair : npc.script.perms.repair;
  const ui = p.bag.find((u) => u.makeIndex === makeIndex);
  const std = ui ? p.stdItem(ui.index) : undefined;
  if (!allowed || !ui || !std) {
    p.send(makeMessage(SM_SENDREPAIRCOST, { recog: -1 }));
    return false;
  }
  const rawPrice = npc.getUserPrice(npc.getUserItemPrice(std, ui));
  const uPrice = host.priceFor ? host.priceFor(npc, p, rawPrice) : rawPrice;
  const cost = queryRepairCost(uPrice, std.stdMode, ui.dura, ui.duraMax, special);
  p.send(makeMessage(SM_SENDREPAIRCOST, { recog: cost }));
  return cost >= 0;
}

/** ObjNpc.pas:2422-2493 TMerchant.ClientRepairItem (SM_USERREPAIRITEM_OK / _FAIL + `~@repair` / `~@s_repair`). */
export function clientRepairItem(
  ctx: GameContext,
  host: MerchantHost,
  npc: Merchant,
  p: Player,
  makeIndex: number,
  now: number,
): boolean {
  if (!canInteract(p, npc)) return false;
  const label = host.npcState(p).scriptLabel.toLowerCase();
  if (label === '@fail_s_repair') {
    p.send(makeMessage(SM_MERCHANTSAY, { recog: npc.id, param: 0 },
      encodeString(`${npc.name}/Sorry, I cant special repair this item\\ \\ \\<Main/@main>`)));
    p.send(makeMessage(SM_USERREPAIRITEM_FAIL, { recog: 0 }));
    return false;
  }
  const special = label === '@s_repair';
  const allowed = special ? npc.script.perms.sRepair : npc.script.perms.repair;
  const ui = p.bag.find((u) => u.makeIndex === makeIndex);
  const std = ui ? p.stdItem(ui.index) : undefined;
  if (!allowed || !ui || !std) {
    p.send(makeMessage(SM_USERREPAIRITEM_FAIL, { recog: 0 }));
    return false;
  }
  const rawPrice = npc.getUserPrice(npc.getUserItemPrice(std, ui));
  const uPrice = host.priceFor ? host.priceFor(npc, p, rawPrice) : rawPrice;
  const cost = execRepairCost(uPrice, std.stdMode, ui.dura, ui.duraMax, special);
  if (cost < 0 || p.gold < cost) {
    p.send(makeMessage(SM_USERREPAIRITEM_FAIL, { recog: 0 }));
    return false;
  }

  p.gold -= cost;
  host.onCastleIncome?.(npc, cost);
  ui.duraMax = repairedDuraMax(ui.dura, ui.duraMax, special);
  ui.dura = ui.duraMax;
  p.send(makeMessage(SM_USERREPAIRITEM_OK, { recog: p.gold, param: ui.dura, tag: ui.duraMax }));
  gotoLabel(ctx, host, npc, p, special ? '~@s_repair' : '~@repair', false, now);
  return true;
}

/** ObjBase.pas:24684-24750 TPlayObject.ClientStorageItem (MAX_STORAGE_ITEMS = 39). */
export function clientStorageItem(
  host: MerchantHost,
  npc: Merchant,
  p: Player,
  makeIndex: number,
  rawItemName: string,
): boolean {
  if (!canInteract(p, npc)) return false;
  const space = rawItemName.indexOf(' ');
  const wanted = (space >= 0 ? rawItemName.slice(0, space) : rawItemName).toLowerCase();
  const bagIdx = p.bag.findIndex((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === wanted);
  if (bagIdx < 0 || !npc.script.perms.storage) {
    p.send(makeMessage(SM_STORAGE_FAIL, { recog: 0 }));
    return false;
  }
  const storage = host.getStorage(p);
  if (storage.length >= MAX_STORAGE_ITEMS) {
    p.send(makeMessage(SM_STORAGE_FULL, { recog: 0 }));
    return false;
  }
  const [ui] = p.bag.splice(bagIdx, 1);
  storage.push(ui);
  weightChanged(p);
  p.send(makeMessage(SM_STORAGE_OK, { recog: 0 }));
  return true;
}

/** ObjBase.pas:24751-24842 TPlayObject.ClientTakeBackStorageItem. */
export function clientTakeBackStorageItem(
  host: MerchantHost,
  npc: Merchant,
  p: Player,
  makeIndex: number,
  itemName: string,
): boolean {
  if (!canInteract(p, npc)) return false;
  const wanted = itemName.toLowerCase();
  const storage = host.getStorage(p);
  const idx = storage.findIndex((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === wanted);
  if (idx < 0 || !npc.script.perms.getback) {
    p.send(makeMessage(SM_TAKEBACKSTORAGEITEM_FAIL, { recog: 0 }));
    return false;
  }
  const ui = storage[idx];
  const std = p.stdItem(ui.index);
  if (!std || p.weight + std.weight > p.maxWeight) {
    p.send(makeMessage(SM_TAKEBACKSTORAGEITEM_FAIL, { recog: 0 }));
    return false;
  }
  if (p.bag.length >= MAX_BAG_ITEMS) {
    p.send(makeMessage(SM_TAKEBACKSTORAGEITEM_FULLBAG, { recog: 0 }));
    return false;
  }
  p.bag.push(ui);
  storage.splice(idx, 1);
  const addMsg = addItemMessage(p, ui);
  if (addMsg) p.send(addMsg);
  weightChanged(p);
  p.send(makeMessage(SM_TAKEBACKSTORAGEITEM_OK, { recog: ui.makeIndex }));
  return true;
}
