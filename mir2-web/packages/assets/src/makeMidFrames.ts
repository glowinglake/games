// CLI: makes the in-between libraries (midFrames.ts) next to the converted ones.
//   npm run mid-frames -w @mir2/assets            # hum, hair2, weapon, magic
//   npm run mid-frames -w @mir2/assets -- magic2  # only the named libraries
import path from 'node:path';
import { openAtlasLibrary, readManifest } from './atlasLibrary';
import { writeLibraryAtlas } from './atlasWriter';
import { midLibrary } from './midFrames';
import { PUBLIC_ASSETS } from './paths';

export const DEFAULT_MID_LIBRARIES = ['hum', 'hair2', 'weapon', 'magic'];

const libsDir = path.join(PUBLIC_ASSETS, 'libs');
const names = process.argv.slice(2).length > 0 ? process.argv.slice(2) : DEFAULT_MID_LIBRARIES;
for (const name of names) {
  const dir = path.join(libsDir, name);
  const started = Date.now();
  const report = writeLibraryAtlas(midLibrary(openAtlasLibrary(dir)), libsDir, readManifest(dir).blend);
  console.log(`${report.name}: ${report.decoded} in-between frames of ${report.frameCount} (${((Date.now() - started) / 1000).toFixed(1)} s)`);
}
