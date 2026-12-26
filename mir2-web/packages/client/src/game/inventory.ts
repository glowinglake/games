// The client's bag, belt, worn items and the item on the cursor (g_ItemArr, g_UseItems, g_MovingItem, g_WaitingUseItem,
// g_EatingItem, DropItems). Ports MirClient/ClFunc.pas (AddItemBag 152-180, DelItemBag 196-208, ArrangeItemBag 210-245,
// GetDropItem/DelDropItem 262-292) and the click logic of MirClient/FState.pas (bag grid 4745-4829, belt 4042-4097,
// state window slots 3332-3490, CancelItemMoving 1900-1928, DropMovingItem 1931-1942) and ClMain.pas EatItem (2507-2560).
// Pure logic: the methods return the request to send; the play scene sends it.
import { clientTakeOnSlot, MAX_BAG_ITEMS, teleportStoneKind, U_DRESS, USE_ITEM_SLOTS } from '@mir2/shared/game/items';
import type { ClientItem, UseItem } from '@mir2/shared/protocol/bodies';

/** Bag slots 0-5 are the belt (keys 1-6); 6-45 are the 8 x 5 bag grid (FState.pas:4710). */
export const BELT_COUNT = 6;
/** g_MovingItem.Index for the gold picked from the bag window (FState.pas:4853-4870). */
export const MOVING_GOLD = -98;
/** ClMain.pas:2511: an eat without an answer is forgotten after 5 s. */
export const EAT_TIMEOUT_MS = 5000;

/** g_MovingItem / g_WaitingUseItem: index >= 0 = bag slot, -(slot + 1) = worn slot, MOVING_GOLD = gold. */
export interface HeldItem {
  index: number;
  item: ClientItem;
}

/** A take-on, take-off, eat or drop request: CM_TAKEONITEM / CM_TAKEOFFITEM (where), CM_EAT, CM_DROPITEM. */
export interface ItemRequest {
  where: number;
  makeIndex: number;
  name: string;
}

const same = (a: ClientItem | null, b: ClientItem): boolean => a !== null && a.makeIndex === b.makeIndex && a.name === b.name;

export class Inventory {
  readonly bag: (ClientItem | null)[] = new Array(MAX_BAG_ITEMS).fill(null);
  readonly use: (ClientItem | null)[] = new Array(USE_ITEM_SLOTS).fill(null);
  moving: HeldItem | null = null;
  waiting: HeldItem | null = null;
  eating: ClientItem | null = null;
  eatTime = 0;
  readonly dropped: ClientItem[] = [];
  /** Bumped on every change (the scene saves the layout and redraws when it changes). */
  version = 0;

  constructor(private readonly sex: () => number = () => 0) {}

  private changed(): void {
    this.version++;
  }

  /**
   * ClFunc.pas:152-180 AddItemBag: ignore a duplicate (same MakeIndex and name); StdMode <= 3 (potions, food, scrolls)
   * fills the first empty belt slot first; otherwise the first empty slot 6..45.
   */
  addItemBag(it: ClientItem): boolean {
    if (this.bag.some((b) => same(b, it)) || it.name === '') return false;
    let placed = false;
    if (it.stdMode <= 3) {
      for (let i = 0; i < BELT_COUNT && !placed; i++) {
        if (!this.bag[i]) {
          this.bag[i] = it;
          placed = true;
        }
      }
    }
    for (let i = BELT_COUNT; i < MAX_BAG_ITEMS && !placed; i++) {
      if (!this.bag[i]) {
        this.bag[i] = it;
        placed = true;
      }
    }
    this.arrange();
    this.changed();
    return placed;
  }

  /** ClFunc.pas:196-208 DelItemBag (by name and MakeIndex). */
  delItemBag(name: string, makeIndex: number): void {
    for (let i = MAX_BAG_ITEMS - 1; i >= 0; i--) {
      const b = this.bag[i];
      if (b && b.name === name && b.makeIndex === makeIndex) {
        this.bag[i] = null;
        break;
      }
    }
    this.arrange();
    this.changed();
  }

