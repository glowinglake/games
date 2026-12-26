// Character select scene on the canvas (IntroScn.pas TSelectChrScene, FState.pas DSelectChr / DCreateChr; M7 facts
// sections 2-4): background Prguse[65], the two `chrsel` figures (SelectFigure), the text under them, the pressed-art
// buttons, the create dialog Prguse[73] and the message box. Protocol handling is unchanged since M1.
// Not Delphi (user decision 2026-12-05): 4 characters per account on 2 pages of 2. The two pedestals show the page's
// characters; ◀ ▶ switch the page (SELECT_PAGES). Character i is on page i / 2, pedestal i % 2.
import { Container, Sprite, type Text, type Texture } from 'pixi.js';
import { CREATE_HAIR_STYLES } from '@mir2/shared/game/feature';
import { CHARACTERS_PER_PAGE, isValidCharName, MAX_CHARACTERS_PER_ACCOUNT } from '@mir2/shared/game/rules';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_DELCHR, CM_NEWCHR, CM_QUERYCHR, CM_SELCHR, SM_DELCHR_FAIL, SM_DELCHR_SUCCESS, SM_LOGON, SM_NEWCHR_FAIL,
  SM_NEWCHR_SUCCESS, SM_NEWMAP, SM_QUERYCHR, SM_STARTFAIL,
} from '@mir2/shared/protocol/idents';
import { decodeCharList, decodeString, encodeNewChar, encodeString, type CharSummary } from '@mir2/shared/protocol/messages';
import type { DebugIntroChar, DebugRect, GameApp, Scene } from '../game/gameApp';
import { CREATE, createNameEditRect, SELECT, SELECT_PAGES } from '../ui/introLayout';
import { IntroUi, type IntroGroup } from '../ui/introUi';
import { DARK_START, MELT_FRAMES, SelectFigure } from '../ui/selectFigure';
import { PlayScene } from './playScene';

/** ClMain.pas:4336-4344: texts for SM_NEWCHR_FAIL codes. */
const NEWCHR_FAIL_TEXT: Record<number, string> = {
  0: 'The name is too short or has characters that are not allowed.',
  2: 'This name is already used.',
  3: 'You can make four characters only.',
  4: 'Server error. Try again.',
};
const CHRSEL = 'chrsel';
const SERVER_NAME = 'mir2-web';
const EFFECT_FRAMES = 14; // EFFECTFRAME (IntroScn.pas:15): chrsel 4..17

/** Pedestal (0 left, 1 right) of character index `i`, and its page. */
const pedestalOf = (i: number): 0 | 1 => (i % CHARACTERS_PER_PAGE) as 0 | 1;
const pageOf = (i: number): number => Math.floor(i / CHARACTERS_PER_PAGE);

/** Sprites of one pedestal's figure and its light effect. */
interface Slot {
  figure: SelectFigure | null;
  body: Sprite;
  effect: Sprite;
}

export class SelectScene implements Scene {
  readonly name = 'select';
  private selected: number;
  private intro!: IntroUi;
  private slots: Slot[] = [];
  private textLayer = new Container();
  private createGroups: IntroGroup[] = [];
  private nameGroup!: IntroGroup;
  private nameEdit!: HTMLInputElement;
  /** Character index (0-3) the create dialog is open for, or null. */
  private creating: number | null = null;
  /** The page shown (0 = characters 1-2, 1 = characters 3-4). */
  private page = 0;
  private pageUi!: { prev: { button: { visible: boolean }; text: Text }; next: { button: { visible: boolean }; text: Text } };
  private createJob = 0;
  private createSex = 0;
  private pendingMap: string | null = null;
  /** A request is out and unanswered (start, create, delete): no second one (like the login scene). */
  private busy = false;
  private readonly textures = new Map<number, Texture>();
  private readonly requested = new Set<number>();
  private tick: (() => void) | null = null;
  private left = false;

  constructor(private readonly app: GameApp, private chars: CharSummary[]) {
    this.selected = Math.max(0, chars.findIndex((c) => c.selected));
    this.page = pageOf(this.selected);
  }

  /** The character index on pedestal `p` of the page shown. */
  private idx(p: number): number {
    return this.page * CHARACTERS_PER_PAGE + p;
  }

  /** Pages with a character (at least 1); the page of an open create dialog counts too. */
  private pageCount(): number {
    const n = Math.max(this.chars.length, this.creating !== null ? this.creating + 1 : 0);
    return Math.max(1, Math.ceil(n / CHARACTERS_PER_PAGE));
  }

