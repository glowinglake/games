// Pixi sprites for one human: weapon (if behind), body, hair, weapon (if in front), additive magic overlays
// (Magic Shield bubble, spell cast, warrior hit), overhead HP bar, and the name.
// THumActor.DrawChr (Actor.pas:3769-3964, layer order 3810-3925): each layer at cell origin + shift +
// its own library offsets (Actor.pas:3841-3842). Name: centre x = cell x + shift + 24 (m_nSayX),
// top y = cell y + shift - 17 (m_nSayY + 30), PlayScn.pas:1301-1306 and DrawScrn.pas:306-345.
import { ColorMatrixFilter, Container, Graphics, Sprite, Text } from 'pixi.js';
import { CS_GREEN_POISON, CS_HIDE, CS_RED_POISON, CS_STONE, STATE_OPENHEATH } from '@mir2/shared/game/magic';
import { splitShowName } from '@mir2/shared/game/social';
import { checkSelect, frameMask } from '../assets/frameMask';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import type { Rect } from '../game/picking';
import { visualFx } from '../game/visualSettings';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { actorZ } from '../map/mapRenderer';
import { mirRgb } from '../ui/palette';
import { moveClock, SAY_WRAP_WIDTH } from './actor';
import {
  BODY_LIB,
  HAIR_LIB,
  MAGIC2_LIB,
  MAGIC_LIB,
  WEAPON_LIB,
  type HumanActor,
  type OverlayFrame,
} from './humanActor';

/** What the play scene needs from a human or monster sprite. */
export interface SpriteLike {
  readonly root: Container;
  readonly label: Text;
  /** Body frame rectangle in world pixels (for picking); null until loaded. */
  bodyRect(): Rect | null;
  /** TActor.CheckSelect at a frame-local pixel of the body frame; false while its pixels are unknown. */
  bodySelect(dx: number, dy: number): boolean;
  destroy(): void;
}

export interface SpriteLibrary {
  frame(index: number): FrameTexture | null | Promise<FrameTexture | null>;
}

export interface HumanLibraries {
  body: SpriteLibrary;
  hair: SpriteLibrary;
  weapon: SpriteLibrary;
  magic?: SpriteLibrary;
  magic2?: SpriteLibrary;
  /** Any other library by name: the `<lib>_mid` in-between libraries (补帧动画). */
  other?: (lib: string, index: number) => FrameTexture | null | Promise<FrameTexture | null>;
}

export interface StatusVisual {
  tint: number;
  grayscale: boolean;
  alpha: number;
}

export const HP_BAR_WIDTH = 32;
export const HP_BAR_HEIGHT = 4;
const HP_BAR_OFFSET_X = 24 - HP_BAR_WIDTH / 2;
const HP_BAR_OFFSET_Y = -57;
/** DrawScrn.pas:302: "HP/MaxHP" at (m_nSayX - 15, m_nSayY - 5); m_nSayX = base + 24, m_nSayY = bar y + 10. */
const HP_NUMBER_OFFSET_X = 24 - 15;
const HP_NUMBER_OFFSET_Y = HP_BAR_OFFSET_Y + 10 - 5;
/** Not Delphi: a bot's level and job sit over its HP bar. */
const TAG_OFFSET_Y = HP_BAR_OFFSET_Y - 15;

/**
 * Server switches from SM_SERVERCONFIG (TClientConf, ClMain.pas:7005-7006): boShowRedHPLable = a bar over every actor,
 * boShowHPNumber = "HP/MaxHP" over every actor. Both off in Delphi (M2Share.pas:2176-2177). PlayScene sets them.
 */
export const hpDisplay = { allBars: false, numbers: false };

/** DrawBlend mode 0 (cliUtil.pas, Color256Mix): the second, see-through draw of an actor over the map objects. */
export const GHOST_ALPHA = 0.5;

export interface SpriteOptions {
  /** Ghost copy (PlayScn.pas:1361-1385 DrawChr with blend = TRUE): only the character, at GHOST_ALPHA. */
  ghost?: boolean;
  /** Optional unfiltered HiDPI parent for HP bars and speech bubbles (keeps text crisp when world uses xBRZ). */
  overlayParent?: Container;
}

