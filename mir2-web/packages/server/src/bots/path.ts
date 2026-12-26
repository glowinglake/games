// Not Delphi: path finding for the AI bot heroes. A* on one map (8 directions, like a player walks) and a route of
// map gates between maps (breadth-first over the MapInfo gates).
import type { MapGate } from '@mir2/shared/game/mapInfo';

export interface Cell {
  x: number;
  y: number;
}

export interface Walkable {
  readonly width: number;
  readonly height: number;
  isWalkable(x: number, y: number): boolean;
}

const DX = [0, 1, 1, 1, 0, -1, -1, -1];
const DY = [-1, -1, 0, 1, 1, 1, 0, -1];
const TILE_SHIFT = 6;
const TILE_MASK = (1 << TILE_SHIFT) - 1;
const TILE_CELLS = 1 << (TILE_SHIFT * 2);

/** A min-heap of [f, key] pairs backed by flat typed arrays (sift with a hole, no swaps, zero per-push boxing). */
class Heap {
  private f: Float64Array;
  private k: Int32Array;
  private len = 0;

  constructor(cap = 256) {
    this.f = new Float64Array(cap);
    this.k = new Int32Array(cap);
  }

  get size(): number {
    return this.len;
  }

  reset(): void {
    this.len = 0;
  }

  /** The key on top (not removed). */
  peek(): number {
    return this.k[0];
  }

  push(fv: number, kv: number): void {
    let i = this.len++;
    if (i >= this.f.length) {
      const nextCap = this.f.length * 2;
      const nf = new Float64Array(nextCap);
      nf.set(this.f);
      this.f = nf;
      const nk = new Int32Array(nextCap);
      nk.set(this.k);
      this.k = nk;
    }
    const a = this.f;
    const b = this.k;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (a[p] <= fv) break;
      a[i] = a[p];
      b[i] = b[p];
      i = p;
    }
    a[i] = fv;
    b[i] = kv;
  }

  pop(): number {
    const a = this.f;
    const b = this.k;
    const top = b[0];
    const n = --this.len;
    if (n > 0) {
      const lf = a[n];
      const lk = b[n];
      let i = 0;
      for (;;) {
        const l = (i << 1) + 1;
        if (l >= n) break;
        const r = l + 1;
        const m = r < n && a[r] < a[l] ? r : l;
        if (a[m] >= lf) break;
        a[i] = a[m];
        b[i] = b[m];
        i = m;
      }
      a[i] = lf;
      b[i] = lk;
    }
    return top;
  }
}

/**
 * A* from (sx, sy) to (tx, ty) over walkable cells (8 directions, every step costs 1). `near` > 0 stops at the
 * first cell within that many cells of the target (Chebyshev), so a target cell that is blocked (an NPC) can be
 * reached. The search runs in pieces: run(n) expands up to n more cells, so a long search can be spread over many
 * server ticks. `maxNodes` caps the whole search.
 */
export class PathSearch {
  /**
   * Paged flat Int32Array tiles (64x64 cells per page, allocated only for touched regions).
   * Stored entry: ((cost + 1) << 3) | dir; 0 means unvisited.
   */
  private readonly tilesW: number;
  private readonly pages: (Int32Array | undefined)[];
  private readonly open = new Heap(256);
  private readonly start: number;
  private expanded = 0;
  private result: Cell[] | null | undefined;

  constructor(
    private readonly g: Walkable, sx: number, sy: number, private readonly tx: number, private readonly ty: number,
    private readonly near = 0, private readonly maxNodes = 40_000,
  ) {
    this.start = (sy << 16) | sx;
    this.tilesW = (g.width + TILE_MASK) >> TILE_SHIFT;
    const tilesH = (g.height + TILE_MASK) >> TILE_SHIFT;
    this.pages = new Array<Int32Array | undefined>(this.tilesW * tilesH);
    if (this.isDone(sx, sy)) {
      this.result = [];
      return;
    }
    const pIdx = (sy >> TILE_SHIFT) * this.tilesW + (sx >> TILE_SHIFT);
    const page = new Int32Array(TILE_CELLS);
    this.pages[pIdx] = page;
    page[((sy & TILE_MASK) << TILE_SHIFT) | (sx & TILE_MASK)] = 8; // cost=0 -> (0+1)<<3 | 0
    this.open.push(this.h(sx, sy), this.start);
  }

