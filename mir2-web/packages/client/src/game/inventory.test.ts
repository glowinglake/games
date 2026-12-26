import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_ARMRINGR, U_DRESS, U_RINGL, U_RINGR, U_WEAPON } from '@mir2/shared/game/items';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { Inventory, MOVING_GOLD, slotFits } from './inventory';

const zero = { lo: 0, hi: 0 };
function item(makeIndex: number, name: string, stdMode: number, looks = 1): ClientItem {
  return {
    makeIndex, index: 1, name, stdMode, shape: 1, weight: 1, aniCount: 0, source: 0, reserved: 0, looks, dura: 1000,
    duraMax: 1000, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0,
  };
}

const CANDLE = item(1, '蜡烛', 30, 130);
const POTION = item(2, '金创药(小量)', 0, 398);
const SWORD = item(3, '木剑', 5, 30);
const CLOTH = item(4, '布衣(男)', 10, 60);
const names = (inv: Inventory): (string | null)[] => inv.bag.map((b) => b?.name ?? null);

describe('AddItemBag / ArrangeItemBag (ClFunc.pas:152-245)', () => {
  it('puts StdMode <= 3 on the first free belt slot, others from slot 6; duplicates are ignored', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION, SWORD, CLOTH], null);
    expect(names(inv).slice(0, 9)).toEqual(['金创药(小量)', null, null, null, null, null, '蜡烛', '木剑', '布衣(男)']);
    expect(inv.addItemBag(POTION)).toBe(false);
    expect(inv.items()).toHaveLength(4);
  });

  it('restores a saved layout only when it holds exactly the same items', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION], null);
    const layout = inv.layout();
    layout[6] = 0;
    layout[20] = CANDLE.makeIndex;
    const again = new Inventory();
    again.setBag([CANDLE, POTION], layout);
    expect([again.bag[20]?.name, again.bag[0]?.name, again.bag[6]]).toEqual(['蜡烛', '金创药(小量)', null]);
    const other = new Inventory();
    other.setBag([CANDLE, POTION, SWORD], layout);
    expect(other.bag[20]).toBeNull();
  });
});

describe('bag and belt clicks (FState.pas:4042-4074, 4745-4788)', () => {
  it('picks an item up and puts it down on an empty cell or swaps it', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, SWORD], null);
    inv.clickBag(6);
    expect([inv.moving?.item.name, inv.bag[6]]).toEqual(['蜡烛', null]);
    inv.clickBag(7);
    expect([inv.bag[7]?.name, inv.moving?.item.name]).toEqual(['蜡烛', '木剑']);
    inv.clickBag(10);
    expect([inv.bag[10]?.name, inv.moving]).toEqual(['木剑', null]);
  });

  it('the belt takes only StdMode <= 3', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION], null);
    inv.clickBag(6);
    inv.clickBag(3);
    expect([inv.bag[3], inv.moving?.item.name]).toEqual([null, '蜡烛']);
    inv.cancelMoving();
    inv.clickBag(0);
    inv.clickBag(4);
    expect([inv.bag[4]?.name, inv.bag[0], inv.bag[6]?.name]).toEqual(['金创药(小量)', null, '蜡烛']);
  });

  it('right click cancels: a bag item goes back to its slot', () => {
    const inv = new Inventory();
    inv.setBag([SWORD], null);
    inv.clickBag(6);
    inv.cancelMoving();
    expect([inv.bag[6]?.name, inv.moving]).toEqual(['木剑', null]);
  });
});

describe('delItem (ClMain.pas:5901-5919 ClientGetDelItems)', () => {
  it('removes the bag item, bumps the version, clears a matching worn slot and the cursor item', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION], null);
    inv.setUse([{ slot: U_WEAPON, item: SWORD }]);
    inv.clickBag(6);
    const v = inv.version;
    inv.delItem('蜡烛', 1);
    expect([inv.moving, names(inv).includes('蜡烛'), inv.version > v]).toEqual([null, false, true]);
    inv.delItem('木剑', 3);
    expect(inv.use[U_WEAPON]).toBeNull();
    inv.delItem('金创药(小量)', 99);
    expect(inv.items().map((b) => b.name)).toEqual(['金创药(小量)']);
  });
});