/** PlayScn.pas:1195-1320 pass 2: a corpse is drawn before the living actors of its row (PlayScene.ActorDied). */
export function corpseZ(row: number): number {
  return row * 2 + 0.75;
}

/**
 * TActor.GetDrawEffectValue + DrawEffSurface (Actor.pas:1965-1967, 2017-2049):
 * priority CS_STONE > 0x08000000 > 0x10000000 > 0x20000000 > CS_RED_POISON > CS_GREEN_POISON; CS_HIDE halves alpha.
 */
export function statusVisual(status: number): StatusVisual {
  const alpha = (status & CS_HIDE) !== 0 ? 0.5 : 1;
  if ((status & CS_STONE) !== 0) return { tint: 0xffffff, grayscale: true, alpha };
  if ((status & 0x08000000) !== 0) return { tint: 0xff44ff, grayscale: false, alpha };
  if ((status & 0x10000000) !== 0) return { tint: 0xffff44, grayscale: false, alpha };
  if ((status & 0x20000000) !== 0) return { tint: 0x6688ff, grayscale: false, alpha };
  if ((status & CS_RED_POISON) !== 0) return { tint: 0xff5555, grayscale: false, alpha };
  if ((status & CS_GREEN_POISON) !== 0) return { tint: 0x55ff55, grayscale: false, alpha };
  return { tint: 0xffffff, grayscale: false, alpha };
}

/** Smoothly interpolates RGB hex color `from` toward `to` by factor `k` (0..1). */
export function lerpTint(from: number, to: number, k: number): number {
  if (from === to || k >= 0.99) return to;
  const r1 = (from >> 16) & 0xff;
  const g1 = (from >> 8) & 0xff;
  const b1 = from & 0xff;
  const r2 = (to >> 16) & 0xff;
  const g2 = (to >> 8) & 0xff;
  const b2 = to & 0xff;
  const r = Math.round(r1 + (r2 - r1) * k);
  const g = Math.round(g1 + (g2 - g1) * k);
  const b = Math.round(b1 + (b2 - b1) * k);
  return (r << 16) | (g << 8) | b;
}

/** Smooth status alpha/tint transition helper (~140 ms exponential ease when combatFx is on). */
export class SmoothVisualState {
  alpha = 1;
  tint = 0xffffff;
  private lastNow = -1;

  update(targetAlpha: number, targetTint: number, now: number, smooth: boolean): void {
    const dt = this.lastNow >= 0 ? Math.max(0, Math.min(100, now - this.lastNow)) : 0;
    const first = this.lastNow < 0;
    this.lastNow = now;
    if (!smooth || first || dt <= 0) {
      this.alpha = targetAlpha;
      this.tint = targetTint;
      return;
    }
    const k = 1 - Math.exp(-dt / 65);
    this.alpha += (targetAlpha - this.alpha) * k;
    if (Math.abs(targetAlpha - this.alpha) < 0.005) this.alpha = targetAlpha;
    this.tint = lerpTint(this.tint, targetTint, k);
  }
}

/** DrawScrn.pas:306-320: show overhead HP bar when openHealth or STATE_OPENHEATH is set on a living actor with maxHp > 0. */
export function shouldShowHpBar(actor: { openHealth: boolean; status: number; death: boolean; maxHp: number }): boolean {
  return (actor.openHealth || (actor.status & STATE_OPENHEATH) !== 0) && !actor.death && actor.maxHp > 0;
}

/** Creates a desaturated ColorMatrixFilter when a DOM canvas exists (returns null in headless Node tests). */
export function createStoneFilter(): ColorMatrixFilter | null {
  if (typeof document === 'undefined') return null;
  const f = new ColorMatrixFilter();
  f.desaturate();
  return f;
}

let sharedHitFlashFilter: ColorMatrixFilter | null | undefined;
/** Shared bright-white flash filter for struck actors (returns null in headless Node tests). */
export function getHitFlashFilter(): ColorMatrixFilter | null {
  if (sharedHitFlashFilter !== undefined) return sharedHitFlashFilter;
  if (typeof document === 'undefined') {
    sharedHitFlashFilter = null;
    return null;
  }
  const f = new ColorMatrixFilter();
  f.brightness(2.05, false);
  sharedHitFlashFilter = f;
  return f;
}

