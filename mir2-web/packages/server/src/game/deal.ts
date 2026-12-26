// Player-to-player trade: TPlayObject.ClientDealTry..ClientDealEnd & DealCancel (ObjBase.pas:17647-18000, 23888-24046;
// M2Share.pas:1825-1828; Decisions D3 & D4, GPL-3.0).
import { MAX_BAG_ITEMS } from '@mir2/shared/game/items';
import { DEAL_MAX_ITEMS, DEAL_OK_DELAY_MS, DEAL_TRY_COOLDOWN_MS } from '@mir2/shared/game/social';
import type { UserItem } from '@mir2/shared/game/spawns';
import { encodeClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_DEALADDITEM_FAIL, SM_DEALADDITEM_OK, SM_DEALCANCEL, SM_DEALCHGGOLD_FAIL, SM_DEALCHGGOLD_OK,
  SM_DEALDELITEM_FAIL, SM_DEALMENU, SM_DEALREMOTEADDITEM, SM_DEALREMOTECHGGOLD, SM_DEALSUCCESS,
  SM_DEALTRY_FAIL, SM_GOLDCHANGED, SM_MENU_OK,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import { poseCreature } from './attack';
import type { GameContext } from './context';
import { HUMAN_MAX_GOLD, sysMessage, toClientItem } from './drops';
import { addItemMessage, weightChanged } from './equipment';
import { Player } from './player';

export interface DealState {
  readonly partner: Player;
  readonly items: UserItem[];
  gold: number;
  confirmed: boolean;
  lastChangeAt: number;
}

export interface DealContext extends GameContext {
  onDealComplete?(a: Player, b: Player): void;
}

const deals = new WeakMap<Player, DealState>();
const lastTryTick = new WeakMap<Player, number>();

export function isDealing(p: Player): boolean {
  return deals.has(p);
}

export function escrowedItems(p: Player): readonly UserItem[] {
  return deals.get(p)?.items ?? [];
}

export function escrowedGold(p: Player): number {
  return deals.get(p)?.gold ?? 0;
}

export function resetDealState(p: Player): void {
  deals.delete(p);
  lastTryTick.delete(p);
}

/** Both players must still be standing adjacent and facing each other (ObjBase.pas:17665, 17795). */
function facingEachOther(a: Player, b: Player): boolean {
  return !a.death && !a.ghost && !b.death && !b.ghost && poseCreature(a) === b && poseCreature(b) === a;
}

/** ObjBase.pas:17647-17700 CM_DEALTRY -> SM_DEALMENU (both) or SM_DEALTRY_FAIL. */
export function clientDealTry(p: Player, targetName: string, now: number): void {
  if (p.death || isDealing(p)) return;
  const prevTry = lastTryTick.get(p) ?? Number.NEGATIVE_INFINITY;
  if (now - prevTry < DEAL_TRY_COOLDOWN_MS) {
    p.send(makeMessage(SM_MENU_OK, { recog: p.id }, encodeString('请稍后再请求交易。')));
    return;
  }
  lastTryTick.set(p, now);

  const pose = poseCreature(p);
  const wanted = targetName.trim().toLowerCase();
  if (
    !(pose instanceof Player) || pose === p || pose.death || pose.ghost ||
    poseCreature(pose) !== p || isDealing(pose) ||
    (wanted !== '' && pose.name.toLowerCase() !== wanted)
  ) {
    p.send(makeMessage(SM_DEALTRY_FAIL));
    return;
  }
  if (!pose.allowDeal) {
    sysMessage(p, '对方禁止交易。');
    p.send(makeMessage(SM_DEALTRY_FAIL));
    return;
  }

  deals.set(p, { partner: pose, items: [], gold: 0, confirmed: false, lastChangeAt: now });
  deals.set(pose, { partner: p, items: [], gold: 0, confirmed: false, lastChangeAt: now });
  sysMessage(p, `${pose.name} 已开启交易。`);
  sysMessage(pose, `${p.name} 已开启交易。`);
  p.send(makeMessage(SM_DEALMENU, {}, encodeString(pose.name)));
  pose.send(makeMessage(SM_DEALMENU, {}, encodeString(p.name)));
}

/** ObjBase.pas:17702-17756 + 23940-23990 CM_DEALADDITEM (capped at DEAL_MAX_ITEMS = 10, decision D3). */
export function clientAddDealItem(ctx: GameContext, p: Player, makeIndex: number, rawName: string, now: number): void {
  const d = deals.get(p);
  const pd = d ? deals.get(d.partner) : undefined;
  if (!d || !pd || d.confirmed || pd.confirmed || d.items.length >= DEAL_MAX_ITEMS) {
    p.send(makeMessage(SM_DEALADDITEM_FAIL));
    return;
  }
  const wanted = (rawName.includes(' ') ? rawName.slice(0, rawName.indexOf(' ')) : rawName).toLowerCase();
  const idx = p.bag.findIndex((u) => u.makeIndex === makeIndex && ctx.data.stdByIndex.get(u.index)?.name.toLowerCase() === wanted);
  const ui = idx >= 0 ? p.bag[idx] : undefined;
  const std = ui ? ctx.data.stdByIndex.get(ui.index) : undefined;
  if (!ui || !std) {
    p.send(makeMessage(SM_DEALADDITEM_FAIL));
    return;
  }

  p.bag.splice(idx, 1);
  d.items.push(ui);
  d.lastChangeAt = now;
  pd.lastChangeAt = now;
  d.confirmed = false;
  pd.confirmed = false;

  p.send(makeMessage(SM_DEALADDITEM_OK, { recog: ui.makeIndex }));
  weightChanged(p);
  d.partner.send(makeMessage(SM_DEALREMOTEADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, ui))));
}

