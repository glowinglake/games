// 武器修炼: ObjNpc.pas:1034-1228 TMerchant.UpgradeWapon, 1230-1395 GetBackupgWeapon, and ObjBase.pas:18700-18760
// CheckWeaponUpgrade (the first hit after the get-back applies the result or breaks the weapon).
// Not Delphi: the NPC's list of weapons is kept in SQLite (Delphi: a file per NPC, SaveUpgradingList), and the
// one-hour wait uses wall-clock time so it survives a restart (Delphi: GetTickCount).
import { MAX_BAG_ITEMS, U_WEAPON, itemType, withAddValues, type StdItem } from '@mir2/shared/game/items';
import type { UserItem } from '@mir2/shared/game/spawns';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_BREAKWEAPON, SM_DELITEMS, SM_GOLDCHANGED } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import type { GameContext } from './context';
import { abilityMessage } from './death';
import { sysMessage } from './drops';
import { addItemMessage, featureChangedMessage, useItemsMessage, weightChanged } from './equipment';
import type { Npc } from './npc';
import type { Player } from './player';

/** g_Config (M2Share.pas:1624-1741). */
export const UPGRADE_WEAPON_PRICE = 10_000;
export const UPGRADE_GET_BACK_MS = 60 * 60 * 1000;
export const UPGRADE_EXPIRE_DAYS = 8;
export const UPGRADE_WEAPON_MAX_POINT = 20;
export const UPGRADE_RATE = 100;
export const UPGRADE_TWO_POINT_RATE = 30;
export const UPGRADE_THREE_POINT_RATE = 200;
export const BLACK_STONE = '黑铁矿石';
/** M2Share.pas BODYLUCKUNIT: m_nBodyLuckLevel = Trunc(m_dBodyLuck / BODYLUCKUNIT), -10..5 (ObjBase.pas AddBodyLuck). */
const BODY_LUCK_UNIT = 5000;
/** M2Share.pas:2968-2969 (the source text is garbled: these are close Chinese texts). */
export const MSG_WEAPON_BROKE = '你的武器损坏了.';
export const MSG_WEAPON_REFINED = '武器升级成功!';

/** ObjNpc.pas script labels (M2Share.pas:1044-1052). */
export const L_UPGRADE_ING = '~@upgradenow_ing';
export const L_UPGRADE_OK = '~@upgradenow_ok';
export const L_UPGRADE_FAIL = '~@upgradenow_fail';
export const L_GETBACK_OK = '~@getbackupgnow_ok';
export const L_GETBACK_FAIL = '~@getbackupgnow_fail';
export const L_GETBACK_ING = '~@getbackupgnow_ing';
export const L_GETBACK_BAGFULL = '~@getbackupgnow_bagfull';

/** TUpgradeInfo (ObjNpc.pas): the weapon the NPC keeps for one player. */
export interface UpgradeRecord {
  /** `${script}-${map}` of the NPC (Delphi SaveUpgradingList file name). */
  npcKey: string;
  owner: string;
  item: UserItem;
  dc: number;
  sc: number;
  mc: number;
  dura: number;
  /** Wall-clock ms when the weapon was given (dtTime / dwGetBackTick). */
  startedAt: number;
}

export interface UpgradeStore {
  find(npcKey: string, owner: string): UpgradeRecord | undefined;
  save(r: UpgradeRecord): void;
  remove(npcKey: string, owner: string): void;
}

export interface UpgradeHost {
  store: UpgradeStore;
  /** Wall-clock ms. */
  wallNow(): number;
  /** TNormNpc.GotoLable for the answer labels. */
  gotoLabel(npc: Npc, p: Player, label: string): void;
  /** Saves the player at once, so the weapon is never in both the player's row and the NPC's list after a crash. */
  savePlayer(p: Player): void;
  /** Castle tax on the price (ObjNpc.pas:1167-1177). */
  onIncome?(npc: Npc, amount: number): void;
}

