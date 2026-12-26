// Pixi helper for the intro scenes (login, select): Delphi panels, pressed-art buttons, edit boxes and the message box.
// Panels and buttons use the existing UiManager / Button (ui/widgets.ts: capture on mouse-down, click on mouse-up inside).
// The normal button art is part of the panel; the button frame is drawn only while the button is down (facts 0.5).
// UI frames are drawn at the exact (x, y), without the atlas offsets (facts 0.3).
import { Container, Sprite, Text } from 'pixi.js';
import type { GameApp } from '../game/gameApp';
import { MSGBOX, type IntroButton, type IntroEdit, type Rect } from './introLayout';
import { editShown, msgBoxButtons, msgBoxKey, msgBoxLines, type MsgButtons, type MsgResult } from './msgBox';
import { Button, Control, UiManager, type UiRect } from './widgets';

const PRGUSE = 'prguse';

/** A panel: a control with a rectangle (its children are panel-relative), a draw layer and the edit boxes on it. */
export class IntroGroup {
  readonly layer = new Container();
  readonly edits: HTMLInputElement[] = [];
  private shownFlag = true;

  constructor(private readonly owner: IntroUi, readonly control: Control) {}

  get visible(): boolean {
    return this.shownFlag;
  }

  /** Shows or hides the panel: its art, its buttons and its edit boxes. */
  set visible(v: boolean) {
    this.shownFlag = v;
    this.control.visible = v;
    this.layer.visible = v;
    this.owner.refresh();
  }
}

interface ButtonArt {
  button: Button;
  pressed: Sprite;
  /** Message box buttons draw the normal art always; panel buttons draw nothing while up. */
  normal: Sprite | null;
  selected: Sprite | null;
  isSelected: boolean;
}

export class IntroUi {
  readonly layer = new Container();
  readonly ui = new UiManager();
  /** Always visible group at (0,0), the default parent of buttons and edits. */
  readonly root: IntroGroup;
  private readonly modalUi = new UiManager();
  private readonly groups: IntroGroup[] = [];
  private readonly arts: ButtonArt[] = [];
  private readonly modalArts: ButtonArt[] = [];
  private readonly inputs: HTMLInputElement[] = [];
  private readonly pending: Promise<unknown>[] = [];
  private msg: { kind: MsgButtons; text: string; layer: Container; resolve: (r: MsgResult) => void } | null = null;
  private msgQueue: Promise<unknown> = Promise.resolve();
  private unbind: (() => void) | null = null;

  constructor(private readonly app: GameApp) {
    this.app.pixi.stage.addChild(this.layer);
    // 0x0: a full-screen root would hit itself, and a click on it brings it to the front over the dialogs (UiManager.mouseDown).
    this.root = this.group('intro-root', { x: 0, y: 0, w: 0, h: 0 });
  }

  /** A panel of `rect` size at its screen position. Add controls to it with panel-relative coordinates. */
  group(name: string, rect: Rect): IntroGroup {
    const control = this.ui.add(new Control(name, rect.x, rect.y, rect.w, rect.h));
    const g = new IntroGroup(this, control);
    this.layer.addChild(g.layer);
    this.groups.push(g);
    return g;
  }

  /** Draws library frame `frame` at (x, y), no offset (facts 0.3). Returns at once; the texture arrives later (`ready()`). */
  panel(frame: number, x: number, y: number, parent: IntroGroup | Container = this.root, lib = PRGUSE): Sprite {
    const s = new Sprite();
    s.position.set(x, y);
    (parent instanceof IntroGroup ? parent.layer : parent).addChild(s);
    this.load(s, lib, frame);
    return s;
  }

  /** Resolves when all frames asked so far are loaded. */
  async ready(): Promise<void> {
    while (this.pending.length > 0) await Promise.all([...this.pending]);
  }