  async enter(): Promise<void> {
    const ui = (this.intro = new IntroUi(this.app));
    ui.panel(SELECT.panel.frame, 0, 0);
    const figures = new Container();
    ui.layer.addChild(figures, this.textLayer);
    this.slots = [0, 1].map(() => {
      const body = new Sprite();
      const effect = new Sprite();
      effect.blendMode = 'add'; // DrawBlend(..., 1): INFERRED additive (facts 7)
      body.visible = effect.visible = false;
      figures.addChild(body, effect);
      return { figure: null, body, effect };
    });

    const main = ui.group('select', { x: 0, y: 0, w: 0, h: 0 }); // 0x0: see IntroUi (a click must not raise a full-screen window over the dialog)
    const [bSel0, bSel1, bStart, bNew, bDel, bExit] = SELECT.buttons;
    ui.button(bSel0, () => this.pick(0), main);
    ui.button(bSel1, () => this.pick(1), main);
    ui.button(bStart, () => this.start(), main);
    ui.button(bNew, () => this.openCreate(), main);
    ui.button(bDel, () => this.remove(), main);
    ui.button(bExit, () => void this.exit(), main);
    this.pageUi = {
      prev: ui.textButton(SELECT_PAGES.prev, () => this.turnPage(-1), main),
      next: ui.textButton(SELECT_PAGES.next, () => this.turnPage(1), main),
    };

    // One create dialog per slot (the panel sits on the side opposite the figure); the name edit is shared and moves.
    this.createGroups = ([0, 1] as const).map((slot) => {
      const pos = CREATE.panelPos[slot];
      const g = ui.group(`create-${slot}`, { x: pos.x, y: pos.y, w: CREATE.panel.w, h: CREATE.panel.h });
      ui.panel(CREATE.panel.frame, pos.x, pos.y, g);
      for (const b of CREATE.buttons) {
        ui.button(b, () => this.createClick(b.name), g);
      }
      g.visible = false;
      return g;
    });
    this.nameGroup = ui.group('create-name', { x: 0, y: 0, w: 0, h: 0 });
    const r = createNameEditRect(0);
    this.nameEdit = ui.edit({ ...CREATE.nameEdit, x: r.x, y: r.y }, this.nameGroup);
    // Delphi has no Enter handling in the name edit (IntroScn.pas:1385-1388): OK must be clicked.
    this.nameGroup.visible = false;
    this.markChoices();

    ui.bindInput();
    this.syncChars(true);
    await Promise.all(this.slots.map((s) => (s.figure ? this.preload(s.figure) : Promise.resolve())));
    await ui.ready();
    if (this.left) return;
    this.tick = () => this.frame();
    this.app.pixi.ticker.add(this.tick);
  }

  leave(): void {
    this.left = true;
    if (this.tick) this.app.pixi.ticker.remove(this.tick);
    this.tick = null;
    this.intro.destroy();
  }

  debugIntroChars(): DebugIntroChar[] {
    return this.chars.map((c, i) => ({ name: c.name, job: c.job, sex: c.sex, level: c.level, selected: i === this.selected }));
  }

  debugUiRect(name: string): DebugRect | null {
    return this.intro.rect(name);
  }

  debugMsgBox(): string | null {
    return this.intro.messageText();
  }

  handle(m: GameMessage): void {
    switch (m.ident) {
      case SM_QUERYCHR: {
        const grew = decodeCharList(m.body);
        this.selected = grew.length > this.chars.length ? grew.length - 1 : Math.max(0, Math.min(this.selected, grew.length - 1));
        this.chars = grew;
        this.page = Math.min(pageOf(this.selected), this.pageCount() - 1);
        this.busy = false;
        this.syncChars(false);
        return;
      }
      case SM_NEWCHR_SUCCESS:
        this.closeCreate(false); // busy stays on until the SM_QUERYCHR reply
        this.app.send(makeMessage(CM_QUERYCHR)); // ClMain.pas:4332-4334
        return;
      case SM_NEWCHR_FAIL:
        this.busy = false;
        void this.intro.message(NEWCHR_FAIL_TEXT[m.recog] ?? `Cannot make the character (code ${m.recog}).`).then(() => this.nameEdit.focus());
        return;
      case SM_DELCHR_SUCCESS:
        this.busy = false;
        this.app.send(makeMessage(CM_QUERYCHR));
        return;
      case SM_DELCHR_FAIL:
        this.busy = false;
        void this.intro.message('Cannot delete this character.');
        return;
      case SM_STARTFAIL:
        this.busy = false;
        void this.intro.message('Cannot start the game.');
        return;
      case SM_NEWMAP:
        this.pendingMap = decodeString(m.body);
        return;
      case SM_LOGON:
        if (this.pendingMap !== null) void this.app.switchTo(new PlayScene(this.app, this.pendingMap, m));
        return;
      default:
        return;
    }
  }

