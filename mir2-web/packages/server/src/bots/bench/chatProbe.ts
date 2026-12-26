// Not Delphi: a headless probe of what the bots say (tasks/todo.md, bot chat plan). Like bots:bench it runs the bots
// on a copy of a database: a warm-up, then it records every bot line (say, shout, whisper, guild) for `secs` and
// prints one JSON line: lines per second, distinct lines, the share of the most said lines, the guild share, lines a
// bot repeated, and lines heard again on the same map within 10 minutes.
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
import type { Player } from '../../game/player';
import { World } from '../../game/world';
import { BotManager } from '../botManager';

const { values: a } = parseArgs({
  options: {
    db: { type: 'string' },
    bots: { type: 'string', default: '5000' },
    warm: { type: 'string', default: '300' },
    secs: { type: 'string', default: '300' },
    workers: { type: 'string', default: '4' },
    top: { type: 'string', default: '15' },
  },
});
if (!a.db || path.resolve(a.db) === path.join(REPO_ROOT, 'data', 'mir2.sqlite')) {
  throw new Error('--db must name a copy of the database, not data/mir2.sqlite');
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
const WARM = Number(a.warm) * 1000;
let now = 0;
const lines: { who: string; place: string; text: string; at: number; ch: string }[] = [];
const record = (p: Player, text: string, ch: string, place: string): void => {
  if (p.bot && now >= WARM) lines.push({ who: p.name, place, text, at: now, ch });
};
world.chatListeners.push((p, text, channel) => record(p, text, channel, p.envir.name));
const gm = world.guildMgr;
const guildChat = gm.chat.bind(gm);
gm.chat = (p: Player, text: string): void => {
  record(p, text, 'guild', `g:${gm.guildOfPlayer(p.name)?.guild.name ?? ''}`);
  guildChat(p, text);
};
const yieldLoop = (): Promise<void> => new Promise((r) => setImmediate(r));
while (now < WARM + Number(a.secs) * 1000) {
  const t0 = performance.now();
  bots.tick(now);
  world.tick(now);
  await yieldLoop();
  now += now < WARM ? 20 : Math.max(20, Math.round(performance.now() - t0));
}
const count = new Map<string, number>();
for (const l of lines) count.set(l.text, (count.get(l.text) ?? 0) + 1);
const ranked = [...count].sort((x, y) => y[1] - x[1]);
const share = (k: number): number => +((100 * ranked.slice(0, k).reduce((s, [, v]) => s + v, 0)) / Math.max(1, lines.length)).toFixed(1);
// A bot that said a line it said before (in this window); a place that heard a line again within 10 minutes.
const byBot = new Map<string, Set<string>>();
let botRepeats = 0;
const lastAt = new Map<string, number>();
let placeRepeats = 0;
for (const l of lines) {
  const mine = byBot.get(l.who) ?? new Set<string>();
  if (mine.has(l.text)) botRepeats++;
  mine.add(l.text);
  byBot.set(l.who, mine);
  const k = `${l.place}\u0000${l.text}`;
  const at = lastAt.get(k);
  if (at !== undefined && l.at - at < 600_000) placeRepeats++;
  lastAt.set(k, l.at);
}
const byCh = new Map<string, number>();
for (const l of lines) byCh.set(l.ch, (byCh.get(l.ch) ?? 0) + 1);
console.log(JSON.stringify({
  bots: n,
  secs: Number(a.secs),
  lines: lines.length,
  perSec: +(lines.length / Number(a.secs)).toFixed(1),
  distinct: count.size,
  top10Pct: share(10),
  top30Pct: share(30),
  channels: Object.fromEntries(byCh),
  botRepeats,
  placeRepeats,
  top: ranked.slice(0, Number(a.top)).map(([t, c]) => `${t} x${c}`),
}));
await bots.stopPathWorkers();
db.close();
