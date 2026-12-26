import { describe, expect, it } from 'vitest';
import { createRng } from '../util/rng';
import { scriptedRng } from '../util/scriptedRng';
import { attackDir, attackPower, frontPosition, hitChance, hitLands, playerPower, struckDamage } from './combat';
import { DR_DOWN, DR_DOWNLEFT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT } from './direction';

describe('attackPower (ObjBase.pas:2416-2449)', () => {
  it('is lo + Random(hi - lo + 1) without luck', () => {
    // Half-orc DC 4-9: Random(6) = 0 -> 4, = 5 -> 9.
    expect(attackPower(scriptedRng([0]), { lo: 4, hi: 9 })).toBe(4);
    expect(attackPower(scriptedRng([5]), { lo: 4, hi: 9 })).toBe(9);
    // Warrior level 1 without a weapon: DC 1-1 -> Random(1) = 0 -> 1.
    expect(attackPower(scriptedRng([0]), { lo: 1, hi: 1 })).toBe(1);
  });

  it('a negative spread counts as 0 (if nPower < 0 then nPower := 0)', () => {
    expect(attackPower(scriptedRng([0]), { lo: 3, hi: 1 })).toBe(3);
  });

  it('luck > 0: Random(10 - min(9, luck)) = 0 gives the maximum', () => {
    expect(attackPower(scriptedRng([0]), { lo: 2, hi: 5 }, 3)).toBe(5);
    expect(attackPower(scriptedRng([1, 2]), { lo: 2, hi: 5 }, 3)).toBe(4);
  });

  it('luck < 0: Random(10 - max(0, -luck)) = 0 gives the minimum', () => {
    expect(attackPower(scriptedRng([3, 0]), { lo: 2, hi: 5 }, -2)).toBe(2);
    expect(attackPower(scriptedRng([3, 1]), { lo: 2, hi: 5 }, -2)).toBe(5);
  });

  it('playerPower scales by m_nPowerRate with banker rounding', () => {
    expect(playerPower(7)).toBe(7);
    expect(playerPower(5, 150)).toBe(8); // 7.5 -> 8
    expect(playerPower(3, 150)).toBe(4); // 4.5 -> 4
  });
});

describe('hitLands (ObjBase.pas:22233-22240)', () => {
  it('misses when attacker hit < Random(target speed)', () => {
    // Warrior accuracy 5 against a hen (SPEED 10): Random(10) in 0..5 hits, 6..9 misses.
    expect(hitLands(scriptedRng([5]), 5, 10, 3)).toBe(true);
    expect(hitLands(scriptedRng([6]), 5, 10, 3)).toBe(false);
  });

  it('never rolls when the target has HIT 0 (quirk: the TARGET accuracy is tested)', () => {
    const r = scriptedRng([]);
    expect(hitLands(r, 0, 99, 0)).toBe(true);
  });

  it('hitChance gives (hit + 1) / speed, capped at 1', () => {
    expect(hitChance(5, 10)).toBeCloseTo(0.6);
    expect(hitChance(5, 15)).toBeCloseTo(0.4);
    expect(hitChance(3, 15)).toBeCloseTo(4 / 15);
    expect(hitChance(14, 15)).toBe(1);
  });

  it('a seeded generator gives the expected hit rate over many rolls', () => {
    const rng = createRng(1234);
    let hits = 0;
    for (let i = 0; i < 20000; i++) if (hitLands(rng, 5, 10, 3)) hits++;
    expect(hits / 20000).toBeCloseTo(0.6, 1);
  });
});

describe('struckDamage (ObjBase.pas:22414-22439)', () => {
  it('subtracts a rolled armour value, never below 0', () => {
    // Warrior level 7: AC 0-1. Random(2) = 1 -> armour 1.
    expect(struckDamage(scriptedRng([1]), { lo: 0, hi: 1 }, 4)).toBe(3);
    expect(struckDamage(scriptedRng([1]), { lo: 0, hi: 1 }, 1)).toBe(0);
  });

  it('monster AC is lo = hi, so the roll is Random(1) = 0', () => {
    expect(struckDamage(scriptedRng([0]), { lo: 1, hi: 1 }, 6)).toBe(5);
  });

  it('adds the undead bonus only for an undead target and positive damage', () => {
    expect(struckDamage(scriptedRng([0]), { lo: 0, hi: 0 }, 3, true, 2)).toBe(5);
    expect(struckDamage(scriptedRng([0]), { lo: 5, hi: 5 }, 3, true, 2)).toBe(0);
    expect(struckDamage(scriptedRng([0]), { lo: 0, hi: 0 }, 3, false, 2)).toBe(3);
  });
});

describe('attackDir (ObjBase.pas:18449-18500)', () => {
  it('gives the direction to a neighbour cell, null otherwise', () => {
    expect(attackDir(10, 10, 9, 10)).toBe(DR_LEFT);
    expect(attackDir(10, 10, 11, 10)).toBe(DR_RIGHT);
    expect(attackDir(10, 10, 10, 9)).toBe(DR_UP);
    expect(attackDir(10, 10, 10, 11)).toBe(DR_DOWN);
    expect(attackDir(10, 10, 9, 9)).toBe(DR_UPLEFT);
    expect(attackDir(10, 10, 11, 9)).toBe(DR_UPRIGHT);
    expect(attackDir(10, 10, 9, 11)).toBe(DR_DOWNLEFT);
    expect(attackDir(10, 10, 10, 10)).toBeNull();
    expect(attackDir(10, 10, 12, 10)).toBeNull();
  });
});

describe('frontPosition (ObjBase.pas:4298-4352)', () => {
  it('steps one cell, except at the map edge', () => {
    expect(frontPosition(5, 5, DR_UPRIGHT, 10, 10)).toEqual({ x: 6, y: 4 });
    expect(frontPosition(9, 5, DR_UPRIGHT, 10, 10)).toEqual({ x: 9, y: 5 });
    expect(frontPosition(0, 0, DR_UP, 10, 10)).toEqual({ x: 0, y: 0 });
    expect(frontPosition(0, 3, DR_DOWNLEFT, 10, 10)).toEqual({ x: 0, y: 3 });
  });
});
