/**
 * Combat / growth formulas, reverse-engineered from the 1998 Windows original.
 *
 * Sources (see docs/FIDELITY.md):
 *  - growth grades & ability formula: 轩辕春秋 / PTT / gmerago 实测
 *  - hit / crit / combo piecewise curves: xycq 四小姐帖
 *  - damage formulas: xycq 四小姐帖 + NG 新勢力
 *
 * All percentages are 0..100 unless the name says "fraction".
 */
import type { Grade, Stats } from './types';

export const GRADE_VALUE: Record<Grade, number> = { S: 4, A: 3, B: 2, C: 1 };

export const MAX_LEVEL = 50;
export const PROMOTE_LEVEL_2 = 15;
export const PROMOTE_LEVEL_3 = 30;

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

/**
 * Class growth grade filtered through the character's base stat.
 * S requires >=90; A >=70; B >=50; else C. A B-grade class can be raised to A
 * at >=90 but A/S can never be raised (research §3.4 — the C->B edge is marked
 * uncertain in the source, kept for completeness).
 */
export function effectiveGrade(classGrade: Grade, baseStat: number): Grade {
  let grade = classGrade;
  if (grade === 'S' && baseStat < 90) grade = 'A';
  else if (grade === 'A' && baseStat < 70) grade = 'B';
  else if (grade === 'B' && baseStat < 50) grade = 'C';
  else if (grade === 'B' && baseStat >= 90) grade = 'A';
  else if (grade === 'C' && baseStat >= 70) grade = 'B';
  return grade;
}

/**
 * Ability value formula:
 *   base/2 + 3*grade + (level-3)*grade + equipment
 * Checks against the documented examples:
 *   夏侯惇 武力98 S, lv8, 短枪 Lv2 (+22) => 103
 *   曹仁   武力88 A, lv5, 短枪 Lv1 (+12) => 71
 */
export function abilityValue(
  baseStat: number,
  grade: Grade,
  level: number,
  equipBonus = 0,
): number {
  const g = GRADE_VALUE[grade];
  const levelTerm = Math.max(0, level - 3) * g;
  return Math.floor(baseStat / 2) + 3 * g + levelTerm + equipBonus;
}

/** Grade value used for per-level growth (S=4 ... C=1). */
export function growthPerLevel(grade: Grade): number {
  return GRADE_VALUE[grade];
}

export function computeHp(
  hpBase: number,
  hpGrowth: number,
  level: number,
  promotions: number,
  bonusHp = 0,
  isEnemy = false,
): number {
  const effectiveLevel = isEnemy ? Math.max(1, level - 1) : level;
  return Math.floor(hpBase + hpGrowth * (effectiveLevel + 2 * promotions) + bonusHp);
}

export function computeMp(
  mpBase: number,
  mpGrowth: number,
  level: number,
  promotions: number,
  bonusMp = 0,
  isEnemy = false,
): number {
  const effectiveLevel = isEnemy ? Math.max(1, level - 1) : level;
  return Math.floor(mpBase + mpGrowth * (effectiveLevel + 2 * promotions) + bonusMp);
}

// ---------------------------------------------------------------------------
// Hit / crit / combo curves
// ---------------------------------------------------------------------------

/** Physical hit curve. x = attacker AGI / defender AGI. Returns percent. */
export function hitRateCurve(x: number): number {
  if (x >= 2) return 100;
  if (x >= 1) return 10 * x + 80;
  if (x >= 0.5) return 60 * x + 30;
  if (x >= 1 / 3) return 90 * x;
  return 30;
}

/** Crit / combo curve. x = attacker stat / defender stat. Returns percent. */
export function critRateCurve(x: number): number {
  if (x >= 3) return 100;
  if (x >= 2) return 80 * x - 140;
  if (x >= 1) return 18 * x - 16;
  return 1;
}

export function hitChance(
  attackerAgi: number,
  defenderAgi: number,
  bonusFraction = 0,
): number {
  const base = hitRateCurve(attackerAgi / Math.max(1, defenderAgi));
  return clamp(Math.round(base + bonusFraction * 100), 0, 100);
}

export function critChance(
  attackerLuck: number,
  defenderLuck: number,
  critAlways = false,
  preventCrit = false,
): number {
  if (preventCrit) return 0;
  if (critAlways) return 100;
  return clamp(Math.round(critRateCurve(attackerLuck / Math.max(1, defenderLuck))), 0, 100);
}

export function comboChance(
  attackerAgi: number,
  defenderAgi: number,
  preventCombo = false,
): number {
  if (preventCombo) return 0;
  return clamp(Math.round(critRateCurve(attackerAgi / Math.max(1, defenderAgi))), 0, 100);
}

/**
 * Tactic success:
 *   y = hit curve((caster mag + mor) / (target mag + mor))
 *   r = alpha * (y + hitBonus*100) + resist*100
 * 七星剑 cannot break alpha because the bonus is inside the bracket.
 */
