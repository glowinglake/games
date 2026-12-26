import { describe, expect, it } from 'vitest';
import { JOB_TAOIST, JOB_WARRIOR, JOB_WIZARD } from './rules';
import { calcGetExp, hitSpeedPoints, levelAbility, levelExp, parseExpsIni, scaleExpConfig } from './levels';

const INI = '[Exp]\r\nHighLevel=1000\r\nHighLevelKillMonFixExp=1\r\nLevel1=100\r\nLevel2=200\r\nLevel3=300\r\n';

describe('parseExpsIni / levelExp (GeeM2 Exps.ini, ObjBase.pas:19184-19194)', () => {
  it('reads LevelN and HighLevelKillMonFixExp', () => {
    const cfg = parseExpsIni(INI);
    expect(cfg.needExps).toEqual([0, 100, 200, 300]);
    expect(cfg.highLevelKillMonFixExp).toBe(true);
    expect(levelExp(cfg, 1)).toBe(100);
    expect(levelExp(cfg, 3)).toBe(300);
    expect(levelExp(cfg, 9)).toBe(300);
  });

  it('reads only the [Exp] section', () => {
    const cfg = parseExpsIni('[Exp]\nLevel1=100\nLevel2=200\n[HeroExp]\nLevel1=999\nLevel2=999\nLevel3=999\n');
    expect(cfg.needExps).toEqual([0, 100, 200]);
  });

  it('fails on a gap in the table', () => {
    expect(() => parseExpsIni('Level1=100\nLevel3=300\n')).toThrow('Level2');
  });
});

describe('calcGetExp (ObjBase.pas:2250-2261)', () => {
  it('gives the full exp below monster level + 10 or with HighLevelKillMonFixExp', () => {
    expect(calcGetExp(1, 10, 15, false)).toBe(15);
    expect(calcGetExp(40, 2, 9, true)).toBe(9);
  });

  it('reduces exp by exp/15 per level above monster level + 10, at least 1', () => {
    // Half-orc: level 15, exp 30. Player level 27: 30 - Round(2 * 2) = 26.
    expect(calcGetExp(27, 15, 30, false)).toBe(26);
    // Hen: level 2, exp 9. Player level 40: 9 - Round(0.6 * 28) = 9 - 17 -> 1.
    expect(calcGetExp(40, 2, 9, false)).toBe(1);
  });
});

describe('levelAbility (ObjBase.pas:1874-1936)', () => {
  it('matches the research table for the warrior', () => {
    const l1 = levelAbility(JOB_WARRIOR, 1);
    expect([l1.maxHp, l1.maxMp, l1.dc, l1.ac]).toEqual([19, 15, { lo: 1, hi: 1 }, { lo: 0, hi: 0 }]);
    expect([l1.maxWeight, l1.maxWearWeight, l1.maxHandWeight]).toEqual([50, 15, 12]);
    const l10 = levelAbility(JOB_WARRIOR, 10);
    expect([l10.maxHp, l10.maxMp, l10.dc, l10.ac]).toEqual([89, 46, { lo: 1, hi: 2 }, { lo: 0, hi: 1 }]);
    const l50 = levelAbility(JOB_WARRIOR, 50);
    expect([l50.maxHp, l50.maxMp, l50.dc, l50.ac]).toEqual([989, 186, { lo: 9, hi: 10 }, { lo: 0, hi: 7 }]);
  });

  it('matches the research table for the wizard and the taoist', () => {
    const w1 = levelAbility(JOB_WIZARD, 1);
    expect([w1.maxHp, w1.maxMp, w1.mc, w1.dc]).toEqual([16, 18, { lo: 0, hi: 1 }, { lo: 0, hi: 1 }]);
    const w25 = levelAbility(JOB_WIZARD, 25);
    expect([w25.maxHp, w25.maxMp, w25.mc]).toEqual([101, 398, { lo: 2, hi: 3 }]);
    const t1 = levelAbility(JOB_TAOIST, 1);
    expect([t1.maxHp, t1.maxMp, t1.sc, t1.mac]).toEqual([17, 13, { lo: 0, hi: 1 }, { lo: 0, hi: 1 }]);
    const t10 = levelAbility(JOB_TAOIST, 10);
    expect([t10.maxHp, t10.maxMp, t10.mac]).toEqual([56, 41, { lo: 1, hi: 3 }]);
    const t45 = levelAbility(JOB_TAOIST, 45);
    expect([t45.maxHp, t45.maxMp, t45.sc, t45.mac]).toEqual([464, 570, { lo: 5, hi: 6 }, { lo: 4, hi: 9 }]);
  });
});

describe('hitSpeedPoints (ObjBase.pas:18563-18567)', () => {
  it('gives accuracy 5 and agility 15, 18 for the taoist', () => {
    expect(hitSpeedPoints(JOB_WARRIOR)).toEqual({ hit: 5, speed: 15 });
    expect(hitSpeedPoints(JOB_TAOIST)).toEqual({ hit: 5, speed: 18 });
  });
});

describe('scaleExpConfig (server option MIR2_EXP_DIVISOR, not Delphi)', () => {
  it('divides every level requirement, rounds up and keeps at least 1', () => {
    const cfg = { needExps: [0, 100, 250, 99_999], highLevelKillMonFixExp: true };
    expect(scaleExpConfig(cfg, 100)).toEqual({ needExps: [0, 1, 3, 1000], highLevelKillMonFixExp: true });
  });

  it('returns the table unchanged for a divisor of 1 or less', () => {
    const cfg = { needExps: [0, 100], highLevelKillMonFixExp: false };
    expect(scaleExpConfig(cfg, 1)).toBe(cfg);
    expect(scaleExpConfig(cfg, 0)).toBe(cfg);
  });
});

