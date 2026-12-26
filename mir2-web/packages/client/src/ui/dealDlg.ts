// Player-to-player trade window DDealRemoteDlg + DDealDlg (MirClient/FState.pas:1547-1582, 5818-5995).
// Stacked at (464, 0): remote partner panel Prguse[390] on top (220x175), own panel Prguse[389] below at y = 160 (236x175).
import { Container, Sprite, type Text } from 'pixi.js';
import { DEAL_MAX_ITEMS } from '@mir2/shared/game/social';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { type Inventory, MOVING_GOLD } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { goldStr, type HintSelf, itemHint } from './itemHint';
import {
  centred, DEAL_CLOSE, DEAL_COLS, DEAL_GOLD, DEAL_GOLD_IMAGE, DEAL_GOLD_TEXT, DEAL_GRID, DEAL_NAME_BOX, DEAL_OK,
  DEAL_REMOTE_BG, DEAL_ROWS, DEAL_SELF_BG, DEAL_SELF_OFFSET_Y, DEAL_WINDOW, ITEMS_LIB, PRGUSE,
} from './uiLayout';
import { Button, Control, Grid } from './widgets';

export interface DealHandlers {
  onAddItem?: (item: ClientItem) => void;
  onClickGold?: () => void;
  onConfirm?: () => void;
  onCancel?: () => void;
}

export interface DebugDealState {
  open: boolean;
  partnerName: string;
  myGold: number;
  remoteGold: number;
  confirmed: boolean;
  myItems: string[];
  remoteItems: string[];
}

const WHITE = 0xffffff;
const YELLOW = 0xffff00;
const SLOTS_COUNT = DEAL_COLS * DEAL_ROWS;

export class DealDlg {
  readonly view = new Container();
  readonly control = new Control('deal', DEAL_WINDOW.x, DEAL_WINDOW.y, DEAL_WINDOW.w, DEAL_WINDOW.h);
  readonly remoteGrid: Grid;
  readonly selfGrid: Grid;
  readonly goldButton: Button;
  readonly okButton: Button;
  readonly closeButton: Button;

  partnerName = '';
  selfName = '';
  myItems: (ClientItem | null)[] = new Array(SLOTS_COUNT).fill(null);
  remoteItems: (ClientItem | null)[] = new Array(SLOTS_COUNT).fill(null);
  myGold = 0;
  remoteGold = 0;
  pendingItem: ClientItem | null = null;
  confirmed = false;
  hoverItem: ClientItem | null = null;

