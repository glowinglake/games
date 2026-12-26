// The Korean (Wemade) client as a second art source (M10). Its Data/*.wil + *.WIX libraries have the same frame
// layout as the Shanda .wzl + .wzx ones (checked 2026-11-19: where both clients have a frame, the size and draw offset
// match on 98-100 % of frames, and the Korean copy has every frame the Shanda copy has). Shanda frames stay first; an
// empty Shanda frame takes the Korean frame. Libraries whose Korean art differs in parts are not merged.
import path from 'node:path';
import { SOURCE_DIR } from './paths';

export const KOREA_RAR_URL = 'https://mirfiles.com/resources/mir2/clients/wemade/Korea%20Client.rar';
export const KOREA_RAR_SIZE = 4_168_380_026;
export const KOREA_RAR_PATH = path.join(SOURCE_DIR, 'korea.rar');
export const KOREA_RAR_LIST_PATH = path.join(SOURCE_DIR, 'korea-list.txt');
export const KOREA_DIR = path.join(SOURCE_DIR, 'korea');
export const KOREA_DATA_PREFIX = 'Korea Client/Data/';

/**
 * Same layout as Shanda, Korean frames fill the empty ones. Left out on purpose (Korean art differs in parts; same
 * size on only 64 % / 84 % / 38 % / 88 % of shared frames): mon2, mon6, mon11, mon15.
 */
export const KOREA_FILL_LIBRARIES: readonly string[] = [
  'tiles', 'smtiles', 'objects', 'objects2', 'objects3', 'objects4', 'objects5', 'objects6', 'objects7',
  'mon1', 'mon3', 'mon4', 'mon5', 'mon7', 'mon8', 'mon9', 'mon10', 'mon12', 'mon13', 'mon14', 'mon16', 'mon17',
  'mon18', 'mon23',
];

/** Taken from the Korean client only: the Shanda copies are partial (a subset of the Korean frames). */
export const KOREA_ONLY_LIBRARIES: readonly string[] = ['objects8', 'objects9', 'objects10', 'mon21', 'mon22'];

export function usesKorea(lib: string): boolean {
  const l = lib.toLowerCase();
  return KOREA_FILL_LIBRARIES.includes(l) || KOREA_ONLY_LIBRARIES.includes(l);
}

export function isKoreaOnly(lib: string): boolean {
  return KOREA_ONLY_LIBRARIES.includes(lib.toLowerCase());
}

/** Archive entries of a library (`<Name>.wil` and `<Name>.WIX`, any case); missing names are reported. */
export function matchKoreaEntries(entries: readonly string[], libs: readonly string[]): { found: string[]; missing: string[] } {
  const byLower = new Map(entries.map((e) => [e.toLowerCase(), e]));
  const found: string[] = [];
  const missing: string[] = [];
  for (const lib of libs) {
    for (const ext of ['.wil', '.wix']) {
      const hit = byLower.get((KOREA_DATA_PREFIX + lib + ext).toLowerCase());
      if (hit) found.push(hit);
      else missing.push(lib + ext);
    }
  }
  return { found, missing };
}
