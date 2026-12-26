// Not Delphi: what an AI warrior wears, buys, keeps and sells. An item is better when the warrior's abilities with it
// (RecalcAbilitys, shared/game/items.ts) give a higher `power`.
import {
  checkTakeOn, checkUserItems, recalcAbility, U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RINGL, U_RINGR,
  U_WEAPON, type Abilities, type StdItem, type WornItem,
} from '@mir2/shared/game/items';
import type { UserItem } from '@mir2/shared/game/spawns';
import type { Player } from '../game/player';

/** The slots a warrior bot fills (no candle, no amulet). */
export const BOT_SLOTS = [U_WEAPON, U_DRESS, U_HELMET, U_NECKLACE, U_ARMRINGL, U_ARMRINGR, U_RINGL, U_RINGR] as const;

/**
 * How strong a bot is: its attack stat counts most (DC for a warrior, MC for a wizard, SC for a taoist), then defence,
 * magic defence, accuracy, agility and attack speed.
 */
export function power(a: Abilities, job = 0): number {
  const avg = (r: { lo: number; hi: number }): number => (r.lo + r.hi) / 2;
  const attack = job === 1 ? avg(a.mc) * 3 + avg(a.dc) * 0.5 : job === 2 ? avg(a.sc) * 3 + avg(a.dc) : avg(a.dc) * 3;
  return attack + avg(a.ac) * 1.5 + avg(a.mac) + a.hitPoint * 0.5 + a.speedPoint * 0.3 + a.hitSpeed * (job === 0 ? 0.5 : 0.1)
    + a.maxHp * 0.02 + a.maxMp * (job === 0 ? 0 : 0.02) + a.luck * 0.5;
}

function wornList(p: Player): (WornItem | null)[] {
  return p.useItems.map((u) => {
    const std = u ? p.stdItem(u.index) : undefined;
    return u && std ? { std, dura: u.dura, ...(u.values ? { values: u.values } : {}) } : null;
  });
}

/** Number of individual items unpacked from one StdMode 31 (AniCount 0) bundle (consume.ts unbindBundle). */
export const BUNDLE_SIZE = 6;

/** Is this a MP potion (StdMode 0, Shape 0 or 1, with MAC = MP and no HP)? */
export function isMpPotion(std: StdItem): boolean {
  return std.stdMode === 0 && (std.shape === 0 || std.shape === 1) && std.mac > 0 && std.ac === 0;
}

/** Is this a taoist amulet (护身符: StdMode 25, Shape 5)? */
export function isAmulet(std: StdItem): boolean {
  return std.stdMode === 25 && std.shape === 5;
}

/** Is this a HP potion (StdMode 0, Shape 0 over time or 1 at once, with AC = HP)? */
export function isHpPotion(std: StdItem): boolean {
  return std.stdMode === 0 && (std.shape === 0 || std.shape === 1) && std.ac > 0;
}

/** The inner StdItem produced when unbinding a StdMode 31 (AniCount 0) bundle, or undefined if not an unbindable bundle. */
export function unbindTarget(
  std: StdItem,
  unbind?: ReadonlyMap<number, string>,
  stdItems?: ReadonlyMap<string, StdItem>,
): StdItem | undefined {
  if (std.stdMode !== 31 || std.aniCount !== 0 || !unbind || !stdItems) return undefined;
  const name = unbind.get(std.shape);
  return name ? stdItems.get(name) : undefined;
}

/** Is this an unbindable HP potion bundle (金创药(小/中/特/巨)包, 超级金创药)? */
export function isHpBundle(
  std: StdItem,
  unbind?: ReadonlyMap<number, string>,
  stdItems?: ReadonlyMap<string, StdItem>,
): boolean {
  const inner = unbindTarget(std, unbind, stdItems);
  return inner !== undefined && isHpPotion(inner) && inner.shape === 0;
}

/** Is this an unbindable MP potion bundle (魔法药(小/中/特/巨)包, 超级魔法药)? */
export function isMpBundle(
  std: StdItem,
  unbind?: ReadonlyMap<number, string>,
  stdItems?: ReadonlyMap<string, StdItem>,
): boolean {
  const inner = unbindTarget(std, unbind, stdItems);
  return inner !== undefined && isMpPotion(inner) && inner.shape === 0;
}

