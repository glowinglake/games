// Game server entry. Env: MIR2_PORT (7000), MIR2_DB (data/mir2.sqlite; ':memory:' for tests),
// MIR2_MAP_DIR (GeeM2 maps), MIR2_DATA_DIR (GeeM2 game data), MIR2_SEED (RNG seed),
// MIR2_MONGEN=off (no spawns from mongen.txt), MIR2_TEST_HOOKS=1 (TEST ONLY: POST /test/spawn, /test/player),
// MIR2_DIE_DROP_BAG=0 (a dead player keeps the bag; default 1 = GeeM2 DieScatterBag).
import { mkdirSync } from 'node:fs';
import path from 'node:path';
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { DEFAULT_DATA_DIR, DEFAULT_DB_PATH, DEFAULT_MAP_DIR, DEFAULT_PORT, userPath } from './config';
import { scaleExpConfig } from '@mir2/shared/game/levels';
import { MIN_SCALED_TRAIN, scaleMagicTrain } from '@mir2/shared/game/magic';
import { loadGameData } from './data/gameData';
import { backupDatabase, DEFAULT_BACKUP_KEEP } from './db/backup';
import { createGameServer } from './net/server';

const dbPath = userPath(process.env.MIR2_DB ?? DEFAULT_DB_PATH);
if (dbPath !== ':memory:') mkdirSync(path.dirname(dbPath), { recursive: true });
// A copy of the database in <db folder>/backups at each start; MIR2_DB_BACKUPS copies are kept (0 = none).
const backupKeep = Number(process.env.MIR2_DB_BACKUPS ?? DEFAULT_BACKUP_KEEP);
if (!Number.isInteger(backupKeep) || backupKeep < 0) {
  throw new Error(`MIR2_DB_BACKUPS must be a whole number >= 0, not ${process.env.MIR2_DB_BACKUPS}`);
}
const backupFile = backupDatabase(dbPath, backupKeep);
if (backupFile) console.log(`database backup: ${backupFile} (keeps ${backupKeep}, MIR2_DB_BACKUPS)`);

const dataDir = userPath(process.env.MIR2_DATA_DIR ?? DEFAULT_DATA_DIR);
const data = loadGameData(dataDir);
// Not Delphi: MIR2_EXP_DIVISOR makes every level need fewer exp (rounded up, at least 1). Default 2000.
const expDivisor = Number(process.env.MIR2_EXP_DIVISOR ?? 2000);
if (!Number.isFinite(expDivisor) || expDivisor < 1) throw new Error(`MIR2_EXP_DIVISOR must be a number >= 1, not ${process.env.MIR2_EXP_DIVISOR}`);
data.exp = scaleExpConfig(data.exp, expDivisor);
// Not Delphi: MIR2_SKILL_TRAIN_DIVISOR makes every skill level need fewer train points (at least 10). Default 20.
const trainDivisor = Number(process.env.MIR2_SKILL_TRAIN_DIVISOR ?? 20);
if (!Number.isFinite(trainDivisor) || trainDivisor < 1) {
  throw new Error(`MIR2_SKILL_TRAIN_DIVISOR must be a number >= 1, not ${process.env.MIR2_SKILL_TRAIN_DIVISOR}`);
}
for (const [id, def] of data.magics) data.magics.set(id, scaleMagicTrain(def, trainDivisor));
const freeTeleport = process.env.MIR2_FREE_TELEPORT !== '0';
// Not Delphi: MIR2_PLAYER_SPEED makes players walk, run, turn and hit faster (monsters unchanged). Default 1.5.
const playerSpeed = Number(process.env.MIR2_PLAYER_SPEED ?? 1.5);
if (!Number.isFinite(playerSpeed) || playerSpeed < 1 || playerSpeed > 3) {
  throw new Error(`MIR2_PLAYER_SPEED must be a number from 1 to 3, not ${process.env.MIR2_PLAYER_SPEED}`);
}
const spawnMaps = process.env.MIR2_MONGEN === 'off'
  ? []
  : (process.env.MIR2_SPAWN_MAPS ? process.env.MIR2_SPAWN_MAPS.split(',').filter(Boolean) : [...CLIENT_MAPS]);
