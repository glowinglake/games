// Extracts the sound list and the needed wav files from the Shanda RAR (run assets:fetch first: it downloads the RAR and
// lists it) and converts them for the browser: Ogg Opus with ffmpeg (libopus), or a plain wav copy when ffmpeg is
// missing or fails. Writes packages/client/public/assets/sounds/<id>.ogg|wav and manifest.json (sound id -> file).
// Usage: npm run assets:sounds
// The RAR and its contents are untrusted data: only named entries are extracted with bsdtar, and the wav files are
// only read by ffmpeg (never run).
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { parseSoundList } from '@mir2/shared/assets/sounds';
import { GEEM2_DIR, PUBLIC_ASSETS, RAR_LIST_PATH, RAR_PATH, SHANDA_DIR } from './paths';
import { neededSoundIds, resolveWavEntries, SOUND_LIST_ENTRY, spawnAppearances } from './soundFiles';

function extract(entries: readonly string[]): void {
  const todo = [...new Set(entries)].filter((e) => !existsSync(path.join(SHANDA_DIR, e)));
  if (todo.length === 0) return;
  console.log(`Sounds: extracting ${todo.length} files ...`);
  const partial = SHANDA_DIR + '.partial';
  rmSync(partial, { recursive: true, force: true });
  mkdirSync(partial, { recursive: true });
  const r = spawnSync('bsdtar', ['-xf', RAR_PATH, '-C', partial, ...todo], { stdio: 'inherit' });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`bsdtar exited with status ${r.status}`);
  for (const e of todo) {
    const dest = path.join(SHANDA_DIR, e);
    mkdirSync(path.dirname(dest), { recursive: true });
    renameSync(path.join(partial, e), dest);
  }
  rmSync(partial, { recursive: true, force: true });
}

/** ffmpeg to Ogg Opus; false when ffmpeg is missing or fails. */
function toOgg(src: string, dest: string): boolean {
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', src, '-c:a', 'libopus', '-b:a', '64k', dest], { stdio: ['ignore', 'ignore', 'pipe'] });
  return !r.error && r.status === 0;
}

if (!existsSync(RAR_LIST_PATH)) throw new Error('run npm run assets:fetch first (no RAR listing)');
const entries = readFileSync(RAR_LIST_PATH, 'utf8').split('\n').filter((l) => l.length > 0);
extract([SOUND_LIST_ENTRY]);
const list = parseSoundList(readFileSync(path.join(SHANDA_DIR, SOUND_LIST_ENTRY), 'latin1'));
// Monster sounds for every monster that spawns on the client maps (GEEM2.db Monster.Appr, mongen.txt).
const db = new DatabaseSync(path.join(GEEM2_DIR, 'GEEM2.db'), { readOnly: true });
const apprRow = db.prepare('SELECT Appr FROM Monster WHERE Name = ?');
const appearances = spawnAppearances(
  readFileSync(path.join(GEEM2_DIR, 'Envir', 'mongen.txt'), 'utf8'),
  (name) => (apprRow.get(name) as { Appr: number } | undefined)?.Appr,
  new Set<string>(CLIENT_MAPS),
);
db.close();
console.log(`sounds: ${appearances.length} monster appearances`);
const { found, missing } = resolveWavEntries(entries, list, neededSoundIds(appearances));
extract([...found.values()]);

const out = path.join(PUBLIC_ASSETS, 'sounds');
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const manifest: Record<string, string> = {};
const done = new Map<string, string>();
let ogg = 0;
let wav = 0;
for (const [id, entry] of found) {
  let file = done.get(entry);
  if (!file) {
    const src = path.join(SHANDA_DIR, entry);
    file = `${id}.ogg`;
    if (toOgg(src, path.join(out, file))) {
      ogg++;
    } else {
      file = `${id}.wav`;
      copyFileSync(src, path.join(out, file));
      wav++;
    }
    done.set(entry, file);
  }
  manifest[String(id)] = file;
}
writeFileSync(path.join(out, 'manifest.json'), JSON.stringify(manifest, null, 1) + '\n');
console.log(`sounds: ${found.size} ids, ${ogg} ogg, ${wav} wav copies; ${missing.length} not in the archive${missing.length ? ': ' + missing.join(',') : ''}`);
