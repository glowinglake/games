// Drops and pickup: ScatterBagItems / ScatterGolds (ObjBase.pas:20599-20687), DropItemDown (1586-1646),
// DropGoldDown (2301-2344), TPlayObject.ClientPickUpItem (1664-1810), ClientDropItem (16213-16270) and
// ClientDropGold (16187-16211). Not ported: the safe-zone and NOTHROWITEM checks (GeeM2 InSafeDisableDrop=0, map 0 has
// no flag), ControlDropItem (GeeM2 0) and the 3 s trade lock (no trade yet).
import { itemStats, itemType } from '@mir2/shared/game/items';
import type { MapFlags, MapInfoData } from '@mir2/shared/game/mapInfo';
import { pkLevel } from '@mir2/shared/game/social';
import { dropPosition, goldPiles, goldShape, GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
import { encodeClientItem, type ClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_DELITEMS, SM_DROPITEM_FAIL, SM_DROPITEM_SUCCESS, SM_GOLDCHANGED, SM_ITEMHIDE,
  SM_ITEMSHOW, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import type { GameData, StdItemDef } from '../data/gameData';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { featureChangedMessage, useItemsMessage, weightChanged } from './equipment';
import { areGroupMates } from './group';
import type { MapItem } from './mapItem';
import type { Monster } from './monster';
import { Player } from './player';

export function dropMapFlags(ctx: GameContext, mapName: string): MapFlags | undefined {
  return (ctx.data as GameContext['data'] & { mapInfo?: MapInfoData }).mapInfo?.maps.get(mapName)?.flags;
}

/** ScatterBagItems DropWide and DropGoldDown range (ObjBase.pas:20601, 2318). */
export const DROP_WIDE = 3;
/** GeeM2 !setup.txt:958 FloorItemCanPickUpTime: only the owner may pick up during this time. */
export const FLOOR_ITEM_OWNER_MS = 120_000;
/** GeeM2 !setup.txt:957 ClearDropOnFloorItemTime (Delphi 1 h): items vanish after this time on the floor. */
export const CLEAR_FLOOR_ITEM_MS = 1_800_000;
/** GeeM2 !setup.txt:276 HumanMaxGold (Delphi 10,000,000). */
export const HUMAN_MAX_GOLD = 200_000_000;
/** Common/Grobal2.pas:70 MAXBAGITEM. */
export const MAX_BAG_ITEMS = 46;
/** M2Share.pas g_sCanotPickUpItem; ClientPickUpItem bag-full and too-heavy texts (ObjBase.pas:1795-1810). */
export const MSG_NOT_YOURS = '在一定时间以内无法捡起此物品！！！';
export const MSG_BAG_FULL = '背包已满！';
export const MSG_TOO_HEAVY = '物品太重，无法携带！';
/** Shown when a gold pile would pass HumanMaxGold (Delphi leaves the pile without a message). */
export const MSG_GOLD_FULL = '金币已达上限，无法捡起！';

/** SM_ITEMSHOW: Recog id, Param x, Tag y, Series looks, body name (ObjBase.pas:5729-5736). */
export function itemShowMessage(it: MapItem): GameMessage {
  return makeMessage(SM_ITEMSHOW, { recog: it.id, param: it.x, tag: it.y, series: it.looks }, encodeString(it.name));
}

/** SM_ITEMHIDE: Recog id, Param x, Tag y (ObjBase.pas:5738-5745). */
export function itemHideMessage(it: MapItem): GameMessage {
  return makeMessage(SM_ITEMHIDE, { recog: it.id, param: it.x, tag: it.y });
}

/** SysMsg as SM_SYSMESSAGE with the text as body. */
export function sysMessage(p: Player, text: string): void {
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id }, encodeString(text)));
}

