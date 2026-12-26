// One map instance on the server (TEnvirnoment subset): walk grid, moving objects and items per cell.
// Objects with death = true (corpses) stay on their cell but do not block (Envir.pas:287-340 MoveToMovingObject).
import { goldShape, GOLD_NAME, type DropCell } from '@mir2/shared/game/spawns';
import type { WalkGrid } from '@mir2/shared/game/movement';
import type { MapItem } from './mapItem';

export interface MapObject {
  x: number;
  y: number;
  /** A dead object does not block a cell. */
  readonly death?: boolean;
  /**
   * Not Delphi (speed): the add order in the object's current map (Envir.add sets it; an object is in one map at a
   * time). objectsInRange sorts by it; a Map lookup in each compare cost 13% of the CPU with 20 000 bots.
   */
  envSeq?: number;
}

/** Envir.pas:236-241: an item cannot be added to a cell that holds 5 or more objects. */
export const MAX_CELL_OBJECTS = 5;
/** Envir.pas:220: gold piles on one cell merge while the sum stays <= 2000. */
export const MAX_MERGED_GOLD = 2000;

/** Cells per side of an objectsInRange block. */
const CHUNK = 16;
const chunkKey = (cx: number, cy: number): number => (cy + 8) * 65536 + (cx + 8);

export class Envir<T extends MapObject> {
  private readonly objects = new Set<T>();
  /** Cell key -> objects; keys holds the cell each object is filed under (robust to direct x/y changes). */
  private readonly cells = new Map<number, T[]>();
  private readonly keys = new Map<T, number>();
  private readonly items = new Map<number, MapItem[]>();
  private readonly dynamicBlocked = new Set<number>();
  /** Not Delphi (speed): objects per CHUNK x CHUNK block of cells; objectsInRange keeps the add order (envSeq). */
  private readonly chunks = new Map<number, T[]>();
  private nextSeq = 0;
  private readonly chunkOf = new Map<T, number>();

  constructor(readonly name: string, private readonly grid: WalkGrid) {}

  /** Not Delphi (minimap dots): every object on this map. */
  get all(): ReadonlySet<T> {
    return this.objects;
  }

  get width(): number {
    return this.grid.width;
  }

  get height(): number {
    return this.grid.height;
  }

  private key(x: number, y: number): number {
    return y * 65536 + x;
  }

  /** Map flag only (chFlag = 0), respecting dynamic door/wall obstacles. */
  isWalkable(x: number, y: number): boolean {
    return !this.dynamicBlocked.has(this.key(x, y)) && this.grid.isWalkable(x, y);
  }

  /** Not Delphi (bots' A* workers): the map's own walk flag, without closed doors. */
  isGridWalkable(x: number, y: number): boolean {
    return this.grid.isWalkable(x, y);
  }

  /** Not Delphi (bots' A* workers): the cells blocked by closed castle doors (keys y * 65536 + x). */
  dynamicBlockedKeys(): ReadonlySet<number> {
    return this.dynamicBlocked;
  }

  /** Envir.pas:1490-1497 IsValidCell: a spell may pass the cell (only a blocked front image or closed door stops it). */
  isValidCell(x: number, y: number): boolean {
    if (this.dynamicBlocked.has(this.key(x, y))) return false;
    return this.grid.isValidCell ? this.grid.isValidCell(x, y) : this.grid.isWalkable(x, y);
  }

  /** Envir.pas:392-430 CanWalk: map flag 0 and, unless ignoreObjects (boFlag), no living object on the cell. */
  canWalk(x: number, y: number, ignoreObjects = false): boolean {
    if (!this.isWalkable(x, y)) return false;
    if (ignoreObjects) return true;
    for (const o of this.cells.get(this.key(x, y)) ?? []) {
      if (!o.death && !(o as { doorOpen?: boolean }).doorOpen) return false;
    }
    return true;
  }

  setDynamicBlocked(x: number, y: number, blocked: boolean): void {
    const k = this.key(x, y);
    if (blocked) this.dynamicBlocked.add(k);
    else this.dynamicBlocked.delete(k);
  }

  add(o: T): void {
    if (!this.objects.has(o)) o.envSeq = this.nextSeq++;
    this.objects.add(o);
    this.file(o);
  }

  remove(o: T): void {
    this.objects.delete(o);
    this.unfile(o);
  }

  has(o: T): boolean {
    return this.objects.has(o);
  }

  /** Envir.pas:287-380 MoveToMovingObject with boFlag = False: the target cell must pass CanWalk. */
  moveTo(o: T, x: number, y: number): boolean {
    if (!this.canWalk(x, y)) return false;
    this.relocate(o, x, y);
    return true;
  }

  /** Puts o on (x, y) without checks (spawn, respawn). */
  relocate(o: T, x: number, y: number): void {
    this.unfile(o);
    o.x = x;
    o.y = y;
    this.file(o);
  }

  objectsAt(x: number, y: number): readonly T[] {
    return this.cells.get(this.key(x, y)) ?? [];
  }

