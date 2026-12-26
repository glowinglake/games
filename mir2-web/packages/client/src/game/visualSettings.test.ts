import { describe, expect, it } from 'vitest';
import {
  DEFAULT_VISUAL_SETTINGS,
  loadVisualSettings,
  saveVisualSettings,
  VISUAL_SETTINGS_KEY,
  type VisualSettings,
} from './visualSettings';
import { SMOOTH_KEY } from './settings';

function memStorage(initial: Record<string, string> = {}) {
  const map = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => map.get(k) ?? null,
    setItem: (k: string, v: string) => {
      map.set(k, v);
    },
    map,
  };
}

describe('visualSettings', () => {
  it('defaults to all smoothing enabled with xbrz filter', () => {
    const s = loadVisualSettings('', memStorage());
    expect(s).toEqual(DEFAULT_VISUAL_SETTINGS);
  });

  it('persists and reloads settings from storage and syncs legacy smooth key', () => {
    const store = memStorage();
    const custom: VisualSettings = { filter: 'cas', spellSmooth: false, combatFx: true, smoothMove: false, midFrames: true, midBody: false };
    saveVisualSettings(store, custom);
    expect(store.map.get(SMOOTH_KEY)).toBe('0');
    expect(JSON.parse(store.map.get(VISUAL_SETTINGS_KEY)!)).toEqual(custom);
    expect(loadVisualSettings('', store)).toEqual(custom);
  });

  it('supports URL overrides for filter, smooth and mid', () => {
    const store = memStorage();
    saveVisualSettings(store, { filter: 'xbrz', spellSmooth: true, combatFx: true, smoothMove: true, midFrames: false, midBody: false });
    expect(loadVisualSettings('?filter=off&smooth=0&mid=1', store)).toEqual({
      filter: 'nearest',
      spellSmooth: true,
      combatFx: true,
      smoothMove: false,
      midFrames: true,
      midBody: true,
    });
  });
});