  /** Cells expanded so far. */
  get nodes(): number {
    return this.expanded;
  }

  private isDone(x: number, y: number): boolean {
    return Math.max(Math.abs(x - this.tx), Math.abs(y - this.ty)) <= this.near;
  }

  private h(x: number, y: number): number {
    return Math.max(0, Math.max(Math.abs(x - this.tx), Math.abs(y - this.ty)) - this.near);
  }

  /**
   * Expands up to `chunk` more cells. Returns the cells after the start, in order ([] when already there), null when
   * no path is found within `maxNodes`, or 'more' when the piece ended first.
   */
  run(chunk = Infinity): Cell[] | null | 'more' {
    if (this.result !== undefined) return this.result;
    const { g, pages, tilesW, open, tx, ty, near } = this;
    const w = g.width;
    const h = g.height;
    const stop = Math.min(this.maxNodes, this.expanded + chunk);
    while (open.size > 0) {
      // Peek first: at the end of a piece the top cell stays in the heap, so pieces pop in the same order as one run.
      const cur = open.peek();
      const cx = cur & 0xffff;
      const cy = cur >>> 16;
      const dxGoal = cx > tx ? cx - tx : tx - cx;
      const dyGoal = cy > ty ? cy - ty : ty - cy;
      if ((dxGoal > dyGoal ? dxGoal : dyGoal) <= near) {
        const out: Cell[] = [];
        for (let x = cx, y = cy; ((y << 16) | x) !== this.start;) {
          out.push({ x, y });
          const d = pages[(y >> TILE_SHIFT) * tilesW + (x >> TILE_SHIFT)]![((y & TILE_MASK) << TILE_SHIFT) | (x & TILE_MASK)] & 7;
          x -= DX[d];
          y -= DY[d];
        }
        return (this.result = out.reverse());
      }
      if (this.expanded >= stop) return this.expanded >= this.maxNodes ? (this.result = null) : 'more';
      open.pop();
      this.expanded++;
      // Stored value is ((cost + 1) << 3) | dir, so val >>> 3 is already cost + 1 (= ng).
      const ng = pages[(cy >> TILE_SHIFT) * tilesW + (cx >> TILE_SHIFT)]![((cy & TILE_MASK) << TILE_SHIFT) | (cx & TILE_MASK)] >>> 3;
      const ngEncoded = ng + 1;
      for (let d = 0; d < 8; d++) {
        const nx = cx + DX[d];
        const ny = cy + DY[d];
        if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
        const pIdx = (ny >> TILE_SHIFT) * tilesW + (nx >> TILE_SHIFT);
        const cIdx = ((ny & TILE_MASK) << TILE_SHIFT) | (nx & TILE_MASK);
        let page = pages[pIdx];
        const old = page ? page[cIdx] : 0;
        if (old !== 0 && (old >>> 3) <= ngEncoded) continue;
        if (!g.isWalkable(nx, ny)) continue;
        if (!page) page = pages[pIdx] = new Int32Array(TILE_CELLS);
        page[cIdx] = (ngEncoded << 3) | d;
        const hx = nx > tx ? nx - tx : tx - nx;
        const hy = ny > ty ? ny - ty : ty - ny;
        const hd = (hx > hy ? hx : hy) - near;
        // Ties go to the cell nearer the target (h * 1.001), so straight lines are tried first.
        open.push(ng + (hd > 0 ? hd : 0) * 1.001, (ny << 16) | nx);
      }
    }
    return (this.result = null);
  }
}