/** TClientItem for one bag or worn item: the StdItems row after GetItemAddValue (ItmUnit.pas:117-190) + the instance. */
export function toClientItem(std: StdItemDef, it: UserItem): ClientItem {
  const stats = itemStats(std);
  const kind = itemType(std.stdMode);
  const etc = kind === 'etc';
  let source = etc ? 0 : std.source;
  let reserved = etc ? 0 : std.reserved;
  let need = std.need;
  let needLevel = std.needLevel;
  if (!etc && it.values) {
    const v = it.values;
    if (kind === 'weapon') {
      stats.dc = { lo: stats.dc.lo, hi: stats.dc.hi + (v[0] ?? 0) };
      stats.mc = { lo: stats.mc.lo, hi: stats.mc.hi + (v[1] ?? 0) };
      stats.sc = { lo: stats.sc.lo, hi: stats.sc.hi + (v[2] ?? 0) };
      stats.ac = { lo: stats.ac.lo + (v[3] ?? 0), hi: stats.ac.hi + (v[5] ?? 0) };
      stats.mac = { lo: stats.mac.lo + (v[4] ?? 0), hi: stats.mac.hi + (v[6] ?? 0) };
      const holy = v[7] ?? 0;
      if (holy >= 1 && holy <= 10) source = holy;
      if (v[10]) reserved |= 1;
    } else {
      stats.ac = { lo: stats.ac.lo, hi: stats.ac.hi + (v[0] ?? 0) };
      stats.mac = { lo: stats.mac.lo, hi: stats.mac.hi + (v[1] ?? 0) };
      stats.dc = { lo: stats.dc.lo, hi: stats.dc.hi + (v[2] ?? 0) };
      stats.mc = { lo: stats.mc.lo, hi: stats.mc.hi + (v[3] ?? 0) };
      stats.sc = { lo: stats.sc.lo, hi: stats.sc.hi + (v[4] ?? 0) };
      if ((v[5] ?? 0) > 0) need = v[5]!;
      if ((v[6] ?? 0) > 0) needLevel = v[6]!;
    }
  }
  return {
    makeIndex: it.makeIndex, index: std.index, name: std.name, stdMode: std.stdMode, shape: std.shape, weight: std.weight,
    aniCount: std.aniCount, source, reserved, looks: std.looks, dura: it.dura,
    duraMax: it.duraMax, ...stats, need, needLevel, price: std.price,
  };
}

/** RecalcBagWeight: the sum of the StdItems weights of the bag. */
export function bagWeight(data: GameData, bag: readonly UserItem[]): number {
  let w = 0;
  for (const it of bag) w += data.stdByIndex.get(it.index)?.weight ?? 0;
  return w;
}

function placeOnFloor(from: Creature, item: MapItem, now: number, range = DROP_WIDE): MapItem | null {
  const pos = dropPosition(from.x, from.y, range, (x, y) => from.envir.dropCell(x, y));
  return from.envir.addItem(item, pos.x, pos.y, now);
}

/**
 * DropItemDown: meat (StdMode 40) loses 2000 durability; an item that does not fit on the cell is not dropped. range =
 * nScatterRange (3 for monster loot and the death scatter, 1 for a player's own drop).
 */
export function dropItemDown(
  ctx: GameContext, from: Creature, ui: UserItem, owner: Player | null, now: number, range = DROP_WIDE,
): boolean {
  const std = ctx.data.stdByIndex.get(ui.index);
  if (!std) return false;
  if (std.stdMode === 40) ui.dura = Math.max(0, ui.dura - 2000);
  const item: MapItem = {
    id: ctx.nextItemId(), name: std.name, looks: std.looks, count: 1, item: ui, x: from.x, y: from.y, owner, dropper: from,
    dropTick: now, addTime: now,
  };
  if (placeOnFloor(from, item, now, range) !== item) return false;
  ctx.sendItemRef(from, item, true);
  return true;
}

/** DropGoldDown: a merged pile is shown again with its id (the client keeps its old look, as in Delphi). */
export function dropGoldDown(ctx: GameContext, from: Creature, gold: number, owner: Player | null, now: number): boolean {
  const item: MapItem = {
    id: ctx.nextItemId(), name: GOLD_NAME, looks: goldShape(gold), count: gold, item: null, x: from.x, y: from.y, owner,
    dropper: from, dropTick: now, addTime: now,
  };
  const placed = placeOnFloor(from, item, now);
  if (!placed) return false;
  ctx.sendItemRef(from, placed, true);
  return true;
}

