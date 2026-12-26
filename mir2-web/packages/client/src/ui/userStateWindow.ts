// The other player's equipment window DUserState1 (MirClient/FState.pas:1162-1215 layout, 6077-6200 DUserState1DirectPaint,
// 6218-6283 hover and close). Ctrl + right-click on a living player asks the server (CM_QUERYUSERSTATE); SM_SENDUSERSTATE
// opens this window. It uses the art and slots of DStateWin page 0: Prguse 370 frame, 376/377 doll, StateItem looks,
// the name in the player's name colour, the guild and rank name, and the item hint at (37, 272) for the slot under the
// mouse. No stats: Delphi sends only the look, the name, the guild and the worn items.
import { Container, Sprite, type Text } from 'pixi.js';
import { dressOf, sexOfDress } from '@mir2/shared/game/feature';
import type { ClientItem, UserStateBody } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, setText, uiText } from './iconSprite';
import { itemHint, type HintSelf } from './itemHint';
import { mirRgb } from './palette';
import {
  centred, CLOSE_BUTTON, DOLL_FEMALE, DOLL_HAIR, DOLL_MALE, DOLL_ORIGIN, nameX, PRGUSE, STATE_BG, STATE_CLOSE,
  STATE_HINT, STATE_ITEM_LIB, STATE_NAME, STATE_PAGE_ORIGIN, STATE_SLOTS, STATE_WINDOW,
} from './uiLayout';
import { Button, Control } from './widgets';

const SILVER = 0xc0c0c0;
const RED = 0xff0000;
/** FState.pas:6190: the guild + rank line, centred in the 168 px inner frame 40 px from the left, at y 55. */
const GUILD_LINE = { x: 40, w: 168, y: 55 };
const textWidth = (t: Text): number => (typeof document === 'undefined' ? 0 : t.width);

/** e2e: the open DUserState1 window. */
export interface DebugUserState {
  name: string;
  guild: string;
  /** The names of the worn items by slot (null = empty). */
  items: (string | null)[];
}

export class UserStateWindow {
  readonly view = new Container();
  readonly control = new Control('user-state', STATE_WINDOW.x, STATE_WINDOW.y, STATE_WINDOW.w, STATE_WINDOW.h);
  /** g_MouseUserStateItem: the worn slot under the mouse, -1 = none. */
  hover = -1;
  private state: UserStateBody | null = null;
  private readonly use: (ClientItem | null)[] = [];
  private readonly slotRects = new Map<number, { x: number; y: number; w: number; h: number }>();
  private readonly dollBg: IconSprite;
  private readonly hair: IconSprite;
  private readonly dollLayers: IconSprite[];
  private readonly jewels = new Map<number, IconSprite>();
  private readonly closeButton: Button;
  private readonly closeDown = new Sprite();
  private readonly nameText: Text;
  private readonly guildText: Text;
  private readonly hintName: Text;
  private readonly hint1: Text;
  private readonly hint2: Text;
  private readonly hint3: Text;

