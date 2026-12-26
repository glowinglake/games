// Which wav files the client needs and where they are in the Shanda RAR (decision 15). The sound list comes from the
// default client folder; the wav files from the folder that has the most of them ("The sec of Legend", 815 files),
// then "The return of Legend" (515), then the default folder (397).
import { HUMAN_SOUND_IDS, magicSound, monsterSound } from '@mir2/shared/assets/sounds';
import { LAST_SKILL_ID } from '@mir2/shared/game/magic';
import { parseMonGen } from '@mir2/shared/game/spawns';

export const SOUND_LIST_ENTRY = 'Shanda Mir 2/Legend of mir/wav/sound.lst';
export const WAV_FOLDERS: readonly string[] = [
  'Shanda Mir 2/The sec of Legend/Wav/',
  'Shanda Mir 2/The return of Legend/wav/',
  'Shanda Mir 2/Legend of mir/wav/',
];

/** M4 summons (变异骷髅 37, 神兽 170): they never come from mongen.txt. */
export const SUMMON_APPEARANCES: readonly number[] = [37, 170];

/**
 * Monster appearances with sounds: the Appr of every monster that mongen.txt spawns on `maps` (names the Monster table
 * does not know are skipped), plus the summons. Sorted.
 */
export function spawnAppearances(mongenText: string, apprOf: (name: string) => number | undefined, maps: ReadonlySet<string>): number[] {
  const out = new Set<number>(SUMMON_APPEARANCES);
  for (const e of parseMonGen(mongenText)) {
    if (!maps.has(e.map)) continue;
    const a = apprOf(e.monName);
    if (a !== undefined) out.add(a);
  }
  return [...out].sort((x, y) => x - y);
}

/** The human sounds, the skill sounds (ids 1..33, k 0-2) and the monster sounds (k 0-6) of `appearances`, sorted. */
export function neededSoundIds(appearances: readonly number[] = SUMMON_APPEARANCES): number[] {
  const ids = new Set<number>(HUMAN_SOUND_IDS);
  for (let id = 1; id <= LAST_SKILL_ID; id++) for (const k of [0, 1, 2] as const) ids.add(magicSound(id, k));
  for (const a of appearances) for (let k = 0; k <= 6; k++) ids.add(monsterSound(a, k));
  return [...ids].sort((a, b) => a - b);
}

/**
 * For each needed id with a file in the sound list: the archive entry of that file (name only, any case) in the first
 * WAV_FOLDERS folder that has it. Ids without a file in the list are silent and skipped; `missing` lists the ids whose
 * file is in no folder.
 */
export function resolveWavEntries(
  entries: readonly string[], list: ReadonlyMap<number, string>, ids: readonly number[],
): { found: Map<number, string>; missing: number[] } {
  const byLower = new Map(entries.map((e) => [e.toLowerCase(), e]));
  const found = new Map<number, string>();
  const missing: number[] = [];
  for (const id of ids) {
    const file = list.get(id);
    if (!file) continue;
    const name = file.split('\\').pop()!.toLowerCase();
    let hit: string | undefined;
    for (const folder of WAV_FOLDERS) {
      hit = byLower.get((folder + name).toLowerCase());
      if (hit) break;
    }
    if (hit) found.set(id, hit);
    else missing.push(id);
  }
  return { found, missing };
}
