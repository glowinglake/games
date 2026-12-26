import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import type { LibraryLoader } from '../assets/libLoader';
import { bossCountdown, bossPlace, bossRadii, bossTitle, gateTitle, groupGates, miniMapDotColor, miniMapViewport, MiniMapView } from './miniMapView';
import { mirRgb } from './palette';

describe('MiniMapView (PlayScn.pas:800-912, FState.pas:5614-5628)', () => {
  it('cycles modes 0 -> request -> 1 (translucent) -> 2 (opaque) -> 0 and computes radar colors', async () => {
    const loader: LibraryLoader = {
      manifest: async () => ({ name: 'mmap', frameCount: 50, chunkSize: 50, blend: 'normal', chunks: [] }),
      frame: async () => ({ texture: Texture.EMPTY, width: 300, height: 300, offX: 0, offY: 0 }),
    } as unknown as LibraryLoader;

    let requests = 0;
    const mm = new MiniMapView(loader, () => {
      requests++;
    });

    expect(mm.debugState()).toEqual({ visible: false, mode: 0, mapIndex: -1, full: false, gates: 0, gateTitles: [], bosses: 0, bossTitles: [] });
    mm.cycleMode();
    expect(requests).toBe(1);

    mm.setMapIndex(1); // SM_READMINIMAP_OK param = 1 -> zero-based 0
    await Promise.resolve();
    expect(mm.debugState()).toEqual({ visible: true, mode: 1, mapIndex: 1, full: false, gates: 0, gateTitles: [], bosses: 0, bossTitles: [] });

    mm.cycleMode();
    expect(mm.debugState()).toEqual({ visible: true, mode: 2, mapIndex: 1, full: false, gates: 0, gateTitles: [], bosses: 0, bossTitles: [] });

    mm.cycleMode();
    expect(mm.debugState()).toEqual({ visible: false, mode: 0, mapIndex: 1, full: false, gates: 0, gateTitles: [], bosses: 0, bossTitles: [] });

    expect(miniMapViewport(300, 300, 10, 10)).toEqual({ srcX: 0, srcY: 0, w: 120, h: 120 });
    expect(miniMapViewport(300, 300, 100, 100)).toEqual({ srcX: 90, srcY: 40, w: 120, h: 120 });

    const group = new Set(['Ally']);
    expect(miniMapDotColor({ race: RCC_MERCHANT, name: 'Shop' }, 'Me', group)).toBe(mirRgb(218));
    expect(miniMapDotColor({ race: 0, name: 'Ally' }, 'Me', group)).toBe(mirRgb(251));
    expect(miniMapDotColor({ race: 54, name: '神兽(Me)' }, 'Me', group)).toBe(mirRgb(252));
    expect(miniMapDotColor({ race: 0, name: 'Other' }, 'Me', group)).toBe(mirRgb(255));
    expect(miniMapDotColor({ race: 81, name: '半兽人' }, 'Me', group)).toBe(mirRgb(249));

    mm.setMapIndex(1);
    mm.update({ x: 100, y: 100, name: 'Me' }, [{ x: 105, y: 102, name: 'Ally', race: 0, dead: false, isSelf: false }], group, 0);
    expect(mm.view.visible).toBe(true);
    mm.clear();
    expect(mm.debugState()).toEqual({ visible: false, mode: 0, mapIndex: -1, full: false, gates: 0, gateTitles: [], bosses: 0, bossTitles: [] });
  });
});

describe('gateTitle (not Delphi)', () => {
  it('writes the destination title, plus 不可达 for a gate into a map that is not shipped', () => {
    expect(gateTitle({ x: 1, y: 1, to: 'D2004', toTitle: '疾风殿' })).toBe('疾风殿');
    expect(gateTitle({ x: 1, y: 1, to: 'X9' })).toBe('X9');
    expect(gateTitle({ x: 1, y: 1, to: 'D2051', toTitle: '尸魔洞一层', closed: true })).toBe('尸魔洞一层(不可达)');
  });

  it('keeps closed when side-by-side gate cells become one marker', () => {
    const g = groupGates([
      { x: 549, y: 126, to: 'D2061', toTitle: '骨魔洞一层', closed: true },
      { x: 550, y: 127, to: 'D2061', toTitle: '骨魔洞一层', closed: true },
    ]);
    expect(g).toEqual([{ x: 550, y: 127, to: 'D2061', toTitle: '骨魔洞一层', closed: true }]);
  });
});

describe('boss areas (not Delphi)', () => {
  it('writes the count beside a boss that spawns more than once, and keeps a small ring for range 0', () => {
    expect(bossTitle({ x: 1, y: 1, range: 3, name: '黄泉教主', count: 1 })).toBe('黄泉教主');
    expect(bossTitle({ x: 1, y: 1, range: 3, name: '虹魔蝎卫', count: 2 })).toBe('虹魔蝎卫x2');
    expect(bossRadii(0)).toEqual({ rx: 3, ry: 2 });
    expect(bossRadii(10, 0.5)).toEqual({ rx: 7.5, ry: 5 });
  });

  it('moves an off-map centre onto the map and marks a range that covers the whole map (全图)', () => {
    const b = { x: 100, y: 100, range: 100, name: '白野猪', count: 4 };
    expect(bossPlace(b, 60, 50)).toEqual({ x: 59, y: 49, whole: true });
    expect(bossTitle(b, true)).toBe('白野猪x4(全图)');
    expect(bossPlace({ ...b, x: 25, y: 29, range: 10 }, 60, 50)).toEqual({ x: 25, y: 29, whole: false });
  });
});

describe('boss timers (not Delphi)', () => {
  it('writes the countdown of a dead boss, the living count of a partly dead group, and nothing for a full one', () => {
    const b = { x: 1, y: 1, range: 3, name: '尸王', count: 1 };
    expect(bossTitle({ ...b, alive: 1 })).toBe('尸王');
    expect(bossTitle({ ...b, alive: 0, respawnMs: 754_000 })).toBe('尸王 12:34');
    expect(bossTitle({ ...b, alive: 0, respawnMs: 0 })).toBe('尸王 即将刷新');
    expect(bossTitle({ ...b, name: '虹魔猪卫', count: 4, alive: 3, respawnMs: 61_000 }, true)).toBe('虹魔猪卫x4(全图) 存活3 1:01');
    expect([bossCountdown(500), bossCountdown(3_600_000), bossCountdown(7_384_000)]).toEqual(['0:01', '1:00:00', '2:03:04']);
  });
});
