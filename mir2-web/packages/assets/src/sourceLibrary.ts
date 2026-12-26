// M10: opens a library from the right art source (korea.ts lists which libraries use the Korean client).
//   Korea-only (objects8-10, mon21, mon22): the Korean .wil.
//   Merged (KOREA_FILL_LIBRARIES): the Shanda frame, else the Korean frame.
//   All others: the Shanda .wzl, as before M10.
import path from 'node:path';
import { isKoreaOnly, KOREA_DATA_PREFIX, KOREA_DIR, usesKorea } from './korea';
import { type Library, mergedLibrary, openLibrary, openWilLibrary } from './library';
import { libraryDataDir } from './paths';

export const KOREA_DATA_DIR = path.join(KOREA_DIR, KOREA_DATA_PREFIX);

export interface SourceDirs {
  shanda: string;
  korea: string;
}

export function openSourceLibrary(
  name: string,
  dirs: SourceDirs = { shanda: libraryDataDir(name), korea: KOREA_DATA_DIR },
): Library {
  if (isKoreaOnly(name)) return openWilLibrary(dirs.korea, name);
  const shanda = openLibrary(dirs.shanda, name);
  return usesKorea(name) ? mergedLibrary(shanda, openWilLibrary(dirs.korea, name)) : shanda;
}
