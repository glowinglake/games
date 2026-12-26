import { describe, expect, it } from 'vitest';
import { makeHumanFeature, nakedHumanFeature } from '@mir2/shared/game/feature';
import { CS_BUBBLE } from '@mir2/shared/game/magic';
import { HA } from './frames';
import {
  EFFECT_BASE,
  effectLibrary,
  HIT_EFFECT_BASE,
  HumanActor,
  MAG_BUBBLE_BASE,
  MAG_BUBBLE_STRUCK_BASE,
  OTHER_SPELL_TIMEOUT_MS,
  SELF_SPELL_TIMEOUT_MS,
  WAR_MODE_MS,
  WP_EFFECT_BASE,
  WP_EFFECT_FRAME_MS,
  type SpellFireInfo,
} from './humanActor';

const F = nakedHumanFeature(0, 3);

describe('HumanActor remote walk', () => {
  it('plays 6 frames, one per move tick, with the Delphi cell switch, then idles', () => {
    const a = new HumanActor(7, 10, 10, 4, F, 0);
    expect(a.isIdle()).toBe(true);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    expect(a.isIdle()).toBe(false);
    a.moveTick(100);
    expect([a.action, a.x, a.y, a.dir, a.n]).toEqual(['walk', 11, 10, 2, 0]);
    expect(a.view(100)).toEqual({ rx: 10, ry: 10, shiftX: 8, shiftY: 0, frame: 80 });
    a.moveTick(200);
    expect(a.view(200)).toEqual({ rx: 10, ry: 10, shiftX: 16, shiftY: 0, frame: 81 });
    a.moveTick(300);
    expect(a.view(300)).toEqual({ rx: 11, ry: 10, shiftX: -24, shiftY: 0, frame: 82 });
    a.moveTick(400);
    a.moveTick(500);
    a.moveTick(600);
    expect(a.view(600)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: 85 });
    a.moveTick(700);
    expect(a.action).toBe('stand');
    expect(a.view(700)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: 85 });
    expect(a.view(900).frame).toBe(16);
    expect(a.view(1400).frame).toBe(17);
  });

  it('catches up with 2 frames per tick while 2 or more moves wait', () => {
    const a = new HumanActor(7, 10, 10, 2, F, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    a.enqueue({ action: 'walk', x: 12, y: 10, dir: 2 });
    a.enqueue({ action: 'walk', x: 13, y: 10, dir: 2 });
    a.moveTick(100);
    a.moveTick(200);
    expect(a.n).toBe(2);
    a.moveTick(300);
    a.moveTick(400);
    expect(a.n).toBe(5);
    a.moveTick(500);
    expect([a.action, a.x, a.n, a.queue.length]).toEqual(['walk', 12, 0, 1]);
    a.moveTick(600);
    expect(a.n).toBe(1);
  });

  it('plays a turn as 4 stand frames of 200 ms', () => {
    const a = new HumanActor(7, 5, 5, 0, F, 0);
    a.enqueue({ action: 'turn', x: 5, y: 5, dir: 3 });
    a.moveTick(100);
    expect([a.action, a.dir]).toEqual(['turn', 3]);
    a.update(550);
    expect(a.n).toBe(2);
    expect(a.frame(550)).toBe(3 * 8 + 2);
    a.update(900);
    expect(a.isIdle()).toBe(true);
  });
});

describe('HumanActor own moves', () => {
  it('moves at once (prediction) and returns to the old cell on MoveFail', () => {
    const me = new HumanActor(1, 10, 10, 4, F, 0, true);
    me.startOwn({ action: 'walk', x: 10, y: 9, dir: 0 }, 0);
    expect([me.x, me.y, me.dir, me.action]).toEqual([10, 9, 0, 'walk']);
    me.moveTick(100);
    me.moveFail(150);
    expect([me.x, me.y, me.dir, me.action]).toEqual([10, 10, 4, 'stand']);
    expect(me.isIdle()).toBe(true);
  });
});

describe('HumanActor layers (Actor.pas:3721-3769)', () => {
  it('gives body, hair and weapon frame indices and the weapon order', () => {
    const female = new HumanActor(1, 0, 0, 0, nakedHumanFeature(1, 3), 0);
    expect(female.layers(8)).toEqual({ body: 608, hair: 4208, weapon: -1, weaponInFront: true });
    const armed = new HumanActor(2, 0, 0, 0, makeHumanFeature(0, 0, 4, 0), 0);
    expect(armed.layers(0)).toEqual({ body: 0, hair: -1, weapon: 2400, weaponInFront: false });
  });
});