const HP_TRAIL_HOLD_MS = 160;
const HP_TRAIL_SPEED_PX_PER_MS = 0.045;

export class OverheadHpBar {
  /** The bar and the HP number; add this to the actor root or an unfiltered world overlay. */
  readonly view = new Container();
  readonly graphics = new Graphics();
  readonly numberText = new Text({
    text: '',
    style: { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xffffff, stroke: { color: 0x000000, width: 2 } },
  });
  readonly tagText = new Text({
    text: '',
    style: { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xfff3a0, stroke: { color: 0x000000, width: 2 } },
  });
  private lastFill = -1;
  private trailFill = -1;
  private trailHoldUntil = 0;
  private lastNow = -1;
  private drawnFill = -1;
  private drawnTrail = -1;

  constructor() {
    this.graphics.visible = false;
    this.numberText.visible = false;
    this.tagText.visible = false;
    this.view.addChild(this.graphics, this.numberText, this.tagText);
  }

  /** Width of the red part in pixels (tests). */
  get fill(): number {
    return this.lastFill;
  }

  update(
    actor: { openHealth: boolean; status: number; death: boolean; hp: number; maxHp: number; overheadTag?: string },
    baseX: number,
    baseY: number,
    now = 0,
  ): void {
    const tag = actor.death ? '' : actor.overheadTag ?? '';
    this.tagText.visible = tag !== '';
    if (tag !== '') {
      if (this.tagText.text !== tag) this.tagText.text = tag;
      this.tagText.x = baseX + 24 - (typeof document === 'undefined' ? 0 : this.tagText.width / 2);
      this.tagText.y = baseY + TAG_OFFSET_Y;
    }
    // DrawScrn.pas:299-304: the number needs MaxHP > 1.
    const showNumber = hpDisplay.numbers && actor.maxHp > 1 && !actor.death;
    this.numberText.visible = showNumber;
    if (showNumber) {
      const t = `${actor.hp}/${actor.maxHp}`;
      if (this.numberText.text !== t) this.numberText.text = t;
      this.numberText.x = baseX + HP_NUMBER_OFFSET_X;
      this.numberText.y = baseY + HP_NUMBER_OFFSET_Y;
    }
    // DrawScrn.pas:305: boShowRedHPLable sets m_boOpenHealth on every actor; with MaxHP not known the bar is full.
    const all = hpDisplay.allBars && !actor.death;
    if (!all && !shouldShowHpBar(actor)) {
      this.graphics.visible = false;
      this.trailFill = -1;
      return;
    }
    this.graphics.visible = true;
    this.graphics.x = baseX + HP_BAR_OFFSET_X;
    this.graphics.y = baseY + HP_BAR_OFFSET_Y;
    const clamped = Math.max(0, Math.min(actor.maxHp, actor.hp));
    const fill = actor.maxHp > 0 ? Math.round((clamped / actor.maxHp) * HP_BAR_WIDTH) : HP_BAR_WIDTH;
    const dt = this.lastNow >= 0 ? Math.max(0, Math.min(100, now - this.lastNow)) : 0;
    this.lastNow = now;

    if (visualFx.combatFx) {
      if (this.trailFill < 0 || fill > this.trailFill) {
        this.trailFill = fill;
        this.trailHoldUntil = 0;
      } else if (fill < this.lastFill && this.lastFill >= 0) {
        this.trailHoldUntil = now + HP_TRAIL_HOLD_MS;
      }
      if (this.trailFill > fill && now >= this.trailHoldUntil && dt > 0) {
        this.trailFill = Math.max(fill, this.trailFill - dt * HP_TRAIL_SPEED_PX_PER_MS);
      }
    } else {
      this.trailFill = fill;
    }
    this.lastFill = fill;

    const trailDraw = Math.round(this.trailFill * 4) / 4;
    if (fill !== this.drawnFill || trailDraw !== this.drawnTrail) {
      this.drawnFill = fill;
      this.drawnTrail = trailDraw;
      this.graphics
        .clear()
        .rect(-1, -1, HP_BAR_WIDTH + 2, HP_BAR_HEIGHT + 2)
        .fill(0x000000)
        .rect(0, 0, HP_BAR_WIDTH, HP_BAR_HEIGHT)
        .fill(0x220000);
      if (trailDraw > fill) {
        this.graphics.rect(fill, 0, trailDraw - fill, HP_BAR_HEIGHT).fill(0xffd24c);
      }
      if (fill > 0) this.graphics.rect(0, 0, fill, HP_BAR_HEIGHT).fill(0xff2222);
    }
  }
}