  /**
   * A button of a panel (`b` is panel-relative). Its pressed art (`b.frame`) shows only while it is held down; the
   * click fires on mouse-up inside it (facts 5.1). `selectedFrame` (create dialog job/sex) shows while selected and up.
   */
  button(b: IntroButton & { selectedFrame?: number }, onClick: () => void, group: IntroGroup = this.root): Button {
    const c = group.control.add(new Button(b.name, b.x, b.y, b.w, b.h));
    c.onClick = onClick;
    const sx = c.screenX();
    const sy = c.screenY();
    const pressed = this.sprite(group.layer, PRGUSE, b.frame, sx, sy);
    const selected = b.selectedFrame !== undefined ? this.sprite(group.layer, PRGUSE, b.selectedFrame, sx, sy) : null;
    this.arts.push({ button: c, pressed, normal: null, selected, isSelected: false });
    this.sync();
    return c;
  }

  /**
   * Not Delphi (select screen pages): a button drawn as outlined text centred in `b` (no library art). Returns the button
   * and its text; hide both to hide it.
   */
  textButton(b: Omit<IntroButton, 'frame'> & { label: string }, onClick: () => void, group: IntroGroup = this.root): { button: Button; text: Text } {
    const c = group.control.add(new Button(b.name, b.x, b.y, b.w, b.h));
    c.onClick = onClick;
    const t = this.text(b.label, 0, 0, 0xffffff, group.layer);
    t.style.fontSize = 14;
    t.position.set(Math.round(c.screenX() + (b.w - t.width) / 2), Math.round(c.screenY() + (b.h - t.height) / 2));
    return { button: c, text: t };
  }

  /** Marks a job/sex button as the current choice (draws its `selectedFrame` while it is not pressed). */
  setSelected(name: string, on: boolean): void {
    for (const a of this.arts) if (a.button.name === name) a.isSelected = on; // the create dialog has one set per slot
    this.sync();
  }

  /** HTML <input> on the Delphi edit rect (screen coordinates), id = `e.name`. Hidden with its group and while a box is open. */
  edit(e: IntroEdit, group: IntroGroup = this.root): HTMLInputElement {
    const el = this.app.overlay.input(e.name, e.x, e.y, e.w, { password: e.password, maxLength: e.maxLength, mir: true });
    el.style.height = `${e.h}px`;
    group.edits.push(el);
    this.inputs.push(el);
    this.refresh();
    return el;
  }

  /** Text with a 1 px black outline (facts 2.5), white by default. */
  text(s: string, x: number, y: number, color = 0xffffff, parent: Container = this.layer): Text {
    const t = new Text({
      text: s,
      style: { fontFamily: 'SimSun, monospace', fontSize: 12, fill: color, stroke: { color: 0x000000, width: 2, join: 'round' } },
    });
    t.position.set(x, y);
    parent.addChild(t);
    return t;
  }

  /**
   * Modal message box (facts 4). Boxes queue: a second call waits until the first is closed. While one is open all
   * edits are hidden and the other controls get no input; Enter / Escape follow `msgBoxKey`.
   */
  message(text: string, kind: MsgButtons = 'ok'): Promise<MsgResult> {
    const run = (): Promise<MsgResult> => new Promise<MsgResult>((resolve) => this.openMessage(text, kind, resolve));
    const p = this.msgQueue.then(run);
    this.msgQueue = p;
    return p;
  }

  /** Text of the open message box (lines joined by newline), or null. */
  messageText(): string | null {
    return this.msg ? this.msg.text : null;
  }

  /** Screen rect of a named shown control (message box buttons while a box is open), else null. */
  rect(name: string): UiRect | null {
    const ui = this.msg ? this.modalUi : this.ui;
    for (const w of ui.windows) {
      const c = w.find(name);
      if (c && c.shown()) return c.screenRect();
    }
    return null;
  }