  private readonly remoteIcons: IconSprite[] = [];
  private readonly selfIcons: IconSprite[] = [];
  private readonly remoteNameText: Text;
  private readonly remoteGoldText: Text;
  private readonly selfNameText: Text;
  private readonly selfGoldText: Text;
  private readonly hintName: Text;
  private readonly hintLine: Text;
  private readonly okUpSprite = new Sprite();
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];

  constructor(
    private readonly loader: LibraryLoader,
    private readonly inv: Inventory,
    private readonly handlers: DealHandlers = {},
  ) {
    this.control.visible = false;

    new IconSprite(loader, this.view).show(PRGUSE, DEAL_REMOTE_BG, () => ({ x: 0, y: 0 }));
    new IconSprite(loader, this.view).show(PRGUSE, DEAL_SELF_BG, () => ({ x: 0, y: DEAL_SELF_OFFSET_Y }));
    new IconSprite(loader, this.view).show(PRGUSE, DEAL_GOLD_IMAGE, () => ({ x: DEAL_GOLD.x, y: DEAL_GOLD.y }));
    new IconSprite(loader, this.view).show(PRGUSE, DEAL_GOLD_IMAGE, () => ({
      x: DEAL_GOLD.x,
      y: DEAL_SELF_OFFSET_Y + DEAL_GOLD.y,
    }));

    const gridW = DEAL_COLS * DEAL_GRID.colW;
    const gridH = DEAL_ROWS * DEAL_GRID.rowH;
    this.remoteGrid = this.control.add(new Grid('deal-remote-grid', DEAL_GRID.x, DEAL_GRID.y, DEAL_COLS, DEAL_ROWS, DEAL_GRID.colW, DEAL_GRID.rowH));
    this.selfGrid = this.control.add(new Grid('deal-grid', DEAL_GRID.x, DEAL_SELF_OFFSET_Y + DEAL_GRID.y, DEAL_COLS, DEAL_ROWS, DEAL_GRID.colW, DEAL_GRID.rowH));
    this.remoteGrid.onCellMove = (c, r) => {
      this.hoverItem = this.remoteItems[c + r * DEAL_COLS] ?? null;
    };
    this.selfGrid.onCellMove = (c, r) => {
      this.hoverItem = this.myItems[c + r * DEAL_COLS] ?? null;
    };
    this.selfGrid.onSelect = () => this.onSelfGridClick();
    this.control.onMouseMove = () => {
      this.hoverItem = null;
    };
    void gridW;
    void gridH;

    this.goldButton = this.control.add(new Button('deal-gold', DEAL_GOLD.x, DEAL_SELF_OFFSET_Y + DEAL_GOLD.y, DEAL_GOLD.w, DEAL_GOLD.h));
    this.goldButton.onClick = () => this.onGoldClick();

    this.okUpSprite.position.set(DEAL_OK.x, DEAL_OK.y);
    this.view.addChild(this.okUpSprite);
    void loader.frame(PRGUSE, DEAL_OK.image).then((f) => {
      if (f && !this.okUpSprite.destroyed) this.okUpSprite.texture = f.texture;
    });
    this.okButton = this.addDownButton('deal-ok', DEAL_OK, DEAL_OK.image, () => this.confirm());
    this.closeButton = this.addDownButton('deal-close', DEAL_CLOSE, DEAL_CLOSE.image, () => this.cancelRequest());

    for (let i = 0; i < SLOTS_COUNT; i++) {
      this.remoteIcons.push(new IconSprite(loader, this.view));
      this.selfIcons.push(new IconSprite(loader, this.view));
    }

    this.remoteNameText = uiText(this.view, WHITE);
    this.remoteGoldText = uiText(this.view, WHITE);
    this.selfNameText = uiText(this.view, WHITE);
    this.selfGoldText = uiText(this.view, WHITE);
    this.hintName = uiText(this.view, YELLOW);
    this.hintLine = uiText(this.view, WHITE);
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  /** SM_DEALMENU (FState.pas:5818-5840). */
  open(partnerName: string, selfName = ''): void {
    this.partnerName = partnerName;
    if (selfName) this.selfName = selfName;
    this.myItems.fill(null);
    this.remoteItems.fill(null);
    this.myGold = 0;
    this.remoteGold = 0;
    this.pendingItem = null;
    this.confirmed = false;
    this.hoverItem = null;
    this.control.visible = true;
  }

  /** SM_DEALADDITEM_OK: moves pending item into first open deal slot. */
  addItemOk(): void {
    const it = this.pendingItem;
    this.pendingItem = null;
    if (!it) return;
    const idx = this.myItems.indexOf(null);
    if (idx >= 0) this.myItems[idx] = it;
  }

  /** SM_DEALADDITEM_FAIL: returns pending item back to the bag. */
  addItemFail(): void {
    const it = this.pendingItem;
    this.pendingItem = null;
    if (it) this.inv.addItemBag(it);
  }

  /** SM_DEALREMOTEADDITEM. */
  remoteAddItem(item: ClientItem): void {
    const idx = this.remoteItems.indexOf(null);
    if (idx >= 0) this.remoteItems[idx] = item;
  }

  /** SM_DEALREMOTEDELITEM. */
  remoteDelItem(item: ClientItem): void {
    const idx = this.remoteItems.findIndex((x) => x && x.makeIndex === item.makeIndex && x.name === item.name);
    if (idx >= 0) this.remoteItems[idx] = null;
  }

  setMyGold(gold: number): void {
    this.myGold = Math.max(0, gold);
  }

  setRemoteGold(gold: number): void {
    this.remoteGold = Math.max(0, gold);
  }

  /** SM_DEALCANCEL: returns unswapped items back to player bag and closes. */
  cancelAndReturnToBag(): void {
    if (this.pendingItem) {
      this.inv.addItemBag(this.pendingItem);
      this.pendingItem = null;
    }
    for (let i = 0; i < this.myItems.length; i++) {
      const it = this.myItems[i];
      if (it) {
        this.inv.addItemBag(it);
        this.myItems[i] = null;
      }
    }
    this.remoteItems.fill(null);
    this.myGold = 0;
    this.remoteGold = 0;
    this.confirmed = false;
    this.hoverItem = null;
    this.control.visible = false;
  }

  /** SM_DEALSUCCESS: clears local escrow and closes (server delivers swapped items via SM_ADDITEM). */
  completeDeal(): void {
    this.pendingItem = null;
    this.myItems.fill(null);
    this.remoteItems.fill(null);
    this.myGold = 0;
    this.remoteGold = 0;
    this.confirmed = false;
    this.hoverItem = null;
    this.control.visible = false;
  }

  confirm(): void {
    if (!this.control.visible || this.confirmed) return;
    this.confirmed = true;
    this.handlers.onConfirm?.();
  }

  cancelRequest(): void {
    if (!this.control.visible) return;
    this.handlers.onCancel?.();
  }

  debugState(): DebugDealState {
    return {
      open: this.control.visible,
      partnerName: this.partnerName,
      myGold: this.myGold,
      remoteGold: this.remoteGold,
      confirmed: this.confirmed,
      myItems: this.myItems.flatMap((x) => (x ? [x.name] : [])),
      remoteItems: this.remoteItems.flatMap((x) => (x ? [x.name] : [])),
    };
  }

  update(me?: HintSelf, selfName?: string): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    if (selfName) this.selfName = selfName;
    this.view.position.set(this.control.screenX(), this.control.screenY());

    for (const d of this.downSprites) d.sprite.visible = d.button.downed;
    this.okUpSprite.visible = !this.okButton.downed && !this.confirmed;

    const rNameW = Math.min(DEAL_NAME_BOX.w, this.partnerName.length * 9);
    const sNameW = Math.min(DEAL_NAME_BOX.w, this.selfName.length * 9);
    setText(this.remoteNameText, this.partnerName, DEAL_NAME_BOX.x + Math.floor((DEAL_NAME_BOX.w - rNameW) / 2), DEAL_NAME_BOX.y, WHITE);
    setText(this.remoteGoldText, goldStr(this.remoteGold), DEAL_GOLD_TEXT.x, DEAL_GOLD_TEXT.y, WHITE);
    setText(this.selfNameText, this.selfName, DEAL_NAME_BOX.x + Math.floor((DEAL_NAME_BOX.w - sNameW) / 2), DEAL_SELF_OFFSET_Y + DEAL_NAME_BOX.y, WHITE);
    setText(this.selfGoldText, goldStr(this.myGold), DEAL_GOLD_TEXT.x, DEAL_SELF_OFFSET_Y + DEAL_GOLD_TEXT.y, WHITE);

    for (let i = 0; i < SLOTS_COUNT; i++) {
      const c = i % DEAL_COLS;
      const r = Math.floor(i / DEAL_COLS);
      const rx = DEAL_GRID.x + c * DEAL_GRID.colW;
      const ry = DEAL_GRID.y + r * DEAL_GRID.rowH;
      const sy = DEAL_SELF_OFFSET_Y + DEAL_GRID.y + r * DEAL_GRID.rowH;

      const rItem = this.remoteItems[i];
      this.remoteIcons[i].show(ITEMS_LIB, rItem ? rItem.looks : null, (f) =>
        centred({ x: rx, y: ry, w: DEAL_GRID.colW, h: DEAL_GRID.rowH }, f.width, f.height),
      );
      const sItem = this.myItems[i];
      this.selfIcons[i].show(ITEMS_LIB, sItem ? sItem.looks : null, (f) =>
        centred({ x: rx, y: sy, w: DEAL_GRID.colW, h: DEAL_GRID.rowH }, f.width, f.height),
      );
    }

    if (this.hoverItem && me) {
      const h = itemHint(this.hoverItem, me);
      this.hintName.visible = true;
      this.hintLine.visible = h.line1 !== '';
      setText(this.hintName, h.name, 8, DEAL_WINDOW.h + 4, YELLOW);
      if (h.line1 !== '') setText(this.hintLine, h.line1, 8, DEAL_WINDOW.h + 18, WHITE);
    } else {
      this.hintName.visible = false;
      this.hintLine.visible = false;
    }
  }

  private onSelfGridClick(): void {
    if (this.confirmed || this.pendingItem) return;
    const mv = this.inv.moving;
    if (!mv) return;
    if (mv.index === MOVING_GOLD) {
      this.inv.moving = null;
      this.handlers.onClickGold?.();
      return;
    }
    if (mv.index < 0) return;
    const count = this.myItems.filter((x) => x !== null).length;
    if (count >= DEAL_MAX_ITEMS) return;
    const item = mv.item;
    this.inv.moving = null;
    this.pendingItem = item;
    this.handlers.onAddItem?.(item);
  }

  private onGoldClick(): void {
    if (this.confirmed) return;
    if (this.inv.moving?.index === MOVING_GOLD) this.inv.moving = null;
    this.handlers.onClickGold?.();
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
}
