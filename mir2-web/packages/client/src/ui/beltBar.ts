// The belt: DBelt1..6 on the bottom board (MirClient/FState.pas:1340-1366 layout, 4010-4097 paint, click, double click):
// x = 285 + 43 * i, y = 59 relative to the board, 32 x 29; the icon Items[Looks] centred, the slot number i + 1 at
// (13, 19) (PomiTextOut: Shanda Prguse has no digit frames 30-39, so the number is plain text).
import { Container } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { BELT_COUNT, type Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { beltRect, centred, ITEMS_LIB } from './uiLayout';
import { Button, type Control } from './widgets';

export interface BeltHandlers {
  click(idx: number): void;
  dblClick(idx: number): void;
}

export class BeltBar {
  readonly view = new Container();
  readonly buttons: Button[] = [];
  /** Belt slot under the mouse (for the bag hint), -1 = none. */
  hover = -1;
  private readonly icons: IconSprite[] = [];

  constructor(loader: LibraryLoader, private readonly inv: Inventory, board: Control, h: BeltHandlers) {
    for (let i = 0; i < BELT_COUNT; i++) {
      const r = beltRect(i);
      const b = board.add(new Button(`belt-${i}`, r.x, r.y, r.w, r.h));
      b.onClick = () => h.click(i);
      b.onDblClick = () => h.dblClick(i);
      b.onMouseMove = () => {
        this.hover = i;
      };
      this.buttons.push(b);
      this.icons.push(new IconSprite(loader, this.view));
      setText(uiText(this.view, 0xffffff, 10), String(i + 1), b.screenX() + 13 + 8, b.screenY() + 19);
    }
  }

  update(): void {
    this.buttons.forEach((b, i) => {
      const it = this.inv.bag[i];
      this.icons[i].show(ITEMS_LIB, it ? it.looks : null, (f) => centred(b.screenRect(), f.width, f.height));
    });
  }
}
