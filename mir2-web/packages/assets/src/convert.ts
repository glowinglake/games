// Converts libraries to atlases and copies maps into the client public folder.
// Usage: npm run assets:convert [-- --libs a,b --maps 0 --out <dir>]
// --out is relative to packages/assets (npm runs workspace scripts there).
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { CLIENT_LIBRARIES, CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { parseMap } from '@mir2/shared/map/mapFile';
import { writeLibraryAtlas } from './atlasWriter';
import { openSourceLibrary } from './sourceLibrary';
import { GEEM2_MAP_DIR, PUBLIC_ASSETS } from './paths';

const { values } = parseArgs({ options: { libs: { type: 'string' }, maps: { type: 'string' }, out: { type: 'string' } } });
const libs = values.libs ? values.libs.split(',') : [...CLIENT_LIBRARIES];
const maps = values.maps ? values.maps.split(',') : [...CLIENT_MAPS];
const out = values.out ? path.resolve(values.out) : PUBLIC_ASSETS;

for (const name of libs) {
  const started = Date.now();
  // Blend 'normal' for all M0 libraries. M4 sets additive libraries after checking the Delphi draw calls.
  const r = writeLibraryAtlas(openSourceLibrary(name), path.join(out, 'libs'), 'normal');
  console.log(
    `${r.name.padEnd(10)} ${String(r.frameCount).padStart(6)} frames  ${r.decoded} decoded  ${r.empty} empty  ` +
      `${r.errors.length} errors  (${((Date.now() - started) / 1000).toFixed(1)} s)`,
  );
}

mkdirSync(path.join(out, 'maps'), { recursive: true });
for (const m of maps) {
  const src = path.join(GEEM2_MAP_DIR, `${m}.map`);
  const map = parseMap(readFileSync(src));
  copyFileSync(src, path.join(out, 'maps', `${m}.map`));
  console.log(`map ${m}: ${map.width}x${map.height} copied`);
}
