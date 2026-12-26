// Downloads the Shanda RAR and (M10) the Korean client RAR (both resumable), extracts the needed libraries, downloads
// GeeM2 maps and game data.
// Usage: npm run assets:fetch [-- --libs a,b --maps 0,3]
// GeeM2 game data (M2+M5): 数据库/GEEM2.db (SQLite), Exps.ini, Envir/mongen.txt, Envir/MonItems/<name>.txt,
// Envir/MapInfo.txt, Envir/Merchant.txt, Envir/Npcs.txt, Envir/UnbindList.txt, Envir/MakeItem.txt, and Envir/Market_Def + Envir/Npc_def
// scripts. The raw GeeM2 text files are UTF-8 already, so the server reads them in place
// (packages/assets/source/geem2/, git-ignored); no data/ copy is made.
// The RAR and its contents are untrusted data: we only extract named files with bsdtar
// (it refuses absolute paths and ".."), and we never run anything from them.
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { DatabaseSync } from 'node:sqlite';
import { CLIENT_LIBRARIES, CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { HUANJING_MERCHANTS, HUANJING_MONSTER_SWAPS, MAP_FILE_COPIES } from '@mir2/shared/game/huanjing';
import { parseMerchantTxt, parseNpcsTxt } from '@mir2/shared/game/mapInfo';
import { unsupportedReason } from '@mir2/shared/game/monsters';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { parseMap } from '@mir2/shared/map/mapFile';
import { matchArchiveEntries } from './archive';
import { repoPathVariants } from './geem2Names';
import {
  isKoreaOnly, KOREA_DIR, KOREA_RAR_LIST_PATH, KOREA_RAR_PATH, KOREA_RAR_SIZE, KOREA_RAR_URL, matchKoreaEntries, usesKorea,
} from './korea';
import { GEEM2_DIR, GEEM2_MAP_DIR, RAR_LIST_PATH, RAR_PATH, SHANDA_DIR, SOURCE_DIR } from './paths';

const RAR_URL = 'https://mirfiles.com/resources/mir2/clients/Shanda/Shanda%20Mir%202.rar';
const RAR_SIZE = 2_375_244_238;
const SHANDA_MAP_PREFIX = 'Shanda Mir 2/Legend of mir/Map/';
const GEEM2_URL = 'https://raw.githubusercontent.com/cjlaaa/Mir2-GeeM2/HEAD/';
const GEEM2_MAP_URL = GEEM2_URL + 'Map/';
/** Download rounds for one GeeM2 file; raw.githubusercontent.com now and then answers 404 for a file that exists. */
const DOWNLOAD_ROUNDS = 3;
const RETRY_WAIT_MS = 1500;

/** [path in the GeeM2 repo, path under packages/assets/source/geem2]. */
const GEEM2_DATA_FILES: readonly (readonly [repoPath: string, local: string])[] = [
  ['数据库/GEEM2.db', 'GEEM2.db'],
  ['Exps.ini', 'Exps.ini'],
  ['Envir/mongen.txt', 'Envir/mongen.txt'],
  ['Envir/mapinfo.txt', 'Envir/MapInfo.txt'],
  ['Envir/merchant.txt', 'Envir/Merchant.txt'],
  ['Envir/Npcs.txt', 'Envir/Npcs.txt'],
  ['Envir/UnbindList.txt', 'Envir/UnbindList.txt'],
  ['Envir/MiniMap.txt', 'Envir/MiniMap.txt'],
  ['Envir/MakeItem.txt', 'Envir/MakeItem.txt'],
];

function run(cmd: string, args: string[]): void {
  const r = spawnSync(cmd, args, { stdio: 'inherit' });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`${cmd} exited with status ${r.status}`);
}

// Like run(), but a non-zero exit is returned instead of thrown (only a spawn failure throws).
function runLenient(cmd: string, args: string[]): number | null {
  const r = spawnSync(cmd, args, { stdio: 'inherit' });
  if (r.error) throw r.error;
  return r.status;
}