const SAY_PAD_X = 6;
const SAY_PAD_Y = 4;
const SAY_RADIUS = 4;
const SAY_OFFSET_X = 24;
const SAY_OFFSET_Y = -62;

function measureSayBox(textObj: Text, content: string): { width: number; height: number } {
  if (typeof document !== 'undefined') {
    try {
      return {
        width: Math.max(12, Math.ceil(textObj.width)),
        height: Math.max(14, Math.ceil(textObj.height)),
      };
    } catch {
      // Fallback if DOM canvas is unavailable.
    }
  }
  const lines = content.split('\n');
  const maxChars = lines.reduce((m, line) => Math.max(m, line.length), 1);
  const width = Math.max(12, Math.min(SAY_WRAP_WIDTH, maxChars * 8));
  const wrapped = lines.reduce(
    (sum, line) => sum + Math.max(1, Math.ceil((Math.max(1, line.length) * 8) / SAY_WRAP_WIDTH)),
    0,
  );
  return {
    width,
    height: Math.max(14, wrapped * 15),
  };
}

/** Overhead chat bubble above an actor's head (MirClient/Actor.pas:2825-2880, DrawScrn.pas:353). */
export class OverheadSayBubble {
  readonly container = new Container();
  readonly backdrop = new Graphics();
  readonly text = new Text({
    text: '',
    style: {
      fontFamily: 'SimSun, monospace',
      fontSize: 12,
      fill: 0xffffff,
      stroke: { color: 0x000000, width: 3 },
      wordWrap: true,
      wordWrapWidth: SAY_WRAP_WIDTH,
      breakWords: true,
      align: 'center',
    },
  });
  private lastText = '';
  private bgHeight = 0;

  constructor() {
    this.container.visible = false;
    this.text.anchor.set(0.5, 0);
    this.text.x = 0;
    this.text.y = SAY_PAD_Y;
    this.container.addChild(this.backdrop, this.text);
  }

  get visible(): boolean {
    return this.container.visible;
  }

  update(say: string | null, baseX: number, baseY: number): void {
    if (say === null || say === '') {
      this.container.visible = false;
      return;
    }
    this.container.visible = true;
    if (say !== this.lastText) {
      this.lastText = say;
      this.text.text = say;
      const { width, height } = measureSayBox(this.text, say);
      const bgWidth = width + SAY_PAD_X * 2;
      this.bgHeight = height + SAY_PAD_Y * 2;
      this.backdrop
        .clear()
        .roundRect(-bgWidth / 2, 0, bgWidth, this.bgHeight, SAY_RADIUS)
        .fill({ color: 0x000000, alpha: 0.45 });
    }
    this.container.x = baseX + SAY_OFFSET_X;
    this.container.y = baseY + SAY_OFFSET_Y - this.bgHeight;
  }
}

interface Layer {
  sprite: Sprite;
  frame: FrameTexture | null;
}

function setLayer(l: Layer, f: FrameTexture | null, base: { x: number; y: number }): void {
  l.frame = f;
  l.sprite.visible = f !== null;
  if (f) {
    l.sprite.texture = f.texture;
    l.sprite.x = base.x + f.offX;
    l.sprite.y = base.y + f.offY;
  }
}

function isPromise<T>(v: T | Promise<T>): v is Promise<T> {
  return v !== null && typeof v === 'object' && typeof (v as Promise<T>).then === 'function';
}

function isLibraryLoader(source: LibraryLoader | HumanLibraries): source is LibraryLoader {
  return typeof (source as LibraryLoader).frame === 'function';
}

