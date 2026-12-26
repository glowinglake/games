// Client magic projectiles, explosions, beams, amulets and teleport effects ported from
// MirClient/magiceff.pas, PlayScn.pas:1497-1790 (NewMagic) and Actor.pas:1655-1673, 2590-2609.
// Renders into `container` in MapRenderer.world coordinates: tile (cx, cy) sits at (cx * 48, cy * 32)
// and each sprite draws at (x + frame.offX, y + frame.offY), matching ScreenXYfromMCXY (+UNIT/2)
// combined with DrawEff (-UNIT/2).
import { Container, Graphics, Sprite } from 'pixi.js';
import { magicSound, S_SPACEMOVE_IN, S_SPACEMOVE_OUT } from '@mir2/shared/assets/sounds';
import { areaScale, SKILL_EARTHFIRE, SKILL_LIGHTFLOWER } from '@mir2/shared/game/magic';
import { bankersRound } from '@mir2/shared/util/delphi';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { getFlyDirection16 } from './flyDirection';

/** Synchronous frame lookup over a preloaded library ('magic' or 'magic2'). */
export interface LoadedLibrary {
  frame(index: number): FrameTexture | null;
}

/** Preloads every chunk of `lib` from `LibraryLoader` so frame lookups are synchronous during effect ticks. */
export async function loadLibrary(loader: LibraryLoader, lib: string): Promise<LoadedLibrary> {
  const m = await loader.manifest(lib);
  await Promise.all(m.chunks.map((_, c) => loader.frame(lib, c * m.chunkSize)));
  const frames = await Promise.all(Array.from({ length: m.frameCount }, (_, i) => loader.frame(lib, i)));
  return {
    frame(index: number): FrameTexture | null {
      return index >= 0 && index < frames.length ? frames[index] : null;
    },
  };
}

// TMagicType (magiceff.pas:140-146).
export const MT_READY = 0;
export const MT_FLY = 1;
export const MT_EXPLOSION = 2;
export const MT_FLY_AXE = 3;
export const MT_FIRE_WIND = 4;
export const MT_FIRE_GUN = 5;
export const MT_LIGHTING_THUNDER = 6;
export const MT_THUNDER = 7;
export const MT_EXPLO_BUJAUK = 8;
export const MT_BUJAUK_GROUND = 9;
export const MT_KYULKAI = 10;

// Sprite index constants (magiceff.pas:16-18, 26, Actor.pas:28-29).
export const FLY_BASE = 10;
export const EXPLOSION_BASE = 170;
export const FIRE_GUN_BASE = 930;
export const FIRE_GUN_FRAMES = 6;
export const LIGHTING_THUNDER_BASE = 970;
export const THUNDER_BASE = 10;
export const BUJAUK_FLY_BASE = 1160;
export const SPACEMOVE_HIDE_BASE = 1590;
export const SPACEMOVE_SHOW_BASE = 1600;
/** SM_SPACEMOVE_HIDE / SHOW (传送戒指 @move, Actor.pas:1650-1666): TScrollHideEffect(250) / TCharEffect(260). */
export const SPACEMOVE_RING_HIDE_BASE = 250;
export const SPACEMOVE_RING_SHOW_BASE = 260;
export const MAG_BUBBLE_BASE = 3890;
export const MAG_BUBBLE_STRUCK_BASE = 3900;
export const MAX_FLY_LIFETIME_MS = 10_000;
/** AxeMon.pas:595-630, 725-770 / magiceff.pas:15-50, ClMain.pas:6704-6712 (monster projectiles & SM_716). */
export const FLY_OMA_AXE_BASE = 447;
export const THORN_BASE = 2967;
export const ARCHER_ARROW_BASE = 272;
export const EFFECT_HUM_SPIKE_BASE = 410;

const EMPTY_LIB: LoadedLibrary = { frame: () => null };

/** EffectBase[effect - 1] for 1.76 effect numbers 1..31 (magiceff.pas:65-96). */
export const EFFECT_BASE: readonly number[] = [
  0,    // 1  Fireball
  200,  // 2  Healing
  400,  // 3  Great Fireball
  600,  // 4  Poisoning
  0,    // 5  Slaying (warrior)
  900,  // 6  Repulsion
  920,  // 7  Hellfire
  940,  // 8  Lightning Beam
  20,   // 9  Thunderbolt (magic2)
  940,  // 10 Soul Fireball
  940,  // 11 Soul Shield
  940,  // 12 Bless Armour
  0,    // 13 Thrusting (warrior)
  1380, // 14 Trap Hexagon
  1500, // 15 Summon Skeleton
  1520, // 16 Hide
  940,  // 17 Mass Hide
  1560, // 18 Taming
  1590, // 19 Teleport
  1620, // 20 Fire Wall
  1650, // 21 Fire Explosion
  1680, // 22 Thunder Storm
  0,    // 23 Half Moon (warrior)
  0,    // 24 Flaming Sword (warrior)
  0,    // 25 Shoulder Dash (warrior)
  3960, // 26 Spiritual Revelation (Show HP)
  1790, // 27 Mass Healing
  0,    // 28 Summon Shinsu (magic2)
  3880, // 29 Magic Shield
  3920, // 30 Turn Undead
  3840, // 31 Ice Storm
];

/** HitEffectBase for 1.76 warrior swings: Slaying, Thrusting, Half Moon, Flaming Sword (magiceff.pas:127-132). */
export const HIT_EFFECT_BASE: readonly number[] = [800, 1410, 1700, 3480];

