import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { Envir } from './envir';

const grid = walkGridFromMap(parseMap(buildMapBytes(10, 10, { '3,3': { bkImg: 0x8000 } })));

describe('Envir', () => {
  it('canWalk checks the map flag and, unless ignoreObjects, the objects (Envir.pas:392-430)', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    expect([e.name, e.width, e.height]).toEqual(['t', 10, 10]);
    expect(e.canWalk(3, 3)).toBe(false);
    expect(e.canWalk(2, 2)).toBe(true);
    expect(e.canWalk(-1, 2)).toBe(false);
    const o = { x: 2, y: 2 };
    e.add(o);
    expect(e.canWalk(2, 2)).toBe(false);
    expect(e.canWalk(2, 2, true)).toBe(true);
    e.remove(o);
    expect(e.canWalk(2, 2)).toBe(true);
  });

  it('moveTo moves only onto a free, walkable cell', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    const a = { x: 2, y: 2 };
    const b = { x: 2, y: 4 };
    e.add(a);
    e.add(b);
    expect(e.moveTo(a, 3, 3)).toBe(false);
    expect(e.moveTo(a, 2, 4)).toBe(false);
    expect(e.moveTo(a, 2, 3)).toBe(true);
    expect([a.x, a.y]).toEqual([2, 3]);
  });

  it('lists objects inside a square range', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    const a = { x: 2, y: 3 };
    e.add(a);
    expect(e.objectsInRange(0, 0, 2)).toEqual([]);
    expect(e.objectsInRange(1, 1, 2)).toEqual([a]);
  });
});

describe('Envir cells, corpses and items (M2)', () => {
  const item = (name: string, count = 0) => ({
    id: 1, name, looks: 0, count, item: null, x: 0, y: 0, owner: null, dropper: null, dropTick: 0, addTime: 0,
  });

  it('a dead object does not block its cell; relocate keeps the cell index right', () => {
    const e = new Envir<{ x: number; y: number; death?: boolean }>('t', grid);
    const corpse = { x: 4, y: 4, death: false };
    e.add(corpse);
    expect(e.canWalk(4, 4)).toBe(false);
    corpse.death = true;
    expect(e.canWalk(4, 4)).toBe(true);
    e.relocate(corpse, 5, 5);
    expect([e.objectsAt(4, 4).length, e.objectsAt(5, 5).length]).toEqual([0, 1]);
    e.remove(corpse);
    expect(e.objectsAt(5, 5).length).toBe(0);
  });

  it('merges gold up to 2000 and refuses a sixth object (Envir.pas:181-263)', () => {
    const e = new Envir<{ x: number; y: number }>('t', grid);
    const g1 = item('金币', 1500);
    expect(e.addItem(g1, 1, 1, 10)).toBe(g1);
    const merged = e.addItem(item('金币', 400), 1, 1, 20);
    expect(merged).toBe(g1);
    expect([g1.count, g1.looks, g1.addTime]).toEqual([1900, 116, 20]);
    expect(e.addItem(item('金币', 200), 1, 1, 30)).not.toBe(g1);
    for (let i = 0; i < 3; i++) expect(e.addItem(item('木剑'), 1, 1, 40)).not.toBeNull();
    expect(e.addItem(item('木剑'), 1, 1, 50)).toBeNull();
    expect(e.addItem(item('木剑'), 3, 3, 50)).toBeNull();
    expect(e.itemAt(1, 1)).toBe(g1);
    expect(e.itemsInRange(0, 0, 1)).toHaveLength(5);
    expect(e.removeItem(g1)).toBe(true);
    expect(e.removeItem(g1)).toBe(false);
  });

  it('dropCell reports free cells and item counts (GetItemEx bo2C)', () => {
    const e = new Envir<{ x: number; y: number; death?: boolean }>('t', grid);
    e.add({ x: 2, y: 2 });
    e.add({ x: 6, y: 6, death: true });
    e.addItem(item('木剑'), 6, 6, 0);
    expect(e.dropCell(2, 2)).toEqual({ free: false, items: 0 });
    expect(e.dropCell(6, 6)).toEqual({ free: true, items: 1 });
    expect(e.dropCell(3, 3)).toEqual({ free: false, items: 0 });
  });
  it('objectsInRange keeps the add order across chunks, after moves, and after a map change', () => {
    const big = walkGridFromMap(parseMap(buildMapBytes(60, 60)));
    const e1 = new Envir<{ x: number; y: number }>('e1', big);
    const e2 = new Envir<{ x: number; y: number }>('e2', big);
    const a = { x: 5, y: 5 };
    const b = { x: 40, y: 40 };
    const c = { x: 20, y: 5 };
    e1.add(a);
    e1.add(b);
    e1.add(c);
    expect(e1.objectsInRange(25, 25, 30)).toEqual([a, b, c]);
    e1.relocate(b, 6, 6);
    expect(e1.objectsInRange(25, 25, 30)).toEqual([a, b, c]);
    e1.remove(b);
    e2.add(b);
    e2.remove(b);
    e1.add(b);
    expect(e1.objectsInRange(25, 25, 30)).toEqual([a, c, b]);
  });
});
