// Worn items on the server: TPlayObject.ClientTakeOnItems / ClientTakeOffItems (ObjBase.pas:17072-17298) and the
// messages about worn items (SM_SENDUSEITEMS, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_FEATURECHANGED).
// Message order: the Delphi server sends SM_ADDITEM and SM_TAKEON_OK/SM_TAKEOFF_OK at once (SendSocket) and the
// queued RM_* (weight, status, ability, feature) on its next Operate pass; we keep that order.
import { checkTakeOn, checkUserItems, MAX_BAG_ITEMS, USE_ITEM_SLOTS } from '@mir2/shared/game/items';
import { encodeClientItem, encodeUseItems, encodeUserState, type UseItem } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ADDITEM, SM_FEATURECHANGED, SM_SENDUSERSTATE, SM_SENDUSEITEMS, SM_TAKEOFF_FAIL, SM_TAKEOFF_OK, SM_TAKEON_FAIL,
  SM_TAKEON_OK, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import type { UserItem } from '@mir2/shared/game/spawns';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import { abilityMessage, subAbilityMessage } from './death';
import { charStatusMessage } from './status';
import { sysMessage, toClientItem } from './drops';
import type { Player } from './player';

/** M2Share.pas g_sCanotTakeOffItem: a locked item cannot be taken off. */
export const MSG_CANNOT_TAKE_OFF = '无法取下物品！！！';

function wornList(p: Player): UseItem[] {
  const list: UseItem[] = [];
  p.useItems.forEach((u, slot) => {
    const std = u ? p.stdItem(u.index) : undefined;
    if (u && std) list.push({ slot, item: toClientItem(std, u) });
  });
  return list;
}

/**
 * SM_SENDUSERSTATE (ClientQueryUserState, ObjBase.pas:15979-16057): the look, name, name colour (as the viewer sees
 * it), guild and rank name, and worn items of `target`.
 */
export function userStateMessage(target: Player, nameColor: number, guild: { guildName: string; rankName: string }): GameMessage {
  return makeMessage(SM_SENDUSERSTATE, {}, encodeUserState({
    feature: target.feature(), name: target.name, nameColor, guildName: guild.guildName, rankName: guild.rankName,
    useItems: wornList(target),
  }));
}

/** SM_SENDUSEITEMS (ObjBase.pas:16915-16965): every worn item with its slot. */
export function useItemsMessage(p: Player): GameMessage {
  const list: UseItem[] = [];
  p.useItems.forEach((u, slot) => {
    const std = u ? p.stdItem(u.index) : undefined;
    if (u && std) list.push({ slot, item: toClientItem(std, u) });
  });
  return makeMessage(SM_SENDUSEITEMS, {}, encodeUseItems(list));
}

/** RM_WEIGHTCHANGED -> SM_WEIGHTCHANGED (ObjBase.pas:5765-5773): Recog bag weight, Param wear weight, Tag hand weight. */
export function weightChangedMessage(p: Player): GameMessage {
  return makeMessage(SM_WEIGHTCHANGED, { recog: p.weight, param: p.wearWeight, tag: p.handWeight });
}

/** TBaseObject.WeightChanged (ObjBase.pas:21521-21525): recompute the bag weight and tell the client. */
export function weightChanged(p: Player): void {
  p.weight = p.bagWeight();
  p.send(weightChangedMessage(p));
}

/**
 * RM_CHARSTATUSCHANGED -> SM_CHARSTATUSCHANGED to the player itself (RecalcAbilitys SendUpdateMsg, ObjBase.pas:3496-3499):
 * status.ts builds it (Recog id, Param/Tag lo/hi of m_nCharStatus, Series = m_nHitSpeed for CanNextHit).
 */
export { charStatusMessage } from './status';

/**
 * RM_FEATURECHANGED -> SM_FEATURECHANGED (ObjBase.pas:20134-20137, 5775-5782): Recog id, Param/Tag lo/hi of the feature,
 * Series = FeatureEx (0: no horse, no dress effect).
 */
export function featureChangedMessage(p: Player): GameMessage {
  const f = p.feature();
  return makeMessage(SM_FEATURECHANGED, { recog: p.id, param: loWord(f), tag: hiWord(f), series: 0 });
}

/** SendAddItem (ObjBase.pas:2094-2147): SM_ADDITEM with one item. */
export function addItemMessage(p: Player, u: UserItem): GameMessage | null {
  const std = p.stdItem(u.index);
  return std ? makeMessage(SM_ADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, u))) : null;
}