/** GetEffectBase (magiceff.pas:319-373) for 1-based `effect` (1..31). */
export function getEffectBase(effect: number): { lib: 'magic' | 'magic2'; base: number } {
  const idx = effect - 1;
  const base = idx >= 0 && idx < EFFECT_BASE.length ? EFFECT_BASE[idx] : 0;
  const lib = effect === 9 || effect === 28 ? 'magic2' : 'magic';
  return { lib, base };
}

export interface EffectManagerOptions {
  magic: LoadedLibrary;
  magic2: LoadedLibrary;
  effect?: LoadedLibrary;
  mon3?: LoadedLibrary;
  mon14?: LoadedLibrary;
  actorWorldPos?: (actorId: number, now: number) => { x: number; y: number } | null;
  onSound?: (soundId: number) => void;
  /** Client visual polish (not Delphi): cross-fade additive spell frames and draw subtle projectile spark trails. */
  smoothEffects?: boolean;
}

export interface MagicEffectRequest {
  magicId: number;
  effectType: number;
  effect: number;
  startX: number;
  startY: number;
  targetX: number;
  targetY: number;
  targetId: number;
  /** Not Delphi: the area radius of a spell a player wizard cast bigger (SM_MAGICFIRE); the explosion is drawn larger. */
  radius?: number;
}

export interface DebugMagicEffect {
  effectType: number;
  effect: number;
  phase: 'fly' | 'boom';
  x: number;
  y: number;
  targetId: number;
}

interface FlyBoomEffect {
  kind: 'flyBoom';
  /** Not Delphi: the explosion is drawn this many times larger around its cell (areaScale; default 1). */
  scale?: number;
  magicId: number;
  effectType: number;
  effect: number;
  lib: LoadedLibrary;
  flyBase: number;
  flyDirStride: number;
  flyFrames: number;
  flyFrameMs: number;
  flyAdditive: boolean;
  hideRadiusPx: number;
  boomBase: number;
  boomFrames: number;
  boomFrameMs: number;
  boomAdditive: boolean;
  homing: boolean;
  followsTarget: boolean;
  targetId: number;
  fireX: number;
  fireY: number;
  targetX: number;
  targetY: number;
  x: number;
  y: number;
  flyXf: number;
  flyYf: number;
  firedisX: number;
  firedisY: number;
  dir16: number;
  oldDir16: number;
  prevDisX: number;
  prevDisY: number;
  everHomed: boolean;
  phase: 'fly' | 'boom';
  startTime: number;
  frameTime: number;
  boomStart: number;
  lastTrailAt: number;
  sprite: Sprite;
  blendSprite: Sprite | null;
}

interface BeamEffect {
  kind: 'beam';
  effectType: number;
  effect: number;
  targetId: number;
  x: number;
  y: number;
  dir16: number;
  startTime: number;
  sprite: Sprite;
  blendSprite: Sprite | null;
}

interface TrailParticle {
  dot: Graphics;
  startAt: number;
  lifeMs: number;
}

interface FireNode {
  x: number;
  y: number;
  fireNumber: number;
}

interface FireGunEffect {
  kind: 'fireGun';
  effectType: number;
  effect: number;
  targetId: number;
  fireX: number;
  fireY: number;
  x: number;
  y: number;
  firedisX: number;
  firedisY: number;
  startTime: number;
  stepTime: number;
  outOfOil: boolean;
  nodes: FireNode[];
  group: Container;
  sprites: Sprite[];
}

type ActiveEffect = FlyBoomEffect | BeamEffect | FireGunEffect;

/** magiceff.pas:648-658: scales (dx, dy) so the major axis has magnitude 500. */
function scaledDis(dx: number, dy: number): [number, number] {
  const tax = dx !== 0 ? Math.abs(dx) : 1;
  const tay = dy !== 0 ? Math.abs(dy) : 1;
  if (Math.abs(dx) > Math.abs(dy)) {
    return [bankersRound(dx * (500 / tax)), bankersRound(dy * (500 / tax))];
  }
  return [bankersRound(dx * (500 / tay)), bankersRound(dy * (500 / tay))];
}

/** magiceff.pas:679-687 OverThrough: true when the direction to target flipped by >= 2 steps (wrapping 0 <-> 15). */
function overThrough(oldDir: number, newDir: number): boolean {
  if (Math.abs(oldDir - newDir) >= 2) {
    if ((oldDir === 0 && newDir === 15) || (oldDir === 15 && newDir === 0)) return false;
    return true;
  }
  return false;
}

function applyFrame(sprite: Sprite, ft: FrameTexture | null, x: number, y: number, additive: boolean, alpha = 1): void {
  sprite.blendMode = additive ? 'add' : 'normal';
  if (!ft || alpha <= 0.005) {
    sprite.visible = false;
    return;
  }
  sprite.texture = ft.texture;
  sprite.x = x + ft.offX;
  sprite.y = y + ft.offY;
  sprite.alpha = alpha;
  sprite.visible = true;
}

function explosionConfig(effect: number): { base: number; frames: number; frameMs: number; followsTarget: boolean } {
  switch (effect) {
    case 18: // Taming (PlayScn.pas:1548-1554)
      return { base: 1564, frames: 16, frameMs: 60, followsTarget: true };
    case 21: // Fire Explosion (PlayScn.pas:1556-1563)
      return { base: 1660, frames: 20, frameMs: 80, followsTarget: false };
    case 26: // Spiritual Revelation (PlayScn.pas:1565-1572)
      return { base: 3990, frames: 10, frameMs: 80, followsTarget: true };
    case 27: // Mass Healing (PlayScn.pas:1574-1581)
      return { base: 1800, frames: 10, frameMs: 80, followsTarget: false };
    case 30: // Turn Undead (PlayScn.pas:1583-1590)
      return { base: 3930, frames: 16, frameMs: 80, followsTarget: true };
    case 31: // Ice Storm (PlayScn.pas:1592-1599)
      return { base: 3850, frames: 20, frameMs: 80, followsTarget: false };
    default: // Default: EffectBase[effect - 1] + 170, 10@80ms on target (Healing 370, Poisoning 770)
      return { base: getEffectBase(effect).base + EXPLOSION_BASE, frames: 10, frameMs: 80, followsTarget: true };
  }
}