/** Libraries that have a `<lib>_mid` in-between library (assets: npm run mid-frames). */
export const MID_LIBS: ReadonlySet<string> = new Set([BODY_LIB, HAIR_LIB, WEAPON_LIB, MAGIC_LIB]);

type FetchResult = FrameTexture | null | Promise<FrameTexture | null>;

/** The in-between frame `<lib>_mid`[index] when `mid` and it exists, else the frame itself. */
export function fetchMaybeMid(fetch: (lib: string, index: number) => FetchResult, lib: string, index: number, mid: boolean): FetchResult {
  const plain = (): FetchResult => fetch(lib, index);
  if (!mid || !MID_LIBS.has(lib)) return plain();
  let res: FetchResult;
  try {
    res = fetch(`${lib}_mid`, index);
  } catch {
    return plain();
  }
  if (isPromise(res)) return res.then((f) => f ?? plain(), () => plain());
  return res ?? plain();
}

class OverlaySlot {
  readonly sprite = new Sprite();
  private frame: FrameTexture | null = null;
  /** The size of the frame (OverlayFrame.scale); its offsets scale with it, so it grows around the caster's cell. */
  private scale = 1;
  private key = '';
  private seq = 0;

  constructor() {
    this.sprite.visible = false;
    this.sprite.blendMode = 'add';
  }

  update(
    spec: OverlayFrame | null,
    fetchFrame: (lib: string, index: number) => FrameTexture | null | Promise<FrameTexture | null>,
    getBase: () => { x: number; y: number },
    isDestroyed: () => boolean,
    mid = false,
  ): void {
    if (!spec) {
      if (this.key !== '' || this.sprite.visible) {
        this.key = '';
        this.seq++;
        this.frame = null;
        this.sprite.visible = false;
      }
      return;
    }
    this.scale = spec.scale ?? 1;
    this.sprite.scale.set(this.scale);
    const nextKey = `${spec.lib}|${spec.index}|${mid}`;
    if (nextKey !== this.key) {
      this.key = nextKey;
      const mine = ++this.seq;
      let res: FrameTexture | null | Promise<FrameTexture | null>;
      try {
        res = fetchMaybeMid(fetchFrame, spec.lib, spec.index, mid);
      } catch {
        res = null;
      }
      if (isPromise(res)) {
        void res
          .then((f) => {
            if (mine !== this.seq || isDestroyed()) return;
            this.apply(f, getBase());
          })
          .catch(() => {
            if (mine !== this.seq || isDestroyed()) return;
            this.apply(null, getBase());
          });
      } else {
        this.apply(res, getBase());
      }
    }
    if (this.frame) {
      const b = getBase();
      this.sprite.x = b.x + this.frame.offX * this.scale;
      this.sprite.y = b.y + this.frame.offY * this.scale;
    }
  }

  private apply(f: FrameTexture | null, base: { x: number; y: number }): void {
    this.frame = f;
    this.sprite.visible = f !== null;
    if (f) {
      this.sprite.texture = f.texture;
      this.sprite.x = base.x + f.offX * this.scale;
      this.sprite.y = base.y + f.offY * this.scale;
    }
  }
}

export class ActorSprite implements SpriteLike {
  /** Goes into MapRenderer.objects (sorted by row). */
  readonly root = new Container();
  /** Goes into a names layer above all actors. */
  readonly label = new Text({
    text: '',
    style: { fontFamily: 'monospace', fontSize: 12, fill: 0xffffff, align: 'center', stroke: { color: 0x000000, width: 3 } },
  });
  private readonly charRoot = new Container();
  private readonly weaponBack: Layer = { sprite: new Sprite(), frame: null };
  private readonly body: Layer = { sprite: new Sprite(), frame: null };
  private readonly hair: Layer = { sprite: new Sprite(), frame: null };
  private readonly weaponFront: Layer = { sprite: new Sprite(), frame: null };
  private readonly bubbleSlot = new OverlaySlot();
  private readonly castSlot = new OverlaySlot();
  private readonly hitSlot = new OverlaySlot();
  private readonly breakSlot = new OverlaySlot();
  private readonly hpBar = new OverheadHpBar();
  readonly sayBubble = new OverheadSayBubble();
  private stoneFilter: ColorMatrixFilter | null = null;
  private stoneOn = false;
  private flashOn = false;
  private readonly vis = new SmoothVisualState();
  private key = '';
  private seq = 0;
  private base = { x: 0, y: 0 };