function capture(cmd: string, args: string[]): string {
  const r = spawnSync(cmd, args, { stdio: ['ignore', 'pipe', 'inherit'], encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
  if (r.error) throw r.error;
  if (r.status !== 0) throw new Error(`${cmd} exited with status ${r.status}`);
  return r.stdout;
}

/** Downloads `url` to `file` until it has exactly `size` bytes (resumable; the mirfiles server drops long transfers). */
function downloadArchive(label: string, url: string, file: string, size: number): void {
  mkdirSync(SOURCE_DIR, { recursive: true });
  if (existsSync(file) && statSync(file).size === size) {
    console.log(`${label}: present`);
    return;
  }
  console.log(`${label}: downloading ${(size / 1e9).toFixed(1)} GB (resumable) ...`);
  // The server closes the connection about every 80 MB, so one curl call does not finish.
  // A non-zero curl exit (e.g. 18, partial transfer) is expected: loop until the size is exact.
  const MAX_PASSES = 300;
  let have = existsSync(file) ? statSync(file).size : 0;
  for (let pass = 1; have < size; pass++) {
    if (pass > MAX_PASSES) throw new Error(`${label} incomplete after ${MAX_PASSES} passes (${have} of ${size} bytes)`);
    runLenient('curl', ['-L', '--fail', '-C', '-', '-o', file, url]);
    const next = existsSync(file) ? statSync(file).size : 0;
    console.log(`${label}: pass ${pass}: ${(next / 1e6).toFixed(0)} of ${(size / 1e6).toFixed(0)} MB`);
    if (next <= have && next < size) throw new Error(`${label} download made no progress at ${next} bytes; check the network and run again`);
    have = next;
  }
  if (have > size) throw new Error(`${label} size ${have} > ${size}: delete ${file} and run again`);
}

function listArchive(label: string, file: string, listFile: string): string[] {
  if (!existsSync(listFile)) {
    console.log(`${label}: listing entries ...`);
    writeFileSync(listFile, capture('bsdtar', ['-tf', file]));
  }
  return readFileSync(listFile, 'utf8').split('\n').filter((line) => line.length > 0);
}

function listRar(): string[] {
  return listArchive('Shanda RAR', RAR_PATH, RAR_LIST_PATH);
}

/**
 * Extracts entries from an archive through a staging directory and moves them into place so an interrupted
 * bsdtar run never leaves a partial file at a final destination.
 */
function extractRarEntries(entries: readonly string[], destFor: (entry: string) => string, partialDir: string, archive = RAR_PATH): void {
  rmSync(partialDir, { recursive: true, force: true });
  mkdirSync(partialDir, { recursive: true });
  try {
    run('bsdtar', ['-xf', archive, '-C', partialDir, ...entries]);
    for (const entry of entries) {
      const dest = destFor(entry);
      mkdirSync(path.dirname(dest), { recursive: true });
      renameSync(path.join(partialDir, entry), dest);
    }
  } finally {
    rmSync(partialDir, { recursive: true, force: true });
  }
}

function extractLibraries(allLibs: string[]): void {
  const libs = allLibs.filter((l) => !isKoreaOnly(l));
  const { found, missing } = matchArchiveEntries(listRar(), libs);
  if (missing.length > 0) throw new Error(`not in the archive: ${missing.join(', ')}`);
  const todo = found.filter((entry) => !existsSync(path.join(SHANDA_DIR, entry)));
  if (todo.length === 0) {
    console.log('Libraries: already extracted');
    return;
  }
  mkdirSync(SHANDA_DIR, { recursive: true });
  console.log(`Libraries: extracting ${todo.length} files ...`);
  extractRarEntries(todo, (entry) => path.join(SHANDA_DIR, entry), SHANDA_DIR + '.partial');
}

/** M10: the Korean client's .wil / .WIX for the libraries that use it (korea.ts). */
function extractKoreaLibraries(allLibs: string[]): void {
  const libs = allLibs.filter(usesKorea);
  if (libs.length === 0) return;
  downloadArchive('Korean RAR', KOREA_RAR_URL, KOREA_RAR_PATH, KOREA_RAR_SIZE);
  const { found, missing } = matchKoreaEntries(listArchive('Korean RAR', KOREA_RAR_PATH, KOREA_RAR_LIST_PATH), libs);
  if (missing.length > 0) throw new Error(`not in the Korean archive: ${missing.join(', ')}`);
  const todo = found.filter((entry) => !existsSync(path.join(KOREA_DIR, entry)));
  if (todo.length === 0) {
    console.log('Korean libraries: already extracted');
    return;
  }
  mkdirSync(KOREA_DIR, { recursive: true });
  console.log(`Korean libraries: extracting ${todo.length} files ...`);
  extractRarEntries(todo, (entry) => path.join(KOREA_DIR, entry), KOREA_DIR + '.partial', KOREA_RAR_PATH);
}

function findMapInRar(entries: readonly string[], mapId: string): string | undefined {
  const lower = mapId.toLowerCase();
  const preferred = `${SHANDA_MAP_PREFIX}${lower}.map`.toLowerCase();
  const suffix = `/map/${lower}.map`;
  return (
    entries.find((e) => e.toLowerCase() === preferred) ??
    entries.find((e) => e.toLowerCase().endsWith(suffix) || e.toLowerCase() === `map/${lower}.map`)
  );
}

function extractMapFromRar(mapId: string, dest: string): void {
  const entry = findMapInRar(listRar(), mapId);
  if (!entry) throw new Error(`Map ${mapId}: curl failed and ${mapId}.map is not in ${RAR_PATH}`);
  console.log(`Map ${mapId}: falling back to Shanda RAR (${entry})`);
  extractRarEntries([entry], () => dest, `${dest}.partial`);
}

function downloadMaps(maps: string[]): void {
  mkdirSync(GEEM2_MAP_DIR, { recursive: true });
  for (const m of maps) {
    const file = path.join(GEEM2_MAP_DIR, `${m}.map`);
    const twin = MAP_FILE_COPIES.get(m);
    if (twin && !existsSync(file)) {
      // Not Delphi data: 幻境 floors copy a shipped map (shared/game/huanjing.ts).
      downloadMaps([twin]);
      copyFileSync(path.join(GEEM2_MAP_DIR, `${twin}.map`), file);
      console.log(`Map ${m}: copied from ${twin}`);
    }
    if (!existsSync(file)) {
      const part = `${file}.part`;
      rmSync(part, { force: true });
      const status = runLenient('curl', ['-L', '--fail', '-o', part, GEEM2_MAP_URL + encodeURIComponent(m) + '.map']);
      if (status === 0) {
        renameSync(part, file);
      } else {
        rmSync(part, { force: true });
        extractMapFromRar(m, file);
      }
    }
    const map = parseMap(readFileSync(file));
    console.log(`Map ${m}: ${map.width}x${map.height}`);
  }
}

/** Downloads one file to dest unless it exists; returns false on HTTP failure (for example 404). */
function downloadOnce(repoPath: string, dest: string): boolean {
  if (existsSync(dest)) return true;
  mkdirSync(path.dirname(dest), { recursive: true });
  const part = `${dest}.part`;
  rmSync(part, { force: true });
  for (let round = 0; round < DOWNLOAD_ROUNDS; round++) {
    if (round > 0) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, RETRY_WAIT_MS * round);
    for (const variant of repoPathVariants(repoPath)) {
      const url = GEEM2_URL + variant.split('/').map(encodeURIComponent).join('/');
      if (runLenient('curl', ['-sSL', '--fail', '-o', part, url, '--stderr', '/dev/null']) === 0) {
        renameSync(part, dest);
        return true;
      }
      rmSync(part, { force: true });
    }
  }
  return false;
}

function safeRelPath(rel: string): string | null {
  const norm = rel.replaceAll('\\', '/');
  if (norm === '' || norm.startsWith('/') || norm.split('/').some((seg) => seg === '' || seg === '.' || seg === '..')) {
    return null;
  }
  return norm;
}

function collectMapScripts<T extends { map: string }>(
  entries: readonly T[],
  mapSet: ReadonlySet<string>,
  relName: (entry: T) => string,
): Set<string> {
  const out = new Set<string>();
  for (const e of entries) {
    if (!mapSet.has(e.map)) continue;
    const rel = safeRelPath(relName(e));
    if (rel) out.add(rel);
  }
  return out;
}

function downloadScripts(repoDir: string, localDir: string, files: Iterable<string>): void {
  const label = path.basename(localDir);
  for (const file of files) {
    const ok = downloadOnce(`${repoDir}/${file}`, path.join(localDir, file));
    console.log(`${label} ${file}: ${ok ? 'ok' : 'none (404)'}`);
  }
}

function downloadGameData(maps: string[]): void {
  for (const [repoPath, local] of GEEM2_DATA_FILES) {
    if (!downloadOnce(repoPath, path.join(GEEM2_DIR, local))) {
      throw new Error(`GeeM2 ${repoPath}: download failed`);
    }
  }
  const mapSet = new Set(maps);
  const marketDefDir = path.join(GEEM2_DIR, 'Envir', 'Market_Def');
  const merchants = [
    ...parseMerchantTxt(readFileSync(path.join(GEEM2_DIR, 'Envir', 'Merchant.txt'), 'utf8')),
    ...HUANJING_MERCHANTS,
  ];
  downloadScripts('Envir/market_def', marketDefDir, collectMapScripts(merchants, mapSet, (m) => `${m.script}-${m.map}.txt`));

  const npcDefDir = path.join(GEEM2_DIR, 'Envir', 'Npc_def');
  const npcs = parseNpcsTxt(readFileSync(path.join(GEEM2_DIR, 'Envir', 'Npcs.txt'), 'utf8'));
  downloadScripts('Envir/Npc_def', npcDefDir, collectMapScripts(npcs, mapSet, (n) => `${n.name}-${n.map}.txt`));

  const db = new DatabaseSync(path.join(GEEM2_DIR, 'GEEM2.db'), { readOnly: true });
  const row = db.prepare('SELECT Race, RaceImg, Appr FROM Monster WHERE Name = ?');
  const names = new Set<string>();
  // 幻境 floors spawn their twin's monsters (with HUANJING_MONSTER_SWAPS).
  const spawnMaps = new Set([...mapSet, ...maps.flatMap((m) => MAP_FILE_COPIES.get(m) ?? [])]);
  for (const e of parseMonGen(readFileSync(path.join(GEEM2_DIR, 'Envir', 'mongen.txt'), 'utf8'))) {
    if (!spawnMaps.has(e.map)) continue;
    const name = mapSet.has(e.map) ? e.monName : HUANJING_MONSTER_SWAPS.get(e.monName) ?? e.monName;
    const r = row.get(name) as { Race: number; RaceImg: number; Appr: number } | undefined;
    if (r && unsupportedReason(r.Race, r.RaceImg, r.Appr) === null) names.add(name);
  }
  db.close();
  for (const name of names) {
    const ok = downloadOnce(`Envir/MonItems/${name}.txt`, path.join(GEEM2_DIR, 'Envir', 'MonItems', `${name}.txt`));
    console.log(`MonItems ${name}: ${ok ? 'ok' : 'none (no drops)'}`);
  }
  console.log(`Game data: ${names.size} monster kinds for maps ${maps.join(',')}`);
}

const { values } = parseArgs({ options: { libs: { type: 'string' }, maps: { type: 'string' } } });
const libs = values.libs ? values.libs.split(',') : [...CLIENT_LIBRARIES];
const maps = values.maps ? values.maps.split(',') : [...CLIENT_MAPS];
downloadArchive('Shanda RAR', RAR_URL, RAR_PATH, RAR_SIZE);
extractLibraries(libs);
extractKoreaLibraries(libs);
downloadMaps(maps);
downloadGameData(maps);
console.log('fetch: done');
