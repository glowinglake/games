// The live parts of the bottom bar (FState.pas:3725-3885 DBottomDirectPaint) at the Delphi positions: HP/MP orbs
// (Prguse 5 + 6 for warriors below level 28, else the split orb Prguse 4), level text at (660, 496), exp bar Prguse 7 at
// (666, 527) and weight bar at (666, 560), and the chat board (DrawScrn.pas:160-206: 200-line history, 8 visible rows,
// 372px wrap with leading space continuation, scrollTop + per-row fg/bg colors).
import { CanvasTextMetrics, Container, Graphics, Rectangle, Sprite, Text, Texture, TextStyle } from 'pixi.js';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { barWidth, hasHpOnlyOrb, orbTop } from './statusMath';

/** 600 - 251 (Prguse[1] height): top of the bottom bar. */
export const BAR_TOP = 349;
export const MAX_CHAT_HISTORY = 200;
export const VIEW_CHAT_LINES = 8;
/** DrawScrn.pas:165 BOXWIDTH = (800 div 2 - 214) * 2 = 372. */
export const CHAT_BOX_WIDTH = 372;
const CHAT = { x: 211, y: 472, lineHeight: 15, lines: VIEW_CHAT_LINES };
const HEADLESS_MAX_UNITS = 56;
const DEFAULT_FG = 0xffffff;

export interface StatusValues {
  job: number;
  level: number;
  hp: number;
  maxHp: number;
  mp: number;
  maxMp: number;
  exp: number;
  maxExp: number;
  weight: number;
  maxWeight: number;
}

export interface ChatEntry {
  text: string;
  fg: number;
  bg: number | null;
}

function crop(f: FrameTexture, x: number, y: number, w: number, h: number): Texture {
  const fr = f.texture.frame;
  return new Texture({ source: f.texture.source, frame: new Rectangle(fr.x + x, fr.y + y, Math.max(1, w), Math.max(1, h)) });
}

const textStyle = { fontFamily: 'monospace', fontSize: 12, fill: DEFAULT_FG, stroke: { color: 0x000000, width: 3 } };
const chatMetricsStyle = new TextStyle({ fontFamily: 'monospace', fontSize: 12 });

function estimatePixelWidth(text: string): number {
  let units = 0;
  for (const ch of text) {
    units += ch.charCodeAt(0) <= 0x7f ? 1 : 2;
  }
  return Math.ceil((units * CHAT_BOX_WIDTH) / HEADLESS_MAX_UNITS);
}

function fitsChatWidth(candidate: string): boolean {
  if (typeof document !== 'undefined') {
    return CanvasTextMetrics.measureText(candidate, chatMetricsStyle).width <= CHAT_BOX_WIDTH;
  }
  let units = 0;
  for (const ch of candidate) {
    units += ch.charCodeAt(0) <= 0x7f ? 1 : 2;
  }
  return units <= HEADLESS_MAX_UNITS;
}

function measureChatWidth(text: string, pixiText: Text): number {
  if (typeof document !== 'undefined') {
    const w = Math.ceil(pixiText.width);
    if (w > 0 || text.length === 0) return w;
  }
  return estimatePixelWidth(text);
}

/**
 * DrawScrn.pas:160-206 AddChatBoardString: splits a chat line exceeding 372 px (~56 ASCII / 28 CJK units)
 * into continuation lines prefixed with `' '`.
 */
export function wrapChatLine(text: string): string[] {
  const out: string[] = [];
  for (const rawLine of text.split('\n')) {
    if (rawLine === '') {
      out.push('');
      continue;
    }
    let cur = '';
    for (const ch of rawLine) {
      const next = cur + ch;
      if (cur !== '' && !fitsChatWidth(next)) {
        out.push(cur);
        cur = ' ' + ch;
      } else {
        cur = next;
      }
    }
    if (cur !== '') out.push(cur);
  }
  return out;
}

export class StatusBar {
  readonly root = new Container();
  private readonly hpBase = new Sprite();
  private readonly hpFill = new Sprite();
  private readonly mpFill = new Sprite();
  private readonly expBar = new Sprite();
  private readonly weightBar = new Sprite();
  private readonly level = new Text({ text: '', style: { ...textStyle, fontSize: 11 } });
  readonly rowBgs: Graphics[] = [];
  readonly rowTexts: Text[] = [];
  private readonly rowStrokeWidths: number[] = [];
  private readonly entries: ChatEntry[] = [];
  private readonly lines: string[] = [];
  private _scrollTop = 0;
  private frames: (FrameTexture | null)[] = [];
  private last = '';

  constructor(private readonly loader: LibraryLoader) {
    this.level.anchor.set(0, 0);
    this.level.position.set(660, 600 - 104);
    this.root.addChild(this.hpBase, this.hpFill, this.mpFill, this.expBar, this.weightBar, this.level);

    for (let i = 0; i < CHAT.lines; i++) {
      const bg = new Graphics();
      bg.visible = false;
      const t = new Text({ text: '', style: { ...textStyle, fontSize: 12 } });
      t.position.set(CHAT.x, CHAT.y + i * CHAT.lineHeight);
      t.visible = false;
      this.rowBgs.push(bg);
      this.rowTexts.push(t);
      this.rowStrokeWidths.push(3);
      this.root.addChild(bg, t);
    }
  }

  get scrollTop(): number {
    return this._scrollTop;
  }

  async load(): Promise<void> {
    this.frames = await Promise.all([4, 5, 6, 7].map((i) => this.loader.frame('prguse', i)));
  }

