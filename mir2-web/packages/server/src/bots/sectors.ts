// Not Delphi: floor sector grid for AI bots on big spots (dungeons and wide fields, range >= BIG_SPOT_RANGE).
// Built lazily once per map via a single BFS from the map's gate cells, so every sector anchor is guaranteed walkable
// and reachable within its connected component. No live monster data is ever read.
import type { Cell, PathCache, Walkable } from './path';

/** Near radius used when commuting to a sector anchor (shared between PathCache pre-seeding and walkTo). */
export const SECTOR_GOAL_NEAR = 10;

/** Cells per side of one farming sector (40x40 = real room/wing size so bots farm instead of rotating constantly). */
export const SECTOR_SIZE = 40;
/** Sectors are grouped in hubs of about this size (3x3 = 9 sectors/hub) for shared pre-seeded PathCache highways. */
export const HUB_SIZE = 120;
/** Minimum walkable tiles in a sector (skips tiny corridor slivers; falls back to smaller on tiny test maps). */
const MIN_SECTOR_TILES = 60;
/** Distance from any map gate within which a sector counts as a gate/entrance sector. */
const GATE_NEAR = 24;
/** Time before a cleared sector regains full freshness for the same bot (3 min, typical dungeon respawn). */
export const SECTOR_COOLDOWN_MS = 3 * 60_000;
/** Per-bot deterministic affinity spread (+-20%, matching zones.ts LIKING). */
const SECTOR_LIKING = 0.2;
/** Sectors within this share of the best score are picked at random. */
const SECTOR_BAND = 0.25;

export interface FloorSector {
  /** Stable key `${map}:${component}:${sx}:${sy}` for load tracking and visited memory. */
  readonly id: string;
  readonly map: string;
  /** Connected-component index from the map BFS (bots only pick sectors in their own component). */
  readonly component: number;
  /** Guaranteed walkable, non-gate anchor cell near the sector's walkable centroid. */
  readonly ax: number;
  readonly ay: number;
  /** Number of reachable walkable tiles in this sector. */
  readonly walkable: number;
  /** True when the anchor sits near an entrance or exit gate on this map. */
  readonly nearGate: boolean;
  /** Shared hub cell of the sector's HUB_SIZE block (same component): the target of the long, cached commute. */
  readonly hx: number;
  readonly hy: number;
  /** Reachable non-gate cells of the sector (key y * 65536 + x): each bot picks its own goal cell from them. */
  readonly cells: readonly number[];
}

export interface MapSectors {
  readonly map: string;
  readonly width: number;
  readonly height: number;
  readonly sectors: readonly FloorSector[];
  /** Connected component of cell (x, y), or -1 when unwalkable / out of bounds. */
  componentAt(x: number, y: number): number;
  /** Nearest sector in the same connected component as (x, y), or null. */
  sectorAt(x: number, y: number): FloorSector | null;
}

const DIR_X = [0, 1, 1, 1, 0, -1, -1, -1];
const DIR_Y = [-1, -1, 0, 1, 1, 1, 0, -1];

const cheb = (ax: number, ay: number, bx: number, by: number): number => Math.max(Math.abs(ax - bx), Math.abs(ay - by));

/** Deterministic per-bot liking of a sector: 1 +- SECTOR_LIKING (FNV-1a, matching zones.ts). */
export function sectorAffinity(botName: string, sectorId: string): number {
  let h = 2166136261;
  const key = `${botName}\0${sectorId}`;
  for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
  return 1 + (((h >>> 0) / 0xffffffff) * 2 - 1) * SECTOR_LIKING;
}

/**
 * Flood-fills walkable tiles of `grid` starting from `seeds` (gate entries/exits and optional fallback positions),
 * partitions each connected component into `SECTOR_SIZE x SECTOR_SIZE` sectors, and picks one reachable non-gate
 * anchor cell per sector near its centroid.
 */
