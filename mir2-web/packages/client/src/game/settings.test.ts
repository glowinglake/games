import { describe, expect, it } from 'vitest';
import { AUTO_HUNT_KEY, AUTO_POTION_KEY, SMOOTH_KEY, saveAutoHunt, savedAutoHunt, saveAutoPotion, savedAutoPotion, smoothMovementSetting } from './settings';

function store(init: Record<string, string> = {}): Pick<Storage, 'getItem' | 'setItem'> & { data: Record<string, string> } {
  const data = { ...init };
  return { data, getItem: (k) => data[k] ?? null, setItem: (k, v) => void (data[k] = v) };
}

describe('smoothMovementSetting', () => {
  it('is on by default', () => {
    expect(smoothMovementSetting('', store())).toBe(true);
  });

  it('?smooth=0 turns it off and remembers it; ?smooth=1 turns it back on', () => {
    const s = store();
    expect(smoothMovementSetting('?smooth=0', s)).toBe(false);
    expect(s.data[SMOOTH_KEY]).toBe('0');
    expect(smoothMovementSetting('', s)).toBe(false);
    expect(smoothMovementSetting('?smooth=1', s)).toBe(true);
    expect(smoothMovementSetting('', s)).toBe(true);
  });

  it('works without storage (private mode)', () => {
    expect(smoothMovementSetting('?smooth=0', null)).toBe(false);
    expect(smoothMovementSetting('', null)).toBe(true);
  });
});

describe('minimap mode setting', () => {
  it('saves and reads 0..2, and reads anything else as hidden', async () => {
    const { MINIMAP_KEY, savedMiniMapMode, saveMiniMapMode } = await import('./settings');
    const data = new Map<string, string>();
    const storage = { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v) };
    expect(savedMiniMapMode(storage)).toBe(0);
    saveMiniMapMode(storage, 2);
    expect([data.get(MINIMAP_KEY), savedMiniMapMode(storage)]).toEqual(['2', 2]);
    data.set(MINIMAP_KEY, 'x');
    expect([savedMiniMapMode(storage), savedMiniMapMode(null)]).toEqual([0, 0]);
  });
});

describe('auto potion lines (not Delphi)', () => {
  it('saves and reads the two lines; anything broken is off', () => {
    const store = new Map<string, string>();
    const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
    expect(savedAutoPotion(storage)).toEqual({ hp: 0, mp: 0 });
    saveAutoPotion(storage, { hp: 60, mp: 40 });
    expect(savedAutoPotion(storage)).toEqual({ hp: 60, mp: 40 });
    store.set(AUTO_POTION_KEY, '{"hp":500,"mp":"x"}');
    expect(savedAutoPotion(storage)).toEqual({ hp: 0, mp: 0 });
    store.set(AUTO_POTION_KEY, 'not json');
    expect(savedAutoPotion(null)).toEqual({ hp: 0, mp: 0 });
    expect(savedAutoPotion(storage)).toEqual({ hp: 0, mp: 0 });
  });
});

describe('auto hunt setting (not Delphi)', () => {
  it('saves and reads escapeHp; corrupt or missing values default to 0', () => {
    const map = new Map<string, string>();
    const storage = { getItem: (k: string) => map.get(k) ?? null, setItem: (k: string, v: string) => void map.set(k, v) };
    expect(savedAutoHunt(storage)).toEqual({ escapeHp: 0 });
    saveAutoHunt(storage, { escapeHp: 30 });
    expect(savedAutoHunt(storage)).toEqual({ escapeHp: 30 });
    map.set(AUTO_HUNT_KEY, '{"escapeHp":200}');
    expect(savedAutoHunt(storage)).toEqual({ escapeHp: 0 });
    map.set(AUTO_HUNT_KEY, 'bad');
    expect(savedAutoHunt(storage)).toEqual({ escapeHp: 0 });
    expect(savedAutoHunt(null)).toEqual({ escapeHp: 0 });
  });
});
