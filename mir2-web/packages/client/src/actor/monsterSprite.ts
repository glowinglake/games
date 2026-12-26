// Pixi sprite for one monster: the body frame of Mon<n> at cell origin + shift + frame offset (TActor.DrawChr,
// Actor.pas:2071-2108; TCatMon.DrawChr AxeMon.pas:674-695), status colour tints / grayscale / hide alpha, and the
// overhead HP bar. Name: only for the focused actor (DrawScrn.pas:330-345), see setNameVisible.
import { type ColorMatrixFilter, Container, type Graphics, Sprite, Text } from 'pixi.js';
import { splitShowName } from '@mir2/shared/game/social';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import { checkSelect, frameMask } from '../assets/frameMask';
import type { FrameTexture } from '../assets/libLoader';
import type { Rect } from '../game/picking';
import { visualFx } from '../game/visualSettings';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { actorZ } from '../map/mapRenderer';
import { mirRgb } from '../ui/palette';
import {
  corpseZ,
  createStoneFilter,
  getHitFlashFilter,
  GHOST_ALPHA,
  OverheadHpBar,
  OverheadSayBubble,
  SmoothVisualState,
  statusVisual,
  type SpriteLike,
  type SpriteOptions,
} from './actorSprite';
import type { MonsterActor } from './monsterActor';

export interface MonsterFrameLoader {
  frame(lib: string, index: number): FrameTexture | null | Promise<FrameTexture | null>;
}

function isPromise<T>(v: T | Promise<T>): v is Promise<T> {
  return v !== null && typeof v === 'object' && typeof (v as Promise<T>).then === 'function';
}

export class MonsterSprite implements SpriteLike {
  readonly root = new Container();
  readonly label = new Text({
    text: '',
    style: { fontFamily: 'monospace', fontSize: 12, fill: 0xffffff, align: 'center', stroke: { color: 0x000000, width: 3 } },
  });
  private readonly body = new Sprite();
  private readonly hpBar = new OverheadHpBar();
  readonly sayBubble = new OverheadSayBubble();
  private stoneFilter: ColorMatrixFilter | null = null;
  private stoneOn = false;
  private flashOn = false;
  private readonly vis = new SmoothVisualState();
  private frameTex: FrameTexture | null = null;
  private lib = '';
  private key = '';
  private seq = 0;
  private base = { x: 0, y: 0 };
  private nameVisible = false;

  private readonly ghost: boolean;
  private readonly detachedOverlay: boolean;

  constructor(private readonly loader: MonsterFrameLoader, opts: SpriteOptions = {}) {
    this.ghost = opts.ghost === true;
    this.detachedOverlay = !this.ghost && Boolean(opts.overlayParent);
    this.label.anchor.set(0.5, 0);
    this.label.visible = false;
    this.body.visible = false;
    if (this.ghost) {
      this.root.alpha = GHOST_ALPHA;
      this.root.addChild(this.body);
      return;
    }
    this.root.addChild(this.body);
    const overlayHost = opts.overlayParent ?? this.root;
    overlayHost.addChild(this.hpBar.view, this.sayBubble.container);
  }

  get bodySprite(): Sprite {
    return this.body;
  }

  get hpBarGraphics(): Graphics {
    return this.hpBar.graphics;
  }

  setNameVisible(v: boolean): void {
    this.nameVisible = v;
  }

  sync(actor: MonsterActor, now = 0): void {
    this.update(actor, now);
  }

  update(actor: MonsterActor, now = 0): void {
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
    this.label.visible = !actor.death && actor.name !== '' && (this.nameVisible || actor.raceImg === RCC_MERCHANT);
    this.label.x = baseX + 24;
    this.label.y = desc !== '' ? baseY - 31 : baseY - 17;

    const sv = statusVisual(actor.status);
    const targetAlpha = actor.death && visualFx.combatFx ? sv.alpha * 0.85 : sv.alpha;
    this.vis.update(targetAlpha, sv.tint, now, !this.ghost && visualFx.combatFx);
    this.body.tint = this.vis.tint;
    this.body.alpha = this.vis.alpha;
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
      this.body.filters = filters;
    }

    const lib = actor.library;
    const index = actor.bodyIndex(v.frame);
    const key = `${lib}|${index}`;
    if (key !== this.key) {
      if (lib !== this.lib) this.applyFrame(null, true);
      this.key = key;
      this.lib = lib;
      this.load(lib, index);
    }
    if (this.frameTex) {
      this.body.x = baseX + this.frameTex.offX;
      this.body.y = baseY + this.frameTex.offY;
    }
    if (this.ghost) return;
    this.hpBar.update(actor, baseX, baseY, now);
    this.sayBubble.update(actor.activeSay(now), baseX, baseY);
  }

  bodyRect(): Rect | null {
    const f = this.frameTex;
    return f ? { x: this.base.x + f.offX, y: this.base.y + f.offY, w: f.width, h: f.height } : null;
  }

  bodySelect(dx: number, dy: number): boolean {
    const m = this.frameTex ? frameMask(this.frameTex) : null;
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

  private load(lib: string, index: number): void {
    const mine = ++this.seq;
    let res: FrameTexture | null | Promise<FrameTexture | null>;
    try {
      res = this.loader.frame(lib, index);
    } catch {
      res = null; // library not converted: draw nothing (like a missing .wil in Delphi)
    }
    if (isPromise(res)) {
      void res
        .then((f) => {
          if (mine !== this.seq || this.root.destroyed) return;
          this.applyFrame(f);
        })
        .catch(() => {
          if (mine !== this.seq || this.root.destroyed) return;
          this.applyFrame(null);
        });
    } else {
      this.applyFrame(res);
    }
  }

  /**
   * Shows frame f. The archive libraries are partial downloads (many die, struck and death frames are empty), so a
   * missing frame keeps the last frame of the same library on screen instead of hiding the monster; `clear` hides it.
   */
  private applyFrame(f: FrameTexture | null, clear = false): void {
    if (!f && !clear && this.frameTex) return;
    this.frameTex = f;
    this.body.visible = f !== null;
    if (f) {
      this.body.texture = f.texture;
      this.body.x = this.base.x + f.offX;
      this.body.y = this.base.y + f.offY;
    }
  }
}
