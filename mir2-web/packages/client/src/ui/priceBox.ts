// Not Delphi: the market 寄售 price box. Built from the game's own message box (DMessageDlg with an edit, FState.pas):
// panel Prguse[360] at MSGBOX, OK Prguse[361] / Cancel Prguse[365] (pressed = +1) placed by msgBoxButtons('okCancel'),
// white outlined text lines, and the Delphi edit look (`.mir-edit`) for the number. Enter = OK, Escape = Cancel.
import { Container, Sprite, type Text } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { setText, uiText } from './iconSprite';
import { MSGBOX } from './introLayout';
import { msgBoxButtons, msgBoxLines } from './msgBox';
import type { Overlay } from './overlay';
import { PRGUSE } from './uiLayout';
import { Button, Control } from './widgets';

/** '1000000', '1,000,000' and '100万' are 1 000 000; anything else (or below 1) is null. */
export function parsePrice(raw: string): number | null {
  const t = raw.trim().replace(/[,，\s]/g, '');
  const m = /^(\d+(?:\.\d+)?)(万)?$/.exec(t);
  if (!m) return null;
  const v = Math.round(Number(m[1]) * (m[2] ? 10_000 : 1));
  return Number.isSafeInteger(v) && v >= 1 ? v : null;
}

const INPUT = { x: MSGBOX.text.x, y: MSGBOX.text.y + MSGBOX.text.pitch * 3, w: 180 };

export class PriceBox {
  readonly view = new Container();
  readonly control = new Control('price-box', MSGBOX.panel.x, MSGBOX.panel.y, MSGBOX.panel.w, MSGBOX.panel.h);
  private readonly lines: Text[] = [];
  private readonly arts: { button: Button; pressed: Sprite }[] = [];
  private input: HTMLInputElement | null = null;
  private done: ((v: number | null) => void) | null = null;

  constructor(loader: LibraryLoader, private readonly overlay: Overlay) {
    this.control.visible = false;
    const panel = new Sprite();
    this.view.addChild(panel);
    void loader.frame(PRGUSE, MSGBOX.panel.frame).then((f) => {
      if (f && !panel.destroyed) panel.texture = f.texture;
    });
    for (let i = 0; i < 3; i++) this.lines.push(uiText(this.view, 0xffffff));
    for (const mb of msgBoxButtons('okCancel')) {
      const x = mb.x - MSGBOX.panel.x;
      const y = mb.y - MSGBOX.panel.y;
      const b = this.control.add(new Button(`price-${mb.result}`, x, y, mb.w, mb.h));
      b.onClick = () => this.finish(mb.result === 'ok');
      const normal = new Sprite();
      const pressed = new Sprite();
      normal.position.set(x, y);
      pressed.position.set(x, y);
      pressed.visible = false;
      this.view.addChild(normal, pressed);
      void loader.frame(PRGUSE, mb.frame).then((f) => {
        if (f && !normal.destroyed) normal.texture = f.texture;
      });
      void loader.frame(PRGUSE, mb.pressedFrame).then((f) => {
        if (f && !pressed.destroyed) pressed.texture = f.texture;
      });
      this.arts.push({ button: b, pressed });
    }
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  /** Asks for a price; resolves with it, or null (Cancel, Escape, or a box opened over this one). */
  ask(text: string, value: number): Promise<number | null> {
    this.finish(false);
    msgBoxLines(text).slice(0, this.lines.length).forEach((l, i) => {
      setText(this.lines[i], l, MSGBOX.text.x, MSGBOX.text.y + MSGBOX.text.pitch * i, 0xffffff);
    });
    for (let i = msgBoxLines(text).length; i < this.lines.length; i++) this.lines[i].text = '';
    const el = this.overlay.input('price-input', MSGBOX.panel.x + INPUT.x, MSGBOX.panel.y + INPUT.y, INPUT.w, { maxLength: 12, mir: true });
    el.value = String(value);
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') this.finish(true);
      else if (e.key === 'Escape') this.finish(false);
    });
    this.input = el;
    this.control.visible = true;
    queueMicrotask(() => {
      el.focus();
      el.select();
    });
    return new Promise((resolve) => {
      this.done = resolve;
    });
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    for (const a of this.arts) a.pressed.visible = a.button.downed;
  }

  private finish(ok: boolean): void {
    const done = this.done;
    const raw = this.input?.value ?? '';
    this.input?.remove();
    this.input = null;
    this.done = null;
    this.control.visible = false;
    if (!done) return;
    if (!ok) {
      done(null);
      return;
    }
    done(parsePrice(raw));
  }
}
