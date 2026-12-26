import { describe, expect, it } from 'vitest';
import { scriptedRng } from '../util/scriptedRng';
import {
  amuletUses, bubbleDamage, canTrain, charStatusOf, checkMagicLevelUp, clientCanCast, fireHitPower, getPower, getPower13,
  halfMoonPower, healPower, isAmuletKind, isWarriorSkill, magicAttackPower, mPow, nextTrain, passiveHitBonus, powerHitPlus,
  rangePower, spellPoint, statusBit, thrustPower, trainPoints, type MagicDef, type UserMagic,
} from './magic';

/** GeeM2 Magic rows (MagID, EffectType, Effect, Spell, Power, MaxPower, DefSpell, DefPower, DefMaxPower, Job, NeedL, LTrain, Delay). */
function def(f: Partial<MagicDef> & Pick<MagicDef, 'id'>): MagicDef {
  return {
    name: '', effectType: 0, effect: 0, spell: 0, power: 0, maxPower: 0, defSpell: 0, defPower: 0, defMaxPower: 0, job: 0,
    needLevel: [1, 1, 1], maxTrain: [1, 1, 1], delay: 0, ...f,
  };
}
const FIREBALL = def({ id: 1, effectType: 1, effect: 1, spell: 4, power: 8, maxPower: 8, defSpell: 1, defPower: 2, defMaxPower: 2, job: 1, needLevel: [7, 9, 11], maxTrain: [20, 35, 70], delay: 60 });
const HEALING = def({ id: 2, effectType: 2, effect: 2, spell: 7, power: 14, maxPower: 14, job: 2, needLevel: [7, 11, 16], maxTrain: [15, 35, 70], delay: 40 });
const GREAT_FIREBALL = def({ id: 5, effectType: 1, effect: 3, spell: 3, power: 6, maxPower: 6, defSpell: 5, defPower: 10, defMaxPower: 10, job: 1 });
const POISONING = def({ id: 6, effectType: 2, effect: 4, spell: 4, job: 2 });
const HELLFIRE = def({ id: 9, effectType: 5, effect: 7, spell: 10, power: 14, maxPower: 14, defSpell: 10, defPower: 6, defMaxPower: 6, job: 1 });
const THUNDERBOLT = def({ id: 11, effectType: 7, effect: 9, spell: 12, power: 8, maxPower: 28, defSpell: 6, defPower: 9, defMaxPower: 9, job: 1 });
const STORM = def({ id: 24, effectType: 4, effect: 22, spell: 35, power: 10, maxPower: 30, defSpell: 20, defPower: 10, defMaxPower: 30, job: 1 });
const HALF_MOON = def({ id: 25, effect: 23, defSpell: 3 });

describe('skill power (Magic.pas:55-79)', () => {
  it('MPow = Power + Random(MaxPower - Power); Random(0) takes no value', () => {
    expect(mPow(scriptedRng([]), FIREBALL)).toBe(8);
    expect(mPow(scriptedRng([7]), THUNDERBOLT)).toBe(15);
  });

  it('GetPower = Round(p / 4 * (level + 1)) + DefPower (banker\'s rounding)', () => {
    // Fireball: Round(8/4*1) + 2 = 4 ... Round(8) + 2 = 10. Healing 14: Round(3.5) = 4, 7, Round(10.5) = 10, 14.
    expect([0, 3].map((lv) => getPower(scriptedRng([]), FIREBALL, lv, 8))).toEqual([4, 10]);
    expect([0, 1, 2, 3].map((lv) => getPower(scriptedRng([]), HEALING, lv, 14))).toEqual([4, 7, 10, 14]);
    // Great Fireball: Round(6/4) = 2 + 10 = 12; level 3: 6 + 10 = 16.
    expect([0, 3].map((lv) => getPower(scriptedRng([]), GREAT_FIREBALL, lv, 6))).toEqual([12, 16]);
    // Thunder Storm: Round(10/4) = Round(2.5) = 2, + DefPower 10 + Random(30 - 10) = 5.
    expect(getPower(scriptedRng([5]), STORM, 0, 10)).toBe(17);
  });

  it('GetPower13(n) = Round((n - n/3) / 4 * (level + 1) + n/3 + DefPower)', () => {
    // n = 40: 26.67 / 4 + 13.33 = 20 at level 0; 40 at level 3. n = 30: 5 + 10 = 15; 30.
    expect([0, 3].map((lv) => getPower13(scriptedRng([]), POISONING, lv, 40))).toEqual([20, 40]);
    expect([0, 3].map((lv) => getPower13(scriptedRng([]), POISONING, lv, 30))).toEqual([15, 30]);
  });

  it('GetRPow rolls inside lo..hi; a flat range gives lo without a roll', () => {
    expect(rangePower(scriptedRng([1]), { lo: 2, hi: 5 })).toBe(3);
    expect(rangePower(scriptedRng([]), { lo: 5, hi: 5 })).toBe(5);
  });

  it('GetAttackPower(base + lo, hi - lo + 1): base + lo + Random(hi - lo + 2) without luck', () => {
    expect(magicAttackPower(scriptedRng([3]), 4, { lo: 1, hi: 3 })).toBe(8);
    expect(magicAttackPower(scriptedRng([0]), 4, { lo: 0, hi: 0 })).toBe(4);
    // Healing: base + SC.lo * 2 + Random((hi - lo) * 2 + 2): 4 + 2 + 3 = 9.
    expect(healPower(scriptedRng([3]), 4, { lo: 1, hi: 2 })).toBe(9);
  });
});

