// WebSocket server (path /ws) and the fixed-tick game loop (spec section 6).
// Each tick: World.tick (humans: queued actions, view scans), then every session flushes one batch.
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs';
import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';
import path from 'node:path';
import { WebSocketServer, type RawData } from 'ws';
import { bossAreas } from '@mir2/shared/game/bosses';
import { MAX_UP_LEVEL } from '@mir2/shared/game/levels';
import { HAM_ALL, HAM_PKATTACK } from '@mir2/shared/protocol/idents';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { HOME, MAX_PAYLOAD_BYTES, REPO_ROOT, SERVER_NAME, TICK_MS } from '../config';
import type { GameData } from '../data/gameData';
import { Database } from '../db/database';
import { HUMAN_MAX_GOLD } from '../game/drops';
import type { TaoistOptions } from '../game/context';
import { World, type HomePoint } from '../game/world';
import { BotManager } from '../bots/botManager';
import { heroFloor, refreshFloor } from './floorRefresh';
import { bossStatus, monsterDots } from './mapDots';
import { Session } from './session';

export interface GameServerOptions {
  port: number;
  host?: string;
  dbPath: string;
  mapDir: string;
  home?: HomePoint;
  seed?: number;
  tickMs?: number;
  /** GeeM2 game data (monsters, items, spawns, exp table); absent = none (M1 tests). */
  data?: GameData;
  /** Maps whose mongen lines spawn ([] = no spawns). */
  spawnMaps?: readonly string[];
  /** TEST ONLY (MIR2_TEST_HOOKS=1): enables POST /test/spawn, /test/player, /test/siege and /test/clear. Off by default. */
  testHooks?: boolean;
  /** DieScatterBag (default true = GeeM2): a dead player drops the bag. Env MIR2_DIE_DROP_BAG=0 turns it off. */
  dieDropBag?: boolean;
  /** ClientConf.boShowRedHPLable / boShowHPNumber (env MIR2_SHOW_HP_BAR / MIR2_SHOW_HP_NUMBER). */
  showHpBar?: boolean;
  showHpNumber?: boolean;
  /** Not Delphi: free NPC teleports (env MIR2_FREE_TELEPORT). */
  freeTeleport?: boolean;
  /** Not Delphi: MIR2_PLAYER_SPEED (players act this many times faster). */
  playerSpeed?: number;
  /** WorldOptions.autoPickup. */
  autoPickup?: boolean;
  /** WorldOptions.autoFireSword. */
  autoFireSword?: boolean;
  /** WorldOptions.taoist. */
  taoist?: TaoistOptions;
  /** WorldOptions.clientMaps. */
  clientMaps?: readonly string[];
  /** Not Delphi: AI bot heroes wanted online when the database has no count yet (MIR2_BOTS; 0 = none). Absent = no bots. */
  bots?: number;
  /** Optional static client public/dist directories for built production HTTP serving (decision D10). */
  publicDir?: string;
  distDir?: string;
  log?: (line: string) => void;
}

/** TEST ONLY: body of POST /test/spawn. Spawns a monster at the player's cell + (dx, dy). */
export interface TestSpawnRequest {
  player: string;
  monster: string;
  dx: number;
  dy: number;
  hp?: number;
  gold?: number;
}

/** TEST ONLY: body of POST /test/player. Sets level, HP, gold, items, bag durability, position, PK, or guild state. */
export interface TestPlayerRequest {
  player: string;
  /** M4: 1..MAX_UP_LEVEL; full HP/MP afterwards. Applied before hp, gold, give, bagDura, move. */
  level?: number;
  hp?: number;
  gold?: number;
  give?: string[];
  bagDura?: { name: string; dura: number; duraMax?: number };
  move?: { map?: string; x: number; y: number };
  pkPoint?: number;
  attackMode?: number;
  allowGuild?: boolean;
  buildGuild?: string;
  joinGuild?: string;
  /** M8: every pickaxe strike hits and yields ore (the e2e mining test). */
  luckyMiner?: boolean;
}

/** TEST ONLY: body of POST /test/siege. Controls Sabuk Castle siege, owner, and gate state. */
export interface TestSiegeRequest {
  action: 'start' | 'stop' | 'register' | 'setOwner' | 'setDoorHp' | 'openDoor' | 'closeDoor';
  guild?: string;
  hp?: number;
  durationMs?: number;
  captureDelayMs?: number;
}

