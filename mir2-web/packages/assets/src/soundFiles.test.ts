import { describe, expect, it } from 'vitest';
import { neededSoundIds, resolveWavEntries, SOUND_LIST_ENTRY, spawnAppearances, SUMMON_APPEARANCES, WAV_FOLDERS } from './soundFiles';

describe('neededSoundIds', () => {
  it('has the human, skill and monster sounds', () => {
    const ids = neededSoundIds();
    expect([ids.includes(1), ids.includes(145), ids.includes(10010), ids.includes(10332), ids.includes(570), ids.includes(1906)]).toEqual([
      true, true, true, true, true, true,
    ]);
    expect(ids.includes(10342)).toBe(false);
    expect(ids).toEqual([...ids].sort((a, b) => a - b));
  });

  it('adds the sounds of the given monster appearances (200 + appr * 10 + k, k 0-6)', () => {
    const ids = neededSoundIds([110]);
    expect([1300, 1306].every((id) => ids.includes(id))).toBe(true);
    expect(ids.includes(1307)).toBe(false);
  });
});

describe('spawnAppearances', () => {
  it('lists the Appr of every monster spawned on the given maps, plus the summons', () => {
    const mongen = ['0 10 10 鸡 5 3 1', 'D001 20 20 红野猪 5 1 10', 'X 1 1 蝎蛇 1 1 1', '0 1 1 无名 1 1 1'].join('\n');
    const appr = new Map([['鸡', 160], ['红野猪', 110], ['蝎蛇', 130]]);
    expect(spawnAppearances(mongen, (n) => appr.get(n), new Set(['0', 'D001']))).toEqual([...SUMMON_APPEARANCES, 110, 160].sort((a, b) => a - b));
  });
});

describe('resolveWavEntries', () => {
  it('takes the first folder that has the file, ignores case, skips silent ids and lists missing files', () => {
    const entries = [SOUND_LIST_ENTRY, `${WAV_FOLDERS[0]}M1-1.WAV`, `${WAV_FOLDERS[2]}m1-1.wav`, `${WAV_FOLDERS[2]}1.wav`];
    const list = new Map([[1, 'wav\\1.wav'], [10010, 'wav\\M1-1.wav'], [10011, 'wav\\M1-2.wav']]);
    const r = resolveWavEntries(entries, list, [1, 2, 10010, 10011]);
    expect([...r.found]).toEqual([[1, `${WAV_FOLDERS[2]}1.wav`], [10010, `${WAV_FOLDERS[0]}M1-1.WAV`]]);
    expect(r.missing).toEqual([10011]);
  });
});
