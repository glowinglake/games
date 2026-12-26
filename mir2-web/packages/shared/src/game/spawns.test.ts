import { describe, expect, it } from 'vitest';
import { scriptedRng } from '../util/scriptedRng';
import {
  dropPosition, goldPiles, goldShape, parseMonGen, parseMonItems, placeMonster, rollMonItems, spawnCells, type MonGenEntry,
} from './spawns';

describe('parseMonGen (LocalDB.pas:1152-1285)', () => {
  it('reads map, centre, name, range, count, zen minutes and mission rate', () => {
    const text = ';header\r\n\r\n0      270   625   鹿       60       70       4\r\n0\t90\t240\t半兽人\t60\t50\t6\t2\r\n0 1 1 "两 字" 5 1 1\r\n0 1 1 鸡 5 1 0\r\n';
    expect(parseMonGen(text)).toEqual([
      { line: 3, map: '0', x: 270, y: 625, monName: '鹿', range: 60, count: 70, zenMs: 240000, missionRate: 0 },
      { line: 4, map: '0', x: 90, y: 240, monName: '半兽人', range: 60, count: 50, zenMs: 360000, missionRate: 2 },
      { line: 5, map: '0', x: 1, y: 1, monName: '两 字', range: 5, count: 1, zenMs: 60000, missionRate: 0 },
    ]);
  });
});

describe('parseMonItems (LocalDB.pas:1366-1409)', () => {
  it('reads N/M name [count]', () => {
    const text = ';稻草人\r\n1/4 金币 30\r\n\r\n1/20 金创药(小量)\r\n0/5 木剑\r\n';
    expect(parseMonItems(text)).toEqual([
      { selPoint: 0, maxPoint: 4, name: '金币', count: 30 },
      { selPoint: 0, maxPoint: 20, name: '金创药(小量)', count: 1 },
    ]);
  });
});

describe('rollMonItems (UsrEngn.pas:1536-1607)', () => {
  const lines = parseMonItems('1/4 金币 30\n1/20 木剑\n1/2 不存在\n');
  const std = (n: string) => (n === '木剑' ? { index: 6, duraMax: 4000 } : undefined);

  it('drops when Random(M) <= N - 1; gold = Count div 2 + Random(Count); dura = Round(DuraMax/100*(20+Random(80)))', () => {
    let mk = 100;
    // gold: Random(4)=0 (drop), Random(30)=29 -> 15 + 29 = 44; sword: Random(20)=0, Random(80)=11 -> 4000/100*31 = 1240;
    // unknown name: Random(2)=0, skipped.
    const r = rollMonItems(scriptedRng([0, 29, 0, 11, 0]), lines, std, () => mk++);
    expect(r).toEqual({ gold: 44, items: [{ makeIndex: 100, index: 6, dura: 1240, duraMax: 4000 }] });
  });

  it('drops nothing when every roll is above SelPoint', () => {
    expect(rollMonItems(scriptedRng([1, 19, 1]), lines, std, () => 1)).toEqual({ gold: 0, items: [] });
  });
});

describe('gold helpers', () => {
  it('goldShape follows M2Share.pas:3568-3578', () => {
    expect([1, 29, 30, 69, 70, 299, 300, 999, 1000].map(goldShape)).toEqual([112, 112, 113, 113, 114, 114, 115, 115, 116]);
  });

  it('goldPiles splits by 2000, at most 17 piles', () => {
    expect(goldPiles(44)).toEqual([44]);
    expect(goldPiles(4500)).toEqual([2000, 2000, 500]);
    expect(goldPiles(40000).length).toBe(17);
    // Not Delphi: more than 17 x 2000 grows the piles, so none of the gold is lost.
    expect(goldPiles(40000).reduce((a, b) => a + b, 0)).toBe(40000);
    expect(goldPiles(3_000_000).reduce((a, b) => a + b, 0)).toBe(3_000_000);
  });
});

describe('dropPosition (ObjBase.pas:1534-1584)', () => {
  it('takes the top-left cell of the 3x3 square first, then goes right and down', () => {
    const used = new Set<string>();
    const cell = (x: number, y: number) => ({ free: true, items: used.has(`${x},${y}`) ? 1 : 0 });
    const order: string[] = [];
    for (let i = 0; i < 4; i++) {
      const p = dropPosition(10, 10, 3, cell);
      order.push(`${p.x},${p.y}`);
      used.add(`${p.x},${p.y}`);
    }
    expect(order).toEqual(['9,9', '10,9', '11,9', '9,10']);
  });

  it('falls back to the free cell with the fewest items, else the centre', () => {
    const cell = (x: number, y: number) => ({ free: x === 11 && y === 11, items: x === 11 && y === 11 ? 2 : 5 });
    expect(dropPosition(10, 10, 1, cell)).toEqual({ x: 11, y: 11 });
    expect(dropPosition(10, 10, 1, () => ({ free: false, items: 0 }))).toEqual({ x: 10, y: 10 });
  });
});

describe('spawnCells (UsrEngn.pas:2006-2051)', () => {
  const e: MonGenEntry = { line: 1, map: '0', x: 100, y: 100, monName: '鹿', range: 5, count: 2, zenMs: 60000, missionRate: 10 };

  it('rolls one cell per monster in the square', () => {
    // Random(100)=50 >= 10: no cluster. Then Random(11) per axis: 0,10 and 5,5.
    expect(spawnCells(scriptedRng([50, 0, 10, 5, 5]), e, 2)).toEqual([{ x: 95, y: 105 }, { x: 100, y: 100 }]);
  });

  it('clusters around one centre when Random(100) < missionRate', () => {
    // centre (100, 100); each: c - 10 + Random(20).
    expect(spawnCells(scriptedRng([3, 5, 5, 0, 19, 10, 10]), e, 2)).toEqual([{ x: 90, y: 109 }, { x: 100, y: 100 }]);
  });
});

describe('placeMonster (UsrEngn.pas:1955-1995)', () => {
  it('shifts x by 3 on a wide map until the cell is walkable', () => {
    const p = placeMonster(scriptedRng([]), 10, 10, 700, 700, (x) => x >= 16);
    expect(p).toEqual({ x: 16, y: 10 });
  });

  it('gives up after 31 tries', () => {
    expect(placeMonster(scriptedRng(new Array(100).fill(0)), 10, 10, 40, 40, () => false)).toBeNull();
  });
});
