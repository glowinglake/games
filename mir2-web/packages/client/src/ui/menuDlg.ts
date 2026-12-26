// Shop goods / detail / storage list dialog DMenuDlg (MirClient/FState.pas:1402-1424 layout,
// 4907-4952 ResetMenuDlg/ShowShopMenuDlg, 5077-5309 paint/click/buy/prev/next/SoldOutGoods/DelStorageItem):
// Prguse[385] at (0, 170), prev/next/buy/close buttons, 10 rows x 13px from (14, 32).
// Not Delphi: modes 'market' and 'mine' show the market 寄售 (server game/market.ts) in the same window and art: rows
// item / price / seller, pages from the server, the buy button buys (market) or takes back (mine), and the selected
// row's item hint is drawn under the window (as DDealDlg does).
import { Container, Sprite, type Text } from 'pixi.js';
import { MARKET_KIND_NAMES, MARKET_MINE } from '@mir2/shared/game/marketPrices';
import type { ClientItem, GoodsEntry } from '@mir2/shared/protocol/bodies';
import type { MarketListBody, MarketRow } from '@mir2/shared/protocol/market';
import { bankersRound } from '@mir2/shared/util/delphi';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, setText, uiText } from './iconSprite';
import { duraStr, itemHint, type HintSelf } from './itemHint';
import {
  CLOSE_BUTTON, MENU_BG, MENU_BUY, MENU_CLOSE, MENU_LIST_W, MENU_LIST_X, MENU_MAX_ROWS, MENU_NEXT, MENU_PREV,
  MENU_ROW_H, MENU_ROW_Y, MENU_WINDOW, PRGUSE,
} from './uiLayout';
import { Button, Control } from './widgets';

export type MenuMode = 'goods' | 'detail' | 'storage' | 'market' | 'mine';

export interface MenuHandlers {
  onSelectGoods?: (npcId: number, row: GoodsEntry) => void;
  /** 炼药 list (FState.pas:5240 BoMakeDrugMenu): a click asks to make the item. */
  onMakeDrug?: (npcId: number, itemName: string) => void;
  onGetDetail?: (npcId: number, itemName: string, topLine: number) => void;
  onBuyDetail?: (npcId: number, item: ClientItem) => void;
  onTakeBackStorage?: (npcId: number, item: ClientItem) => void;
  onRequestDetailPage?: (npcId: number, itemName: string, newTopLine: number) => void;
  /** Market: buy a row of the list (kind, page) that is shown. */
  onMarketBuy?: (npcId: number, row: MarketRow, kind: number, page: number) => void;
  onMarketTakeBack?: (npcId: number, row: MarketRow) => void;
  onMarketPage?: (npcId: number, kind: number, page: number) => void;
  onClose?: () => void;
}

/** Market price text: 12345 -> 12345, 1230000 -> 123万, 10000000 -> 1000万. */
export function marketPriceStr(n: number): string {
  if (n < 100_000) return String(n);
  const w = n / 10_000;
  return `${Number.isInteger(w) ? w : w.toFixed(1)}万`;
}

export interface MenuVisibleRow {
  index: number;
  name: string;
  priceText: string;
  duraText: string;
  subMenu: boolean;
  selected: boolean;
  goods?: GoodsEntry;
  item?: ClientItem;
}

const WHITE = 0xffffff;
const RED = 0xff3333;
const YELLOW = 0xffff00;
const DETAIL_PAGE_STEP = 10;

interface RowTexts {
  mark: Text;
  name: Text;
  arrow: Text;
  price: Text;
  dura: Text;
}