  /** Pointer events on the canvas go to the UiManager (the modal one while a box is open); Enter / Escape close the box. */
  bindInput(): void {
    if (this.unbind) return;
    const canvas = this.app.pixi.canvas;
    const toGame = (e: PointerEvent): { x: number; y: number } => {
      const r = canvas.getBoundingClientRect();
      return { x: ((e.clientX - r.left) * 800) / r.width, y: ((e.clientY - r.top) * 600) / r.height };
    };
    const target = (): UiManager => (this.msg ? this.modalUi : this.ui);
    const down = (e: PointerEvent): void => {
      e.preventDefault();
      const p = toGame(e);
      target().mouseDown(p.x, p.y, e.button, e.ctrlKey, e.shiftKey);
      this.sync();
    };
    const move = (e: PointerEvent): void => {
      const p = toGame(e);
      target().mouseMove(p.x, p.y, e.buttons, e.ctrlKey, e.shiftKey);
      this.sync();
    };
    const up = (e: PointerEvent): void => {
      const p = toGame(e);
      target().mouseUp(p.x, p.y, e.button, e.ctrlKey, e.shiftKey);
      this.sync();
    };
    const key = (e: KeyboardEvent): void => {
      if (!this.msg || (e.key !== 'Enter' && e.key !== 'Escape')) return;
      e.preventDefault();
      e.stopPropagation();
      const r = msgBoxKey(this.msg.kind, e.key);
      if (r) this.closeMessage(r);
    };
    canvas.addEventListener('pointerdown', down);
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
    window.addEventListener('keydown', key, true);
    this.unbind = () => {
      canvas.removeEventListener('pointerdown', down);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      window.removeEventListener('keydown', key, true);
    };
  }

  destroy(): void {
    this.unbind?.();
    this.unbind = null;
    const open = this.msg;
    this.msg = null;
    this.msgQueue = Promise.resolve();
    open?.resolve('cancel');
    for (const el of this.inputs) el.remove();
    this.inputs.length = 0;
    this.layer.destroy({ children: true });
  }

  /** Applies group visibility and the modal state to the edit boxes. */
  refresh(): void {
    for (const g of this.groups) for (const el of g.edits) el.style.display = editShown(g.visible, this.msg !== null) ? '' : 'none';
    this.sync();
  }

  /** Pressed / normal / selected art follow the button state. */
  private sync(): void {
    for (const a of [...this.arts, ...this.modalArts]) {
      const shown = a.button.shown();
      const down = shown && a.button.downed;
      a.pressed.visible = down;
      if (a.normal) a.normal.visible = shown && !down;
      if (a.selected) a.selected.visible = shown && !down && a.isSelected;
    }
  }

  private load(s: Sprite, lib: string, frame: number): void {
    const p: Promise<unknown> = this.app.loader
      .frame(lib, frame)
      .then((f) => {
        if (f && !s.destroyed) s.texture = f.texture;
      })
      .catch(() => {})
      .finally(() => {
        const i = this.pending.indexOf(p);
        if (i >= 0) this.pending.splice(i, 1);
      });
    this.pending.push(p);
  }

  private sprite(parent: Container, lib: string, frame: number, x: number, y: number): Sprite {
    const s = new Sprite();
    s.position.set(x, y);
    s.visible = false;
    parent.addChild(s);
    this.load(s, lib, frame);
    return s;
  }

  private openMessage(text: string, kind: MsgButtons, resolve: (r: MsgResult) => void): void {
    this.ui.mouseUp(-1000, -1000, 0); // drop a mouse capture left on a scene button
    const layer = new Container();
    this.layer.addChild(layer);
    this.panel(MSGBOX.panel.frame, MSGBOX.panel.x, MSGBOX.panel.y, layer);
    const lines = msgBoxLines(text);
    lines.forEach((line, i) => {
      if (line !== '') this.text(line, MSGBOX.panel.x + MSGBOX.text.x, MSGBOX.panel.y + MSGBOX.text.y + MSGBOX.text.pitch * i, 0xffffff, layer);
    });
    const win = this.modalUi.add(new Control('msg', 0, 0, 800, 600));
    for (const mb of msgBoxButtons(kind)) {
      const c = win.add(new Button(mb.name, mb.x, mb.y, mb.w, mb.h));
      c.onClick = () => this.closeMessage(mb.result);
      const normal = this.sprite(layer, PRGUSE, mb.frame, mb.x, mb.y);
      const pressed = this.sprite(layer, PRGUSE, mb.pressedFrame, mb.x, mb.y);
      this.modalArts.push({ button: c, pressed, normal, selected: null, isSelected: false });
    }
    this.msg = { kind, text: lines.join('\n'), layer, resolve };
    this.refresh();
  }

  private closeMessage(result: MsgResult): void {
    const m = this.msg;
    if (!m) return;
    this.msg = null;
    this.modalUi.windows.length = 0;
    this.modalUi.mouseUp(-1000, -1000, 0);
    this.modalArts.length = 0;
    m.layer.destroy({ children: true });
    this.refresh();
    m.resolve(result);
  }
}
