import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import type { LibraryLoader } from '../assets/libLoader';
import { FULL_MAP_AREA, fullMapLayout, MiniMapView } from './miniMapView';

function makeLoader(w: number, h: number): LibraryLoader {
  return {
    manifest: async () => ({ name: 'mmap', frameCount: 200, chunkSize: 200, blend: 'normal', chunks: [] }),
    frame: async () => ({ texture: Texture.EMPTY, width: w, height: h, offX: 0, offY: 0 }),
  } as unknown as LibraryLoader;
}

const flush = () => new Promise((r) => setTimeout(r, 0));

describe('full region map (client option, not Delphi)', () => {
  it('scales the whole mmap picture to fit the screen area, centred', () => {
    // 比奇省: mmap 1050 x 700 -> scale 760/1050.
    const l = fullMapLayout(1050, 700);
    expect(l.scale).toBeCloseTo(FULL_MAP_AREA.w / 1050);
    expect(l.w).toBe(Math.round(1050 * l.scale));
    expect(l.x).toBe(FULL_MAP_AREA.x + Math.floor((FULL_MAP_AREA.w - l.w) / 2));
    expect(l.y).toBe(FULL_MAP_AREA.y + Math.floor((FULL_MAP_AREA.h - l.h) / 2));
    // A dungeon picture 600 x 399 is not enlarged past 1:1.
    expect(fullMapLayout(600, 399).scale).toBe(1);
  });

  it('Tab opens it: asks for the minimap index without turning the small minimap on', async () => {
    let requests = 0;
    const mm = new MiniMapView(makeLoader(1050, 700), () => requests++);
    mm.toggleFull();
    expect([mm.fullOpen, requests]).toEqual([true, 1]);
    mm.setMapIndex(101);
    await flush();
    expect(mm.mode).toBe(0);
    mm.update({ x: 289, y: 618, name: 'Me' }, [], new Set(), 0, '比奇省');
    expect(mm.fullView.visible).toBe(true);
    expect(mm.view.visible).toBe(false);
    mm.toggleFull();
    mm.update({ x: 289, y: 618, name: 'Me' }, [], new Set(), 0, '比奇省');
    expect(mm.fullView.visible).toBe(false);
  });

  it('shows every known actor (no 20-cell radar limit) and the self dot at its scaled position', async () => {
    const mm = new MiniMapView(makeLoader(1050, 700), () => {});
    mm.toggleFull();
    mm.setMapIndex(101);
    await flush();
    const far = { x: 600, y: 100, name: 'Far', race: 81, dead: false, isSelf: false };
    mm.update({ x: 289, y: 618, name: 'Me' }, [far], new Set(), 0, '比奇省');
    const l = fullMapLayout(1050, 700);
    expect(mm.fullDots()).toEqual([
      { x: l.x + Math.floor(((600 * 48) / 32) * l.scale), y: l.y + Math.floor(100 * l.scale) },
      { x: l.x + Math.floor(((289 * 48) / 32) * l.scale), y: l.y + Math.floor(618 * l.scale) },
    ]);
    expect(mm.fullTitle()).toBe('比奇省 289:618');
  });

  it('closes when the map has no minimap (SM_READMINIMAP_FAIL) and reopens its request after a map change', () => {
    let requests = 0;
    const mm = new MiniMapView(makeLoader(600, 399), () => requests++);
    mm.toggleFull();
    mm.clear();
    expect(mm.fullOpen).toBe(false);
    mm.toggleFull();
    mm.setMapIndex(1);
    mm.resetForMapChange();
    expect(requests).toBe(3);
  });
});

describe('minimap across map changes', () => {
  it('keeps the mode through a map without a minimap and shows it again on the next map that has one', () => {
    let requests = 0;
    const mm = new MiniMapView(makeLoader(600, 399), () => requests++);
    mm.cycleMode();
    mm.setMapIndex(1);
    mm.cycleMode(); // opaque
    expect(mm.mode).toBe(2);
    mm.resetForMapChange(); // into a house
    expect(mm.unavailable()).toBe(false); // no "没有可用的小地图" message
    expect(mm.mode).toBe(2);
    expect(mm.debugState().visible).toBe(false);
    mm.resetForMapChange(); // back outside
    expect(requests).toBe(3);
    mm.setMapIndex(1);
    expect(mm.debugState()).toMatchObject({ visible: true, mode: 2 });
  });

  it("turns off and reports when the player's own request fails", () => {
    const mm = new MiniMapView(makeLoader(600, 399), () => {});
    mm.cycleMode();
    expect(mm.unavailable()).toBe(true);
    expect(mm.mode).toBe(0);
  });
});

describe('minimap mode across logins', () => {
  it('restores a saved mode without a message where the map has no minimap, and reports changes', () => {
    let requests = 0;
    const changes: number[] = [];
    const mm = new MiniMapView(makeLoader(600, 399), () => requests++);
    mm.onModeChange = (m) => changes.push(m);
    mm.restore(2);
    expect(requests).toBe(1);
    mm.setMapIndex(1);
    expect(mm.debugState()).toMatchObject({ visible: true, mode: 2 });
    mm.cycleMode(); // solid -> hidden
    expect(changes).toEqual([0]);
    const house = new MiniMapView(makeLoader(600, 399), () => {});
    house.restore(1);
    expect([house.unavailable(), house.mode]).toEqual([false, 1]);
  });

  it('does nothing for a saved hidden mode', () => {
    let requests = 0;
    new MiniMapView(makeLoader(600, 399), () => requests++).restore(0);
    expect(requests).toBe(0);
  });
});

