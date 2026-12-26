// Checks that the converted art, the maps and the GeeM2 data exist before the server starts (M7 one-command start).
import { existsSync } from 'node:fs';
import path from 'node:path';

export interface PreflightPaths {
  /** packages/client/public/assets/libs: one folder per library with a manifest.json. */
  libsDir: string;
  /** packages/client/public/assets/maps: <map>.map for the client. */
  mapsDir: string;
  /** GeeM2 Map folder the server reads: <map>.map. */
  serverMapDir: string;
  /** GeeM2 data folder with GEEM2.db. */
  dataDir: string;
  requiredLibs: readonly string[];
  requiredMaps: readonly string[];
}
export interface Problem { what: string; fix: string }

const FIX = 'npm run setup';

export function preflight(p: PreflightPaths): Problem[] {
  const out: Problem[] = [];
  for (const l of p.requiredLibs) {
    if (!existsSync(path.join(p.libsDir, l, 'manifest.json'))) out.push({ what: `art library ${l}`, fix: FIX });
  }
  for (const m of p.requiredMaps) {
    if (!existsSync(path.join(p.mapsDir, `${m}.map`))) out.push({ what: `client map ${m}`, fix: FIX });
    if (!existsSync(path.join(p.serverMapDir, `${m}.map`))) out.push({ what: `server map ${m}`, fix: FIX });
  }
  if (!existsSync(path.join(p.dataDir, 'GEEM2.db'))) out.push({ what: 'GeeM2 game data', fix: FIX });
  return out;
}