describe('worn slots (FState.pas:3332-3490) and the answers (ClMain.pas:5038-5067)', () => {
  it('a bag item clicked onto its slot waits for SM_TAKEON_OK; SM_TAKEON_FAIL puts it back', () => {
    const inv = new Inventory();
    inv.setBag([SWORD, CLOTH], null);
    inv.clickBag(6);
    expect(inv.clickUse(U_DRESS)).toBeNull();
    expect(inv.clickUse(U_WEAPON)).toEqual({ where: U_WEAPON, makeIndex: 3, name: '木剑' });
    expect([inv.moving, inv.waiting?.index]).toEqual([null, U_WEAPON]);
    inv.takeOnOk();
    expect([inv.use[U_WEAPON]?.name, inv.waiting]).toEqual(['木剑', null]);
    inv.clickBag(7);
    inv.clickUse(U_DRESS);
    inv.takeOnFail();
    expect([inv.use[U_DRESS], inv.bag[6]?.name]).toEqual([null, '布衣(男)']);
  });

  it('a second take-off while one is pending does nothing', () => {
    const inv = new Inventory();
    inv.setUse([{ slot: U_WEAPON, item: SWORD }, { slot: U_DRESS, item: CLOTH }]);
    inv.clickUse(U_WEAPON);
    expect(inv.clickBag(12)).toEqual({ where: U_WEAPON, makeIndex: 3, name: '木剑' });
    inv.clickUse(U_DRESS);
    expect(inv.clickBag(13)).toBeNull();
    expect([inv.waiting?.index, inv.moving?.index]).toEqual([-(U_WEAPON + 1), -(U_DRESS + 1)]);
  });

  it('a worn item picked up and clicked on a bag cell asks for take-off; SM_ADDITEM brings it back', () => {
    const inv = new Inventory();
    inv.setUse([{ slot: U_WEAPON, item: SWORD }]);
    inv.clickUse(U_WEAPON);
    expect([inv.moving?.index, inv.use[U_WEAPON]]).toEqual([-(U_WEAPON + 1), null]);
    expect(inv.clickBag(2)).toBeNull();
    expect(inv.clickBag(12)).toEqual({ where: U_WEAPON, makeIndex: 3, name: '木剑' });
    inv.addItemBag(SWORD);
    inv.takeOffOk();
    expect([inv.bag[6]?.name, inv.waiting]).toEqual(['木剑', null]);
    inv.clickBag(6);
    inv.clickUse(U_WEAPON);
    inv.takeOnOk();
    inv.clickUse(U_WEAPON);
    inv.clickBag(20);
    inv.takeOffFail();
    expect(inv.use[U_WEAPON]?.name).toBe('木剑');
  });

  it('rings and bracelets fit left or right; an amulet only left; the dress must fit the sex', () => {
    expect([slotFits(22, U_RINGL, 0), slotFits(22, U_RINGR, 0), slotFits(26, U_ARMRINGL, 0), slotFits(26, U_ARMRINGR, 0)])
      .toEqual([true, true, true, true]);
    expect([slotFits(25, U_ARMRINGL, 0), slotFits(25, U_ARMRINGR, 0), slotFits(11, U_DRESS, 0), slotFits(11, U_DRESS, 1)])
      .toEqual([true, false, false, true]);
  });

  it('a double click wears equipment in its default slot (deviation) and eats potions', () => {
    const inv = new Inventory();
    inv.setBag([POTION, SWORD], null);
    expect(inv.dblClickBag(6, 0)).toEqual({ takeOn: { where: U_WEAPON, makeIndex: 3, name: '木剑' } });
    expect(inv.dblClickBag(0, 0)).toEqual({ eat: { where: 0, makeIndex: 2, name: '金创药(小量)' } });
    expect([inv.bag[0], inv.eating?.name]).toEqual([null, '金创药(小量)']);
  });
});

