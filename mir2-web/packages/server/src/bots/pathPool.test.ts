// The A* worker pool: same paths as the main-thread search, dropped jobs, full queues.
import { afterAll, describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { PathSearch, type Walkable } from './path';
import { buildBase, GridWalkable, stamp } from './pathGrid';
import { MAX_JOBS_PER_WORKER, PathPool } from './pathPool';

const W = 120;
const H = 90;
const rng = createRng(7);
const wall = new Set<number>();
for (let i = 0; i < 2500; i++) wall.add(rng.random(H) * 65536 + rng.random(W));
for (let y = 10; y < 80; y++) wall.add(y * 65536 + 60); // a long wall with a gap at the top
const src = { width: W, height: H, isGridWalkable: (x: number, y: number) => !wall.has(y * 65536 + x) };
const gate = 45 * 65536 + 30;
const fixed = [20 * 65536 + 20, 21 * 65536 + 20];
const door = 50 * 65536 + 61;
const plain: Walkable & { allowed: number } = {
  width: W, height: H, allowed: -1,
  isWalkable(x, y) {
    const k = y * 65536 + x;
    if (x < 0 || y < 0 || x >= W || y >= H || wall.has(k) || k === door) return false;
    return (k !== gate || k === this.allowed) && !fixed.includes(k);
  },
};
const pool = new PathPool(2);
afterAll(() => pool.close());

describe('pathGrid', () => {
  it('answers like the main-thread walk test (walls, a gate that one job may enter, fixed cells, a closed door)', () => {
    const sab = stamp(buildBase(src), W, [gate], fixed, [door]);
    for (const allowed of [-1, gate]) {
      const g = new GridWalkable(sab, W, H, allowed);
      plain.allowed = allowed;
      for (let y = -1; y <= H; y++) for (let x = -1; x <= W; x++) expect(g.isWalkable(x, y)).toBe(plain.isWalkable(x, y));
    }
  });
});

describe('PathPool', () => {
  it('returns the same paths as PathSearch on the main thread', async () => {
    const sab = stamp(buildBase(src), W, [gate], fixed, [door]);
    const gridId = pool.addGrid(sab, W, H);
    plain.allowed = -1;
    const jobs: { id: number; want: ReturnType<PathSearch['run']> }[] = [];
    for (let i = 0; i < 2 * MAX_JOBS_PER_WORKER; i++) {
      const [sx, sy, tx, ty] = [rng.random(W), rng.random(H), rng.random(W), rng.random(H)];
      const want = new PathSearch(plain, sx, sy, tx, ty, 1, 50_000).run();
      const id = pool.submit(gridId, sx, sy, tx, ty, 1, -1, 50_000);
      expect(id).not.toBeNull();
      jobs.push({ id: id!, want });
    }
    expect(pool.submit(gridId, 1, 1, 2, 2, 0, -1, 100)).toBeNull(); // both workers are full
    await pool.idle();
    for (const j of jobs) expect(pool.poll(j.id)?.path).toEqual(j.want);
  });

  it('throws away the result of a cancelled job', async () => {
    const gridId = pool.addGrid(stamp(buildBase(src), W, [], [], []), W, H);
    const id = pool.submit(gridId, 0, 0, W - 1, H - 1, 0, -1, 50_000)!;
    pool.cancel(id);
    await pool.idle();
    expect(pool.poll(id)).toBeUndefined();
  });
});