const testHooks = process.env.MIR2_TEST_HOOKS === '1';
if (testHooks) console.log('WARNING: MIR2_TEST_HOOKS=1: the test-only endpoints /test/spawn and /test/player are on');
const dieDropBag = process.env.MIR2_DIE_DROP_BAG !== '0';
const showHpBar = process.env.MIR2_SHOW_HP_BAR !== '0';
const showHpNumber = process.env.MIR2_SHOW_HP_NUMBER !== '0';
// Not Delphi: MIR2_AUTO_PICKUP picks up the items under a player without a click. Default on (set 0 to turn off).
const autoPickup = process.env.MIR2_AUTO_PICKUP !== '0';
const autoFireSword = process.env.MIR2_AUTO_FIRE_SWORD !== '0';
/** Not Delphi: a whole number env value from `min` to `max` (default when unset). */
function envInt(name: string, def: number, min: number, max: number): number {
  const v = Number(process.env[name] ?? def);
  if (!Number.isInteger(v) || v < min || v > max) throw new Error(`${name} must be a whole number from ${min} to ${max}, not ${process.env[name]}`);
  return v;
}
// Not Delphi: more summons (MIR2_MAX_SUMMONS, MIR2_SUMMONS_PER_CAST), faster taoists (MIR2_TAOIST_SPEED),
// and faster summon attacks (MIR2_SUMMON_ATTACK_SPEED).
const taoistSpeed = Number(process.env.MIR2_TAOIST_SPEED ?? 2);
if (!Number.isFinite(taoistSpeed) || taoistSpeed < 1 || taoistSpeed > 3) {
  throw new Error(`MIR2_TAOIST_SPEED must be a number from 1 to 3, not ${process.env.MIR2_TAOIST_SPEED}`);
}
const summonAttackSpeed = Number(process.env.MIR2_SUMMON_ATTACK_SPEED ?? 3);
if (!Number.isFinite(summonAttackSpeed) || summonAttackSpeed < 1 || summonAttackSpeed > 10) {
  throw new Error(`MIR2_SUMMON_ATTACK_SPEED must be a number from 1 to 10, not ${process.env.MIR2_SUMMON_ATTACK_SPEED}`);
}
const summonDcMult = Number(process.env.MIR2_SUMMON_DC_MULT ?? 5);
if (!Number.isFinite(summonDcMult) || summonDcMult < 1 || summonDcMult > 20) {
  throw new Error(`MIR2_SUMMON_DC_MULT must be a number from 1 to 20, not ${process.env.MIR2_SUMMON_DC_MULT}`);
}
const taoist = {
  maxSummons: envInt('MIR2_MAX_SUMMONS', 10, 1, 20),
  summonsPerCast: envInt('MIR2_SUMMONS_PER_CAST', 2, 1, 5),
  speed: taoistSpeed,
  summonAttackSpeed,
  summonDcMult,
};

// Not Delphi: AI bot heroes. MIR2_BOTS is the online count when the database has none yet (the bot panel changes it
// and the database keeps it). Default 1000; 0 = no bots at all.
const botCount = envInt('MIR2_BOTS', 1000, 0, 5000);

