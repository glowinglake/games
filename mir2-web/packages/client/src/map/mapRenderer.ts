// Draws the map around the player with the Delphi layer rules (cellLayers.ts), in world pixels:
// bg (Tiles) < mid (SmTiles) < flat (48x32 front objects, pass 1) < objects (pass 2: tall and blended
// front objects plus actors, sorted by row). Cells are added and removed as the player moves.
import { Container, Sprite } from 'pixi.js';
import type { MapCell, MirMap } from '@mir2/shared/map/mapFile';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { viewWindow } from '../game/camera';
import {
  ANI_COUNT_MAX, ANI_TICK_MS, backgroundRef, flatPlacement, frontRef, middlePlacement, middleRef, tallPlacement,
  UNIT_X, UNIT_Y, type FramePlacement,
} from './cellLayers';

interface FrontSlot {
  x: number;
  y: number;
  cell: MapCell;
  flat: Sprite;
  tall: Sprite;
  shown: number;
  alive: boolean;
}

interface PlacedSprite {
  sprite: Sprite;
  alive: boolean;
}

interface CellSprites {
  sprites: PlacedSprite[];
  front: FrontSlot | null;
}

/** Extra tiles preloaded outside viewWindow so scrolling never pops tiles in at screen edges. */
const PRELOAD_MARGIN = 2;
const MAX_POOLED_SPRITES = 1024;

/** PlayScn.pas:1195-1320 pass 2, row by row: front objects of row y (left to right), then the actors of row y. */
export function objectZ(row: number, x: number): number {
  return row * 2 + x / 4096;
}

export function actorZ(row: number): number {
  return row * 2 + 1;
}

function apply(sprite: Sprite, ft: FrameTexture | null, p: FramePlacement | null): void {
  if (!ft || !p) {
    sprite.visible = false;
    return;
  }
  sprite.texture = ft.texture;
  sprite.x = p.x;
  sprite.y = p.y;
  sprite.blendMode = p.additive ? 'add' : 'normal';
  sprite.visible = true;
}

export class MapRenderer {
  readonly world = new Container();
  /** Sorted by zIndex: front objects (objectZ) and actors (actorZ). */
  readonly objects = new Container();
  private readonly bg = new Container();
  private readonly mid = new Container();
  private readonly flat = new Container();
  private readonly cells = new Map<number, CellSprites>();
  private readonly animated = new Set<FrontSlot>();
  private readonly missing = new Set<string>();
  private readonly spritePool: Sprite[] = [];
  private centerKey = -1;
  private aniCount = 0;
  private aniElapsed = 0;
  private destroyed = false;

  constructor(private readonly loader: LibraryLoader, readonly map: MirMap) {
    this.objects.sortableChildren = true;
    this.world.addChild(this.bg, this.mid, this.flat, this.objects);
  }

  /** Destroys the world container and any pooled sprites (call on map swap / scene leave). */
  destroy(): void {
    this.destroyed = true;
    for (const cs of this.cells.values()) {
      for (const ps of cs.sprites) ps.alive = false;
      if (cs.front) cs.front.alive = false;
    }
    this.cells.clear();
    this.animated.clear();
    for (const s of this.spritePool) s.destroy();
    this.spritePool.length = 0;
    this.world.destroy({ children: true });
  }

  /** Keeps the cells of viewWindow(rx, ry) plus a small preload margin drawn, reusing pooled sprites. */
  setCenter(rx: number, ry: number): void {
    const key = rx * 65536 + ry;
    if (key === this.centerKey) return;
    this.centerKey = key;
    const base = viewWindow(rx, ry);
    const w = {
      x0: base.x0 - PRELOAD_MARGIN,
      x1: base.x1 + PRELOAD_MARGIN,
      y0: base.y0 - PRELOAD_MARGIN,
      y1: base.y1 + PRELOAD_MARGIN,
    };
    for (const [k, cs] of this.cells) {
      const x = Math.floor(k / 65536);
      const y = k % 65536;
      if (x < w.x0 || x > w.x1 || y < w.y0 || y > w.y1) this.removeCell(k, cs);
    }
    for (let x = Math.max(0, w.x0); x <= Math.min(this.map.width - 1, w.x1); x++) {
      for (let y = Math.max(0, w.y0); y <= Math.min(this.map.height - 1, w.y1); y++) {
        const k = x * 65536 + y;
        if (!this.cells.has(k)) this.cells.set(k, this.createCell(x, y));
      }
    }
  }