/**
 * The best slot for `std` and how much power it adds there (null = cannot wear it or it is not better). A worn
 * item with Dura 0 counts as empty. The ring and bracelet pairs try both slots.
 */
export function upgradeFor(p: Player, std: StdItem, dura: number): { where: number; gain: number } | null {
  if (dura <= 0) return null;
  const worn = wornList(p);
  const base = power(recalcAbility(p.job, p.level, worn, 0), p.job);
  let best: { where: number; gain: number } | null = null;
  for (const where of BOT_SLOTS) {
    if (!checkUserItems(where, std.stdMode)) continue;
    const refusal = checkTakeOn(where, std, {
      sex: p.sex, job: p.job, level: p.level, dc: p.dc, mc: p.mc, sc: p.sc, maxHandWeight: p.maxHandWeight,
      maxWearWeight: p.maxWearWeight, wornWeights: worn.map((w, i) => (i === where ? 0 : (w?.std.weight ?? 0))),
    });
    if (refusal !== null) continue;
    const next = worn.slice();
    next[where] = { std, dura };
    const gain = power(recalcAbility(p.job, p.level, next, 0), p.job) - base;
    if (gain > 0.01 && (!best || gain > best.gain)) best = { where, gain };
  }
  return best;
}

/** Bag items to keep on a town trip: potions (up to `keep` of each kind), amulets for a taoist, skill books of its job
 * it may read, and gear it will wear. `kept` counts what is kept so far (the caller passes the same object). */
/** 地牢逃脱卷 (StdMode 3, Shape 1): back to the home map (consume.ts eatUseItems). */
export function isEscapeScroll(std: StdItem): boolean {
  return std.stdMode === 3 && std.shape === 1;
}

export interface BagKeep {
  hp: number;
  mp: number;
  scrolls: number;
  /** Optional cap on individual (non-bundle) HP bottles kept, so loose drops never fill the bag. */
  maxLooseHp?: number;
  /** Optional cap on individual (non-bundle) MP bottles kept, so loose drops never fill the bag. */
  maxLooseMp?: number;
}

export function keepInBag(
  p: Player,
  u: UserItem,
  kept: { hp: number; mp: number; amulets: number; scrolls: number; looseHp?: number; looseMp?: number; powders?: number },
  keep: BagKeep,
  readable: (name: string) => boolean,
  unbind?: ReadonlyMap<number, string>,
  stdItems?: ReadonlyMap<string, StdItem>,
): boolean {
  const std = p.stdItem(u.index);
  if (!std) return false;
  if (isHpBundle(std, unbind, stdItems)) {
    if (kept.hp >= keep.hp) return false;
    kept.hp += BUNDLE_SIZE;
    return true;
  }
  if (isMpBundle(std, unbind, stdItems)) {
    if (kept.mp >= keep.mp) return false;
    kept.mp += BUNDLE_SIZE;
    return true;
  }
  if (isHpPotion(std)) {
    const loose = kept.looseHp ?? 0;
    if (kept.hp >= keep.hp || (keep.maxLooseHp !== undefined && loose >= keep.maxLooseHp)) return false;
    kept.hp++;
    kept.looseHp = loose + 1;
    return true;
  }
  if (isMpPotion(std)) {
    const loose = kept.looseMp ?? 0;
    if (kept.mp >= keep.mp || (keep.maxLooseMp !== undefined && loose >= keep.maxLooseMp)) return false;
    kept.mp++;
    kept.looseMp = loose + 1;
    return true;
  }
  if (isEscapeScroll(std)) return kept.scrolls++ < keep.scrolls;
  if (isAmulet(std)) return p.job === 2 && kept.amulets++ < 5;
  // Poison powder for 施毒术 (StdMode 25, Shape 1 grey or 2 yellow): a taoist keeps 2.
  if (std.stdMode === 25 && (std.shape === 1 || std.shape === 2)) return p.job === 2 && (kept.powders = (kept.powders ?? 0) + 1) <= 2;
  if (std.stdMode === 4) return readable(std.name);
  return upgradeFor(p, std, u.dura) !== null;
}