describe('MP cost and the client gate (ObjBase.pas:21698-21701, ClMain.pas:2362-2392)', () => {
  it('GetSpellPoint = Round(Spell / 4 * (level + 1)) + DefSpell', () => {
    expect([0, 3].map((lv) => spellPoint(FIREBALL, lv))).toEqual([2, 5]);
    // Hellfire 10 + 10: Round(2.5) = 2, 5, Round(7.5) = 8, 10.
    expect([0, 1, 2, 3].map((lv) => spellPoint(HELLFIRE, lv))).toEqual([12, 15, 18, 20]);
    // Great Fireball 3 + 5: Round(0.75) = 1, Round(1.5) = 2, Round(2.25) = 2, 3.
    expect([0, 1, 2, 3].map((lv) => spellPoint(GREAT_FIREBALL, lv))).toEqual([6, 7, 7, 8]);
    expect(spellPoint(HALF_MOON, 2)).toBe(3);
  });

  it('the client checks Spell + DefSpell; warrior skills always pass', () => {
    expect([clientCanCast(FIREBALL, 5), clientCanCast(FIREBALL, 4), clientCanCast(HALF_MOON, 0)]).toEqual([true, false, true]);
  });

  it('warrior skills skip DoSpell (IsWarrSkill)', () => {
    expect([3, 4, 7, 12, 25, 26, 27].every(isWarriorSkill)).toBe(true);
    expect([1, 2, 31].some(isWarriorSkill)).toBe(false);
  });
});

describe('training (Magic.pas:723-729, ObjBase.pas:21815-21848)', () => {
  it('trains while level < 3 and NeedL of the next level <= the character level', () => {
    const m = (level: number): UserMagic => ({ id: 1, level, train: 0, key: 0 });
    expect([canTrain(FIREBALL, m(0), 7), canTrain(FIREBALL, m(0), 6), canTrain(FIREBALL, m(1), 8), canTrain(FIREBALL, m(1), 9), canTrain(FIREBALL, m(3), 99)])
      .toEqual([true, false, false, true, false]);
  });

  it('gains Random(3) + 1 points', () => {
    expect([trainPoints(scriptedRng([0])), trainPoints(scriptedRng([2]))]).toEqual([1, 3]);
  });

  it('levels up once when MaxTrain[level] <= train and keeps the rest', () => {
    const m: UserMagic = { id: 1, level: 0, train: 21, key: 0 };
    expect(checkMagicLevelUp(FIREBALL, m)).toBe(true);
    expect(m).toEqual({ id: 1, level: 1, train: 1, key: 0 });
    const n: UserMagic = { id: 1, level: 1, train: 34, key: 0 };
    expect(checkMagicLevelUp(FIREBALL, n)).toBe(false);
    const top: UserMagic = { id: 1, level: 3, train: 500, key: 0 };
    expect(checkMagicLevelUp(FIREBALL, top)).toBe(false);
    expect([nextTrain(FIREBALL, 0), nextTrain(FIREBALL, 2), nextTrain(FIREBALL, 3)]).toEqual([20, 70, null]);
  });
});