describe('gate markers (not Delphi)', () => {
  it('marks entrances to regions and dungeons, not doors into town buildings', async () => {
    const { isEntranceGate } = await import('./miniMapView');
    expect(['D001', 'dygw', 'fox01', '2', '12', '0101', '1001', '10123'].map(isEntranceGate)).toEqual([
      true, true, true, true, true, false, false, false,
    ]);
  });

  it('draws the entrances on the full map', () => {
    const mm = new MiniMapView(makeLoader(600, 399), () => {});
    mm.setGates([{ x: 100, y: 50, to: 'D001', toTitle: '比奇矿区' }, { x: 120, y: 60, to: '0108' }, { x: 10, y: 10, to: 'D2' }]);
    mm.toggleFull();
    mm.setMapIndex(1);
    return new Promise<void>((done) => setTimeout(() => {
      mm.update({ x: 289, y: 618, name: 'me' }, [], new Set(), 0, '比奇省');
      const l = fullMapLayout(600, 399);
      expect(mm.fullGates()).toEqual([
        { x: l.x + Math.floor(150 * l.scale), y: l.y + Math.floor(50 * l.scale) },
        { x: l.x + Math.floor(15 * l.scale), y: l.y + Math.floor(10 * l.scale) },
      ]);
      // The destination title beside each marker; the map id when the server sent no title.
      expect(mm.fullGateTitles()).toEqual(['比奇矿区', 'D2']);
      mm.setGates([{ x: 100, y: 50, to: 'D001', toTitle: '比奇矿区' }]);
      mm.update({ x: 289, y: 618, name: 'me' }, [], new Set(), 0, '比奇省');
      expect(mm.fullGateTitles()).toEqual(['比奇矿区']);
      done();
    }, 0));
  });
});

describe('gateLabelWidth', () => {
  it('counts 12 px per CJK character and 6 px per other character', async () => {
    const { gateLabelWidth } = await import('./miniMapView');
    expect([gateLabelWidth('疾风殿'), gateLabelWidth('D2'), gateLabelWidth('')]).toEqual([36, 12, 0]);
  });
});

describe('groupGates', () => {
  it('joins gate cells to the same map that touch, keeps other maps and far cells apart', async () => {
    const { groupGates } = await import('./miniMapView');
    const edge = Array.from({ length: 5 }, (_, i) => ({ x: 10 + i, y: 0, to: '2' }));
    expect(groupGates([...edge, { x: 12, y: 1, to: 'D001' }, { x: 40, y: 0, to: '2' }])).toEqual([
      { x: 12, y: 0, to: '2' },
      { x: 12, y: 1, to: 'D001' },
      { x: 40, y: 0, to: '2' },
    ]);
  });
});

describe('monster dots (not Delphi)', () => {
  const me = { x: 100, y: 100, name: 'Me' };

  it('draws every monster of the map on the full map, except inside the view range (the live actors draw those)', async () => {
    const mm = new MiniMapView(makeLoader(1050, 700), () => {});
    mm.toggleFull();
    mm.setMapIndex(101);
    await flush();
    mm.setMonsterDots([[600, 500], [112, 112], [113, 100]]);
    mm.update(me, [], new Set(), 0, '比奇省');
    const l = fullMapLayout(1050, 700);
    const at = (x: number, y: number) => ({ x: l.x + Math.floor(((x * 48) / 32) * l.scale) - 1, y: l.y + Math.floor(y * l.scale) - 1 });
    expect(mm.fullMonsters()).toEqual([at(600, 500), at(113, 100)]);
    // The player walks: 112,112 leaves the view range, 113,100 does not come back.
    mm.update({ ...me, x: 125 }, [], new Set(), 0, '比奇省');
    expect(mm.fullMonsters()).toEqual([at(600, 500), at(112, 112)]);
  });

  it('draws the monsters inside the crop on the small map, and a new list or a new map replaces them', async () => {
    const mm = new MiniMapView(makeLoader(1050, 700), () => {});
    mm.cycleMode();
    mm.setMapIndex(101);
    await flush();
    // Crop: srcX = 150 - 60 = 90, srcY = 100 - 60 = 40. 130,100 is at 105,60; 600,500 is off it.
    mm.setMonsterDots([[130, 100], [600, 500]]);
    mm.update(me, [], new Set(), 0);
    expect(mm.miniMonsters()).toEqual([{ x: 105, y: 60 }]);
    mm.setMonsterDots([]);
    mm.update(me, [], new Set(), 0);
    expect(mm.miniMonsters()).toEqual([]);
    mm.setMonsterDots([[130, 100]]);
    mm.update(me, [], new Set(), 0);
    mm.resetForMapChange();
    mm.setMapIndex(101);
    await flush();
    mm.update(me, [], new Set(), 0);
    expect(mm.miniMonsters()).toEqual([]);
  });
});
