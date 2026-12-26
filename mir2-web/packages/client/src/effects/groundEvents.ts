// Persistent ground events (SM_SHOWEVENT / SM_HIDEEVENT) ported from MirClient/clEvent.pas and PlayScn.pas:1188-1195.
// Drawn in `container` at world pixels (x * 48 + offX, y * 32 + offY); server controls lifetime.
import { Container, Sprite } from 'pixi.js';
import {
  ET_DIGOUTZOMBI, ET_FIRE, ET_HOLYCURTAIN, ET_PILESTONES, ET_SCULPEICE,
} from '@mir2/shared/protocol/idents';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import type { LoadedLibrary } from './magicEff';

export { ET_DIGOUTZOMBI, ET_FIRE, ET_HOLYCURTAIN, ET_PILESTONES, ET_SCULPEICE };

/** clEvent.pas:21-22, 115-160 (Magic, Effect, Mon6, Mon7 frame constants). */
export const HOLY_CURTAIN_BASE = 1390;
export const HOLY_CURTAIN_FRAMES = 10;
export const HOLY_CURTAIN_FRAME_MS = 20;

export const FIRE_BURN_BASE = 1630;
export const FIRE_BURN_FRAMES = 6;
export const FIRE_BURN_FRAME_MS = 40;

export const DIGOUT_ZOMBI_BASE = 420;
export const PILE_STONES_BASE = 64;
export const SCULPEICE_BASE = 1349;

export type GroundEventLibKey = 'magic' | 'effect' | 'mon6' | 'mon7';

export interface GroundEventsOptions {
  magic: LoadedLibrary;
  effect?: LoadedLibrary;
  mon6?: LoadedLibrary;
  mon7?: LoadedLibrary;
}

export interface DebugGroundEvent {
  id: number;
  type: number;
  x: number;
  y: number;
}

interface EventEntry {
  id: number;
  x: number;
  y: number;
  type: number;
  startAt: number;
  shownKey: string;
  sprite: Sprite;
}

export interface GroundEventFrameSpec {
  lib: GroundEventLibKey;
  index: number;
  additive: boolean;
}

/** clEvent.pas:115-160: library, frame index, and blend mode for a ground event `elapsedMs` after spawn. */
export function groundEventSpec(type: number, elapsedMs: number): GroundEventFrameSpec | null {
  const elapsed = Math.max(0, elapsedMs);
  switch (type) {
    case ET_DIGOUTZOMBI:
      return { lib: 'mon6', index: DIGOUT_ZOMBI_BASE, additive: false };
    case ET_PILESTONES:
      return { lib: 'effect', index: PILE_STONES_BASE, additive: false };
    case ET_HOLYCURTAIN:
      return {
        lib: 'magic',
        index: HOLY_CURTAIN_BASE + (Math.floor(elapsed / HOLY_CURTAIN_FRAME_MS) % HOLY_CURTAIN_FRAMES),
        additive: true,
      };
    case ET_FIRE:
      return {
        lib: 'magic',
        index: FIRE_BURN_BASE + (Math.floor(elapsed / FIRE_BURN_FRAME_MS) % FIRE_BURN_FRAMES),
        additive: true,
      };
    case ET_SCULPEICE:
      return { lib: 'mon7', index: SCULPEICE_BASE, additive: false };
    default:
      return null;
  }
}

/** clEvent.pas:115-160: frame index for a ground event `elapsedMs` after spawn, or null for unknown types. */
export function groundEventFrameIndex(type: number, elapsedMs: number): number | null {
  return groundEventSpec(type, elapsedMs)?.index ?? null;
}

export class GroundEvents {
  readonly container = new Container();
  private readonly libs: Record<GroundEventLibKey, LoadedLibrary | undefined>;
  private readonly events = new Map<number, EventEntry>();

  constructor(magicOrOpts: LoadedLibrary | GroundEventsOptions) {
    const opts = 'magic' in magicOrOpts ? magicOrOpts : { magic: magicOrOpts };
    this.libs = { magic: opts.magic, effect: opts.effect, mon6: opts.mon6, mon7: opts.mon7 };
    this.container.sortableChildren = true;
  }

  /** TClEventManager.AddEvent (clEvent.pas:177-190): ignores duplicate server event ids. */
  show(id: number, x: number, y: number, type: number, now: number): void {
    if (this.events.has(id)) return;
    const sprite = new Sprite();
    sprite.visible = false;
    sprite.zIndex = y * 2 + x / 4096;
    this.container.addChild(sprite);
    const entry: EventEntry = { id, x, y, type, startAt: now, shownKey: '', sprite };
    this.events.set(id, entry);
    this.syncEntry(entry, now);
  }

  /** TClEventManager.DelEventById (clEvent.pas:204-214). */
  hide(id: number): void {
    const e = this.events.get(id);
    if (!e) return;
    e.sprite.destroy();
    this.events.delete(id);
  }

  update(now: number): void {
    for (const e of this.events.values()) {
      this.syncEntry(e, now);
    }
  }

  clear(): void {
    for (const e of this.events.values()) e.sprite.destroy();
    this.events.clear();
  }

  debugEvents(): DebugGroundEvent[] {
    return [...this.events.values()].map((e) => ({
      id: e.id,
      type: e.type,
      x: e.x,
      y: e.y,
    }));
  }

  private syncEntry(e: EventEntry, now: number): void {
    const spec = groundEventSpec(e.type, now - e.startAt);
    if (!spec) {
      e.shownKey = '';
      e.sprite.visible = false;
      return;
    }
    const key = `${spec.lib}:${spec.index}`;
    if (key === e.shownKey) return;
    e.shownKey = key;
    const ft = this.libs[spec.lib]?.frame(spec.index) ?? null;
    if (!ft) {
      e.sprite.visible = false;
      return;
    }
    e.sprite.texture = ft.texture;
    e.sprite.x = e.x * UNIT_X + ft.offX;
    e.sprite.y = e.y * UNIT_Y + ft.offY;
    e.sprite.blendMode = spec.additive ? 'add' : 'normal';
    e.sprite.visible = true;
  }
}