/** Reusable generation-stamped scratch arrays for synchronous one-shot findPath (zero per-call allocation). */
const SCRATCH_MAX_CELLS = 4_000_000;
let scratchStamp = new Int32Array(0);
let scratchVal = new Int32Array(0);
let scratchGen = 0;
const scratchHeap = new Heap(512);

/**
 * A* in one go (see PathSearch). Returns the cells after the start ([] when already there), or null when no path is
 * found within `maxNodes` expanded cells. `used.nodes` is increased by the cells expanded.
 */
export function findPath(
  g: Walkable, sx: number, sy: number, tx: number, ty: number, near = 0, maxNodes = 40_000, used?: { nodes: number },
): Cell[] | null {
  const w = g.width;
  const h = g.height;
  const total = w * h;
  if (total > SCRATCH_MAX_CELLS) {
    const s = new PathSearch(g, sx, sy, tx, ty, near, maxNodes);
    const found = s.run() as Cell[] | null;
    if (used) used.nodes += s.nodes;
    return found;
  }
  const dx0 = sx > tx ? sx - tx : tx - sx;
  const dy0 = sy > ty ? sy - ty : ty - sy;
  if ((dx0 > dy0 ? dx0 : dy0) <= near) return [];
  if (scratchStamp.length < total) {
    scratchStamp = new Int32Array(total);
    scratchVal = new Int32Array(total);
    scratchGen = 0;
  }
  if (++scratchGen >= 0x7fffffff) {
    scratchStamp.fill(0);
    scratchGen = 1;
  }
  const gen = scratchGen;
  const stamp = scratchStamp;
  const val = scratchVal;
  const open = scratchHeap;
  open.reset();
  const start = (sy << 16) | sx;
  const sIdx = sy * w + sx;
  stamp[sIdx] = gen;
  val[sIdx] = 8; // cost=0 -> (0+1)<<3 | 0
  const h0 = (dx0 > dy0 ? dx0 : dy0) - near;
  open.push(h0 > 0 ? h0 : 0, start);
  let expanded = 0;
  while (open.size > 0) {
    const cur = open.peek();
    const cx = cur & 0xffff;
    const cy = cur >>> 16;
    const dxg = cx > tx ? cx - tx : tx - cx;
    const dyg = cy > ty ? cy - ty : ty - cy;
    if ((dxg > dyg ? dxg : dyg) <= near) {
      if (used) used.nodes += expanded;
      const out: Cell[] = [];
      for (let x = cx, y = cy; ((y << 16) | x) !== start;) {
        out.push({ x, y });
        const d = val[y * w + x] & 7;
        x -= DX[d];
        y -= DY[d];
      }
      return out.reverse();
    }
    if (expanded >= maxNodes) break;
    open.pop();
    expanded++;
    const ng = val[cy * w + cx] >>> 3;
    const ngEncoded = ng + 1;
    for (let d = 0; d < 8; d++) {
      const nx = cx + DX[d];
      const ny = cy + DY[d];
      if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
      const idx = ny * w + nx;
      if (stamp[idx] === gen && (val[idx] >>> 3) <= ngEncoded) continue;
      if (!g.isWalkable(nx, ny)) continue;
      stamp[idx] = gen;
      val[idx] = (ngEncoded << 3) | d;
      const hx = nx > tx ? nx - tx : tx - nx;
      const hy = ny > ty ? ny - ty : ty - ny;
      const hd = (hx > hy ? hx : hy) - near;
      open.push(ng + (hd > 0 ? hd : 0) * 1.001, (ny << 16) | nx);
    }
  }
  if (used) used.nodes += expanded;
  return null;
}

/** PathCache limits (see PathCache): goals and cells of the paths found while the bots play. */
export const PATH_CACHE_MAX_GOALS = 12_000;
export const PATH_CACHE_MAX_CELLS = 1_500_000;