  private readonly ghost: boolean;
  private readonly detachedOverlay: boolean;

  constructor(private readonly source: LibraryLoader | HumanLibraries, opts: SpriteOptions = {}) {
    this.ghost = opts.ghost === true;
    this.detachedOverlay = !this.ghost && Boolean(opts.overlayParent);
    this.label.anchor.set(0.5, 0);
    for (const l of [this.weaponBack, this.body, this.hair, this.weaponFront]) {
      l.sprite.visible = false;
      this.charRoot.addChild(l.sprite);
    }
    if (this.ghost) {
      this.root.alpha = GHOST_ALPHA;
      this.root.addChild(this.charRoot);
      return;
    }
    this.root.addChild(
      this.charRoot,
      this.bubbleSlot.sprite,
      this.castSlot.sprite,
      this.hitSlot.sprite,
      this.breakSlot.sprite,
    );
    const overlayHost = opts.overlayParent ?? this.root;
    overlayHost.addChild(this.hpBar.view, this.sayBubble.container);
  }

  get bodySprite(): Sprite {
    return this.body.sprite;
  }

  get bubbleSprite(): Sprite {
    return this.bubbleSlot.sprite;
  }

  get castSprite(): Sprite {
    return this.castSlot.sprite;
  }

  get hitSprite(): Sprite {
    return this.hitSlot.sprite;
  }

  get hpBarGraphics(): Graphics {
    return this.hpBar.graphics;
  }

  sync(actor: HumanActor, now = 0): void {
    this.update(actor, now);
  }

  update(actor: HumanActor, now = 0): void {
    const v = actor.view(now);
    const baseX = v.rx * UNIT_X + v.shiftX;
    const baseY = v.ry * UNIT_Y + v.shiftY;
    this.base = { x: baseX, y: baseY };
    this.root.zIndex = actor.death ? corpseZ(v.ry) : actorZ(v.ry);
    const { name, desc } = splitShowName(actor.name);
    const displayName = desc !== '' ? `${desc}\n${name}` : name;
    if (this.label.text !== displayName) this.label.text = displayName;
    const nameFill = mirRgb(actor.nameColor);
    if (this.label.style.fill !== nameFill) this.label.style.fill = nameFill;
    this.label.visible = !actor.death;
    this.label.x = baseX + 24;
    this.label.y = desc !== '' ? baseY - 31 : baseY - 17;

    const sv = statusVisual(actor.status);
    const targetAlpha = actor.death && visualFx.combatFx ? sv.alpha * 0.85 : sv.alpha;
    this.vis.update(targetAlpha, sv.tint, now, !this.ghost && visualFx.combatFx);
    this.charRoot.alpha = this.vis.alpha;
    this.body.sprite.tint = this.vis.tint;
    this.hair.sprite.tint = this.vis.tint;
    const flash = !this.ghost && visualFx.combatFx && !actor.death && now < actor.hitFlashUntil;
    if (sv.grayscale !== this.stoneOn || flash !== this.flashOn) {
      this.stoneOn = sv.grayscale;
      this.flashOn = flash;
      const filters: ColorMatrixFilter[] = [];
      if (sv.grayscale) {
        const sf = this.getStoneFilter();
        if (sf) filters.push(sf);
      }
      if (flash) {
        const ff = getHitFlashFilter();
        if (ff) filters.push(ff);
      }
      this.charRoot.filters = filters;
    }

    const l = actor.layers(v.frame);
    // 人物补帧: a pixel blend of two poses (a short double image, not a real middle pose).
    const bodyMid = v.mid === true && moveClock.midBody;
    const key = `${l.body}|${l.hair}|${l.weapon}|${l.weaponInFront}|${bodyMid}`;
    if (key !== this.key) {
      this.key = key;
      this.loadLayers(l.body, l.hair, l.weapon, l.weaponInFront, bodyMid);
    }
    for (const layer of [this.weaponBack, this.body, this.hair, this.weaponFront]) {
      if (!layer.frame) continue;
      layer.sprite.x = baseX + layer.frame.offX;
      layer.sprite.y = baseY + layer.frame.offY;
    }
    if (this.ghost) return;

    const fetchFn = (lib: string, index: number): FrameTexture | null | Promise<FrameTexture | null> =>
      this.fetchFrame(lib, index);
    const getBase = (): { x: number; y: number } => this.base;
    const isDestroyed = (): boolean => this.root.destroyed;
    this.bubbleSlot.update(actor.bubbleOverlay(now), fetchFn, getBase, isDestroyed);
    this.castSlot.update(actor.castOverlay(), fetchFn, getBase, isDestroyed);
    this.breakSlot.update(actor.weaponBreakOverlay(now), fetchFn, getBase, isDestroyed);
    this.hitSlot.update(actor.hitOverlay(), fetchFn, getBase, isDestroyed, v.mid === true && moveClock.midFrames);
    this.hpBar.update(actor, baseX, baseY, now);
    this.sayBubble.update(actor.activeSay(now), baseX, baseY);
  }

