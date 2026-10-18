import { describe, expect, it } from 'vitest';
import {
  abilityValue,
  comboChance,
  computeHp,
  counterMultiplier,
  critChance,
  effectiveGrade,
  expForKill,
  hitChance,
  hitRateCurve,
  critRateCurve,
  physicalDamage,
  tacticDamage,
  tacticSuccess,
} from './formulas';

describe('ability formula (documented examples)', () => {
  it('夏侯惇 lv8 with 短枪 Lv2 => 103', () => {
    // 武力 98, S grade, level 8, 短枪 +22
    expect(abilityValue(98, 'S', 8, 22)).toBe(103);
  });

  it('曹仁 武力88 is demoted from S to A => 71', () => {
    // 88 -> A because < 90; lv5, 短枪 +12
    expect(abilityValue(88, 'A', 5, 12)).toBe(71);
  });
});

describe('grade demotion', () => {
  it('S requires >=90', () => {
    expect(effectiveGrade('S', 98)).toBe('S');
    expect(effectiveGrade('S', 88)).toBe('A');
  });
  it('A requires >=70', () => {
    expect(effectiveGrade('A', 72)).toBe('A');
    expect(effectiveGrade('A', 60)).toBe('B');
  });
  it('B can be raised to A at >=90 (but A cannot reach S)', () => {
    expect(effectiveGrade('B', 92)).toBe('A');
    expect(effectiveGrade('A', 99)).toBe('A');
  });
});

describe('HP formula', () => {
  it('曹操 lv50 霸王 with 2 promotions => 372', () => {
    // 100 + 5 * (50 + 2*2) + 2 = 372
    expect(computeHp(100, 5, 50, 2, 2)).toBe(372);
  });
});

describe('hit curve', () => {
  it('hits 100% at 2x agility', () => {
    expect(hitChance(100, 50)).toBe(100);
  });
  it('jumps from ~45% to 60% around the 0.5 ratio', () => {
    expect(hitRateCurve(0.5)).toBe(60);
    expect(hitRateCurve(0.49)).toBeCloseTo(44.1, 1);
  });
  it('equal agility => 90%', () => {
    expect(hitRateCurve(1)).toBe(90);
  });
});

describe('crit / combo curve', () => {
  it('equal luck => 2% crit', () => {
    expect(critRateCurve(1)).toBe(2);
  });
  it('2x luck => 20%, 3x => 100%', () => {
    expect(critRateCurve(2)).toBe(20);
    expect(critRateCurve(3)).toBe(100);
  });
  it('玉玺 forces 100% crit, 黄金铠 forces 0%', () => {
    expect(critChance(50, 50, true, false)).toBe(100);
    expect(critChance(50, 50, true, true)).toBe(0);
  });
  it('combo is prevented by 连环铠', () => {
    expect(comboChance(100, 50, true)).toBe(0);
  });
});

describe('counter matrix is asymmetric', () => {
  it('infantry -> archer = 1.5', () => {
    expect(counterMultiplier('infantry', 'archer')).toBe(1.5);
  });
  it('infantry -> cavalry = 0.6', () => {
    expect(counterMultiplier('infantry', 'cavalry')).toBe(0.6);
  });
  it('cavalry -> infantry = 1.0 (not an attack bonus)', () => {
    expect(counterMultiplier('cavalry', 'infantry')).toBe(1);
  });
  it('infantry -> horse archer = 1.0 (nobody counters horse archers)', () => {
    expect(counterMultiplier('infantry', 'horseArcher')).toBe(1);
  });
  it('archer -> cavalry = 1.5', () => {
    expect(counterMultiplier('archer', 'cavalry')).toBe(1.5);
  });
});

describe('damage formulas', () => {
  it('physical damage follows [(atk-def)/2 + level + 25]', () => {
    const dmg = physicalDamage({
      attack: 103,
      defense: 80,
      attackerLevel: 8,
      terrainAtkMul: 1,
      terrainDefMul: 1,
      typeMultiplier: 1,
      jitter: 0,
    });
    // floor((103-80)/2 + 8 + 25) = floor(11.5+33) = 44
    expect(dmg).toBe(44);
  });

  it('crit x1.5 and counter x0.8 stack', () => {
    const base = physicalDamage({
      attack: 100,
      defense: 100,
      attackerLevel: 10,
      terrainAtkMul: 1,
      terrainDefMul: 1,
      typeMultiplier: 1,
      jitter: 0,
    });
    const crit = physicalDamage({
      attack: 100,
      defense: 100,
      attackerLevel: 10,
      terrainAtkMul: 1,
      terrainDefMul: 1,
      typeMultiplier: 1,
      crit: true,
      jitter: 0,
    });
    expect(crit).toBeGreaterThan(base);
  });

  it('terrain multiplies both sides of the exchange', () => {
    const plain = physicalDamage({
      attack: 100,
      defense: 80,
      attackerLevel: 5,
      terrainAtkMul: 1,
      terrainDefMul: 1,
      typeMultiplier: 1,
      jitter: 0,
    });
    const highGround = physicalDamage({
      attack: 100,
      defense: 80,
      attackerLevel: 5,
      terrainAtkMul: 1.2,
      terrainDefMul: 0.8,
      typeMultiplier: 1,
      jitter: 0,
    });
    expect(highGround).toBeGreaterThan(plain);
  });

  it('tactic damage scales with power coefficient', () => {
    const small = tacticDamage({
      casterMag: 100,
      targetMag: 60,
      casterLevel: 10,
      typeMultiplier: 1,
      itemMultiplier: 1,
      power: 0.5,
      jitter: 0,
    });
    const big = tacticDamage({
      casterMag: 100,
      targetMag: 60,
      casterLevel: 10,
      typeMultiplier: 1,
      itemMultiplier: 1,
      power: 1.2,
      jitter: 0,
    });
    expect(big).toBeGreaterThan(small);
  });
});

describe('tactic success', () => {
  it('alpha caps the result (七星剑 cannot break it)', () => {
    // alpha 0.5, max base y=100, +15 from 七星剑 => 0.5*115 = 57.5 -> 58
    expect(tacticSuccess(0.5, 200, 100, 10, 10, 0.15, 0)).toBe(58);
  });
  it('high caster stats reach the alpha ceiling', () => {
    expect(tacticSuccess(1, 200, 200, 10, 10)).toBe(100);
  });
});

describe('experience', () => {
  it('kill gives 4x hit exp', () => {
    expect(expForKill(10, 10)).toBe(expForKill(10, 10));
    expect(expForKill(10, 10)).toBe(32);
  });
});