export function tacticSuccess(
  alpha: number,
  casterMag: number,
  casterMor: number,
  targetMag: number,
  targetMor: number,
  hitBonusFraction = 0,
  resistFraction = 0,
): number {
  const x = (casterMag + casterMor) / Math.max(1, targetMag + targetMor);
  const y = hitRateCurve(x);
  const r = alpha * (y + hitBonusFraction * 100) + resistFraction * 100;
  return clamp(Math.round(r), 0, 100);
}

// ---------------------------------------------------------------------------
// Damage
// ---------------------------------------------------------------------------

export interface PhysicalDamageInput {
  attack: number;
  defense: number;
  attackerLevel: number;
  /** Terrain multiplier of the tile the attacker stands on (1.2 / 1.1 / 1.0 / 0.9 / 0.8). */
  terrainAtkMul: number;
  /** Terrain multiplier of the tile the defender stands on. */
  terrainDefMul: number;
  /** Class counter multiplier (1.5 / 0.6 / 1.0). */
  typeMultiplier: number;
  weaponMultiplier?: number;
  crit?: boolean;
  counter?: boolean;
  /** Random jitter -2..+4, supplied by caller via Rng. */
  jitter?: number;
}

/**
 * z = [(attack * terrainAtk - defense * terrainDef) / 2 + level + 25]
 *     * typeMultiplier * weaponMultiplier
 * crit *1.5, counter *0.8, then -2..+4 jitter, minimum 1.
 */
export function physicalDamage(input: PhysicalDamageInput): number {
  const attack = input.attack * input.terrainAtkMul;
  const defense = input.defense * input.terrainDefMul;
  const base = Math.floor((attack - defense) / 2 + input.attackerLevel + 25);
  let damage =
    base * input.typeMultiplier * (input.weaponMultiplier ?? 1);
  if (input.crit) damage *= 1.5;
  if (input.counter) damage *= 0.8;
  damage += input.jitter ?? 0;
  return Math.max(1, Math.floor(damage));
}

export interface TacticDamageInput {
  casterMag: number;
  targetMag: number;
  casterLevel: number;
  /** 1.1 vs 西凉/驯兽, 1.3 vs 木人/土偶, else 1. */
  typeMultiplier: number;
  /** Item bonus (芭蕉扇/五火神焰扇), e.g. 1.2..1.5. */
  itemMultiplier?: number;
  /** Tactic coefficient C (e.g. 巨岩 1.2, 烈火 0.9). */
  power: number;
  resistFraction?: number;
  jitter?: number;
}

/**
 * Z = [(mag - targetMag) / 3 + level + 25] * A * B * C
 * No terrain. Minimum 1.
 */
export function tacticDamage(input: TacticDamageInput): number {
  const base = Math.floor(
    (input.casterMag - input.targetMag) / 3 + input.casterLevel + 25,
  );
  let damage =
    base *
    input.typeMultiplier *
    (input.itemMultiplier ?? 1) *
    input.power;
  damage *= 1 - (input.resistFraction ?? 0);
  damage += input.jitter ?? 0;
  return Math.max(1, Math.floor(damage));
}

/** Asymmetric class counter matrix from community testing. */
export function counterMultiplier(
  attackerFamily: string,
  defenderFamily: string,
): number {
  const defenderIsCavalry = defenderFamily === 'cavalry' || defenderFamily === 'xiliang';
  const defenderIsBeast = defenderFamily === 'beast';
  const defenderIsRanged = defenderFamily === 'archer' || defenderFamily === 'siege';
  const attackerIsInfantry = attackerFamily === 'infantry';
  const attackerIsRanged =
    attackerFamily === 'archer' ||
    attackerFamily === 'horseArcher' ||
    attackerFamily === 'siege';

  if (attackerIsInfantry && defenderIsCavalry) return 0.6;
  if (attackerIsInfantry && defenderIsRanged) return 1.5;
  if (attackerIsRanged && (defenderIsCavalry || defenderIsBeast)) return 1.5;
  return 1;
}

/** Tactic family multipliers (research §2.5). */
export function tacticTypeMultiplier(defenderFamily: string): number {
  if (defenderFamily === 'xiliang' || defenderFamily === 'beast') return 1.1;
  if (defenderFamily === 'puppet') return 1.3;
  return 1;
}

// ---------------------------------------------------------------------------
// Experience (approximation of the documented NG formulas)
// ---------------------------------------------------------------------------

/** EXP for a normal hit against a target of `targetLevel` (kill multiplies x4). */
export function expForHit(attackerLevel: number, targetLevel: number): number {
  const diff = targetLevel - attackerLevel;
  if (diff >= 0) return 8 + 2 * diff;
  return Math.max(1, 8 + diff);
}

export function expForKill(attackerLevel: number, targetLevel: number): number {
  return expForHit(attackerLevel, targetLevel) * 4;
}

/** EXP needed to reach the next level (flat 100 is a documented approximation). */
export const EXP_PER_LEVEL = 100;

export function statsToGauntlet(stats: Stats): number[] {
  return [stats.str, stats.int, stats.lead, stats.agi, stats.luck];
}
