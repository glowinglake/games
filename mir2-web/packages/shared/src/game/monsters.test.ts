import { describe, expect, it } from 'vitest';
import { raceOf } from './feature';
import { apprOf, makeMonsterFeature, SLAVE_RACES, unsupportedReason } from './monsters';

describe('monster feature (Grobal2.pas:2733-2736)', () => {
  it('packs RaceImg, weapon and Appr', () => {
    const f = makeMonsterFeature(19, 0, 100);
    expect(f).toBe(100 * 65536 + 19);
    expect([raceOf(f), apprOf(f)]).toEqual([19, 100]);
  });
});

describe('unsupportedReason', () => {
  it('accepts all ported 1.76 M2-M6 races and rejects post-1.76 ones', () => {
    expect(unsupportedReason(83, 18)).toBeNull();
    expect(unsupportedReason(52, 11)).toBeNull();
    expect(unsupportedReason(82, 19)).toBeNull();
    expect(unsupportedReason(112, 45)).toBeNull();
    expect(unsupportedReason(110, 99)).toBeNull();
    expect(unsupportedReason(207, 75)).toBeNull();
    expect(unsupportedReason(81, 101)).toBeNull();
    expect(unsupportedReason(156, 156)).toBe('race 156 not ported');
    expect(unsupportedReason(81, 250)).toBe('RaceImg 250 has no client frame table');
  });

  it('skips the M10 恶灵 kinds whose art is in neither client', () => {
    expect(unsupportedReason(81, 19, 142)).toBe('Appr 142 has no art in the client libraries');
    expect(unsupportedReason(81, 64, 143)).toBe('Appr 143 has no art in the client libraries');
    expect(unsupportedReason(81, 19, 201)).toBeNull();
  });

  it('keeps the M4/M6 summon races out of the mongen spawns', () => {
    expect(SLAVE_RACES.has(100) && SLAVE_RACES.has(113) && SLAVE_RACES.has(114)).toBe(true);
    expect(unsupportedReason(100, 23)).toBe('race 100 not ported');
  });
});
