// Not Delphi: a headless bot benchmark (docs/superpowers/plans/2026-11-27-bots-20k.md). It runs BotManager.tick +
// World.tick on a copy of a database: first open loop (20 ms of game time per tick) while the bots log in, then closed
// loop (game time moves by the real tick length, like setInterval in net/server.ts). It prints one JSON line.
// Never point --db at data/mir2.sqlite: the run saves bots into the database it uses.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { scaleExpConfig } from '@mir2/shared/game/levels';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { REPO_ROOT } from '../../config';
import { GEAR_DROP } from '../../data/dropBoost';
import { loadGameData } from '../../data/gameData';
import { Database } from '../../db/database';
import { MONSTER_SIEGE_CONFIG } from '../../game/monsterSiegeConfig';
import { inSafeZone } from '../../game/pk';
import { World } from '../../game/world';
import { BotManager } from '../botManager';
import { jamTuning, walkStats } from '../brain';

const { values: a } = parseArgs({
  options: {
    db: { type: 'string' },
    bots: { type: 'string', default: '5000' },
    warm: { type: 'string', default: '70' },
    secs: { type: 'string', default: '30' },
    workers: { type: 'string', default: '0' },
    // 怪物攻城: start the siege at the end of the warm-up (5 s countdown), then measure `secs` of it.
    siege: { type: 'boolean', default: false },
    // Jam switches (brain.ts jamTuning): the ones that are on, from side,random,lanes; and the side-step delay.
    jam: { type: 'string', default: 'side,random,lanes' },
    'side-delay': { type: 'string' },
    // Gear drop factors (dropBoost.ts GEAR_DROP): `--gear-drop 4,2.5` = high-level and boss gear x4, top weapons x2.5.
    'gear-drop': { type: 'string' },
  },
});
if (!a.db || path.resolve(a.db) === path.join(REPO_ROOT, 'data', 'mir2.sqlite')) {
  throw new Error('--db must name a copy of the database, not data/mir2.sqlite');
}
const jamOn = new Set(a.jam!.split(',').filter(Boolean));
jamTuning.sideStep = jamOn.has('side');
jamTuning.randomJoin = jamOn.has('random');
jamTuning.lanes = jamOn.has('lanes');
if (a['side-delay'] !== undefined) jamTuning.sideDelay = Number(a['side-delay']);
if (a['gear-drop'] !== undefined) {
  const [high, top] = a['gear-drop'].split(',').map(Number);
  Object.assign(GEAR_DROP, { high, top: top ?? GEAR_DROP.top });
}
const root = path.join(REPO_ROOT, 'packages/assets/source/geem2');
const data = loadGameData(root);
data.exp = scaleExpConfig(data.exp, 2000);
const db = new Database(a.db);
const world = new World({
  loadMap: (n) => parseMap(readFileSync(path.join(root, 'Map', `${n}.map`))),
  home: { map: '0', x: 289, y: 618 },
  rng: createRng(1),
  data,
  spawnMaps: [...CLIENT_MAPS],
  clientMaps: CLIENT_MAPS,
  playerSpeed: 1.5,
  autoPickup: true,
  db,
  reserveMakeIndexes: (n) => db.reserveMakeIndexes(n),
  save: (n, s) => db.saveCharacter(n, s),
  monsterSiege: { ...MONSTER_SIEGE_CONFIG, countdownMs: 5000 },
});
for (const m of CLIENT_MAPS) {
  try {
    world.envir(m);
  } catch {
    /* optional map */
  }
}
const n = Number(a.bots);
const bots = new BotManager({ world, db, speed: 1.5, defaultTarget: n, wallClock: Date.now, pathWorkers: Number(a.workers) });
bots.setTarget(n);
let now = 0;
/** Lets worker results (message events) in between ticks, like setInterval in the server. */
const yieldLoop = (): Promise<void> => new Promise((r) => setImmediate(r));
const tick = (): [number, number] => {
  const t0 = performance.now();
  bots.tick(now);
  const t1 = performance.now();
  world.tick(now);
  return [t1 - t0, performance.now() - t1];
};
for (let next = 10_000; now < Number(a.warm) * 1000;) {
  now += 20;
  const [b, w] = tick();
  await yieldLoop();
  if (now >= next) {
    next += 10_000;
    console.error(`warm ${now / 1000}s online ${bots.stats().online} tick ${(b + w).toFixed(1)} ms`);
  }
}
let drafted = 0;
if (a.siege) {
  world.monsterSiege.onStart.push(() => {
    drafted = [...world.players].filter((p) => bots.brainOf(p)?.defendTown).length;
  });
  console.error(world.monsterSiege.start('bench', now).message);
}
let ticks = 0;
let botMs = 0;
let worldMs = 0;
let worst = 0;
// Travel speed: bots in travel mode at two samples on the same map, cells moved per second.
const SAMPLE_MS = 5000;
let prevSample = new Map<string, { map: string; x: number; y: number }>();
let nextSample = now;
let travelCells = 0;
let travelMs = 0;
const sampleTravel = (): void => {
  const cur = new Map<string, { map: string; x: number; y: number }>();
  for (const p of world.players) {
    if (bots.brainOf(p)?.mode !== 'travel' || p.death) continue;
    const o = prevSample.get(p.name);
    if (o && o.map === p.envir.name) {
      travelCells += Math.max(Math.abs(p.x - o.x), Math.abs(p.y - o.y));
      travelMs += SAMPLE_MS;
    }
    cur.set(p.name, { map: p.envir.name, x: p.x, y: p.y });
  }
  prevSample = cur;
};
walkStats.blocked = 0;
walkStats.sideSteps = 0;
const sim0 = now;
const wall0 = performance.now();
while (now - sim0 < Number(a.secs) * 1000) {
  const [b, w] = tick();
  await yieldLoop();
  if (now >= nextSample) {
    nextSample = now + SAMPLE_MS;
    sampleTravel();
  }
  ticks++;
  botMs += b;
  worldMs += w;
  worst = Math.max(worst, b + w);
  now += Math.max(20, Math.round(b + w));
}
const st = bots.stats() as ReturnType<BotManager['stats']> & { thinkLagMs?: number };
const mem = process.memoryUsage();
console.log(JSON.stringify({
  bots: n,
  online: st.online,
  modes: st.modes,
  ticks,
  realTimeRatio: +((now - sim0) / (performance.now() - wall0)).toFixed(2),
  meanTickMs: +((botMs + worldMs) / ticks).toFixed(2),
  botMs: +(botMs / ticks).toFixed(2),
  worldMs: +(worldMs / ticks).toFixed(2),
  worstMs: +worst.toFixed(1),
  workers: Number(a.workers),
  jam: { ...jamTuning },
  travelCellsPerSec: travelMs > 0 ? +(travelCells / (travelMs / 1000)).toFixed(3) : null,
  travelSamples: travelMs / SAMPLE_MS,
  blockedSteps: walkStats.blocked,
  sideSteps: walkStats.sideSteps,
  thinkLagMs: st.thinkLagMs,
  siege: a.siege ? {
    ...world.monsterSiege.status(now),
    drafted,
    inSafeZone: MONSTER_SIEGE_CONFIG.towns.map((t) => [...world.monsterSiege.aliveIn(t.key)].filter((m) => !m.death && inSafeZone(m, world)).length),
  } : undefined,
  heapMB: Math.round(mem.heapUsed / 1e6),
  rssMB: Math.round(mem.rss / 1e6),
}));
await bots.stopPathWorkers();
db.close();