describe('EFFECT_BASE and effectLibrary (magiceff.pas:46-81, 326-342)', () => {
  it('maps Effects 9 and 28 to magic2 and all other 1.76 effects to magic', () => {
    expect(EFFECT_BASE).toHaveLength(31);
    expect(EFFECT_BASE[0]).toBe(0); // Fireball
    expect(EFFECT_BASE[1]).toBe(200); // Healing
    expect(EFFECT_BASE[8]).toBe(20); // Thunderbolt
    expect(EFFECT_BASE[25]).toBe(3960); // Spiritual Revelation (Show HP)
    expect(EFFECT_BASE[27]).toBe(0); // Summon Shinsu
    expect(EFFECT_BASE[28]).toBe(3880); // Magic Shield
    expect(EFFECT_BASE[30]).toBe(3840); // Ice Storm

    expect(effectLibrary(1)).toBe('magic');
    expect(effectLibrary(9)).toBe('magic2');
    expect(effectLibrary(26)).toBe('magic');
    expect(effectLibrary(28)).toBe('magic2');
    expect(effectLibrary(31)).toBe('magic');
  });
});

describe('HumanActor ActSpell cast state and launch synchronization', () => {
  const fireball: SpellFireInfo = {
    magicId: 1,
    effectType: 1,
    effect: 1,
    startX: 10,
    startY: 10,
    targetX: 15,
    targetY: 10,
    targetId: 99,
  };

  it('Thunder Storm: a bigger radius from SM_MAGICFIRE scales the cast overlay around the caster; other spells and bots do not', () => {
    const me = new HumanActor(1, 10, 10, 0, F, 0, true);
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 2, effect: 22, magicId: 24, targetX: 10, targetY: 10, targetId: 0 }, 0);
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 1680 });
    me.resolveSpell({ effectType: 4, effect: 22, targetX: 10, targetY: 10, targetId: 0, radius: 5 });
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 1680, scale: 2.2 });
    const ice = new HumanActor(2, 10, 10, 0, F, 0, true);
    ice.startOwn({ action: 'spell', x: 10, y: 10, dir: 2, effect: 31, magicId: 33, targetX: 12, targetY: 10, targetId: 0 }, 0);
    ice.resolveSpell({ effectType: 2, effect: 31, targetX: 12, targetY: 10, targetId: 0, radius: 3 });
    expect(ice.castOverlay()).toEqual({ lib: 'magic', index: 3840 }); // only the target explosion grows, not the charge
  });

  it('holds at body frame 4 and curEffFrame 8 until resolveSpell, then launches at curEffFrame 9', () => {
    const me = new HumanActor(1, 10, 10, 0, F, 0, true);
    const callbackFires: SpellFireInfo[] = [];
    me.onSpellLaunch = (f) => callbackFires.push(f);

    me.startOwn({ action: 'spell', x: 15, y: 10, dir: 2, effect: 1, magicId: 1, targetX: 15, targetY: 10, targetId: 99 }, 0);
    // Own cell is preserved even when targetX/Y is passed in x/y.
    expect([me.x, me.y, me.dir, me.action]).toEqual([10, 10, 2, 'spell']);
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 0 });

    // At 480 ms (8 * 60 ms): body held at frame 4 (last-but-one), curEffFrame at 8 (spellFrames - 2).
    me.update(480);
    expect([me.n, me.curEffFrame]).toEqual([4, 8]);
    expect(me.frame(480)).toBe(HA.spell.start + 2 * 8 + 4);
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 8 });

    // Still waiting at 900 ms: remains held, nothing launched.
    me.update(900);
    expect([me.n, me.curEffFrame, me.action]).toEqual([4, 8, 'spell']);
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // Server answers SM_MAGICFIRE at 900 ms -> steps to curEffFrame 9 and launches!
    me.resolveSpell(fireball);
    expect([me.n, me.curEffFrame]).toEqual([5, 9]);
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 9 });
    expect(me.consumeLaunchedSpells()).toEqual([fireball]);
    expect(callbackFires).toEqual([fireball]);
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // Final frame shows for 60 ms, then ends in war-mode stand.
    me.update(959);
    expect(me.action).toBe('spell');
    me.update(960);
    expect(me.action).toBe('stand');
    expect(me.castOverlay()).toBeNull();
    expect(me.frame(960)).toBe(HA.warMode.start + 2);
  });

  it('waits until curEffFrame === spellFrames - 1 when resolveSpell arrives early', () => {
    const me = new HumanActor(1, 10, 10, 4, F, 0, true);
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 3, effect: 9, magicId: 11 }, 0);
    me.resolveSpell({
      magicId: 11,
      effectType: 7,
      effect: 9,
      startX: 10,
      startY: 10,
      targetX: 12,
      targetY: 12,
      targetId: 42,
    });

    // At 120 ms (curEffFrame 2): magic2 Thunderbolt cast overlay 22, not yet launched.
    me.update(120);
    expect(me.castOverlay()).toEqual({ lib: 'magic2', index: 22 });
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // At 480 ms (curEffFrame 8): still 1 step before launch.
    me.update(480);
    expect([me.n, me.curEffFrame]).toEqual([4, 8]);
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // At 540 ms (curEffFrame 9): exact launch moment!
    me.update(540);
    expect([me.n, me.curEffFrame]).toEqual([5, 9]);
    expect(me.castOverlay()).toEqual({ lib: 'magic2', index: 29 });
    expect(me.consumeLaunchedSpells()).toHaveLength(1);

    me.update(600);
    expect(me.action).toBe('stand');
  });

  it('uses 20 frames at 30 ms for Effect 26 (Show HP) and 1.8x speed for remote actors', () => {
    const me = new HumanActor(1, 10, 10, 0, F, 0, true);
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 0, effect: 26, magicId: 28 }, 0);
    expect(me.spellFrames).toBe(20);
    me.resolveSpell({ magicId: 28, effectType: 2, effect: 26, startX: 10, startY: 10, targetX: 11, targetY: 10, targetId: 5 });

    // 18 * 30 = 540 ms -> curEffFrame 18, body held at 4.
    me.update(540);
    expect([me.n, me.curEffFrame]).toEqual([4, 18]);
    expect(me.castOverlay()).toEqual({ lib: 'magic', index: 3960 + 18 });
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // 19 * 30 = 570 ms -> curEffFrame 19, launches!
    me.update(570);
    expect([me.n, me.curEffFrame]).toEqual([5, 19]);
    expect(me.consumeLaunchedSpells()).toHaveLength(1);
    me.update(600);
    expect(me.action).toBe('stand');

    // Remote observer: enqueue(spell) + immediate resolveSpell before moveTick, 60 / 1.8 = 33 ms per frame.
    const other = new HumanActor(2, 8, 8, 0, F, 0, false);
    other.enqueue({ action: 'spell', x: 12, y: 8, dir: 2, effect: 28, magicId: 30 });
    other.resolveSpell({ effectType: 4, effect: 28, targetX: 9, targetY: 8, targetId: 0 });
    other.moveTick(100);
    expect(other.castOverlay()).toEqual({ lib: 'magic2', index: 0 });
    other.update(100 + 33 * 9);
    expect(other.curEffFrame).toBe(9);
    expect(other.consumeLaunchedSpells()).toEqual([
      { magicId: 30, effectType: 4, effect: 28, startX: 8, startY: 8, targetX: 9, targetY: 8, targetId: 0 },
    ]);
    other.update(100 + 33 * 10);
    expect(other.action).toBe('stand');
  });

  it('cancels cleanly on failSpell() and on timeout (3000 ms self / 2000 ms other)', () => {
    const me = new HumanActor(1, 10, 10, 0, F, 0, true);
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 1, effect: 1, magicId: 1 }, 0);
    me.update(600);
    expect([me.n, me.curEffFrame]).toEqual([4, 8]);
    me.failSpell();
    expect([me.n, me.curEffFrame]).toEqual([5, 9]);
    expect(me.consumeLaunchedSpells()).toEqual([]);
    me.update(660);
    expect(me.action).toBe('stand');

    // Self timeout at 3000 ms.
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 1, effect: 1, magicId: 1 }, 1000);
    me.update(1000 + SELF_SPELL_TIMEOUT_MS - 1);
    expect(me.action).toBe('spell');
    me.update(1000 + SELF_SPELL_TIMEOUT_MS + 60);
    expect(me.action).toBe('stand');
    expect(me.consumeLaunchedSpells()).toEqual([]);

    // Other timeout at 2000 ms.
    const other = new HumanActor(2, 5, 5, 0, F, 0, false);
    other.enqueue({ action: 'spell', x: 5, y: 5, dir: 0, effect: 1, magicId: 1 });
    other.moveTick(100);
    other.update(100 + OTHER_SPELL_TIMEOUT_MS - 1);
    expect(other.action).toBe('spell');
    other.update(100 + OTHER_SPELL_TIMEOUT_MS + 40);
    expect(other.action).toBe('stand');
    expect(other.consumeLaunchedSpells()).toEqual([]);
  });
});