export function buildMapSectors(
  map: string,
  grid: Walkable,
  gatePoints: readonly { x: number; y: number }[],
  gateCells: ReadonlySet<number>,
  extraSeeds: readonly { x: number; y: number }[] = [],
  sectorSize = SECTOR_SIZE,
  paths?: PathCache,
): MapSectors {
  const { width, height } = grid;
  const total = width * height;
  const comp = new Int32Array(total);
  comp.fill(-1);

  // Collect valid walkable BFS start points (preferring neighbors if a gate tile itself is blocked).
  const seeds: { x: number; y: number }[] = [];
  const trySeed = (sx: number, sy: number): void => {
    if (sx >= 0 && sy >= 0 && sx < width && sy < height && grid.isWalkable(sx, sy)) {
      seeds.push({ x: sx, y: sy });
      return;
    }
    for (let d = 0; d < 8; d++) {
      const nx = sx + DIR_X[d];
      const ny = sy + DIR_Y[d];
      if (nx >= 0 && ny >= 0 && nx < width && ny < height && grid.isWalkable(nx, ny)) {
        seeds.push({ x: nx, y: ny });
        return;
      }
    }
  };
  for (const g of gatePoints) trySeed(g.x, g.y);
  for (const s of extraSeeds) trySeed(s.x, s.y);

  // Fallback for gate-less maps (e.g. unit tests): sample coarse grid points so the main walkable area is covered.
  if (seeds.length === 0) {
    const step = Math.max(1, Math.floor(sectorSize / 2));
    for (let y = 0; y < height; y += step) {
      for (let x = 0; x < width; x += step) {
        if (grid.isWalkable(x, y)) seeds.push({ x, y });
      }
    }
  }

  interface Bucket {
    component: number;
    sx: number;
    sy: number;
    walkable: number;
    sumX: number;
    sumY: number;
    cells: number[]; // packed y * 65536 + x (non-gate walkable cells)
  }

  const buckets = new Map<string, Bucket>();
  const queue = new Int32Array(total);
  let nextComp = 0;

  for (const seed of seeds) {
    const startIdx = seed.y * width + seed.x;
    if (comp[startIdx] !== -1) continue;
    const cid = nextComp++;
    comp[startIdx] = cid;
    let head = 0;
    let tail = 0;
    queue[tail++] = startIdx;

    while (head < tail) {
      const idx = queue[head++];
      const y = (idx / width) | 0;
      const x = idx - y * width;
      const key = y * 65536 + x;
      if (!gateCells.has(key)) {
        const sx = (x / sectorSize) | 0;
        const sy = (y / sectorSize) | 0;
        const bk = `${cid}:${sx}:${sy}`;
        let b = buckets.get(bk);
        if (!b) {
          b = { component: cid, sx, sy, walkable: 0, sumX: 0, sumY: 0, cells: [] };
          buckets.set(bk, b);
        }
        b.walkable++;
        b.sumX += x;
        b.sumY += y;
        b.cells.push(key);
      }
      for (let d = 0; d < 8; d++) {
        const nx = x + DIR_X[d];
        const ny = y + DIR_Y[d];
        if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
        const nIdx = ny * width + nx;
        if (comp[nIdx] !== -1 || !grid.isWalkable(nx, ny)) continue;
        comp[nIdx] = cid;
        queue[tail++] = nIdx;
      }
    }
  }

  // Keep sectors with enough walkable tiles (fall back to >= 1 if the map is very small).
  const allBuckets = [...buckets.values()];
  const minTiles = allBuckets.some((b) => b.walkable >= MIN_SECTOR_TILES) ? MIN_SECTOR_TILES : 1;
  const sectors: (Omit<FloorSector, 'hx' | 'hy'> & { hx: number; hy: number; hub: string })[] = [];
  const hubFactor = Math.max(1, Math.round(HUB_SIZE / sectorSize));

  for (const b of allBuckets) {
    if (b.walkable < minTiles || b.cells.length === 0) continue;
    const cx = b.sumX / b.walkable;
    const cy = b.sumY / b.walkable;
    // Pick the walkable non-gate cell closest to the sector centroid (guaranteed reachable and inside the room).
    let bestKey = b.cells[0];
    let bestDist2 = Infinity;
    for (let i = 0; i < b.cells.length; i++) {
      const k = b.cells[i];
      const x = k & 0xffff;
      const y = k >>> 16;
      const dx = x - cx;
      const dy = y - cy;
      const d2 = dx * dx + dy * dy;
      if (d2 < bestDist2) {
        bestDist2 = d2;
        bestKey = k;
      }
    }
    const ax = bestKey & 0xffff;
    const ay = bestKey >>> 16;
    const nearGate = gatePoints.some((g) => cheb(ax, ay, g.x, g.y) <= GATE_NEAR);
    sectors.push({
      id: `${map}:${b.component}:${b.sx}:${b.sy}`,
      map,
      component: b.component,
      ax,
      ay,
      walkable: b.walkable,
      nearGate,
      cells: b.cells,
      hx: ax,
      hy: ay,
      hub: `${b.component}:${Math.floor(b.sx / hubFactor)}:${Math.floor(b.sy / hubFactor)}`,
    });
  }

  // Hub cell per HUB_SIZE block: the sector anchor closest to the block's walkable centroid (weighted by tiles).
  const hubs = new Map<string, { sumX: number; sumY: number; n: number; members: typeof sectors }>();
  for (const s of sectors) {
    let h = hubs.get(s.hub);
    if (!h) {
      h = { sumX: 0, sumY: 0, n: 0, members: [] };
      hubs.set(s.hub, h);
    }
    h.sumX += s.ax * s.walkable;
    h.sumY += s.ay * s.walkable;
    h.n += s.walkable;
    h.members.push(s);
  }
  const hubCells: { x: number; y: number; component: number }[] = [];
  for (const h of hubs.values()) {
    const cx = h.sumX / h.n;
    const cy = h.sumY / h.n;
    let best = h.members[0];
    for (const m of h.members) if ((m.ax - cx) ** 2 + (m.ay - cy) ** 2 < (best.ax - cx) ** 2 + (best.ay - cy) ** 2) best = m;
    for (const m of h.members) {
      m.hx = best.ax;
      m.hy = best.ay;
    }
    hubCells.push({ x: best.ax, y: best.ay, component: best.component });
  }

  // Pre-seed PathCache with exact shortest paths from each distinct entrance/exit gate to every reachable hub
  // anchor AND every other gate on the floor (0 A* nodes needed on arrival or floor crossing).
  if (paths && sectors.length > 0 && gatePoints.length > 0) {
    const distinctGates: { x: number; y: number; rawX: number; rawY: number }[] = [];
    for (const g of gatePoints) {
      if (distinctGates.some((o) => cheb(o.rawX, o.rawY, g.x, g.y) <= 4)) continue;
      let sx = g.x;
      let sy = g.y;
      if (sx < 0 || sy < 0 || sx >= width || sy >= height || !grid.isWalkable(sx, sy) || gateCells.has(sy * 65536 + sx)) {
        let found = false;
        for (let d = 0; d < 8; d++) {
          const nx = g.x + DIR_X[d];
          const ny = g.y + DIR_Y[d];
          if (nx >= 0 && ny >= 0 && nx < width && ny < height && grid.isWalkable(nx, ny) && !gateCells.has(ny * 65536 + nx)) {
            sx = nx;
            sy = ny;
            found = true;
            break;
          }
        }
        if (!found) continue;
      }
      distinctGates.push({ x: sx, y: sy, rawX: g.x, rawY: g.y });
    }

    const parent = new Int32Array(total);
    for (const gate of distinctGates) {
      const startIdx = gate.y * width + gate.x;
      const gComp = comp[startIdx];
      if (gComp === -1) continue;
      parent.fill(-1);
      parent[startIdx] = startIdx;
      let head = 0;
      let tail = 0;
      queue[tail++] = startIdx;
      while (head < tail) {
        const idx = queue[head++];
        const y = (idx / width) | 0;
        const x = idx - y * width;
        for (let d = 0; d < 8; d++) {
          const nx = x + DIR_X[d];
          const ny = y + DIR_Y[d];
          if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
          const nIdx = ny * width + nx;
          if (parent[nIdx] !== -1 || comp[nIdx] !== gComp || gateCells.has(nIdx === startIdx ? -1 : ny * 65536 + nx)) continue;
          parent[nIdx] = idx;
          queue[tail++] = nIdx;
        }
      }
      for (const s of hubCells) {
        if (s.component !== gComp) continue;
        const goalIdx = s.y * width + s.x;
        if (parent[goalIdx] === -1 || goalIdx === startIdx) continue;
        const rev: Cell[] = [];
        for (let cur = goalIdx; cur !== startIdx; cur = parent[cur]) {
          const cy = (cur / width) | 0;
          const cx = cur - cy * width;
          rev.push({ x: cx, y: cy });
        }
        rev.reverse();
        // Trim the tail once within SECTOR_GOAL_NEAR so it matches walkTo({ near: SECTOR_GOAL_NEAR }).
        while (rev.length > 1 && cheb(rev[rev.length - 2].x, rev[rev.length - 2].y, s.x, s.y) <= SECTOR_GOAL_NEAR) {
          rev.pop();
        }
        if (rev.length >= 20) paths.add(map, s.x, s.y, SECTOR_GOAL_NEAR, rev, { x: gate.x, y: gate.y }, true);
      }
      // Also pre-seed gate-to-gate highways (near = 0) so bots crossing a floor never stall on A* farSearch.
      for (const other of distinctGates) {
        if (other === gate) continue;
        const goalIdx = other.y * width + other.x;
        if (parent[goalIdx] === -1 || goalIdx === startIdx) continue;
        const rev: Cell[] = [];
        for (let cur = goalIdx; cur !== startIdx; cur = parent[cur]) {
          const cy = (cur / width) | 0;
          const cx = cur - cy * width;
          rev.push({ x: cx, y: cy });
        }
        rev.reverse();
        if (other.rawX !== other.x || other.rawY !== other.y) {
          rev.push({ x: other.rawX, y: other.rawY });
        }
        if (rev.length >= 20) paths.add(map, other.rawX, other.rawY, 0, rev, { x: gate.x, y: gate.y }, true);
      }
    }
  }

  const finalSectors: FloorSector[] = sectors.map(({ hub: _hub, ...rest }) => rest);
  const componentAt = (x: number, y: number): number => {
    if (x < 0 || y < 0 || x >= width || y >= height) return -1;
    const c = comp[y * width + x];
    if (c !== -1) return c;
    // Standing on a temporarily blocked cell: check immediate neighbors.
    for (let d = 0; d < 8; d++) {
      const nx = x + DIR_X[d];
      const ny = y + DIR_Y[d];
      if (nx >= 0 && ny >= 0 && nx < width && ny < height && comp[ny * width + nx] !== -1) {
        return comp[ny * width + nx];
      }
    }
    return -1;
  };

  return {
    map,
    width,
    height,
    sectors: finalSectors,
    componentAt,
    sectorAt(x: number, y: number): FloorSector | null {
      const cid = componentAt(x, y);
      let best: FloorSector | null = null;
      let bestD = Infinity;
      for (const s of finalSectors) {
        if (cid >= 0 && s.component !== cid) continue;
        const d = cheb(x, y, s.ax, s.ay);
        if (d < bestD) {
          bestD = d;
          best = s;
        }
      }
      return best;
    },
  };
}

