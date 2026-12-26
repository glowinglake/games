// NPC merchant dialog DMerchantDlg (MirClient/FState.pas:1375-1384 layout, 4887-4904 ShowMDlg,
// 4969-4983 CloseMDlg, 4996-5075 DMerchantDlgDirectPaint, 5312-5358 click & LastestClickTime guard):
// Prguse[384] at (0, 0), close button Prguse[371] at (399, 1), \-split lines at (30, 18) + row * 16,
// white plain text and underlined yellow <caption/@cmd> links (red while pressed).
import { Container, Graphics, Sprite, Text, type TextStyleOptions } from 'pixi.js';
import { parseDialogLines } from '@mir2/shared/game/shop';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, UI_FONT } from './iconSprite';
import {
  CLOSE_BUTTON, MERCHANT_BG, MERCHANT_CLOSE, MERCHANT_TEXT, MERCHANT_WINDOW, PRGUSE,
} from './uiLayout';
import { Button, Control, type UiRect } from './widgets';

const WHITE = 0xffffff;
const YELLOW = 0xffff00;
const LINK_DOWN_RED = 0xff3333;
const CLICK_THROTTLE_MS = 5000;

const PLAIN_STYLE: TextStyleOptions = { ...UI_FONT, fill: WHITE, stroke: { color: 0x000000, width: 2 } };
const LINK_STYLE: TextStyleOptions = { ...UI_FONT, fill: YELLOW, stroke: { color: 0x000000, width: 2 } };

export interface MerchantHandlers {
  onSelect?: (npcId: number, cmd: string) => void;
  onClose?: () => void;
  now?: () => number;
}

export interface MerchantLink {
  index: number;
  text: string;
  cmd: string;
  button: Button;
  rect: UiRect;
}

export interface MerchantState {
  npcId: number;
  npcName: string;
  text: string;
}

export interface MerchantDebugState extends MerchantState {
  open: boolean;
  links: { name: string; text: string; cmd: string }[];
}

interface LinkVisual extends MerchantLink {
  labelText: Text;
  underline: Graphics;
  w: number;
  color: number;
}

function estimateTextWidth(text: string): number {
  let w = 0;
  for (const ch of text) {
    w += ch.charCodeAt(0) <= 0x7f ? 7 : 12;
  }
  return w;
}

function measureSegmentWidth(text: string, pixiText: Text): number {
  if (typeof document !== 'undefined') {
    const w = Math.ceil(pixiText.width);
    if (w > 0 || text.length === 0) return w;
  }
  return estimateTextWidth(text);
}

function drawUnderline(g: Graphics, x: number, y: number, w: number, color: number): void {
  g.clear();
  if (w <= 0) return;
  g.moveTo(x, y).lineTo(x + w, y).stroke({ color, width: 1 });
}

export class MerchantDlg {
  readonly view = new Container();
  readonly control = new Control('merchant', MERCHANT_WINDOW.x, MERCHANT_WINDOW.y, MERCHANT_WINDOW.w, MERCHANT_WINDOW.h);
  readonly closeButton: Button;
  private readonly closeSprite = new Sprite();
  private readonly textLayer = new Container();
  private readonly linkEntries: LinkVisual[] = [];
  private readonly now: () => number;
  private npcId = 0;
  private npcName = '';
  private rawText = '';
  private lockUntil = 0;
  private activeOnSelect?: (npcId: number, cmd: string) => void;
  private activeOnClose?: () => void;

  constructor(loader: LibraryLoader, private readonly handlers: MerchantHandlers = {}) {
    this.now = handlers.now ?? (() => Date.now());
    this.control.visible = false;

    new IconSprite(loader, this.view).show(PRGUSE, MERCHANT_BG, () => ({ x: 0, y: 0 }));
    this.view.addChild(this.textLayer);

    this.closeButton = this.control.add(
      new Button('merchant-close', MERCHANT_CLOSE.x, MERCHANT_CLOSE.y, MERCHANT_CLOSE.w, MERCHANT_CLOSE.h),
    );
    this.closeButton.onClick = () => this.close();
    this.closeSprite.position.set(MERCHANT_CLOSE.x, MERCHANT_CLOSE.y);
    this.closeSprite.visible = false;
    this.view.addChild(this.closeSprite);
    void loader.frame(PRGUSE, CLOSE_BUTTON).then((f) => {
      if (f && !this.closeSprite.destroyed) this.closeSprite.texture = f.texture;
    });
  }

  get links(): readonly MerchantLink[] {
    return this.linkEntries;
  }