describe('Warrior hit overlays and Magic Shield bubble overlays', () => {
  it('exposes hitOverlay for powerHit, longHit, wideHit, and fireHit (6 frames) and sets warModeUntil', () => {
    const cases = [
      ['powerHit', HIT_EFFECT_BASE.powerHit],
      ['longHit', HIT_EFFECT_BASE.longHit],
      ['wideHit', HIT_EFFECT_BASE.wideHit],
      ['fireHit', HIT_EFFECT_BASE.fireHit],
    ] as const;

    for (const [action, base] of cases) {
      const w = new HumanActor(1, 10, 10, 0, F, 0, true);
      w.startOwn({ action, x: 10, y: 10, dir: 5 }, 100);
      expect(w.warModeUntil).toBe(100 + WAR_MODE_MS);
      expect(w.hitOverlay()).toEqual({ lib: 'magic', index: base + 5 * 10 + 0 });
      w.update(100 + 85 * 3);
      expect(w.hitOverlay()).toEqual({ lib: 'magic', index: base + 5 * 10 + 3 });
      w.update(100 + 85 * 5);
      expect(w.hitOverlay()).toEqual({ lib: 'magic', index: base + 5 * 10 + 5 });
      w.update(100 + 85 * 6);
      expect(w.action).toBe('stand');
      expect(w.hitOverlay()).toBeNull();
    }
  });

  it('cycles bubbleOverlay 3890..3892 when CS_BUBBLE is active and flashes 3900..3902 for 3 frames on struck', () => {
    const wiz = new HumanActor(1, 10, 10, 0, F, 0, true);
    expect(wiz.bubbleOverlay(0)).toBeNull();

    wiz.status = CS_BUBBLE;
    expect(wiz.bubbleOverlay(0)).toEqual({ lib: 'magic', index: MAG_BUBBLE_BASE + 0 });
    expect(wiz.bubbleOverlay(150)).toEqual({ lib: 'magic', index: MAG_BUBBLE_BASE + 1 });
    expect(wiz.bubbleOverlay(300)).toEqual({ lib: 'magic', index: MAG_BUBBLE_BASE + 2 });
    expect(wiz.bubbleOverlay(450)).toEqual({ lib: 'magic', index: MAG_BUBBLE_BASE + 0 });

    wiz.struckFrameMs = 100;
    wiz.enqueue({ action: 'struck', x: 10, y: 10, dir: 0 });
    wiz.moveTick(500);
    expect(wiz.bubbleOverlay(500)).toEqual({ lib: 'magic', index: MAG_BUBBLE_STRUCK_BASE + 0 });
    wiz.update(600);
    expect(wiz.bubbleOverlay(600)).toEqual({ lib: 'magic', index: MAG_BUBBLE_STRUCK_BASE + 1 });
    wiz.update(700);
    expect(wiz.bubbleOverlay(700)).toEqual({ lib: 'magic', index: MAG_BUBBLE_STRUCK_BASE + 2 });
    wiz.update(800);
    expect(wiz.action).toBe('stand');
    expect(wiz.bubbleOverlay(900)).toEqual({ lib: 'magic', index: MAG_BUBBLE_BASE + 0 });

    wiz.enqueue({ action: 'die', x: 10, y: 10, dir: 0 });
    wiz.moveTick(1000);
    expect(wiz.bubbleOverlay(1000)).toBeNull();
  });
});

describe('weapon break effect (Actor.pas:3552-3556, 3580-3587, 3951-3958)', () => {
  it('shows magic 3750 + dir * 10 + frame for 5 frames of 120 ms, then stops', () => {
    const a = new HumanActor(7, 10, 10, 3, F, 0);
    expect(a.weaponBreakOverlay(0)).toBeNull();
    a.startWeaponBreak(1000);
    expect(a.weaponBreakOverlay(1000)).toEqual({ lib: 'magic', index: WP_EFFECT_BASE + 30 });
    expect(a.weaponBreakOverlay(1000 + 4 * WP_EFFECT_FRAME_MS)).toEqual({ lib: 'magic', index: WP_EFFECT_BASE + 34 });
    expect(a.weaponBreakOverlay(1000 + 5 * WP_EFFECT_FRAME_MS)).toBeNull();
    expect(a.weaponBreakOverlay(1000)).toBeNull();
  });
});
