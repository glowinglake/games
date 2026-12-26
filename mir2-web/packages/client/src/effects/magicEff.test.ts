import { Sprite, Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { magicSound, S_SPACEMOVE_IN, S_SPACEMOVE_OUT } from '@mir2/shared/assets/sounds';
import {
  SKILL_BIGCLOAK, SKILL_BIGHEALLING, SKILL_DEJIWONHO, SKILL_EARTHFIRE, SKILL_FIRE, SKILL_FIREBALL,
  SKILL_FIREBALL2, SKILL_FIREBOOM, SKILL_FIRECHARM, SKILL_FIREWIND, SKILL_HANGMAJINBUB, SKILL_HEALLING,
  SKILL_HOLYSHIELD, SKILL_KILLUNDEAD, SKILL_LIGHTENING, SKILL_LIGHTFLOWER, SKILL_SHOOTLIGHTEN, SKILL_SHOWHP,
  SKILL_SNOWWIND, SKILL_TAMMING,
} from '@mir2/shared/game/magic';
import type { FrameTexture } from '../assets/libLoader';
import {
  ARCHER_ARROW_BASE, EFFECT_HUM_SPIKE_BASE, EffectManager, FLY_OMA_AXE_BASE, getEffectBase, MT_BUJAUK_GROUND,
  MT_EXPLO_BUJAUK, MT_EXPLOSION, MT_FIRE_GUN, MT_FIRE_WIND, MT_FLY, MT_FLY_AXE, MT_KYULKAI, MT_LIGHTING_THUNDER,
  MT_THUNDER, THORN_BASE, type LoadedLibrary,
} from './magicEff';

interface MockLib extends LoadedLibrary {
  indexOf(tex: Texture): number | undefined;
}

function makeMockLib(nullIndices: ReadonlySet<number> = new Set()): MockLib {
  const frames = new Map<number, FrameTexture>();
  const rev = new Map<Texture, number>();
  return {
    frame(index: number): FrameTexture | null {
      if (index < 0 || nullIndices.has(index)) return null;
      let f = frames.get(index);
      if (!f) {
        const texture = new Texture();
        f = { texture, width: 48, height: 32, offX: -10, offY: -20 };
        frames.set(index, f);
        rev.set(texture, index);
      }
      return f;
    },
    indexOf(tex: Texture): number | undefined {
      return rev.get(tex);
    },
  };
}

describe('EffectManager (magiceff.pas & PlayScn.pas NewMagic)', () => {
  it('maps 1.76 EffectBase indices and Magic vs Magic2 libraries', () => {
    expect(getEffectBase(1)).toEqual({ lib: 'magic', base: 0 });
    expect(getEffectBase(3)).toEqual({ lib: 'magic', base: 400 });
    expect(getEffectBase(9)).toEqual({ lib: 'magic2', base: 20 });
    expect(getEffectBase(28)).toEqual({ lib: 'magic2', base: 0 });
    expect(getEffectBase(31)).toEqual({ lib: 'magic', base: 3840 });
  });

  it('mtFly (Fireball & Great Fireball): flies at 500px/900ms to tile, plays k=1 then k=2 on boom, and expires', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    const mgr = new EffectManager({ magic, magic2, onSound: (id) => sounds.push(id) });

    // East 5 tiles: (10, 10) -> (15, 10), world (480, 320) -> (720, 320), dir16 = 4, distance = 240 px.
    mgr.spawn({
      magicId: SKILL_FIREBALL2, effectType: MT_FLY, effect: 3,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0,
    }, 0);
    expect(sounds).toEqual([magicSound(SKILL_FIREBALL2, 1)]);
    expect(mgr.debugEffects()).toEqual([
      { effectType: MT_FLY, effect: 3, phase: 'fly', x: 480, y: 320, targetId: 0 },
    ]);

    const sprite = mgr.container.children[0] as Sprite;
    expect(sprite.blendMode).toBe('add');
    expect(magic.indexOf(sprite.texture)).toBe(400 + 10 + 4 * 10 + 0); // 450
    expect([sprite.x, sprite.y]).toEqual([480 - 10, 320 - 20]);

    // At 150 ms: frame = floor(150/50) % 6 = 3; step = Round(500/900 * 150) = 83 px -> x = 563 (still > 15px from 720)
    // Drawn sprite keeps sub-pixel float flyXf = 480 + 83.333... = 563.333... (+ offX -10).
    mgr.update(150);
    expect(mgr.debugEffects()[0]).toMatchObject({ phase: 'fly', x: 563, y: 320 });
    expect(sprite.x).toBeCloseTo(480 + (500 / 900) * 150 - 10, 4);
    expect(magic.indexOf(sprite.texture)).toBe(453);

    // At 410 ms: step = Round(500/900 * 410) = 228 px -> x = 708, |720 - 708| = 12 <= 15 -> boom at (720, 320)!
    mgr.update(410);
    expect(sounds).toEqual([magicSound(SKILL_FIREBALL2, 1), magicSound(SKILL_FIREBALL2, 2)]);
    expect(mgr.debugEffects()[0]).toMatchObject({ phase: 'boom', x: 720, y: 320 });
    expect(magic.indexOf(sprite.texture)).toBe(570); // 400 + 170 + 0

    // Boom frames 0..9 @ 50 ms: at 410 + 450 = 860 ms -> frame 9 (579); at 410 + 500 = 910 ms -> done!
    mgr.update(860);
    expect(magic.indexOf(sprite.texture)).toBe(579);
    mgr.update(910);
    expect(mgr.debugEffects()).toEqual([]);
    expect(mgr.container.children.length).toBe(0);
  });

  it('mtFly homes on moving targetId at 500px/700ms and follows target during boom; caps fly lifetime at 10s', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    let targetPos = { x: 15 * 48, y: 10 * 32 }; // 240 px east
    const mgr = new EffectManager({
      magic,
      magic2,
      actorWorldPos: (id) => (id === 42 ? targetPos : null),
      onSound: (id) => sounds.push(id),
    });

    mgr.spawn({
      magicId: SKILL_FIREBALL, effectType: MT_FLY, effect: 1,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 42,
    }, 0);

    // At 500px/700ms (~0.714 px/ms), 320 ms covers ~229 px -> x = 709, within 15 px of 720 (faster than tile's 405 ms!).
    mgr.update(320);
    expect(mgr.debugEffects()[0]).toMatchObject({ phase: 'boom', x: 720, y: 320, targetId: 42 });
    expect(sounds).toEqual([magicSound(SKILL_FIREBALL, 1), magicSound(SKILL_FIREBALL, 2)]);

    // Target walks while explosion plays -> explosion tracks actorWorldPos
    targetPos = { x: 760, y: 352 };
    mgr.update(420);
    expect(mgr.debugEffects()[0]).toMatchObject({ phase: 'boom', x: 760, y: 352 });
    const sprite = mgr.container.children[0] as Sprite;
    expect(magic.indexOf(sprite.texture)).toBe(172);
    expect([sprite.x, sprite.y]).toEqual([760 - 10, 352 - 20]);

    // Max 10 s lifetime test: target teleports far away every tick
    mgr.clear();
    targetPos = { x: 50000, y: 50000 };
    mgr.spawn({
      magicId: SKILL_FIREBALL, effectType: MT_FLY, effect: 1,
      startX: 0, startY: 0, targetX: 100, targetY: 100, targetId: 42,
    }, 100);
    mgr.update(10_100);
    expect(mgr.debugEffects().length).toBe(1);
    mgr.update(10_101);
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('mtExplosion: an Ice Storm of a bigger radius is drawn larger around its cell; a normal one is not', () => {
    const magic = makeMockLib();
    const mgr = new EffectManager({ magic, magic2: makeMockLib() });
    mgr.spawn({ magicId: SKILL_SNOWWIND, effectType: MT_EXPLOSION, effect: 31, startX: 10, startY: 10, targetX: 12, targetY: 14, targetId: 0 }, 0);
    const normal = mgr.container.children[0] as Sprite;
    expect([normal.scale.x, normal.x, normal.y]).toEqual([1, 12 * 48 - 10, 14 * 32 - 20]);
    mgr.update(1700);
    mgr.spawn({ magicId: SKILL_SNOWWIND, effectType: MT_EXPLOSION, effect: 31, startX: 10, startY: 10, targetX: 12, targetY: 14, targetId: 0, radius: 3 }, 2000);
    const big = mgr.container.children[0] as Sprite;
    // The frame (offset -10, -20) grows 1.4 times around the cell origin.
    expect([big.scale.x, big.scale.y]).toEqual([1.4, 1.4]);
    expect(big.x).toBeCloseTo(12 * 48 - 14, 5);
    expect(big.y).toBeCloseTo(14 * 32 - 28, 5);
  });

  it('mtExplosion: supports default (Healing, Poisoning) and overrides (18, 21, 26, 27, 30, 31) with actor vs tile lock', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    let actorPos = { x: 20 * 48 + 12, y: 30 * 32 - 8 };
    const mgr = new EffectManager({
      magic,
      magic2,
      actorWorldPos: (id) => (id === 7 ? actorPos : null),
      onSound: (id) => sounds.push(id),
    });

    // Healing (effect 2): default 370..379, 10@80ms, follows targetId 7
    mgr.spawn({
      magicId: SKILL_HEALLING, effectType: MT_EXPLOSION, effect: 2,
      startX: 18, startY: 30, targetX: 20, targetY: 30, targetId: 7,
    }, 0);
    expect(sounds).toEqual([magicSound(SKILL_HEALLING, 2)]);
    const healSprite = mgr.container.children[0] as Sprite;
    expect(magic.indexOf(healSprite.texture)).toBe(370);
    expect(mgr.debugEffects()[0]).toMatchObject({ x: actorPos.x, y: actorPos.y, targetId: 7 });
    actorPos = { x: 1000, y: 960 };
    mgr.update(720); // frame 9
    expect(magic.indexOf(healSprite.texture)).toBe(379);
    expect(mgr.debugEffects()[0]).toMatchObject({ x: 1000, y: 960 });
    mgr.update(800);
    expect(mgr.debugEffects()).toEqual([]);

    // Tile-fixed overrides: 21 (1660, 20@80ms), 27 (1800, 10@80ms), 31 (3850, 20@80ms) ignore actor movement!
    for (const [skillId, effect, base, frames] of [
      [SKILL_FIREBOOM, 21, 1660, 20],
      [SKILL_BIGHEALLING, 27, 1800, 10],
      [SKILL_SNOWWIND, 31, 3850, 20],
    ] as const) {
      mgr.spawn({
        magicId: skillId, effectType: MT_EXPLOSION, effect,
        startX: 10, startY: 10, targetX: 12, targetY: 14, targetId: 7,
      }, 1000);
      const sp = mgr.container.children[0] as Sprite;
      expect(magic.indexOf(sp.texture)).toBe(base);
      expect(mgr.debugEffects()[0]).toEqual({
        effectType: MT_EXPLOSION, effect, phase: 'boom', x: 12 * 48, y: 14 * 32, targetId: 0,
      });
      mgr.update(1000 + (frames - 1) * 80);
      expect(magic.indexOf(sp.texture)).toBe(base + frames - 1);
      mgr.update(1000 + frames * 80);
      expect(mgr.debugEffects()).toEqual([]);
    }

    // Target-following overrides: 18 (1564, 16@60ms), 26 (3990, 10@80ms), 30 (3930, 16@80ms)
    for (const [skillId, effect, base, frames, ms] of [
      [SKILL_TAMMING, 18, 1564, 16, 60],
      [SKILL_SHOWHP, 26, 3990, 10, 80],
      [SKILL_KILLUNDEAD, 30, 3930, 16, 80],
    ] as const) {
      mgr.spawn({
        magicId: skillId, effectType: MT_EXPLOSION, effect,
        startX: 10, startY: 10, targetX: 12, targetY: 14, targetId: 7,
      }, 2000);
      const sp = mgr.container.children[0] as Sprite;
      expect(magic.indexOf(sp.texture)).toBe(base);
      expect(mgr.debugEffects()[0].x).toBe(1000);
      mgr.update(2000 + (frames - 1) * ms);
      expect(magic.indexOf(sp.texture)).toBe(base + frames - 1);
      mgr.update(2000 + frames * ms);
      expect(mgr.debugEffects()).toEqual([]);
    }
  });

  it('mtFireWind and mtKyulKai spawn no sprites and trigger expected launch/explosion sounds', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    const mgr = new EffectManager({ magic, magic2, onSound: (id) => sounds.push(id) });

    mgr.spawn({ magicId: SKILL_FIREWIND, effectType: MT_FIRE_WIND, effect: 6, startX: 5, startY: 5, targetX: 5, targetY: 5, targetId: 0 }, 0);
    mgr.spawn({ magicId: SKILL_EARTHFIRE, effectType: MT_FIRE_WIND, effect: 20, startX: 5, startY: 5, targetX: 8, targetY: 8, targetId: 0 }, 0);
    mgr.spawn({ magicId: SKILL_LIGHTFLOWER, effectType: MT_FIRE_WIND, effect: 22, startX: 5, startY: 5, targetX: 5, targetY: 5, targetId: 0 }, 0);
    mgr.spawn({ magicId: SKILL_HOLYSHIELD, effectType: MT_KYULKAI, effect: 14, startX: 5, startY: 5, targetX: 8, targetY: 8, targetId: 0 }, 0);

    expect(mgr.debugEffects()).toEqual([]);
    expect(mgr.container.children.length).toBe(0);
    expect(sounds).toEqual([
      magicSound(SKILL_EARTHFIRE, 1),
      magicSound(SKILL_LIGHTFLOWER, 1),
      magicSound(SKILL_HOLYSHIELD, 2),
    ]);
  });

  it('mtFireGun (Hellfire): trails up to 6 additive 930..935 nodes @ 50ms and stops after 5 tiles or 800ms', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    const mgr = new EffectManager({ magic, magic2, onSound: (id) => sounds.push(id) });

    mgr.spawn({
      magicId: SKILL_FIRE, effectType: MT_FIRE_GUN, effect: 7,
      startX: 10, startY: 10, targetX: 20, targetY: 10, targetId: 0,
    }, 0);
    expect(sounds).toEqual([magicSound(SKILL_FIRE, 2)]);
    expect(mgr.debugEffects()).toHaveLength(1);

    // Advance 250 ms (5 steps): 6 visible nodes 930..935 along x
    mgr.update(250);
    const group = mgr.container.children[0] as Sprite;
    const shown = (group.children as Sprite[]).filter((s) => s.visible).map((s) => magic.indexOf(s.texture));
    expect(shown).toEqual([930, 931, 932, 933, 934, 935]);

    // Reaches 5 tiles (240 px) at 450 ms, then 6 nodes burn out by 750 ms
    mgr.update(450);
    expect(mgr.debugEffects()[0].x).toBeGreaterThanOrEqual(10 * 48 + 5 * 48);
    mgr.update(750);
    expect(mgr.debugEffects()).toEqual([]);

    // Stationary / short target stops at 800 ms and burns out 300 ms later (1100 ms)
    mgr.spawn({
      magicId: SKILL_FIRE, effectType: MT_FIRE_GUN, effect: 7,
      startX: 10, startY: 10, targetX: 10, targetY: 10, targetId: 0,
    }, 1000);
    mgr.update(1800);
    expect(mgr.debugEffects()).toHaveLength(1);
    mgr.update(2100);
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('mtLightingThunder (Lightning Beam): draws 970 + dir16*10 + (0..5) @ 50ms at caster with 10-frame lifetime', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const mgr = new EffectManager({ magic, magic2 });

    // South (dir16 = 8) from (10, 10) to (10, 18)
    mgr.spawn({
      magicId: SKILL_SHOOTLIGHTEN, effectType: MT_LIGHTING_THUNDER, effect: 8,
      startX: 10, startY: 10, targetX: 10, targetY: 18, targetId: 0,
    }, 0);
    const sprite = mgr.container.children[0] as Sprite;
    expect(sprite.visible).toBe(true);
    expect(sprite.blendMode).toBe('add');
    expect(magic.indexOf(sprite.texture)).toBe(970 + 8 * 10 + 0);
    expect([sprite.x, sprite.y]).toEqual([480 - 10, 320 - 20]);

    mgr.update(250); // curFrame = 5 -> visible (last beam sprite)
    expect(sprite.visible).toBe(true);
    expect(magic.indexOf(sprite.texture)).toBe(970 + 8 * 10 + 5);

    mgr.update(300); // curFrame = 6 -> hidden during frames 6..9, still alive!
    expect(sprite.visible).toBe(false);
    expect(mgr.debugEffects()).toHaveLength(1);

    mgr.update(500); // curFrame = 10 -> removed
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('mtThunder (Thunderbolt): uses magic2 10..15 @ 50ms and gracefully skips null frame 15', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib(new Set([15]));
    const sounds: number[] = [];
    const mgr = new EffectManager({ magic, magic2, onSound: (id) => sounds.push(id) });

    mgr.spawn({
      magicId: SKILL_LIGHTENING, effectType: MT_THUNDER, effect: 9,
      startX: 5, startY: 5, targetX: 8, targetY: 9, targetId: 0,
    }, 100);
    expect(sounds).toEqual([magicSound(SKILL_LIGHTENING, 2)]);
    const sprite = mgr.container.children[0] as Sprite;
    expect(sprite.visible).toBe(true);
    expect(sprite.blendMode).toBe('add');
    expect(magic2.indexOf(sprite.texture)).toBe(10);

    mgr.update(300); // curFrame = 4 -> magic2[14]
    expect(sprite.visible).toBe(true);
    expect(magic2.indexOf(sprite.texture)).toBe(14);

    mgr.update(350); // curFrame = 5 -> magic2[15] is null -> hidden without throwing!
    expect(sprite.visible).toBe(false);
    expect(mgr.debugEffects()).toHaveLength(1);

    mgr.update(400); // curFrame = 6 -> finished
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('mtExploBujauk (Soul Fireball 10 & Mass Hide 17): solid flying amulet hidden <= 30px, additive boom 1360 / 1540', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    const mgr = new EffectManager({ magic, magic2, onSound: (id) => sounds.push(id) });

    // West (dir16 = 12) from (15, 10) -> (10, 10)
    mgr.spawn({
      magicId: SKILL_FIRECHARM, effectType: MT_EXPLO_BUJAUK, effect: 10,
      startX: 15, startY: 10, targetX: 10, targetY: 10, targetId: 0,
    }, 0);
    expect(sounds).toEqual([magicSound(SKILL_FIRECHARM, 1)]);
    const sprite = mgr.container.children[0] as Sprite;
    // Hidden within first 30 px
    expect(sprite.visible).toBe(false);
    expect(sprite.blendMode).toBe('normal');

    mgr.update(40); // step = Round(500/900 * 40) = 22 px <= 30 -> still hidden
    expect(sprite.visible).toBe(false);

    mgr.update(100); // step = 56 px > 30, frame = 100/50 % 3 = 2 -> solid 1160 + 12*10 + 2 = 1282
    expect(sprite.visible).toBe(true);
    expect(sprite.blendMode).toBe('normal');
    expect(magic.indexOf(sprite.texture)).toBe(1282);

    mgr.update(410); // arrives -> additive boom 1360..1369
    expect(sounds).toEqual([magicSound(SKILL_FIRECHARM, 1), magicSound(SKILL_FIRECHARM, 2)]);
    expect(sprite.blendMode).toBe('add');
    expect(magic.indexOf(sprite.texture)).toBe(1360);
    mgr.update(910);
    expect(mgr.debugEffects()).toEqual([]);

    // Mass Hide (effect 17) booms at 1540..1549
    mgr.spawn({
      magicId: SKILL_BIGCLOAK, effectType: MT_EXPLO_BUJAUK, effect: 17,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0,
    }, 1000);
    const mhSprite = mgr.container.children[0] as Sprite;
    mgr.update(1410);
    expect(magic.indexOf(mhSprite.texture)).toBe(1540);
  });

  it('mtBujaukGroundEffect (Soul Shield 11 & Bless Armour 12): solid amulet to tile, 16-frame ground boom 1320 / 1340', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    const mgr = new EffectManager({
      magic,
      magic2,
      actorWorldPos: () => ({ x: 9999, y: 9999 }), // ignored: ground effect always flies to tile!
      onSound: (id) => sounds.push(id),
    });

    mgr.spawn({
      magicId: SKILL_HANGMAJINBUB, effectType: MT_BUJAUK_GROUND, effect: 11,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 55,
    }, 0);
    const s1 = mgr.container.children[0] as Sprite;
    mgr.update(100);
    expect(s1.blendMode).toBe('normal');
    mgr.update(410);
    expect(s1.blendMode).toBe('add');
    expect(magic.indexOf(s1.texture)).toBe(1320);
    expect(mgr.debugEffects()[0]).toMatchObject({ phase: 'boom', x: 15 * 48, y: 10 * 32, targetId: 0 });
    mgr.update(410 + 15 * 50);
    expect(magic.indexOf(s1.texture)).toBe(1335);
    mgr.update(410 + 16 * 50);
    expect(mgr.debugEffects()).toEqual([]);

    // Bless Armour (effect 12) -> 1340..1355
    mgr.spawn({
      magicId: SKILL_DEJIWONHO, effectType: MT_BUJAUK_GROUND, effect: 12,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0,
    }, 2000);
    const s2 = mgr.container.children[0] as Sprite;
    mgr.update(2410);
    expect(magic.indexOf(s2.texture)).toBe(1340);
    expect(sounds).toContain(magicSound(SKILL_DEJIWONHO, 1));
    expect(sounds).toContain(magicSound(SKILL_DEJIWONHO, 2));
  });

  it('spawnSpaceMoveHide (1590..1599 @ 30ms, sound 109) and spawnSpaceMoveShow (1600..1609 @ 30ms, sound 110)', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const sounds: number[] = [];
    let pos = { x: 20 * 48 + 8, y: 25 * 32 };
    const mgr = new EffectManager({
      magic,
      magic2,
      actorWorldPos: (id) => (id === 9 ? pos : null),
      onSound: (id) => sounds.push(id),
    });

    mgr.spawnSpaceMoveHide(10, 12, 0);
    mgr.spawnSpaceMoveShow(20, 25, 9, 0);
    expect(sounds).toEqual([S_SPACEMOVE_OUT, S_SPACEMOVE_IN]);
    expect(mgr.debugEffects()).toEqual([
      { effectType: MT_EXPLOSION, effect: 19, phase: 'boom', x: 480, y: 384, targetId: 0 },
      { effectType: MT_EXPLOSION, effect: 19, phase: 'boom', x: 968, y: 800, targetId: 9 },
    ]);

    const [hideSp, showSp] = mgr.container.children as Sprite[];
    expect([magic.indexOf(hideSp.texture), magic.indexOf(showSp.texture)]).toEqual([1590, 1600]);
    pos = { x: 1000, y: 832 };
    mgr.update(270); // frame 9
    expect([magic.indexOf(hideSp.texture), magic.indexOf(showSp.texture)]).toEqual([1599, 1609]);
    expect(mgr.debugEffects()[1].x).toBe(1000);
    mgr.update(300);
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('spawns M6 SM_FLYAXE projectiles (DualAxe, ThornDark, Archer) and SM_716 normal draw effects', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const mon3 = makeMockLib();
    const effect = makeMockLib();
    const mon14 = makeMockLib();
    const mgr = new EffectManager({ magic, magic2, mon3, effect, mon14 });

    mgr.spawnFlyAxe({ raceImg: 15, startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0 }, 0);
    expect(mgr.debugEffects()[0]).toMatchObject({ effectType: MT_FLY_AXE, effect: 15, phase: 'fly' });
    mgr.update(200); // > 65px away
    const axeSp = mgr.container.children[0] as Sprite;
    expect(axeSp.blendMode).toBe('normal');
    expect(mon3.indexOf(axeSp.texture)).toBe(FLY_OMA_AXE_BASE + 4 * 10 + 0);

    mgr.update(500); // arrives and disappears immediately (boomFrames 0)
    expect(mgr.debugEffects()).toEqual([]);

    mgr.spawnFlyAxe({ raceImg: 22, startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0 }, 1000);
    mgr.update(1200);
    expect(mon3.indexOf((mgr.container.children[0] as Sprite).texture)).toBe(THORN_BASE + 4 * 10 + 0);
    mgr.update(1600);
    expect(mgr.debugEffects()).toEqual([]);

    mgr.spawnFlyAxe({ raceImg: 19, startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0 }, 2000);
    mgr.update(2200);
    expect(effect.indexOf((mgr.container.children[0] as Sprite).texture)).toBe(ARCHER_ARROW_BASE + 4);
    mgr.update(2600);

    mgr.spawnEffectHum(1, 8, 9, 3000);
    const sp = mgr.container.children[0] as Sprite;
    expect(sp.blendMode).toBe('normal');
    expect(mon14.indexOf(sp.texture)).toBe(EFFECT_HUM_SPIKE_BASE);
    mgr.update(3600);
    expect(mon14.indexOf(sp.texture)).toBe(EFFECT_HUM_SPIKE_BASE + 5);
    mgr.update(3720);
    expect(mgr.debugEffects()).toEqual([]);
  });

  it('smoothEffects cross-fades additive spell frames, spawns flying trails, and cleans up', () => {
    const magic = makeMockLib();
    const magic2 = makeMockLib();
    const mgr = new EffectManager({ magic, magic2, smoothEffects: true });
    mgr.spawn({
      magicId: SKILL_FIREBALL2, effectType: MT_FLY, effect: 3,
      startX: 10, startY: 10, targetX: 15, targetY: 10, targetId: 0,
    }, 0);
    // Mid-frame (25 ms into 50 ms frame): primary sprite + cross-fade blendSprite + trail particle exist.
    mgr.update(25);
    expect(mgr.container.children.length).toBeGreaterThanOrEqual(3);
    // After explosion finishes and trails expire, container is completely empty.
    mgr.update(410);
    mgr.update(1200);
    expect(mgr.debugEffects()).toEqual([]);
    expect(mgr.container.children.length).toBe(0);
  });
});
