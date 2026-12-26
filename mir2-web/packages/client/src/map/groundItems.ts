// Items on the ground (g_DropedItemList): DnItems[Looks] centred in the cell (PlayScn.pas:1268-1292), drawn in the row
// pass after the front objects of the row; names on mouse-over of the cell (PlayScn.pas:1425-1460, simplified: the
// whole cell instead of a pixel test). The 5 s flash (Prguse FLASHBASE) and Ctrl+Z (show all names) come later.
import { Container, Sprite, Text } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { UNIT_X, UNIT_Y } from './cellLayers';

export const DNITEMS_LIB = 'dnitems';
/** Grobal2.pas:48-49 HALFX, HALFY. */
export const HALF_X = 24;
export const HALF_Y = 16;

export interface GroundItem {
  id: number;
  x: number;
  y: number;
  looks: number;
  name: string;
}

/** ix + HALFX - (w div 2), iy + HALFY - (h div 2) with the cell top-left (ix, iy) in world pixels. */
export function groundItemPlacement(x: number, y: number, w: number, h: number): { x: number; y: number } {
  return { x: x * UNIT_X + HALF_X - Math.floor(w / 2), y: y * UNIT_Y + HALF_Y - Math.floor(h / 2) };
}

/** Between the front objects (row*2 + x/4096) and corpses / actors of the same row. */
export function itemZ(row: number): number {
  return row * 2 + 0.5;
}

interface Entry {
  item: GroundItem;
  sprite: Sprite;
  label: Text;
}

export class GroundItems {
  private readonly items = new Map<number, Entry>();

  constructor(private readonly loader: LibraryLoader, private readonly layer: Container, private readonly names: Container) {}

  /** ClientGetShowItem (ClMain.pas:6003-6020): an id that is already known is ignored. */
  show(it: GroundItem): void {
    if (this.items.has(it.id)) return;
    const sprite = new Sprite();
    sprite.visible = false;
    sprite.zIndex = itemZ(it.y);
    this.layer.addChild(sprite);
    const label = new Text({
      text: it.name,
      style: { fontFamily: 'monospace', fontSize: 12, fill: 0xffffff, stroke: { color: 0x000000, width: 3 } },
    });
    label.anchor.set(0.5, 0);
    label.x = it.x * UNIT_X + HALF_X;
    label.y = it.y * UNIT_Y + HALF_Y - 26;
    label.visible = false;
    this.names.addChild(label);
    this.items.set(it.id, { item: it, sprite, label });
    void this.loader.frame(DNITEMS_LIB, it.looks).then((f) => {
      if (!f || sprite.destroyed) return;
      const p = groundItemPlacement(it.x, it.y, f.width, f.height);
      sprite.texture = f.texture;
      sprite.x = p.x;
      sprite.y = p.y;
      sprite.visible = true;
    }, () => {});
  }

  /** ClientGetHideItem. */
  hide(id: number): void {
    const e = this.items.get(id);
    if (!e) return;
    e.sprite.destroy();
    e.label.destroy();
    this.items.delete(id);
  }

  clear(): void {
    for (const id of [...this.items.keys()]) this.hide(id);
  }

  /** Shows the names of the items on the hovered cell. */
  hover(x: number, y: number): void {
    for (const e of this.items.values()) e.label.visible = e.item.x === x && e.item.y === y;
  }

  list(): GroundItem[] {
    return [...this.items.values()].map((e) => e.item);
  }
}
