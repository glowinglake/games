// Sell / repair / storage spot dialog DSellDlg (MirClient/FState.pas:1428-1446 layout, 4953-4991 open/close,
// 5360-5470 paint/spot-click/ok-click; ClMain.pas:5154-5216 SM_SENDBUYPRICE / SM_SENDREPAIRCOST / OK / FAIL):
// Prguse[392] at (260, 170), spot (27, 67, 61x52), OK Prguse[393] at (85, 150), close Prguse[371] at (115, 0).
// Not Delphi: mode 'market' (market 寄售) takes a weapon, armour, helmet or jewelry item; the label shows its guide
// price, and OK asks for the price (ui/priceBox.ts) before CM_MARKET_SELL.
import { Container, Sprite, type Text } from 'pixi.js';
import { marketGuidePrice } from '@mir2/shared/game/marketPrices';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import {
  centred, CLOSE_BUTTON, ITEMS_LIB, PRGUSE, SELL_BG, SELL_CLOSE, SELL_LABEL, SELL_OK, SELL_SPOT, SELL_WINDOW,
} from './uiLayout';
import { Button, Control } from './widgets';

export type SellMode = 'sell' | 'repair' | 'storage' | 'market';

export interface SellHandlers {
  onQueryPrice?: (mode: SellMode, npcId: number, item: ClientItem) => void;
  onConfirm?: (mode: SellMode, npcId: number, item: ClientItem) => void;
  onClose?: () => void;
}

const WHITE = 0xffffff;

export class SellDlg {
  readonly view = new Container();
  readonly control = new Control('sell', SELL_WINDOW.x, SELL_WINDOW.y, SELL_WINDOW.w, SELL_WINDOW.h);
  readonly spotButton: Button;
  readonly okButton: Button;
  readonly closeButton: Button;
  mode: SellMode = 'sell';
  npcId = 0;
  heldItem: ClientItem | null = null;
  waitingItem: ClientItem | null = null;
  priceText = '';
  private readonly itemIcon: IconSprite;
  private readonly labelText: Text;
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];

  constructor(
    private readonly loader: LibraryLoader,
    private readonly inv: Inventory,
    private readonly handlers: SellHandlers = {},
  ) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, SELL_BG, () => ({ x: 0, y: 0 }));

    this.spotButton = this.control.add(new Button('sell-spot', SELL_SPOT.x, SELL_SPOT.y, SELL_SPOT.w, SELL_SPOT.h));
    this.spotButton.onClick = () => this.onSpotClick();

    this.okButton = this.addDownButton('sell-ok', SELL_OK, SELL_OK.image, () => this.onOkClick());
    this.closeButton = this.addDownButton('sell-close', SELL_CLOSE, CLOSE_BUTTON, () => this.close());

    this.itemIcon = new IconSprite(loader, this.view);
    this.labelText = uiText(this.view, WHITE);
  }

  /** ShowShopSellDlg (FState.pas:4953-4967). */
  open(mode: SellMode, npcId: number): void {
    this.returnHeldToBag();
    this.mode = mode;
    this.npcId = npcId;
    this.priceText = '';
    this.control.visible = true;
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  /** SM_SENDBUYPRICE / SM_SENDREPAIRCOST (ClMain.pas:5154-5184). */
  setPrice(amount: number): void {
    if (this.mode === 'sell') {
      this.priceText = amount > 0 ? `${amount} 金币` : '???? 金币';
    } else if (this.mode === 'repair') {
      this.priceText = amount >= 0 ? `${amount} 金币` : '???? 金币';
    } else {
      this.priceText = '';
    }
  }

  /** SM_USERSELLITEM_OK / SM_USERREPAIRITEM_OK / SM_STORAGE_OK (ClMain.pas:5162-5216). */
  confirmOk(updated?: { dura: number; duraMax: number }): void {
    const item = this.waitingItem;
    this.waitingItem = null;
    if (item && updated) {
      this.inv.addItemBag({ ...item, dura: updated.dura, duraMax: updated.duraMax });
    }
  }

  /** SM_USERSELLITEM_FAIL / SM_USERREPAIRITEM_FAIL / SM_STORAGE_FULL / SM_STORAGE_FAIL. */
  confirmFail(): void {
    const item = this.waitingItem;
    this.waitingItem = null;
    if (item) this.inv.addItemBag(item);
  }

  /** CloseDSellDlg (FState.pas:4985-4991): returns any unconfirmed held item to the bag. */
  close(): void {
    const wasOpen = this.control.visible;
    this.control.visible = false;
    this.priceText = '';
    this.returnHeldToBag();
    if (wasOpen) this.handlers.onClose?.();
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    for (const d of this.downSprites) d.sprite.visible = d.button.downed;

    const prefix = this.mode === 'sell' ? '价格: ' : this.mode === 'repair' ? '修理: ' : this.mode === 'market' ? '寄售: ' : '保管物品:';
    setText(this.labelText, `${prefix}${this.priceText}`, SELL_LABEL.x, SELL_LABEL.y, WHITE);
    this.itemIcon.show(
      ITEMS_LIB,
      this.heldItem ? this.heldItem.looks : null,
      (f) => centred(SELL_SPOT, f.width, f.height),
    );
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

  private returnHeldToBag(): void {
    if (!this.heldItem) return;
    const item = this.heldItem;
    this.heldItem = null;
    this.inv.addItemBag(item);
  }

  /** DSellDlgSpotClick (FState.pas:5391-5423). */
  private onSpotClick(): void {
    const mv = this.inv.moving;
    if (!mv) {
      if (this.heldItem) {
        this.returnHeldToBag();
        this.priceText = '';
      }
      return;
    }
    if (mv.index < 0) return;

    const incoming = mv.item;
    const prev = this.heldItem;
    this.inv.moving = null;
    if (prev) this.inv.addItemBag(prev);
    this.heldItem = incoming;
    this.priceText = '';
    if (this.mode === 'sell' || this.mode === 'repair') {
      this.handlers.onQueryPrice?.(this.mode, this.npcId, incoming);
    } else if (this.mode === 'market') {
      const guide = marketGuidePrice(incoming);
      this.priceText = guide > 0 ? `参考价 ${guide}` : '不能寄售';
    }
  }

  /** DSellDlgOkClick (FState.pas:5447-5460). */
  private onOkClick(): void {
    if (!this.heldItem || this.waitingItem) return;
    const item = this.heldItem;
    this.waitingItem = item;
    this.heldItem = null;
    this.priceText = '';
    this.handlers.onConfirm?.(this.mode, this.npcId, item);
  }
}