/**
 * Long paths shared by the bots: many bots walk to the same gate, town or spot. A bot near a cell of a stored path
 * to the same goal joins it with a short search and walks the rest of it.
 *
 * Not Delphi: the cache has a size limit. Live 2026-12-11 the goals of the paths found while playing (a monster or a
 * dropped item stands on a different cell each time) grew without end: 4 000 goals and 300 000 cells per minute for
 * 8 000 bots, the server ran out of heap (3.7 GB) after 4.5 hours. Now the paths seeded at the start (`keep`: gates,
 * sector hubs, town highways; a fixed number) stay, and the other goals are held least recently used last:
 * a goal is used when a path is added to it or a bot joins it, and the oldest goals go when there are more than
 * `maxGoals` goals or `maxCells` cells.
 */
export class PathCache {
  /** Paths found while playing, in order of use (the least recently used goal first). */
  private readonly paths = new Map<string, Cell[][]>();
  /** Paths seeded at the start: never removed. */
  private readonly kept = new Map<string, Cell[][]>();
  private cells = 0;

  constructor(
    private readonly perGoal = 4,
    private readonly maxGoals = PATH_CACHE_MAX_GOALS,
    private readonly maxCells = PATH_CACHE_MAX_CELLS,
  ) {}

  private static key(map: string, x: number, y: number, near: number): string {
    return `${map}:${x}:${y}:${near}`;
  }

  /** The number of goals and cells of the paths found while playing (not the kept ones). */
  get size(): { goals: number; cells: number; kept: number } {
    return { goals: this.paths.size, cells: this.cells, kept: this.kept.size };
  }

  /** `keep` = a path seeded at the start (gate and town highways): it is never removed. */
  add(map: string, x: number, y: number, near: number, path: readonly Cell[], from: Cell, keep = false): void {
    if (path.length < 20) return;
    const k = PathCache.key(map, x, y, near);
    const stored = [from, ...path];
    if (keep) {
      const list = this.kept.get(k) ?? [];
      list.unshift(stored);
      if (list.length > this.perGoal) list.pop();
      this.kept.set(k, list);
      return;
    }
    const list = this.paths.get(k) ?? [];
    list.unshift(stored);
    this.cells += stored.length;
    if (list.length > this.perGoal) this.cells -= (list.pop() as Cell[]).length;
    this.touch(k, list);
    this.trim();
  }

  /** Marks the goal as the most recently used. */
  private touch(k: string, list: Cell[][]): void {
    this.paths.delete(k);
    this.paths.set(k, list);
  }

  /** Removes the least recently used goals until the limits hold. */
  private trim(): void {
    for (const [k, list] of this.paths) {
      if (this.paths.size <= this.maxGoals && this.cells <= this.maxCells) return;
      this.paths.delete(k);
      for (const path of list) this.cells -= path.length;
    }
  }

