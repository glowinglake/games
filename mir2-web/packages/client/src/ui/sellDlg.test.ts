import { describe, expect, it } from 'vitest';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { Inventory, MOVING_GOLD } from '../game/inventory';
import { SellDlg, type SellMode } from './sellDlg';
import { SELL_CLOSE, SELL_OK, SELL_SPOT, SELL_WINDOW } from './uiLayout';
import { type Control, UiManager } from './widgets';

const fakeLoader: LibraryLoader = {
  manifest: async () => ({ name: 'fake', frameCount: 0, chunkSize: 100, blend: 'normal', chunks: [] }),
  frame: async () => null,
} as unknown as LibraryLoader;

function makeItem(makeIndex: number, name: string, dura = 2000, duraMax = 4000): ClientItem {
  const zero = { lo: 0, hi: 0 };
  return {
    makeIndex, index: 1, name, stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: 0, reserved: 0,
    looks: 30, dura, duraMax, ac: zero, mac: zero, dc: { lo: 2, hi: 5 }, mc: zero, sc: zero,
    need: 0, needLevel: 1, price: 50,
  };
}

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

describe('SellDlg (FState.pas:5360-5460)', () => {
  it('exposes Delphi rects, puts/swaps/returns heldItem on spot clicks, and formats query prices', () => {
    const inv = new Inventory();
    const sword1 = makeItem(10, '木剑');
    const sword2 = makeItem(11, '青铜剑');
    inv.setBag([sword1, sword2], null);

    const queried: [SellMode, number, number][] = [];
    const confirmed: [SellMode, number, number][] = [];
    const ui = new UiManager();
    const dlg = new SellDlg(fakeLoader, inv, {
      onQueryPrice: (mode, npcId, item) => queried.push([mode, npcId, item.makeIndex]),
      onConfirm: (mode, npcId, item) => confirmed.push([mode, npcId, item.makeIndex]),
    });
    ui.add(dlg.control);

    expect(dlg.control.find('sell-spot')?.screenRect()).toEqual({
      x: SELL_WINDOW.x + SELL_SPOT.x,
      y: SELL_WINDOW.y + SELL_SPOT.y,
      w: SELL_SPOT.w,
      h: SELL_SPOT.h,
    });
    expect(dlg.control.find('sell-ok')?.screenRect()).toEqual({
      x: SELL_WINDOW.x + SELL_OK.x,
      y: SELL_WINDOW.y + SELL_OK.y,
      w: SELL_OK.w,
      h: SELL_OK.h,
    });
    expect(dlg.control.find('sell-close')?.screenRect()).toEqual({
      x: SELL_WINDOW.x + SELL_CLOSE.x,
      y: SELL_WINDOW.y + SELL_CLOSE.y,
      w: SELL_CLOSE.w,
      h: SELL_CLOSE.h,
    });

    dlg.open('sell', 5);
    expect(dlg.isOpen()).toBe(true);

    // Gold on cursor cannot be dropped on spot
    inv.clickGold(100);
    click(ui, dlg.spotButton);
    expect(dlg.heldItem).toBeNull();
    inv.clickGold(100);
    expect(inv.moving).toBeNull();

    // Pick sword1 from bag (slot 6), drop onto spot
    inv.clickBag(6);
    expect(inv.moving?.index).toBe(6);
    click(ui, dlg.spotButton);
    expect([dlg.heldItem?.makeIndex, inv.moving]).toEqual([10, null]);
    expect(queried).toEqual([['sell', 5, 10]]);

    dlg.setPrice(28);
    expect(dlg.priceText).toBe('28 金币');
    dlg.setPrice(0);
    expect(dlg.priceText).toBe('???? 金币');

    // Swap sword2 into spot -> returns sword1 to bag
    inv.clickBag(7);
    click(ui, dlg.spotButton);
    expect([dlg.heldItem?.makeIndex, inv.moving, inv.findItem(10)?.name]).toEqual([11, null, '木剑']);
    expect(queried).toEqual([['sell', 5, 10], ['sell', 5, 11]]);

    // Click spot with empty cursor -> puts sword2 back in bag and clears priceText
    dlg.setPrice(35);
    click(ui, dlg.spotButton);
    expect([dlg.heldItem, dlg.priceText, inv.findItem(11)?.name]).toEqual([null, '', '青铜剑']);
    expect(MOVING_GOLD).toBe(-98);
  });

  it('handles confirmOk (sell vs repair dura update), confirmFail, storage mode (no query), and close()', () => {
    const inv = new Inventory();
    const sword = makeItem(20, '铁剑', 1000, 4000);
    inv.setBag([sword], null);

    let queries = 0;
    const confirms: [SellMode, number][] = [];
    const ui = new UiManager();
    const dlg = new SellDlg(fakeLoader, inv, {
      onQueryPrice: () => queries++,
      onConfirm: (mode, _npc, item) => confirms.push([mode, item.makeIndex]),
    });
    ui.add(dlg.control);

    // Repair flow: OK moves to waitingItem, confirmOk returns repaired item to bag
    dlg.open('repair', 8);
    inv.clickBag(6);
    click(ui, dlg.spotButton);
    expect(queries).toBe(1);
    dlg.setPrice(-1);
    expect(dlg.priceText).toBe('???? 金币');
    dlg.setPrice(12);
    expect(dlg.priceText).toBe('12 金币');

    click(ui, dlg.okButton);
    expect([dlg.heldItem, dlg.waitingItem?.makeIndex, confirms]).toEqual([null, 20, [['repair', 20]]]);
    dlg.confirmOk({ dura: 3900, duraMax: 3900 });
    expect([dlg.waitingItem, inv.findItem(20)?.dura, inv.findItem(20)?.duraMax]).toEqual([null, 3900, 3900]);

    // Confirm fail returns waitingItem unchanged
    dlg.open('storage', 9);
    inv.clickBag(6);
    click(ui, dlg.spotButton);
    expect(queries).toBe(1); // storage does not query price
    click(ui, dlg.okButton);
    expect(inv.findItem(20)).toBeNull();
    dlg.confirmFail();
    expect([dlg.waitingItem, inv.findItem(20)?.makeIndex]).toEqual([null, 20]);

    // Close returns heldItem to bag
    inv.clickBag(6);
    click(ui, dlg.spotButton);
    expect(inv.findItem(20)).toBeNull();
    click(ui, dlg.closeButton);
    expect([dlg.isOpen(), dlg.heldItem, inv.findItem(20)?.makeIndex]).toEqual([false, null, 20]);
  });
});