/** In-memory store (tests, a world without a database). */
export function memoryUpgradeStore(): UpgradeStore {
  const m = new Map<string, UpgradeRecord>();
  const k = (npcKey: string, owner: string): string => `${npcKey.toLowerCase()}\u0000${owner.toLowerCase()}`;
  return {
    find: (npcKey, owner) => m.get(k(npcKey, owner)),
    save: (r) => { m.set(k(r.npcKey, r.owner), r); },
    remove: (npcKey, owner) => { m.delete(k(npcKey, owner)); },
  };
}

/** The SQLite store; a record older than UPGRADE_EXPIRE_DAYS is dropped when read (ObjNpc.pas:1781, weapon lost). */
export function dbUpgradeStore(
  db: { getUpgrade(k: string, o: string): UpgradeRecord | undefined; saveUpgrade(r: UpgradeRecord): void; deleteUpgrade(k: string, o: string): void },
  wallNow: () => number,
): UpgradeStore {
  return {
    find: (npcKey, owner) => {
      const r = db.getUpgrade(npcKey, owner);
      if (r && wallNow() - r.startedAt >= UPGRADE_EXPIRE_DAYS * 86_400_000) {
        db.deleteUpgrade(npcKey, owner);
        return undefined;
      }
      return r;
    },
    save: (r) => db.saveUpgrade(r),
    remove: (npcKey, owner) => db.deleteUpgrade(npcKey, owner),
  };
}

export function npcKeyOf(npc: Npc & { scriptKey?: string }): string {
  return npc.scriptKey ?? `${npc.name}-${npc.envir.name}`;
}

function bodyLuckLevel(p: Player): number {
  return Math.max(-10, Math.min(5, Math.trunc(p.bodyLuck / BODY_LUCK_UNIT)));
}

const sumRange = (lo: number, hi: number): number => lo + hi;

/**
 * ObjNpc.pas:1035-1158 sub_4A0218: eats every 黑铁矿石 and every accessory (StdMode 19-26) in the bag. DC/SC/MC
 * from the best two accessories (StdMode 19-26), Dura from the best five 黑铁矿石 purity (Dura / 1000).
 */
export function consumeMaterials(p: Player): { dc: number; sc: number; mc: number; dura: number } {
  const best = { dc: [0, 0], sc: [0, 0], mc: [0, 0] };
  const push = (b: number[], v: number): void => {
    if (b[0] < v) { b[1] = b[0]; b[0] = v; } else if (b[1] < v) b[1] = v;
  };
  const stones: number[] = [];
  const gone: string[] = [];
  for (let i = p.bag.length - 1; i >= 0; i--) {
    const ui = p.bag[i];
    const std = p.stdItem(ui.index);
    if (!std) continue;
    if (std.name === BLACK_STONE) {
      stones.push(Math.round(ui.dura / 1000));
    } else if (itemType(std.stdMode) === 'accessory') {
      // IsAccessory = ITEM_ACCESSORY (helmets too): all are eaten; only StdMode 19-26 give points.
      if (std.stdMode >= 19 && std.stdMode <= 26 && std.stdMode !== 25) {
        const s: StdItem = ui.values ? withAddValues(std, ui.values) : std;
        const extra = std.stdMode === 24 || std.stdMode === 26 ? 1 : 0;
        push(best.dc, sumRange(s.dc, s.dc2) + extra);
        push(best.sc, sumRange(s.sc, s.sc2) + extra);
        push(best.mc, sumRange(s.mc, s.mc2) + extra);
      } else {
        push(best.dc, 0); push(best.sc, 0); push(best.mc, 0);
      }
    } else {
      continue;
    }
    gone.push(`${std.name}/${ui.makeIndex}`);
    p.bag.splice(i, 1);
  }
  stones.sort((a, b) => b - a);
  const top = stones.slice(0, 5);
  const n = top.length;
  const total = top.reduce((a, b) => a + b, 0);
  // Round(_MIN(5, n) + _MIN(5, n) * ((nDura / n) / 5)); n >= 1 here (a 黑铁矿石 is required).
  const dura = n === 0 ? 0 : Math.round(Math.min(5, n) + Math.min(5, n) * ((total / n) / 5));
  if (gone.length > 0) {
    p.send(makeMessage(SM_DELITEMS, { series: gone.length }, encodeString(gone.join('/') + '/')));
    weightChanged(p);
  }
  const bt = (b: number[]): number => (Math.trunc(b[0] / 5) + Math.trunc(b[1] / 3)) & 0xff;
  return { dc: bt(best.dc), sc: bt(best.sc), mc: bt(best.mc), dura: dura & 0xff };
}

