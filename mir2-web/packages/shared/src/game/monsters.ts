// Monster races that M2 supports, and the monster feature (shared by the server and the client).
import { makeLong, makeWord } from '../util/delphi';

/** Common/Grobal2.pas:1100-1103. */
export const RC_PLAYOBJECT = 0;
export const RC_ANIMAL = 50;
export const RC_MONSTER = 80;

export type MonsterAi = 'passive' | 'aggressive';

/**
 * Server race -> AI class (UsrEngn.pas:1832-1938). Full 1.76 monster, guard, trainer and castle-structure races.
 */
export const SUPPORTED_RACES: ReadonlyMap<number, MonsterAi> = new Map<number, MonsterAi>([
  [11, 'aggressive'], [12, 'aggressive'], // SuperGuard / PetSuperGuard
  [51, 'passive'], [52, 'passive'], [53, 'passive'], [55, 'passive'], // hen, deer/sheep, wolf, trainer
  [81, 'aggressive'], [82, 'aggressive'], [83, 'aggressive'], [84, 'aggressive'], [85, 'aggressive'],
  [86, 'aggressive'], [87, 'aggressive'], [88, 'aggressive'], [89, 'aggressive'], [90, 'aggressive'],
  [91, 'aggressive'], [92, 'aggressive'], [93, 'aggressive'], [94, 'aggressive'], [95, 'aggressive'],
  [96, 'aggressive'], [97, 'aggressive'],
  [101, 'aggressive'], [102, 'aggressive'], [103, 'aggressive'], [104, 'aggressive'], [105, 'aggressive'],
  [107, 'aggressive'], [110, 'passive'], [111, 'passive'], [112, 'aggressive'],
  [115, 'aggressive'], [116, 'aggressive'], [117, 'aggressive'],
  [207, 'aggressive'], // 魔龙石碑
]);

/** Races that only appear as Taoist summons / castle monsters: 100 skeleton, 113 elf, 114 warrior elf. */
export const SLAVE_RACES: ReadonlySet<number> = new Set([100, 113, 114]);

/** m_boAnimal (UsrEngn.pas:1840-1852, ObjMon.pas/ObjMon2.pas): animals drop nothing on death. */
export const ANIMAL_RACES: ReadonlySet<number> = new Set([51, 52, 53, 82, 84, 85, 90]);

/** Client races (RaceImg) with a frame table in Actor.pas:825-964 GetRaceByPM. */
export const CLIENT_RACE_IMGS: ReadonlySet<number> = new Set([
  9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
  30, 31, 32, 33, 34, 35, 36, 37,
  40, 41, 42, 43, 45, 47, 48, 49, 52, 53, 54, 55,
  60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79,
  98, 99, 100, 101,
]);

/**
 * M10: Appr values whose art is in neither the Shanda nor the Korean client: 恶灵僵尸 142 and 恶灵尸王 143 (Mon15.wil
 * frames 720+; both copies stop before them).
 */
export const NO_ART_APPRS: ReadonlySet<number> = new Set([142, 143]);

/** Why a monster row cannot spawn, or null if it can. */
export function unsupportedReason(race: number, raceImg: number, appr?: number): string | null {
  if (!SUPPORTED_RACES.has(race)) return `race ${race} not ported`;
  if (!CLIENT_RACE_IMGS.has(raceImg)) return `RaceImg ${raceImg} has no client frame table`;
  if (appr !== undefined && NO_ART_APPRS.has(appr)) return `Appr ${appr} has no art in the client libraries`;
  return null;
}

/** Common/Grobal2.pas:2733-2736 MakeMonsterFeature(RaceImg, weapon, Appr). */
export function makeMonsterFeature(raceImg: number, weapon: number, appr: number): number {
  return makeLong(makeWord(raceImg, weapon), appr) >>> 0;
}

/** APPRfeature: bits 16-31. */
export function apprOf(feature: number): number {
  return (feature >>> 16) & 0xffff;
}
