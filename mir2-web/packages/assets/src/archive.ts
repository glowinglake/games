// Name matching for entries in the Shanda RAR (file names mix case).
export const SHANDA_DATA_PREFIX = 'Shanda Mir 2/Legend of mir/data/';
const MIRT_DATA_PREFIX = 'Shanda Mir 2/Legend of mirt/data/';
const SEC_DATA_PREFIX = 'Shanda Mir 2/The sec of Legend/data/';

// Libraries taken from the "Legend of mirt" or "The sec of Legend" folders:
// - objects: in the default folder, objects.wzl (16,229,510 bytes, 2023) does not match Objects.wzx (2021):
//   5823 of 9999 frames fail. The mirt pair (both 2020-01-19) decodes 8359 frames, 1640 empty, 0 errors.
// - objects6, weapon: the default-folder .wzl files are partial on-demand downloads (objects6: 4012 of 7751
//   frames decode; weapon: 7892 of 45600). mirt: objects6 7279 decoded, weapon 29670 decoded, 0 errors.
// - hair2: Shanda hair.wzl is a 64-byte stub in every folder (all 3600 offsets are 0), so hair art comes
//   from hair2. mirt hair2: 19200 frames (16 styles x 2 sexes), 7512 decoded, 0 errors.
// - hum, mon1, mon3, mon17 (M2 probe 2026-11-14): the default-folder files are partial downloads. hum: 4223 of 9984
//   frames (dress 0: 212 of 416, hit 6 of 48, die 1 of 32); mon1 183 of 464; mon3 1374 of 2422; mon17 763 of 1640.
//   mon11 decodes the same in both folders (896); dnitems: mirt decodes 3426 frames (default 2747). Both dnitems
//   lack looks 143 and 145 (two rings); no other client folder has them.
// - magic, magic2, mon4 (M4 probe 2026-11-17, frames decoded / count): magic mirt 2007 / 4010 (default 481); magic2
//   mirt 660 / 1218 (default 64 / 1460); mon4 mirt 2178 / 3670 (default 961). magicon and mon18 stay in the default
//   folder: magicon default 76 / 836 (mirt 0), mon18 default 547 / 1630 (mirt 0, "The return of Legend" 339).
// - npc, objects2 (M5 probe, frames decoded / count): npc mirt 2318 / 4850 (default 1153); objects2 mirt 7500 / 10024.
//   objects3 stays in the default folder: default decodes 6931 / 9229 frames with 0 errors (mirt objects3.wzl is a 64-byte stub).
// - M6 probe (2026-11-18):
//   * mon2 mirt 308/4930 (default 11), mon5 mirt 2171/3600 (default 1190), mon8 mirt 1169/1800 (default 554),
//     mmap mirt 308/3183 (default 154/3226). objects5 (8958/11196), objects7 (5574/10055), mon6 (1224), mon7 (633),
//     mon9 (344), mon10 (393), mon16 (441), mon23 (244) stay in default (mirt stubs or equal).
//   * effect uses SEC_DATA_PREFIX ("The sec of Legend"): 615/1048 frames decoded including Sabuk door 80..129 and walls
//     168/184/200 (default/mirt lack Sabuk wall frames 168..255), all 0 decode errors.
export const LIBRARY_PREFIX_OVERRIDES: Readonly<Record<string, string>> = {
  objects: MIRT_DATA_PREFIX,
  objects2: MIRT_DATA_PREFIX,
  objects6: MIRT_DATA_PREFIX,
  weapon: MIRT_DATA_PREFIX,
  hair2: MIRT_DATA_PREFIX,
  hum: MIRT_DATA_PREFIX,
  mon1: MIRT_DATA_PREFIX,
  mon2: MIRT_DATA_PREFIX,
  mon3: MIRT_DATA_PREFIX,
  mon4: MIRT_DATA_PREFIX,
  mon5: MIRT_DATA_PREFIX,
  mon8: MIRT_DATA_PREFIX,
  mon11: MIRT_DATA_PREFIX,
  mon17: MIRT_DATA_PREFIX,
  mmap: MIRT_DATA_PREFIX,
  dnitems: MIRT_DATA_PREFIX,
  magic: MIRT_DATA_PREFIX,
  magic2: MIRT_DATA_PREFIX,
  npc: MIRT_DATA_PREFIX,
  // Legend of mir chrsel.wzx: 584 of 618 offsets are 0 (M7 facts §6.3).
  chrsel: MIRT_DATA_PREFIX,
  effect: SEC_DATA_PREFIX,
};

export function libraryPrefix(lib: string): string {
  return LIBRARY_PREFIX_OVERRIDES[lib.toLowerCase()] ?? SHANDA_DATA_PREFIX;
}

export function matchArchiveEntries(entries: readonly string[], libs: readonly string[]): { found: string[]; missing: string[] } {
  const byLower = new Map(entries.map((e) => [e.toLowerCase(), e]));
  const found: string[] = [];
  const missing: string[] = [];
  for (const lib of libs) {
    for (const ext of ['.wzl', '.wzx']) {
      const hit = byLower.get((libraryPrefix(lib) + lib + ext).toLowerCase());
      if (hit) found.push(hit);
      else missing.push(lib + ext);
    }
  }
  return { found, missing };
}