export class EffectManager {
  readonly container = new Container();
  smoothEffects: boolean;
  /**
   * Not Delphi (visual setting 补帧动画): the preloaded `magic_mid` library (assets: npm run mid-frames). When set,
   * 'magic' effects show frame i in the first half of its time and the in-between frame i of magic_mid in the
   * second half, in place of the cross-fade.
   */
  magicMid: LoadedLibrary | null = null;
  private readonly magic: LoadedLibrary;
  private readonly magic2: LoadedLibrary;
  private readonly effectLib: LoadedLibrary;
  private readonly mon3Lib: LoadedLibrary;
  private readonly mon14Lib: LoadedLibrary;
  private readonly actorWorldPos?: (actorId: number, now: number) => { x: number; y: number } | null;
  private readonly onSound?: (soundId: number) => void;
  private readonly effects: ActiveEffect[] = [];
  private readonly trails: TrailParticle[] = [];

  constructor(opts: EffectManagerOptions) {
    this.smoothEffects = opts.smoothEffects === true;
    this.magic = opts.magic;
    this.magic2 = opts.magic2;
    this.effectLib = opts.effect ?? EMPTY_LIB;
    this.mon3Lib = opts.mon3 ?? EMPTY_LIB;
    this.mon14Lib = opts.mon14 ?? EMPTY_LIB;
    this.actorWorldPos = opts.actorWorldPos;
    this.onSound = opts.onSound;
  }

  /** SM_FLYAXE monster projectile (DualAxe raceImg 15, ThornDark raceImg 22, Archer / ArcherGuard). */
  spawnFlyAxe(
    opts: { raceImg: number; startX: number; startY: number; targetX: number; targetY: number; targetId: number },
    now: number,
  ): void {
    const startWorldX = opts.startX * UNIT_X;
    const startWorldY = opts.startY * UNIT_Y;
    const tileTargetX = opts.targetX * UNIT_X;
    const tileTargetY = opts.targetY * UNIT_Y;
    const isAxe = opts.raceImg === 15;
    const isThorn = opts.raceImg === 22;
    this.addFlyBoom({
      magicId: 0,
      effectType: MT_FLY_AXE,
      effect: opts.raceImg,
      lib: isAxe || isThorn ? this.mon3Lib : this.effectLib,
      flyBase: isAxe ? FLY_OMA_AXE_BASE : isThorn ? THORN_BASE : ARCHER_ARROW_BASE,
      flyDirStride: isAxe || isThorn ? 10 : 1,
      flyFrames: isAxe || isThorn ? 4 : 1,
      flyFrameMs: isAxe || isThorn ? 50 : 30,
      flyAdditive: false,
      hideRadiusPx: isAxe || isThorn ? 65 : 40,
      boomBase: 0,
      boomFrames: 0,
      boomFrameMs: 0,
      boomAdditive: false,
      homing: opts.targetId !== 0,
      followsTarget: false,
      targetId: opts.targetId,
      startWorldX,
      startWorldY,
      tileTargetX,
      tileTargetY,
      phase: 'fly',
      now,
    });
  }

  /** SM_LIGHTING monster lightning beam (LightingZombi raceImg 21). */
  spawnMonsterLightning(
    opts: { startX: number; startY: number; targetX: number; targetY: number; targetId: number },
    now: number,
  ): void {
    this.spawn({ magicId: 0, effectType: MT_LIGHTING_THUNDER, effect: 8, ...opts }, now);
  }

  /** SM_716 DrawEffectHum (ClMain.pas:6694-6712): monster/ground spike normal draw at tile (x, y). */
  spawnEffectHum(nType: number, x: number, y: number, now: number): void {
    const tileX = x * UNIT_X;
    const tileY = y * UNIT_Y;
    if (nType === 2 || nType === 3) {
      if (nType === 3) this.onSound?.(48);
      this.addFixedExplosion({
        magicId: 0,
        effectType: MT_EXPLOSION,
        effect: nType,
        lib: this.magic2,
        boomBase: nType === 2 ? 670 : 690,
        boomFrames: 10,
        boomFrameMs: 150,
        boomAdditive: false,
        followsTarget: false,
        targetId: 0,
        tileX,
        tileY,
        now,
      });
      return;
    }
    this.addFixedExplosion({
      magicId: 0,
      effectType: MT_EXPLOSION,
      effect: nType,
      lib: this.mon14Lib,
      boomBase: EFFECT_HUM_SPIKE_BASE,
      boomFrames: 6,
      boomFrameMs: 120,
      boomAdditive: false,
      followsTarget: false,
      targetId: 0,
      tileX,
      tileY,
      now,
    });
  }