/**
 * Pre-seeds PathCache with exact shortest paths from town hubs (safe zones / teleport arrivals) to every distinct
 * outgoing map gate on an open-world map (0, 1, 3, 4, 5, 6, 11). Eliminates A* node-cap failures on huge 800x800
 * maps (e.g. 苍月岛 5 -> 牛魔寺庙 D2070 and 盟重 3 -> 祖玛 0157, which otherwise exceed 150k A* nodes).
 */
export function seedTownHighways(
  map: string,
  grid: Walkable,
  starts: readonly { x: number; y: number }[],
  gateTargets: readonly { x: number; y: number }[],
  gateCells: ReadonlySet<number>,
  paths: PathCache,
): void {
  const { width, height } = grid;
  const total = width * height;
  const distinctStarts: { x: number; y: number }[] = [];
  const nearWalkable = (gx: number, gy: number): { x: number; y: number } | null => {
    if (gx >= 0 && gy >= 0 && gx < width && gy < height && grid.isWalkable(gx, gy) && !gateCells.has(gy * 65536 + gx)) {
      return { x: gx, y: gy };
    }
    for (let d = 0; d < 8; d++) {
      const nx = gx + DIR_X[d];
      const ny = gy + DIR_Y[d];
      if (nx >= 0 && ny >= 0 && nx < width && ny < height && grid.isWalkable(nx, ny) && !gateCells.has(ny * 65536 + nx)) {
        return { x: nx, y: ny };
      }
    }
    return null;
  };
  for (const s of starts) {
    if (distinctStarts.some((o) => cheb(o.x, o.y, s.x, s.y) <= 16)) continue;
    const w = nearWalkable(s.x, s.y);
    if (w) distinctStarts.push(w);
  }
  const distinctGoals: { x: number; y: number; rawX: number; rawY: number }[] = [];
  for (const g of gateTargets) {
    if (distinctGoals.some((o) => cheb(o.rawX, o.rawY, g.x, g.y) <= 6)) continue;
    const w = nearWalkable(g.x, g.y);
    if (w) distinctGoals.push({ x: w.x, y: w.y, rawX: g.x, rawY: g.y });
  }
  if (distinctStarts.length === 0 || distinctGoals.length === 0) return;

  const parent = new Int32Array(total);
  const queue = new Int32Array(total);
  for (const start of distinctStarts) {
    const startIdx = start.y * width + start.x;
    parent.fill(-1);
    parent[startIdx] = startIdx;
    let head = 0;
    let tail = 0;
    queue[tail++] = startIdx;
    while (head < tail) {
      const idx = queue[head++];
      const y = (idx / width) | 0;
      const x = idx - y * width;
      for (let d = 0; d < 8; d++) {
        const nx = x + DIR_X[d];
        const ny = y + DIR_Y[d];
        if (nx < 0 || ny < 0 || nx >= width || ny >= height) continue;
        const nIdx = ny * width + nx;
        if (parent[nIdx] !== -1 || !grid.isWalkable(nx, ny) || gateCells.has(ny * 65536 + nx)) continue;
        parent[nIdx] = idx;
        queue[tail++] = nIdx;
      }
    }
    for (const goal of distinctGoals) {
      const goalIdx = goal.y * width + goal.x;
      if (parent[goalIdx] === -1 || goalIdx === startIdx) continue;
      const rev: Cell[] = [];
      for (let cur = goalIdx; cur !== startIdx; cur = parent[cur]) {
        const cy = (cur / width) | 0;
        const cx = cur - cy * width;
        rev.push({ x: cx, y: cy });
      }
      rev.reverse();
      if (goal.rawX !== goal.x || goal.rawY !== goal.y) {
        rev.push({ x: goal.rawX, y: goal.rawY });
      }
      if (rev.length >= 20) paths.add(map, goal.rawX, goal.rawY, 0, rev, { x: start.x, y: start.y }, true);
    }
  }
}

