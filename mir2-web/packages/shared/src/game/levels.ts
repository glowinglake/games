// Levels, exp and per-level base stats (M2Server/ObjBase.pas). GeeM2 values come from Exps.ini (decision: GeeM2
// over Delphi defaults where they differ; the per-level factors are equal in both, M2Share.pas:2195-2201).
import { bankersRound } from '../util/delphi';
import { DEF_HIT, DEF_SPEED, type Range } from './combat';
import { JOB_TAOIST, JOB_WARRIOR, JOB_WIZARD } from './rules';

/** Common/Grobal2.pas:1086 MAXLEVEL: GetLevelExp clamps here (ObjBase.pas:19184-19194). */
export const MAX_LEVEL = 500;
/** M2Share.pas:91 MAXUPLEVEL = High(Word): GetExp stops raising the level here. */
export const MAX_UP_LEVEL = 65535;

export interface ExpConfig {
  /** needExps[level] = exp needed to leave that level (index 0 unused). */
  needExps: number[];
  /** Exps.ini HighLevelKillMonFixExp (GeeM2 1; Delphi default False, M2Share.pas:2141). */
  highLevelKillMonFixExp: boolean;
}

/**
 * Reads the [Exp] section of GeeM2 Exps.ini (LevelN=value, HighLevelKillMonFixExp=0|1). Lines before any section count
 * as [Exp]; the other sections ([HeroExp], [GamePetExp], ...) and keys belong to later engines.
 */
export function parseExpsIni(text: string): ExpConfig {
  const needExps: number[] = [0];
  let fix = false;
  let section = 'exp';
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    const sec = /^\[(.*)\]$/.exec(line);
    if (sec) {
      section = sec[1].trim().toLowerCase();
      continue;
    }
    if (section !== 'exp') continue;
    const m = /^Level(\d+)=(\d+)$/.exec(line);
    if (m) {
      needExps[Number(m[1])] = Number(m[2]);
      continue;
    }
    const f = /^HighLevelKillMonFixExp=(\d+)$/.exec(line);
    if (f) fix = Number(f[1]) !== 0;
  }
  for (let i = 1; i < needExps.length; i++) {
    if (needExps[i] === undefined) throw new Error(`Exps.ini: Level${i} is missing`);
  }
  if (needExps.length < 2) throw new Error('Exps.ini: no LevelN entries');
  return { needExps, highLevelKillMonFixExp: fix };
}

/**
 * Server option MIR2_EXP_DIVISOR (not Delphi): every level needs `divisor` times less exp (rounded up, at least 1).
 * A divisor of 1 or less keeps the Exps.ini table.
 */
export function scaleExpConfig(cfg: ExpConfig, divisor: number): ExpConfig {
  if (!(divisor > 1)) return cfg;
  return { ...cfg, needExps: cfg.needExps.map((v, i) => (i === 0 ? v : Math.max(1, Math.ceil(v / divisor)))) };
}

/** ObjBase.pas:19184-19194 GetLevelExp; levels past the table use its last entry. */
export function levelExp(cfg: ExpConfig, level: number): number {
  const l = Math.min(level, MAX_LEVEL, cfg.needExps.length - 1);
  return cfg.needExps[Math.max(1, l)];
}

/** ObjBase.pas:2250-2261 CalcGetExp on the receiving player. */
export function calcGetExp(playerLevel: number, monLevel: number, monExp: number, fixExp: boolean): number {
  let exp: number;
  if (fixExp || playerLevel < monLevel + 10) exp = monExp;
  else exp = monExp - bankersRound((monExp / 15) * (playerLevel - (monLevel + 10)));
  return exp <= 0 ? 1 : exp;
}

export interface LevelAbility {
  maxHp: number;
  maxMp: number;
  dc: Range;
  mc: Range;
  sc: Range;
  ac: Range;
  mac: Range;
  maxWeight: number;
  maxWearWeight: number;
  maxHandWeight: number;
}

const WORD = 65535;
const range = (lo: number, hi: number): Range => ({ lo, hi });

/**
 * ObjBase.pas:1874-1936 RecalcLevelAbilitys. Factors nLevelValueOf* (M2Share.pas:2195-2201, GeeM2 !setup.txt equal):
 * warrior HP L/4 + 4.5, wizard HP L/15 + 1.8, taoist HP L/6 + 2.5, taoist MP L/8. Round = banker's rounding.
 */
export function levelAbility(job: number, level: number): LevelAbility {
  const L = level;
  const R = bankersRound;
  switch (job) {
    case JOB_TAOIST: {
      const n = Math.floor(L / 7);
      const m = R(L / 6);
      return {
        maxHp: Math.min(WORD, 14 + R((L / 6 + 2.5) * L)),
        maxMp: Math.min(WORD, 13 + R((L / 8) * 2.2 * L)),
        maxWeight: 50 + R((L / 4) * L),
        maxWearWeight: 15 + R((L / 50) * L),
        maxHandWeight: 12 + R((L / 42) * L),
        dc: range(Math.max(n - 1, 0), Math.max(1, n)),
        mc: range(0, 0),
        sc: range(Math.max(n - 1, 0), Math.max(1, n)),
        ac: range(0, 0),
        mac: range(Math.floor(m / 2), m + 1),
      };
    }
    case JOB_WIZARD: {
      const n = Math.floor(L / 7);
      return {
        maxHp: Math.min(WORD, 14 + R((L / 15 + 1.8) * L)),
        maxMp: Math.min(WORD, 13 + R((L / 5 + 2) * 2.2 * L)),
        maxWeight: 50 + R((L / 5) * L),
        maxWearWeight: 15 + R((L / 100) * L),
        maxHandWeight: 12 + R((L / 90) * L),
        dc: range(Math.max(n - 1, 0), Math.max(1, n)),
        mc: range(Math.max(n - 1, 0), Math.max(1, n)),
        sc: range(0, 0),
        ac: range(0, 0),
        mac: range(0, 0),
      };
    }
    case JOB_WARRIOR:
    default:
      return {
        maxHp: Math.min(WORD, 14 + R((L / 4 + 4.5 + L / 20) * L)),
        maxMp: Math.min(WORD, 11 + R(L * 3.5)),
        maxWeight: 50 + R((L / 3) * L),
        maxWearWeight: 15 + R((L / 20) * L),
        maxHandWeight: 12 + R((L / 13) * L),
        dc: range(Math.max(Math.floor(L / 5) - 1, 1), Math.max(1, Math.floor(L / 5))),
        sc: range(0, 0),
        mc: range(0, 0),
        ac: range(0, Math.floor(L / 7)),
        mac: range(0, 0),
      };
  }
}

/** ObjBase.pas:18563-18567 RecalcHitSpeed without bonus points: accuracy 5; agility 15, taoist 18. */
export function hitSpeedPoints(job: number): { hit: number; speed: number } {
  return { hit: DEF_HIT, speed: job === JOB_TAOIST ? DEF_SPEED + 3 : DEF_SPEED };
}