  /** ClMain.pas:5901-5919 ClientGetDelItems: the server removed an item: from the bag, the worn slots and the cursor. */
  delItem(name: string, makeIndex: number): void {
    this.delItemBag(name, makeIndex);
    for (let i = 0; i < USE_ITEM_SLOTS; i++) {
      const u = this.use[i];
      if (u && u.name === name && u.makeIndex === makeIndex) this.use[i] = null;
    }
    if (this.moving && this.moving.item.name === name && this.moving.item.makeIndex === makeIndex) this.moving = null;
  }

  /** ClFunc.pas:210-245 ArrangeItemBag: remove duplicates; an item that is also on the cursor stays in the bag. */
  arrange(): void {
    for (let i = 0; i < MAX_BAG_ITEMS; i++) {
      const a = this.bag[i];
      if (!a) continue;
      for (let k = i + 1; k < MAX_BAG_ITEMS; k++) if (same(this.bag[k], a)) this.bag[k] = null;
      if (this.moving && same(a, this.moving.item)) this.moving = null;
    }
  }

  /** SM_BAGITEMS (ClMain.pas:5924-5990): rebuild from the list, then restore a saved layout if it holds the same items. */
  setBag(items: readonly ClientItem[], savedLayout: readonly number[] | null): void {
    this.bag.fill(null);
    this.moving = null;
    for (const it of items) this.addItemBag(it);
    if (savedLayout && savedLayout.length === MAX_BAG_ITEMS) {
      const byIndex = new Map(items.map((it) => [it.makeIndex, it]));
      const saved = savedLayout.filter((m) => m !== 0);
      if (saved.length === items.length && saved.every((m) => byIndex.has(m)) && new Set(saved).size === saved.length) {
        savedLayout.forEach((m, i) => {
          this.bag[i] = m === 0 ? null : byIndex.get(m)!;
        });
      }
    }
    this.changed();
  }

  /** The layout to keep in localStorage (instead of Delphi's .itm file): the MakeIndex per slot, 0 = empty. */
  layout(): number[] {
    return this.bag.map((b) => b?.makeIndex ?? 0);
  }

  /** SM_SENDUSEITEMS (ClMain.pas:6054-6068): the worn items. */
  setUse(list: readonly UseItem[]): void {
    this.use.fill(null);
    for (const u of list) if (u.slot >= 0 && u.slot < USE_ITEM_SLOTS) this.use[u.slot] = u.item;
    this.changed();
  }

  /** SM_DURACHANGE (ClMain.pas:5125-5128, 6132-6140): update Dura (and DuraMax when > 0) of a worn item. */
  setUseDura(slot: number, dura: number, duraMax?: number): void {
    if (slot < 0 || slot >= USE_ITEM_SLOTS) return;
    const u = this.use[slot];
    if (!u) return;
    u.dura = dura;
    if (duraMax !== undefined && duraMax > 0) u.duraMax = duraMax;
    this.changed();
  }

  /** The bag item with this MakeIndex, or null. */
  findItem(makeIndex: number): ClientItem | null {
    return this.bag.find((b) => b?.makeIndex === makeIndex) ?? null;
  }

  /** FState.pas:4745-4788 DItemGridGridSelect and DBelt1Click: a click on bag slot idx (0-5 belt, 6-45 grid). */
  clickBag(idx: number): ItemRequest | null {
    if (idx < 0 || idx >= MAX_BAG_ITEMS) return null;
    if (!this.moving) {
      const it = this.bag[idx];
      if (it) {
        this.moving = { index: idx, item: it };
        this.bag[idx] = null;
        this.changed();
      }
      return null;
    }
    const mi = this.moving.index;
    if (mi === MOVING_GOLD) return null;
    let request: ItemRequest | null = null;
    if (mi < 0 && mi >= -USE_ITEM_SLOTS) {
      // From the state window into the bag: take it off (the server adds it back with SM_ADDITEM).
      if (idx >= BELT_COUNT) {
        if (this.waiting) return null;
        this.waiting = this.moving;
        request = { where: -(mi + 1), makeIndex: this.moving.item.makeIndex, name: this.moving.item.name };
        this.moving = null;
      }
    } else if (idx >= BELT_COUNT || this.moving.item.stdMode <= 3) {
      // The belt takes only StdMode <= 3 (FState.pas:4060).
      const there = this.bag[idx];
      this.bag[idx] = this.moving.item;
      this.moving = there ? { index: idx, item: there } : null;
    }
    this.arrange();
    this.changed();
    return request;
  }

