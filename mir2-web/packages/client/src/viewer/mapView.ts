// Draws one screen of a map: background tiles, small tiles, front pass 1 (48x32),
// front pass 2 (tall and blended, row by row). Animated front cells update every 50 ms.
import { Container, Sprite, type Application } from 'pixi.js';
import { parseMap, type MapCell } from '@mir2/shared/map/mapFile';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import {
  ANI_COUNT_MAX, ANI_TICK_MS, backgroundRef, flatPlacement, frontRef, LONGHEIGHT_IMAGE, middlePlacement, middleRef,
  tallPlacement, UNIT_X, UNIT_Y, type DrawRef, type FramePlacement,
} from '../map/cellLayers';

export interface MapViewOptions { mapUrl: string; centerX: number; centerY: number }

interface FrontSlot { x: number; y: number; cell: MapCell; flat: Sprite; tall: Sprite; shown: number }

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

// Libraries outside the M0 set (e.g. objects6) are not converted: treat their frames as empty.
// Only a missing manifest is ignored; errors in a converted library (idx, PNG) still throw.
const missing = new Set<string>();
async function frameOrNull(loader: LibraryLoader, lib: string, index: number): Promise<FrameTexture | null> {
  if (missing.has(lib)) return null;
  try {
    await loader.manifest(lib);
  } catch (e) {
    missing.add(lib);
    console.warn(`map view: library ${lib} is not converted, its frames are skipped`, e);
    return null;
  }
  return loader.frame(lib, index);
}

export async function showMapView(app: Application, loader: LibraryLoader, opts: MapViewOptions): Promise<void> {
  const res = await fetch(opts.mapUrl);
  if (!res.ok) throw new Error(`map ${opts.mapUrl}: HTTP ${res.status}`);
  const map = parseMap(new Uint8Array(await res.arrayBuffer()));

  const cols = Math.ceil(app.screen.width / UNIT_X);
  const rows = Math.ceil(app.screen.height / UNIT_Y);
  const left = opts.centerX - Math.floor(cols / 2);
  const top = opts.centerY - Math.floor(rows / 2);
  const inMap = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < map.width && y < map.height;

  const world = new Container();
  world.x = -left * UNIT_X;
  world.y = -top * UNIT_Y;
  const bgLayer = new Container();
  const midLayer = new Container();
  const flatLayer = new Container();
  const tallLayer = new Container();
  world.addChild(bgLayer, midLayer, flatLayer, tallLayer);
  app.stage.addChild(world);

  // Sprites are added in draw order now; textures arrive later.
  const jobs: Promise<void>[] = [];
  const place = (layer: Container, ref: DrawRef, x: number, y: number): void => {
    const s = new Sprite();
    s.x = x;
    s.y = y;
    layer.addChild(s);
    jobs.push(frameOrNull(loader, ref.lib, ref.index).then((ft) => { if (ft) s.texture = ft.texture; }));
  };

  for (let y = top - 2; y < top + rows + 2; y++) {
    for (let x = left - 2; x < left + cols + 2; x++) {
      if (!inMap(x, y)) continue;
      const c = map.cell(x, y);
      const bg = backgroundRef(x, y, c);
      if (bg) place(bgLayer, bg, x * UNIT_X, y * UNIT_Y);
      const mid = middleRef(c);
      if (mid) {
        const mp = middlePlacement(x, y);
        place(midLayer, mid, mp.x, mp.y);
      }
    }
  }

  const slots: FrontSlot[] = [];
  for (let y = top - 2; y < top + rows + LONGHEIGHT_IMAGE; y++) {
    for (let x = left - 2; x < left + cols + 2; x++) {
      if (!inMap(x, y)) continue;
      const c = map.cell(x, y);
      if ((c.frImg & 0x7fff) === 0) continue;
      const slot: FrontSlot = { x, y, cell: c, flat: new Sprite(), tall: new Sprite(), shown: -1 };
      flatLayer.addChild(slot.flat);
      tallLayer.addChild(slot.tall);
      slots.push(slot);
    }
  }

  const update = async (slot: FrontSlot, aniCount: number): Promise<void> => {
    const ref = frontRef(slot.cell, aniCount);
    if (!ref || ref.index === slot.shown) return;
    slot.shown = ref.index;
    const ft = await frameOrNull(loader, ref.lib, ref.index);
    if (slot.shown !== ref.index) return; // a newer frame was requested meanwhile
    apply(slot.flat, ft, ft && flatPlacement(slot.x, slot.y, ft));
    apply(slot.tall, ft, ft && tallPlacement(slot.x, slot.y, ft, ref.blend));
  };

  await Promise.all([...jobs, ...slots.map((s) => update(s, 0))]);

  const animated = slots.filter((s) => (s.cell.aniFrame & 0x7f) > 0);
  let aniCount = 0;
  let elapsed = 0;
  app.ticker.add((ticker) => {
    elapsed += ticker.deltaMS;
    while (elapsed >= ANI_TICK_MS) {
      elapsed -= ANI_TICK_MS;
      aniCount = aniCount >= ANI_COUNT_MAX ? 0 : aniCount + 1;
    }
    for (const s of animated) void update(s, aniCount);
  });
}
