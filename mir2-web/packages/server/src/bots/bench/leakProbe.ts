// Not Delphi: a headless leak probe (2026-12-11: the live server died after 4.5 h with "heap out of memory" at 3.7 GB).
// Runs the bots like botBench.ts, then every --every seconds (real time) forces a GC and prints the live heap and the
// size of the collections that could grow. Run with: node --expose-gc --max-old-space-size=8000 --import tsx <this file>.
// Never point --db at data/mir2.sqlite: the run saves bots into the database it uses.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { scaleExpConfig } from '@mir2/shared/game/levels';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { REPO_ROOT } from '../../config';
import { loadGameData } from '../../data/gameData';
import { Database } from '../../db/database';
import { MONSTER_SIEGE_CONFIG } from '../../game/monsterSiegeConfig';
import { World } from '../../game/world';
import { BotManager } from '../botManager';

const { values: a } = parseArgs({
  options: {
    db: { type: 'string' },
    bots: { type: 'string', default: '8000' },
    mins: { type: 'string', default: '20' },
    every: { type: 'string', default: '60' },
  },
});
if (!a.db || path.resolve(a.db) === path.join(REPO_ROOT, 'data', 'mir2.sqlite')) {
  throw new Error('--db must name a copy of the database, not data/mir2.sqlite');
}
const gc = (globalThis as { gc?: () => void }).gc;
if (!gc) throw new Error('run with node --expose-gc');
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
  monsterSiege: { ...MONSTER_SIEGE_CONFIG },
});
for (const m of CLIENT_MAPS) {
  try {
    world.envir(m);
  } catch {
    /* optional map */
  }
}
const n = Number(a.bots);
const bots = new BotManager({ world, db, speed: 1.5, defaultTarget: n, wallClock: Date.now, pathWorkers: 0 });
bots.setTarget(n);
type Priv = Record<string, unknown>;
const w = world as unknown as Priv;
const b = bots as unknown as Priv;
const sizeOf = (o: unknown): number => {
  if (o instanceof Map || o instanceof Set) return o.size;
  if (Array.isArray(o)) return o.length;
  return -1;
};
const pathCells = (): { goals: number; paths: number; cells: number } => {
  const m = (b.paths as { paths: Map<string, unknown[][]> }).paths; // the paths found while playing (not the kept ones)
  let paths = 0;
  let cells = 0;
  for (const list of m.values()) {
    paths += list.length;
    for (const p of list) cells += p.length;
  }
  return { goals: m.size, paths, cells };
};
const yieldLoop = (): Promise<void> => new Promise((r) => setImmediate(r));
let now = 0;
const t0 = performance.now();
let nextSample = 0;
const every = Number(a.every) * 1000;
/** The sizes of the per-bot collections that could grow, summed over all bots. */
const brainSums = (): { sector: number; badSpots: number; badGates: number; mapsSeen: number; path: number } => {
  const t = { sector: 0, badSpots: 0, badGates: 0, mapsSeen: 0, path: 0 };
  for (const p of world.players) {
    const br = bots.brainOf(p) as unknown as Priv | null;
    if (!br) continue;
    t.sector += sizeOf(br.sectorVisited);
    t.badSpots += sizeOf(br.badSpots);
    t.badGates += sizeOf(br.badGates);
    t.mapsSeen += sizeOf(br.mapsSeen);
    t.path += sizeOf(br.path);
  }
  return t;
};
console.log('min heapMB rssMB online monsters groundItems events delayed loggedErr killNotice pathGoals paths pathCells market sales sectorVisited badSpots badGates mapsSeen botPath');
while (performance.now() - t0 < Number(a.mins) * 60_000) {
  bots.tick(now);
  world.tick(now);
  await yieldLoop();
  now += 20;
  if (performance.now() - t0 >= nextSample) {
    nextSample += every;
    gc();
    const mem = process.memoryUsage();
    let monsters = 0;
    for (const _ of world.monsters()) monsters++;
    let ground = 0;
    for (const env of world.loadedEnvirs()) for (const _ of env.allItems()) ground++;
    const pc = pathCells();
    const bs = brainSums();
    console.log([
      ((performance.now() - t0) / 60_000).toFixed(1), Math.round(mem.heapUsed / 1e6), Math.round(mem.rss / 1e6), bots.stats().online,
      monsters, ground, sizeOf(w.events), sizeOf(w.delayed), sizeOf(w.loggedErrors), sizeOf(w.killNoticeAt),
      pc.goals, pc.paths, pc.cells, world.market.size, world.market.sales.length,
      bs.sector, bs.badSpots, bs.badGates, bs.mapsSeen, bs.path,
    ].join(' '));
  }
}
await bots.stopPathWorkers();
db.close();