  /**
   * FState.pas:3332-3490 DSWWeaponClick: a click on worn slot `where` (the slot of the button). With a bag item on the
   * cursor: send it to the slot if GetTakeOnPosition fits the button (rings and bracelets choose left or right by the
   * button; an amulet only goes to the left bracelet; a dress must fit the sex); with a worn item on the cursor: put it
   * back. With an empty cursor: pick the worn item up.
   */
  clickUse(where: number): ItemRequest | null {
    if (this.moving) {
      const mv = this.moving;
      if (mv.index === MOVING_GOLD || this.waiting) return null;
      if (mv.index < 0) {
        const n = -(mv.index + 1);
        if (n < USE_ITEM_SLOTS) {
          this.use[n] = mv.item;
          this.moving = null;
          this.changed();
        }
        return null;
      }
      if (!slotFits(mv.item.stdMode, where, this.sex())) return null;
      this.waiting = { index: where, item: mv.item };
      this.moving = null;
      this.changed();
      return { where, makeIndex: mv.item.makeIndex, name: mv.item.name };
    }
    const it = this.use[where];
    if (it) {
      this.moving = { index: -(where + 1), item: it };
      this.use[where] = null;
      this.changed();
    }
    return null;
  }

  /**
   * DEVIATION (decision 8): a double click on a wearable bag item wears it in its default slot (1.76 needs a click on
   * the state window slot). The item waits like a take-on from the state window.
   */
  equipFromBag(idx: number): ItemRequest | null {
    const it = this.moving && this.moving.index === idx ? this.moving.item : this.bag[idx];
    if (!it || this.waiting) return null;
    const where = clientTakeOnSlot(it.stdMode);
    if (where < 0 || !slotFits(it.stdMode, where, this.sex())) return null;
    if (this.moving && this.moving.index === idx) this.moving = null;
    else this.bag[idx] = null;
    this.waiting = { index: where, item: it };
    this.changed();
    return { where, makeIndex: it.makeIndex, name: it.name };
  }

  /**
   * ClMain.pas:2507-2560 EatItem + FState.pas:4790-4829 DItemGridDblClick. idx >= 0: the bag slot (StdMode <= 4 or 31:
   * potions, scrolls, skill books, bundles); idx = -1: the item on the cursor. One eat at a time; a stale one clears
   * after 5 s.
   */
  eat(idx: number, now: number): ItemRequest | null {
    if (this.eating && now - this.eatTime > EAT_TIMEOUT_MS) this.eating = null;
    if (this.eating) return null;
    let it: ClientItem | null = null;
    if (idx >= 0 && idx < MAX_BAG_ITEMS) {
      const b = this.bag[idx];
      if (!b || (b.stdMode > 4 && b.stdMode !== 31)) return null;
      it = b;
      if (!teleportStoneKind(b)) this.bag[idx] = null;
    } else if (idx === -1 && this.moving && this.moving.index >= 0) {
      it = this.moving.item;
      this.moving = null;
    }
    if (!it) return null;
    this.eating = it;
    this.eatTime = now;
    this.changed();
    return { where: 0, makeIndex: it.makeIndex, name: it.name };
  }

  /** FState.pas:4790-4829 DItemGridDblClick and DBelt1DblClick: eat StdMode <= 4 or 31, else wear (deviation). */
  dblClickBag(idx: number, now: number): { eat?: ItemRequest; takeOn?: ItemRequest } {
    const it = this.bag[idx];
    const held = this.moving && this.moving.index === idx ? this.moving.item : null;
    const target = it ?? held;
    if (!target) return {};
    if (target.stdMode <= 4 || target.stdMode === 31) {
      const r = it ? this.eat(idx, now) : this.eat(-1, now);
      return r ? { eat: r } : {};
    }
    const r = this.equipFromBag(idx);
    return r ? { takeOn: r } : {};
  }

  /** FState.pas:1931-1942 DropMovingItem: a bag item on the cursor goes down; it waits in DropItems for the answer. */
  dropMoving(): ItemRequest | null {
    const mv = this.moving;
    if (!mv || mv.index < 0) return null;
    this.moving = null;
    this.dropped.push(mv.item);
    this.changed();
    return { where: 0, makeIndex: mv.item.makeIndex, name: mv.item.name };
  }