/** The queued part after an equipment change: RecalcAbilitys, RM_ABILITY, RM_SUBABILITY, FeatureChanged. */
function afterEquipmentChange(ctx: GameContext, p: Player, weight: boolean): void {
  p.recalcAbility();
  if (weight) p.send(weightChangedMessage(p));
  p.send(charStatusMessage(p));
  p.send(abilityMessage(p));
  p.send(subAbilityMessage(p));
  ctx.sendRef(p, featureChangedMessage(p), true);
}

/**
 * ObjBase.pas:17086-17160 old-item lock: a worn item with Reserved bit 2 (unless the unlock potion was drunk) or bit 4
 * cannot come off (btValue[7] locks need upgrades, InDisableTakeOffList is empty in GeeM2).
 */
function locked(p: Player, u: UserItem): boolean {
  const std = p.stdItem(u.index);
  if (!std) return false;
  return (!p.unlockDrug && (std.reserved & 2) !== 0) || (std.reserved & 4) !== 0;
}

/**
 * ObjBase.pas:17072-17219 ClientTakeOnItems. The bag item must match MakeIndex and the name (without case). Codes:
 * 0 = no such item, -1 = wrong slot (CheckUserItems) or a requirement fails (CheckTakeOnItems sends the red text),
 * -4 = the worn item is locked. On success the old item goes back to the bag (SM_ADDITEM), then SM_TAKEON_OK
 * (Recog = feature), then the new stats and SM_FEATURECHANGED to everyone in view.
 */
export function clientTakeOnItems(ctx: GameContext, p: Player, where: number, makeIndex: number, name: string): void {
  if (p.death) {
    p.send(makeMessage(SM_TAKEON_FAIL, { recog: -1 }));
    return;
  }
  let code = 0;
  const i = p.bag.findIndex((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === name.toLowerCase());
  const item = i >= 0 ? p.bag[i] : null;
  const std = item ? p.stdItem(item.index) : undefined;
  if (item && std) {
    if (where < USE_ITEM_SLOTS && checkUserItems(where, std.stdMode)) {
      const refusal = checkTakeOn(where, std, {
        sex: p.sex, job: p.job, level: p.level, dc: p.dc, mc: p.mc, sc: p.sc, maxHandWeight: p.maxHandWeight,
        maxWearWeight: p.maxWearWeight, wornWeights: p.useItems.map((u) => (u ? (p.stdItem(u.index)?.weight ?? 0) : 0)),
      });
      if (refusal !== null) {
        if (refusal !== '') sysMessage(p, refusal);
        code = -1;
      } else {
        const old = p.useItems[where];
        if (old && locked(p, old)) {
          sysMessage(p, MSG_CANNOT_TAKE_OFF);
          p.send(makeMessage(SM_TAKEON_FAIL, { recog: -4 }));
          return;
        }
        p.useItems[where] = item;
        p.bag.splice(i, 1);
        if (old) {
          p.bag.push(old);
          const add = addItemMessage(p, old);
          if (add) p.send(add);
        }
        p.send(makeMessage(SM_TAKEON_OK, { recog: p.feature() | 0, param: 0 }));
        afterEquipmentChange(ctx, p, old !== null);
        return;
      }
    } else {
      code = -1;
    }
  }
  p.send(makeMessage(SM_TAKEON_FAIL, { recog: code }));
}

/**
 * ObjBase.pas:17221-17298 ClientTakeOffItems. Codes: -1 = slot >= 13, -2 = empty slot, 0 = MakeIndex or name do not
 * match, -4 = locked, -3 = bag full. On success: SM_ADDITEM, SM_TAKEOFF_OK (Recog = feature), then the weight, the new
 * stats and SM_FEATURECHANGED.
 */
export function clientTakeOffItems(ctx: GameContext, p: Player, where: number, makeIndex: number, name: string): void {
  const fail = (code: number): void => p.send(makeMessage(SM_TAKEOFF_FAIL, { recog: code }));
  if (p.death) return fail(-1);
  if (where >= USE_ITEM_SLOTS) return fail(-1);
  const u = p.useItems[where];
  if (!u) return fail(-2);
  if (u.makeIndex !== makeIndex) return fail(0);
  if (locked(p, u)) {
    sysMessage(p, MSG_CANNOT_TAKE_OFF);
    return fail(-4);
  }
  if (p.stdItem(u.index)?.name.toLowerCase() !== name.toLowerCase()) return fail(0);
  if (p.bag.length >= MAX_BAG_ITEMS) return fail(-3);
  p.bag.push(u);
  p.useItems[where] = null;
  const add = addItemMessage(p, u);
  if (add) p.send(add);
  p.send(makeMessage(SM_TAKEOFF_OK, { recog: p.feature() | 0, param: 0 }));
  afterEquipmentChange(ctx, p, true);
}