  /**
   * A stored path to the goal that passes within `reach` cells of (sx, sy): its cells after the nearest one. A stored
   * path that crosses a `fixed` cell (an NPC or guard that stood there later; key y * 65536 + x) is dropped: a bot
   * that joined it was blocked by the guard again and again. Not Delphi: of the stored paths within reach, `random(n)`
   * (0..n-1) picks one, so the bots do not all walk the same cells (the default 0 takes the newest, as before).
   */
  join(map: string, x: number, y: number, near: number, sx: number, sy: number, reach = 3,
    fixed: ReadonlySet<number> = new Set(), random: (n: number) => number = () => 0): { via: Cell; rest: Cell[] } | null {
    const k = PathCache.key(map, x, y, near);
    let played = this.paths.get(k);
    let kept = this.kept.get(k);
    if (!played && !kept) return null;
    if (fixed.size > 0) {
      const clean = (list: Cell[][]): Cell[][] => list.filter((path) => !path.some((c) => fixed.has(c.y * 65536 + c.x)));
      if (played) {
        const ok = clean(played);
        if (ok.length !== played.length) {
          for (const path of played) this.cells -= path.length;
          for (const path of ok) this.cells += path.length;
          played = ok;
          if (ok.length > 0) this.paths.set(k, ok);
          else this.paths.delete(k);
        }
      }
      if (kept) {
        const ok = clean(kept);
        if (ok.length !== kept.length) {
          kept = ok;
          if (ok.length > 0) this.kept.set(k, ok);
          else this.kept.delete(k);
        }
      }
    }
    const list = [...(played ?? []), ...(kept ?? [])];
    const hits: { path: Cell[]; best: number }[] = [];
    for (const path of list) {
      let best = -1;
      let bestD = reach + 1;
      for (let i = 0; i < path.length; i++) {
        const d = Math.max(Math.abs(path[i].x - sx), Math.abs(path[i].y - sy));
        if (d < bestD) {
          bestD = d;
          best = i;
          if (d === 0) break;
        }
      }
      if (best >= 0) hits.push({ path, best });
    }
    if (hits.length === 0) return null;
    if (played && played.length > 0) this.touch(k, played);
    const h = hits[hits.length > 1 ? random(hits.length) : 0];
    return { via: h.path[h.best], rest: h.path.slice(h.best + 1) };
  }
}

/** A map-to-map hop: a physical map gate, or an NPC teleport (`npcTeleport: true`). */
export interface RouteEdge extends MapGate {
  /** When true, the bot walks near the NPC at (sx, sy) and teleports via spaceMove to (dstMap, dx, dy). */
  npcTeleport?: true;
  /** Minimum player level required by the NPC script (0 = none). */
  minLevel?: number;
  /** Gold cost in the NPC script when freeTeleport is off (0 = none). */
  goldCost?: number;
}

/**
 * The walk area of a map cell (regions.ts): -1 = unknown (every gate of the map is taken as reachable). Without it a
 * GateGraph routes by map only.
 */
export type AreaAt = (map: string, x: number, y: number) => number;

/**
 * The map gates (and optional NPC teleports) by source map, built once; route() finds hops between two maps. With
 * `areaAt` a route goes by (map, area): a gate is taken only from the area it is in (regions.ts: D611 33,40).
 */
export class GateGraph {
  private readonly bySrc = new Map<string, RouteEdge[]>();
  private readonly srcArea = new Map<RouteEdge, number>();
  private readonly dstArea = new Map<RouteEdge, number>();

  constructor(gates: Iterable<RouteEdge>, private readonly areaAt?: AreaAt) {
    for (const g of gates) {
      if (g.srcMap === g.dstMap) continue;
      const list = this.bySrc.get(g.srcMap) ?? [];
      list.push(g);
      this.bySrc.set(g.srcMap, list);
    }
  }

  /** True when two cells of `map` are in different walk areas (a walk between them needs gates). */
  apart(map: string, ax: number, ay: number, bx: number, by: number): boolean {
    if (!this.areaAt) return false;
    const a = this.areaAt(map, ax, ay);
    const b = a < 0 ? -1 : this.areaAt(map, bx, by);
    return a >= 0 && b >= 0 && a !== b;
  }

  private areaOf(g: RouteEdge, dst: boolean): number {
    if (!this.areaAt) return -1;
    const cache = dst ? this.dstArea : this.srcArea;
    let a = cache.get(g);
    if (a === undefined) {
      a = dst ? this.areaAt(g.dstMap, g.dx, g.dy) : this.areaAt(g.srcMap, g.sx, g.sy);
      cache.set(g, a);
    }
    return a;
  }