  constructor(loader: LibraryLoader) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, STATE_BG, () => ({ x: 0, y: 0 }));
    this.dollBg = new IconSprite(loader, this.view);
    this.hair = new IconSprite(loader, this.view);
    // Dress, weapon, helmet in this order (FState.pas:6120-6145).
    this.dollLayers = [new IconSprite(loader, this.view), new IconSprite(loader, this.view), new IconSprite(loader, this.view)];
    for (const s of STATE_SLOTS) {
      const b = this.control.add(new Button(`user-state-slot-${s.slot}`, s.rect.x, s.rect.y, s.rect.w, s.rect.h));
      b.onMouseMove = () => {
        this.hover = s.slot;
      };
      this.slotRects.set(s.slot, s.rect);
      if (!s.onDoll) this.jewels.set(s.slot, new IconSprite(loader, this.view));
    }
    // DUserState1MouseMove clears the hover; the slot buttons set it again.
    this.control.onMouseMove = () => {
      this.hover = -1;
    };
    this.closeButton = this.control.add(new Button('user-state-close', STATE_CLOSE.x, STATE_CLOSE.y, STATE_CLOSE.w, STATE_CLOSE.h));
    this.closeButton.onClick = () => this.close();
    this.closeDown.position.set(STATE_CLOSE.x, STATE_CLOSE.y);
    this.closeDown.visible = false;
    this.view.addChild(this.closeDown);
    void loader.frame(PRGUSE, CLOSE_BUTTON).then((f) => {
      if (f && !this.closeDown.destroyed) this.closeDown.texture = f.texture;
    });
    this.nameText = uiText(this.view);
    this.guildText = uiText(this.view, SILVER);
    this.hintName = uiText(this.view, 0xffff00);
    this.hint1 = uiText(this.view);
    this.hint2 = uiText(this.view);
    this.hint3 = uiText(this.view);
  }

  /** OpenUserState (FState.pas:1877-1882): keep the state and show the window. */
  open(s: UserStateBody): void {
    this.state = s;
    this.use.length = 0;
    for (const u of s.useItems) this.use[u.slot] = u.item;
    this.hover = -1;
    this.control.visible = true;
  }

  /** DCloseUS1Click. */
  close(): void {
    this.control.visible = false;
    this.hover = -1;
  }

  /** The state on show (tests). */
  get shown(): UserStateBody | null {
    return this.control.visible ? this.state : null;
  }

  debugState(): DebugUserState | null {
    const s = this.shown;
    if (!s) return null;
    const items: (string | null)[] = [];
    for (let i = 0; i < 13; i++) items.push(this.use[i]?.name ?? null);
    return { name: s.name, guild: s.guildName, items };
  }

  update(me: HintSelf): void {
    this.view.visible = this.control.visible && this.state !== null;
    const s = this.state;
    if (!this.view.visible || !s) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    this.closeDown.visible = this.closeButton.downed;
    const sex = sexOfDress(dressOf(s.feature));
    const O = STATE_PAGE_ORIGIN;
    this.dollBg.show(PRGUSE, sex === 1 ? DOLL_FEMALE : DOLL_MALE, () => O);
    const D = DOLL_ORIGIN;
    const atOffset = (f: { offX: number; offY: number }): { x: number; y: number } => ({ x: D.x + f.offX, y: D.y + f.offY });
    this.hair.show(PRGUSE, DOLL_HAIR[sex === 1 ? 1 : 0], atOffset);
    [0, 1, 4].forEach((slot, i) => {
      const it = this.use[slot];
      this.dollLayers[i].show(STATE_ITEM_LIB, it ? it.looks : null, atOffset);
    });
    for (const [slot, icon] of this.jewels) {
      const it = this.use[slot];
      const r = this.slotRects.get(slot)!;
      icon.show(STATE_ITEM_LIB, it ? it.looks : null, (f) => centred(r, f.width, f.height));
    }
    setText(this.nameText, s.name, 0, STATE_NAME.y, mirRgb(s.nameColor));
    this.nameText.x = nameX(textWidth(this.nameText));
    const guild = s.guildName === '' ? '' : `${s.guildName} ${s.rankName}`;
    setText(this.guildText, guild, 0, GUILD_LINE.y, SILVER);
    this.guildText.x = GUILD_LINE.x + Math.floor((GUILD_LINE.w - textWidth(this.guildText)) / 2);
    this.drawHint(me);
  }

  /** FState.pas:6151-6172: the hint of g_MouseUserStateItem at (37, 272), white, red when Dura = 0. */
  private drawHint(me: HintSelf): void {
    const it = this.hover >= 0 ? this.use[this.hover] ?? null : null;
    const texts = [this.hintName, this.hint1, this.hint2, this.hint3];
    for (const t of texts) t.visible = it !== null;
    if (!it) return;
    const h = itemHint(it, me);
    const color = it.dura === 0 ? RED : 0xffffff;
    const H = STATE_HINT;
    setText(this.hintName, h.name, H.x, H.y);
    setText(this.hint1, h.line1, H.x + textWidth(this.hintName), H.y, color);
    setText(this.hint2, h.line2, H.x, H.y + H.line, color);
    setText(this.hint3, h.line3, H.x, H.y + 2 * H.line, color);
  }
}