  // ---- figures -------------------------------------------------------------------------------------------------

  /**
   * Makes the slot figures match `chars` (IntroScn.pas:1333-1357, ClMain.pas:5682-5716). A figure with the same job and sex
   * stays (no flash); a new selected one unfreezes, a new other one is frozen. While the create dialog is open its
   * preview figure belongs to the empty slot and is kept.
   */
  private syncChars(first: boolean): void {
    const now = performance.now();
    this.slots.forEach((s, p) => {
      const i = this.idx(p);
      const c = this.chars[i];
      if (!c) {
        if (this.creating !== i) s.figure = null;
        return;
      }
      const sel = i === this.selected && this.creating === null;
      // Delphi builds a selected slot standing (ClearChrs / ClientGetReceiveChrs, IntroScn.pas:1333-1342); only a click unfreezes.
      const same = s.figure && s.figure.job === c.job && s.figure.sex === c.sex;
      const keep = same && (!sel || s.figure!.phase === 'stand') ? s.figure : null;
      if (keep) {
        if (!sel) keep.deselect(now);
      } else {
        s.figure = new SelectFigure(p as 0 | 1, c.job, c.sex, sel ? 'stand' : 'frozen', now);
        if (!first) void this.preload(s.figure);
      }
    });
    this.drawTexts();
  }

  /** Text of each valid slot (facts 2.5): name, level, job name; white with a black outline, drawn only with a name. */
  private drawTexts(): void {
    for (const t of this.textLayer.removeChildren()) t.destroy();
    // Server name, centred on x = 400 (IntroScn.pas:1641-1647); we have one server, fixed name.
    if (this.chars.some((c) => c.name !== '')) {
      const sv = this.intro.text(SERVER_NAME, 0, SELECT.text.server.y, 0xffffff, this.textLayer);
      sv.x = Math.round(SELECT.text.server.centerX - sv.width / 2);
    }
    const start = this.page * CHARACTERS_PER_PAGE;
    this.chars.slice(start, start + CHARACTERS_PER_PAGE).forEach((c, i) => {
      if (c.name === '') return;
      const t = SELECT.text;
      this.intro.text(c.name, t.name[i].x, t.name[i].y, 0xffffff, this.textLayer);
      this.intro.text(String(c.level), t.level[i].x, t.level[i].y, 0xffffff, this.textLayer);
      this.intro.text(t.jobNames[c.job] ?? '?', t.job[i].x, t.job[i].y, 0xffffff, this.textLayer);
    });
    // Page switch: shown with more than one page; ◀ / ▶ only where there is a page; none while the dialog is open.
    const pages = this.pageCount();
    const on = pages > 1 && this.creating === null;
    const prev = on && this.page > 0;
    const next = on && this.page < pages - 1;
    this.pageUi.prev.button.visible = this.pageUi.prev.text.visible = prev;
    this.pageUi.next.button.visible = this.pageUi.next.text.visible = next;
    if (pages > 1) {
      const pl = this.intro.text(`${this.page + 1} / ${pages}`, 0, SELECT_PAGES.label.y, 0xffffff, this.textLayer);
      pl.x = Math.round(SELECT_PAGES.label.centerX - pl.width / 2);
    }
    this.intro.refresh();
  }

  /** Loads every frame the figure can show (melt 13, stand 16, light effect 14) so the animation does not stutter. */
  private async preload(f: SelectFigure): Promise<void> {
    const melt = 60 + f.job * 40 + f.sex * 120;
    const stand = 40 + f.job * 40 + f.sex * 120;
    const frames: number[] = [];
    for (let i = 0; i < MELT_FRAMES; i++) frames.push(melt + i);
    for (let i = 0; i < 16; i++) frames.push(stand + i);
    for (let i = 0; i < EFFECT_FRAMES; i++) frames.push(4 + i);
    await Promise.all(frames.map((n) => this.load(n)));
  }