const port = Number(process.env.MIR2_PORT ?? DEFAULT_PORT);
let server: Awaited<ReturnType<typeof createGameServer>>;
try {
  server = await createGameServer({
    port,
    dbPath,
    mapDir: userPath(process.env.MIR2_MAP_DIR ?? DEFAULT_MAP_DIR),
    seed: process.env.MIR2_SEED ? Number(process.env.MIR2_SEED) : undefined,
    data,
    spawnMaps,
    testHooks,
    dieDropBag,
    showHpBar,
    showHpNumber,
    freeTeleport,
    playerSpeed,
    clientMaps: CLIENT_MAPS,
    autoPickup,
    autoFireSword,
    taoist,
    ...(botCount > 0 ? { bots: botCount } : {}),
  });
} catch (e) {
  if ((e as NodeJS.ErrnoException).code === 'EADDRINUSE') {
    console.error(`Port ${port} is in use. Stop the other program, or use another port: MIR2_PORT=${port + 1} npm start`);
    process.exit(1);
  }
  throw e;
}
console.log(`game data ${dataDir}: ${data.monsters.size} monsters, ${data.stdItems.size} items; spawn maps: ${spawnMaps.join(',') || 'none'}`);
console.log(`a dead player ${dieDropBag ? 'drops' : 'keeps'} the bag (MIR2_DIE_DROP_BAG)`);
console.log(`NPC teleports: ${freeTeleport ? 'free' : 'cost gold'} (MIR2_FREE_TELEPORT); exp needed per level: 1/${expDivisor} (MIR2_EXP_DIVISOR)`);
console.log(`player speed: x${playerSpeed} (MIR2_PLAYER_SPEED); auto pick-up: ${autoPickup ? 'on' : 'off'} (MIR2_AUTO_PICKUP)`);
console.log(`taoist: up to ${taoist.maxSummons} summons, ${taoist.summonsPerCast} per cast, x${taoist.speed} taoist/walk speed, x${taoist.summonAttackSpeed} summon attack speed, x${taoist.summonDcMult} summon DC (MIR2_MAX_SUMMONS, MIR2_SUMMONS_PER_CAST, MIR2_TAOIST_SPEED, MIR2_SUMMON_ATTACK_SPEED, MIR2_SUMMON_DC_MULT)`);
console.log(`auto 烈火剑法: ${autoFireSword ? 'on (key toggles; 0.5 s, 1 MP per charge)' : 'off'} (MIR2_AUTO_FIRE_SWORD)`);
console.log(`skill train points per level: 1/${trainDivisor}, at least ${MIN_SCALED_TRAIN} (MIR2_SKILL_TRAIN_DIVISOR)`);
console.log(`HP bar over every actor: ${showHpBar ? 'on' : 'off'} (MIR2_SHOW_HP_BAR); HP numbers: ${showHpNumber ? 'on' : 'off'} (MIR2_SHOW_HP_NUMBER)`);
console.log(`AI bots: ${botCount > 0 ? `on (MIR2_BOTS=${botCount} when the database has no count; the bot panel sets it)` : 'off'} (MIR2_BOTS)`);
console.log(`mir2 server: ws://localhost:${server.port}/ws  (db ${dbPath})`);

// One shutdown for all signals: under npm run the server gets each Ctrl-C more than once (from the terminal and from
// npm). Not the tsx CLI in package.json (node --import tsx): its signal relay ended the server before the bots were
// saved (2026-12-01: npm run launch + Ctrl-C kept 2 000 of 8 000 bot states).
let closing = false;
for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.on(signal, () => {
    if (closing) return;
    closing = true;
    void server.close().then(() => process.exit(0));
  });
}

// A crash outside the guarded world tick: save every player first (up to SAVE_INTERVAL_MS of progress would be lost),
// then try a normal close (2 s at most) and exit with code 1.
let crashing = false;
function onCrash(kind: string, e: unknown): void {
  console.error(`${kind}:`, e);
  if (crashing) process.exit(1);
  crashing = true;
  try {
    console.error(`crash: saved ${server.saveAll()} players`);
  } catch (e2) {
    console.error('crash: save failed:', e2);
  }
  setTimeout(() => process.exit(1), 2000).unref();
  server.close().catch(() => {}).finally(() => process.exit(1));
}
process.on('uncaughtException', (e) => onCrash('uncaught exception', e));
process.on('unhandledRejection', (e) => onCrash('unhandled rejection', e));