  /** FState.pas:1900-1928 CancelItemMoving (right click): the item goes back to its slot or to the bag. */
  cancelMoving(): void {
    const mv = this.moving;
    if (!mv) return;
    this.moving = null;
    if (mv.index < 0 && mv.index !== MOVING_GOLD) {
      const n = -(mv.index + 1);
      if (n < USE_ITEM_SLOTS) this.use[n] = mv.item;
    } else if (mv.index >= 0) {
      if (!this.bag[mv.index]) this.bag[mv.index] = mv.item;
      else this.addItemBag(mv.item);
    }
    this.arrange();
    this.changed();
  }

  /** FState.pas:4853-4870 DGoldClick: pick up gold (if any) or put it back. */
  clickGold(gold: number): void {
    if (!this.moving) {
      if (gold > 0) this.moving = { index: MOVING_GOLD, item: goldItem() };
    } else if (this.moving.index === MOVING_GOLD) {
      this.moving = null;
    }
    this.changed();
  }

  // Server answers (ClMain.pas:5023-5108).

  /** SM_TAKEON_OK: the waiting item goes into its slot. */
  takeOnOk(): void {
    if (this.waiting && this.waiting.index >= 0 && this.waiting.index < USE_ITEM_SLOTS) this.use[this.waiting.index] = this.waiting.item;
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEON_FAIL: the waiting item goes back into the bag. */
  takeOnFail(): void {
    if (this.waiting) this.addItemBag(this.waiting.item);
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEOFF_OK: the item already came back with SM_ADDITEM. */
  takeOffOk(): void {
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEOFF_FAIL: the item goes back into its worn slot. */
  takeOffFail(): void {
    if (this.waiting && this.waiting.index < 0) this.use[-(this.waiting.index + 1)] = this.waiting.item;
    this.waiting = null;
    this.changed();
  }

  /** SM_EAT_OK. */
  eatOk(): void {
    // A 传送石 is not used up (shared/game/items.ts teleportStoneKind): one taken from the cursor goes back.
    if (this.eating && teleportStoneKind(this.eating)) this.addItemBag(this.eating);
    this.eating = null;
    this.arrange();
    this.changed();
  }

  /** SM_EAT_FAIL: the item goes back into the bag. */
  eatFail(): void {
    if (this.eating) this.addItemBag(this.eating);
    this.eating = null;
    this.changed();
  }

  /** SM_DROPITEM_SUCCESS (DelDropItem). */
  dropOk(name: string, makeIndex: number): void {
    const i = this.dropped.findIndex((d) => d.name === name && d.makeIndex === makeIndex);
    if (i >= 0) this.dropped.splice(i, 1);
  }

  /** SM_DROPITEM_FAIL (ClientGetDropItemFail): the item comes back into the bag. */
  dropFail(name: string, makeIndex: number): void {
    const i = this.dropped.findIndex((d) => d.name === name && d.makeIndex === makeIndex);
    if (i < 0) return;
    const [it] = this.dropped.splice(i, 1);
    this.addItemBag(it);
  }

  /** The bag items in slot order (for the debug hook and tests). */
  items(): ClientItem[] {
    return this.bag.filter((b): b is ClientItem => b !== null);
  }
}

/** FState.pas:3345-3420: the buttons a StdMode may be dropped on (where = the button's slot). */
export function slotFits(stdMode: number, where: number, sex: number): boolean {
  const pos = clientTakeOnSlot(stdMode);
  if (pos < 0) return false;
  if (pos === U_DRESS) return where === U_DRESS && stdMode === (sex === 0 ? 10 : 11);
  // Rings may go left or right; bracelets (24, 26) left or right; an amulet (25) only left (clientTakeOnSlot).
  if (stdMode === 22 || stdMode === 23) return where === 7 || where === 8;
  if (stdMode === 24 || stdMode === 26) return where === 5 || where === 6;
  return where === pos;
}

/** The pseudo item for gold on the cursor (drawn with Items[115], ClMain.pas:1646-1650). */
export function goldItem(): ClientItem {
  const zero = { lo: 0, hi: 0 };
  return {
    makeIndex: 0, index: 0, name: '金币', stdMode: 0, shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 115,
    dura: 0, duraMax: 0, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0,
  };
}
