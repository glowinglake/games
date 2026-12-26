import { describe, expect, it } from 'vitest';
import { bossAreas } from './bosses';
import type { MonGenEntry } from './spawns';

const gen = (map: string, x: number, y: number, monName: string, range: number, count: number): MonGenEntry =>
  ({ line: 0, map, x, y, monName, range, count, zenMs: 3_600_000, missionRate: 0 });

describe('bossAreas', () => {
  it('keeps the named bosses of one map and merges lines on the same centre', () => {
    const all = [
      gen('D717', 50, 60, '白野猪', 5, 1), gen('D717', 50, 60, '白野猪', 8, 2), gen('D717', 20, 20, '白野猪0', 30, 28),
      gen('D717', 90, 30, '邪恶毒蛇', 3, 1), gen('D715', 10, 10, '白野猪', 5, 1),
    ];
    expect(bossAreas(all, 'D717')).toEqual([
      { x: 50, y: 60, range: 8, name: '白野猪', count: 3 },
      { x: 90, y: 30, range: 3, name: '邪恶毒蛇', count: 1 },
    ]);
    expect(bossAreas(all, '0')).toEqual([]);
  });
});