/** ScatterBagItems (last item first) then ScatterGolds (piles of 2000, at most 17). Unplaced items stay with the corpse. */
export function scatterLoot(ctx: GameContext, m: Monster, owner: Player | null, now: number): void {
  for (let i = m.items.length - 1; i >= 0; i--) {
    if (dropItemDown(ctx, m, m.items[i], owner, now)) m.items.splice(i, 1);
  }
  for (const pile of goldPiles(m.gold)) {
    m.gold -= pile;
    if (!dropGoldDown(ctx, m, pile, owner, now)) {
      m.gold += pile;
      break;
    }
  }
}

/** Not Delphi: AI bots drop 1 in 5 (20%) of their bag items randomly on death. */
export const BOT_DEATH_DROP_DENOM = 5;

/**
 * ScatterBagItems (ObjBase.pas:20598-20648) for a dead player: every bag item from the last one, DropItemDown(range 3,
 * no owner). Items that find no cell stay in the bag. SendDelItemList (ObjBase.pas:22855-22870) then tells the client
 * what left the bag: SM_DELITEMS (Series = count, body "name/MakeIndex/..."), then WeightChanged.
 */
export function scatterBagItems(ctx: GameContext, p: Player, now: number, rateOverride?: number): void {
  const flags = dropMapFlags(ctx, p.envir.name);
  if (flags?.noDropItem) return;
  const rate = rateOverride ?? (ctx as GameContext & { dieScatterBagRate?: number }).dieScatterBagRate ?? 1;
  const dropAll = (rateOverride === undefined && pkLevel(p.pkPoint) >= 2) || rate <= 1;
  const gone: string[] = [];
  for (let i = p.bag.length - 1; i >= 0; i--) {
    if (!dropAll && ctx.rng.random(rate) !== 0) continue;
    const ui = p.bag[i];
    if (!dropItemDown(ctx, p, ui, null, now)) continue;
    p.bag.splice(i, 1);
    gone.push(`${ctx.data.stdByIndex.get(ui.index)?.name ?? ''}/${ui.makeIndex}`);
  }
  if (gone.length > 0) {
    p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
    weightChanged(p);
  }
}

/**
 * DropUseItems (ObjBase.pas:15487-15560, decision D7): when enabled (`killByMonstDropUseItem` on monster kills),
 * drops each equipped slot with 1/30 chance (`1/15` when `PKLevel > 2`). GeeM2 default `KillByMonstDropUseItem = 0`.
 */
export function dropUseItemsOnDeath(ctx: GameContext, p: Player, now: number): boolean {
  if (dropMapFlags(ctx, p.envir.name)?.noDropItem) return false;
  if (!(ctx as GameContext & { killByMonstDropUseItem?: boolean }).killByMonstDropUseItem) return false;
  const hiter = p.lastHiter;
  const killedByPlayer = hiter ? (hiter.isPlayer || hiter.master?.isPlayer === true) : false;
  if (killedByPlayer) return false;

  const rate = pkLevel(p.pkPoint) > 2 ? 15 : 30;
  const gone: string[] = [];
  let changed = false;
  for (let slot = 0; slot < p.useItems.length; slot++) {
    const ui = p.useItems[slot];
    if (!ui) continue;
    const std = ctx.data.stdByIndex.get(ui.index);
    if (std && (std.reserved & 8) !== 0) {
      p.useItems[slot] = null;
      gone.push(`/${ui.makeIndex}`);
      changed = true;
      continue;
    }
    if (ctx.rng.random(rate) !== 0) continue;
    if (!dropItemDown(ctx, p, ui, null, now, 2)) continue;
    if ((std?.reserved ?? 0) & 10) continue;
    p.useItems[slot] = null;
    gone.push(`${std?.name ?? ''}/${ui.makeIndex}`);
    changed = true;
  }
  if (!changed) return false;
  if (gone.length > 0) p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
  p.recalcAbility();
  p.send(useItemsMessage(p));
  ctx.sendRef(p, featureChangedMessage(p), true);
  return true;
}

