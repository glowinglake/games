// Items that are not in GeeM2's StdItems (not Delphi). They are added to the loaded items, so they work like any other
// item: bag, wear, durability, repair, sell, storage, save. The art reuses an existing Looks.

import type { StdItemDef } from './gameData';

export const VAMPIRE_BRACELET = '吸血手镯';
export const ESCAPE_STONE = '地牢逃脱石';

/** Idx far above the GeeM2 rows (highest 685). */
export const EXTRA_STD_ITEMS: readonly StdItemDef[] = [
  {
    // A bracelet (StdMode 26) with the 骑士手镯 icon and body art (Looks 209).
    index: 10001, name: VAMPIRE_BRACELET, stdMode: 26, shape: 0, weight: 1, aniCount: 0, source: 0, reserved: 0,
    looks: 209, duraMax: 7000, ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 1, dc2: 2, mc: 0, mc2: 0, sc: 0, sc2: 0,
    need: 0, needLevel: 30, price: 50_000,
  },
  {
    // A 传送石 (StdMode 2, Shape 3: shared/game/items.ts teleportStoneKind 'escape') with the 地牢逃脱卷 icon (Looks 408):
    // used without limit, stays in the bag, moves to a random cell of the home map.
    index: 10002, name: ESCAPE_STONE, stdMode: 2, shape: 3, weight: 1, aniCount: 0, source: 0, reserved: 0,
    looks: 408, duraMax: 1, ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0, dc2: 0, mc: 0, mc2: 0, sc: 0, sc2: 0,
    need: 0, needLevel: 0, price: 20_000,
  },
];

/** Worn item name -> percent of melee damage dealt that heals the wearer. */
export const LIFESTEAL_PERCENT: ReadonlyMap<string, number> = new Map([[VAMPIRE_BRACELET, 100]]);
