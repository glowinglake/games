import { describe, expect, it } from 'vitest';
import { pack, type PackRect, type PackResult } from './packer';

function expectValid(rects: PackRect[], res: PackResult, pageSize: number): void {
  const byId = new Map(rects.map((r) => [r.id, r]));
  expect(res.placements.map((p) => p.id)).toEqual(rects.map((r) => r.id).sort((a, b) => a - b));
  for (const p of res.placements) {
    const r = byId.get(p.id)!;
    const page = res.pages[p.page];
    expect(p.x + r.w).toBeLessThanOrEqual(page.width);
    expect(p.y + r.h).toBeLessThanOrEqual(page.height);
    expect(page.width).toBeLessThanOrEqual(Math.max(pageSize, r.w));
    expect(page.height).toBeLessThanOrEqual(Math.max(pageSize, r.h));
  }
  const ps = res.placements;
  for (let i = 0; i < ps.length; i++) {
    for (let j = i + 1; j < ps.length; j++) {
      if (ps[i].page !== ps[j].page) continue;
      const a = { ...ps[i], ...byId.get(ps[i].id)! };
      const b = { ...ps[j], ...byId.get(ps[j].id)! };
      const apart = a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y;
      expect(apart, `rects ${a.id} and ${b.id} overlap`).toBe(true);
    }
  }
}

describe('pack', () => {
  it('returns no pages for no rects', () => {
    expect(pack([])).toEqual({ pages: [], placements: [] });
  });

  it('places rects left to right with 1 px padding', () => {
    const res = pack([{ id: 0, w: 10, h: 10 }, { id: 1, w: 10, h: 10 }]);
    expect(res.placements).toEqual([{ id: 0, page: 0, x: 0, y: 0 }, { id: 1, page: 0, x: 11, y: 0 }]);
    expect(res.pages).toEqual([{ width: 21, height: 10 }]);
  });

  it('opens a new shelf, then a new page, when space runs out', () => {
    const rects = [0, 1, 2, 3, 4].map((id) => ({ id, w: 1000, h: 1000 }));
    const res = pack(rects, 2048);
    expect(res.placements.map((p) => [p.page, p.x, p.y])).toEqual([
      [0, 0, 0], [0, 1001, 0], [0, 0, 1001], [0, 1001, 1001], [1, 0, 0],
    ]);
    expect(res.pages).toEqual([{ width: 2001, height: 2001 }, { width: 1000, height: 1000 }]);
  });

  it('gives an oversize rect its own page of exact size', () => {
    const res = pack([{ id: 0, w: 3000, h: 10 }, { id: 1, w: 10, h: 10 }], 2048);
    expect(res.placements).toEqual([{ id: 0, page: 0, x: 0, y: 0 }, { id: 1, page: 1, x: 0, y: 0 }]);
    expect(res.pages[0]).toEqual({ width: 3000, height: 10 });
  });

  it('packs many random rects without overlap', () => {
    let seed = 1;
    const rnd = (n: number): number => {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      return seed % n;
    };
    const rects = Array.from({ length: 500 }, (_, id) => ({ id, w: 1 + rnd(200), h: 1 + rnd(150) }));
    const res = pack(rects, 512);
    expect(res.pages.length).toBeGreaterThan(1);
    expectValid(rects, res, 512);
  });
});
