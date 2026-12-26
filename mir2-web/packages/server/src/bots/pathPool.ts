// Not Delphi: a pool of worker threads for the bots' far A* searches (the main thread ran them: 17% of the CPU with
// 20 000 bots). A job runs PathSearch in a worker over a shared map grid (pathGrid.ts); the bot gets 'wait' until the
// result is back. Workers are unref()'d: they never keep the process alive.
import { Worker } from 'node:worker_threads';
import type { Cell } from './path';
import type { DoneMsg, GridMsg, JobMsg } from './pathWorker';

/** At most this many jobs wait in one worker; more get 'full' and the bot asks again later. */
export const MAX_JOBS_PER_WORKER = 4;

export interface PathResult {
  path: Cell[] | null;
  nodes: number;
}

export class PathPool {
  private readonly workers: { w: Worker; load: number }[] = [];
  private readonly results = new Map<number, PathResult>();
  private readonly pending = new Map<number, { worker: number; cancelled: boolean }>();
  private nextJob = 1;
  private nextGrid = 1;
  private closed = false;
  private waiters: (() => void)[] = [];

  constructor(count: number) {
    const url = new URL('./pathWorkerBoot.mjs', import.meta.url);
    for (let i = 0; i < count; i++) {
      const w = new Worker(url, { execArgv: [] });
      w.unref();
      w.on('message', (m: DoneMsg) => this.done(i, m));
      w.on('error', () => this.failWorker(i));
      this.workers.push({ w, load: 0 });
    }
  }

  get size(): number {
    return this.workers.length;
  }

  /** Jobs sent and not answered yet. */
  get inFlight(): number {
    return this.pending.size;
  }

  /** Shares a map grid with every worker; returns its id for jobs. */
  addGrid(sab: SharedArrayBuffer, width: number, height: number): number {
    const gridId = this.nextGrid++;
    const msg: GridMsg = { type: 'grid', gridId, sab, width, height };
    for (const { w } of this.workers) w.postMessage(msg);
    return gridId;
  }

  /** Forgets a grid (jobs sent before still run: each worker handles its messages in order). */
  dropGrid(gridId: number): void {
    for (const { w } of this.workers) w.postMessage({ type: 'drop', gridId });
  }

  /** Sends a far search; null when every worker already has MAX_JOBS_PER_WORKER jobs. */
  submit(gridId: number, sx: number, sy: number, tx: number, ty: number, near: number, allowed: number, maxNodes: number): number | null {
    if (this.closed || this.workers.length === 0) return null;
    let best = -1;
    for (let i = 0; i < this.workers.length; i++) {
      const load = this.workers[i].load;
      if (load < MAX_JOBS_PER_WORKER && (best < 0 || load < this.workers[best].load)) best = i;
    }
    if (best < 0) return null;
    const id = this.nextJob++;
    const job: JobMsg = { type: 'job', id, gridId, sx, sy, tx, ty, near, allowed, maxNodes };
    this.workers[best].load++;
    this.pending.set(id, { worker: best, cancelled: false });
    this.workers[best].w.postMessage(job);
    return id;
  }

  /** The result of a job (removed when read), or undefined while it runs. */
  poll(id: number): PathResult | undefined {
    const r = this.results.get(id);
    if (r) this.results.delete(id);
    return r;
  }

  /** Drops a job: its result is thrown away when it comes. */
  cancel(id: number): void {
    const p = this.pending.get(id);
    if (p) p.cancelled = true;
    this.results.delete(id);
  }

  /** Resolves when no job is in flight (tests). */
  idle(): Promise<void> {
    if (this.pending.size === 0) return Promise.resolve();
    return new Promise((resolve) => this.waiters.push(resolve));
  }

  async close(): Promise<void> {
    this.closed = true;
    await Promise.all(this.workers.map(({ w }) => w.terminate()));
    this.workers.length = 0;
    this.pending.clear();
    this.results.clear();
  }

  private done(worker: number, m: DoneMsg): void {
    const p = this.pending.get(m.id);
    if (this.workers[worker]) this.workers[worker].load = Math.max(0, this.workers[worker].load - 1);
    if (!p) return;
    this.pending.delete(m.id);
    if (!p.cancelled) {
      let path: Cell[] | null = null;
      if (m.path) {
        path = new Array<Cell>(m.path.length >> 1);
        for (let i = 0; i < path.length; i++) path[i] = { x: m.path[i * 2], y: m.path[i * 2 + 1] };
      }
      this.results.set(m.id, { path, nodes: m.nodes });
    }
    if (this.pending.size === 0) for (const r of this.waiters.splice(0)) r();
  }

  /** A worker that crashed: its jobs end as "no path", so no bot waits forever. */
  private failWorker(worker: number): void {
    for (const [id, p] of this.pending) {
      if (p.worker !== worker) continue;
      this.pending.delete(id);
      if (!p.cancelled) this.results.set(id, { path: null, nodes: 0 });
    }
    if (this.workers[worker]) this.workers[worker].load = MAX_JOBS_PER_WORKER; // no new jobs for it
    if (this.pending.size === 0) for (const r of this.waiters.splice(0)) r();
  }
}
