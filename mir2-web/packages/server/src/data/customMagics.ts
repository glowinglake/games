// Custom skills that are not in GeeM2's Magic table (not Delphi). They load alongside the 1.76 Magic rows so they
// appear in F11, persist in the magics table, and train from level 0 to 3 like any other skill.
import { SKILL_MANA_RECOVER, type MagicDef } from '@mir2/shared/game/magic';

export const MANA_RECOVER_SKILL = '魔法恢复';

export const EXTRA_MAGICS: readonly MagicDef[] = [
  {
    // Wizard passive: regenerates 1/7, 1/6, 1/5, 1/4 of spell damage dealt as MP (levels 0..3).
    // Uses MagIcon[70/71] (effect 35, distinct from 1.76 skills 0..31).
    id: SKILL_MANA_RECOVER,
    name: MANA_RECOVER_SKILL,
    effectType: 0,
    effect: 35,
    spell: 0,
    power: 0,
    maxPower: 0,
    defSpell: 0,
    defPower: 0,
    defMaxPower: 0,
    job: 1,
    needLevel: [15, 25, 35],
    maxTrain: [600, 1200, 2000],
    delay: 0,
  },
];

/**
 * Not Delphi (user decision 2026-12-07): every human (not bot) character of a job gets these custom skills on login if
 * not already learned: wizards get 魔法恢复.
 */
export const HUMAN_JOB_MAGICS: ReadonlyMap<number, readonly number[]> = new Map([
  [1, [SKILL_MANA_RECOVER]],
]);

/** Human character name -> custom skill ids automatically granted on login if not already learned. */
export const HERO_DEFAULT_MAGICS: ReadonlyMap<string, readonly number[]> = new Map([
  ['屠夫', [SKILL_MANA_RECOVER]],
]);

/**
 * Human character name -> extra luck (user decision 2026-12-11). Added to the luck of the worn items on every
 * recalculation. Luck 9 makes every damage roll the maximum (attackPower: Random(10 - luck) is always 0).
 */
export const HERO_LUCK: ReadonlyMap<string, number> = new Map([
  ['屠夫', 9],
]);

/** Human character name -> extra speed multiplier (on top of MIR2_PLAYER_SPEED, capped at MAX_PLAYER_SPEED = 3). */
export const HERO_SPEED_MULTIPLIER: ReadonlyMap<string, number> = new Map([
  ['屠夫', 1.5],
  // User request 2026-12-08: wyy attacks and moves 15% faster.
  ['wyy', 1.15],
]);
