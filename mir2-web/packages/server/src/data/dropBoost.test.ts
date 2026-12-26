import { describe, expect, it } from 'vitest';
import type { StdItem } from '@mir2/shared/game/items';
import { parseMonItems } from '@mir2/shared/game/spawns';
import { stdRow } from '../testing/monsterDefs';
import { boostMonItems, GEAR_DROP, GOLD_X, rareKind } from './dropBoost';

const lines = parseMonItems('1/4 金币 30\n1/20 金创药(小量)\n1/2000 布鞋\n1/1 肉\n');

describe('drop boost of low and mid monsters', () => {
  it('a low monster: items x2, potions x3, gold x2 (an always line stays always)', () => {
    expect(boostMonItems(lines, 10).map((l) => `${l.selPoint + 1}/${l.maxPoint} ${l.name} ${l.count}`)).toEqual([
      `1/2 金币 ${30 * 2 * GOLD_X}`, '1/7 金创药(小量) 1', '1/1000 布鞋 1', '1/1 肉 1',
    ]);
  });

  it('a mid monster without potions gets 中量 potion lines; a high monster keeps its non-gear lines', () => {
    const mid = boostMonItems(parseMonItems('1/3 金币 200\n'), 30);
    expect(mid.map((l) => l.name)).toEqual(['金币', '金创药(中量)', '魔法药(中量)']);
    expect(mid[0]).toMatchObject({ maxPoint: 2, count: 200 * 1.5 * GOLD_X });
    // A high monster keeps its lines (no gear here), only the gold count is x GOLD_X (3).
    expect(GOLD_X).toBe(3);
    expect(boostMonItems(lines, 41)).toEqual(lines.map((l) => (l.name === '金币' ? { ...l, count: 30 * GOLD_X } : l)));
  });
});

describe('gear drop boost (user decision 2026-12-03)', () => {
  const item = (name: string, stdMode: number, needLevel: number, need = 0) => ({ name, stdMode, need, needLevel }) as StdItem;
  const std = new Map([
    item('屠龙', 5, 40), item('龙牙', 5, 36), item('力量戒指', 22, 46, 1), item('战神盔甲(男)', 10, 33), item('祝福油', 31, 0),
  ].map((i) => [i.name, i]));
  const find = (n: string) => std.get(n);
  const gear = parseMonItems('1/600 屠龙\n1/240 龙牙\n1/200 力量戒指\n1/30 战神盔甲(男)\n1/50 祝福油\n1/40 强效太阳水\n');
  const odds = (ls: ReturnType<typeof boostMonItems>) => ls.map((l) => l.maxPoint);

  it('a high monster: gear x4, top weapons (level 40+) x2.5, other lines kept', () => {
    expect(GEAR_DROP).toEqual({ high: 4, top: 2.5 });
    expect(odds(boostMonItems(gear, 50, find))).toEqual([240, 60, 50, 8, 50, 40]);
  });

  it('a boss of any level gets the gear boost; a low boss keeps its band boost for the rest', () => {
    expect(odds(boostMonItems(gear, 50, find, true))).toEqual([240, 60, 50, 8, 50, 40]);
    // Level 10 boss: gear x4 (more than the low x2), the top weapon x2.5, 祝福油 x2 and the potion x3 (low band).
    expect(odds(boostMonItems(gear, 10, find, true))).toEqual([240, 60, 50, 8, 25, 13]);
    // Not a boss, low level: no gear boost beyond the low band x2.
    expect(odds(boostMonItems(gear, 10, find)).slice(0, 4)).toEqual([300, 120, 100, 15]);
  });
});

describe('rareKind (bot panel 稀有, user decision 2026-12-05)', () => {
  const it6 = (f: Parameters<typeof stdRow>[0]) => rareKind(stdRow(f));
  it('sorts weapons, level 40+ gear and costly jewelry into their groups; the rest is not rare', () => {
    expect(it6({ index: 1, name: '屠龙', stdMode: 5, need: 0, needLevel: 40, price: 50_000 })).toBe('top');
    expect(it6({ index: 2, name: '裁决之杖', stdMode: 6, need: 0, needLevel: 30, price: 30_000 })).toBe('weapon');
    expect(it6({ index: 3, name: '炼狱', stdMode: 6, need: 0, needLevel: 26, price: 19_999 })).toBeNull();
    expect(it6({ index: 4, name: '鬼面铠甲(男)', stdMode: 10, need: 0, needLevel: 40, price: 30_000 })).toBe('gear40');
    expect(it6({ index: 5, name: '镇魂项链', stdMode: 19, need: 0, needLevel: 42, price: 30_000 })).toBe('gear40');
    expect(it6({ index: 6, name: '圣战戒指', stdMode: 22, need: 0, needLevel: 35, price: 40_000 })).toBe('jewelry');
    // Armor below level 40 is not rare by price alone; a DC need (need 1) is not a level need.
    expect(it6({ index: 7, name: '战神盔甲(男)', stdMode: 10, need: 0, needLevel: 34, price: 40_000 })).toBeNull();
    expect(it6({ index: 8, name: '某戒指', stdMode: 22, need: 1, needLevel: 45, price: 100 })).toBeNull();
    expect(it6({ index: 9, name: '金条', stdMode: 31, need: 0, needLevel: 0, price: 1_000_000 })).toBeNull();
    expect(rareKind(undefined)).toBeNull();
  });
});