describe('warrior formulas (ObjBase.pas:18586-18640, 22118-22196)', () => {
  it('passive accuracy: Fencing 9/3, Slaying 3/3, Spirit 8/3 per level (Round)', () => {
    expect([passiveHitBonus(3, 0), passiveHitBonus(3, 2), passiveHitBonus(7, 3), passiveHitBonus(4, 1), passiveHitBonus(4, 2), passiveHitBonus(4, 3)])
      .toEqual([0, 6, 3, 3, 5, 8]);
    expect(passiveHitBonus(1, 3)).toBe(0);
  });

  it('Slaying adds DEFHIT + level; Flaming Sword adds (4 + 4 * level) * 10 %', () => {
    expect([powerHitPlus(0), powerHitPlus(3)]).toEqual([5, 8]);
    expect([fireHitPower(10, 0), fireHitPower(10, 3)]).toEqual([14, 26]);
  });

  it('Thrusting hits for power / 5 * (level + 2); Half Moon for power / 13 * (level + 2)', () => {
    expect([thrustPower(10, 0), thrustPower(10, 3)]).toEqual([4, 10]);
    expect([halfMoonPower(10, 0), halfMoonPower(10, 3)]).toEqual([2, 4]);
  });
});

describe('status bits, Magic Shield and amulets', () => {
  it('GetCharStatus: $80000000 shr slot for every active slot, OR the low 20 bits of the extra state', () => {
    expect(statusBit(0) >>> 0).toBe(0x80000000);
    const t = new Array(12).fill(0);
    t[8] = 1;
    t[11] = 3;
    expect(charStatusOf(t)).toBe(0x00900000);
    expect(charStatusOf(t, 2)).toBe(0x00900002);
    t[0] = 5;
    expect(charStatusOf(t)).toBe(0x80900000);
  });

  it('Magic Shield keeps 16 / 13 / 10 / 7 % of the damage for levels 0..3', () => {
    expect([bubbleDamage(100, 0), bubbleDamage(100, 1), bubbleDamage(100, 2), bubbleDamage(100, 3), bubbleDamage(7, 0)])
      .toEqual([16, 13, 10, 7, 1]);
    expect([bubbleDamage(100, -1), bubbleDamage(100, 5)]).toEqual([16, 7]);
  });

  it('amulet uses = Round(Dura / 100); kind 1 = Shape 5, kind 2 = Shape <= 2 (StdMode 25)', () => {
    expect([amuletUses(10000), amuletUses(50), amuletUses(150)]).toEqual([100, 0, 2]);
    expect([isAmuletKind(25, 5, 1), isAmuletKind(25, 1, 2), isAmuletKind(25, 5, 2), isAmuletKind(25, 2, 1), isAmuletKind(4, 5, 1)])
      .toEqual([true, true, false, false, false]);
  });
});

describe('scaleMagicTrain (server option MIR2_SKILL_TRAIN_DIVISOR, not Delphi)', () => {
  it('divides the train points per level, rounds up, keeps at least 10 and never raises a smaller value', async () => {
    const { scaleMagicTrain } = await import('./magic');
    const def = { maxTrain: [5, 400, 1001] } as unknown as Parameters<typeof scaleMagicTrain>[0];
    expect(scaleMagicTrain(def, 20).maxTrain).toEqual([5, 20, 51]);
    expect(scaleMagicTrain(def, 1000).maxTrain).toEqual([5, 10, 10]);
    expect(scaleMagicTrain(def, 1)).toBe(def);
  });
});

describe('areaScale (not Delphi): how much larger the client draws an area spell of a bigger radius', () => {
  it('covers (2r + 1) tiles of the 5-tile art, never smaller than the art, 1 for no radius', async () => {
    const { areaScale } = await import('./magic');
    expect([0, 1, 2].map(areaScale)).toEqual([1, 1, 1]);
    expect([3, 5].map(areaScale)).toEqual([1.4, 2.2]);
  });
});

describe('魔法恢复 manaRecoverAmount / hpRecoverAmount (not Delphi)', () => {
  it('gives back 25/33/50/67 % of spell damage as MP and 5/7/9/12 % as HP for levels 0..3, clamping the level', async () => {
    const { hpRecoverAmount, isPassiveMagic, manaRecoverAmount, SKILL_MANA_RECOVER } = await import('./magic');
    expect([0, 1, 2, 3].map((lv) => manaRecoverAmount(420, lv))).toEqual([105, 138, 210, 281]);
    expect([0, 1, 2, 3].map((lv) => hpRecoverAmount(420, lv))).toEqual([21, 29, 37, 50]);
    expect([manaRecoverAmount(42, -1), manaRecoverAmount(42, 9), hpRecoverAmount(42, 9)]).toEqual([10, 28, 5]);
    expect([manaRecoverAmount(0, 3), manaRecoverAmount(-10, 3), manaRecoverAmount(1, 3), hpRecoverAmount(8, 3)]).toEqual([0, 0, 0, 0]);
    expect([isPassiveMagic(SKILL_MANA_RECOVER), isPassiveMagic(11), isPassiveMagic(31)]).toEqual([true, false, false]);
  });
});