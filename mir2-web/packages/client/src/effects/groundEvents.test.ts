import { Sprite, Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import type { FrameTexture } from '../assets/libLoader';
import {
  DIGOUT_ZOMBI_BASE, ET_DIGOUTZOMBI, ET_FIRE, ET_HOLYCURTAIN, ET_PILESTONES, ET_SCULPEICE, FIRE_BURN_BASE,
  GroundEvents, groundEventFrameIndex, groundEventSpec, HOLY_CURTAIN_BASE, PILE_STONES_BASE, SCULPEICE_BASE,
} from './groundEvents';
import type { LoadedLibrary } from './magicEff';

function makeMockMagic(): LoadedLibrary & { indexOf(t: Texture): number | undefined } {
  const frames = new Map<number, FrameTexture>();
  const rev = new Map<Texture, number>();
  return {
    frame(index: number): FrameTexture | null {
      if (index < 0) return null;
      let f = frames.get(index);
      if (!f) {
        const texture = new Texture();
        f = { texture, width: 48, height: 133, offX: -1, offY: -112 };
        frames.set(index, f);
        rev.set(texture, index);
      }
      return f;
    },
    indexOf(t: Texture): number | undefined {
      return rev.get(t);
    },
  };
}

describe('GroundEvents (clEvent.pas)', () => {
  it('cycles ET_FIRE (1630..1635 @ 40ms) and ET_HOLYCURTAIN (1390..1399 @ 20ms)', () => {
    expect(groundEventFrameIndex(ET_FIRE, 0)).toBe(FIRE_BURN_BASE);
    expect(groundEventFrameIndex(ET_FIRE, 39)).toBe(1630);
    expect(groundEventFrameIndex(ET_FIRE, 40)).toBe(1631);
    expect(groundEventFrameIndex(ET_FIRE, 200)).toBe(1635);
    expect(groundEventFrameIndex(ET_FIRE, 240)).toBe(1630);

    expect(groundEventFrameIndex(ET_HOLYCURTAIN, 0)).toBe(HOLY_CURTAIN_BASE);
    expect(groundEventFrameIndex(ET_HOLYCURTAIN, 19)).toBe(1390);
    expect(groundEventFrameIndex(ET_HOLYCURTAIN, 20)).toBe(1391);
    expect(groundEventFrameIndex(ET_HOLYCURTAIN, 180)).toBe(1399);
    expect(groundEventFrameIndex(ET_HOLYCURTAIN, 200)).toBe(1390);
    expect(groundEventFrameIndex(99, 100)).toBeNull();
  });

  it('shows, animates, deduplicates, hides and clears ground events in MapRenderer.world coordinates', () => {
    const magic = makeMockMagic();
    const events = new GroundEvents({ magic });

    events.show(101, 10, 20, ET_FIRE, 1000);
    events.show(101, 99, 99, ET_FIRE, 1000); // duplicate id ignored
    events.show(102, 11, 20, ET_HOLYCURTAIN, 1000);

    expect(events.debugEvents()).toEqual([
      { id: 101, type: ET_FIRE, x: 10, y: 20 },
      { id: 102, type: ET_HOLYCURTAIN, x: 11, y: 20 },
    ]);
    expect(events.container.children).toHaveLength(2);

    const [fireSp, curtainSp] = events.container.children as Sprite[];
    expect(fireSp.blendMode).toBe('add');
    expect(curtainSp.blendMode).toBe('add');
    expect([fireSp.x, fireSp.y]).toEqual([10 * 48 - 1, 20 * 32 - 112]);
    expect([curtainSp.x, curtainSp.y]).toEqual([11 * 48 - 1, 20 * 32 - 112]);
    expect(magic.indexOf(fireSp.texture)).toBe(1630);
    expect(magic.indexOf(curtainSp.texture)).toBe(1390);

    // Advance 120 ms: fire = floor(120/40)%6 = 3 (1633), curtain = floor(120/20)%10 = 6 (1396)
    events.update(1120);
    expect(magic.indexOf(fireSp.texture)).toBe(1633);
    expect(magic.indexOf(curtainSp.texture)).toBe(1396);

    // Never auto-expires until server hides it
    events.update(60_000);
    expect(events.debugEvents()).toHaveLength(2);

    events.hide(101);
    expect(events.debugEvents()).toEqual([{ id: 102, type: ET_HOLYCURTAIN, x: 11, y: 20 }]);
    expect(events.container.children).toHaveLength(1);

    events.clear();
    expect(events.debugEvents()).toEqual([]);
    expect(events.container.children).toHaveLength(0);
  });

  it('also accepts a bare LoadedLibrary in constructor', () => {
    const magic = makeMockMagic();
    const events = new GroundEvents(magic);
    events.show(1, 3, 4, ET_FIRE, 0);
    expect(events.debugEvents()).toEqual([{ id: 1, type: ET_FIRE, x: 3, y: 4 }]);
  });

  it('supports M6 mon6 / effect / mon7 events with normal blend mode', () => {
    expect(groundEventSpec(ET_DIGOUTZOMBI, 0)).toEqual({ lib: 'mon6', index: DIGOUT_ZOMBI_BASE, additive: false });
    expect(groundEventSpec(ET_PILESTONES, 0)).toEqual({ lib: 'effect', index: PILE_STONES_BASE, additive: false });
    expect(groundEventSpec(ET_SCULPEICE, 0)).toEqual({ lib: 'mon7', index: SCULPEICE_BASE, additive: false });

    const magic = makeMockMagic();
    const effect = makeMockMagic();
    const mon6 = makeMockMagic();
    const mon7 = makeMockMagic();
    const events = new GroundEvents({ magic, effect, mon6, mon7 });
    events.show(1, 5, 6, ET_DIGOUTZOMBI, 0);
    events.show(2, 7, 8, ET_PILESTONES, 0);
    events.show(3, 9, 10, ET_SCULPEICE, 0);
    const sprites = events.container.children as Sprite[];
    expect(sprites.map((s) => s.blendMode)).toEqual(['normal', 'normal', 'normal']);
    expect(mon6.indexOf(sprites[0].texture)).toBe(420);
    expect(effect.indexOf(sprites[1].texture)).toBe(64);
    expect(mon7.indexOf(sprites[2].texture)).toBe(1349);
  });
});
