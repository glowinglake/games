// Not Delphi (the user's wish): more drops from low and mid level monsters. Applied once to the MonItems lines when
// the game data loads, so the drop roll (rollMonItems), the bots' drop value and every player see the same table.
// - Item chance: low monsters x2, mid x1.5 (a line N/M becomes N/(M / x), never above always).
// - HP/MP potions: low x3, mid x2; a monster with no potion line gets one 金创药 and one 魔法药 line
//   (小量 for low, 中量 for mid).
// - Gold: low x2, mid x1.5 (the line's count; the chance is the item chance).
// - Gold: then x3 for every monster with exp (GOLD_X; 100x, then 10x, then 3x by user decision 2026-12-03).
// - Gear (user decision 2026-12-03, for players and bots alike: well geared bots within hours): weapon, armour,
//   helmet and jewellery lines of monsters above MID_MONSTER_MAX and of every boss x4 (GEAR_DROP.high), the top
//   weapons (屠龙, 龙纹剑, 嗜魂法杖 ...: level 40+) x2.5 only (GEAR_DROP.top), so they stay rare.
import { itemType, type StdItem } from '@mir2/shared/game/items';
import type { MonItem } from '@mir2/shared/game/spawns';

/** Monsters up to this level are low level. */
export const LOW_MONSTER_MAX = 20;
/** Monsters above LOW_MONSTER_MAX up to this level are mid level. */
export const MID_MONSTER_MAX = 40;

interface Boost {
  item: number;
  potion: number;
  gold: number;
  /** The potion lines a monster without one gets. */
  extra: readonly MonItem[];
}

const LOW: Boost = {
  item: 2,
  potion: 3,
  gold: 2,
  extra: [
    { selPoint: 0, maxPoint: 30, name: '金创药(小量)', count: 1 },
    { selPoint: 0, maxPoint: 40, name: '魔法药(小量)', count: 1 },
  ],
};
const MID: Boost = {
  item: 1.5,
  potion: 2,
  gold: 1.5,
  extra: [
    { selPoint: 0, maxPoint: 40, name: '金创药(中量)', count: 1 },
    { selPoint: 0, maxPoint: 50, name: '魔法药(中量)', count: 1 },
  ],
};

const POTION = /金创药|魔法药|太阳水|万年雪霜|疗伤药/;
const GOLD_NAME = '金币';
/** Every monster's gold line count is multiplied by this (on top of the low and mid boosts). */
export const GOLD_X = 3;

const boostOf = (level: number): Boost | null => (level <= LOW_MONSTER_MAX ? LOW : level <= MID_MONSTER_MAX ? MID : null);

/** Gear drop factors (all tuning here): high-level monster and boss gear, and the top weapons. */
export const GEAR_DROP = { high: 4, top: 2.5 };
/** A weapon with this level need or more is a top item (GEAR_DROP.top). */
export const TOP_WEAPON_LEVEL = 40;

/** A top weapon (屠龙, 龙纹剑, 嗜魂法杖 ...): a weapon with a level need (need 0) of TOP_WEAPON_LEVEL or more. */
export function isTopWeapon(std: Pick<StdItem, 'stdMode' | 'need' | 'needLevel'> | undefined): boolean {
  return !!std && itemType(std.stdMode) === 'weapon' && std.need === 0 && std.needLevel >= TOP_WEAPON_LEVEL;
}

/** Not Delphi (bot panel 稀有, user decision 2026-12-05): a price from which a weapon, jewelry or helmet is rare. */
export const RARE_PRICE = 20_000;
/** Rare item groups for the bot panel's world count. */
export type RareKind = 'top' | 'weapon' | 'gear40' | 'jewelry';

/**
 * The rare group of an item, or null: 'top' a top weapon (isTopWeapon); 'weapon' another weapon of RARE_PRICE or more;
 * 'gear40' armor or jewelry with a level need (need 0) of TOP_WEAPON_LEVEL or more; 'jewelry' other jewelry and
 * helmets of RARE_PRICE or more (圣战/法神/天尊, 麻痹戒指, 护身戒指 ...).
 */
export function rareKind(std: Pick<StdItem, 'stdMode' | 'need' | 'needLevel' | 'price'> | undefined): RareKind | null {
  if (!std) return null;
  const t = itemType(std.stdMode);
  if (t === 'weapon') return isTopWeapon(std) ? 'top' : std.price >= RARE_PRICE ? 'weapon' : null;
  if (t !== 'armor' && t !== 'accessory') return null;
  if (std.need === 0 && std.needLevel >= TOP_WEAPON_LEVEL) return 'gear40';
  return t === 'accessory' && std.price >= RARE_PRICE ? 'jewelry' : null;
}

/** The gear factor of a drop line's item (1 = no gear: potions, books, gold, others). */
function gearFactor(std: StdItem | undefined): number {
  if (!std || itemType(std.stdMode) === 'etc') return 1;
  return isTopWeapon(std) ? GEAR_DROP.top : GEAR_DROP.high;
}

/** The chance (selPoint + 1) / maxPoint times `x`, as a new maxPoint (at least selPoint + 1 = always). */
function moreOften(l: MonItem, x: number): MonItem {
  return { ...l, maxPoint: Math.max(l.selPoint + 1, Math.round(l.maxPoint / x)) };
}

/**
 * The drop lines of a monster of `level` with the boost. Monsters above MID_MONSTER_MAX keep their other lines.
 * `std` finds a line's item (for the gear boost); `boss` = a boss (BOSS_NAMES) of any level.
 */
export function boostMonItems(
  lines: readonly MonItem[], level: number, std: (name: string) => StdItem | undefined = () => undefined, boss = false,
): MonItem[] {
  const b = boostOf(level);
  if (!b || boss) {
    return lines.map((l) => {
      if (l.name === GOLD_NAME) return { ...l, count: l.count * GOLD_X };
      const g = gearFactor(std(l.name));
      // A low or mid boss: the larger of its band's item factor and the gear factor.
      return g > 1 ? moreOften(l, Math.max(g, b?.item ?? 1)) : b ? moreOften(l, POTION.test(l.name) ? b.potion : b.item) : l;
    });
  }
  const out = lines.map((l) => {
    if (l.name === GOLD_NAME) return { ...moreOften(l, b.item), count: Math.round(l.count * b.gold * GOLD_X) };
    return moreOften(l, POTION.test(l.name) ? b.potion : b.item);
  });
  if (!lines.some((l) => POTION.test(l.name))) out.push(...b.extra);
  return out;
}