export interface PickSectorInput {
  readonly mapSectors: MapSectors;
  readonly spot: { x: number; y: number; range: number };
  readonly here: { x: number; y: number };
  readonly botName: string;
  readonly sectorLoad: (id: string) => number;
  readonly visitedAt: (id: string) => number;
  readonly now: number;
  readonly pick: (n: number) => number;
  /** Sector to exclude when rotating out of a dry/crowded sector (null on initial floor entry). */
  readonly excludeId?: string | null;
}

/**
 * Picks a farming sector on the current floor using only map layout, shared sector load, gate avoidance, per-bot
 * affinity, and this bot's own visited history (no live monster omniscience).
 */
export function pickSector(input: PickSectorInput): FloorSector | null {
  const { mapSectors, spot, here, botName, sectorLoad, visitedAt, now, pick, excludeId = null } = input;
  const cid = mapSectors.componentAt(here.x, here.y);
  const inComp = cid >= 0
    ? mapSectors.sectors.filter((s) => s.component === cid)
    : mapSectors.sectors;
  if (inComp.length === 0) return null;

  const limit = spot.range + Math.ceil(SECTOR_SIZE / 2);
  let pool: readonly FloorSector[] = inComp.filter((s) => cheb(s.ax, s.ay, spot.x, spot.y) <= limit);
  if (pool.length === 0) pool = inComp;

  if (excludeId !== null && pool.length > 1) {
    const others = pool.filter((s) => s.id !== excludeId);
    if (others.length > 0) pool = others;
  }

  // Zero distance penalty on initial floor entry so arriving bots spread evenly across the whole floor (all 4 quadrants);
  // mild distance preference when rotating out of a cleared sector to sweep nearby rooms first.
  let best = -1;
  const scored: { s: FloorSector; score: number }[] = [];

  for (const s of pool) {
    const load = Math.max(0, sectorLoad(s.id));
    const gatePenalty = s.nearGate ? 3.0 : 0;
    const age = now - visitedAt(s.id);
    const fresh = age < SECTOR_COOLDOWN_MS ? 0.12 + 0.88 * Math.max(0, age / SECTOR_COOLDOWN_MS) : 1;
    const dist = cheb(here.x, here.y, s.ax, s.ay);
    const distDiv = excludeId === null ? 1 : 1 + dist / 90;
    const score =
      (Math.sqrt(s.walkable) / (1 + load * 2.5 + gatePenalty)) *
      fresh *
      sectorAffinity(botName, s.id) /
      distDiv;
    scored.push({ s, score });
    if (score > best) best = score;
  }

  if (best <= 0) return null;
  const floor = best * (1 - SECTOR_BAND);
  const top = scored.filter((e) => e.score >= floor);
  return top[pick(top.length)].s;
}
