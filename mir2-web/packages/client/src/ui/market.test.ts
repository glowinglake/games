// Market 寄售 client parts: the market modes of MenuDlg (rows, pages, buy / take back), the sell box's market mode,
// and the price box's number parser.
import { describe, expect, it } from 'vitest';
import { MARKET_MINE } from '@mir2/shared/game/marketPrices';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import type { MarketListBody, MarketRow } from '@mir2/shared/protocol/market';
import type { LibraryLoader } from '../assets/libLoader';
import { Inventory } from '../game/inventory';
import { marketPriceStr, MenuDlg } from './menuDlg';
import { parsePrice } from './priceBox';
import { SellDlg } from './sellDlg';
import { MENU_BUY, MENU_NEXT, MENU_PREV } from './uiLayout';
import { type Control, UiManager } from './widgets';

const fakeLoader = { frame: async () => null } as unknown as LibraryLoader;

function item(makeIndex: number, name: string): ClientItem {
  const zero = { lo: 0, hi: 0 };
  return {
    makeIndex, index: 1, name, stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: 0, reserved: 0,
    looks: 30, dura: 4000, duraMax: 4000, ac: zero, mac: zero, dc: { lo: 5, hi: 40 }, mc: zero, sc: zero,
    need: 0, needLevel: 40, price: 38_000,
  };
}

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  ui.mouseDown(r.x + 2, r.y + 2, 0);
  ui.mouseUp(r.x + 2, r.y + 2, 0);
}

function body(kind: number, page: number, pages: number, rows: MarketRow[]): MarketListBody {
  return { kind, page, pages, total: rows.length, rows };
}

describe('market window (MenuDlg market modes)', () => {
  it('shows item / price / seller, buys the selected row with its list, and asks the server for pages', () => {
    const ui = new UiManager();
    const bought: [number, number, number, number][] = [];
    const pages: [number, number][] = [];
    const menu = new MenuDlg(fakeLoader, {
      onMarketBuy: (npcId, row, kind, page) => bought.push([npcId, row.item.makeIndex, kind, page]),
      onMarketPage: (_npcId, kind, page) => pages.push([kind, page]),
    });
    ui.add(menu.control);
    menu.openMarket(7, body(1, 1, 3, [{ price: 10_000_000, seller: '张三', item: item(41, '屠龙') }]));
    expect(menu.mode).toBe('market');
    expect(menu.visibleRows().map((r) => [r.name, r.priceText, r.duraText])).toEqual([['屠龙', '1000万', '张三']]);
    expect(menu.rowButtons[0].onClick).toBeDefined();
    click(ui, menu.rowButtons[0]);
    click(ui, menu.buyButton);
    expect(bought).toEqual([[7, 41, 1, 1]]);
    click(ui, menu.prevButton);
    click(ui, menu.nextButton);
    expect(pages).toEqual([[1, 0], [1, 2]]);
    expect([MENU_BUY.image, MENU_PREV.image, MENU_NEXT.image]).toEqual([386, 388, 387]);
  });

  it('my listings: the buy button takes the selected listing back', () => {
    const ui = new UiManager();
    const back: number[] = [];
    const menu = new MenuDlg(fakeLoader, { onMarketTakeBack: (_npcId, row) => back.push(row.item.makeIndex) });
    ui.add(menu.control);
    menu.openMarket(7, body(MARKET_MINE, 0, 1, [{ price: 500, seller: 'Me', item: item(9, '木剑') }]));
    expect(menu.mode).toBe('mine');
    click(ui, menu.rowButtons[0]);
    click(ui, menu.buyButton);
    expect(back).toEqual([9]);
  });

  it('formats prices: plain under 10万, then 万', () => {
    expect([marketPriceStr(99_999), marketPriceStr(100_000), marketPriceStr(1_250_000), marketPriceStr(10_000_000)])
      .toEqual(['99999', '10万', '125万', '1000万']);
  });
});

describe('price box parser', () => {
  it('reads digits, separators and 万; refuses the rest', () => {
    expect(['1000000', '1,000,000', '100万', ' 2.5万 ', '0', 'abc', '-5', ''].map(parsePrice))
      .toEqual([1_000_000, 1_000_000, 1_000_000, 25_000, null, null, null, null]);
  });
});

describe('sell box market mode', () => {
  it('shows the guide price of the item put in, and OK hands it on for the price box', () => {
    const inv = new Inventory();
    const tulong = item(41, '屠龙');
    inv.setBag([tulong], null);
    const confirmed: [string, number][] = [];
    const ui = new UiManager();
    const dlg = new SellDlg(fakeLoader, inv, { onConfirm: (mode, _npcId, it) => confirmed.push([mode, it.makeIndex]) });
    ui.add(dlg.control);
    dlg.open('market', 3);
    inv.moving = { index: 0, item: tulong };
    click(ui, dlg.spotButton);
    expect(dlg.priceText).toBe('参考价 5000000');
    click(ui, dlg.okButton);
    expect(confirmed).toEqual([['market', 41]]);
    dlg.confirmFail();
    expect(inv.bag.some((it) => it?.makeIndex === 41)).toBe(true);
  });
});