/**
 * ClientPickUpItem: only the first item on the player's own cell. The owner lock ends after FloorItemCanPickUpTime;
 * group mates of the owner may pick up during that window (ObjBase.pas:1670-1707). Gold: IncGold up to HumanMaxGold,
 * SM_ITEMHIDE to everyone in range, SM_GOLDCHANGED. Item: needs a free bag slot and weight; SM_ITEMHIDE to the picker
 * only, then SM_ADDITEM.
 */
export function pickUp(ctx: GameContext, p: Player, now: number): void {
  if (p.death) return;
  const it = p.envir.itemAt(p.x, p.y);
  if (!it) return;
  if (now - it.dropTick > FLOOR_ITEM_OWNER_MS || (it.owner as { ghost?: boolean } | null)?.ghost) it.owner = null;
  const allowed = it.owner === null || it.owner === p || (it.owner instanceof Player && areGroupMates(it.owner, p));
  if (!allowed) {
    sysMessage(p, MSG_NOT_YOURS);
    return;
  }
  if (it.name === GOLD_NAME) {
    if (p.gold + it.count > HUMAN_MAX_GOLD) {
      sysMessage(p, MSG_GOLD_FULL); // the pile stays where it is
      return;
    }
    if (!p.envir.removeItem(it)) return;
    p.gold += it.count;
    ctx.sendItemRef(p, it, false);
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
    return;
  }
  if (p.bag.length >= MAX_BAG_ITEMS) {
    sysMessage(p, MSG_BAG_FULL);
    return;
  }
  const ui = it.item;
  const std = ui ? ctx.data.stdByIndex.get(ui.index) : undefined;
  if (!ui || !std || !p.envir.removeItem(it)) return;
  if (p.weight + std.weight > p.maxWeight) {
    sysMessage(p, MSG_TOO_HEAVY);
    p.envir.addItem(it, p.x, p.y, now);
    return;
  }
  p.bag.push(ui);
  p.knownItems.delete(it);
  p.send(itemHideMessage(it));
  p.send(makeMessage(SM_ADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, ui))));
  // AddItemToBag -> WeightChanged (ObjBase.pas:9859-9867, 21521-21525).
  weightChanged(p);
}

/**
 * ClientDropItem (ObjBase.pas:16213-16270) and its answer (4679-4684): the bag item with this MakeIndex and name
 * (without case; a name with a space counts up to the space) is put down with DropItemDown(range 1, no owner). Then
 * SM_DROPITEM_SUCCESS or SM_DROPITEM_FAIL (Recog MakeIndex, body the name), and SM_WEIGHTCHANGED after a drop.
 */
export function clientDropItem(ctx: GameContext, p: Player, makeIndex: number, name: string, now: number): void {
  if (p.death) {
    p.send(makeMessage(SM_DROPITEM_FAIL, { recog: makeIndex }, encodeString(name)));
    return;
  }
  const wanted = (name.includes(' ') ? name.slice(0, name.indexOf(' ')) : name).toLowerCase();
  let ok = false;
  for (let i = 0; i < p.bag.length; i++) {
    const ui = p.bag[i];
    if (ui.makeIndex !== makeIndex) continue;
    const std = ctx.data.stdByIndex.get(ui.index);
    if (!std || std.name.toLowerCase() !== wanted) continue;
    if (dropItemDown(ctx, p, ui, null, now, 1)) {
      p.bag.splice(i, 1);
      ok = true;
      break;
    }
  }
  p.send(makeMessage(ok ? SM_DROPITEM_SUCCESS : SM_DROPITEM_FAIL, { recog: makeIndex }, encodeString(name)));
  if (ok) weightChanged(p);
}

/**
 * CM_DROPGOLD (ObjBase.pas:4771-4772: only amounts > 0) -> ClientDropGold (16187-16211): an amount >= the gold the
 * player has is ignored (sic: all gold cannot be dropped); the pile goes down with DropGoldDown (range 3, no owner);
 * if no cell takes it the gold comes back. SM_GOLDCHANGED in both cases.
 */
export function clientDropGold(ctx: GameContext, p: Player, gold: number, now: number): void {
  if (p.death || gold <= 0 || gold >= p.gold) return;
  p.gold -= gold;
  if (!dropGoldDown(ctx, p, gold, null, now)) p.gold += gold;
  p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
}