  spawn(req: MagicEffectRequest, now: number): void {
    const startWorldX = req.startX * UNIT_X;
    const startWorldY = req.startY * UNIT_Y;
    const tileTargetX = req.targetX * UNIT_X;
    const tileTargetY = req.targetY * UNIT_Y;

    switch (req.effectType) {
      case MT_FLY: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 1));
        const base = getEffectBase(req.effect).base;
        this.addFlyBoom({
          magicId: req.magicId,
          effectType: req.effectType,
          effect: req.effect,
          lib: this.magic,
          flyBase: base + FLY_BASE,
          flyDirStride: 10,
          flyFrames: 6,
          flyFrameMs: 50,
          flyAdditive: true,
          hideRadiusPx: 0,
          boomBase: base + EXPLOSION_BASE,
          boomFrames: 10,
          boomFrameMs: 50,
          homing: req.targetId !== 0,
          followsTarget: req.targetId !== 0,
          targetId: req.targetId,
          startWorldX,
          startWorldY,
          tileTargetX,
          tileTargetY,
          phase: 'fly',
          now,
        });
        return;
      }

      case MT_EXPLOSION: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 2));
        const cfg = explosionConfig(req.effect);
        const targetId = cfg.followsTarget ? req.targetId : 0;
        this.addFixedExplosion({
          magicId: req.magicId,
          effectType: req.effectType,
          effect: req.effect,
          lib: this.magic,
          boomBase: cfg.base,
          boomFrames: cfg.frames,
          boomFrameMs: cfg.frameMs,
          followsTarget: cfg.followsTarget && targetId !== 0,
          targetId,
          tileX: tileTargetX,
          tileY: tileTargetY,
          scale: areaScale(req.radius ?? 0),
          now,
        });
        return;
      }

      case MT_FIRE_WIND: {
        if (req.magicId === SKILL_EARTHFIRE || req.magicId === SKILL_LIGHTFLOWER) {
          this.onSound?.(magicSound(req.magicId, 1));
        }
        return;
      }

      case MT_FIRE_GUN: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 2));
        const [firedisX, firedisY] = scaledDis(tileTargetX - startWorldX, tileTargetY - startWorldY);
        const group = new Container();
        const sprites = Array.from({ length: FIRE_GUN_FRAMES }, () => {
          const s = new Sprite();
          s.visible = false;
          s.blendMode = 'add';
          group.addChild(s);
          return s;
        });
        this.container.addChild(group);
        const eff: FireGunEffect = {
          kind: 'fireGun',
          effectType: req.effectType,
          effect: req.effect,
          targetId: 0,
          fireX: startWorldX,
          fireY: startWorldY,
          x: startWorldX,
          y: startWorldY,
          firedisX,
          firedisY,
          startTime: now,
          stepTime: now,
          outOfOil: false,
          nodes: [{ x: startWorldX, y: startWorldY, fireNumber: 1 }],
          group,
          sprites,
        };
        this.syncFireGun(eff, now);
        this.effects.push(eff);
        return;
      }

      case MT_LIGHTING_THUNDER: {
        const tp = req.targetId !== 0 ? (this.actorWorldPos?.(req.targetId, now) ?? null) : null;
        const tx = tp ? tp.x : tileTargetX;
        const ty = tp ? tp.y : tileTargetY;
        const dir16 = getFlyDirection16(startWorldX, startWorldY, tx, ty);
        const sprite = new Sprite();
        sprite.visible = false;
        sprite.blendMode = 'add';
        this.container.addChild(sprite);
        const eff: BeamEffect = {
          kind: 'beam',
          effectType: req.effectType,
          effect: req.effect,
          targetId: req.targetId,
          x: startWorldX,
          y: startWorldY,
          dir16,
          startTime: now,
          sprite,
          blendSprite: null,
        };
        this.syncBeam(eff, 0, 0);
        this.effects.push(eff);
        return;
      }

      case MT_THUNDER: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 2));
        this.addFixedExplosion({
          magicId: req.magicId,
          effectType: req.effectType,
          effect: req.effect,
          lib: this.magic2,
          boomBase: THUNDER_BASE,
          boomFrames: 6,
          boomFrameMs: 50,
          followsTarget: req.targetId !== 0,
          targetId: req.targetId,
          tileX: tileTargetX,
          tileY: tileTargetY,
          now,
        });
        return;
      }

      case MT_EXPLO_BUJAUK: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 1));
        const boomBase = req.effect === 17 ? 1540 : 1360;
        this.addFlyBoom({
          magicId: req.magicId,
          effectType: req.effectType,
          effect: req.effect,
          lib: this.magic,
          flyBase: BUJAUK_FLY_BASE,
          flyDirStride: 10,
          flyFrames: 3,
          flyFrameMs: 50,
          flyAdditive: false,
          hideRadiusPx: 30,
          boomBase,
          boomFrames: 10,
          boomFrameMs: 50,
          homing: req.targetId !== 0,
          followsTarget: req.targetId !== 0,
          targetId: req.targetId,
          startWorldX,
          startWorldY,
          tileTargetX,
          tileTargetY,
          phase: 'fly',
          now,
        });
        return;
      }

      case MT_BUJAUK_GROUND: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 1));
        // Soul Shield (effect 11) -> 1160 + 16*10 = 1320; Bless Armour (effect 12) -> 1160 + 18*10 = 1340.
        const boomBase = req.effect === 11 ? 1320 : 1340;
        this.addFlyBoom({
          magicId: req.magicId,
          effectType: req.effectType,
          effect: req.effect,
          lib: this.magic,
          flyBase: BUJAUK_FLY_BASE,
          flyDirStride: 10,
          flyFrames: 3,
          flyFrameMs: 50,
          flyAdditive: false,
          hideRadiusPx: 30,
          boomBase,
          boomFrames: 16,
          boomFrameMs: 50,
          homing: false,
          followsTarget: false,
          targetId: 0,
          startWorldX,
          startWorldY,
          tileTargetX,
          tileTargetY,
          phase: 'fly',
          now,
        });
        return;
      }

      case MT_KYULKAI: {
        if (req.magicId > 0) this.onSound?.(magicSound(req.magicId, 2));
        return;
      }

      default:
        return;
    }
  }

  /**
   * SM_SPACEMOVE_HIDE2 (Actor.pas:1655-1659): TScrollHideEffect(1590, 10, x, y) @ 30 ms + S_SPACEMOVE_OUT (109).
   * ring: SM_SPACEMOVE_HIDE (1650-1654), frame 250.
   */
  spawnSpaceMoveHide(x: number, y: number, now: number, ring = false): void {
    this.onSound?.(S_SPACEMOVE_OUT);
    this.addFixedExplosion({
      magicId: 0,
      effectType: MT_EXPLOSION,
      effect: 19,
      lib: this.magic,
      boomBase: ring ? SPACEMOVE_RING_HIDE_BASE : SPACEMOVE_HIDE_BASE,
      boomFrames: 10,
      boomFrameMs: 30,
      followsTarget: false,
      targetId: 0,
      tileX: x * UNIT_X,
      tileY: y * UNIT_Y,
      now,
    });
  }

  /**
   * SM_SPACEMOVE_SHOW2 (Actor.pas:1667-1673): TCharEffect(1600, 10, actor) @ 30 ms + S_SPACEMOVE_IN (110).
   * ring: SM_SPACEMOVE_SHOW (1660-1666), frame 260.
   */
  spawnSpaceMoveShow(x: number, y: number, actorId: number, now: number, ring = false): void {
    this.onSound?.(S_SPACEMOVE_IN);
    this.addFixedExplosion({
      magicId: 0,
      effectType: MT_EXPLOSION,
      effect: 19,
      lib: this.magic,
      boomBase: ring ? SPACEMOVE_RING_SHOW_BASE : SPACEMOVE_SHOW_BASE,
      boomFrames: 10,
      boomFrameMs: 30,
      followsTarget: actorId !== 0,
      targetId: actorId,
      tileX: x * UNIT_X,
      tileY: y * UNIT_Y,
      now,
    });
  }

  update(now: number): void {
    for (let i = this.effects.length - 1; i >= 0; i--) {
      const eff = this.effects[i];
      if (!this.tickEffect(eff, now)) {
        this.destroyEffect(eff);
        this.effects.splice(i, 1);
      }
    }
    for (let i = this.trails.length - 1; i >= 0; i--) {
      const tr = this.trails[i];
      const t = (now - tr.startAt) / tr.lifeMs;
      if (t >= 1 || !this.smoothEffects) {
        tr.dot.destroy();
        this.trails.splice(i, 1);
        continue;
      }
      const k = 1 - Math.max(0, t);
      tr.dot.alpha = k * 0.72;
      tr.dot.scale.set(0.4 + k * 0.85);
    }
  }

  clear(): void {
    for (const eff of this.effects) this.destroyEffect(eff);
    this.effects.length = 0;
    for (const tr of this.trails) tr.dot.destroy();
    this.trails.length = 0;
  }

  debugEffects(): DebugMagicEffect[] {
    return this.effects.map((e) => ({
      effectType: e.effectType,
      effect: e.effect,
      phase: e.kind === 'flyBoom' ? e.phase : e.kind === 'fireGun' ? 'fly' : 'boom',
      x: e.x,
      y: e.y,
      targetId: e.targetId,
    }));
  }

  private addFlyBoom(p: {
    magicId: number;
    effectType: number;
    effect: number;
    lib: LoadedLibrary;
    flyBase: number;
    flyDirStride: number;
    flyFrames: number;
    flyFrameMs: number;
    flyAdditive: boolean;
    hideRadiusPx: number;
    boomBase: number;
    boomFrames: number;
    boomFrameMs: number;
    boomAdditive?: boolean;
    homing: boolean;
    followsTarget: boolean;
    targetId: number;
    startWorldX: number;
    startWorldY: number;
    tileTargetX: number;
    tileTargetY: number;
    phase: 'fly' | 'boom';
    now: number;
  }): void {
    const tp = p.homing && p.targetId !== 0 ? (this.actorWorldPos?.(p.targetId, p.now) ?? null) : null;
    const targetX = tp ? tp.x : p.tileTargetX;
    const targetY = tp ? tp.y : p.tileTargetY;
    const [firedisX, firedisY] = scaledDis(targetX - p.startWorldX, targetY - p.startWorldY);
    const dir16 = getFlyDirection16(p.startWorldX, p.startWorldY, targetX, targetY);
    const sprite = new Sprite();
    sprite.visible = false;
    this.container.addChild(sprite);
    const eff: FlyBoomEffect = {
      kind: 'flyBoom',
      magicId: p.magicId,
      effectType: p.effectType,
      effect: p.effect,
      lib: p.lib,
      flyBase: p.flyBase,
      flyDirStride: p.flyDirStride,
      flyFrames: p.flyFrames,
      flyFrameMs: p.flyFrameMs,
      flyAdditive: p.flyAdditive,
      hideRadiusPx: p.hideRadiusPx,
      boomBase: p.boomBase,
      boomFrames: p.boomFrames,
      boomFrameMs: p.boomFrameMs,
      boomAdditive: p.boomAdditive ?? true,
      homing: p.homing,
      followsTarget: p.followsTarget,
      targetId: p.targetId,
      fireX: p.startWorldX,
      fireY: p.startWorldY,
      targetX,
      targetY,
      x: p.startWorldX,
      y: p.startWorldY,
      flyXf: p.startWorldX,
      flyYf: p.startWorldY,
      firedisX,
      firedisY,
      dir16,
      oldDir16: dir16,
      prevDisX: 99999,
      prevDisY: 99999,
      everHomed: tp !== null,
      phase: p.phase,
      startTime: p.now,
      frameTime: p.now,
      boomStart: p.now,
      lastTrailAt: p.now,
      sprite,
      blendSprite: null,
    };
    this.syncFlyBoom(eff, p.now);
    this.effects.push(eff);
  }

  private addFixedExplosion(p: {
    magicId: number;
    effectType: number;
    effect: number;
    lib: LoadedLibrary;
    boomBase: number;
    boomFrames: number;
    boomFrameMs: number;
    boomAdditive?: boolean;
    followsTarget: boolean;
    targetId: number;
    tileX: number;
    tileY: number;
    /** Not Delphi: draw the explosion this many times larger around its cell (areaScale). */
    scale?: number;
    now: number;
  }): void {
    const tp = p.followsTarget && p.targetId !== 0 ? (this.actorWorldPos?.(p.targetId, p.now) ?? null) : null;
    const x = tp ? tp.x : p.tileX;
    const y = tp ? tp.y : p.tileY;
    const sprite = new Sprite();
    sprite.visible = false;
    sprite.blendMode = (p.boomAdditive ?? true) ? 'add' : 'normal';
    this.container.addChild(sprite);
    const eff: FlyBoomEffect = {
      kind: 'flyBoom',
      magicId: p.magicId,
      effectType: p.effectType,
      effect: p.effect,
      lib: p.lib,
      flyBase: 0,
      flyDirStride: 0,
      flyFrames: 1,
      flyFrameMs: p.boomFrameMs,
      flyAdditive: true,
      hideRadiusPx: 0,
      boomBase: p.boomBase,
      boomFrames: p.boomFrames,
      boomFrameMs: p.boomFrameMs,
      boomAdditive: p.boomAdditive ?? true,
      homing: false,
      followsTarget: p.followsTarget,
      targetId: p.targetId,
      fireX: x,
      fireY: y,
      targetX: x,
      targetY: y,
      x,
      y,
      flyXf: x,
      flyYf: y,
      firedisX: 0,
      firedisY: 0,
      dir16: 0,
      oldDir16: 0,
      prevDisX: 0,
      prevDisY: 0,
      everHomed: false,
      phase: 'boom',
      startTime: p.now,
      frameTime: p.now,
      boomStart: p.now,
      lastTrailAt: p.now,
      sprite,
      blendSprite: null,
      scale: p.scale,
    };
    this.syncFlyBoom(eff, p.now);
    this.effects.push(eff);
  }

  private tickEffect(eff: ActiveEffect, now: number): boolean {
    if (now - eff.startTime > MAX_FLY_LIFETIME_MS) return false;

    if (eff.kind === 'beam') {
      const elapsed = Math.max(0, now - eff.startTime);
      const curFrame = Math.floor(elapsed / 50);
      if (curFrame >= 10) return false;
      const frac = (elapsed % 50) / 50;
      this.syncBeam(eff, curFrame, frac);
      return true;
    }

    if (eff.kind === 'fireGun') {
      while (now - eff.stepTime >= 50) {
        eff.stepTime += 50;
        const elapsed = eff.stepTime - eff.startTime;
        const nextX = eff.fireX + bankersRound((eff.firedisX / 900) * elapsed);
        const nextY = eff.fireY + bankersRound((eff.firedisY / 900) * elapsed);
        for (const n of eff.nodes) n.fireNumber++;
        eff.nodes = eff.nodes.filter((n) => n.fireNumber <= FIRE_GUN_FRAMES);
        if (!eff.outOfOil) {
          if (elapsed > 800) {
            eff.outOfOil = true;
          } else {
            eff.x = nextX;
            eff.y = nextY;
            eff.nodes.unshift({ x: eff.x, y: eff.y, fireNumber: 1 });
            if (eff.nodes.length > FIRE_GUN_FRAMES) eff.nodes.length = FIRE_GUN_FRAMES;
            if (
              elapsed >= 800 ||
              Math.abs(eff.x - eff.fireX) >= 5 * UNIT_X ||
              Math.abs(eff.y - eff.fireY) >= 5 * UNIT_Y
            ) {
              eff.outOfOil = true;
            }
          }
        }
        if (eff.outOfOil && eff.nodes.length === 0) return false;
      }
      this.syncFireGun(eff, now);
      return true;
    }

    // FlyBoomEffect
    if (eff.phase === 'fly') {
      const ms = Math.max(0, now - eff.frameTime);
      eff.frameTime = now;
      const oldX = eff.x;
      const oldY = eff.y;
      const tp = eff.homing && eff.targetId !== 0 ? (this.actorWorldPos?.(eff.targetId, now) ?? null) : null;

      if (tp) {
        eff.everHomed = true;
        eff.targetX = tp.x;
        eff.targetY = tp.y;
        const [newDisX, newDisY] = scaledDis(eff.targetX - eff.x, eff.targetY - eff.y);
        if (eff.firedisX < newDisX) eff.firedisX += Math.max(1, Math.trunc((newDisX - eff.firedisX) / 10));
        if (eff.firedisX > newDisX) eff.firedisX -= Math.max(1, Math.trunc((eff.firedisX - newDisX) / 10));
        if (eff.firedisY < newDisY) eff.firedisY += Math.max(1, Math.trunc((newDisY - eff.firedisY) / 10));
        if (eff.firedisY > newDisY) eff.firedisY -= Math.max(1, Math.trunc((eff.firedisY - newDisY) / 10));
        eff.flyXf += (eff.firedisX / 700) * ms;
        eff.flyYf += (eff.firedisY / 700) * ms;
        eff.x = bankersRound(eff.flyXf);
        eff.y = bankersRound(eff.flyYf);
      } else if (eff.everHomed) {
        eff.flyXf += (eff.firedisX / 900) * ms;
        eff.flyYf += (eff.firedisY / 900) * ms;
        eff.x = bankersRound(eff.flyXf);
        eff.y = bankersRound(eff.flyYf);
      } else {
        const elapsed = Math.max(0, now - eff.startTime);
        eff.flyXf = eff.fireX + (eff.firedisX / 900) * elapsed;
        eff.flyYf = eff.fireY + (eff.firedisY / 900) * elapsed;
        eff.x = bankersRound(eff.flyXf);
        eff.y = bankersRound(eff.flyYf);
      }

      const adx = Math.abs(eff.targetX - eff.x);
      const ady = Math.abs(eff.targetY - eff.y);
      const moved = eff.x !== oldX || eff.y !== oldY;
      const passDir16 = getFlyDirection16(eff.x, eff.y, eff.targetX, eff.targetY);
      if (
        (adx <= 15 && ady <= 15) ||
        (moved && adx >= eff.prevDisX && ady >= eff.prevDisY) ||
        (moved && overThrough(eff.oldDir16, passDir16))
      ) {
        if (eff.boomFrames <= 0) return false;
        eff.phase = 'boom';
        eff.boomStart = now;
        eff.x = eff.targetX;
        eff.y = eff.targetY;
        if (eff.magicId > 0) this.onSound?.(magicSound(eff.magicId, 2));
      } else if (moved) {
        eff.prevDisX = adx;
        eff.prevDisY = ady;
        eff.oldDir16 = passDir16;
      }
    }

    if (eff.phase === 'boom') {
      const curFrame = Math.floor(Math.max(0, now - eff.boomStart) / eff.boomFrameMs);
      if (curFrame >= eff.boomFrames) return false;
      if (eff.followsTarget && eff.targetId !== 0) {
        const tp = this.actorWorldPos?.(eff.targetId, now) ?? null;
        if (tp) {
          eff.x = tp.x;
          eff.y = tp.y;
        }
      }
    }

    this.syncFlyBoom(eff, now);
    return true;
  }

  private ensureBlendSprite(eff: FlyBoomEffect | BeamEffect): Sprite {
    if (!eff.blendSprite) {
      const s = new Sprite();
      s.visible = false;
      this.container.addChild(s);
      eff.blendSprite = s;
    }
    return eff.blendSprite;
  }

  private hideBlendSprite(eff: FlyBoomEffect | BeamEffect): void {
    if (eff.blendSprite) eff.blendSprite.visible = false;
  }

  private spawnTrail(eff: FlyBoomEffect, now: number): void {
    if (!this.smoothEffects) return;
    if (eff.effectType !== MT_FLY && eff.effectType !== MT_EXPLO_BUJAUK && eff.effectType !== MT_BUJAUK_GROUND) return;
    if (now - eff.lastTrailAt < 24) return;
    eff.lastTrailAt = now;
    if (this.trails.length >= 64) {
      this.trails.shift()!.dot.destroy();
    }
    const color = eff.effectType === MT_FLY ? 0xffa838 : 0xffe89e;
    const dot = new Graphics().circle(0, 0, 2.4).fill(color);
    dot.blendMode = 'add';
    dot.position.set(eff.flyXf + 24, eff.flyYf - 6);
    dot.alpha = 0.72;
    this.container.addChildAt(dot, 0);
    this.trails.push({ dot, startAt: now, lifeMs: 210 });
  }

  private syncFlyBoom(eff: FlyBoomEffect, now: number): void {
    if (eff.phase === 'fly') {
      if (
        eff.hideRadiusPx > 0 &&
        Math.abs(eff.x - eff.fireX) <= eff.hideRadiusPx &&
        Math.abs(eff.y - eff.fireY) <= eff.hideRadiusPx
      ) {
        eff.sprite.blendMode = eff.flyAdditive ? 'add' : 'normal';
        eff.sprite.visible = false;
        this.hideBlendSprite(eff);
        return;
      }
      this.spawnTrail(eff, now);
      const elapsed = Math.max(0, now - eff.startTime);
      const f = Math.floor(elapsed / eff.flyFrameMs) % eff.flyFrames;
      const idx = eff.flyBase + eff.dir16 * eff.flyDirStride + f;
      const flyMid = this.midShown(eff.lib, idx, (elapsed % eff.flyFrameMs) / eff.flyFrameMs, f + 1 < eff.flyFrames);
      if (flyMid !== undefined) {
        applyFrame(eff.sprite, flyMid, eff.flyXf, eff.flyYf, eff.flyAdditive, 1);
        this.hideBlendSprite(eff);
      } else if (this.smoothEffects && eff.flyAdditive && eff.flyFrames > 1) {
        const frac = (elapsed % eff.flyFrameMs) / eff.flyFrameMs;
        const nextF = (f + 1) % eff.flyFrames;
        const nextIdx = eff.flyBase + eff.dir16 * eff.flyDirStride + nextF;
        applyFrame(eff.sprite, eff.lib.frame(idx), eff.flyXf, eff.flyYf, true, 1 - frac * 0.55);
        applyFrame(this.ensureBlendSprite(eff), eff.lib.frame(nextIdx), eff.flyXf, eff.flyYf, true, frac * 0.85);
      } else {
        applyFrame(eff.sprite, eff.lib.frame(idx), eff.flyXf, eff.flyYf, eff.flyAdditive, 1);
        this.hideBlendSprite(eff);
      }
      return;
    }
    const elapsed = Math.max(0, now - eff.boomStart);
    const f = Math.floor(elapsed / eff.boomFrameMs);
    const idx = eff.boomBase + f;
    const boomMid = this.midShown(eff.lib, idx, (elapsed % eff.boomFrameMs) / eff.boomFrameMs, f + 1 < eff.boomFrames);
    if (boomMid !== undefined) {
      applyFrame(eff.sprite, boomMid, eff.x, eff.y, eff.boomAdditive, 1);
      this.hideBlendSprite(eff);
    } else if (this.smoothEffects && eff.boomAdditive && eff.boomFrames > 1) {
      const frac = (elapsed % eff.boomFrameMs) / eff.boomFrameMs;
      const hasNext = f + 1 < eff.boomFrames;
      applyFrame(eff.sprite, eff.lib.frame(idx), eff.x, eff.y, true, hasNext ? 1 - frac * 0.55 : 1 - frac);
      if (hasNext) {
        applyFrame(this.ensureBlendSprite(eff), eff.lib.frame(idx + 1), eff.x, eff.y, true, frac * 0.85);
      } else {
        this.hideBlendSprite(eff);
      }
    } else {
      applyFrame(eff.sprite, eff.lib.frame(idx), eff.x, eff.y, eff.boomAdditive, 1);
      this.hideBlendSprite(eff);
    }
    this.scaleBoom(eff);
  }

  /** Not Delphi: grows a bigger spell's explosion (FlyBoomEffect.scale) around its cell, after applyFrame placed it. */
  private scaleBoom(eff: FlyBoomEffect): void {
    const s = eff.scale ?? 1;
    if (s === 1) return;
    for (const sp of [eff.sprite, eff.blendSprite]) {
      if (!sp || !sp.visible) continue;
      sp.scale.set(s);
      sp.x = eff.x + (sp.x - eff.x) * s;
      sp.y = eff.y + (sp.y - eff.y) * s;
    }
  }

  /** The frame to show in 补帧 mode (frame idx, or its in-between frame in the second half); undefined when not used. */
  private midShown(lib: LoadedLibrary, idx: number, frac: number, hasNext: boolean): FrameTexture | null | undefined {
    if (!this.magicMid || lib !== this.magic) return undefined;
    return (hasNext && frac >= 0.5 ? this.magicMid.frame(idx) : null) ?? lib.frame(idx);
  }

  private syncBeam(eff: BeamEffect, curFrame: number, frac: number): void {
    if (curFrame >= 6) {
      eff.sprite.visible = false;
      this.hideBlendSprite(eff);
      return;
    }
    const idx = LIGHTING_THUNDER_BASE + eff.dir16 * 10 + curFrame;
    const mid = this.midShown(this.magic, idx, frac, curFrame + 1 < 6);
    if (mid !== undefined) {
      applyFrame(eff.sprite, mid, eff.x, eff.y, true, 1);
      this.hideBlendSprite(eff);
    } else if (this.smoothEffects) {
      const hasNext = curFrame + 1 < 6;
      applyFrame(eff.sprite, this.magic.frame(idx), eff.x, eff.y, true, hasNext ? 1 - frac * 0.5 : 1 - frac);
      if (hasNext) {
        applyFrame(this.ensureBlendSprite(eff), this.magic.frame(idx + 1), eff.x, eff.y, true, frac * 0.85);
      } else {
        this.hideBlendSprite(eff);
      }
    } else {
      applyFrame(eff.sprite, this.magic.frame(idx), eff.x, eff.y, true, 1);
      this.hideBlendSprite(eff);
    }
  }

  private syncFireGun(eff: FireGunEffect, now: number): void {
    let prx = Number.NaN;
    let pry = Number.NaN;
    const subElapsed = Math.max(0, Math.min(50, now - eff.stepTime));
    const frac = subElapsed / 50;
    const stepDx = (eff.firedisX / 900) * subElapsed;
    const stepDy = (eff.firedisY / 900) * subElapsed;
    for (let i = 0; i < FIRE_GUN_FRAMES; i++) {
      const sprite = eff.sprites[i];
      const node = eff.nodes[i];
      if (!node || node.fireNumber < 1 || node.fireNumber > FIRE_GUN_FRAMES) {
        sprite.visible = false;
        continue;
      }
      const ft = this.magic.frame(FIRE_GUN_BASE + (node.fireNumber - 1));
      if (!ft) {
        sprite.visible = false;
        continue;
      }
      // Smooth leading flame glides continuously between 50 ms step ticks; trailing nodes fade gently on final frame.
      const lead = this.smoothEffects && i === 0 && !eff.outOfOil;
      const fx = node.x + (lead ? stepDx : 0) + ft.offX;
      const fy = node.y + (lead ? stepDy : 0) + ft.offY;
      if (fx === prx && fy === pry) {
        sprite.visible = false;
        continue;
      }
      prx = fx;
      pry = fy;
      sprite.texture = ft.texture;
      sprite.x = fx;
      sprite.y = fy;
      sprite.alpha = this.smoothEffects && node.fireNumber === FIRE_GUN_FRAMES ? Math.max(0.15, 1 - frac * 0.85) : 1;
      sprite.blendMode = 'add';
      sprite.visible = true;
    }
  }

  private destroyEffect(eff: ActiveEffect): void {
    if (eff.kind === 'fireGun') {
      eff.group.destroy({ children: true });
    } else {
      eff.sprite.destroy();
      eff.blendSprite?.destroy();
    }
  }
}