export class MenuDlg {
  readonly view = new Container();
  readonly control = new Control('menu', MENU_WINDOW.x, MENU_WINDOW.y, MENU_WINDOW.w, MENU_WINDOW.h);
  readonly prevButton: Button;
  readonly nextButton: Button;
  readonly buyButton: Button;
  readonly closeButton: Button;
  readonly rowButtons: readonly Button[];
  mode: MenuMode = 'goods';
  /** The goods list is a 炼药 list (ClMain.pas:6222 BoMakeDrugMenu). */
  makeDrug = false;
  npcId = 0;
  selectedIndex = -1;
  top = 0;
  topLine = 0;
  detailItemName = '';
  private goods: GoodsEntry[] = [];
  private detailItems: ClientItem[] = [];
  private storageItems: ClientItem[] = [];
  private market: MarketListBody = { kind: 0, page: 0, pages: 1, total: 0, rows: [] };
  private readonly hintName: Text;
  private readonly hintLines: Text[];
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];
  private readonly headerCol1: Text;
  private readonly headerCol2: Text;
  private readonly headerCol3: Text;
  private readonly rows: RowTexts[] = [];

  constructor(private readonly loader: LibraryLoader, private readonly handlers: MenuHandlers = {}) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, MENU_BG, () => ({ x: 0, y: 0 }));

    this.prevButton = this.addDownButton('menu-prev', MENU_PREV, MENU_PREV.image, () => this.onPrev());
    this.nextButton = this.addDownButton('menu-next', MENU_NEXT, MENU_NEXT.image, () => this.onNext());
    this.buyButton = this.addDownButton('menu-buy', MENU_BUY, MENU_BUY.image, () => this.confirmSelected());
    this.closeButton = this.addDownButton('menu-close', MENU_CLOSE, CLOSE_BUTTON, () => this.close());

    const rowButtons: Button[] = [];
    for (let i = 0; i < MENU_MAX_ROWS; i++) {
      const y = MENU_ROW_Y + i * MENU_ROW_H;
      const b = this.control.add(new Button(`menu-row-${i}`, MENU_LIST_X, y, MENU_LIST_W, MENU_ROW_H));
      b.onClick = () => this.selectRow(i);
      b.onDblClick = () => {
        if (this.selectRow(i)) this.confirmSelected();
      };
      rowButtons.push(b);

      this.rows.push({
        mark: uiText(this.view, RED),
        name: uiText(this.view, WHITE),
        arrow: uiText(this.view, WHITE),
        price: uiText(this.view, WHITE),
        dura: uiText(this.view, WHITE),
      });
    }
    this.rowButtons = rowButtons;

    this.headerCol1 = uiText(this.view, WHITE);
    this.headerCol2 = uiText(this.view, WHITE);
    this.headerCol3 = uiText(this.view, WHITE);
    this.hintName = uiText(this.view, YELLOW);
    this.hintLines = [uiText(this.view, WHITE), uiText(this.view, WHITE), uiText(this.view, WHITE)];
  }

  /** SM_MARKET_LIST: a page of the market (kind 0-6) or of the player's own listings (MARKET_MINE). */
  openMarket(npcId: number, body: MarketListBody): void {
    this.mode = body.kind === MARKET_MINE ? 'mine' : 'market';
    this.makeDrug = false;
    this.npcId = npcId;
    this.market = body;
    this.goods = [];
    this.detailItems = [];
    this.storageItems = [];
    this.top = 0;
    this.topLine = 0;
    this.selectedIndex = -1;
    this.control.visible = true;
  }

  /** The market row now selected (market and mine modes). */
  selectedMarketRow(): MarketRow | null {
    return this.mode === 'market' || this.mode === 'mine' ? (this.market.rows[this.selectedIndex] ?? null) : null;
  }

  marketPage(): { kind: number; page: number; pages: number; total: number } {
    const { kind, page, pages, total } = this.market;
    return { kind, page, pages, total };
  }

  /** Opens top-level shop goods list (ClMain.pas:6158-6189), or the 炼药 list (ClMain.pas:6191-6223, `makeDrug`). */
  openGoods(npcId: number, list: readonly GoodsEntry[], makeDrug = false): void {
    this.mode = 'goods';
    this.makeDrug = makeDrug;
    this.npcId = npcId;
    this.goods = [...list];
    this.detailItems = [];
    this.storageItems = [];
    this.detailItemName = '';
    this.top = 0;
    this.topLine = 0;
    this.selectedIndex = -1;
    this.control.visible = true;
  }

  /** Opens equipment detail instances (ClMain.pas:6297-6335). */
  openDetail(npcId: number, itemName: string, topLine: number, items: readonly ClientItem[]): void {
    this.mode = 'detail';
    this.makeDrug = false;
    this.npcId = npcId;
    this.detailItemName = itemName;
    this.topLine = Math.max(0, topLine);
    this.detailItems = [...items];
    this.goods = [];
    this.storageItems = [];
    this.top = 0;
    this.selectedIndex = -1;
    this.control.visible = true;
  }

  /** Opens storage retrieval list (ClMain.pas:6256-6295). */
  openStorage(npcId: number, items: readonly ClientItem[]): void {
    this.mode = 'storage';
    this.makeDrug = false;
    this.npcId = npcId;
    this.storageItems = [...items];
    this.goods = [];
    this.detailItems = [];
    this.detailItemName = '';
    this.top = 0;
    this.topLine = 0;
    this.selectedIndex = -1;
    this.control.visible = true;
  }

  /** SoldOutGoods (FState.pas:5272-5287): removes a bought detail item by MakeIndex. */
  soldOut(makeIndex: number): void {
    const idx = this.detailItems.findIndex((it) => it.makeIndex === makeIndex);
    if (idx < 0) return;
    this.detailItems.splice(idx, 1);
    if (this.selectedIndex >= this.detailItems.length) {
      this.selectedIndex = this.detailItems.length - 1;
    }
  }

  /** DelStorageItem (FState.pas:5289-5304): removes a taken-back storage item by MakeIndex. */
  removeStorage(makeIndex: number): void {
    const idx = this.storageItems.findIndex((it) => it.makeIndex === makeIndex);
    if (idx < 0) return;
    this.storageItems.splice(idx, 1);
    if (this.top > 0 && this.top >= this.storageItems.length) {
      this.top = Math.max(0, this.top - (MENU_MAX_ROWS - 1));
    }
    if (this.selectedIndex >= this.storageItems.length) {
      this.selectedIndex = this.storageItems.length - 1;
    }
  }

  close(): void {
    const wasOpen = this.control.visible;
    this.control.visible = false;
    this.selectedIndex = -1;
    if (wasOpen) this.handlers.onClose?.();
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  visibleRows(): MenuVisibleRow[] {
    const rows: MenuVisibleRow[] = [];
    if (this.mode === 'goods') {
      const end = Math.min(this.goods.length, this.top + MENU_MAX_ROWS);
      for (let i = this.top; i < end; i++) {
        const g = this.goods[i];
        rows.push({
          index: i,
          name: g.name,
          priceText: `${g.price} 金币`,
          duraText: '-',
          subMenu: g.subMenu >= 1,
          selected: i === this.selectedIndex,
          goods: g,
        });
      }
      return rows;
    }

    if (this.mode === 'detail') {
      const end = Math.min(this.detailItems.length, MENU_MAX_ROWS);
      for (let i = 0; i < end; i++) {
        const it = this.detailItems[i];
        rows.push({
          index: i,
          name: it.name,
          priceText: `${it.duraMax} 金币`,
          duraText: String(bankersRound(it.dura / 1000)),
          subMenu: false,
          selected: i === this.selectedIndex,
          item: it,
        });
      }
      return rows;
    }

    if (this.mode === 'market' || this.mode === 'mine') {
      this.market.rows.slice(0, MENU_MAX_ROWS).forEach((r, i) => rows.push({
        index: i,
        name: r.item.name,
        priceText: marketPriceStr(r.price),
        duraText: this.mode === 'mine' ? duraStr(r.item.dura, r.item.duraMax) : r.seller,
        subMenu: false,
        selected: i === this.selectedIndex,
        item: r.item,
      }));
      return rows;
    }

    const end = Math.min(this.storageItems.length, this.top + MENU_MAX_ROWS);
    for (let i = this.top; i < end; i++) {
      const it = this.storageItems[i];
      rows.push({
        index: i,
        name: it.name,
        priceText: '',
        duraText: duraStr(it.dura, it.duraMax),
        subMenu: false,
        selected: i === this.selectedIndex,
        item: it,
      });
    }
    return rows;
  }

  update(me?: HintSelf): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    for (const d of this.downSprites) d.sprite.visible = d.button.downed;
    this.drawMarketHint(me);

    if (this.mode === 'market' || this.mode === 'mine') {
      const m = this.market;
      const title = m.kind === MARKET_MINE ? '我的寄售' : `寄售·${MARKET_KIND_NAMES[m.kind] ?? ''}`;
      setText(this.headerCol1, `${title} ${m.page + 1}/${m.pages}`, 27, 11, WHITE);
      setText(this.headerCol2, '价格', 165, 11, WHITE);
      setText(this.headerCol3, m.kind === MARKET_MINE ? '持久' : '卖家', 220, 11, WHITE);
      this.headerCol3.visible = true;
    } else if (this.mode === 'storage') {
      setText(this.headerCol1, '保管物品', 27, 11, WHITE);
      setText(this.headerCol2, '持久', 170, 11, WHITE);
      this.headerCol3.visible = false;
    } else {
      setText(this.headerCol1, '物品列表', 27, 11, WHITE);
      setText(this.headerCol2, '价格', 165, 11, WHITE);
      setText(this.headerCol3, '持久', 249, 11, WHITE);
      this.headerCol3.visible = true;
    }

    const vis = this.visibleRows();
    for (let m = 0; m < MENU_MAX_ROWS; m++) {
      const r = this.rows[m];
      const item = vis[m];
      if (!item) {
        r.mark.visible = false;
        r.name.visible = false;
        r.arrow.visible = false;
        r.price.visible = false;
        r.dura.visible = false;
        continue;
      }
      const y = MENU_ROW_Y + m * MENU_ROW_H;
      const color = item.selected ? RED : WHITE;
      r.mark.visible = item.selected;
      if (item.selected) setText(r.mark, '►', 15, y, RED);

      r.name.visible = true;
      setText(r.name, item.name, 27, y, color);

      if (this.mode === 'storage') {
        r.arrow.visible = false;
        r.price.visible = false;
        r.dura.visible = true;
        setText(r.dura, item.duraText, 170, y, color);
      } else {
        r.arrow.visible = item.subMenu;
        if (item.subMenu) setText(r.arrow, '▼', 137, y, color);
        r.price.visible = true;
        setText(r.price, item.priceText, 165, y, color);
        r.dura.visible = true;
        setText(r.dura, item.duraText, this.mode === 'market' || this.mode === 'mine' ? 220 : 255, y, color);
      }
    }
  }

  private addDownButton(name: string, r: { x: number; y: number; w: number; h: number }, image: number, click: () => void): Button {
    const b = this.control.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const sprite = new Sprite();
    sprite.position.set(r.x, r.y);
    sprite.visible = false;
    this.view.addChild(sprite);
    this.downSprites.push({ button: b, sprite });
    void this.loader.frame(PRGUSE, image).then((f) => {
      if (f && !sprite.destroyed) sprite.texture = f.texture;
    });
    return b;
  }

  /** The selected market row's item hint (name, stats, need), under the window like DDealDlg. */
  private drawMarketHint(me?: HintSelf): void {
    const row = this.selectedMarketRow();
    const h = row && me ? itemHint(row.item, me) : null;
    this.hintName.visible = h !== null;
    const lines = h ? [h.line1, h.line2, h.line3].filter((l) => l !== '') : [];
    this.hintLines.forEach((t, i) => {
      t.visible = i < lines.length;
      if (i < lines.length) setText(t, lines[i], 8, MENU_WINDOW.h + 18 + i * 14, i === 2 && h && !h.useable ? RED : WHITE);
    });
    if (h && row) setText(this.hintName, `${h.name}  ${row.price} 金币`, 8, MENU_WINDOW.h + 4, YELLOW);
  }

  private listLength(): number {
    if (this.mode === 'market' || this.mode === 'mine') return Math.min(this.market.rows.length, MENU_MAX_ROWS);
    if (this.mode === 'goods') return this.goods.length;
    if (this.mode === 'detail') return this.detailItems.length;
    return this.storageItems.length;
  }

  private selectRow(rowOffset: number): boolean {
    const idx = (this.mode === 'detail' ? 0 : this.top) + rowOffset;
    if (idx < 0 || idx >= this.listLength()) return false;
    this.selectedIndex = idx;
    return true;
  }

  private confirmSelected(): void {
    if (this.selectedIndex < 0 || this.selectedIndex >= this.listLength()) return;
    if (this.mode === 'goods') {
      const row = this.goods[this.selectedIndex];
      if (this.makeDrug) {
        this.handlers.onMakeDrug?.(this.npcId, row.name);
      } else if (row.subMenu > 0) {
        this.handlers.onGetDetail?.(this.npcId, row.name, 0);
      } else {
        this.handlers.onSelectGoods?.(this.npcId, row);
      }
      return;
    }
    if (this.mode === 'detail') {
      this.handlers.onBuyDetail?.(this.npcId, this.detailItems[this.selectedIndex]);
      return;
    }
    if (this.mode === 'market' || this.mode === 'mine') {
      const row = this.market.rows[this.selectedIndex];
      if (this.mode === 'market') this.handlers.onMarketBuy?.(this.npcId, row, this.market.kind, this.market.page);
      else this.handlers.onMarketTakeBack?.(this.npcId, row);
      return;
    }
    this.handlers.onTakeBackStorage?.(this.npcId, this.storageItems[this.selectedIndex]);
  }

  private onPrev(): void {
    if (this.mode === 'market' || this.mode === 'mine') {
      if (this.market.page > 0) this.handlers.onMarketPage?.(this.npcId, this.market.kind, this.market.page - 1);
      return;
    }
    if (this.mode === 'detail') {
      if (this.topLine > 0) {
        const nextTop = Math.max(0, this.topLine - DETAIL_PAGE_STEP);
        this.topLine = nextTop;
        this.handlers.onRequestDetailPage?.(this.npcId, this.detailItemName, nextTop);
      }
      return;
    }
    if (this.top > 0) {
      this.top = Math.max(0, this.top - (MENU_MAX_ROWS - 1));
    }
  }

  private onNext(): void {
    if (this.mode === 'market' || this.mode === 'mine') {
      if (this.market.page + 1 < this.market.pages) this.handlers.onMarketPage?.(this.npcId, this.market.kind, this.market.page + 1);
      return;
    }
    if (this.mode === 'detail') {
      const nextTop = Math.max(0, this.topLine + DETAIL_PAGE_STEP);
      this.topLine = nextTop;
      this.handlers.onRequestDetailPage?.(this.npcId, this.detailItemName, nextTop);
      return;
    }
    if (this.top + MENU_MAX_ROWS < this.listLength()) {
      this.top += MENU_MAX_ROWS - 1;
    }
  }
}