  private load(n: number): Promise<void> {
    if (this.textures.has(n) || this.requested.has(n)) return Promise.resolve();
    this.requested.add(n);
    return this.app.loader
      .frame(CHRSEL, n)
      .then((f) => {
        if (f) this.textures.set(n, f.texture);
      })
      .catch(() => {});
  }

  /** Sets the texture of `frame`; keeps the old one while the frame is still loading. Returns false when none is shown. */
  private show(s: Sprite, frame: number): boolean {
    const t = this.textures.get(frame);
    if (!t) {
      void this.load(frame);
      return s.texture !== undefined && s.texture.width > 1;
    }
    s.texture = t;
    return true;
  }

  /**
   * Ticker: draws every figure. Frame positions are the plain x,y of Delphi (`MSurface.Draw (bx, by, ...)`, IntroScn.pas:1546,
   * 1572, 1597), so the atlas offsets (offX/offY) are NOT used, as for all other UI frames (facts 0.3).
   */
  private frame(): void {
    const now = performance.now();
    for (const s of this.slots) {
      if (!s.figure) {
        s.body.visible = s.effect.visible = false;
        continue;
      }
      const d = s.figure.draw(now);
      s.body.visible = this.show(s.body, d.frame);
      s.body.position.set(d.x, d.y);
      // INFERRED: MakeDark (cliUtil.pas:738) is a brightness ramp; dark 30 -> black, 0 -> unchanged: grey tint 255 * (1 - dark / DARK_START).
      const g = Math.round(255 * (1 - d.dark / DARK_START));
      s.body.tint = (g << 16) | (g << 8) | g;
      if (d.effect) {
        s.effect.visible = this.show(s.effect, d.effect.frame);
        s.effect.position.set(d.effect.x, d.effect.y);
      } else {
        s.effect.visible = false;
      }
    }
  }

  // ---- buttons -------------------------------------------------------------------------------------------------

  /** DscSelect1/2 (IntroScn.pas:1230-1262): only a valid, not yet selected slot (pedestal `p` of the page shown). */
  private pick(p: 0 | 1): void {
    const i = this.idx(p);
    if (this.creating !== null || this.busy || !this.chars[i] || i === this.selected) return;
    const now = performance.now();
    if (pageOf(this.selected) === this.page) this.slots[pedestalOf(this.selected)]?.figure?.deselect(now);
    this.slots[p].figure?.select(now);
    this.selected = i;
  }

  /** Not Delphi: shows the next or the previous page; its first character is selected (it unfreezes). */
  private turnPage(d: number): void {
    const to = this.page + d;
    if (this.creating !== null || this.busy || to < 0 || to >= this.pageCount()) return;
    this.page = to;
    const first = to * CHARACTERS_PER_PAGE;
    if (this.chars[first]) this.selected = first;
    for (const s of this.slots) s.figure = null;
    this.syncChars(false);
    const f = this.slots[pedestalOf(this.selected)]?.figure;
    if (f && pageOf(this.selected) === this.page) {
      // Built frozen, then unfrozen with the light effect, as a click on its pedestal.
      const c = this.chars[this.selected];
      const now = performance.now();
      const fig = new SelectFigure(pedestalOf(this.selected), c.job, c.sex, 'frozen', now);
      fig.select(now);
      this.slots[pedestalOf(this.selected)].figure = fig;
      void this.preload(fig);
    }
  }

  private start(): void {
    if (this.busy || this.creating !== null) return;
    const c = this.chars[this.selected];
    if (!c) {
      void this.intro.message('Make a character first.');
      return;
    }
    this.busy = true;
    this.app.send(makeMessage(CM_SELCHR, {}, encodeString(c.name)));
  }

  private remove(): void {
    const c = this.chars[this.selected];
    if (this.busy || this.creating !== null || !c) return;
    void this.intro.message(`Delete ${c.name}? This cannot be undone.`, 'yesNo').then((r) => {
      if (r !== 'yes' || this.busy) return;
      this.busy = true;
      this.app.send(makeMessage(CM_DELCHR, {}, encodeString(c.name)));
    });
  }

  private async exit(): Promise<void> {
    if ((await this.intro.message('Log out?', 'yesNo')) === 'yes') location.reload(); // back to the login screen
  }

  // ---- create dialog -------------------------------------------------------------------------------------------

