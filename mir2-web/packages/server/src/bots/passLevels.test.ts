import { describe, expect, it } from 'vitest';
import { HEN } from '../testing/monsterDefs';
import { passLevels, type HuntSpot } from './zones';

const spot = (map: string, level: number, count = 20): HuntSpot =>
  ({ map, x: 10, y: 10, range: 10, count, monster: { ...HEN, level } });

describe('passLevels', () => {
  const edges = [
    { srcMap: '4', dstMap: 'D2001' },
    { srcMap: 'D2001', dstMap: 'D2002' },
    { srcMap: 'D2002', dstMap: 'D2003' },
    { srcMap: '4', dstMap: 'D401' },
  ];

  it('counts the hardest floor crossed on the way, not the floor itself', () => {
    const pass = passLevels(edges, [spot('D2001', 60), spot('D2003', 30), spot('D401', 20)], ['4']);
    expect(pass.get('D2001')).toBe(0);
    expect(pass.get('D2002')).toBe(60);
    expect(pass.get('D2003')).toBe(60);
    expect(pass.get('D401')).toBe(0);
  });

  it('ignores bosses (few monsters), open world maps and takes the easiest route', () => {
    const more = [...edges, { srcMap: 'D401', dstMap: 'D2002' }];
    const pass = passLevels(more, [spot('D2001', 60), spot('D401', 20), spot('D401', 90, 1), spot('4', 80)], ['4']);
    expect(pass.get('D2002')).toBe(20);
  });
});
