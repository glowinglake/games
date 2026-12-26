// The bag window DItemBag (MirClient/FState.pas:1244-1272 layout, 4622-4660 DItemBagDirectPaint, 4831-4850 grid paint,
// 4853-4870 DGoldClick): Prguse[3] at (0, 0), the 8 x 5 grid of 36 x 32 cells at (20, 13) for bag slots 6-45, the gold
// button Prguse[29] at (10, 190), the gold amount at (65, 185), the close button Prguse[371] at (309, 202) (drawn only
// while pressed) and the hint of the item under the mouse at (70, 215): name yellow, line 1 after it, lines 2 and 3
// 14 px lower each (line 3 red when not useable). The repair button (M5) is left out.
import { Container, Sprite } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { goldStr, itemHint, type HintSelf } from './itemHint';
import {
  BAG_BG, BAG_CLOSE, BAG_COLS, BAG_GOLD, BAG_GOLD_BUTTON, BAG_GOLD_TEXT, BAG_GRID, BAG_HINT, BAG_ROWS, BAG_WINDOW,
  bagIconPos, bagSlot, CLOSE_BUTTON, ITEMS_LIB, PRGUSE,
} from './uiLayout';
import { Button, Control, Grid } from './widgets';

export interface BagHandlers {
  /** A click on bag slot 6..45 (DItemGridGridSelect). */
  slot(idx: number): void;
  /** A double click on bag slot 6..45 (DItemGridDblClick); ctrl = move to the belt. */
  slotDbl(idx: number, ctrl: boolean): void;
  gold(): void;
}

export class BagWindow {
  readonly view = new Container();
  readonly control = new Control('bag', BAG_WINDOW.x, BAG_WINDOW.y, BAG_WINDOW.w, BAG_WINDOW.h);
  readonly grid: Grid;
  readonly goldButton: Button;
  readonly closeButton: Button;
  /** Slot under the mouse (g_MouseItem), -1 = none. */
  hover = -1;
  private readonly icons: IconSprite[] = [];
  private readonly closeSprite = new Sprite();
  private readonly goldText;
  private readonly hintName;
  private readonly hint1;
  private readonly hint2;
  private readonly hint3;

  constructor(private readonly loader: LibraryLoader, private readonly inv: Inventory, h: BagHandlers) {
    this.control.visible = false;
    this.grid = this.control.add(new Grid('bag-grid', BAG_GRID.x, BAG_GRID.y, BAG_COLS, BAG_ROWS, BAG_GRID.colW, BAG_GRID.rowH));
    const g = BAG_GOLD_BUTTON;
    this.goldButton = this.control.add(new Button('bag-gold', g.x, g.y, g.w, g.h));
    this.closeButton = this.control.add(new Button('bag-close', BAG_CLOSE.x, BAG_CLOSE.y, BAG_CLOSE.w, BAG_CLOSE.h));
    this.grid.onSelect = (c, r) => h.slot(bagSlot(c, r));
    this.grid.onCellDblClick = (c, r, m) => h.slotDbl(bagSlot(c, r), m.ctrl);
    this.grid.onCellMove = (c, r) => {
      this.hover = bagSlot(c, r);
    };
    this.control.onMouseMove = () => {
      this.hover = -1;
    };
    this.goldButton.onClick = () => h.gold();
    this.closeButton.onClick = () => {
      this.control.visible = false;
    };
    const bg = new IconSprite(loader, this.view);
    bg.show(PRGUSE, BAG_BG, () => ({ x: 0, y: 0 }));
    new IconSprite(loader, this.view).show(PRGUSE, BAG_GOLD, () => ({ x: g.x, y: g.y }));
    for (let i = 0; i < BAG_COLS * BAG_ROWS; i++) this.icons.push(new IconSprite(loader, this.view));
    this.view.addChild(this.closeSprite);
    this.goldText = uiText(this.view);
    this.hintName = uiText(this.view, 0xffff00);
    this.hint1 = uiText(this.view);
    this.hint2 = uiText(this.view);
    this.hint3 = uiText(this.view);
    void loader.frame(PRGUSE, CLOSE_BUTTON).then((f) => {
      if (f && !this.closeSprite.destroyed) this.closeSprite.texture = f.texture;
    });
  }

  /** OpenItemBag (FState.pas:1885-1890): toggle. */
  toggle(): void {
    this.control.visible = !this.control.visible;
  }

  /** Moves the bag window (FState.pas:4897-4898 moves to (475, 0) while merchant dialog is open). */
  setPosition(x: number, y: number): void {
    this.control.x = x;
    this.control.y = y;
    this.view.position.set(this.control.screenX(), this.control.screenY());
  }

  /** Redraws from the inventory and the player (cheap when nothing changed). hoverBelt = the belt slot under the mouse. */
  update(gold: number, me: HintSelf, hoverBelt: number): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    const x0 = this.control.screenX();
    const y0 = this.control.screenY();
    this.view.position.set(x0, y0);
    for (let r = 0; r < BAG_ROWS; r++) {
      for (let c = 0; c < BAG_COLS; c++) {
        const it = this.inv.bag[bagSlot(c, r)];
        const cx = this.grid.x + c * BAG_GRID.colW;
        const cy = this.grid.y + r * BAG_GRID.rowH;
        this.icons[c + r * BAG_COLS].show(ITEMS_LIB, it ? it.looks : null, (f) => bagIconPos(cx, cy, f.width, f.height));
      }
    }
    this.closeSprite.visible = this.closeButton.downed;
    this.closeSprite.position.set(this.closeButton.x, this.closeButton.y);
    setText(this.goldText, goldStr(gold), BAG_GOLD_TEXT.x, BAG_GOLD_TEXT.y);
    const slot = this.hover >= 0 ? this.hover : hoverBelt;
    const it = slot >= 0 ? this.inv.bag[slot] : null;
    if (!it) {
      for (const t of [this.hintName, this.hint1, this.hint2, this.hint3]) t.visible = false;
      return;
    }
    const h = itemHint(it, me);
    for (const t of [this.hintName, this.hint1, this.hint2, this.hint3]) t.visible = true;
    const H = BAG_HINT;
    setText(this.hintName, h.name, H.x, H.y);
    setText(this.hint1, h.line1, H.x + this.hintName.width, H.y);
    setText(this.hint2, h.line2, H.x, H.y + H.line);
    setText(this.hint3, h.line3, H.x, H.y + 2 * H.line, h.useable ? 0xffffff : 0xff0000);
  }
}