  bodyRect(): Rect | null {
    const f = this.body.frame;
    return f ? { x: this.base.x + f.offX, y: this.base.y + f.offY, w: f.width, h: f.height } : null;
  }

  bodySelect(dx: number, dy: number): boolean {
    const m = this.body.frame ? frameMask(this.body.frame) : null;
    return m !== null && checkSelect(m, dx, dy);
  }

  destroy(): void {
    this.root.destroy({ children: true });
    if (this.detachedOverlay) {
      this.hpBar.view.destroy({ children: true });
      this.sayBubble.container.destroy({ children: true });
    }
    this.label.destroy();
  }

  private getStoneFilter(): ColorMatrixFilter | null {
    if (!this.stoneFilter) this.stoneFilter = createStoneFilter();
    return this.stoneFilter;
  }

  private fetchFrame(lib: string, index: number): FrameTexture | null | Promise<FrameTexture | null> {
    if (isLibraryLoader(this.source)) {
      return this.source.frame(lib, index);
    }
    switch (lib) {
      case BODY_LIB:
        return this.source.body.frame(index);
      case HAIR_LIB:
        return this.source.hair.frame(index);
      case WEAPON_LIB:
        return this.source.weapon.frame(index);
      case MAGIC_LIB:
        return this.source.magic ? this.source.magic.frame(index) : null;
      case MAGIC2_LIB:
        return this.source.magic2 ? this.source.magic2.frame(index) : null;
      default:
        return this.source.other ? this.source.other(lib, index) : null;
    }
  }

  private loadLayers(body: number, hair: number, weapon: number, inFront: boolean, mid = false): void {
    const mine = ++this.seq;
    const safe = (lib: string, idx: number): FrameTexture | null | Promise<FrameTexture | null> => {
      if (idx < 0) return null;
      try {
        return fetchMaybeMid((l, i) => this.fetchFrame(l, i), lib, idx, mid);
      } catch {
        return null;
      }
    };
    const bRes = safe(BODY_LIB, body);
    const hRes = safe(HAIR_LIB, hair);
    const wRes = safe(WEAPON_LIB, weapon);
    if (!isPromise(bRes) && !isPromise(hRes) && !isPromise(wRes)) {
      this.applyLayers(bRes, hRes, wRes, inFront);
      return;
    }
    void Promise.all([
      Promise.resolve(bRes).catch(() => null),
      Promise.resolve(hRes).catch(() => null),
      Promise.resolve(wRes).catch(() => null),
    ]).then(([b, h, w]) => {
      if (mine !== this.seq || this.root.destroyed) return;
      this.applyLayers(b, h, w, inFront);
    });
  }

  private applyLayers(
    b: FrameTexture | null,
    h: FrameTexture | null,
    w: FrameTexture | null,
    inFront: boolean,
  ): void {
    setLayer(this.body, b, this.base);
    setLayer(this.hair, h, this.base);
    setLayer(this.weaponFront, inFront ? w : null, this.base);
    setLayer(this.weaponBack, inFront ? null : w, this.base);
  }
}