async function readJson(req: IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const c of req) {
    size += (c as Buffer).length;
    if (size > 4096) throw new Error('body too large');
    chunks.push(c as Buffer);
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

export interface GameServer {
  readonly port: number;
  /** Saves every player at once, without closing anything (crash handler). Returns how many were saved. */
  saveAll(): number;
  close(): Promise<void>;
}

function toBytes(data: RawData): Uint8Array {
  if (Array.isArray(data)) return new Uint8Array(Buffer.concat(data));
  if (data instanceof ArrayBuffer) return new Uint8Array(data);
  return new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
}

/** TEST ONLY: the test hook answers these peers only. */
const LOOPBACK = new Set(['127.0.0.1', '::1', '::ffff:127.0.0.1']);

export async function createGameServer(o: GameServerOptions): Promise<GameServer> {
  const log = o.log ?? ((line: string) => console.log(`${new Date().toISOString()} ${line}`));
  const now = (): number => Math.floor(performance.now());
  const db = new Database(o.dbPath);
  const home = o.home ?? HOME;
  const world = new World({
    loadMap: (name) => parseMap(readFileSync(path.join(o.mapDir, `${name}.map`))),
    home,
    rng: createRng(o.seed ?? Date.now()),
    data: o.data,
    spawnMaps: o.spawnMaps,
    reserveMakeIndexes: (n) => db.reserveMakeIndexes(n),
    dieDropBag: o.dieDropBag,
    showHpBar: o.showHpBar,
    showHpNumber: o.showHpNumber,
    freeTeleport: o.freeTeleport,
    playerSpeed: o.playerSpeed,
    clientMaps: o.clientMaps,
    autoPickup: o.autoPickup,
    autoFireSword: o.autoFireSword,
    taoist: o.taoist,
    db,
    save: (name, snapshot) => {
      db.saveCharacter(name, snapshot);
      // Not Delphi: a bot's AI state (mode, spot, sector) is saved with its position, so a server that is killed
      // (npm run launch + Ctrl-C ends it before the shutdown save) restarts the bots where they were.
      bots?.saveState(name);
    },
    log,
  });
  world.envir(home.map); // load the home map now, so a missing map fails at start
  for (const m of new Set(o.spawnMaps ?? [])) {
    try { world.envir(m); } catch { /* map optional in unit-test subsets */ }
  }
  // Not Delphi: the AI bot heroes (packages/server/src/bots).
  const bots = o.bots === undefined
    ? null
    : new BotManager({
      world, db, speed: 1, defaultTarget: o.bots, wallClock: Date.now, log,
      // Not Delphi: far A* searches of the bots in worker threads (0 = on the main thread).
      pathWorkers: Number(process.env.MIR2_PATH_WORKERS ?? 4),
    });
  /** Tick time (ms) of the last second, for the bot panel. */
  const tickTimes = { sum: 0, n: 0, max: 0, avg: 0, peak: 0, at: 0 };
  const publicDir = path.resolve(o.publicDir ?? path.join(REPO_ROOT, 'packages', 'client', 'public'));
  const distDir = path.resolve(o.distDir ?? path.join(REPO_ROOT, 'packages', 'client', 'dist'));

  const registry = new Map<string, Session>();
  const sessions = new Set<Session>();
  const reply = (res: ServerResponse, status: number, body: unknown): void => {
    res.writeHead(status, { 'content-type': 'application/json' });
    res.end(JSON.stringify(body));
  };
  /** TEST ONLY: POST /test/spawn (enabled by testHooks / MIR2_TEST_HOOKS=1). */
  const testSpawn = async (req: IncomingMessage, res: ServerResponse): Promise<void> => {
    const from = req.socket.remoteAddress ?? '';
    if (!LOOPBACK.has(from)) return reply(res, 403, { error: 'test hooks accept local requests only' });
    const r = (await readJson(req)) as TestSpawnRequest;
    if (!Number.isInteger(r.dx) || !Number.isInteger(r.dy)) return reply(res, 400, { error: 'dx and dy must be integers' });
    const p = world.findPlayer(String(r.player));
    if (!p) return reply(res, 404, { error: 'no such player' });
    const m = world.spawnTestMonster(String(r.monster), p.envir.name, p.x + Number(r.dx), p.y + Number(r.dy), now(), {
      hp: r.hp === undefined ? undefined : Number(r.hp),
      gold: r.gold === undefined ? undefined : Number(r.gold),
    });
    if (!m) return reply(res, 404, { error: 'no such monster or no free cell' });
    log(`TEST HOOK: spawned ${m.name} ${m.id} at ${m.x},${m.y} for ${p.name}`);
    reply(res, 200, { id: m.id, x: m.x, y: m.y });
  };
  /** TEST ONLY: POST /test/player (enabled by testHooks / MIR2_TEST_HOOKS=1). */
  const testPlayer = async (req: IncomingMessage, res: ServerResponse): Promise<void> => {
    const from = req.socket.remoteAddress ?? '';
    if (!LOOPBACK.has(from)) return reply(res, 403, { error: 'test hooks accept local requests only' });
    const r = (await readJson(req)) as TestPlayerRequest;
    const p = world.findPlayer(String(r.player));
    if (!p) return reply(res, 404, { error: 'no such player' });
    if (r.level !== undefined) {
      if (!Number.isInteger(r.level) || r.level < 1 || r.level > MAX_UP_LEVEL) {
        return reply(res, 400, { error: `level must be an integer 1..${MAX_UP_LEVEL}` });
      }
      world.testSetLevel(p, r.level);
    }
    if (r.hp !== undefined) {
      if (!Number.isInteger(r.hp) || r.hp < 1) return reply(res, 400, { error: 'hp must be an integer >= 1' });
      world.testSetHp(p, r.hp);
    }
    if (r.gold !== undefined) {
      if (!Number.isInteger(r.gold) || r.gold < 0 || r.gold > HUMAN_MAX_GOLD) {
        return reply(res, 400, { error: `gold must be an integer 0..${HUMAN_MAX_GOLD}` });
      }
      world.testSetGold(p, r.gold);
    }
    for (const name of r.give ?? []) {
      if (!world.testGiveItem(p, String(name))) return reply(res, 400, { error: `cannot give ${name}` });
    }
    if (r.bagDura !== undefined) {
      const { name, dura, duraMax } = r.bagDura;
      if (typeof name !== 'string' || !Number.isInteger(dura) || dura < 0 || dura > 0xffff
        || (duraMax !== undefined && (!Number.isInteger(duraMax) || duraMax < 0 || duraMax > 0xffff))) {
        return reply(res, 400, { error: 'invalid bagDura' });
      }
      if (!world.testSetBagDura(p, name, dura, duraMax)) {
        return reply(res, 400, { error: `bag item ${name} not found` });
      }
    }
    if (r.pkPoint !== undefined) {
      if (!Number.isInteger(r.pkPoint) || r.pkPoint < 0 || r.pkPoint > 10_000) {
        return reply(res, 400, { error: 'pkPoint must be 0..10000' });
      }
      world.testSetPkPoint(p, r.pkPoint);
    }
    if (r.attackMode !== undefined) {
      if (!Number.isInteger(r.attackMode) || r.attackMode < HAM_ALL || r.attackMode > HAM_PKATTACK) {
        return reply(res, 400, { error: `attackMode must be ${HAM_ALL}..${HAM_PKATTACK}` });
      }
      p.attackMode = r.attackMode;
    }
    if (r.allowGuild !== undefined) p.allowGuild = Boolean(r.allowGuild);
    if (r.buildGuild !== undefined) world.testSetGuild(p, String(r.buildGuild), true);
    if (r.joinGuild !== undefined) world.testSetGuild(p, String(r.joinGuild), false);
    if (r.luckyMiner !== undefined) p.testLuckyMiner = Boolean(r.luckyMiner);
    if (r.move !== undefined) {
      const { map, x, y } = r.move;
      if (!Number.isInteger(x) || !Number.isInteger(y) || (map !== undefined && typeof map !== 'string')) {
        return reply(res, 400, { error: 'invalid move coordinates' });
      }
      const targetMap = map ?? p.envir.name;
      if (!world.spaceMove(p, targetMap, x, y, now())) {
        return reply(res, 400, { error: `cannot move to ${targetMap} (${x},${y})` });
      }
    }
    log(`TEST HOOK: player ${p.name} level ${p.level} hp ${p.hp} gold ${p.gold}, bag ${p.bag.length}, pos ${p.envir.name}(${p.x},${p.y})`);
    reply(res, 200, {
      level: p.level, hp: p.hp, gold: p.gold, bag: p.bag.length, map: p.envir.name, x: p.x, y: p.y, pkPoint: p.pkPoint,
    });
  };
  /** TEST ONLY: POST /test/siege (enabled by testHooks / MIR2_TEST_HOOKS=1). */
  const testSiege = async (req: IncomingMessage, res: ServerResponse): Promise<void> => {
    if (!LOOPBACK.has(req.socket.remoteAddress ?? '')) return reply(res, 403, { error: 'test hooks accept local requests only' });
    const r = (await readJson(req)) as TestSiegeRequest;
    const cm = world.castleMgr;
    switch (r.action) {
      case 'start':
        cm.startWar(now(), {
          durationMs: r.durationMs,
          captureDelayMs: r.captureDelayMs ?? 0,
          guilds: r.guild ? [r.guild] : undefined,
        });
        break;
      case 'stop':
        cm.stopWar(now());
        break;
      case 'register':
        if (!r.guild) return reply(res, 400, { error: 'guild required' });
        cm.registerAttacker(r.guild);
        break;
      case 'setOwner':
        cm.setOwnerGuild(r.guild ?? '', now());
        break;
      case 'setDoorHp':
        if (typeof r.hp !== 'number' || !Number.isInteger(r.hp) || r.hp < 0) return reply(res, 400, { error: 'invalid hp' });
        cm.setDoorHp(r.hp);
        break;
      case 'openDoor':
        cm.openDoor();
        break;
      case 'closeDoor':
        cm.closeDoor();
        break;
      default:
        return reply(res, 400, { error: `unknown siege action ${String(r.action)}` });
    }
    reply(res, 200, {
      underWar: cm.underWar,
      ownGuild: cm.ownGuild,
      doorHp: cm.mainDoor?.hp ?? null,
      doorOpen: cm.mainDoor?.doorOpen ?? false,
    });
  };
  /** TEST ONLY: POST /test/clear removes every test-spawned monster (enabled by testHooks / MIR2_TEST_HOOKS=1). */
  const testClear = (req: IncomingMessage, res: ServerResponse): void => {
    if (!LOOPBACK.has(req.socket.remoteAddress ?? '')) return reply(res, 403, { error: 'test hooks accept local requests only' });
    req.resume();
    const removed = world.clearTestMonsters(now());
    log(`TEST HOOK: cleared ${removed} test monsters`);
    reply(res, 200, { removed });
  };
  const MIME_TYPES: Readonly<Record<string, string>> = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.mjs': 'application/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.ogg': 'audio/ogg',
    '.mp3': 'audio/mpeg',
    '.svg': 'image/svg+xml',
    '.woff2': 'font/woff2',
  };
  const tryStaticFile = (root: string, relPath: string): { file: string; size: number } | null => {
    const abs = path.resolve(root, relPath);
    if (abs !== root && !abs.startsWith(root + path.sep)) return null;
    if (!existsSync(abs)) return null;
    const st = statSync(abs);
    if (!st.isFile()) return null;
    return { file: abs, size: st.size };
  };
  const serveStatic = (req: IncomingMessage, res: ServerResponse): boolean => {
    if (req.method !== 'GET' && req.method !== 'HEAD') return false;
    let pathname: string;
    try {
      pathname = decodeURIComponent(new URL(req.url ?? '/', 'http://localhost').pathname);
    } catch {
      res.writeHead(400);
      res.end();
      return true;
    }
    if (pathname.includes('\0') || pathname.includes('\\') || pathname.split('/').some((seg) => seg === '..')) {
      res.writeHead(403);
      res.end();
      return true;
    }
    const rel = path.posix.normalize(pathname).replace(/^\/+/, '');
    let hit: { file: string; size: number } | null = null;
    if (rel.startsWith('assets/')) hit = tryStaticFile(publicDir, rel);
    if (!hit) hit = tryStaticFile(distDir, rel === '' ? 'index.html' : rel);
    if (!hit && !path.posix.extname(rel)) hit = tryStaticFile(distDir, 'index.html');
    if (!hit) return false;
    const ext = path.posix.extname(hit.file).toLowerCase();
    res.writeHead(200, {
      'content-type': MIME_TYPES[ext] ?? 'application/octet-stream',
      'content-length': hit.size,
    });
    if (req.method === 'HEAD') res.end();
    else createReadStream(hit.file).pipe(res);
    return true;
  };
  const http = createServer((req, res) => {
    if (o.testHooks && req.method === 'POST' && req.url === '/test/clear') {
      testClear(req, res);
      return;
    }
    if (o.testHooks && req.method === 'POST' && req.url === '/test/spawn') {
      testSpawn(req, res).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    if (o.testHooks && req.method === 'POST' && req.url === '/test/player') {
      testPlayer(req, res).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    if (o.testHooks && req.method === 'POST' && req.url === '/test/siege') {
      testSiege(req, res).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    // Not Delphi: the gate cells of a map (MapInfo.txt) for the client's minimap markers, with the title of the map each
    // one leads to (the full map writes it next to the marker). `closed`: the gate leads nowhere, because the map is
    // not shipped to the client or has no map file (spaceMove refuses it); the full map marks it 不可达. `bosses`: the
    // boss spawn areas of the map.
    // Not Delphi: the AI bot panel. GET: the stats; POST {target}: the wanted online count (any player may set it).
    // `?by=<hero name>` adds `hero`: the floor that player stands on, for the bot window's 刷怪 tab.
    if ((req.url === '/api/bots' || req.url?.startsWith('/api/bots?by=')) && req.method === 'GET') {
      if (!bots) return reply(res, 200, { enabled: false });
      const by = new URL(req.url, 'http://localhost').searchParams.get('by') ?? '';
      return reply(res, 200, {
        enabled: true, tickMs: tickTimes.avg, tickPeakMs: tickTimes.peak, humans: world.humans.size, ...bots.stats(),
        monsterSiege: world.monsterSiege.status(world.lastTickTime),
        ...(by ? { hero: heroFloor(world, by) } : {}),
      });
    }
    // Not Delphi: POST {by}: fills every monster line of the map the hero stands on, when it is a dungeon floor.
    if (req.url === '/api/dungeon/refresh' && req.method === 'POST') {
      readJson(req).then((body) => {
        const by = String((body as { by?: unknown }).by ?? '');
        const r = refreshFloor(world, by, world.lastTickTime);
        reply(res, 200, { ...r, hero: heroFloor(world, by) });
      }).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    // Not Delphi (怪物攻城): any player starts the monster siege from the bot window. The reply (also sent to that
    // player as a system message) says why a start was refused (a siege is counting down, running or ending).
    if (req.url === '/api/siege/monster' && req.method === 'GET') {
      return reply(res, 200, world.monsterSiege.status(world.lastTickTime));
    }
    if (req.url === '/api/siege/monster/start' && req.method === 'POST') {
      readJson(req).then((body) => {
        const raw = String((body as { by?: unknown }).by ?? '').trim();
        const p = raw ? world.findPlayer(raw) : undefined;
        const who = p && !p.bot ? p.name : '某位勇士';
        const now = world.lastTickTime;
        const r = world.monsterSiege.start(who, now);
        if (p && !p.bot) world.sysMessage(p, r.message);
        return reply(res, 200, { ...r, status: world.monsterSiege.status(now) });
      }).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    // Not Delphi: the bots on one map for the bot window's live map: cell, level, job, status code and name.
    if (req.method === 'GET' && req.url?.startsWith('/api/bots/map?')) {
      const map = new URLSearchParams(req.url.slice('/api/bots/map?'.length)).get('map') ?? '';
      // [x, y, level, job, botState, name, mode, the map of its hunting spot ('' = none)]
      const list: [number, number, number, number, number, string, string, string][] = [];
      for (const p of world.players) {
        if (!p.bot || p.death || p.ghost || p.envir.name !== map) continue;
        const b = bots?.brainOf(p);
        list.push([p.x, p.y, p.level, p.job, p.botState, p.name, b?.mode ?? '', b?.spot?.map ?? '']);
      }
      const env = world.tryEnvir(map);
      return reply(res, 200, { map, width: env?.width ?? 0, height: env?.height ?? 0, bots: list });
    }
    // Not Delphi: the live state of one map for the minimap: the cells of the living online bots (white dots) and
    // monsters (red dots), and the boss timers.
    if (req.method === 'GET' && req.url?.startsWith('/api/bots/dots?')) {
      const map = new URLSearchParams(req.url.slice('/api/bots/dots?'.length)).get('map') ?? '';
      const dots: [number, number][] = [];
      for (const p of world.players) if (p.bot && !p.death && !p.ghost && p.envir.name === map) dots.push([p.x, p.y]);
      return reply(res, 200, { dots, monsters: monsterDots(world, map), bosses: bossStatus(world, map, world.lastTickTime) });
    }
    if (req.url === '/api/bots/target' && req.method === 'POST') {
      if (!bots) return reply(res, 400, { error: 'bots are off (MIR2_BOTS=0)' });
      readJson(req).then((body) => {
        const n = Number((body as { target?: unknown }).target);
        if (!Number.isFinite(n) || n < 0) return reply(res, 400, { error: 'target must be a number >= 0' });
        return reply(res, 200, { target: bots.setTarget(n) });
      }).catch((e: unknown) => reply(res, 400, { error: String(e) }));
      return;
    }
    if (req.method === 'GET' && req.url?.startsWith('/api/gates?')) {
      const map = new URLSearchParams(req.url.slice('/api/gates?'.length)).get('map') ?? '';
      const { gates: all, maps } = world.data.mapInfo;
      const gates = [...all.values()]
        .filter((g) => g.srcMap === map)
        .map((g) => ({
          x: g.sx,
          y: g.sy,
          to: g.dstMap,
          toTitle: maps.get(g.dstMap)?.title ?? g.dstMap,
          ...(world.canEnterMap(g.dstMap) ? {} : { closed: true }),
        }));
      // Not Delphi: the boss spawn areas of the map (shared/game/bosses.ts) for the minimap.
      const bosses = bossAreas(world.data.monGen, map);
      return reply(res, 200, { gates, bosses });
    }
    if (serveStatic(req, res)) return;
    res.writeHead(404);
    res.end();
  });
  const wss = new WebSocketServer({ server: http, path: '/ws', maxPayload: MAX_PAYLOAD_BYTES });
  wss.on('connection', (ws) => {
    const session = new Session({
      db, world, registry, now, wallClock: Date.now, log, serverName: SERVER_NAME,
      transport: {
        send: (bytes) => {
          if (ws.readyState === ws.OPEN) ws.send(bytes);
        },
        close: () => ws.close(),
      },
    });
    sessions.add(session);
    ws.on('message', (data, isBinary) => {
      if (!isBinary) {
        log('text frame: closing the connection');
        session.close('text frame');
        return;
      }
      session.receive(toBytes(data));
    });
    ws.on('close', () => {
      try {
        session.close('disconnect');
      } finally {
        sessions.delete(session);
      }
    });
    ws.on('error', (e) => log(`socket error: ${e.message}`));
  });

  const timer = setInterval(() => {
    const t0 = performance.now();
    try {
      const t = now();
      bots?.tick(t);
      world.tick(t);
    } catch (e) {
      log(`tick error: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
    }
    const dt = performance.now() - t0;
    tickTimes.sum += dt;
    tickTimes.n++;
    tickTimes.max = Math.max(tickTimes.max, dt);
    if (t0 - tickTimes.at >= 1000) {
      tickTimes.avg = Math.round((tickTimes.sum / tickTimes.n) * 100) / 100;
      tickTimes.peak = Math.round(tickTimes.max * 100) / 100;
      tickTimes.sum = 0;
      tickTimes.n = 0;
      tickTimes.max = 0;
      tickTimes.at = t0;
    }
    for (const s of sessions) {
      try {
        s.flush();
      } catch (e) {
        log(`flush error: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
        s.close('flush error');
      }
    }
  }, o.tickMs ?? TICK_MS);

  await new Promise<void>((resolve, reject) => {
    // EADDRINUSE and friends reach the caller instead of crashing the process. ws re-emits the http
    // listen error on the WebSocketServer, so it needs a handler too.
    const ignore = (): void => {};
    http.once('error', reject);
    wss.on('error', ignore);
    http.listen(o.port, o.host ?? '0.0.0.0', () => {
      http.off('error', reject);
      wss.off('error', ignore);
      resolve();
    });
  });
  const port = (http.address() as AddressInfo).port;

  return {
    port,
    saveAll: () => db.transaction(() => world.saveAll()),
    async close(): Promise<void> {
      clearInterval(timer);
      for (const s of sessions) s.close('shutdown');
      bots?.shutdown();
      await bots?.stopPathWorkers();
      for (const c of wss.clients) c.terminate();
      await new Promise<void>((resolve) => wss.close(() => resolve()));
      http.closeAllConnections();
      await new Promise<void>((resolve) => http.close(() => resolve()));
      db.close();
    },
  };
}