  /** Animated front objects: aniCount + 1 every 50 ms (PlayScn.pas:963-968). */
  tick(deltaMs: number): void {
    this.aniElapsed += deltaMs;
    let changed = false;
    while (this.aniElapsed >= ANI_TICK_MS) {
      this.aniElapsed -= ANI_TICK_MS;
      this.aniCount = this.aniCount >= ANI_COUNT_MAX ? 0 : this.aniCount + 1;
      changed = true;
    }
    if (changed) for (const s of this.animated) void this.updateFront(s);
  }

  private acquireSprite(): Sprite {
    const s = this.spritePool.pop() ?? new Sprite();
    s.visible = false;
    s.blendMode = 'normal';
    s.zIndex = 0;
    s.alpha = 1;
    s.position.set(0, 0);
    return s;
  }

  private releaseSprite(s: Sprite): void {
    s.removeFromParent();
    s.visible = false;
    if (this.destroyed || this.spritePool.length >= MAX_POOLED_SPRITES) {
      s.destroy();
    } else {
      this.spritePool.push(s);
    }
  }

  private createCell(x: number, y: number): CellSprites {
    const c = this.map.cell(x, y);
    const sprites: PlacedSprite[] = [];
    const bg = backgroundRef(x, y, c);
    if (bg) sprites.push(this.place(this.bg, bg.lib, bg.index, x * UNIT_X, y * UNIT_Y));
    const mid = middleRef(c);
    if (mid) {
      const p = middlePlacement(x, y);
      sprites.push(this.place(this.mid, mid.lib, mid.index, p.x, p.y));
    }
    let front: FrontSlot | null = null;
    if ((c.frImg & 0x7fff) > 0) {
      front = { x, y, cell: c, flat: this.acquireSprite(), tall: this.acquireSprite(), shown: -1, alive: true };
      front.tall.zIndex = objectZ(y, x);
      this.flat.addChild(front.flat);
      this.objects.addChild(front.tall);
      if ((c.aniFrame & 0x7f) > 0) this.animated.add(front);
      void this.updateFront(front);
    }
    return { sprites, front };
  }

  private removeCell(key: number, cs: CellSprites): void {
    for (const ps of cs.sprites) {
      ps.alive = false;
      this.releaseSprite(ps.sprite);
    }
    if (cs.front) {
      cs.front.alive = false;
      this.animated.delete(cs.front);
      this.releaseSprite(cs.front.flat);
      this.releaseSprite(cs.front.tall);
    }
    this.cells.delete(key);
  }

  private place(layer: Container, lib: string, index: number, x: number, y: number): PlacedSprite {
    const s = this.acquireSprite();
    s.x = x;
    s.y = y;
    layer.addChild(s);
    const ps: PlacedSprite = { sprite: s, alive: true };
    void this.frame(lib, index).then((ft) => {
      if (ft && ps.alive && !s.destroyed) {
        s.texture = ft.texture;
        s.visible = true;
      }
    });
    return ps;
  }

  private async updateFront(slot: FrontSlot): Promise<void> {
    const ref = frontRef(slot.cell, this.aniCount);
    if (!ref || ref.index === slot.shown) return;
    slot.shown = ref.index;
    const ft = await this.frame(ref.lib, ref.index);
    if (!slot.alive || slot.shown !== ref.index || slot.flat.destroyed) return;
    apply(slot.flat, ft, ft && flatPlacement(slot.x, slot.y, ft));
    apply(slot.tall, ft, ft && tallPlacement(slot.x, slot.y, ft, ref.blend));
  }

  /** A library that is not converted is drawn empty (one warning); errors inside a converted library still throw. */
  private async frame(lib: string, index: number): Promise<FrameTexture | null> {
    if (this.missing.has(lib)) return null;
    try {
      await this.loader.manifest(lib);
    } catch (e) {
      this.missing.add(lib);
      console.warn(`map: library ${lib} is not converted; its frames are skipped`, e);
      return null;
    }
    return this.loader.frame(lib, index);
  }
}