  addChatLine(text: string, fg?: number, bg?: number | null): void {
    const resolvedFg = fg === undefined ? DEFAULT_FG : fg;
    const resolvedBg = bg === undefined || bg === null ? null : bg;
    for (const part of wrapChatLine(text)) {
      this.pushLine({ text: part, fg: resolvedFg, bg: resolvedBg });
    }
    this.renderChat();
  }

  scrollBy(delta: number): void {
    const maxTop = Math.max(0, this.entries.length - CHAT.lines);
    const next = Math.max(0, Math.min(maxTop, this._scrollTop + delta));
    if (next === this._scrollTop) return;
    this._scrollTop = next;
    this.renderChat();
  }

  clearChat(): void {
    this.entries.length = 0;
    this.lines.length = 0;
    this._scrollTop = 0;
    this.renderChat();
  }

  chatLines(): readonly string[] {
    return this.lines;
  }

  chatEntries(): readonly ChatEntry[] {
    return this.entries;
  }

  visibleChatLines(): readonly string[] {
    return this.lines.slice(this._scrollTop, this._scrollTop + CHAT.lines);
  }

  set(v: StatusValues): void {
    const key = JSON.stringify(v);
    if (key === this.last) return;
    this.last = key;
    const [split, hpEmpty, hpFull, bar] = this.frames;
    this.hpBase.visible = this.hpFill.visible = this.mpFill.visible = false;
    if (v.maxHp > 0 && v.maxMp > 0) {
      if (hasHpOnlyOrb(v.job, v.level) && hpEmpty && hpFull) {
        this.hpBase.texture = crop(hpEmpty, 0, 0, hpEmpty.width - 2, hpEmpty.height);
        this.hpBase.position.set(38, BAR_TOP + 90);
        this.hpBase.visible = true;
        const top = orbTop(hpFull.height, v.maxHp, v.hp);
        if (top < hpFull.height) {
          this.hpFill.texture = crop(hpFull, 0, top, hpFull.width - 2, hpFull.height - top);
          this.hpFill.position.set(38, BAR_TOP + 90 + top);
          this.hpFill.visible = true;
        }
      } else if (split) {
        const half = Math.floor(split.width / 2);
        const hpTop = orbTop(split.height, v.maxHp, v.hp);
        if (hpTop < split.height) {
          this.hpFill.texture = crop(split, 0, hpTop, half - 1, split.height - hpTop);
          this.hpFill.position.set(40, BAR_TOP + 91 + hpTop);
          this.hpFill.visible = true;
        }
        const mpTop = orbTop(split.height, v.maxMp, v.mp);
        if (mpTop < split.height) {
          this.mpFill.texture = crop(split, half + 1, mpTop, split.width - 1 - (half + 1), split.height - mpTop);
          this.mpFill.position.set(40 + half + 1, BAR_TOP + 91 + mpTop);
          this.mpFill.visible = true;
        }
      }
    }
    this.level.text = String(v.level);
    this.expBar.visible = this.weightBar.visible = false;
    if (bar && v.maxExp > 0 && v.maxWeight > 0) {
      const ew = barWidth(bar.width, v.maxExp, v.exp);
      if (ew > 0) {
        this.expBar.texture = crop(bar, 0, 0, ew, bar.height);
        this.expBar.position.set(666, 600 - 73);
        this.expBar.visible = true;
      }
      const ww = barWidth(bar.width, v.maxWeight, v.weight);
      if (ww > 0) {
        this.weightBar.texture = crop(bar, 0, 0, ww, bar.height);
        this.weightBar.position.set(666, 600 - 40);
        this.weightBar.visible = true;
      }
    }
  }

  private pushLine(entry: ChatEntry): void {
    const prevMaxTop = Math.max(0, this.entries.length - CHAT.lines);
    const atBottom = this._scrollTop >= prevMaxTop;
    this.entries.push(entry);
    this.lines.push(entry.text);

    if (this.entries.length > MAX_CHAT_HISTORY) {
      this.entries.shift();
      this.lines.shift();
      if (!atBottom) {
        this._scrollTop = Math.max(0, this._scrollTop - 1);
      } else {
        this._scrollTop = Math.max(0, this.entries.length - CHAT.lines);
      }
    } else if (atBottom) {
      this._scrollTop = Math.max(0, this.entries.length - CHAT.lines);
    }
  }

  private renderChat(): void {
    for (let i = 0; i < CHAT.lines; i++) {
      const entry = this.entries[this._scrollTop + i];
      const bg = this.rowBgs[i];
      const text = this.rowTexts[i];
      if (!entry) {
        bg.visible = false;
        text.visible = false;
        continue;
      }
      const y = CHAT.y + i * CHAT.lineHeight;
      text.visible = true;
      if (text.text !== entry.text) text.text = entry.text;
      text.position.set(CHAT.x, y);
      if (text.style.fill !== entry.fg) text.style.fill = entry.fg;
      const strokeWidth = entry.bg !== null ? 0 : 3;
      if (this.rowStrokeWidths[i] !== strokeWidth) {
        this.rowStrokeWidths[i] = strokeWidth;
        text.style.stroke = { color: 0x000000, width: strokeWidth };
      }
      if (entry.bg !== null) {
        const w = Math.min(CHAT_BOX_WIDTH + 4, Math.max(1, measureChatWidth(entry.text, text) + 2));
        bg.clear().rect(CHAT.x - 1, y, w, CHAT.lineHeight).fill(entry.bg);
        bg.visible = true;
      } else {
        bg.visible = false;
      }
    }
  }
}
