import { describe, expect, it } from 'vitest';
import { compareFloorId, fmtExp, heroFloorText, mapGroupOf, siegeStatusText } from './botPanel';

describe('BotPanel map grouping', () => {
  it('groups dungeon floors and regions into their expected subtabs', () => {
    expect(mapGroupOf('H001')).toBe('huanjing');
    expect(mapGroupOf('H010')).toBe('huanjing');
    expect(mapGroupOf('D021')).toBe('woma');
    expect(mapGroupOf('E001')).toBe('woma');
    expect(mapGroupOf('0157')).toBe('zuma');
    expect(mapGroupOf('D504')).toBe('zuma');
    expect(mapGroupOf('D5074')).toBe('zuma');
    expect(mapGroupOf('D715')).toBe('shimu');
    expect(mapGroupOf('D71601')).toBe('shimu');
    expect(mapGroupOf('E702')).toBe('shimu');
    expect(mapGroupOf('D601')).toBe('wugong');
    expect(mapGroupOf('E605')).toBe('wugong');
    expect(mapGroupOf('D001')).toBe('kulou');
    expect(mapGroupOf('D012')).toBe('kulou');
    expect(mapGroupOf('D421')).toBe('kuangqu');
    expect(mapGroupOf('Q004')).toBe('kuangqu');
    expect(mapGroupOf('D2001')).toBe('fengmo');
    expect(mapGroupOf('D2013')).toBe('fengmo');
    expect(mapGroupOf('D2071')).toBe('niumo');
    expect(mapGroupOf('D2079')).toBe('niumo');
    // 尸魔洞 D205x and 骨魔洞 D206x have their own subtabs (were in 牛魔).
    expect(mapGroupOf('D2051')).toBe('shimo');
    expect(mapGroupOf('D2056')).toBe('shimo');
    expect(mapGroupOf('D2061')).toBe('gumo');
    expect(mapGroupOf('D2067')).toBe('gumo');
    expect(mapGroupOf('D2070')).toBe('niumo');
    expect(mapGroupOf('D10011')).toBe('chiyue');
    expect(mapGroupOf('D10062')).toBe('chiyue');
    expect(mapGroupOf('63')).toBe('molong');
    expect(mapGroupOf('632')).toBe('molong');
    expect(mapGroupOf('0')).toBe('world');
    expect(mapGroupOf('3')).toBe('world');
    expect(mapGroupOf('5')).toBe('world');
    expect(mapGroupOf('0103')).toBe('world');
  });

  it('orders dungeon floor IDs naturally', () => {
    expect(['H010', 'H002', 'H001', 'H005'].sort(compareFloorId)).toEqual(['H001', 'H002', 'H005', 'H010']);
    expect(['D5074', 'D502', 'D501', 'D504'].sort(compareFloorId)).toEqual(['D501', 'D502', 'D504', 'D5074']);
  });
});

describe('siegeStatusText', () => {
  const base = { wave: 0, waves: 40, alive: 0, spawned: 0, killed: 0, startedBy: null };
  it('shows each state of the 怪物攻城', () => {
    expect(siegeStatusText(undefined)).toBe('怪物攻城：未开始');
    expect(siegeStatusText({ ...base, state: 'idle', msLeft: 0 })).toBe('怪物攻城：未开始');
    expect(siegeStatusText({ ...base, state: 'countdown', msLeft: 151_000, startedBy: '张三' })).toBe('怪物攻城：倒计时 2:31（张三 发动）');
    expect(siegeStatusText({ ...base, state: 'active', msLeft: 61_500, wave: 12, alive: 214, killed: 90 }))
      .toBe('怪物攻城：进行中 第 12/40 波 · 存活 214 · 击杀 90 · 剩余 1:02');
    expect(siegeStatusText({ ...base, state: 'cleanup', msLeft: 9_000, alive: 3 })).toBe('怪物攻城：收尾中 · 存活 3 · 0:09 后退去');
  });
});

describe('fmtExp', () => {
  it('writes the hero floor of the 刷怪 tab', () => {
    const floor = { name: '屠夫', map: 'D001', title: '蜈蚣洞一层', dungeon: true, alive: 12, wanted: 40 };
    expect(heroFloorText(floor)).toBe('屠夫 在 蜈蚣洞一层 (D001)　地下城层　本层怪物 12 / 40');
    expect(heroFloorText({ ...floor, map: '0', title: '比奇省', dungeon: false })).toBe('屠夫 在 比奇省 (0)　不是地下城层');
    expect(heroFloorText(null)).toContain('没有找到你的角色');
    expect(heroFloorText(undefined)).toContain('没有找到你的角色');
  });

  it('writes EXP in short Chinese units', () => {
    expect(fmtExp(0)).toBe('0');
    expect(fmtExp(9800)).toBe('9800');
    expect(fmtExp(123_456)).toBe('12.3万');
    expect(fmtExp(456_000_000)).toBe('4.56亿');
  });
});