  /** ShowMDlg (FState.pas:4887-4904): opens or updates the dialog text and resets the click throttle. */
  open(
    npcId: number,
    npcName: string,
    text: string,
    onSelect?: (npcId: number, cmd: string) => void,
    onClose?: () => void,
  ): void {
    this.npcId = npcId;
    this.npcName = npcName;
    this.rawText = text;
    this.activeOnSelect = onSelect ?? this.handlers.onSelect;
    this.activeOnClose = onClose ?? this.handlers.onClose;
    this.unlock();
    this.rebuildContent(text);
    this.control.visible = true;
  }

  /** CloseMDlg (FState.pas:4969-4983). */
  close(): void {
    const wasOpen = this.control.visible;
    this.control.visible = false;
    this.npcId = 0;
    this.npcName = '';
    this.rawText = '';
    this.clearContent();
    const onClose = this.activeOnClose ?? this.handlers.onClose;
    this.activeOnSelect = undefined;
    this.activeOnClose = undefined;
    if (wasOpen) onClose?.();
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  current(): MerchantState | null {
    return this.control.visible ? { npcId: this.npcId, npcName: this.npcName, text: this.rawText } : null;
  }

  debugState(): MerchantDebugState {
    return {
      open: this.control.visible,
      npcId: this.npcId,
      npcName: this.npcName,
      text: this.rawText,
      links: this.linkEntries.map((l) => ({ name: l.button.name, text: l.text, cmd: l.cmd })),
    };
  }

  /** Clears the 5000ms LastestClickTime guard after a server answer arrives. */
  unlock(): void {
    this.lockUntil = 0;
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    this.closeSprite.visible = this.closeButton.downed;

    const canPress = this.now() >= this.lockUntil;
    for (const entry of this.linkEntries) {
      const color = entry.button.downed && canPress ? LINK_DOWN_RED : YELLOW;
      if (color !== entry.color) {
        entry.color = color;
        entry.labelText.style.fill = color;
        drawUnderline(entry.underline, entry.rect.x, entry.rect.y + 13, entry.w, color);
      }
    }
  }

  private clearContent(): void {
    this.linkEntries.length = 0;
    this.control.children.length = 0;
    this.control.add(this.closeButton);
    for (const child of this.textLayer.removeChildren()) {
      child.destroy();
    }
  }

  private rebuildContent(raw: string): void {
    this.clearContent();
    const lines = parseDialogLines(raw);
    const cmdCounts = new Map<string, number>();
    for (const row of lines) {
      for (const seg of row) {
        if (seg.cmd !== null && seg.cmd !== '') {
          cmdCounts.set(seg.cmd, (cmdCounts.get(seg.cmd) ?? 0) + 1);
        }
      }
    }

    // Keep closeButton at the end of control.children so [X] always wins hit-testing over row-0 text.
    this.control.children.length = 0;
    let linkIdx = 0;
    for (let r = 0; r < lines.length; r++) {
      let cx = 0;
      const y = MERCHANT_TEXT.y + r * MERCHANT_TEXT.lineH;
      for (const seg of lines[r]) {
        const t = new Text({ text: seg.text, style: seg.cmd !== null ? LINK_STYLE : PLAIN_STYLE });
        const w = measureSegmentWidth(seg.text, t);
        const x = MERCHANT_TEXT.x + cx;
        t.position.set(x, y);
        this.textLayer.addChild(t);

        if (seg.cmd !== null) {
          const cmd = seg.cmd;
          const idx = linkIdx++;
          const unique = cmd !== '' && cmdCounts.get(cmd) === 1;
          const name = unique ? `merchant-cmd-${cmd}` : `merchant-link-${idx}`;
          const rect: UiRect = { x, y, w: Math.max(w, 8), h: MERCHANT_TEXT.lineH };
          const btn = this.control.add(new Button(name, rect.x, rect.y, rect.w, rect.h));
          btn.onClick = () => {
            if (this.now() < this.lockUntil) return;
            this.lockUntil = this.now() + CLICK_THROTTLE_MS;
            this.activeOnSelect?.(this.npcId, cmd);
          };
          const underline = new Graphics();
          drawUnderline(underline, x, y + 13, w, YELLOW);
          this.textLayer.addChild(underline);
          this.linkEntries.push({ index: idx, text: seg.text, cmd, button: btn, rect, labelText: t, underline, w, color: YELLOW });
        }
        cx += w;
      }
    }
    this.control.add(this.closeButton);
  }
}