  /**
   * The edges to take from map `from` to map `to` (breadth-first, fewest maps). `canUse` filters edges (the client
   * must have the destination map; a gate that failed may be left out). When multiple edges connect two maps, `here`
   * picks the nearest source on the first hop, `goalPos` breaks ties on destination landing coords when `dst === to`,
   * and `pick` varies among alternatives on later hops. With areas, `here` sets the start area and `goalPos` the
   * area to arrive in. [] = same map (and area); null = no route.
   */
  route(
    from: string,
    to: string,
    canUse: (g: RouteEdge) => boolean = () => true,
    here?: { x: number; y: number },
    pick?: (n: number) => number,
    goalPos?: { x: number; y: number },
  ): RouteEdge[] | null {
    const startArea = here && this.areaAt ? this.areaAt(from, here.x, here.y) : -1;
    const goalArea = goalPos && this.areaAt ? this.areaAt(to, goalPos.x, goalPos.y) : -1;
    const sameArea = (a: number, b: number): boolean => a < 0 || b < 0 || a === b;
    if (from === to && sameArea(startArea, goalArea)) return [];
    type Node = { map: string; area: number };
    const keyOf = (n: Node): string => `${n.map}#${n.area}`;
    const start: Node = { map: from, area: startArea };
    const via = new Map<string, { edge: RouteEdge; prev: string }>();
    const queue: Node[] = [start];
    const seen = new Set([keyOf(start)]);
    for (let qi = 0; qi < queue.length; qi++) {
      const cur = queue[qi];
      const curKey = keyOf(cur);
      // Group valid outgoing edges by destination (map, area) so multiple entrances (e.g. D011 -> D012 east/west)
      // are all used.
      const byDst = new Map<string, { node: Node; list: RouteEdge[] }>();
      for (const g of this.bySrc.get(cur.map) ?? []) {
        if (!sameArea(cur.area, this.areaOf(g, false)) || !canUse(g)) continue;
        const node = { map: g.dstMap, area: this.areaOf(g, true) };
        const k = keyOf(node);
        if (seen.has(k)) continue;
        const e = byDst.get(k);
        if (e) e.list.push(g);
        else byDst.set(k, { node, list: [g] });
      }
      for (const [k, { node, list }] of byDst) {
        const dst = node.map;
        let chosen = list[0];
        if (list.length > 1) {
          if (cur.map === from && qi === 0 && here) {
            let bestSrcD = Infinity;
            let bestDstD = Infinity;
            for (const g of list) {
              const srcD = Math.max(Math.abs(g.sx - here.x), Math.abs(g.sy - here.y));
              const dstD = dst === to && goalPos ? Math.max(Math.abs(g.dx - goalPos.x), Math.abs(g.dy - goalPos.y)) : 0;
              if (srcD < bestSrcD || (srcD === bestSrcD && dstD < bestDstD)) {
                bestSrcD = srcD;
                bestDstD = dstD;
                chosen = g;
              }
            }
          } else if (dst === to && goalPos) {
            let bestDstD = Infinity;
            for (const g of list) {
              const dstD = Math.max(Math.abs(g.dx - goalPos.x), Math.abs(g.dy - goalPos.y));
              if (dstD < bestDstD) {
                bestDstD = dstD;
                chosen = g;
              }
            }
          } else if (pick) {
            chosen = list[pick(list.length)];
          }
        }
        seen.add(k);
        via.set(k, { edge: chosen, prev: curKey });
        if (dst === to && sameArea(node.area, goalArea)) {
          const route: RouteEdge[] = [];
          const startKey = keyOf(start);
          for (let m = k; m !== startKey; m = via.get(m)!.prev) route.push(via.get(m)!.edge);
          return route.reverse();
        }
        queue.push(node);
      }
    }
    return null;
  }
}

/** GateGraph.route over `gates` (builds the graph each call; keep a GateGraph to route often). */
export function gateRoute(
  gates: Iterable<RouteEdge>, from: string, to: string, canUse: (g: RouteEdge) => boolean = () => true,
): RouteEdge[] | null {
  return new GateGraph(gates).route(from, to, canUse);
}
