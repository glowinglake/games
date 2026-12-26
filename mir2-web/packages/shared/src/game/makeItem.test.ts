import { describe, expect, it } from 'vitest';
import { parseMakeItems } from './makeItem';

describe('parseMakeItems (LocalDB.pas LoadMakeItem)', () => {
  it('reads recipes with space or tab separators, a default count of 1, and skips comments', () => {
    const m = parseMakeItems(';\n[灰色药粉(少量)]\n食人树叶    4\n毒蜘蛛牙齿\t2\n食人树的果实\n\n[魔血戒指]\n虹魔戒指\t1\n;金条 9\n');
    expect([...m.keys()]).toEqual(['灰色药粉(少量)', '魔血戒指']);
    expect(m.get('灰色药粉(少量)')).toEqual([
      { name: '食人树叶', count: 4 }, { name: '毒蜘蛛牙齿', count: 2 }, { name: '食人树的果实', count: 1 },
    ]);
    expect(m.get('魔血戒指')).toEqual([{ name: '虹魔戒指', count: 1 }]);
  });
});
