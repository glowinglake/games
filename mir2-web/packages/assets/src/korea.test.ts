import { describe, expect, it } from 'vitest';
import { isKoreaOnly, KOREA_FILL_LIBRARIES, KOREA_ONLY_LIBRARIES, matchKoreaEntries, usesKorea } from './korea';

describe('Korean client source (M10)', () => {
  it('matches <Lib>.wil and <Lib>.WIX in Korea Client/Data without case', () => {
    const entries = ['Korea Client/Data/Mon22.wil', 'Korea Client/Data/Mon22.WIX', 'Korea Client/Data/Objects9.wil'];
    expect(matchKoreaEntries(entries, ['mon22', 'objects9'])).toEqual({
      found: ['Korea Client/Data/Mon22.wil', 'Korea Client/Data/Mon22.WIX', 'Korea Client/Data/Objects9.wil'],
      missing: ['objects9.wix'],
    });
  });

  it('never merges the libraries whose Korean art differs, and keeps the two lists apart', () => {
    for (const l of ['mon2', 'mon6', 'mon11', 'mon15', 'hum', 'weapon']) expect(usesKorea(l)).toBe(false);
    expect(KOREA_FILL_LIBRARIES.filter((l) => KOREA_ONLY_LIBRARIES.includes(l))).toEqual([]);
    expect([isKoreaOnly('Objects9'), isKoreaOnly('objects'), usesKorea('Tiles')]).toEqual([true, false, true]);
  });
});