describe('eat and drop (ClMain.pas:2507-2560, FState.pas:1931-1942)', () => {
  it('one eat at a time; SM_EAT_FAIL returns the item; a stale eat clears after 5 s', () => {
    const inv = new Inventory();
    inv.setBag([POTION, item(5, '魔法药(小量)', 0)], null);
    expect(inv.eat(0, 1000)?.makeIndex).toBe(2);
    expect(inv.eat(1, 1100)).toBeNull();
    inv.eatFail();
    expect(inv.bag[0]?.name).toBe('金创药(小量)');
    inv.eat(1, 2000);
    expect(inv.eat(0, 7001)?.makeIndex).toBe(2);
    inv.eatOk();
    expect(inv.eating).toBeNull();
    expect(inv.eat(6, 9000)).toBeNull();
  });

  it('a 传送石 stays in its slot: eat sends the request, eatOk and eatFail leave one copy', () => {
    const inv = new Inventory();
    const stone = { ...item(7, '随机传送石', 2), shape: 2 };
    inv.setBag([stone, POTION], null);
    expect(inv.eat(0, 1000)?.makeIndex).toBe(7);
    expect(inv.bag[0]?.makeIndex).toBe(7);
    inv.eatOk();
    expect(inv.eat(0, 1100)?.makeIndex).toBe(7);
    inv.eatFail();
    expect(inv.bag.filter((b) => b?.makeIndex === 7)).toHaveLength(1);
    expect(inv.bag[0]?.makeIndex).toBe(7);
  });

  it('drops the bag item on the cursor and keeps it until the answer; FAIL returns it', () => {
    const inv = new Inventory();
    inv.setBag([SWORD, CANDLE], null);
    inv.clickBag(6);
    expect(inv.dropMoving()).toEqual({ where: 0, makeIndex: 3, name: '木剑' });
    inv.clickBag(7);
    inv.dropMoving();
    inv.dropOk('木剑', 3);
    inv.dropFail('蜡烛', 1);
    expect([inv.dropped, names(inv).filter((n) => n)]).toEqual([[], ['蜡烛']]);
  });

  it('gold on the cursor (FState.pas:4853-4870)', () => {
    const inv = new Inventory();
    inv.clickGold(0);
    expect(inv.moving).toBeNull();
    inv.clickGold(50);
    expect([inv.moving?.index, inv.moving?.item.looks]).toEqual([MOVING_GOLD, 115]);
    inv.clickGold(50);
    expect(inv.moving).toBeNull();
  });

  it('double-clicking a StdMode 4 skill book (or StdMode 31 bundle) sends eat; eatOk consumes, eatFail restores to bag', () => {
    const inv = new Inventory();
    const book = item(10, '火球术', 4, 150);
    const bundle = item(11, '强效金创药包', 31, 400);
    inv.setBag([book, bundle], null);
    expect([inv.bag[6]?.name, inv.bag[7]?.name]).toEqual(['火球术', '强效金创药包']);

    // Double-clicking book in slot 6 sends eat and moves it to eating.
    expect(inv.dblClickBag(6, 1000)).toEqual({ eat: { where: 0, makeIndex: 10, name: '火球术' } });
    expect([inv.bag[6], inv.eating?.name]).toEqual([null, '火球术']);

    // eatFail puts the StdMode 4 book back into the bag grid (slot 6, not belt).
    inv.eatFail();
    expect([inv.eating, inv.bag[0], inv.bag[6]?.name]).toEqual([null, null, '火球术']);

    // Double-clicking again and receiving eatOk consumes the book.
    expect(inv.dblClickBag(6, 2000)).toEqual({ eat: { where: 0, makeIndex: 10, name: '火球术' } });
    inv.eatOk();
    expect([inv.eating, inv.bag[6]]).toEqual([null, null]);

    // StdMode 31 bundle also sends eat via dblClickBag.
    expect(inv.dblClickBag(7, 3000)).toEqual({ eat: { where: 0, makeIndex: 11, name: '强效金创药包' } });
    inv.eatOk();
    expect(inv.items()).toEqual([]);
  });
});

describe('setUseDura (ClMain.pas:5125-5128, 6132-6140 SM_DURACHANGE)', () => {
  it('updates dura and (when > 0) duraMax on a worn slot, ignoring empty or out-of-range slots', () => {
    const inv = new Inventory();
    const amulet = { ...item(20, '护身符', 25, 200), dura: 10000, duraMax: 10000 };
    inv.setUse([{ slot: U_ARMRINGL, item: amulet }]);
    const v0 = inv.version;

    inv.setUseDura(U_ARMRINGL, 9900);
    expect([inv.use[U_ARMRINGL]?.dura, inv.use[U_ARMRINGL]?.duraMax, inv.version > v0]).toEqual([9900, 10000, true]);

    inv.setUseDura(U_ARMRINGL, 9800, 0);
    expect([inv.use[U_ARMRINGL]?.dura, inv.use[U_ARMRINGL]?.duraMax]).toEqual([9800, 10000]);

    inv.setUseDura(U_ARMRINGL, 9500, 12000);
    expect([inv.use[U_ARMRINGL]?.dura, inv.use[U_ARMRINGL]?.duraMax]).toEqual([9500, 12000]);

    const v1 = inv.version;
    inv.setUseDura(U_WEAPON, 500, 1000);
    inv.setUseDura(-1, 500, 1000);
    inv.setUseDura(99, 500, 1000);
    expect(inv.version).toBe(v1);
  });
});