  /** Objects within `range` cells (live x/y), in the order they were added to the map (as a scan of all would give). */
  objectsInRange(x: number, y: number, range: number): T[] {
    const out: T[] = [];
    // One block more on each side: an object moved without relocate (a short swap) is filed near its live cell.
    const cx0 = Math.floor((x - range) / CHUNK) - 1;
    const cx1 = Math.floor((x + range) / CHUNK) + 1;
    const cy0 = Math.floor((y - range) / CHUNK) - 1;
    const cy1 = Math.floor((y + range) / CHUNK) + 1;
    for (let cy = cy0; cy <= cy1; cy++) {
      for (let cx = cx0; cx <= cx1; cx++) {
        const list = this.chunks.get(chunkKey(cx, cy));
        if (!list) continue;
        for (const o of list) if (Math.abs(o.x - x) <= range && Math.abs(o.y - y) <= range) out.push(o);
      }
    }
    if (out.length > 1) out.sort((a, b) => a.envSeq! - b.envSeq!);
    return out;
  }

  /**
   * Envir.pas:181-263 AddToMap for an item: gold merges into a gold pile on the cell while the sum <= 2000 (the
   * merged pile is returned); otherwise the item is refused (null) when the cell holds >= 5 objects.
   */
  addItem(item: MapItem, x: number, y: number, now: number): MapItem | null {
    if (!this.isWalkable(x, y)) return null;
    const k = this.key(x, y);
    const list = this.items.get(k) ?? [];
    if (item.name === GOLD_NAME) {
      for (const other of list) {
        if (other.name !== GOLD_NAME) continue;
        const sum = other.count + item.count;
        if (sum <= MAX_MERGED_GOLD) {
          other.count = sum;
          other.looks = goldShape(sum);
          other.addTime = now;
          return other;
        }
      }
    }
    if (list.length + this.objectsAt(x, y).length >= MAX_CELL_OBJECTS) return null;
    item.x = x;
    item.y = y;
    item.addTime = now;
    list.push(item);
    this.items.set(k, list);
    return item;
  }

  removeItem(item: MapItem): boolean {
    const k = this.key(item.x, item.y);
    const list = this.items.get(k);
    const i = list ? list.indexOf(item) : -1;
    if (!list || i < 0) return false;
    list.splice(i, 1);
    if (list.length === 0) this.items.delete(k);
    return true;
  }

  /** Every item on the map (a copy, so the caller may remove items while it iterates). */
  allItems(): MapItem[] {
    return [...this.items.values()].flat();
  }

  /** Envir.pas:694-722 GetItem: the first item on the cell. */
  itemAt(x: number, y: number): MapItem | null {
    return this.items.get(this.key(x, y))?.[0] ?? null;
  }

  /** Every item on the cell, first (GetItem) first. */
  itemsAt(x: number, y: number): readonly MapItem[] {
    return this.items.get(this.key(x, y)) ?? [];
  }

  /** Makes `it` the first item of its cell (so GetItem / pickUp take it). */
  moveItemToFront(it: MapItem): void {
    const list = this.items.get(this.key(it.x, it.y));
    const i = list?.indexOf(it) ?? -1;
    if (!list || i <= 0) return;
    list.splice(i, 1);
    list.unshift(it);
  }

  itemsInRange(x: number, y: number, range: number): MapItem[] {
    const out: MapItem[] = [];
    for (let cy = y - range; cy <= y + range; cy++) {
      for (let cx = x - range; cx <= x + range; cx++) {
        const list = this.items.get(this.key(cx, cy));
        if (list) out.push(...list);
      }
    }
    return out;
  }

  /** Envir.pas:1276-1314 GetItemEx: item count, and bo2C = walkable with no living object (gates do not exist yet). */
  dropCell(x: number, y: number): DropCell {
    if (!this.isWalkable(x, y)) return { free: false, items: 0 };
    const items = this.items.get(this.key(x, y))?.length ?? 0;
    const free = !this.objectsAt(x, y).some((o) => !o.death);
    return { free, items };
  }

  private file(o: T): void {
    const k = this.key(o.x, o.y);
    let list = this.cells.get(k);
    if (!list) {
      list = [];
      this.cells.set(k, list);
    }
    list.push(o);
    this.keys.set(o, k);
    const ck = chunkKey(Math.floor(o.x / CHUNK), Math.floor(o.y / CHUNK));
    let chunk = this.chunks.get(ck);
    if (!chunk) {
      chunk = [];
      this.chunks.set(ck, chunk);
    }
    chunk.push(o);
    this.chunkOf.set(o, ck);
  }

  private unfile(o: T): void {
    const ck = this.chunkOf.get(o);
    if (ck !== undefined) {
      this.chunkOf.delete(o);
      const chunk = this.chunks.get(ck);
      const j = chunk ? chunk.indexOf(o) : -1;
      if (chunk && j >= 0) {
        chunk.splice(j, 1);
        if (chunk.length === 0) this.chunks.delete(ck);
      }
    }
    const k = this.keys.get(o);
    if (k === undefined) return;
    this.keys.delete(o);
    const list = this.cells.get(k);
    if (!list) return;
    const i = list.indexOf(o);
    if (i >= 0) list.splice(i, 1);
    if (list.length === 0) this.cells.delete(k);
  }
}