/** ObjNpc.pas:1160-1228 TMerchant.UpgradeWapon (`@upgradenow`). */
export function upgradeWeapon(ctx: GameContext, host: UpgradeHost, npc: Npc, p: Player): void {
  const key = npcKeyOf(npc);
  if (host.store.find(key, p.name)) {
    host.gotoLabel(npc, p, L_UPGRADE_ING);
    return;
  }
  const weapon = p.useItems[U_WEAPON];
  const hasStone = p.bag.some((ui) => p.stdItem(ui.index)?.name === BLACK_STONE);
  if (!weapon || p.gold < UPGRADE_WEAPON_PRICE || !hasStone) {
    host.gotoLabel(npc, p, L_UPGRADE_FAIL);
    return;
  }
  p.gold -= UPGRADE_WEAPON_PRICE;
  host.onIncome?.(npc, UPGRADE_WEAPON_PRICE);
  p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
  const name = p.stdItem(weapon.index)?.name ?? '';
  p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${name}/${weapon.makeIndex}/`)));
  p.useItems[U_WEAPON] = null;
  p.recalcAbility();
  ctx.sendRef(p, featureChangedMessage(p), true);
  p.send(abilityMessage(p));
  const m = consumeMaterials(p);
  host.store.save({ npcKey: key, owner: p.name, item: { ...weapon }, ...m, startedAt: host.wallNow() });
  host.savePlayer(p);
  host.gotoLabel(npc, p, L_UPGRADE_OK);
}

/** ObjNpc.pas:1230-1395 TMerchant.GetBackupgWeapon (`@getbackupgnow`). */
export function getBackUpgradedWeapon(ctx: GameContext, host: UpgradeHost, npc: Npc, p: Player): void {
  if (p.bag.length >= MAX_BAG_ITEMS) {
    host.gotoLabel(npc, p, L_GETBACK_BAGFULL);
    return;
  }
  const key = npcKeyOf(npc);
  const rec = host.store.find(key, p.name);
  if (!rec) {
    host.gotoLabel(npc, p, L_GETBACK_FAIL);
    return;
  }
  if (host.wallNow() - rec.startedAt <= UPGRADE_GET_BACK_MS) {
    host.gotoLabel(npc, p, L_GETBACK_ING);
    return;
  }
  host.store.remove(key, p.name);
  const item = rollUpgrade(ctx, rec, bodyLuckLevel(p));
  p.bag.push(item);
  const add = addItemMessage(p, item);
  if (add) p.send(add);
  weightChanged(p);
  host.savePlayer(p);
  host.gotoLabel(npc, p, L_GETBACK_OK);
}

/** ObjNpc.pas:1267-1362: the durability change and btValue[10] (10..12 DC, 20..22 MC, 30..32 SC, 1 = will break). */
export function rollUpgrade(ctx: GameContext, rec: UpgradeRecord, luckLevel: number): UserItem {
  const it: UserItem = { ...rec.item, values: [...(rec.item.values ?? new Array<number>(14).fill(0))] };
  while (it.values!.length < 14) it.values!.push(0);
  const v = it.values!;
  const r = ctx.rng;
  if (rec.dura <= 8) {
    it.duraMax = it.duraMax > 3000 ? it.duraMax - 3000 : it.duraMax >> 1;
    if (it.dura > it.duraMax) it.dura = it.duraMax;
  } else if (rec.dura <= 15) {
    if (r.random(rec.dura) < 6) {
      if (it.duraMax > 1000) it.duraMax -= 1000;
      if (it.dura > it.duraMax) it.dura = it.duraMax;
    }
  } else if (rec.dura >= 18) {
    const k = r.random(rec.dura - 18);
    if (k >= 1 && k <= 4) it.duraMax += 1000;
    else if (k >= 5 && k <= 7) it.duraMax += 2000;
    else if (k >= 8) it.duraMax += 4000;
  }
  it.duraMax = Math.min(65535, it.duraMax);
  const tie = rec.dc === rec.mc && rec.mc === rec.sc ? r.random(3) : -1;
  const chance = (pts: number): number => {
    const n = Math.min(11, pts);
    return Math.min(85, n * 8 - n + 10 + (v[3] ?? 0) - (v[4] ?? 0) + luckLevel);
  };
  const roll = (pts: number, base: number): void => {
    const n10 = chance(pts);
    if (r.random(UPGRADE_RATE) < n10) {
      v[10] = base;
      if (n10 > 63 && r.random(UPGRADE_TWO_POINT_RATE) === 0) v[10] = base + 1;
      if (n10 > 79 && r.random(UPGRADE_THREE_POINT_RATE) === 0) v[10] = base + 2;
    } else {
      v[10] = 1;
    }
  };
  if ((rec.dc >= rec.mc && rec.dc >= rec.sc) || tie === 0) roll(rec.dc, 10);
  if ((rec.mc >= rec.dc && rec.mc >= rec.sc) || tie === 1) roll(rec.mc, 20);
  // Delphi bug kept: the SC branch reads btMc (ObjNpc.pas:1345 n90 := _MIN(11, UpgradeInfo.btMc)).
  if ((rec.sc >= rec.mc && rec.sc >= rec.dc) || tie === 2) roll(rec.mc, 30);
  return it;
}

/**
 * ObjBase.pas:18700-18760 CheckWeaponUpgrade (from AttackDir when there is a target and a weapon): btValue[10]
 * adds +1..+3 DC / MC / SC, or the weapon breaks (1, or DC+MC+SC already at UPGRADE_WEAPON_MAX_POINT).
 */
export function checkWeaponUpgrade(ctx: GameContext, p: Player): void {
  const w = p.useItems[U_WEAPON];
  if (!w?.values || !w.values[10]) return;
  const v = w.values.slice();
  const flag = v[10];
  let broke = false;
  if ((v[0] ?? 0) + (v[1] ?? 0) + (v[2] ?? 0) < UPGRADE_WEAPON_MAX_POINT) {
    if (flag === 1) broke = true;
    else if (flag >= 10 && flag <= 13) v[0] += flag - 9;
    else if (flag >= 20 && flag <= 23) v[1] += flag - 19;
    else if (flag >= 30 && flag <= 33) v[2] += flag - 29;
  } else {
    broke = true;
  }
  v[10] = 0;
  const name = p.stdItem(w.index)?.name ?? '';
  if (broke) {
    p.useItems[U_WEAPON] = null;
    sysMessage(p, MSG_WEAPON_BROKE);
    p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${name}/${w.makeIndex}/`)));
    ctx.sendRef(p, makeMessage(SM_BREAKWEAPON, { recog: p.id }), true);
    p.recalcAbility();
    ctx.sendRef(p, featureChangedMessage(p), true);
  } else {
    p.useItems[U_WEAPON] = { ...w, values: v };
    sysMessage(p, MSG_WEAPON_REFINED);
    p.recalcAbility();
    p.send(useItemsMessage(p));
  }
  p.send(abilityMessage(p));
}
