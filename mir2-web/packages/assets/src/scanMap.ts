// Lists the libraries and the highest frame index that each map needs, and checks them against
// CLIENT_LIBRARIES and the converted manifests. Exit code 1 if a library is missing; WARN if it is too short.
// Usage: npm run assets:scan-map [-- --maps 0,3]
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import type { LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { CLIENT_LIBRARIES, CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { parseMap } from '@mir2/shared/map/mapFile';
import { scanMapLibraries } from './mapLibraries';
import { GEEM2_MAP_DIR, PUBLIC_ASSETS } from './paths';

const { values } = parseArgs({ options: { maps: { type: 'string' } } });
const maps = values.maps ? values.maps.split(',') : [...CLIENT_MAPS];
const listed = new Set<string>(CLIENT_LIBRARIES);

let failed = false;
for (const m of maps) {
  const use = scanMapLibraries(parseMap(readFileSync(path.join(GEEM2_MAP_DIR, `${m}.map`))));
  const needs: [string, number][] = [['tiles', use.maxTile], ['smtiles', use.maxSmTile], ...Object.entries(use.maxObject)];
  needs.sort((a, b) => a[0].localeCompare(b[0]));
  for (const [lib, max] of needs) {
    if (max < 0) continue;
    const manifest = path.join(PUBLIC_ASSETS, 'libs', lib, 'manifest.json');
    const count = existsSync(manifest) ? (JSON.parse(readFileSync(manifest, 'utf8')) as LibraryManifest).frameCount : -1;
    // A converted, listed library that is too short is only a warning: Delphi draws nothing for an index past the end
    // (TWMImages.Images[n] = nil) and so does the client. D505 (2 cells) and D714 (4 cells) have such stray indexes.
    const missing = !listed.has(lib) || count < 0;
    const short = !missing && count <= max;
    failed ||= missing;
    console.log(
      `${missing ? 'FAIL' : short ? 'WARN' : 'OK  '} map ${m} ${lib.padEnd(10)} max index ${String(max).padStart(6)}  frames ` +
        `${count < 0 ? 'not converted' : count}${listed.has(lib) ? '' : '  (not in CLIENT_LIBRARIES)'}`,
    );
  }
}
process.exit(failed ? 1 : 0);