  /** DscNewChr (IntroScn.pas:1283-1297, MakeNewChar 1360-1383): the first empty slot, the panel on the other side. */
  private openCreate(): void {
    if (this.creating !== null || this.busy) return;
    if (this.chars.length >= MAX_CHARACTERS_PER_ACCOUNT) {
      void this.intro.message(NEWCHR_FAIL_TEXT[3]);
      return;
    }
    const index = this.chars.length;
    const slot = pedestalOf(index);
    const now = performance.now();
    if (pageOf(this.selected) === this.page) this.slots[pedestalOf(this.selected)]?.figure?.deselect(now); // SelectChr(new) deselects the old slot
    this.creating = index;
    if (pageOf(index) !== this.page) {
      // Not Delphi: the empty slot is on the other page; show that page (its other character stays frozen).
      this.page = pageOf(index);
      for (const s of this.slots) s.figure = null;
      this.syncChars(false);
    }
    this.createJob = 0;
    this.createSex = 0;
    const fig = new SelectFigure(slot, 0, 0, 'stand', now);
    fig.restartFade(now); // DarkLevel = 30 (IntroScn.pas:1374-1382)
    this.slots[slot].figure = fig;
    void this.preload(fig);
    this.createGroups.forEach((g, i) => (g.visible = i === slot));
    const r = createNameEditRect(slot);
    this.nameEdit.style.left = `${r.x}px`;
    this.nameEdit.style.top = `${r.y}px`;
    this.nameEdit.value = '';
    this.nameGroup.visible = true;
    this.markChoices();
    this.nameEdit.focus();
    this.drawTexts();
  }

  /** DccClose (IntroScn.pas:1401-1411): the empty slot goes away and the earlier selected character comes back. */
  private closeCreate(cancel: boolean): void {
    const index = this.creating;
    if (index === null) return;
    this.creating = null;
    this.createGroups.forEach((g) => (g.visible = false));
    this.nameGroup.visible = false;
    if (cancel) {
      this.slots[pedestalOf(index)].figure = null;
      if (pageOf(this.selected) !== this.page) {
        // Not Delphi: back to the page of the selected character.
        this.page = pageOf(this.selected);
        for (const s of this.slots) s.figure = null;
        this.syncChars(false);
      } else {
        this.restoreSelected();
        this.drawTexts();
      }
    }
  }

  /** The earlier selected character comes back standing, not unfreezing (IntroScn.pas:1401-1411 sets Selected only). */
  private restoreSelected(): void {
    const p = pedestalOf(this.selected);
    const f = this.slots[p]?.figure;
    const c = this.chars[this.selected];
    if (f && c && pageOf(this.selected) === this.page) this.slots[p].figure = new SelectFigure(p, c.job, c.sex, 'stand', performance.now());
  }

  private createClick(name: string): void {
    if (this.creating === null) return;
    const slot = pedestalOf(this.creating);
    if (name === 'chr-create-close') {
      if (!this.busy) this.closeCreate(true);
      return;
    }
    if (name === 'chr-create-ok') {
      this.createOk();
      return;
    }
    if (this.busy) return;
    const [kind, n] = name.split('-').slice(1);
    const v = Number(n);
    const fig = this.slots[slot].figure;
    if (kind === 'job' ? v === this.createJob : v === this.createSex) return; // only a changed value restarts the fade
    if (kind === 'job') this.createJob = v;
    else this.createSex = v;
    if (fig) {
      fig.job = this.createJob;
      fig.sex = this.createSex;
      fig.restartFade(performance.now());
      void this.preload(fig);
    }
    this.markChoices();
  }

  private markChoices(): void {
    for (let i = 0; i < 3; i++) this.intro.setSelected(`chr-job-${i}`, i === this.createJob);
    for (let i = 0; i < 2; i++) this.intro.setSelected(`chr-sex-${i}`, i === this.createSex);
  }

  /** DccOk (IntroScn.pas:1413-1431): empty name does nothing; hair is random (hair arrows are no-ops in Delphi). */
  private createOk(): void {
    if (this.busy) return;
    const name = this.nameEdit.value.trim();
    if (name === '') return;
    if (!isValidCharName(name)) {
      void this.intro.message(NEWCHR_FAIL_TEXT[0]).then(() => this.nameEdit.focus());
      return;
    }
    const hair = CREATE_HAIR_STYLES[Math.floor(Math.random() * CREATE_HAIR_STYLES.length)];
    this.busy = true;
    this.app.send(makeMessage(CM_NEWCHR, {}, encodeNewChar({ name, hair, job: this.createJob, sex: this.createSex })));
  }
}
