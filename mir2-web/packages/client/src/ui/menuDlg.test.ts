import { describe, expect, it } from 'vitest';
import type { ClientItem, GoodsEntry } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { MenuDlg } from './menuDlg';
import { MENU_LIST_W, MENU_LIST_X, MENU_MAX_ROWS, MENU_ROW_H, MENU_ROW_Y, MENU_WINDOW } from './uiLayout';
import { type Control, UiManager } from './widgets';

const fakeLoader: LibraryLoader = {
  manifest: async () => ({ name: 'fake', frameCount: 0, chunkSize: 100, blend: 'normal', chunks: [] }),
  frame: async () => null,
} as unknown as LibraryLoader;

function makeItem(makeIndex: number, name: string, dura = 4000, duraMax = 4000): ClientItem {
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

describe('MenuDlg (FState.pas:5077-5309)', () => {
  it('a 炼药 list (BoMakeDrugMenu) sends onMakeDrug for the chosen row, and a shop list no longer does', () => {
    const ui = new UiManager();
    const made: [number, string][] = [];
    const bought: string[] = [];
    const menu = new MenuDlg(fakeLoader, {
      onMakeDrug: (npcId, name) => made.push([npcId, name]),
      onSelectGoods: (_npcId, row) => bought.push(row.name),
    });
    ui.add(menu.control);
    menu.openGoods(5, [{ name: '灰色药粉(少量)', subMenu: 0, price: 100, stock: 1 }], true);
    click(ui, menu.rowButtons[0]);
    click(ui, menu.buyButton);
    expect(made).toEqual([[5, '灰色药粉(少量)']]);
    menu.openGoods(5, [{ name: '金创药', subMenu: 0, price: 40, stock: 1 }]);
    click(ui, menu.rowButtons[0]);
    click(ui, menu.buyButton);
    expect([made.length, bought]).toEqual([1, ['金创药']]);
  });

  it('exposes Delphi button & row hit rects and supports goods pagination + buy/detail dispatch', () => {
    const ui = new UiManager();
    const goodsSel: [number, string][] = [];
    const detailReqs: [number, string, number][] = [];
    const menu = new MenuDlg(fakeLoader, {
      onSelectGoods: (npcId, row) => goodsSel.push([npcId, row.name]),
      onGetDetail: (npcId, name, topLine) => detailReqs.push([npcId, name, topLine]),
    });
    ui.add(menu.control);

    expect(menu.control.find('menu-row-0')?.screenRect()).toEqual({
      x: MENU_WINDOW.x + MENU_LIST_X,
      y: MENU_WINDOW.y + MENU_ROW_Y,
      w: MENU_LIST_W,
      h: MENU_ROW_H,
    });
    expect(menu.control.find('menu-row-9')?.screenRect().y).toBe(MENU_WINDOW.y + MENU_ROW_Y + 9 * MENU_ROW_H);

    const list: GoodsEntry[] = Array.from({ length: 12 }, (_, i) => ({
      name: `商品${i}`,
      subMenu: i === 1 ? 1 : 0,
      price: 40 + i,
      stock: 50,
    }));

    menu.openGoods(7, list);
    expect(menu.visibleRows().length).toBe(MENU_MAX_ROWS);
    expect(menu.visibleRows()[0].name).toBe('商品0');
    expect(menu.visibleRows()[9].name).toBe('商品9');

    // Select row 0 (stack item) and click Buy
    click(ui, menu.rowButtons[0]);
    expect(menu.selectedIndex).toBe(0);
    click(ui, menu.buyButton);
    expect(goodsSel).toEqual([[7, '商品0']]);

    // Double-click row 1 (subMenu = 1) triggers onGetDetail(..., 0)
    const r1 = menu.rowButtons[1].screenRect();
    ui.dblClick(r1.x + 5, r1.y + 5);
    expect(detailReqs).toEqual([[7, '商品1', 0]]);

    // Next page steps by MENU_MAX_ROWS - 1 = 9 (overlap by 1 row like Delphi)
    click(ui, menu.nextButton);
    expect(menu.top).toBe(9);
    expect(menu.visibleRows().map((r) => r.name)).toEqual(['商品9', '商品10', '商品11']);

    // Selecting row 0 on page 2 selects index 9
    click(ui, menu.rowButtons[0]);
    expect(menu.selectedIndex).toBe(9);
    click(ui, menu.buyButton);
    expect(goodsSel).toEqual([[7, '商品0'], [7, '商品9']]);

    // Clicking empty row 5 does nothing
    click(ui, menu.rowButtons[5]);
    expect(menu.selectedIndex).toBe(9);

    // Prev page steps back by 9 to 0
    click(ui, menu.prevButton);
    expect(menu.top).toBe(0);
  });

  it('handles detail mode pagination, buying, soldOut, and storage mode takeback/removeStorage', () => {
    const ui = new UiManager();
    const bought: number[] = [];
    const detailPages: [number, string, number][] = [];
    const takenBack: number[] = [];
    const menu = new MenuDlg(fakeLoader, {
      onBuyDetail: (_id, item) => bought.push(item.makeIndex),
      onRequestDetailPage: (id, name, top) => detailPages.push([id, name, top]),
      onTakeBackStorage: (_id, item) => takenBack.push(item.makeIndex),
    });
    ui.add(menu.control);

    menu.openDetail(12, '木剑', 0, [makeItem(101, '木剑', 3500, 55), makeItem(102, '木剑', 4000, 55)]);
    expect(menu.visibleRows().map((r) => [r.name, r.priceText, r.duraText])).toEqual([
      ['木剑', '55 金币', '4'],
      ['木剑', '55 金币', '4'],
    ]);

    click(ui, menu.rowButtons[0]);
    click(ui, menu.buyButton);
    expect(bought).toEqual([101]);

    // soldOut removes makeIndex 101 and clamps selectedIndex
    menu.soldOut(101);
    expect(menu.visibleRows().map((r) => r.item?.makeIndex)).toEqual([102]);
    expect(menu.selectedIndex).toBe(0);

    // Detail prev/next requests server page topLine ± 10
    click(ui, menu.prevButton); // at 0 -> no request
    expect(detailPages).toEqual([]);
    click(ui, menu.nextButton);
    expect(detailPages).toEqual([[12, '木剑', 10]]);
    click(ui, menu.prevButton);
    expect(detailPages).toEqual([[12, '木剑', 10], [12, '木剑', 0]]);

    // Storage mode
    const stored = Array.from({ length: 11 }, (_, i) => makeItem(200 + i, `铁剑${i}`, 3000, 5000));
    menu.openStorage(15, stored);
    expect(menu.visibleRows()[0]).toMatchObject({ name: '铁剑0', duraText: '3/5', priceText: '' });

    click(ui, menu.nextButton);
    expect(menu.top).toBe(9);
    click(ui, menu.rowButtons[1]); // index 10 -> makeIndex 210
    click(ui, menu.buyButton);
    expect(takenBack).toEqual([210]);

    menu.removeStorage(210);
    expect(menu.visibleRows().map((r) => r.item?.makeIndex)).toEqual([209]);
    menu.close();
    expect(menu.isOpen()).toBe(false);
  });
});