/** ObjBase.pas:17758-17788 CM_DEALDELITEM: server enforces `boCanNotGetBackDeal = True` (decision D3). */
export function clientDelDealItem(p: Player): void {
  p.send(makeMessage(SM_MENU_OK, { recog: p.id }, encodeString('放入交易栏的物品不能取回。')));
  p.send(makeMessage(SM_DEALDELITEM_FAIL));
}

/** ObjBase.pas:17792-17825 CM_DEALCHGGOLD: escrows deal gold; cannot reduce previously offered gold. */
export function clientChangeDealGold(p: Player, gold: number, now: number): void {
  const d = deals.get(p);
  const pd = d ? deals.get(d.partner) : undefined;
  if (!d || !pd || !facingEachOther(p, d.partner)) {
    p.send(makeMessage(SM_DEALCHGGOLD_FAIL, { recog: d?.gold ?? 0, param: loWord(p.gold), tag: hiWord(p.gold) }));
    return;
  }
  if (d.gold > 0 && gold < d.gold) {
    p.send(makeMessage(SM_MENU_OK, { recog: p.id }, encodeString('已放入交易栏的金币不能减少。')));
    p.send(makeMessage(SM_DEALCHGGOLD_FAIL, { recog: d.gold, param: loWord(p.gold), tag: hiWord(p.gold) }));
    return;
  }
  if (gold < 0 || pd.confirmed || p.gold + d.gold < gold) {
    p.send(makeMessage(SM_DEALCHGGOLD_FAIL, { recog: d.gold, param: loWord(p.gold), tag: hiWord(p.gold) }));
    return;
  }

  p.gold = p.gold + d.gold - gold;
  d.gold = gold;
  d.confirmed = false;
  pd.confirmed = false;
  d.lastChangeAt = now;
  pd.lastChangeAt = now;
  p.send(makeMessage(SM_DEALCHGGOLD_OK, { recog: d.gold, param: loWord(p.gold), tag: hiWord(p.gold) }));
  d.partner.send(makeMessage(SM_DEALREMOTECHGGOLD, { recog: d.gold }));
}

function returnEscrow(p: Player, d: DealState): void {
  for (const ui of d.items) {
    p.bag.push(ui);
    const m = addItemMessage(p, ui);
    if (m) p.send(m);
  }
  if (d.items.length > 0) weightChanged(p);
  if (d.gold > 0) {
    p.gold += d.gold;
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
  }
  p.send(makeMessage(SM_DEALCANCEL));
}

/** Cancels any active trade for `p` and returns escrowed items and gold cleanly to both players. */
export function clientCancelDeal(_ctx: GameContext, p: Player): void {
  const d = deals.get(p);
  if (!d) return;
  const partner = d.partner;
  const pd = deals.get(partner);
  deals.delete(p);
  deals.delete(partner);
  returnEscrow(p, d);
  if (pd) returnEscrow(partner, pd);
}

/** Cancels active deal if players stopped facing each other or one died/left. */
export function checkDealProximity(ctx: GameContext, p: Player): void {
  const d = deals.get(p);
  if (!d) return;
  if (!facingEachOther(p, d.partner)) clientCancelDeal(ctx, p);
}

/** ObjBase.pas:17827-17990 CM_DEALEND: 1 s anti-scam delay guard + capacity checks + atomic swap. */
export function clientDealEnd(ctx: GameContext, p: Player, now: number): void {
  const d = deals.get(p);
  const pd = d ? deals.get(d.partner) : undefined;
  if (!d || !pd) return;

  d.confirmed = true;
  if (now - d.lastChangeAt < DEAL_OK_DELAY_MS || now - pd.lastChangeAt < DEAL_OK_DELAY_MS) {
    sysMessage(p, '点击确认过快，交易已取消。');
    clientCancelDeal(ctx, p);
    return;
  }
  if (!pd.confirmed) {
    sysMessage(p, '已确认交易，等待对方确认。');
    sysMessage(d.partner, '对方已确认交易。');
    return;
  }

  const partner = d.partner;
  const bagOkA = p.bag.length + pd.items.length <= MAX_BAG_ITEMS;
  const bagOkB = partner.bag.length + d.items.length <= MAX_BAG_ITEMS;
  const goldOkA = p.gold + pd.gold <= HUMAN_MAX_GOLD;
  const goldOkB = partner.gold + d.gold <= HUMAN_MAX_GOLD;
  if (!bagOkA || !bagOkB || !goldOkA || !goldOkB) {
    if (!bagOkA || !goldOkA) sysMessage(p, !bagOkA ? '背包空间不足。' : '金币超出上限。');
    if (!bagOkB || !goldOkB) sysMessage(partner, !bagOkB ? '背包空间不足。' : '金币超出上限。');
    clientCancelDeal(ctx, p);
    return;
  }

  deals.delete(p);
  deals.delete(partner);

  const deliver = (receiver: Player, incoming: readonly UserItem[], gold: number): void => {
    for (const ui of incoming) {
      receiver.bag.push(ui);
      const m = addItemMessage(receiver, ui);
      if (m) receiver.send(m);
    }
    if (gold > 0) {
      receiver.gold += gold;
      receiver.send(makeMessage(SM_GOLDCHANGED, { recog: receiver.gold }));
    }
    if (incoming.length > 0) weightChanged(receiver);
    receiver.send(makeMessage(SM_DEALSUCCESS));
    sysMessage(receiver, '交易成功...');
  };

  deliver(p, pd.items, pd.gold);
  deliver(partner, d.items, d.gold);
  (ctx as DealContext).onDealComplete?.(p, partner);
}
